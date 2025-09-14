"""HR and Admin access control dependencies"""

from fastapi import Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.db.database import get_async_session
from src.models.employee import Employee


async def require_hr_or_admin_access(
    current_user: Employee = Depends(get_current_user),
) -> Employee:
    """
    Dependency that ensures the current user has HR or Admin access

    Args:
        current_user: The authenticated employee

    Returns:
        Employee: The current user if they have appropriate access

    Raises:
        HTTPException: If user doesn't have HR or Admin access
    """

    if not (current_user.is_hr or current_user.is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This endpoint requires HR or Admin privileges.",
        )

    return current_user


async def require_admin_access(current_user: Employee = Depends(get_current_user)) -> Employee:
    """
    Dependency that ensures the current user has Admin access

    Args:
        current_user: The authenticated employee

    Returns:
        Employee: The current user if they have admin access

    Raises:
        HTTPException: If user doesn't have Admin access
    """

    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This endpoint requires Admin privileges.",
        )

    return current_user


async def require_hr_access(current_user: Employee = Depends(get_current_user)) -> Employee:
    """
    Dependency that ensures the current user has HR access

    Args:
        current_user: The authenticated employee

    Returns:
        Employee: The current user if they have HR access

    Raises:
        HTTPException: If user doesn't have HR access
    """

    if not current_user.is_hr:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied. This endpoint requires HR privileges.",
        )

    return current_user


async def require_hr_admin_or_manager_access(
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
) -> Employee:
    """
    Dependency that ensures the current user has HR, Admin, or Manager access
    For managers, they must have at least one direct reportee to access attendance reports

    Args:
        current_user: The authenticated employee
        db: Database session

    Returns:
        Employee: The current user if they have appropriate access

    Raises:
        HTTPException: If user doesn't have required access
    """

    # HR and Admin have full access
    if current_user.is_hr or current_user.is_admin:
        return current_user

    # Check if user is a manager with direct reports
    if current_user.is_manager:
        # Check if this manager has any direct reports
        result = await db.execute(
            select(func.count(Employee.id))
            .where(Employee.manager_l1_id == current_user.id)
            .where(Employee.is_active == True)
        )
        direct_reports_count = result.scalar()

        if direct_reports_count > 0:
            return current_user
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied. Managers can only access attendance reports if they have direct reportees.",
            )

    # Regular employees don't have access
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Access denied. This endpoint requires HR, Admin, or Manager privileges.",
    )
