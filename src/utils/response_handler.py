from functools import wraps
from typing import Any, Callable, Optional, Dict
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError, IntegrityError
from uuid import UUID
import logging

logger = logging.getLogger(__name__)

def handle_db_transaction(
    rollback_on_error: bool = True,
    success_message: Optional[str] = None,
    commit_transaction: bool = False
):
    """Decorator to handle database transactions and error responses"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            db: AsyncSession = None
            
            # Find db session in kwargs or args
            for key, value in kwargs.items():
                if isinstance(value, AsyncSession):
                    db = value
                    break
            
            if not db:
                for arg in args:
                    if isinstance(arg, AsyncSession):
                        db = arg
                        break
            
            try:
                result = await func(*args, **kwargs)
                
                # Commit if requested
                if db and commit_transaction:
                    await db.commit()
                
                # Return standardized response
                return {
                    "status": "success",
                    "data": result,
                    "message": success_message or f"{func.__name__} completed successfully"
                }
                
            except HTTPException:
                # Re-raise HTTP exceptions as-is
                if db and rollback_on_error:
                    await db.rollback()
                raise
                
            except IntegrityError as e:
                logger.error(f"Database integrity error in {func.__name__}: {str(e)}")
                if db and rollback_on_error:
                    await db.rollback()
                
                # Common integrity error messages
                if "duplicate key" in str(e).lower():
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail="Resource already exists"
                    )
                elif "foreign key" in str(e).lower():
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Referenced resource does not exist"
                    )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Database constraint violation"
                    )
                    
            except SQLAlchemyError as e:
                logger.error(f"Database error in {func.__name__}: {str(e)}")
                if db and rollback_on_error:
                    await db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail="Database operation failed"
                )
                
            except ValueError as e:
                logger.warning(f"Validation error in {func.__name__}: {str(e)}")
                if db and rollback_on_error:
                    await db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(e)
                )
                
            except Exception as e:
                logger.error(f"Unexpected error in {func.__name__}: {str(e)}")
                if db and rollback_on_error:
                    await db.rollback()
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Internal server error: {str(e)}"
                )
                
        return wrapper
    return decorator

def handle_service_errors(operation_name: str = None):
    """Decorator specifically for service layer error handling"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            try:
                return await func(*args, **kwargs)
            except ValueError as e:
                logger.warning(f"Validation error in {operation_name or func.__name__}: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=str(e)
                )
            except Exception as e:
                logger.error(f"Service error in {operation_name or func.__name__}: {str(e)}")
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Service operation failed: {str(e)}"
                )
        return wrapper
    return decorator

class APIResponse:
    """Standardized API response builder"""
    
    @staticmethod
    def success(data: Any = None, message: str = "Operation successful", meta: Dict = None):
        """Create success response"""
        response = {
            "status": "success",
            "message": message,
            "data": data
        }
        if meta:
            response["meta"] = meta
        return response
    
    @staticmethod
    def error(message: str, error_code: str = None, details: Dict = None):
        """Create error response"""
        response = {
            "status": "error",
            "message": message
        }
        if error_code:
            response["error_code"] = error_code
        if details:
            response["details"] = details
        return response
    
    @staticmethod
    def paginated(
        data: list, 
        total: int, 
        page: int = 1, 
        page_size: int = 10,
        message: str = "Data retrieved successfully"
    ):
        """Create paginated response"""
        total_pages = (total + page_size - 1) // page_size
        
        return {
            "status": "success",
            "message": message,
            "data": data,
            "meta": {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_prev": page > 1
            }
        }

def validate_uuid_param(param_name: str = "id"):
    """Decorator to validate UUID parameters"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            if param_name in kwargs:
                try:
                    UUID(str(kwargs[param_name]))
                except (ValueError, TypeError):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Invalid {param_name} format"
                    )
            return await func(*args, **kwargs)
        return wrapper
    return decorator

def require_permissions(required_permissions: list):
    """Decorator to check user permissions"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            # Extract current_user from kwargs
            current_user = kwargs.get('current_user')
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )
            
            # Check permissions
            user_permissions = getattr(current_user, 'permissions', [])
            if not any(perm in user_permissions for perm in required_permissions):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Insufficient permissions"
                )
            
            return await func(*args, **kwargs)
        return wrapper
    return decorator

def log_api_call(log_level: str = "INFO"):
    """Decorator to log API calls"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs) -> Any:
            # Log the API call
            logger_method = getattr(logger, log_level.lower(), logger.info)
            logger_method(f"API call: {func.__name__} with args: {len(args)}, kwargs: {list(kwargs.keys())}")
            
            result = await func(*args, **kwargs)
            
            logger_method(f"API call completed: {func.__name__}")
            return result
        return wrapper
    return decorator

# Usage examples:
"""
# Basic usage in routers:
@router.post("/employees")
@handle_db_transaction(commit_transaction=True, success_message="Employee created successfully")
async def create_employee(data: EmployeeCreate, db: AsyncSession = Depends(get_db)):
    return await employee_service.create(data.dict())

# Service layer usage:
@handle_service_errors("Employee creation")
async def create_employee(self, employee_data: dict):
    # Service logic here
    return employee

# Standardized responses:
@router.get("/employees")
async def get_employees(page: int = 1, size: int = 10):
    employees, total = await employee_service.get_all(skip=(page-1)*size, limit=size)
    return APIResponse.paginated(employees, total, page, size)

# Permission checking:
@router.delete("/employees/{employee_id}")
@require_permissions(["employee:delete", "admin"])
async def delete_employee(employee_id: UUID, current_user = Depends(get_current_user)):
    return await employee_service.delete(employee_id)
"""