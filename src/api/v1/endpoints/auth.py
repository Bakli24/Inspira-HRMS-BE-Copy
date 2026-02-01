import logging
from datetime import datetime, timedelta

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.dependencies.auth import get_current_admin_user, get_current_user

# SSO Authentication imports
from src.core.azure_auth import AzureADError, validate_azure_id_token
from src.core.config import get_settings
from src.core.enums import AuditActionEnum
from src.core.security import create_access_token, verify_password, verify_token
from src.db.database import get_async_session
from src.models.delegation import Delegation
from src.models.departments import Department
from src.models.employee import Employee, EmployeeRole
from src.models.location import Location
from src.models.rbac import Permission, Role, RolePermission
from src.models.shift import EmployeeShiftMapping, Shift
from src.schemas.profile_schemas import (
    ComprehensiveUserProfile,
    DepartmentInfo,
    GradeInfo,
    LocationInfo,
    ManagerInfo,
    ProjectInfo,
    RoleInfo,
    ShiftInfo,
)
from src.schemas.sso_schemas import (
    SSOCallbackRequest,
    SSOErrorResponse,
    SSOLoginRequest,
    SSOLoginResponse,
    UserProvisionRequest,
    UserProvisionResponse,
)
from src.services.audit_service import AuditService
from src.services.sso_service import SSOService
from src.utils.input_sanitizer import input_sanitizer
from src.utils.response_handler import APIResponse, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter()
security = HTTPBearer()
settings = get_settings()
logger = logging.getLogger(__name__)

# Rate limiter instance
limiter = Limiter(key_func=get_remote_address)


class LoginRequest(BaseModel):
    work_email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict


