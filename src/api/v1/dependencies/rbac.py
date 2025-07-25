from typing import Optional, Dict, Any, Callable
from functools import wraps
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from jose import JWTError, jwt
import logging

from src.core.config import get_settings
from src.core.enums import ModuleEnum, PermissionLevelEnum
from src.db.database import get_db
from src.models.rbac import User
from src.services.rbac_service import PermissionEvaluator

logger = logging.getLogger(__name__)
settings = get_settings()

security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """Get current authenticated user from JWT token"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(
            credentials.credentials, 
            settings.secret_key, 
            algorithms=[settings.algorithm]
        )
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
            
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.status != "ACTIVE":
        raise credentials_exception
        
    return user


async def get_permission_evaluator(db: Session = Depends(get_db)) -> PermissionEvaluator:
    """Get permission evaluator instance"""
    return PermissionEvaluator(db)


def require_permission(
    module: ModuleEnum,
    action: PermissionLevelEnum,
    resource_type: Optional[str] = None,
    resource_id_param: Optional[str] = None,
    context_builder: Optional[Callable] = None
):
    """
    Decorator to require specific permission for an endpoint
    
    Args:
        module: The module being accessed
        action: The action being performed
        resource_type: Optional resource type
        resource_id_param: Name of path/query parameter containing resource ID
        context_builder: Optional function to build additional context
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract dependencies from kwargs
            current_user = None
            permission_evaluator = None
            request = None
            
            for key, value in kwargs.items():
                if isinstance(value, User):
                    current_user = value
                elif isinstance(value, PermissionEvaluator):
                    permission_evaluator = value
                elif isinstance(value, Request):
                    request = value
                    
            if not current_user or not permission_evaluator:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Missing required dependencies"
                )
            
            # Extract resource ID if specified
            resource_id = None
            if resource_id_param:
                resource_id = kwargs.get(resource_id_param)
                if resource_id is None and request:
                    resource_id = request.path_params.get(resource_id_param)
                    
            # Build context if context builder provided
            context = {}
            if context_builder:
                context = context_builder(current_user, kwargs, request)
                
            # Check permission
            has_permission, reason = permission_evaluator.check_permission(
                user_id=str(current_user.id),
                module=module,
                action=action,
                resource_type=resource_type,
                resource_id=str(resource_id) if resource_id else None,
                context=context
            )
            
            if not has_permission:
                logger.warning(
                    f"Permission denied for user {current_user.id} "
                    f"on {module}.{action}: {reason}"
                )
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Insufficient permissions: {reason}"
                )
                
            return await func(*args, **kwargs)
        return wrapper
    return decorator


class PermissionChecker:
    """Class-based permission checker for more complex scenarios"""
    
    def __init__(self, evaluator: PermissionEvaluator):
        self.evaluator = evaluator
    
    def check(
        self,
        user: User,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        raise_on_deny: bool = True
    ) -> bool:
        """Check permission with optional exception raising"""
        has_permission, reason = self.evaluator.check_permission(
            user_id=str(user.id),
            module=module,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            context=context
        )
        
        if not has_permission and raise_on_deny:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: {reason}"
            )
            
        return has_permission
    
    def filter_accessible(
        self,
        user: User,
        items: list,
        module: ModuleEnum,
        action: PermissionLevelEnum,
        id_attr: str = "id",
        resource_type: Optional[str] = None,
        context_builder: Optional[Callable] = None
    ) -> list:
        """Filter a list of items to only those the user can access"""
        accessible_items = []
        
        for item in items:
            resource_id = getattr(item, id_attr, None)
            context = context_builder(item) if context_builder else None
            
            has_permission, _ = self.evaluator.check_permission(
                user_id=str(user.id),
                module=module,
                action=action,
                resource_type=resource_type,
                resource_id=str(resource_id) if resource_id else None,
                context=context,
                audit=False  # Don't audit filtering operations
            )
            
            if has_permission:
                accessible_items.append(item)
                
        return accessible_items


