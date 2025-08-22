"""Authentication routes for admin portal"""

import bcrypt
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.enums import AuditActionEnum
from src.core.security import create_access_token
from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.rbac import AuditLog
from src.admin.dependencies.auth import get_current_admin_user, require_admin

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: str | None = None):
    """Admin login page"""
    return templates.TemplateResponse(
        "login.html", {"request": request, "error": error}
    )


@router.post("/login")
async def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_async_session),
):
    """Handle admin login"""
    try:
        # Find user by email
        result = await db.execute(
            select(Employee).where(
                and_(
                    Employee.email == email,
                    Employee.is_admin == True,
                    Employee.is_system_user == True,
                    Employee.is_active == True,
                )
            )
        )
        user = result.scalar_one_or_none()

        if not user:
            # Create audit log for failed login attempt
            audit_log = AuditLog(
                employee_id=None,
                action=AuditActionEnum.LOGIN.value,
                resource_type="admin_portal",
                resource_id=email,
                details=f"Failed admin login attempt for {email} - User not found or access denied",
                ip_address=request.client.host if request.client else "unknown",
            )
            db.add(audit_log)
            await db.commit()

            return RedirectResponse(
                url="/admin/login?error=Admin user not found or access denied",
                status_code=302,
            )

        if not user.password_hash or not bcrypt.checkpw(
            password.encode(), user.password_hash.encode()
        ):
            # Create audit log for failed login attempt
            audit_log = AuditLog(
                employee_id=user.id,
                action=AuditActionEnum.LOGIN.value,
                resource_type="admin_portal",
                resource_id=str(user.id),
                details=f"Failed admin login attempt for {user.full_name} ({user.email}) - Invalid password",
                ip_address=request.client.host if request.client else "unknown",
            )
            db.add(audit_log)
            await db.commit()

            return RedirectResponse(
                url="/admin/login?error=Invalid password", status_code=302
            )

        # Create token
        token = create_access_token(subject=str(user.id))

        # Update last login
        user.last_login = datetime.utcnow()

        # Create audit log for successful login
        audit_log = AuditLog(
            employee_id=user.id,
            action=AuditActionEnum.LOGIN.value,
            resource_type="admin_portal",
            resource_id=str(user.id),
            details=f"Successful admin login for {user.full_name} ({user.email})",
            ip_address=request.client.host if request.client else "unknown",
        )
        db.add(audit_log)
        await db.commit()

        # Set cookie and redirect
        response = RedirectResponse(url="/admin", status_code=302)
        response.set_cookie(
            "admin_token", token, httponly=True, max_age=3600 * 8, samesite="lax", secure=False
        )  # Set secure=True in production with HTTPS
        return response

    except Exception as e:
        return RedirectResponse(
            url=f"/admin/login?error=Login failed: {str(e)}", status_code=302
        )


@router.get("/logout")
async def logout(request: Request, db: AsyncSession = Depends(get_async_session)):
    """Admin logout"""
    try:
        # Try to get current user to log the logout
        current_user = await get_current_admin_user(request, db)
        if current_user:
            # Create audit log for logout
            audit_log = AuditLog(
                employee_id=current_user.id,
                action=AuditActionEnum.LOGOUT.value,
                resource_type="admin_portal",
                resource_id=str(current_user.id),
                details=f"Admin logout for {current_user.full_name} ({current_user.email})",
                ip_address=request.client.host if request.client else "unknown",
            )
            db.add(audit_log)
            await db.commit()
    except:
        pass  # Still allow logout even if we can't log it

    response = RedirectResponse(url="/admin/login", status_code=302)
    response.delete_cookie("admin_token")
    return response


# JWT Token Generation Endpoints
@router.get("/jwt-generator", response_class=HTMLResponse)
async def jwt_generator_page(
    request: Request, current_user: Employee = Depends(require_admin)
):
    """JWT Token generator page"""
    return templates.TemplateResponse(
        "jwt-generator.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "jwt-generator",
        },
    )


