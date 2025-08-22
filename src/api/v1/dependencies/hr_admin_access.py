"""HR and Admin access control dependencies"""

from fastapi import Depends, HTTPException, status

from src.api.v1.dependencies.auth import get_current_user
from src.models.employee import Employee


async def require_hr_or_admin_access(
    current_user: Employee = Depends(get_current_user)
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
            detail="Access denied. This endpoint requires HR or Admin privileges."
        )
    
    return current_user


async def require_admin_access(
    current_user: Employee = Depends(get_current_user)
) -> Employee:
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
            detail="Access denied. This endpoint requires Admin privileges."
        )
    
    return current_user


async def require_hr_access(
    current_user: Employee = Depends(get_current_user)
) -> Employee:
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
            detail="Access denied. This endpoint requires HR privileges."
        )
    
    return current_user