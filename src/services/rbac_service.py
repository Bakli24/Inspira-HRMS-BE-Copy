from typing import Optional, List, Dict, Any, Set, Tuple
from datetime import datetime
import json
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from functools import lru_cache
import logging

from src.models.rbac import (
    User, Role, Permission, UserRole, RolePermission, 
    ResourcePermission, AuditLog, Department
)
from src.core.enums import (
    ModuleEnum, PermissionLevelEnum, PermissionScopeEnum, 
    AuditActionEnum, ContextTypeEnum
)

logger = logging.getLogger(__name__)


class PermissionEvaluator:
    """Core service for evaluating user permissions"""

    def __init__(self, db: Session):
        self.db = db

    def check_permission(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        audit: bool = True
    ) -> Tuple[bool, str]:
        """
        Check if a user has permission to perform an action on a resource
        
        Returns:
            Tuple[bool, str]: (has_permission, reason)
        """
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user or user.status != "ACTIVE":
                reason = "User not found or inactive"
                if audit:
                    self._audit_permission_check(user_id, module, action, "DENIED", reason, resource_type, resource_id)
                return False, reason

            # Check direct resource permissions first
            if resource_type and resource_id:
                resource_permission = self._check_resource_permission(
                    user_id, module, action, resource_type, resource_id
                )
                if resource_permission is not None:
                    result = "GRANTED" if resource_permission else "DENIED"
                    reason = f"Resource permission: {result}"
                    if audit:
                        self._audit_permission_check(user_id, module, action, result, reason, resource_type, resource_id)
                    return resource_permission, reason

            # Get user's effective permissions through roles
            permissions = self._get_user_permissions(user)
            
            # Find matching permissions
            matching_permissions = self._find_matching_permissions(
                permissions, module, action, resource_type, resource_id
            )

            if not matching_permissions:
                reason = f"No matching permission found for {module}.{action}"
                if audit:
                    self._audit_permission_check(user_id, module, action, "DENIED", reason, resource_type, resource_id)
                return False, reason

            # Evaluate permissions considering scope and context
            has_permission, reason = self._evaluate_permissions(
                user, matching_permissions, module, action, resource_type, resource_id, context
            )

            result = "GRANTED" if has_permission else "DENIED"
            if audit:
                self._audit_permission_check(user_id, module, action, result, reason, resource_type, resource_id)
                
            return has_permission, reason

        except Exception as e:
            logger.error(f"Permission check failed: {str(e)}")
            reason = f"Permission check error: {str(e)}"
            if audit:
                self._audit_permission_check(user_id, module, action, "ERROR", reason, resource_type, resource_id)
            return False, reason

    def _get_user_permissions(self, user: User) -> List[Dict[str, Any]]:
        """Get all effective permissions for a user through their roles"""
        permissions = []
        current_time = datetime.utcnow()

        # Get active roles for the user
        user_roles = self.db.query(UserRole).join(Role).filter(
            and_(
                UserRole.user_id == user.id,
                UserRole.is_active == True,
                Role.is_active == True,
                or_(
                    UserRole.effective_from.is_(None),
                    UserRole.effective_from <= current_time
                ),
                or_(
                    UserRole.effective_to.is_(None),
                    UserRole.effective_to >= current_time
                )
            )
        ).all()

        # For each role, get its permissions
        for user_role in user_roles:
            role_permissions = self.db.query(RolePermission).join(Permission).filter(
                and_(
                    RolePermission.role_id == user_role.role_id,
                    RolePermission.is_active == True,
                    RolePermission.is_granted == True,
                    Permission.is_active == True,
                    or_(
                        RolePermission.effective_from.is_(None),
                        RolePermission.effective_from <= current_time
                    ),
                    or_(
                        RolePermission.effective_to.is_(None),
                        RolePermission.effective_to >= current_time
                    )
                )
            ).all()

            for role_perm in role_permissions:
                perm_data = {
                    'permission': role_perm.permission,
                    'role': user_role.role,
                    'user_role_context': user_role.context_type,
                    'user_role_context_id': user_role.context_id,
                    'restrictions': role_perm.context_restrictions,
                    'is_inherited': role_perm.is_inherited
                }
                permissions.append(perm_data)

        return permissions

    def _find_matching_permissions(
        self, 
        permissions: List[Dict[str, Any]], 
        module: ModuleEnum, 
        action: PermissionLevelEnum,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Find permissions that match the requested module and action"""
        matching = []
        
        for perm_data in permissions:
            permission = perm_data['permission']
            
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

    def _action_satisfies(self, granted_action: PermissionLevelEnum, required_action: PermissionLevelEnum) -> bool:
        """Check if granted action satisfies required action based on hierarchy"""
        action_hierarchy = {
            PermissionLevelEnum.READ: 1,
            PermissionLevelEnum.READ_WRITE: 2,
            PermissionLevelEnum.DELETE: 3,
            PermissionLevelEnum.APPROVE: 4,
            PermissionLevelEnum.ADMIN: 5
        }
        
        granted_level = action_hierarchy.get(granted_action, 0)
        required_level = action_hierarchy.get(required_action, 0)
        
        return granted_level >= required_level

    def _evaluate_permissions(
        self,
        user: User,
        matching_permissions: List[Dict[str, Any]],
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: Optional[str],
        resource_id: Optional[str],
        context: Optional[Dict[str, Any]]
    ) -> Tuple[bool, str]:
        """Evaluate if any of the matching permissions grant access"""
        
        for perm_data in matching_permissions:
            permission = perm_data['permission']
            
            # Check scope-based access
            scope_granted, scope_reason = self._check_scope_access(
                user, permission.scope, resource_type, resource_id, context, perm_data
            )
            
            if scope_granted:
                return True, f"Permission granted via {permission.scope} scope: {scope_reason}"
                
        return False, "No permissions grant access to this resource"

    def _check_scope_access(
        self,
        user: User,
        scope: PermissionScopeEnum,
        resource_type: Optional[str],
        resource_id: Optional[str],
        context: Optional[Dict[str, Any]],
        perm_data: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """Check if user has access based on permission scope"""
        
        if scope == PermissionScopeEnum.ALL:
            return True, "Global access"
            
        if scope == PermissionScopeEnum.SELF:
            return self._check_self_access(user, resource_type, resource_id, context)
            
        if scope == PermissionScopeEnum.TEAM:
            return self._check_team_access(user, resource_type, resource_id, context)
            
        if scope == PermissionScopeEnum.DEPARTMENT:
            return self._check_department_access(user, resource_type, resource_id, context)
            
        if scope == PermissionScopeEnum.ORGANIZATION:
            return self._check_organization_access(user, resource_type, resource_id, context)
            
        return False, f"Unknown scope: {scope}"

    def _check_self_access(
        self, 
        user: User, 
        resource_type: Optional[str], 
        resource_id: Optional[str], 
        context: Optional[Dict[str, Any]]
    ) -> Tuple[bool, str]:
        """Check if user can access their own resources"""
        if not resource_id:
            return True, "Self access granted - no specific resource"
            
        # Check if the resource belongs to the user
        if context and context.get('owner_id') == str(user.id):
            return True, "Self access granted - user owns resource"
            
        if context and context.get('user_id') == str(user.id):
            return True, "Self access granted - resource is user's own"
            
        # For employee module, check if accessing own employee record
        if resource_type == "employee" and resource_id == str(user.id):
            return True, "Self access granted - own employee record"
            
        return False, "Resource does not belong to user"

    def _check_team_access(
        self, 
        user: User, 
        resource_type: Optional[str], 
        resource_id: Optional[str], 
        context: Optional[Dict[str, Any]]
    ) -> Tuple[bool, str]:
        """Check if user can access team resources (direct reports)"""
        
        # First check self access
        self_access, self_reason = self._check_self_access(user, resource_type, resource_id, context)
        if self_access:
            return True, self_reason
            
        # Check if resource owner is a direct report
        if context and context.get('owner_id'):
            subordinate = self.db.query(User).filter(
                and_(
                    User.id == context['owner_id'],
                    User.manager_id == user.id,
                    User.status == "ACTIVE"
                )
            ).first()
            
            if subordinate:
                return True, "Team access granted - resource owner is direct report"
                
        return False, "Resource owner is not in user's team"

    def _check_department_access(
        self, 
        user: User, 
        resource_type: Optional[str], 
        resource_id: Optional[str], 
        context: Optional[Dict[str, Any]]
    ) -> Tuple[bool, str]:
        """Check if user can access department resources"""
        
        # First check team access
        team_access, team_reason = self._check_team_access(user, resource_type, resource_id, context)
        if team_access:
            return True, team_reason
            
        if not user.department_id:
            return False, "User not assigned to any department"
            
        # Check if resource owner is in same department
        if context and context.get('owner_id'):
            owner = self.db.query(User).filter(User.id == context['owner_id']).first()
            if owner and owner.department_id == user.department_id:
                return True, "Department access granted - same department"
                
        # Check if resource is department-specific
        if context and context.get('department_id') == str(user.department_id):
            return True, "Department access granted - department resource"
            
        return False, "Resource not in user's department"

    def _check_organization_access(
        self, 
        user: User, 
        resource_type: Optional[str], 
        resource_id: Optional[str], 
        context: Optional[Dict[str, Any]]
    ) -> Tuple[bool, str]:
        """Check organization-wide access"""
        
        # First check department access
        dept_access, dept_reason = self._check_department_access(user, resource_type, resource_id, context)
        if dept_access:
            return True, dept_reason
            
        # Organization access typically granted to senior roles
        return True, "Organization access granted"

    def _check_resource_permission(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: str,
        resource_id: str
    ) -> Optional[bool]:
        """Check direct resource-specific permissions"""
        current_time = datetime.utcnow()
        
        resource_perm = self.db.query(ResourcePermission).join(Permission).filter(
            and_(
                ResourcePermission.user_id == user_id,
                ResourcePermission.resource_type == resource_type,
                ResourcePermission.resource_id == resource_id,
                ResourcePermission.is_active == True,
                Permission.module == module,
                Permission.is_active == True,
                or_(
                    ResourcePermission.effective_from.is_(None),
                    ResourcePermission.effective_from <= current_time
                ),
                or_(
                    ResourcePermission.effective_to.is_(None),
                    ResourcePermission.effective_to >= current_time
                )
            )
        ).first()
        
        if resource_perm:
            # Check if the permission action satisfies the required action
            if self._action_satisfies(resource_perm.permission.action, action):
                return resource_perm.is_granted
                
        return None

    def _audit_permission_check(
        self,
        user_id: str,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        result: str,
        reason: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None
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
                details=json.dumps({
                    "reason": reason,
                    "timestamp": datetime.utcnow().isoformat()
                })
            )
            self.db.add(audit_log)
            self.db.commit()
        except Exception as e:
            logger.error(f"Failed to log permission check: {str(e)}")
            self.db.rollback()

    @lru_cache(maxsize=1000)
    def get_user_effective_permissions(self, user_id: str) -> Set[str]:
        """Get cached set of effective permissions for a user"""
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if not user:
                return set()
                
            permissions = self._get_user_permissions(user)
            permission_strings = set()
            
            for perm_data in permissions:
                permission = perm_data['permission']
                perm_str = f"{permission.module}.{permission.action}.{permission.scope}"
                permission_strings.add(perm_str)
                
            return permission_strings
            
        except Exception as e:
            logger.error(f"Failed to get user permissions: {str(e)}")
            return set()

    def clear_user_permission_cache(self, user_id: str):
        """Clear permission cache for a specific user"""
        cache_info = self.get_user_effective_permissions.cache_info()
        self.get_user_effective_permissions.cache_clear()
        logger.info(f"Cleared permission cache for user {user_id}. Cache stats: {cache_info}")

    def has_any_permission(self, user_id: str, module: ModuleEnum) -> bool:
        """Check if user has any permission for a module"""
        try:
            result, _ = self.check_permission(
                user_id, module, PermissionLevelEnum.READ, audit=False
            )
            return result
        except Exception:
            return False

    def get_accessible_resources(
        self, 
        user_id: str, 
        module: ModuleEnum, 
        action: PermissionLevelEnum,
        resource_type: str
    ) -> List[str]:
        """Get list of resource IDs that user can access"""
        # This would need to be implemented based on specific business logic
        # and would likely involve querying the actual resource tables
        pass


class RBACService:
    """Service class for managing RBAC operations"""

    def __init__(self, db: Session):
        self.db = db
        self.permission_evaluator = PermissionEvaluator(db)

    def assign_role_to_user(
        self,
        user_id: str,
        role_id: str,
        assigned_by: str,
        context_type: Optional[ContextTypeEnum] = None,
        context_id: Optional[str] = None,
        effective_from: Optional[datetime] = None,
        effective_to: Optional[datetime] = None
    ) -> UserRole:
        """Assign a role to a user"""
        try:
            # Check if assignment already exists
            existing = self.db.query(UserRole).filter(
                and_(
                    UserRole.user_id == user_id,
                    UserRole.role_id == role_id,
                    UserRole.context_type == context_type,
                    UserRole.context_id == context_id,
                    UserRole.is_active == True
                )
            ).first()
            
            if existing:
                raise ValueError("Role already assigned to user in this context")
                
            user_role = UserRole(
                user_id=user_id,
                role_id=role_id,
                context_type=context_type,
                context_id=context_id,
                effective_from=effective_from,
                effective_to=effective_to,
                assigned_by=assigned_by,
                is_active=True
            )
            
            self.db.add(user_role)
            self.db.commit()
            
            # Clear permission cache
            self.permission_evaluator.clear_user_permission_cache(user_id)
            
            # Audit log
            self._audit_role_assignment(user_id, role_id, assigned_by, "ASSIGNED")
            
            return user_role
            
        except Exception as e:
            self.db.rollback()
            raise e

    def revoke_role_from_user(
        self,
        user_id: str,
        role_id: str,
        revoked_by: str,
        context_type: Optional[ContextTypeEnum] = None,
        context_id: Optional[str] = None
    ):
        """Revoke a role from a user"""
        try:
            user_role = self.db.query(UserRole).filter(
                and_(
                    UserRole.user_id == user_id,
                    UserRole.role_id == role_id,
                    UserRole.context_type == context_type,
                    UserRole.context_id == context_id,
                    UserRole.is_active == True
                )
            ).first()
            
            if not user_role:
                raise ValueError("Role assignment not found")
                
            user_role.is_active = False
            user_role.revoked_at = datetime.utcnow()
            user_role.revoked_by = revoked_by
            
            self.db.commit()
            
            # Clear permission cache
            self.permission_evaluator.clear_user_permission_cache(user_id)
            
            # Audit log
            self._audit_role_assignment(user_id, role_id, revoked_by, "REVOKED")
            
        except Exception as e:
            self.db.rollback()
            raise e

    def _audit_role_assignment(self, user_id: str, role_id: str, actor_id: str, action: str):
        """Log role assignment/revocation for auditing"""
        try:
            audit_log = AuditLog(
                user_id=actor_id,
                action=AuditActionEnum.ROLE_ASSIGNED if action == "ASSIGNED" else AuditActionEnum.ROLE_REVOKED,
                resource_type="user_role",
                resource_id=f"{user_id}-{role_id}",
                details=json.dumps({
                    "target_user_id": user_id,
                    "role_id": role_id,
                    "action": action,
                    "timestamp": datetime.utcnow().isoformat()
                })
            )
            self.db.add(audit_log)
            self.db.commit()
        except Exception as e:
            logger.error(f"Failed to log role assignment: {str(e)}")
            self.db.rollback()