@router.post("/login", response_model=LoginResponse)
@limiter.limit("5 per minute")
@handle_service_errors("User login")  # Add decorator
async def login(
    request: Request,
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Authenticate user and return JWT token"""

    try:
        # ADD VALIDATION
        clean_email = validate.validate_email(login_data.work_email)

        # Also sanitize for extra security
        clean_email = input_sanitizer.sanitize_email(clean_email)
        if not clean_email:
            raise HTTPException(status_code=400, detail="Invalid email format")

        # Find user by work_email with department eager loading (case-insensitive)
        normalized_email = clean_email.lower().strip()
        result = await db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(
                and_(
                    func.lower(Employee.email) == normalized_email,
                    Employee.is_active == True,
                    Employee.is_system_user == True,  # Only system users can login
                )
            )
        )
        user = result.scalar_one_or_none()

        if not user:
            # Audit failed login attempt (user not found)
            audit_service = AuditService(db)
            await audit_service.log_authentication(
                employee_id=None,
                action=AuditActionEnum.LOGIN,
                result="FAILED",
                request=request,
                details={
                    "email": login_data.work_email,
                    "reason": "Invalid credentials or inactive account",
                },
            )

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials or inactive account",
            )

        # Verify password
        if not user.password_hash or not verify_password(login_data.password, user.password_hash):
            # Audit failed login attempt (invalid password)
            audit_service = AuditService(db)
            await audit_service.log_authentication(
                employee_id=str(user.id),
                action=AuditActionEnum.LOGIN,
                result="FAILED",
                request=request,
                details={"email": user.email, "reason": "Invalid password"},
            )

            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials"
            )

        # Create JWT token
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
        access_token = create_access_token(subject=str(user.id), expires_delta=expires_delta)

        # Audit successful login
        audit_service = AuditService(db)
        await audit_service.log_authentication(
            employee_id=str(user.id),
            action=AuditActionEnum.LOGIN,
            result="SUCCESS",
            request=request,
            details={
                "email": user.email,
                "name": user.full_name,
                "token_expires_in": settings.access_token_expire_minutes,
            },
        )

        # Check for active delegations to this user
        delegations_result = await db.execute(
            select(Delegation.module).where(
                and_(
                    Delegation.delegate_id == user.id,
                    Delegation.is_active == True,
                    Delegation.start_date <= datetime.utcnow(),
                    or_(Delegation.end_date == None, Delegation.end_date >= datetime.utcnow())
                )
            )
        )
        delegated_modules = [d.name for d in delegations_result.scalars().all()]

        # Prepare user data (simplified - roles loading has schema issues)
        user_data = {
            "id": str(user.id),
            "work_email": user.email,
            "email": user.email,  # For compatibility
            "full_name": user.full_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "display_name": user.preferred_name or user.display_name or user.full_name,
            "employee_id": user.employee_id,
            "is_admin": user.is_admin,
            "is_hr": user.is_hr,
            "is_manager": user.is_manager,
            "is_system_user": user.is_system_user,
            "department": user.department.name if user.department else None,
            "position": user.job_title,
            "phone": user.phone,
            "roles": [],  # Empty for now due to schema mismatch
            "delegated_modules": delegated_modules,
            "has_delegation": len(delegated_modules) > 0
        }

        return LoginResponse(
            access_token=access_token,
            expires_in=settings.access_token_expire_minutes * 60,
            user=user_data,
        )

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}",
        )


@router.post("/logout")
async def logout(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """Logout user (JWT tokens are stateless, so this is mainly for client-side cleanup)"""

    try:
        # Verify token is valid
        verify_token(credentials.credentials)

        # In a production system, you might want to add token to a blacklist
        # For now, we'll just return success

        return APIResponse.success(message="Successfully logged out", data={"success": True})

    except Exception:
        # Even if token is invalid, logout should succeed
        return APIResponse.success(message="Logged out", data={"success": True})


@router.post("/refresh")
@limiter.limit("10 per minute")
async def refresh_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_session),
):
    """Refresh JWT token"""

    try:
        # Verify current token
        payload = verify_token(credentials.credentials)
        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        # Verify user still exists and is active
        result = await db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(
                and_(
                    Employee.id == user_id,
                    Employee.is_active == True,
                    Employee.is_system_user == True,
                )
            )
        )
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive",
            )

        # Create new token
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
        new_token = create_access_token(subject=str(user.id), expires_delta=expires_delta)

        return {
            "access_token": new_token,
            "token_type": "bearer",
            "expires_in": settings.access_token_expire_minutes * 60,
        }

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token refresh failed")


@router.get("/me")
async def get_current_user_info(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_session),
):
    """Get current authenticated user information"""

    try:
        # Verify token
        payload = verify_token(credentials.credentials)
        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

        # Get user from database
        result = await db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(Employee.id == user_id)
        )
        user = result.scalar_one_or_none()

        if not user or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive",
            )

        # Check for active delegations to this user
        delegations_result = await db.execute(
            select(Delegation.module).where(
                and_(
                    Delegation.delegate_id == user.id,
                    Delegation.is_active == True,
                    Delegation.start_date <= datetime.utcnow(),
                    or_(Delegation.end_date == None, Delegation.end_date >= datetime.utcnow())
                )
            )
        )
        delegated_modules = [d.name if hasattr(d, 'name') else str(d) for d in delegations_result.scalars().all()]

        # Return user info (simplified - roles loading has schema issues)
        return {
            "id": str(user.id),
            "work_email": user.email,
            "email": user.email,
            "full_name": user.full_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "display_name": user.preferred_name or user.display_name or user.full_name,
            "employee_id": user.employee_id,
            "is_admin": user.is_admin,
            "is_hr": user.is_hr,
            "is_manager": user.is_manager,
            "is_system_user": user.is_system_user,
            "department": user.department.name if user.department else None,
            "position": user.job_title,
            "phone": user.phone,
            "roles": [],  # Empty for now due to schema mismatch
            "delegated_modules": delegated_modules,
            "has_delegation": len(delegated_modules) > 0
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user info: {str(e)}",
        )


@router.get("/me/extend", response_model=ComprehensiveUserProfile)
async def get_comprehensive_user_profile(
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Get comprehensive user profile information including all relationships,
    roles, permissions, and detailed personal/professional data.

    This endpoint provides complete user profile data for profile views.
    """

    try:
        # Load user with all relationships
        result = await db.execute(
            select(Employee)
            .options(
                selectinload(Employee.department).selectinload(Department.department_head),
                selectinload(Employee.grade),
                selectinload(Employee.base_location).selectinload(Location.country),
                selectinload(Employee.work_location).selectinload(Location.country),
                selectinload(Employee.manager_l1),
                selectinload(Employee.manager_l2),
                selectinload(Employee.hr_partner),
            )
            .where(Employee.id == current_user.id)
        )
        user = result.scalar_one_or_none()

        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User profile not found"
            )

        # Get user roles with permissions
        roles_result = await db.execute(
            select(Role, Permission.name)
            .join(EmployeeRole, EmployeeRole.role_id == Role.id)
            .join(RolePermission, RolePermission.role_id == Role.id)
            .join(Permission, Permission.id == RolePermission.permission_id)
            .where(
                and_(
                    EmployeeRole.employee_id == user.id,
                    EmployeeRole.is_active == True,
                    Role.is_active == True,
                )
            )
        )

        # Process roles and permissions
        roles_data = {}
        for role, permission in roles_result:
            if role.id not in roles_data:
                roles_data[role.id] = {"role": role, "permissions": []}
            if permission:
                roles_data[role.id]["permissions"].append(permission)

        roles_list = []
        for role_data in roles_data.values():
            roles_list.append(
                RoleInfo(
                    id=str(role_data["role"].id),
                    name=role_data["role"].name,
                    description=role_data["role"].description,
                    permissions=role_data["permissions"],
                )
            )

        # Get current shift information
        current_shift_info = None
        shift_result = await db.execute(
            select(Shift)
            .join(EmployeeShiftMapping, EmployeeShiftMapping.shift_id == Shift.id)
            .where(
                and_(
                    EmployeeShiftMapping.employee_id == user.id,
                    EmployeeShiftMapping.is_active == True,
                )
            )
            .order_by(EmployeeShiftMapping.effective_from.desc())
            .limit(1)
        )
        current_shift = shift_result.scalar_one_or_none()

        if current_shift:
            current_shift_info = ShiftInfo(
                id=str(current_shift.id),
                name=current_shift.name,
                code=current_shift.code,
                start_time=current_shift.start_time.strftime("%H:%M:%S"),
                end_time=(
                    current_shift.calculated_end_time.strftime("%H:%M:%S")
                    if current_shift.calculated_end_time
                    else None
                ),
                duration_hours=current_shift.duration_hours,
                is_overnight=current_shift.is_overnight,
                shift_type=current_shift.shift_type,
                description=current_shift.description,
            )

        # Get management statistics
        direct_reports_result = await db.execute(
            select(func.count(Employee.id)).where(Employee.manager_l1_id == user.id)
        )
        total_direct_reports = direct_reports_result.scalar() or 0

        skip_reports_result = await db.execute(
            select(func.count(Employee.id)).where(Employee.manager_l2_id == user.id)
        )
        total_skip_reports = skip_reports_result.scalar() or 0

        hr_managed_result = await db.execute(
            select(func.count(Employee.id)).where(Employee.hr_partner_id == user.id)
        )
        total_hr_managed = hr_managed_result.scalar() or 0

        # Get current projects (since current_project_id is an array)
        current_projects = []
        if user.current_project_id:
            from src.models.project import Project

            projects_result = await db.execute(
                select(Project).where(Project.id.in_(user.current_project_id))
            )
            current_projects = projects_result.scalars().all()

        # Helper function to convert related objects to info objects
        def to_location_info(location):
            if not location:
                return None
            return LocationInfo(
                id=str(location.id),
                name=location.name,
                location_code=location.location_code,
                city=location.city,
                state=location.state,
                country=location.country.name if location.country else None,
                timezone=location.timezone,
                address_line1=location.address_line1,
                phone=location.phone,
                email=location.email,
            )

        def to_department_info(department):
            if not department:
                return None
            return DepartmentInfo(
                id=str(department.id),
                name=department.name,
                department_code=department.code,  # Use code field
                description=department.description,
                head_of_department=(
                    department.department_head.full_name if department.department_head else None
                ),
            )

        def to_grade_info(grade):
            if not grade:
                return None
            return GradeInfo(
                id=str(grade.id),
                name=grade.name,
                grade_code=grade.code,  # Use code field
                level=grade.level.value if grade.level else None,  # Convert enum to value
                description=grade.description,
            )

        def to_projects_info(projects):
            if not projects:
                return []
            project_list = []
            for project in projects:
                project_list.append(
                    ProjectInfo(
                        id=str(project.id),
                        name=project.name,
                        project_code=project.project_code,
                        description=project.description,
                        start_date=project.start_date,
                        end_date=project.actual_end_date
                        or project.planned_end_date,  # Use actual_end_date or planned_end_date
                        status=(
                            project.status.value if project.status else None
                        ),  # Convert enum to string
                    )
                )
            return project_list

        def to_manager_info(manager):
            if not manager:
                return None
            return ManagerInfo(
                id=str(manager.id),
                employee_id=manager.employee_id,
                full_name=manager.full_name,
                first_name=manager.first_name,
                last_name=manager.last_name,
                email=manager.email,
                phone=manager.phone,
                position=manager.job_title,  # Use job_title instead of position
            )

        # Build comprehensive profile
        profile = ComprehensiveUserProfile(
            # Basic Identity
            id=str(user.id),
            employee_id=user.employee_id,
            # Personal Information
            first_name=user.first_name,
            last_name=user.last_name,
            full_name=user.full_name,
            display_name=user.preferred_name
            or user.full_name,  # Use preferred_name as display_name
            middle_name=user.middle_name,
            # Contact Information
            email=user.email,
            personal_email=user.personal_email,
            phone=user.phone,
            personal_phone=user.mobile,  # Use mobile field as personal_phone
            emergency_contact_name=user.emergency_contact_name,
            emergency_contact_phone=user.emergency_contact_phone,
            # Personal Details
            date_of_birth=user.date_of_birth,
            gender=user.gender.value if user.gender else None,
            marital_status=user.marital_status.value if user.marital_status else None,
            nationality=user.nationality,
            # Address Information (these fields don't exist in Employee model)
            address_line1=None,
            address_line2=None,
            city=None,
            state=None,
            postal_code=None,
            country=None,
            # Employment Information
            position=user.job_title,  # Use job_title field
            employment_type=user.employment_type.value if user.employment_type else None,
            employee_status=user.status.value if user.status else None,  # Use status field
            hire_date=user.date_joined,  # Use date_joined field
            probation_end_date=None,
            confirmation_date=user.date_of_confirmation,
            termination_date=user.termination_date,
            # Work Arrangement
            work_arrangement=None,
            work_from_home_eligible=user.is_remote_eligible,
            # Salary Information (these fields don't exist in Employee model)
            current_salary=None,
            currency=None,
            pay_frequency=None,
            # Bank Information (these fields don't exist in Employee model)
            bank_name=None,
            account_number=None,
            ifsc_code=None,
            # Government IDs (these fields don't exist in Employee model)
            pan_number=None,
            aadhar_number=None,
            passport_number=None,
            visa_status=None,
            # System Permissions
            is_active=user.is_active,
            is_admin=user.is_admin,
            is_hr=user.is_hr,
            is_manager=user.is_manager,
            is_system_user=user.is_system_user,
            # Related Information
            department=to_department_info(user.department),
            grade=to_grade_info(user.grade),
            base_location=to_location_info(user.base_location),
            work_location=to_location_info(user.work_location),
            current_projects=to_projects_info(current_projects),
            # Management Hierarchy
            manager_l1=to_manager_info(user.manager_l1),
            manager_l2=to_manager_info(user.manager_l2),
            hr_partner=to_manager_info(user.hr_partner),
            # Current Shift
            current_shift=current_shift_info,
            # Roles and Permissions
            roles=roles_list,
            # Statistics
            total_direct_reports=total_direct_reports,
            total_skip_reports=total_skip_reports,
            total_hr_managed=total_hr_managed,
            # Audit Information
            created_at=user.created_at,
            updated_at=user.updated_at,
            last_login=user.last_login,
            # Additional Profile Data
            bio=user.bio,
            skills=user.skills.split(",") if user.skills else [],  # Convert string to list
            certifications=(
                user.certifications.split(",") if user.certifications else []
            ),  # Convert string to list
            languages=[],  # Field doesn't exist in Employee model
            # Work Schedule (these fields don't exist in Employee model)
            weekly_hours=None,
            time_zone=None,
        )

        return profile

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get comprehensive user profile: {str(e)}",
        )


