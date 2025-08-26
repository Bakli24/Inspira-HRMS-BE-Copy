"""SSO Service for user provisioning and management"""

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.core.azure_auth import azure_validator
from src.core.config import get_settings
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role
from src.schemas.profile_schemas import ComprehensiveUserProfile

logger = logging.getLogger(__name__)
settings = get_settings()


class SSOService:
    """Service for handling SSO user provisioning and management"""

    def __init__(self, db: AsyncSession):
        self.db = db
        self.settings = get_settings()

    async def provision_user_from_sso(
        self, 
        sso_data: Dict[str, Any]
    ) -> Tuple[Employee, bool]:
        """
        Create or update user from SSO data
        
        Args:
            sso_data: User data from Azure AD token
            
        Returns:
            Tuple of (Employee, is_new_user)
        """
        
        work_email = sso_data.get("work_email")
        azure_ad_object_id = sso_data.get("azure_ad_object_id")
        
        if not work_email or not azure_ad_object_id:
            raise ValueError("Missing required SSO data: work_email or azure_ad_object_id")

        # First, try to find existing user by Azure AD object ID
        result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(Employee.azure_ad_object_id == azure_ad_object_id)
        )
        existing_user = result.scalar_one_or_none()

        # If not found by Azure AD ID, try by email
        if not existing_user:
            result = await self.db.execute(
                select(Employee)
                .options(selectinload(Employee.department))
                .where(
                    and_(
                        Employee.email == work_email,
                        Employee.is_active == True
                    )
                )
            )
            existing_user = result.scalar_one_or_none()

        if existing_user:
            # Update existing user with SSO data
            user = await self._update_existing_user_with_sso(existing_user, sso_data)
            return user, False
        else:
            # Create new user if auto-provisioning is enabled
            if not self.settings.sso_auto_provisioning:
                raise ValueError("Auto-provisioning is disabled and user not found")
            
            user = await self._create_new_user_from_sso(sso_data)
            return user, True

    async def _update_existing_user_with_sso(
        self, 
        user: Employee, 
        sso_data: Dict[str, Any]
    ) -> Employee:
        """Update existing user with SSO data"""
        
        # Update SSO-related fields
        user.azure_ad_object_id = sso_data.get("azure_ad_object_id")
        user.auth_method = "azure_ad"
        user.sso_groups = sso_data.get("sso_groups", [])
        user.last_login = datetime.utcnow()
        
        # Update basic info if not set or if SSO data is more complete
        if sso_data.get("first_name") and not user.first_name:
            user.first_name = sso_data["first_name"]
        
        if sso_data.get("last_name") and not user.last_name:
            user.last_name = sso_data["last_name"]
        
        if sso_data.get("display_name") and not user.preferred_name:
            user.preferred_name = sso_data["display_name"]

        # Ensure user is system user and active for SSO login
        user.is_system_user = True
        user.is_active = True
        
        # Update role assignments based on SSO groups
        await self._update_user_roles_from_sso(user, sso_data.get("sso_groups", []))
        
        await self.db.commit()
        await self.db.refresh(user)
        
        logger.info(f"Updated existing user {user.email} with SSO data")
        return user

    async def _create_new_user_from_sso(self, sso_data: Dict[str, Any]) -> Employee:
        """Create new user from SSO data"""
        
        # Generate employee ID (you might want to customize this logic)
        employee_id = f"SSO{str(uuid4())[:8].upper()}"
        
        # Ensure email is unique
        work_email = sso_data["work_email"]
        existing_count = await self.db.execute(
            select(Employee).where(Employee.email == work_email)
        )
        if existing_count.scalar_one_or_none():
            raise ValueError(f"User with email {work_email} already exists")

        # Create new employee
        new_user = Employee(
            id=uuid4(),
            employee_id=employee_id,
            username=work_email.split("@")[0],  # Use email prefix as username
            email=work_email,
            first_name=sso_data.get("first_name", ""),
            last_name=sso_data.get("last_name", ""),
            preferred_name=sso_data.get("display_name", ""),
            
            # SSO specific fields
            azure_ad_object_id=sso_data["azure_ad_object_id"],
            auth_method="azure_ad",
            sso_groups=sso_data.get("sso_groups", []),
            
            # System flags
            is_system_user=True,
            is_active=True,
            is_password_set=False,  # No password needed for SSO users
            
            # Default employment info
            date_joined=datetime.utcnow().date(),
            last_login=datetime.utcnow(),
        )

        self.db.add(new_user)
        await self.db.flush()  # Get the user ID
        
        # Assign roles based on SSO groups
        await self._update_user_roles_from_sso(new_user, sso_data.get("sso_groups", []))
        
        await self.db.commit()
        await self.db.refresh(new_user)
        
        logger.info(f"Created new user {new_user.email} from SSO data")
        return new_user

    async def _update_user_roles_from_sso(
        self, 
        user: Employee, 
        sso_groups: List[str]
    ) -> None:
        """Update user roles based on SSO groups"""
        
        # Map SSO groups to internal roles
        mapped_roles = azure_validator.map_groups_to_roles(sso_groups)
        
        # Update user permission flags based on roles
        user.is_admin = "admin" in mapped_roles
        user.is_hr = "hr" in mapped_roles or "admin" in mapped_roles
        user.is_manager = "manager" in mapped_roles or "hr" in mapped_roles or "admin" in mapped_roles
        
        # Get role objects from database
        roles_result = await self.db.execute(
            select(Role).where(Role.name.in_(mapped_roles))
        )
        roles = roles_result.scalars().all()
        
        if not roles:
            # If no matching roles found, assign default employee role
            default_role_result = await self.db.execute(
                select(Role).where(Role.name == self.settings.sso_default_role)
            )
            default_role = default_role_result.scalar_one_or_none()
            if default_role:
                roles = [default_role]

        # Remove existing role assignments
        await self.db.execute(
            select(EmployeeRole).where(EmployeeRole.employee_id == user.id)
        )

        # Add new role assignments
        for role in roles:
            employee_role = EmployeeRole(
                employee_id=user.id,
                role_id=role.id,
                assigned_at=datetime.utcnow(),
                is_active=True
            )
            self.db.add(employee_role)

        logger.info(f"Updated roles for user {user.email}: {[r.name for r in roles]}")

    async def get_user_by_azure_id(self, azure_ad_object_id: str) -> Optional[Employee]:
        """Get user by Azure AD object ID"""
        
        result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(
                and_(
                    Employee.azure_ad_object_id == azure_ad_object_id,
                    Employee.is_active == True
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_user_by_email(self, email: str) -> Optional[Employee]:
        """Get user by email"""
        
        result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(
                and_(
                    Employee.email == email,
                    Employee.is_active == True
                )
            )
        )
        return result.scalar_one_or_none()

    async def validate_sso_user_access(self, user: Employee) -> bool:
        """Validate if SSO user has access to the system"""
        
        # Check if user is active and is a system user
        if not user.is_active or not user.is_system_user:
            return False
            
        # Check if user has Azure AD auth method
        if user.auth_method != "azure_ad":
            return False
            
        return True

    async def sync_user_groups_from_azure(
        self, 
        user: Employee, 
        access_token: str
    ) -> List[str]:
        """Sync user's group memberships from Azure AD"""
        
        try:
            # Get fresh group data from Azure AD
            groups = await azure_validator.get_user_groups(
                access_token, 
                user.azure_ad_object_id
            )
            
            # Update user's SSO groups
            user.sso_groups = groups
            
            # Update roles based on new groups
            await self._update_user_roles_from_sso(user, groups)
            
            await self.db.commit()
            
            logger.info(f"Synced groups for user {user.email}: {groups}")
            return groups
            
        except Exception as e:
            logger.error(f"Failed to sync groups for user {user.email}: {str(e)}")
            return user.sso_groups or []

    def prepare_user_response_data(self, user: Employee) -> Dict[str, Any]:
        """Prepare user data for API response"""
        
        return {
            "id": str(user.id),
            "work_email": user.email,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "display_name": user.preferred_name or user.full_name,
            "roles": self._get_user_roles_list(user),
            "auth_method": user.auth_method,
            "is_admin": user.is_admin,
            "is_hr": user.is_hr,
            "is_manager": user.is_manager,
            "department": user.department.name if user.department else None,
            "employee_id": user.employee_id,
            "last_login": user.last_login.isoformat() if user.last_login else None,
        }

    def _get_user_roles_list(self, user: Employee) -> List[str]:
        """Get list of role names for user"""
        
        roles = []
        if user.is_admin:
            roles.append("admin")
        if user.is_hr:
            roles.append("hr")
        if user.is_manager:
            roles.append("manager")
        
        # Always include employee role
        if "employee" not in roles:
            roles.append("employee")
            
        return roles