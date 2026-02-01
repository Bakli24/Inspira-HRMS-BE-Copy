import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.enums import (
    AuditActionEnum,
    ContextTypeEnum,
    ModuleEnum,
    PermissionLevelEnum,
    PermissionScopeEnum,
)
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import AuditLog, Permission, ResourcePermission, Role, RolePermission
from src.services.base_service import BaseService
from src.services.cache_service import CacheTTL, cache_result, get_cache_service
from src.utils.validators import CommonValidators as validate

logger = logging.getLogger(__name__)


class PermissionEvaluator(BaseService[Permission]):
    """Core service for evaluating user permissions"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, Permission)
        self.cache_service = get_cache_service()

    async def check_permission(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str | None = None,
        resource_id: str | None = None,
        context: dict[str, Any] | None = None,
        audit: bool = True,
    ) -> tuple[bool, str]:
        """
        Check if a user has permission to perform an action on a resource

        Returns:
            Tuple[bool, str]: (has_permission, reason)
        """
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")
        if resource_id:
            resource_id = validate.validate_uuid(resource_id, "Resource ID")
        try:
            result = await self.db.execute(select(Employee).where(Employee.id == user_id))
            user = result.scalar_one_or_none()
            if not user or user.status != "ACTIVE":
                reason = "Employee not found or inactive"
                if audit:
                    await self._audit_permission_check(
                        user_id,
                        module,
                        action,
                        "DENIED",
                        reason,
                        resource_type,
                        resource_id,
                    )
                return False, reason

            # Check direct resource permissions first
            if resource_type and resource_id:
                resource_permission = await self._check_resource_permission(
                    user_id, module, action, resource_type, resource_id
                )
                if resource_permission is not None:
                    result = "GRANTED" if resource_permission else "DENIED"
                    reason = f"Resource permission: {result}"
                    if audit:
                        await self._audit_permission_check(
                            user_id,
                            module,
                            action,
                            result,
                            reason,
                            resource_type,
                            resource_id,
                        )
                    return resource_permission, reason

            # Get user's effective permissions through roles
            permissions = await self._get_user_permissions(user)

            # Find matching permissions
            matching_permissions = self._find_matching_permissions(
                permissions, module, action, resource_type, resource_id
            )

            if not matching_permissions:
                reason = f"No matching permission found for {module}.{action}"
                if audit:
                    await self._audit_permission_check(
                        user_id,
                        module,
                        action,
                        "DENIED",
                        reason,
                        resource_type,
                        resource_id,
                    )
                return False, reason

            # Evaluate permissions considering scope and context
            has_permission, reason = await self._evaluate_permissions(
                user,
                matching_permissions,
                module,
                action,
                resource_type,
                resource_id,
                context,
            )

            if not has_permission:
                # Check for delegation
                delegation_permission, delegation_reason = await self._check_delegated_permission(
                    user_id, module, action, resource_type, resource_id, context
                )
                if delegation_permission:
                    has_permission = True
                    reason = delegation_reason

            result = "GRANTED" if has_permission else "DENIED"
            if audit:
                await self._audit_permission_check(
                    user_id, module, action, result, reason, resource_type, resource_id
                )

            return has_permission, reason

        except Exception as e:
            logger.error(f"Permission check failed: {str(e)}")
            reason = f"Permission check error: {str(e)}"
            if audit:
                await self._audit_permission_check(
                    user_id, module, action, "ERROR", reason, resource_type, resource_id
                )
            return False, reason

    async def _check_delegated_permission(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str | None = None,
        resource_id: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> tuple[bool, str]:
        """Check if the user has permission through delegation from another user"""
        from src.models.delegation import Delegation
        current_time = datetime.utcnow()
        
        # Find active delegations for this user and module
        delegations_result = await self.db.execute(
            select(Delegation).where(
                and_(
                    Delegation.delegate_id == user_id,
                    Delegation.module == module,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
        )
        delegations = delegations_result.scalars().all()
        
        for delegation in delegations:
            # Check if the delegator has the required permission
            # We call check_permission recursively with audit=False to avoid infinite loops or double auditing
            delegator_has_perm, reason = await self.check_permission(
                str(delegation.delegator_id),
                module,
                action,
                resource_type,
                resource_id,
                context,
                audit=False
            )
            
            if delegator_has_perm:
                return True, f"Permission granted via delegation from {delegation.delegator_id}: {reason}"
                
        return False, "No delegated permission found"

    async def _get_user_permissions(self, user: Employee) -> list[dict[str, Any]]:
        """Get all effective permissions for a user through their roles"""
        permissions = []
        current_time = datetime.utcnow()

        # Get active roles for the user
        user_roles_result = await self.db.execute(
            select(EmployeeRole)
            .join(Role)
            .where(
                and_(
                    EmployeeRole.user_id == user.id,
                    EmployeeRole.is_active == True,
                    Role.is_active == True,
                    or_(
                        EmployeeRole.effective_from.is_(None),
                        EmployeeRole.effective_from <= current_time,
                    ),
                    or_(
                        EmployeeRole.effective_to.is_(None),
                        EmployeeRole.effective_to >= current_time,
                    ),
                )
            )
        )
        user_roles = user_roles_result.scalars().all()

        # For each role, get its permissions
        for user_role in user_roles:
            role_permissions_result = await self.db.execute(
                select(RolePermission)
                .join(Permission)
                .where(
                    and_(
                        RolePermission.role_id == user_role.role_id,
                        RolePermission.is_active == True,
                        RolePermission.is_granted == True,
                        Permission.is_active == True,
                        or_(
                            RolePermission.effective_from.is_(None),
                            RolePermission.effective_from <= current_time,
                        ),
                        or_(
                            RolePermission.effective_to.is_(None),
                            RolePermission.effective_to >= current_time,
                        ),
                    )
                )
            )
            role_permissions = role_permissions_result.scalars().all()

            for role_perm in role_permissions:
                perm_data = {
                    "permission": role_perm.permission,
                    "role": user_role.role,
                    "user_role_context": user_role.context_type,
                    "user_role_context_id": user_role.context_id,
                    "restrictions": role_perm.context_restrictions,
                    "is_inherited": role_perm.is_inherited,
                }
                permissions.append(perm_data)

        return permissions

    def _find_matching_permissions(
        self,
        permissions: list[dict[str, Any]],
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str | None = None,
        resource_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Find permissions that match the requested module and action"""
        matching = []

        for perm_data in permissions:
            permission = perm_data["permission"]

            # Check module match
            if permission.module != module:
                continue

            # Check action match (with hierarchy)
            if not self._action_satisfies(permission.action, action):
                continue

            # Check resource match if specified
            if resource_type and permission.resource_type:
                if permission.resource_type != resource_type:
                    continue

            if resource_id and permission.resource_id:
                if permission.resource_id != resource_id:
                    continue

            matching.append(perm_data)

        return matching

    def _action_satisfies(
        self, granted_action: PermissionLevelEnum, required_action: PermissionLevelEnum
    ) -> bool:
        """Check if granted action satisfies required action based on hierarchy"""
        action_hierarchy = {
            PermissionLevelEnum.READ: 1,
            PermissionLevelEnum.READ_WRITE: 2,
            PermissionLevelEnum.DELETE: 3,
            PermissionLevelEnum.APPROVE: 4,
            PermissionLevelEnum.ADMIN: 5,
        }

        granted_level = action_hierarchy.get(granted_action, 0)
        required_level = action_hierarchy.get(required_action, 0)

        return granted_level >= required_level

    async def _evaluate_permissions(
        self,
        user: Employee,
        matching_permissions: list[dict[str, Any]],
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str | None,
        resource_id: str | None,
        context: dict[str, Any] | None,
    ) -> tuple[bool, str]:
        """Evaluate if any of the matching permissions grant access"""

        for perm_data in matching_permissions:
            permission = perm_data["permission"]

            # Check scope-based access
            scope_granted, scope_reason = await self._check_scope_access(
                user, permission.scope, resource_type, resource_id, context, perm_data
            )

            if scope_granted:
                return (
                    True,
                    f"Permission granted via {permission.scope} scope: {scope_reason}",
                )

        return False, "No permissions grant access to this resource"

    async def _check_scope_access(
        self,
        user: Employee,
        scope: PermissionScopeEnum,
        resource_type: str | None,
        resource_id: str | None,
        context: dict[str, Any] | None,
        perm_data: dict[str, Any],
    ) -> tuple[bool, str]:
        """Check if user has access based on permission scope"""

        if scope == PermissionScopeEnum.ALL:
            return True, "Global access"

        if scope == PermissionScopeEnum.SELF:
            return await self._check_self_access(user, resource_type, resource_id, context)

        if scope == PermissionScopeEnum.TEAM:
            return await self._check_team_access(user, resource_type, resource_id, context)

        if scope == PermissionScopeEnum.DEPARTMENT:
            return await self._check_department_access(user, resource_type, resource_id, context)

        if scope == PermissionScopeEnum.ORGANIZATION:
            return await self._check_organization_access(user, resource_type, resource_id, context)

        return False, f"Unknown scope: {scope}"

    async def _check_self_access(
        self,
        user: Employee,
        resource_type: str | None,
        resource_id: str | None,
        context: dict[str, Any] | None,
    ) -> tuple[bool, str]:
        """Check if user can access their own resources"""
        if not resource_id:
            return True, "Self access granted - no specific resource"

        # Check if the resource belongs to the user
        if context and context.get("owner_id") == str(user.id):
            return True, "Self access granted - user owns resource"

        if context and context.get("user_id") == str(user.id):
            return True, "Self access granted - resource is user's own"

        # For employee module, check if accessing own employee record
        if resource_type == "employee" and resource_id == str(user.id):
            return True, "Self access granted - own employee record"

        return False, "Resource does not belong to user"

    async def _check_team_access(
        self,
        user: Employee,
        resource_type: str | None,
        resource_id: str | None,
        context: dict[str, Any] | None,
    ) -> tuple[bool, str]:
        """Check if user can access team resources (direct reports)"""

        # First check self access
        self_access, self_reason = await self._check_self_access(
            user, resource_type, resource_id, context
        )
        if self_access:
            return True, self_reason

        # Check if resource owner is a direct report
        if context and context.get("owner_id"):
            subordinate_result = await self.db.execute(
                select(Employee).where(
                    and_(
                        Employee.id == context["owner_id"],
                        Employee.manager_id == user.id,
                        Employee.status == "ACTIVE",
                    )
                )
            )
            subordinate = subordinate_result.scalar_one_or_none()

            if subordinate:
                return True, "Team access granted - resource owner is direct report"

        return False, "Resource owner is not in user's team"

    async def _check_department_access(
        self,
        user: Employee,
        resource_type: str | None,
        resource_id: str | None,
        context: dict[str, Any] | None,
    ) -> tuple[bool, str]:
        """Check if user can access department resources"""

        # First check team access
        team_access, team_reason = await self._check_team_access(
            user, resource_type, resource_id, context
        )
        if team_access:
            return True, team_reason

        if not user.department_id:
            return False, "Employee not assigned to any department"

        # Check if resource owner is in same department
        if context and context.get("owner_id"):
            owner_result = await self.db.execute(
                select(Employee).where(Employee.id == context["owner_id"])
            )
            owner = owner_result.scalar_one_or_none()
            if owner and owner.department_id == user.department_id:
                return True, "Department access granted - same department"

        # Check if resource is department-specific
        if context and context.get("department_id") == str(user.department_id):
            return True, "Department access granted - department resource"

        return False, "Resource not in user's department"

    async def _check_organization_access(
        self,
        user: Employee,
        resource_type: str | None,
        resource_id: str | None,
        context: dict[str, Any] | None,
    ) -> tuple[bool, str]:
        """Check organization-wide access"""

        # First check department access
        dept_access, dept_reason = await self._check_department_access(
            user, resource_type, resource_id, context
        )
        if dept_access:
            return True, dept_reason

        # Organization access typically granted to senior roles
        return True, "Organization access granted"

    async def _check_resource_permission(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str,
        resource_id: str,
    ) -> bool | None:
        """Check direct resource-specific permissions"""
        current_time = datetime.utcnow()

        resource_perm_result = await self.db.execute(
            select(ResourcePermission)
            .join(Permission)
            .where(
                and_(
                    ResourcePermission.user_id == user_id,
                    ResourcePermission.resource_type == resource_type,
                    ResourcePermission.resource_id == resource_id,
                    ResourcePermission.is_active == True,
                    Permission.module == module,
                    Permission.is_active == True,
                    or_(
                        ResourcePermission.effective_from.is_(None),
                        ResourcePermission.effective_from <= current_time,
                    ),
                    or_(
                        ResourcePermission.effective_to.is_(None),
                        ResourcePermission.effective_to >= current_time,
                    ),
                )
            )
        )
        resource_perm = resource_perm_result.scalar_one_or_none()

        if resource_perm:
            # Check if the permission action satisfies the required action
            if self._action_satisfies(resource_perm.permission.action, action):
                return resource_perm.is_granted

        return None

    async def _audit_permission_check(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        result: str,
        reason: str,
        resource_type: str | None = None,
        resource_id: str | None = None,
    ):
        """Log permission check for auditing"""
        try:
            audit_log = AuditLog(
                user_id=user_id if user_id else None,
                action=AuditActionEnum.PERMISSION_CHECK,
                resource_type=resource_type,
                resource_id=resource_id,
                module=module,
                permission_checked=f"{module}.{action}",
                result=result,
                details=json.dumps({"reason": reason, "timestamp": datetime.utcnow().isoformat()}),
            )
            self.db.add(audit_log)
            await self.db.commit()
        except Exception as e:
            logger.error(f"Failed to log permission check: {str(e)}")
            await self.db.rollback()

    @cache_result(expire=CacheTTL.PERMISSION_CHECK, key_prefix="rbac:")
    async def get_user_effective_permissions(self, user_id: str) -> set[str]:
        """Get set of effective permissions for a user with caching"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")
        try:
            result = await self.db.execute(select(Employee).where(Employee.id == user_id))
            user = result.scalar_one_or_none()
            if not user:
                return set()

            permissions = await self._get_user_permissions(user)
            permission_strings = set()

            for perm_data in permissions:
                permission = perm_data["permission"]
                perm_str = f"{permission.module}.{permission.action}.{permission.scope}"
                permission_strings.add(perm_str)

            return permission_strings

        except Exception as e:
            logger.error(f"Failed to get user permissions: {str(e)}")
            return set()

    async def has_any_permission(self, user_id: str, module: ModuleEnum) -> bool:
        """Check if user has any permission for a module"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")
        try:
            result, _ = await self.check_permission(
                user_id, module, PermissionLevelEnum.READ, audit=False
            )
            return result
        except Exception:
            return False

    async def get_accessible_resources(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str,
    ) -> list[str]:
        """Get list of resource IDs that user can access"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")
        validate.validate_required_field(resource_type, "Resource Type")
        # This would need to be implemented based on specific business logic
        # and would likely involve querying the actual resource tables
        pass


class RBACService(BaseService[EmployeeRole]):
    """Service class for managing RBAC operations"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, EmployeeRole)
        self.cache_service = get_cache_service()
        self.permission_evaluator = PermissionEvaluator(db)

    async def assign_role_to_user(
        self,
        user_id: str,
        role_id: str,
        assigned_by: str,
        context_type: ContextTypeEnum | None = None,
        context_id: str | None = None,
        effective_from: datetime | None = None,
        effective_to: datetime | None = None,
    ) -> EmployeeRole:
        """Assign a role to a user"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")
        role_id = validate.validate_uuid(role_id, "Role ID")
        assigned_by = validate.validate_uuid(assigned_by, "Assigned By")
        if context_id:
            context_id = validate.validate_uuid(context_id, "Context ID")
        try:
            # Check if assignment already exists
            existing_result = await self.db.execute(
                select(EmployeeRole).where(
                    and_(
                        EmployeeRole.user_id == user_id,
                        EmployeeRole.role_id == role_id,
                        EmployeeRole.context_type == context_type,
                        EmployeeRole.context_id == context_id,
                        EmployeeRole.is_active == True,
                    )
                )
            )
            existing = existing_result.scalar_one_or_none()

            if existing:
                raise ValueError("Role already assigned to user in this context")

            user_role = EmployeeRole(
                user_id=user_id,
                role_id=role_id,
                context_type=context_type,
                context_id=context_id,
                effective_from=effective_from,
                effective_to=effective_to,
                assigned_by=assigned_by,
                is_active=True,
            )

            self.db.add(user_role)
            await self.db.commit()

            # Invalidate user permission cache
            await self._invalidate_user_permission_cache(user_id)

            # Audit log
            await self._audit_role_assignment(user_id, role_id, assigned_by, "ASSIGNED")

            return user_role

        except Exception as e:
            await self.db.rollback()
            raise e

    async def revoke_role_from_user(
        self,
        user_id: str,
        role_id: str,
        revoked_by: str,
        context_type: ContextTypeEnum | None = None,
        context_id: str | None = None,
    ):
        """Revoke a role from a user"""
        # Validate inputs
        user_id = validate.validate_uuid(user_id, "User ID")
        role_id = validate.validate_uuid(role_id, "Role ID")
        revoked_by = validate.validate_uuid(revoked_by, "Revoked By")
        if context_id:
            context_id = validate.validate_uuid(context_id, "Context ID")
        try:
            user_role_result = await self.db.execute(
                select(EmployeeRole).where(
                    and_(
                        EmployeeRole.user_id == user_id,
                        EmployeeRole.role_id == role_id,
                        EmployeeRole.context_type == context_type,
                        EmployeeRole.context_id == context_id,
                        EmployeeRole.is_active == True,
                    )
                )
            )
            user_role = user_role_result.scalar_one_or_none()

            if not user_role:
                raise ValueError("Role assignment not found")

            user_role.is_active = False
            user_role.revoked_at = datetime.utcnow()
            user_role.revoked_by = revoked_by

            await self.db.commit()

            # Invalidate user permission cache
            await self._invalidate_user_permission_cache(user_id)

            # Audit log
            await self._audit_role_assignment(user_id, role_id, revoked_by, "REVOKED")

        except Exception as e:
            await self.db.rollback()
            raise e

    async def _audit_role_assignment(self, user_id: str, role_id: str, actor_id: str, action: str):
        """Log role assignment/revocation for auditing"""
        try:
            audit_log = AuditLog(
                user_id=actor_id,
                action=(
                    AuditActionEnum.ROLE_ASSIGNED
                    if action == "ASSIGNED"
                    else AuditActionEnum.ROLE_REVOKED
                ),
                resource_type="user_role",
                resource_id=f"{user_id}-{role_id}",
                details=json.dumps(
                    {
                        "target_user_id": user_id,
                        "role_id": role_id,
                        "action": action,
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                ),
            )
            self.db.add(audit_log)
            await self.db.commit()
        except Exception as e:
            logger.error(f"Failed to log role assignment: {str(e)}")
            await self.db.rollback()

    async def _invalidate_user_permission_cache(self, user_id: str):
        """Invalidate permission cache for a specific user"""
        cache_patterns = [
            f"rbac:*get_user_effective_permissions*{user_id}*",
            f"rbac:*check_permission*{user_id}*",
            f"rbac:*has_any_permission*{user_id}*",
        ]

        for pattern in cache_patterns:
            await self.cache_service.delete_pattern(pattern)
            logger.debug(f"Invalidated permission cache pattern: {pattern}")
