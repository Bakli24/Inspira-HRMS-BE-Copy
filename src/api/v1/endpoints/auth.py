from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, EmailStr
from datetime import timedelta
import bcrypt

from src.db.database import get_async_session
from src.models.employee import Employee
from src.core.security import create_access_token, verify_token
from src.core.config import get_settings

router = APIRouter()
security = HTTPBearer()
settings = get_settings()


class LoginRequest(BaseModel):
    work_email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: dict


@router.post("/login", response_model=LoginResponse)
async def login(
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_async_session)
):
    """Authenticate user and return JWT token"""
    
    try:
        # Find user by work_email with department eager loading
        result = await db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(
                and_(
                    Employee.email == login_data.work_email,
                    Employee.is_active == True,
                    Employee.is_system_user == True  # Only system users can login
                )
            )
        )
        user = result.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials or inactive account"
            )
        
        # Verify password
        if not user.password_hash or not bcrypt.checkpw(
            login_data.password.encode(), 
            user.password_hash.encode()
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid credentials"
            )
        
        # Create JWT token
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
        access_token = create_access_token(
            subject=str(user.id),
            expires_delta=expires_delta
        )
        
        # Prepare user data (simplified - roles loading has schema issues)
        user_data = {
            "id": str(user.id),
            "work_email": user.email,
            "email": user.email,  # For compatibility
            "full_name": user.full_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "display_name": user.display_name or user.full_name,
            "employee_id": user.employee_id,
            "is_admin": user.is_admin,
            "is_hr": user.is_hr,
            "is_manager": user.is_manager,
            "is_system_user": user.is_system_user,
            "department": user.department.name if user.department else None,
            "position": getattr(user, 'position', None),  # Safe access to position field
            "phone": user.phone,
            "roles": []  # Empty for now due to schema mismatch
        }
        
        return LoginResponse(
            access_token=access_token,
            expires_in=settings.access_token_expire_minutes * 60,
            user=user_data
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Login failed: {str(e)}"
        )


@router.post("/logout")
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """Logout user (JWT tokens are stateless, so this is mainly for client-side cleanup)"""
    
    try:
        # Verify token is valid
        payload = verify_token(credentials.credentials)
        
        # In a production system, you might want to add token to a blacklist
        # For now, we'll just return success
        
        return {
            "message": "Successfully logged out",
            "success": True
        }
        
    except Exception:
        # Even if token is invalid, logout should succeed
        return {
            "message": "Logged out",
            "success": True
        }


@router.post("/refresh")
async def refresh_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_session)
):
    """Refresh JWT token"""
    
    try:
        # Verify current token
        payload = verify_token(credentials.credentials)
        user_id = payload.get("sub")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
        # Verify user still exists and is active
        result = await db.execute(
            select(Employee)
            .options(selectinload(Employee.department))
            .where(
                and_(
                    Employee.id == user_id,
                    Employee.is_active == True,
                    Employee.is_system_user == True
                )
            )
        )
        user = result.scalar_one_or_none()
        
        if not user:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User not found or inactive"
            )
        
        # Create new token
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
        new_token = create_access_token(
            subject=str(user.id),
            expires_delta=expires_delta
        )
        
        return {
            "access_token": new_token,
            "token_type": "bearer",
            "expires_in": settings.access_token_expire_minutes * 60
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token refresh failed"
        )


@router.get("/me")
async def get_current_user_info(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: AsyncSession = Depends(get_async_session)
):
    """Get current authenticated user information"""
    
    try:
        # Verify token
        payload = verify_token(credentials.credentials)
        user_id = payload.get("sub")
        
        if not user_id:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )
        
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
                detail="User not found or inactive"
            )
        
        # Return user info (simplified - roles loading has schema issues)
        return {
            "id": str(user.id),
            "work_email": user.email,
            "email": user.email,
            "full_name": user.full_name,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "display_name": user.display_name or user.full_name,
            "employee_id": user.employee_id,
            "is_admin": user.is_admin,
            "is_hr": user.is_hr,
            "is_manager": user.is_manager,
            "is_system_user": user.is_system_user,
            "department": user.department.name if user.department else None,
            "position": getattr(user, 'position', None),  # Safe access to position field
            "phone": user.phone,
            "roles": []  # Empty for now due to schema mismatch
        }
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get user info: {str(e)}"
        )