def get_permission_checker(
    evaluator: PermissionEvaluator = Depends(get_permission_evaluator)
) -> PermissionChecker:
    """Get permission checker instance"""
    return PermissionChecker(evaluator)


# Pre-configured permission dependencies for common operations
def require_employee_read(
    current_user: User = Depends(get_current_user),
    permission_evaluator: PermissionEvaluator = Depends(get_permission_evaluator)
):
    """Require read access to employee module"""
    has_permission, reason = permission_evaluator.check_permission(
        user_id=str(current_user.id),
        module=ModuleEnum.EMPLOYEE,
        action=PermissionLevelEnum.READ
    )
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Employee read permission required: {reason}"
        )
    
    return current_user


def require_employee_write(
    current_user: User = Depends(get_current_user),
    permission_evaluator: PermissionEvaluator = Depends(get_permission_evaluator)
):
    """Require write access to employee module"""
    has_permission, reason = permission_evaluator.check_permission(
        user_id=str(current_user.id),
        module=ModuleEnum.EMPLOYEE,
        action=PermissionLevelEnum.READ_WRITE
    )
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Employee write permission required: {reason}"
        )
    
    return current_user


def require_leaves_read(
    current_user: User = Depends(get_current_user),
    permission_evaluator: PermissionEvaluator = Depends(get_permission_evaluator)
):
    """Require read access to leaves module"""
    has_permission, reason = permission_evaluator.check_permission(
        user_id=str(current_user.id),
        module=ModuleEnum.LEAVES,
        action=PermissionLevelEnum.READ
    )
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Leaves read permission required: {reason}"
        )
    
    return current_user


def require_leaves_write(
    current_user: User = Depends(get_current_user),
    permission_evaluator: PermissionEvaluator = Depends(get_permission_evaluator)
):
    """Require write access to leaves module"""
    has_permission, reason = permission_evaluator.check_permission(
        user_id=str(current_user.id),
        module=ModuleEnum.LEAVES,
        action=PermissionLevelEnum.READ_WRITE
    )
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Leaves write permission required: {reason}"
        )
    
    return current_user


def require_admin_access(
    current_user: User = Depends(get_current_user),
    permission_evaluator: PermissionEvaluator = Depends(get_permission_evaluator)
):
    """Require admin access to settings module"""
    has_permission, reason = permission_evaluator.check_permission(
        user_id=str(current_user.id),
        module=ModuleEnum.SETTINGS,
        action=PermissionLevelEnum.ADMIN
    )
    
    if not has_permission:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Admin access required: {reason}"
        )
    
    return current_user


# Context builders for common scenarios
def employee_context_builder(current_user: User, kwargs: dict, request: Request = None) -> dict:
    """Build context for employee-related operations"""
    context = {}
    
    # If accessing specific employee record
    employee_id = kwargs.get('employee_id') or (request.path_params.get('employee_id') if request else None)
    if employee_id:
        context['owner_id'] = employee_id
        
    return context


def department_context_builder(current_user: User, kwargs: dict, request: Request = None) -> dict:
    """Build context for department-related operations"""
    context = {}
    
    # Add user's department
    if current_user.department_id:
        context['department_id'] = str(current_user.department_id)
        
    # If accessing specific department
    department_id = kwargs.get('department_id') or (request.path_params.get('department_id') if request else None)
    if department_id:
        context['target_department_id'] = department_id
        
    return context


def leave_context_builder(current_user: User, kwargs: dict, request: Request = None) -> dict:
    """Build context for leave-related operations"""
    context = {}
    
    # For leave requests, check if it's user's own leave
    leave_id = kwargs.get('leave_id') or (request.path_params.get('leave_id') if request else None)
    if leave_id:
        # This would need to query the leave record to get the owner
        # For now, we'll assume it's passed in context
        context['leave_id'] = leave_id
        
    return context