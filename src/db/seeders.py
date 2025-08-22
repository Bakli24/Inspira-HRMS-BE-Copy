import logging

from sqlalchemy import and_
from sqlalchemy.orm import Session

from src.core.enums import (
    ModuleEnum,
    PermissionLevelEnum,
    PermissionScopeEnum,
    RoleTypeEnum,
    UserStatusEnum,
)
from src.core.security import get_password_hash
from src.models.rbac import Department, Permission, Role, RolePermission, User

logger = logging.getLogger(__name__)


class RBACSeeder:
    """Seeder class for RBAC system initialization"""

    def __init__(self, db: Session):
        self.db = db

    def seed_all(self):
        """Seed all RBAC components"""
        try:
            logger.info("Starting RBAC system seeding...")

            # Seed in order of dependencies
            self.seed_departments()
            self.seed_permissions()
            self.seed_roles()
            self.seed_role_permissions()
            self.seed_admin_user()

            self.db.commit()
            logger.info("RBAC system seeding completed successfully")

        except Exception as e:
            logger.error(f"RBAC seeding failed: {str(e)}")
            self.db.rollback()
            raise e

    def seed_departments(self):
        """Seed basic department structure"""
        departments_data = [
            {
                "name": "Human Resources",
                "code": "HR",
                "description": "Human Resources Department",
            },
            {
                "name": "Information Technology",
                "code": "IT",
                "description": "Information Technology Department",
            },
            {"name": "Finance", "code": "FIN", "description": "Finance Department"},
            {
                "name": "Operations",
                "code": "OPS",
                "description": "Operations Department",
            },
            {
                "name": "Administration",
                "code": "ADMIN",
                "description": "Administration Department",
            },
        ]

        for dept_data in departments_data:
            existing = (
                self.db.query(Department)
                .filter(Department.code == dept_data["code"])
                .first()
            )
            if not existing:
                department = Department(**dept_data)
                self.db.add(department)
                logger.info(f"Created department: {dept_data['name']}")

    def seed_permissions(self):
        """Seed all system permissions"""
        permissions_data = self._get_permissions_data()

        for perm_data in permissions_data:
            existing = (
                self.db.query(Permission)
                .filter(Permission.name == perm_data["name"])
                .first()
            )
            if not existing:
                permission = Permission(**perm_data)
                self.db.add(permission)
                logger.info(f"Created permission: {perm_data['name']}")

    def seed_roles(self):
        """Seed system roles"""
        roles_data = self._get_roles_data()

        for role_data in roles_data:
            existing = (
                self.db.query(Role).filter(Role.name == role_data["name"]).first()
            )
            if not existing:
                role = Role(**role_data)
                self.db.add(role)
                logger.info(f"Created role: {role_data['name']}")

    def seed_role_permissions(self):
        """Assign permissions to roles based on business requirements"""
        role_permission_mappings = self._get_role_permission_mappings()

        for role_name, permission_names in role_permission_mappings.items():
            role = self.db.query(Role).filter(Role.name == role_name).first()
            if not role:
                logger.warning(f"Role not found: {role_name}")
                continue

            for permission_name in permission_names:
                permission = (
                    self.db.query(Permission)
                    .filter(Permission.name == permission_name)
                    .first()
                )
                if not permission:
                    logger.warning(f"Permission not found: {permission_name}")
                    continue

                # Check if assignment already exists
                existing = (
                    self.db.query(RolePermission)
                    .filter(
                        and_(
                            RolePermission.role_id == role.id,
                            RolePermission.permission_id == permission.id,
                            RolePermission.is_active == True,
                        )
                    )
                    .first()
                )

                if not existing:
                    role_permission = RolePermission(
                        role_id=role.id,
                        permission_id=permission.id,
                        is_granted=True,
                        is_active=True,
                    )
                    self.db.add(role_permission)
                    logger.info(
                        f"Assigned permission '{permission_name}' to role '{role_name}'"
                    )

    def seed_admin_user(self):
        """Create default super admin user"""
        admin_email = "admin@inspirahrms.com"
        existing = self.db.query(User).filter(User.email == admin_email).first()

        if not existing:
            # Get HR department
            hr_dept = self.db.query(Department).filter(Department.code == "HR").first()

            admin_user = User(
                employee_id="EMP001",
                email=admin_email,
                username="superadmin",
                full_name="Super Administrator",
                password_hash=get_password_hash("admin123"),  # Change in production
                status=UserStatusEnum.ACTIVE,
                department_id=hr_dept.id if hr_dept else None,
            )

            self.db.add(admin_user)
            self.db.flush()  # Get the user ID

            # Assign SUPER_ADMIN role
            super_admin_role = (
                self.db.query(Role).filter(Role.name == "super_admin").first()
            )
            if super_admin_role:
                from src.models.rbac import UserRole

                user_role = UserRole(
                    user_id=admin_user.id,
                    role_id=super_admin_role.id,
                    is_active=True,
                    is_primary=True,
                )
                self.db.add(user_role)
                logger.info("Created super admin user and assigned role")

    def _get_permissions_data(self) -> list[dict]:
        """Generate comprehensive permissions data"""
        permissions = []

        # Define permission templates for each module
        modules_config = {
            ModuleEnum.LEAVES: {
                "actions": [
                    PermissionLevelEnum.READ,
                    PermissionLevelEnum.READ_WRITE,
                    PermissionLevelEnum.APPROVE,
                ],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.PUNCH: {
                "actions": [PermissionLevelEnum.READ, PermissionLevelEnum.READ_WRITE],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.SHIFT: {
                "actions": [PermissionLevelEnum.READ, PermissionLevelEnum.READ_WRITE],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.EMPLOYEE: {
                "actions": [
                    PermissionLevelEnum.READ,
                    PermissionLevelEnum.READ_WRITE,
                    PermissionLevelEnum.DELETE,
                ],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.DEPARTMENT: {
                "actions": [
                    PermissionLevelEnum.READ,
                    PermissionLevelEnum.READ_WRITE,
                    PermissionLevelEnum.DELETE,
                ],
                "scopes": [
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.PROJECT: {
                "actions": [
                    PermissionLevelEnum.READ,
                    PermissionLevelEnum.READ_WRITE,
                    PermissionLevelEnum.DELETE,
                ],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.REGULARIZATION: {
                "actions": [
                    PermissionLevelEnum.READ,
                    PermissionLevelEnum.READ_WRITE,
                    PermissionLevelEnum.APPROVE,
                ],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.COMP_OFF: {
                "actions": [
                    PermissionLevelEnum.READ,
                    PermissionLevelEnum.READ_WRITE,
                    PermissionLevelEnum.APPROVE,
                ],
                "scopes": [
                    PermissionScopeEnum.SELF,
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.REPORTS: {
                "actions": [PermissionLevelEnum.READ],
                "scopes": [
                    PermissionScopeEnum.TEAM,
                    PermissionScopeEnum.DEPARTMENT,
                    PermissionScopeEnum.ORGANIZATION,
                ],
            },
            ModuleEnum.SETTINGS: {
                "actions": [PermissionLevelEnum.READ, PermissionLevelEnum.ADMIN],
                "scopes": [PermissionScopeEnum.ORGANIZATION],
            },
        }

        # Generate permissions for each module-action-scope combination
        for module, config in modules_config.items():
            for action in config["actions"]:
                for scope in config["scopes"]:
                    name = f"{module.value}_{action.value}_{scope.value}".lower()
                    display_name = f"{module.value.title()} - {action.value.replace('_', ' ').title()} ({scope.value.title()})"
                    description = f"Permission to {action.value.lower().replace('_', ' ')} {module.value} with {scope.value.lower()} scope"

                    permissions.append(
                        {
                            "name": name,
                            "display_name": display_name,
                            "description": description,
                            "module": module,
                            "action": action,
                            "scope": scope,
                            "is_system_permission": True,
                            "is_active": True,
                        }
                    )

        return permissions

    def _get_roles_data(self) -> list[dict]:
        """Define system roles"""
        return [
            {
                "name": "employee",
                "display_name": "Employee",
                "description": "Basic employee role with self-service capabilities",
                "role_type": RoleTypeEnum.EMPLOYEE,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "team_lead",
                "display_name": "Team Lead",
                "description": "Team leader with team management capabilities",
                "role_type": RoleTypeEnum.TEAM_LEAD,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "manager",
                "display_name": "Manager",
                "description": "Manager with department oversight capabilities",
                "role_type": RoleTypeEnum.MANAGER,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "department_head",
                "display_name": "Department Head",
                "description": "Department head with full department management",
                "role_type": RoleTypeEnum.DEPARTMENT_HEAD,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "hr_executive",
                "display_name": "HR Executive",
                "description": "HR executive with employee management capabilities",
                "role_type": RoleTypeEnum.HR,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "hr_manager",
                "display_name": "HR Manager",
                "description": "HR manager with full HR management capabilities",
                "role_type": RoleTypeEnum.HR_MANAGER,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "admin",
                "display_name": "Administrator",
                "description": "System administrator with administrative privileges",
                "role_type": RoleTypeEnum.ADMIN,
                "is_system_role": True,
                "is_active": True,
            },
            {
                "name": "super_admin",
                "display_name": "Super Administrator",
                "description": "Super administrator with full system access",
                "role_type": RoleTypeEnum.SUPER_ADMIN,
                "is_system_role": True,
                "is_active": True,
            },
        ]

    def _get_role_permission_mappings(self) -> dict[str, list[str]]:
        """Define role-permission mappings based on business requirements"""
        return {
            "employee": [
                # Self-service permissions
                "leaves_read_self",
                "leaves_read_write_self",
                "punch_read_self",
                "punch_read_write_self",
                "shift_read_self",
                "employee_read_self",
                "regularization_read_self",
                "regularization_read_write_self",
                "comp_off_read_self",
                "comp_off_read_write_self",
                "project_read_self",
            ],
            "team_lead": [
                # Include employee permissions
                *[
                    "leaves_read_self",
                    "leaves_read_write_self",
                    "punch_read_self",
                    "punch_read_write_self",
                    "shift_read_self",
                    "employee_read_self",
                    "regularization_read_self",
                    "regularization_read_write_self",
                    "comp_off_read_self",
                    "comp_off_read_write_self",
                    "project_read_self",
                ],
                # Team management permissions
                "leaves_read_team",
                "leaves_approve_team",
                "punch_read_team",
                "shift_read_team",
                "shift_read_write_team",
                "employee_read_team",
                "regularization_read_team",
                "regularization_approve_team",
                "comp_off_read_team",
                "comp_off_approve_team",
                "project_read_team",
                "project_read_write_team",
                "reports_read_team",
            ],
            "manager": [
                # Include team lead permissions (simplified for brevity)
                *[
                    "leaves_read_self",
                    "leaves_read_write_self",
                    "leaves_read_team",
                    "leaves_approve_team",
                    "punch_read_self",
                    "punch_read_write_self",
                    "punch_read_team",
                    "shift_read_self",
                    "shift_read_team",
                    "shift_read_write_team",
                    "employee_read_self",
                    "employee_read_team",
                    "regularization_read_self",
                    "regularization_read_write_self",
                    "regularization_read_team",
                    "regularization_approve_team",
                    "comp_off_read_self",
                    "comp_off_read_write_self",
                    "comp_off_read_team",
                    "comp_off_approve_team",
                    "project_read_self",
                    "project_read_team",
                    "project_read_write_team",
                    "reports_read_team",
                ],
                # Department management permissions
                "leaves_read_department",
                "leaves_read_write_department",
                "punch_read_department",
                "shift_read_department",
                "employee_read_department",
                "regularization_read_department",
                "comp_off_read_department",
                "reports_read_department",
            ],
            "department_head": [
                # Include manager permissions (simplified)
                *[
                    "leaves_read_self",
                    "leaves_read_write_self",
                    "leaves_read_team",
                    "leaves_approve_team",
                    "leaves_read_department",
                    "leaves_read_write_department",
                    "punch_read_self",
                    "punch_read_write_self",
                    "punch_read_team",
                    "punch_read_department",
                    "shift_read_self",
                    "shift_read_team",
                    "shift_read_write_team",
                    "shift_read_department",
                    "employee_read_self",
                    "employee_read_team",
                    "employee_read_department",
                    "regularization_read_self",
                    "regularization_read_write_self",
                    "regularization_read_team",
                    "regularization_approve_team",
                    "regularization_read_department",
                    "comp_off_read_self",
                    "comp_off_read_write_self",
                    "comp_off_read_team",
                    "comp_off_approve_team",
                    "comp_off_read_department",
                    "project_read_self",
                    "project_read_team",
                    "project_read_write_team",
                    "reports_read_team",
                    "reports_read_department",
                ],
                # Full department permissions
                "leaves_approve_department",
                "shift_read_write_department",
                "employee_read_write_department",
                "regularization_approve_department",
                "comp_off_approve_department",
                "department_read_department",
                "department_read_write_department",
                "project_read_organization",
                "project_read_write_organization",
            ],
            "hr_executive": [
                # HR specific permissions
                "employee_read_organization",
                "employee_read_write_organization",
                "leaves_read_organization",
                "leaves_read_write_organization",
                "punch_read_organization",
                "shift_read_organization",
                "shift_read_write_organization",
                "regularization_read_organization",
                "comp_off_read_organization",
                "department_read_organization",
                "reports_read_organization",
            ],
            "hr_manager": [
                # Include HR executive permissions
                *[
                    "employee_read_organization",
                    "employee_read_write_organization",
                    "leaves_read_organization",
                    "leaves_read_write_organization",
                    "punch_read_organization",
                    "shift_read_organization",
                    "shift_read_write_organization",
                    "regularization_read_organization",
                    "comp_off_read_organization",
                    "department_read_organization",
                    "reports_read_organization",
                ],
                # Additional HR manager permissions
                "leaves_approve_organization",
                "employee_delete_organization",
                "department_read_write_organization",
                "regularization_approve_organization",
                "comp_off_approve_organization",
                "project_read_organization",
            ],
            "admin": [
                # Most permissions except super admin functions
                *[
                    "employee_read_organization",
                    "employee_read_write_organization",
                    "employee_delete_organization",
                    "leaves_read_organization",
                    "leaves_read_write_organization",
                    "leaves_approve_organization",
                    "punch_read_organization",
                    "punch_read_write_organization",
                    "shift_read_organization",
                    "shift_read_write_organization",
                    "regularization_read_organization",
                    "regularization_read_write_organization",
                    "regularization_approve_organization",
                    "comp_off_read_organization",
                    "comp_off_read_write_organization",
                    "comp_off_approve_organization",
                    "department_read_organization",
                    "department_read_write_organization",
                    "department_delete_organization",
                    "project_read_organization",
                    "project_read_write_organization",
                    "project_delete_organization",
                    "reports_read_organization",
                ],
                "settings_read_organization",
            ],
            "super_admin": [
                # All permissions - this would be dynamically assigned to include all system permissions
                # For brevity, including key ones manually
                *[
                    "employee_read_organization",
                    "employee_read_write_organization",
                    "employee_delete_organization",
                    "leaves_read_organization",
                    "leaves_read_write_organization",
                    "leaves_approve_organization",
                    "punch_read_organization",
                    "punch_read_write_organization",
                    "shift_read_organization",
                    "shift_read_write_organization",
                    "regularization_read_organization",
                    "regularization_read_write_organization",
                    "regularization_approve_organization",
                    "comp_off_read_organization",
                    "comp_off_read_write_organization",
                    "comp_off_approve_organization",
                    "department_read_organization",
                    "department_read_write_organization",
                    "department_delete_organization",
                    "project_read_organization",
                    "project_read_write_organization",
                    "project_delete_organization",
                    "reports_read_organization",
                    "settings_read_organization",
                    "settings_admin_organization",
                ]
            ],
        }


def seed_rbac_system(db: Session):
    """Main function to seed RBAC system"""
    seeder = RBACSeeder(db)
    seeder.seed_all()
    print("RBAC system seeded successfully!")


if __name__ == "__main__":
    # For direct execution
    from src.db.database import SessionLocal

    db = SessionLocal()
    try:
        seed_rbac_system(db)
    finally:
        db.close()