@router.get("/me/organization")
async def get_organization_structure(
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Get organization structure for the current user including:
    - Complete management hierarchy (chain to top)
    - Peers from same department
    - Direct reports
    """
    try:
        # Get the current user with all necessary relationships
        current_user_query = await session.execute(
            select(Employee)
            .options(
                selectinload(Employee.department),
                selectinload(Employee.grade),
                selectinload(Employee.direct_reports).selectinload(Employee.department),
                selectinload(Employee.direct_reports).selectinload(Employee.grade),
                selectinload(Employee.manager_l1).selectinload(Employee.department),
                selectinload(Employee.manager_l1).selectinload(Employee.grade),
            )
            .where(Employee.id == current_user.id)
        )
        user = current_user_query.scalar_one()

        # Build management chain to the top
        management_chain = []
        current_manager = user.manager_l1
        processed_managers = set()  # Prevent infinite loops

        while current_manager and current_manager.id not in processed_managers:
            processed_managers.add(current_manager.id)

            # Get manager with relationships
            manager_query = await session.execute(
                select(Employee)
                .options(
                    selectinload(Employee.department),
                    selectinload(Employee.grade),
                    selectinload(Employee.manager_l1).selectinload(Employee.department),
                    selectinload(Employee.manager_l1).selectinload(Employee.grade),
                )
                .where(Employee.id == current_manager.id)
            )
            manager = manager_query.scalar_one()

            management_chain.append(
                {
                    "id": str(manager.id),
                    "name": f"{manager.first_name} {manager.last_name}".strip(),
                    "empId": manager.employee_id,
                    "position": manager.job_title or "Manager",
                    "department": manager.department.name if manager.department else "N/A",
                    "email": manager.email,
                    "level": len(management_chain) + 1,  # 1 = direct manager, 2 = skip level, etc.
                }
            )

            current_manager = manager.manager_l1

        # Get peers - same department, same manager level, not managers
        peers_query = await session.execute(
            select(Employee)
            .options(
                selectinload(Employee.department),
                selectinload(Employee.grade),
            )
            .where(
                and_(
                    Employee.department_id == user.department_id,
                    Employee.manager_l1_id == user.manager_l1_id,
                    Employee.id != user.id,
                    Employee.is_active == True,
                )
            )
            .limit(10)  # Limit to avoid too many peers
        )
        peers = peers_query.scalars().all()

        # Get direct reports
        direct_reports = []
        if user.direct_reports:
            for report in user.direct_reports:
                if report.is_active:
                    direct_reports.append(
                        {
                            "id": str(report.id),
                            "name": f"{report.first_name} {report.last_name}".strip(),
                            "empId": report.employee_id,
                            "position": report.job_title or "Employee",
                            "department": report.department.name if report.department else "N/A",
                            "email": report.email,
                        }
                    )

        # Build the response
        organization_structure = {
            "current_user": {
                "id": str(user.id),
                "name": f"{user.first_name} {user.last_name}".strip(),
                "empId": user.employee_id,
                "position": user.job_title or "Employee",
                "department": user.department.name if user.department else "N/A",
                "email": user.email,
            },
            "management_chain": management_chain,  # Ordered from direct manager to CEO
            "peers": [
                {
                    "id": str(peer.id),
                    "name": f"{peer.first_name} {peer.last_name}".strip(),
                    "empId": peer.employee_id,
                    "position": peer.job_title or "Employee",
                    "department": peer.department.name if peer.department else "N/A",
                    "email": peer.email,
                }
                for peer in peers
            ],
            "direct_reports": direct_reports,
            "department_info": {
                "id": str(user.department.id) if user.department else None,
                "name": user.department.name if user.department else "N/A",
            },
        }

        return organization_structure

    except Exception as e:
        print(f"Error getting organization structure: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get organization structure: {str(e)}",
        )


@router.post("/sso/login", response_model=SSOLoginResponse)
@handle_service_errors("SSO login")
async def sso_login(
    request: Request,
    login_data: SSOLoginRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Exchange Azure AD ID token for internal JWT token"""

    try:
        # Validate Azure AD ID token
        user_info = await validate_azure_id_token(login_data.id_token)

        # Initialize SSO service
        sso_service = SSOService(db)

        # Provision or update user
        user, is_new_user = await sso_service.provision_user_from_sso(user_info)

        # Validate user has system access
        if not await sso_service.validate_sso_user_access(user):
            audit_service = AuditService(db)
            await audit_service.log_authentication(
                employee_id=str(user.id),
                action=AuditActionEnum.LOGIN,
                result="FAILED",
                request=request,
                details={
                    "email": user.email,
                    "reason": "SSO user access denied",
                    "auth_method": "azure_ad",
                },
            )

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN, detail="SSO access denied for this user"
            )

        # Create internal JWT token
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
        access_token = create_access_token(subject=str(user.id), expires_delta=expires_delta)

        # Audit successful SSO login
        audit_service = AuditService(db)
        await audit_service.log_authentication(
            employee_id=str(user.id),
            action=AuditActionEnum.LOGIN,
            result="SUCCESS",
            request=request,
            details={
                "email": user.email,
                "name": user.full_name,
                "auth_method": "azure_ad",
                "is_new_user": is_new_user,
                "sso_groups": user.sso_groups,
                "token_expires_in": settings.access_token_expire_minutes,
            },
        )

        # Prepare user response data
        user_data = sso_service.prepare_user_response_data(user)

        return SSOLoginResponse(
            access_token=access_token,
            expires_in=settings.access_token_expire_minutes * 60,
            user=user_data,
        )

    except AzureADError as e:
        # Audit failed SSO attempt
        audit_service = AuditService(db)
        await audit_service.log_authentication(
            employee_id=None,
            action=AuditActionEnum.LOGIN,
            result="FAILED",
            request=request,
            details={
                "reason": "Azure AD token validation failed",
                "error": str(e),
                "auth_method": "azure_ad",
            },
        )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Azure AD authentication failed: {str(e)}",
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    except Exception as e:
        logger.error(f"SSO login failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="SSO login failed"
        )


