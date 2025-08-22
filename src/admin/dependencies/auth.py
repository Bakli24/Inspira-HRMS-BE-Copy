"""Authentication dependencies for admin portal"""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import verify_token
from src.db.database import get_async_session
from src.models.employee import Employee


async def get_current_admin_user(
    request: Request, db: AsyncSession = Depends(get_async_session)
) -> Employee | None:
    """Get current authenticated admin user from cookie"""
    token = request.cookies.get("admin_token")
    if not token:
        return None

    try:
        payload = verify_token(token)
        user_id = payload.get("sub")
        if not user_id:
            return None

        result = await db.execute(select(Employee).where(Employee.id == user_id))
        employee = result.scalar_one_or_none()

        if employee and employee.is_admin and employee.can_login:
            return employee
        return None
    except:
        return None


async def require_admin(
    request: Request, db: AsyncSession = Depends(get_async_session)
) -> Employee:
    """Require authenticated admin user"""
    user = await get_current_admin_user(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_302_FOUND, headers={"Location": "/admin/login"}
        )
    return user


async def require_hr_manager_admin(
    current_user: Employee = Depends(get_current_admin_user),
) -> Employee:
    """Dependency to require HR, Manager, or Admin access"""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_302_FOUND, headers={"Location": "/admin/login"}
        )
    
    if not (current_user.is_admin or current_user.is_hr or current_user.is_manager):
        raise HTTPException(
            status_code=403, detail="HR, Manager, or Admin access required"
        )
    return current_user