@router.post("/generate-jwt-token")
async def generate_jwt_token(
    request: Request,
    user_id: str = Form(...),
    expires_in_hours: int = Form(default=24),
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Generate JWT token for any user"""
    try:
        # Verify the target user exists
        result = await db.execute(select(Employee).where(Employee.id == user_id))
        target_user = result.scalar_one_or_none()

        if not target_user:
            return JSONResponse(content={"error": "User not found"}, status_code=404)

        # Create JWT token with custom expiration
        expires_delta = timedelta(hours=expires_in_hours)
        token = create_access_token(subject=str(target_user.id), expires_delta=expires_delta)

        # Log the action
        audit_log = AuditLog(
            employee_id=current_user.id,
            action=AuditActionEnum.GENERATE_JWT_TOKEN.value,
            resource_type="employees",
            resource_id=str(target_user.id),
            details=f"Generated JWT token for {target_user.email}, expires in {expires_in_hours} hours, generated by {current_user.email}",
            ip_address=request.client.host if request.client else "unknown",
        )
        db.add(audit_log)
        await db.commit()

        return JSONResponse(
            content={
                "success": True,
                "user": {
                    "id": str(target_user.id),
                    "email": target_user.email,
                    "full_name": target_user.full_name,
                },
                "token": token,
                "expires_in_hours": expires_in_hours,
                "generated_by": current_user.email,
                "generated_at": datetime.utcnow().isoformat(),
            }
        )

    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to generate token: {str(e)}"}, status_code=500
        )


@router.post("/generate-jwt-token-by-credentials")
async def generate_jwt_token_by_credentials(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    expires_in_hours: int = Form(default=24),
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Generate JWT token using email and password authentication"""
    try:
        # Find and authenticate the target user
        result = await db.execute(
            select(Employee).where(
                and_(Employee.email == email, Employee.is_active == True)
            )
        )
        target_user = result.scalar_one_or_none()

        if not target_user:
            return JSONResponse(
                content={"error": "User not found or inactive"}, status_code=404
            )

        # Verify password
        if not target_user.password_hash or not bcrypt.checkpw(
            password.encode(), target_user.password_hash.encode()
        ):
            return JSONResponse(content={"error": "Invalid password"}, status_code=401)

        # Create JWT token with custom expiration
        expires_delta = timedelta(hours=expires_in_hours)
        token = create_access_token(subject=str(target_user.id), expires_delta=expires_delta)

        # Log the action
        audit_log = AuditLog(
            employee_id=current_user.id,
            action=AuditActionEnum.GENERATE_JWT_TOKEN_BY_CREDENTIALS.value,
            resource_type="employees",
            resource_id=str(target_user.id),
            details=f"Generated JWT token by credentials for {target_user.email}, expires in {expires_in_hours} hours, generated by {current_user.email}",
            ip_address=request.client.host if request.client else "unknown",
        )
        db.add(audit_log)
        await db.commit()

        return JSONResponse(
            content={
                "success": True,
                "user": {
                    "id": str(target_user.id),
                    "email": target_user.email,
                    "full_name": target_user.full_name,
                },
                "token": token,
                "expires_in_hours": expires_in_hours,
                "generated_by": current_user.email,
                "generated_at": datetime.utcnow().isoformat(),
            }
        )

    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to generate token: {str(e)}"}, status_code=500
        )


@router.get("/users-for-jwt")
async def get_users_for_jwt(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Get list of users for JWT token generation"""
    try:
        result = await db.execute(
            select(Employee)
            .where(Employee.is_active == True)
            .order_by(Employee.full_name)
        )
        users = result.scalars().all()

        users_data = [
            {
                "id": str(user.id),
                "email": user.email,
                "full_name": user.full_name,
                "is_admin": user.is_admin,
                "is_system_user": user.is_system_user,
            }
            for user in users
        ]

        return JSONResponse(content={"users": users_data})

    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to fetch users: {str(e)}"}, status_code=500
        )
