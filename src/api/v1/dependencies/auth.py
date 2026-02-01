"""JWT Authentication dependencies for API endpoints"""

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.security import verify_token
from src.db.database import get_async_session
from src.models.employee import Employee

settings = get_settings()
security = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_async_session),
) -> Employee:
    """Get current authenticated user from JWT token (Header or Cookie)"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication token not found. Please login again.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    token = None

    # 1. Try to get token from Authorization header
    if credentials:
        token = credentials.credentials

    # 2. If no header, try to get from "admin_token" cookie (for Admin Portal access)
    if not token and request.cookies.get("admin_token"):
        token = request.cookies.get("admin_token")

    # 3. If still no token, raise exception
    if not token:
        raise credentials_exception

    try:
        # Verify the JWT token
        payload = verify_token(token)
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception

    except (JWTError, ValueError):
        raise credentials_exception

    # Get user from database
    result = await db.execute(select(Employee).where(Employee.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: Employee = Depends(get_current_user),
) -> Employee:
    """Get current active user (must be active employee)"""
    if not current_user.is_active:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Inactive user")
    return current_user


async def get_current_system_user(
    current_user: Employee = Depends(get_current_user),
) -> Employee:
    """Get current system user (must be able to login)"""
    if not current_user.is_system_user:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="System user access required"
        )
    return current_user


async def get_current_admin_user(
    current_user: Employee = Depends(get_current_user),
) -> Employee:
    """Get current admin user (must be admin)"""
    if not current_user.is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin access required")
    return current_user


async def get_current_hr_user(
    current_user: Employee = Depends(get_current_user),
) -> Employee:
    """Get current HR user (must be HR or admin)"""
    if not (current_user.is_hr or current_user.is_admin):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="HR access required")
    return current_user


async def get_current_manager_user(
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
) -> Employee:
    """Get current manager user (must be manager, HR, admin, or have active delegation)"""
    if current_user.is_manager or current_user.is_hr or current_user.is_admin:
        return current_user
    
    # Check for active delegation
    from src.models.delegation import Delegation
    from sqlalchemy import and_, or_
    from datetime import datetime
    
    current_time = datetime.utcnow()
    query = select(Delegation.id).where(
        and_(
            Delegation.delegate_id == current_user.id,
            Delegation.is_active == True,
            Delegation.start_date <= current_time,
            or_(
                Delegation.end_date.is_(None),
                Delegation.end_date >= current_time
            )
        )
    )
    result = await db.execute(query)
    if result.first():
        return current_user

    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Manager access required")


async def get_current_hr_manager_user(
    current_user: Employee = Depends(get_current_user),
) -> Employee:
    """Get current HR Manager user (must be both HR and Manager)"""
    if not (current_user.is_hr and current_user.is_manager):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="HR Manager access required (must have both HR and Manager privileges)"
        )
    return current_user


# Permission checking functions
def check_employee_access(current_user: Employee, target_employee_id: str) -> bool:
    """Check if user can access specific employee data"""
    # Admin and HR can access all employees
    if current_user.is_admin or current_user.is_hr:
        return True

    # Users can access their own data
    if str(current_user.id) == target_employee_id:
        return True

    # Managers can access their direct reports
    if current_user.is_manager:
        # This would need to check the reporting relationship
        # For now, we'll allow managers to access all (could be refined)
        return True

    return False


def require_employee_access(target_employee_id: str):
    """Dependency to require access to specific employee"""

    async def _check_access(current_user: Employee = Depends(get_current_user)):
        if not check_employee_access(current_user, target_employee_id):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to employee data",
            )
        return current_user

    return _check_access


def require_roles(allowed_roles: list[str]):
    """Dependency to require user to have one of the specified roles"""

    async def _check_roles(current_user: Employee = Depends(get_current_user)):
        user_roles = []

        # Build list of user's roles
        if current_user.is_admin:
            user_roles.append("ADMIN")
        if current_user.is_hr:
            user_roles.append("HR")
        if current_user.is_manager:
            user_roles.append("MANAGER")
        if current_user.is_hr and current_user.is_manager:
            user_roles.append("HR_MANAGER")
        if current_user.is_system_user:
            user_roles.append("SYSTEM_USER")

        # Check if user has any of the required roles
        if not any(role in allowed_roles for role in user_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Access denied. Required roles: {', '.join(allowed_roles)}",
            )
        return current_user

    return _check_roles


# Optional authentication (for endpoints that work with or without auth)
async def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False)),
    db: AsyncSession = Depends(get_async_session),
) -> Employee | None:
    """Get current user if authenticated, None otherwise"""
    if not credentials:
        return None

    try:
        payload = verify_token(credentials.credentials)
        user_id: str = payload.get("sub")
        if user_id is None:
            return None

        result = await db.execute(select(Employee).where(Employee.id == user_id))
        user = result.scalar_one_or_none()

        if user is None or not user.is_active:
            return None

        return user

    except (JWTError, ValueError):
        return None