@router.post("/sso/callback", response_model=SSOLoginResponse)
@limiter.limit("10 per minute")
@handle_service_errors("SSO callback")
async def sso_callback(
    request: Request,
    callback_data: SSOCallbackRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Handle OAuth redirect callback (optional - for authorization code flow)"""

    # This endpoint would be used if implementing OAuth authorization code flow
    # For now, we're focusing on the ID token flow

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="OAuth callback flow not implemented. Use /sso/login with ID token instead.",
    )


@router.post("/sso/provision-user", response_model=UserProvisionResponse)
@handle_service_errors("SSO user provisioning")
async def provision_sso_user(
    provision_data: UserProvisionRequest,
    current_user: Employee = Depends(get_current_admin_user),  # Admin only
    db: AsyncSession = Depends(get_async_session),
):
    """Create or update user from SSO data (internal use)"""

    try:
        # Convert request data to SSO format
        sso_data = {
            "work_email": provision_data.work_email,
            "first_name": provision_data.first_name,
            "last_name": provision_data.last_name,
            "display_name": provision_data.display_name,
            "azure_ad_object_id": provision_data.azure_ad_object_id,
            "sso_groups": provision_data.sso_groups,
        }

        # Initialize SSO service
        sso_service = SSOService(db)

        # Provision user
        user, is_new_user = await sso_service.provision_user_from_sso(sso_data)

        # Prepare response
        user_data = sso_service.prepare_user_response_data(user)
        roles = sso_service._get_user_roles_list(user)

        return UserProvisionResponse(
            user=user_data,
            is_new_user=is_new_user,
            roles=roles,
        )

    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    except Exception as e:
        logger.error(f"SSO user provisioning failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="User provisioning failed"
        )


@router.get("/sso/config")
async def get_sso_config():
    """Get SSO configuration information"""

    return {
        "sso_enabled": settings.sso_enabled,
        "auto_provisioning": settings.sso_auto_provisioning,
        "default_role": settings.sso_default_role,
        "supported_providers": ["azure_ad"],
        "azure_tenant_id": settings.azure_tenant_id if settings.sso_enabled else None,
    }
