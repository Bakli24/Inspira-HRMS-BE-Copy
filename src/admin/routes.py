"""Admin portal routes and views"""

import logging
import json
from fastapi import APIRouter, Request, Depends, HTTPException, Form, status, File, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from typing import Optional
import bcrypt
from datetime import datetime, timedelta
from uuid import UUID

from src.core.logging_config import get_logger
from src.db.database import get_async_session
from src.models.rbac import Role, Department, AuditLog
from src.models.employee import Employee
from src.models.country import Country
from src.models.location import Location
from src.models.project import Project
from src.models.shift import Shift
from src.models.file_upload import UploadedFile, ShiftScheduleUpload
from src.models.roster import RosterSubmission, RosterProcessingLog
from src.core.security import create_access_token, verify_token
from src.core.enums import EmployeeStatusEnum
from src.utils.file_upload import file_upload_service

# Create router and templates
admin_router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory="src/admin/templates")

# Authentication dependency
async def get_current_admin_user(request: Request, db: AsyncSession = Depends(get_async_session)) -> Optional[Employee]:
    """Get current authenticated admin user"""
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

async def require_admin(request: Request, db: AsyncSession = Depends(get_async_session)) -> Employee:
    """Require authenticated admin user"""
    user = await get_current_admin_user(request, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_302_FOUND,
            headers={"Location": "/admin/login"}
        )
    return user

# Login/Logout Routes
@admin_router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request, error: Optional[str] = None):
    """Admin login page"""
    return templates.TemplateResponse("login.html", {
        "request": request,
        "error": error
    })

@admin_router.post("/login")
async def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_async_session)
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
                    Employee.is_active == True
                )
            )
        )
        user = result.scalar_one_or_none()
        
        if not user:
            return RedirectResponse(
                url="/admin/login?error=Admin user not found or access denied",
                status_code=302
            )
        
        if not user.password_hash or not bcrypt.checkpw(password.encode(), user.password_hash.encode()):
            return RedirectResponse(
                url="/admin/login?error=Invalid password",
                status_code=302
            )
        
        # Create token
        token = create_access_token(subject=str(user.id))
        
        # Update last login
        user.last_login = datetime.utcnow()
        await db.commit()
        
        # Set cookie and redirect
        response = RedirectResponse(url="/admin", status_code=302)
        response.set_cookie("admin_token", token, httponly=True, max_age=3600*8)  # 8 hours
        return response
        
    except Exception as e:
        print(f"Login error: {e}")  # Debug print
        return RedirectResponse(
            url=f"/admin/login?error=Login failed: {str(e)}",
            status_code=302
        )

@admin_router.get("/logout")
async def logout():
    """Admin logout"""
    response = RedirectResponse(url="/admin/login", status_code=302)
    response.delete_cookie("admin_token")
    return response

# Dashboard
@admin_router.get("/")
async def dashboard(
    request: Request, 
    db: AsyncSession = Depends(get_async_session)
):
    """Main admin dashboard"""
    # Check authentication first
    current_user = await get_current_admin_user(request, db)
    if not current_user:
        return RedirectResponse(url="/admin/login", status_code=302)
    
    # Get stats
    stats = await get_dashboard_stats(db)
    
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "dashboard",
        "stats": stats
    })

@admin_router.get("/stats")
async def get_stats_api(
    request: Request,
    db: AsyncSession = Depends(get_async_session)
):
    """API endpoint for dashboard stats (for auto-refresh)"""
    # Check authentication first
    current_user = await get_current_admin_user(request, db)
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    # Get stats
    stats = await get_dashboard_stats(db)
    
    return JSONResponse(content=stats)

async def get_dashboard_stats(db: AsyncSession):
    """Get dashboard statistics"""
    # Total counts (now using unified Employee model)
    total_employees = await db.scalar(select(func.count(Employee.id)))
    total_system_users = await db.scalar(
        select(func.count(Employee.id)).where(Employee.is_system_user == True)
    )
    total_departments = await db.scalar(select(func.count(Department.id)))
    total_projects = await db.scalar(select(func.count(Project.id)))
    
    # Active counts
    active_employees = await db.scalar(
        select(func.count(Employee.id)).where(Employee.is_active == True)
    )
    
    # Recent activity (last 24 hours)
    recent_logins = await db.scalar(
        select(func.count(Employee.id)).where(
            Employee.last_login >= datetime.utcnow() - timedelta(hours=24)
        )
    )
    
    return {
        "total_users": total_system_users or 0,  # Now system users from Employee model
        "total_employees": total_employees or 0,
        "total_departments": total_departments or 0,
        "total_projects": total_projects or 0,
        "active_employees": active_employees or 0,
        "recent_logins": recent_logins or 0
    }

# Legacy user routes removed - now using unified Employee model

# Employees Management
@admin_router.get("/employees", response_class=HTMLResponse)
async def employees_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all employees"""
    result = await db.execute(
        select(Employee)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.base_location),
            selectinload(Employee.work_location),
            selectinload(Employee.project),
            selectinload(Employee.manager_l1)
        )
        .order_by(Employee.date_joined.desc())
        .limit(100)
    )
    employees = result.scalars().all()
    
    return templates.TemplateResponse("employees/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "employees",
        "employees": employees
    })

# Employee Detail View
@admin_router.get("/employees/{employee_id}", response_class=HTMLResponse)
async def employee_detail(
    employee_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific employee"""
    from src.models.rbac import Department
    from src.models.employee import EmployeeRole
    from src.models.rbac import Role
    from src.models.location import Location
    from src.models.project import Project
    from src.models.country import Country
    
    # Get the employee with related data using eager loading
    employee_result = await db.execute(
        select(Employee)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.base_location).selectinload(Location.country),
            selectinload(Employee.work_location).selectinload(Location.country),
            selectinload(Employee.project),
            selectinload(Employee.manager_l1)
        )
        .where(Employee.id == employee_id)
    )
    employee = employee_result.scalar_one_or_none()
    
    if not employee:
        raise HTTPException(status_code=404, detail="Employee not found")
    
    # Get employee roles
    roles_result = await db.execute(
        select(Role, EmployeeRole.assigned_at, EmployeeRole.is_active)
        .join(EmployeeRole, Role.id == EmployeeRole.role_id)
        .where(EmployeeRole.employee_id == employee.id)
        .order_by(Role.display_name)
    )
    employee_roles = roles_result.all()
    
    # Access relationships directly (now loaded via selectinload)
    department = employee.department
    base_location = employee.base_location
    work_location = employee.work_location
    project = employee.project
    manager_l1 = employee.manager_l1
    
    # Prepare employee data
    employee_data = {
        "id": str(employee.id),
        "employee_id": employee.employee_id,
        "full_name": employee.full_name,
        "display_name": employee.display_name,
        "email": employee.email,
        "phone": employee.phone,
        "mobile": employee.mobile,
        "title": employee.title,
        "job_title": employee.job_title,
        "date_joined": employee.date_joined,
        "employment_type": employee.employment_type.value if employee.employment_type else "UNKNOWN",
        "status": employee.status.value if employee.status else "UNKNOWN",
        "gender": employee.gender.value if employee.gender else None,
        "nationality": employee.nationality,
        "date_of_birth": employee.date_of_birth,
        "marital_status": employee.marital_status.value if employee.marital_status else None,
        "is_active": employee.is_active,
        "is_admin": employee.is_admin,
        "is_hr": employee.is_hr,
        "is_manager": employee.is_manager,
        "is_system_user": employee.is_system_user,
        "last_login": employee.last_login,
        "years_of_service": employee.years_of_service,
        "is_new_hire": employee.is_new_hire,
        "permission_level": employee.permission_level,
        "emergency_contact_name": employee.emergency_contact_name,
        "emergency_contact_phone": employee.emergency_contact_phone,
        "emergency_contact_relation": employee.emergency_contact_relation,
        "created_at": employee.created_at
    }
    
    # Prepare roles data
    roles_data = []
    for role, assigned_at, is_active in employee_roles:
        role_data = {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "role_type": role.role_type.value if role.role_type else "UNKNOWN",
            "assigned_at": assigned_at,
            "is_active": is_active
        }
        roles_data.append(role_data)
    
    # Prepare related data
    department_data = None
    if department:
        department_data = {
            "id": str(department.id),
            "name": department.name,
            "code": department.code,
            "description": department.description
        }
    
    base_location_data = None
    if base_location:
        base_location_data = {
            "id": str(base_location.id),
            "name": base_location.name,
            "location_code": base_location.location_code,
            "city": base_location.city,
            "country": base_location.country.name if hasattr(base_location, 'country') and base_location.country else "Unknown"
        }
    
    work_location_data = None
    if work_location:
        work_location_data = {
            "id": str(work_location.id),
            "name": work_location.name,
            "location_code": work_location.location_code,
            "city": work_location.city,
            "country": work_location.country.name if hasattr(work_location, 'country') and work_location.country else "Unknown"
        }
    
    project_data = None
    if project:
        project_data = {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "status": project.status.value if project.status else "UNKNOWN"
        }
    
    manager_data = None
    if manager_l1:
        manager_data = {
            "id": str(manager_l1.id),
            "employee_id": manager_l1.employee_id,
            "full_name": manager_l1.full_name,
            "email": manager_l1.email,
            "job_title": manager_l1.job_title
        }
    
    return templates.TemplateResponse("employees/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "employees",
        "employee": employee_data,
        "roles": roles_data,
        "department": department_data,
        "base_location": base_location_data,
        "work_location": work_location_data,
        "project": project_data,
        "manager": manager_data
    })

# Roles & Permissions Management
@admin_router.get("/roles", response_class=HTMLResponse)
async def roles_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all roles and permissions"""
    from src.models.rbac import Role, Permission, RolePermission
    from src.models.employee import EmployeeRole
    
    # Get all roles with pre-computed data
    roles_result = await db.execute(
        select(Role)
        .where(Role.is_active == True)
        .order_by(Role.created_at.desc())
    )
    roles = roles_result.scalars().all()
    
    # Get all permissions
    permissions_result = await db.execute(
        select(Permission)
        .where(Permission.is_active == True)
        .order_by(Permission.module, Permission.action)
    )
    permissions = permissions_result.scalars().all()
    
    # Pre-compute role data to avoid async issues in templates
    roles_data = []
    for role in roles:
        # Count employees for this role
        employee_count_result = await db.execute(
            select(func.count(EmployeeRole.id))
            .where(EmployeeRole.role_id == role.id)
            .where(EmployeeRole.is_active == True)
        )
        employee_count = employee_count_result.scalar() or 0
        
        # Count permissions for this role
        permission_count_result = await db.execute(
            select(func.count(RolePermission.id))
            .where(RolePermission.role_id == role.id)
            .where(RolePermission.is_granted == True)
        )
        permission_count = permission_count_result.scalar() or 0
        
        # Create role data dict with pre-computed values
        role_data = {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "description": role.description,
            "role_type": role.role_type.value if role.role_type else "UNKNOWN",
            "is_system_role": role.is_system_role,
            "is_active": role.is_active,
            "employee_count": employee_count,
            "permission_count": permission_count,
            "created_at": role.created_at
        }
        roles_data.append(role_data)
    
    # Pre-compute permissions data  
    permissions_data = []
    for permission in permissions:
        perm_data = {
            "id": str(permission.id),
            "name": permission.name,
            "display_name": permission.display_name,
            "description": permission.description,
            "module": permission.module.value if permission.module else "UNKNOWN",
            "action": permission.action.value if permission.action else "UNKNOWN",
            "scope": permission.scope.value if permission.scope else "UNKNOWN",
            "is_system_permission": permission.is_system_permission,
            "is_active": permission.is_active
        }
        permissions_data.append(perm_data)
    
    return templates.TemplateResponse("roles/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "roles",
        "roles": roles_data,
        "permissions": permissions_data
    })

# Role Detail View
@admin_router.get("/roles/{role_id}", response_class=HTMLResponse)
async def role_detail(
    role_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific role"""
    from src.models.rbac import Role, Permission, RolePermission
    from src.models.employee import EmployeeRole
    
    # Get the role
    role_result = await db.execute(
        select(Role).where(Role.id == role_id)
    )
    role = role_result.scalar_one_or_none()
    
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    
    # Get role permissions
    permissions_result = await db.execute(
        select(Permission, RolePermission.is_granted)
        .join(RolePermission, Permission.id == RolePermission.permission_id)
        .where(RolePermission.role_id == role.id)
        .order_by(Permission.module, Permission.action)
    )
    role_permissions = permissions_result.all()
    
    # Get employees with this role
    employees_result = await db.execute(
        select(Employee, EmployeeRole.assigned_at, EmployeeRole.is_active)
        .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
        .where(EmployeeRole.role_id == role.id)
        .order_by(Employee.first_name, Employee.last_name)
    )
    role_employees = employees_result.all()
    
    # Prepare role data
    role_data = {
        "id": str(role.id),
        "name": role.name,
        "display_name": role.display_name,
        "description": role.description,
        "role_type": role.role_type.value if role.role_type else "UNKNOWN",
        "is_system_role": role.is_system_role,
        "is_active": role.is_active,
        "created_at": role.created_at
    }
    
    # Prepare permissions data
    permissions_data = []
    for permission, is_granted in role_permissions:
        perm_data = {
            "id": str(permission.id),
            "name": permission.name,
            "display_name": permission.display_name,
            "description": permission.description,
            "module": permission.module.value if permission.module else "UNKNOWN",
            "action": permission.action.value if permission.action else "UNKNOWN",
            "scope": permission.scope.value if permission.scope else "UNKNOWN",
            "is_granted": is_granted
        }
        permissions_data.append(perm_data)
    
    # Prepare employees data
    employees_data = []
    for employee, assigned_at, is_active in role_employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "assigned_at": assigned_at,
            "is_active": is_active
        }
        employees_data.append(emp_data)
    
    return templates.TemplateResponse("roles/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "roles",
        "role": role_data,
        "permissions": permissions_data,
        "employees": employees_data
    })

# Permission Detail View
@admin_router.get("/permissions/{permission_id}", response_class=HTMLResponse)
async def permission_detail(
    permission_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific permission"""
    from src.models.rbac import Role, Permission, RolePermission
    
    # Get the permission
    permission_result = await db.execute(
        select(Permission).where(Permission.id == permission_id)
    )
    permission = permission_result.scalar_one_or_none()
    
    if not permission:
        raise HTTPException(status_code=404, detail="Permission not found")
    
    # Get roles that have this permission
    roles_result = await db.execute(
        select(Role, RolePermission.is_granted)
        .join(RolePermission, Role.id == RolePermission.role_id)
        .where(RolePermission.permission_id == permission.id)
        .order_by(Role.display_name)
    )
    permission_roles = roles_result.all()
    
    # Prepare permission data
    permission_data = {
        "id": str(permission.id),
        "name": permission.name,
        "display_name": permission.display_name,
        "description": permission.description,
        "module": permission.module.value if permission.module else "UNKNOWN",
        "action": permission.action.value if permission.action else "UNKNOWN",
        "scope": permission.scope.value if permission.scope else "UNKNOWN",
        "is_system_permission": permission.is_system_permission,
        "is_active": permission.is_active,
        "created_at": permission.created_at
    }
    
    # Prepare roles data
    roles_data = []
    for role, is_granted in permission_roles:
        role_data = {
            "id": str(role.id),
            "name": role.name,
            "display_name": role.display_name,
            "role_type": role.role_type.value if role.role_type else "UNKNOWN",
            "is_granted": is_granted,
            "is_active": role.is_active
        }
        roles_data.append(role_data)
    
    return templates.TemplateResponse("permissions/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "roles",
        "permission": permission_data,
        "roles": roles_data
    })

# System Health
@admin_router.get("/system-health", response_class=HTMLResponse)
async def system_health(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """System health dashboard"""
    health_data = await get_system_health(db)
    
    return templates.TemplateResponse("system/health.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "health",
        "health_data": health_data
    })

async def get_system_health(db: AsyncSession):
    """Get system health metrics"""
    try:
        # Database connectivity test
        db_status = "healthy"
        await db.execute(select(1))
        
        # Table row counts (updated for unified model)
        tables_info = {}
        for table_name, model in [
            ("employees", Employee),  # Now includes both employees and system users
            ("countries", Country),
            ("locations", Location),
            ("projects", Project),
            ("departments", Department)
        ]:
            try:
                count = await db.scalar(select(func.count(model.id)))
                tables_info[table_name] = {"count": count, "status": "ok"}
            except Exception as e:
                tables_info[table_name] = {"count": 0, "status": "error", "error": str(e)}
        
        # Add system users count separately for clarity
        try:
            system_users_count = await db.scalar(
                select(func.count(Employee.id)).where(Employee.is_system_user == True)
            )
            tables_info["system_users"] = {"count": system_users_count, "status": "ok"}
        except Exception as e:
            tables_info["system_users"] = {"count": 0, "status": "error", "error": str(e)}
        
        return {
            "database": {"status": db_status},
            "tables": tables_info,
            "timestamp": datetime.utcnow()
        }
        
    except Exception as e:
        return {
            "database": {"status": "error", "error": str(e)},
            "tables": {},
            "timestamp": datetime.utcnow()
        }

# Database Management
@admin_router.get("/database", response_class=HTMLResponse)
async def database_management(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Database management interface"""
    # Get table information (updated for unified model)
    tables_info = {}
    for table_name, model in [
        ("employees", Employee),  # Now unified employees/users table
        ("countries", Country),
        ("locations", Location),
        ("projects", Project),
        ("departments", Department)
    ]:
        count = await db.scalar(select(func.count(model.id)))
        tables_info[table_name] = count
    
    # Add system users count for clarity
    system_users_count = await db.scalar(
        select(func.count(Employee.id)).where(Employee.is_system_user == True)
    )
    tables_info["system_users"] = system_users_count
    
    return templates.TemplateResponse("system/database.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "database",
        "tables": tables_info
    })

# Seeds Management
@admin_router.get("/seeds", response_class=HTMLResponse)
async def seeds_management(
    request: Request,
    current_user: Employee = Depends(require_admin)
):
    """Data seeding management"""
    return templates.TemplateResponse("system/seeds.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "seeds"
    })

# API Documentation
@admin_router.get("/api-docs", response_class=HTMLResponse)
async def api_documentation(
    request: Request,
    current_user: Employee = Depends(require_admin)
):
    """API documentation interface"""
    return templates.TemplateResponse("developer/api-docs.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "api-docs"
    })

# JWT Token Generation Endpoint
@admin_router.post("/generate-jwt-token")
async def generate_jwt_token(
    request: Request,
    user_id: int = Form(...),
    expires_in_hours: int = Form(default=24),
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Generate JWT token for any user"""
    try:
        # Verify the target user exists
        result = await db.execute(
            select(Employee).where(Employee.id == user_id)
        )
        target_user = result.scalar_one_or_none()
        
        if not target_user:
            return JSONResponse(
                content={"error": "User not found"},
                status_code=404
            )
        
        # Create JWT token with custom expiration
        expires_delta = timedelta(hours=expires_in_hours)
        token = create_access_token(
            subject=target_user.id,
            expires_delta=expires_delta
        )
        
        # Log the action
        audit_log = AuditLog(
            user_id=current_user.id,
            action="GENERATE_JWT_TOKEN",
            table_name="employees",
            record_id=target_user.id,
            old_values={},
            new_values={
                "target_user": target_user.email,
                "expires_in_hours": expires_in_hours,
                "generated_by": current_user.email
            }
        )
        db.add(audit_log)
        await db.commit()
        
        return JSONResponse(content={
            "success": True,
            "user": {
                "id": str(target_user.id),
                "email": target_user.email,
                "full_name": target_user.full_name
            },
            "token": token,
            "expires_in_hours": expires_in_hours,
            "generated_by": current_user.email,
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to generate token: {str(e)}"},
            status_code=500
        )

# Get Users for JWT Generation
@admin_router.get("/users-for-jwt")
async def get_users_for_jwt(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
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
                "is_system_user": user.is_system_user
            }
            for user in users
        ]
        
        return JSONResponse(content={"users": users_data})
        
    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to fetch users: {str(e)}"},
            status_code=500
        )

# JWT Generator Page
@admin_router.get("/jwt-generator", response_class=HTMLResponse)
async def jwt_generator_page(
    request: Request,
    current_user: Employee = Depends(require_admin)
):
    """JWT Token generator page"""
    return templates.TemplateResponse("jwt-generator.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "jwt-generator"
    })

# Generate JWT Token by Credentials
@admin_router.post("/generate-jwt-token-by-credentials")
async def generate_jwt_token_by_credentials(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    expires_in_hours: int = Form(default=24),
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Generate JWT token using email and password authentication"""
    try:
        # Find and authenticate the target user
        result = await db.execute(
            select(Employee).where(
                and_(
                    Employee.email == email,
                    Employee.is_active == True
                )
            )
        )
        target_user = result.scalar_one_or_none()
        
        if not target_user:
            return JSONResponse(
                content={"error": "User not found or inactive"},
                status_code=404
            )
        
        # Verify password
        if not target_user.password_hash or not bcrypt.checkpw(password.encode(), target_user.password_hash.encode()):
            return JSONResponse(
                content={"error": "Invalid password"},
                status_code=401
            )
        
        # Create JWT token with custom expiration
        expires_delta = timedelta(hours=expires_in_hours)
        token = create_access_token(
            subject=target_user.id,
            expires_delta=expires_delta
        )
        
        # Log the action
        audit_log = AuditLog(
            user_id=current_user.id,
            action="GENERATE_JWT_TOKEN_BY_CREDENTIALS",
            table_name="employees",
            record_id=target_user.id,
            old_values={},
            new_values={
                "target_user": target_user.email,
                "expires_in_hours": expires_in_hours,
                "generated_by": current_user.email,
                "authentication_method": "email_password"
            }
        )
        db.add(audit_log)
        await db.commit()
        
        return JSONResponse(content={
            "success": True,
            "user": {
                "id": str(target_user.id),
                "email": target_user.email,
                "full_name": target_user.full_name
            },
            "token": token,
            "expires_in_hours": expires_in_hours,
            "generated_by": current_user.email,
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        return JSONResponse(
            content={"error": f"Failed to generate token: {str(e)}"},
            status_code=500
        )
# Organization Management Routes

# Departments Management
@admin_router.get("/departments", response_class=HTMLResponse)
async def departments_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all departments"""
    departments_result = await db.execute(
        select(Department)
        .order_by(Department.name)
    )
    departments = departments_result.scalars().all()
    
    # Pre-compute department data to avoid async issues in templates
    departments_data = []
    for dept in departments:
        # Count employees in this department
        employee_count_result = await db.execute(
            select(func.count(Employee.id))
            .where(Employee.department_id == dept.id)
            .where(Employee.is_active == True)
        )
        employee_count = employee_count_result.scalar() or 0
        
        dept_data = {
            "id": str(dept.id),
            "name": dept.name,
            "code": dept.code,
            "description": dept.description,
            "is_active": dept.is_active,
            "employee_count": employee_count,
            "created_at": dept.created_at
        }
        departments_data.append(dept_data)
    
    return templates.TemplateResponse("departments/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "departments",
        "departments": departments_data
    })

# Department Detail View
@admin_router.get("/departments/{department_id}", response_class=HTMLResponse)
async def department_detail(
    department_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific department"""
    # Get the department
    department_result = await db.execute(
        select(Department).where(Department.id == department_id)
    )
    department = department_result.scalar_one_or_none()
    
    if not department:
        raise HTTPException(status_code=404, detail="Department not found")
    
    # Get employees in this department
    employees_result = await db.execute(
        select(Employee)
        .where(Employee.department_id == department.id)
        .options(
            selectinload(Employee.base_location),
            selectinload(Employee.project),
            selectinload(Employee.manager_l1)
        )
        .order_by(Employee.first_name, Employee.last_name)
    )
    employees = employees_result.scalars().all()
    
    # Prepare department data
    department_data = {
        "id": str(department.id),
        "name": department.name,
        "code": department.code,
        "description": department.description,
        "is_active": department.is_active,
        "created_at": department.created_at
    }
    
    # Prepare employees data
    employees_data = []
    for employee in employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "job_title": employee.job_title,
            "is_active": employee.is_active,
            "is_manager": employee.is_manager,
            "location": employee.base_location.name if employee.base_location else "Not specified",
            "project": employee.project.name if employee.project else "Not assigned",
            "manager": employee.manager_l1.full_name if employee.manager_l1 else "No manager"
        }
        employees_data.append(emp_data)
    
    # Calculate stats
    total_employees = len(employees)
    active_employees = len([e for e in employees if e.is_active])
    managers = len([e for e in employees if e.is_manager])
    
    stats = {
        "total_employees": total_employees,
        "active_employees": active_employees,
        "inactive_employees": total_employees - active_employees,
        "managers": managers
    }
    
    return templates.TemplateResponse("departments/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "departments",
        "department": department_data,
        "employees": employees_data,
        "stats": stats
    })

# Locations Management
@admin_router.get("/locations", response_class=HTMLResponse)
async def locations_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all locations"""
    from src.models.country import Country
    
    locations_result = await db.execute(
        select(Location)
        .options(selectinload(Location.country))
        .order_by(Location.name)
    )
    locations = locations_result.scalars().all()
    
    # Pre-compute locations data to avoid async issues in templates
    locations_data = []
    for location in locations:
        # Count employees in this location (base location)
        employee_count_result = await db.execute(
            select(func.count(Employee.id))
            .where(Employee.base_location_id == location.id)
            .where(Employee.is_active == True)
        )
        employee_count = employee_count_result.scalar() or 0
        
        location_data = {
            "id": str(location.id),
            "name": location.name,
            "location_code": location.location_code,
            "location_type": location.location_type.value if location.location_type else "UNKNOWN",
            "city": location.city,
            "state": location.state,
            "country": location.country.name if location.country else "Unknown",
            "address_line1": location.address_line1,
            "phone": location.phone,
            "email": location.email,
            "is_active": location.is_active,
            "capacity": location.capacity,
            "employee_count": employee_count,
            "created_at": location.created_at
        }
        locations_data.append(location_data)
    
    return templates.TemplateResponse("locations/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "locations",
        "locations": locations_data
    })

# Location Detail View
@admin_router.get("/locations/{location_id}", response_class=HTMLResponse)
async def location_detail(
    location_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific location"""
    # Get the location with country relationship
    location_result = await db.execute(
        select(Location)
        .options(selectinload(Location.country))
        .where(Location.id == location_id)
    )
    location = location_result.scalar_one_or_none()
    
    if not location:
        raise HTTPException(status_code=404, detail="Location not found")
    
    # Get employees based at this location
    base_employees_result = await db.execute(
        select(Employee)
        .where(Employee.base_location_id == location.id)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.project),
            selectinload(Employee.manager_l1)
        )
        .order_by(Employee.first_name, Employee.last_name)
    )
    base_employees = base_employees_result.scalars().all()
    
    # Get employees working at this location
    work_employees_result = await db.execute(
        select(Employee)
        .where(Employee.work_location_id == location.id)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.project),
            selectinload(Employee.manager_l1)
        )
        .order_by(Employee.first_name, Employee.last_name)
    )
    work_employees = work_employees_result.scalars().all()
    
    # Get projects at this location
    projects_result = await db.execute(
        select(Project)
        .where(Project.location_id == location.id)
        .options(
            selectinload(Project.project_manager),
            selectinload(Project.technical_lead)
        )
        .order_by(Project.name)
    )
    projects = projects_result.scalars().all()
    
    # Prepare location data
    location_data = {
        "id": str(location.id),
        "name": location.name,
        "location_code": location.location_code,
        "location_type": location.location_type.value if location.location_type else "UNKNOWN",
        "address_line1": location.address_line1,
        "address_line2": location.address_line2,
        "city": location.city,
        "state": location.state,
        "postal_code": location.postal_code,
        "country": location.country.name if location.country else "Unknown",
        "latitude": float(location.latitude) if location.latitude else None,
        "longitude": float(location.longitude) if location.longitude else None,
        "phone": location.phone,
        "email": location.email,
        "timezone": location.timezone,
        "capacity": location.capacity,
        "is_active": location.is_active,
        "created_at": location.created_at
    }
    
    # Prepare employees data
    base_employees_data = []
    for employee in base_employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "job_title": employee.job_title,
            "department": employee.department.name if employee.department else "Not assigned",
            "project": employee.project.name if employee.project else "Not assigned",
            "is_active": employee.is_active
        }
        base_employees_data.append(emp_data)
    
    work_employees_data = []
    for employee in work_employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "job_title": employee.job_title,
            "department": employee.department.name if employee.department else "Not assigned",
            "project": employee.project.name if employee.project else "Not assigned",
            "is_active": employee.is_active
        }
        work_employees_data.append(emp_data)
    
    # Prepare projects data
    projects_data = []
    for project in projects:
        proj_data = {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "client_name": project.client_name,
            "status": project.status.value if project.status else "UNKNOWN",
            "project_manager": project.project_manager.full_name if project.project_manager else "Not assigned",
            "current_team_size": project.current_team_size,
            "is_active": project.is_active
        }
        projects_data.append(proj_data)
    
    # Calculate stats
    total_base_employees = len(base_employees)
    active_base_employees = len([e for e in base_employees if e.is_active])
    total_work_employees = len(work_employees)
    active_projects = len([p for p in projects if p.is_active])
    
    stats = {
        "total_base_employees": total_base_employees,
        "active_base_employees": active_base_employees,
        "total_work_employees": total_work_employees,
        "total_projects": len(projects),
        "active_projects": active_projects,
        "capacity_utilization": round((total_base_employees / location.capacity * 100) if location.capacity else 0, 1)
    }
    
    return templates.TemplateResponse("locations/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "locations",
        "location": location_data,
        "base_employees": base_employees_data,
        "work_employees": work_employees_data,
        "projects": projects_data,
        "stats": stats
    })

# Projects Management
@admin_router.get("/projects", response_class=HTMLResponse)
async def projects_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all projects"""
    projects_result = await db.execute(
        select(Project)
        .options(
            selectinload(Project.location),
            selectinload(Project.project_manager),
            selectinload(Project.technical_lead)
        )
        .order_by(Project.created_at.desc())
    )
    projects = projects_result.scalars().all()
    
    # Pre-compute projects data to avoid async issues in templates
    projects_data = []
    for project in projects:
        # Count employees in this project
        employee_count_result = await db.execute(
            select(func.count(Employee.id))
            .where(Employee.current_project_id == project.id)
            .where(Employee.is_active == True)
        )
        employee_count = employee_count_result.scalar() or 0
        
        project_data = {
            "id": str(project.id),
            "name": project.name,
            "project_code": project.project_code,
            "client_name": project.client_name,
            "domain": project.domain,
            "start_date": project.start_date,
            "planned_end_date": project.planned_end_date,
            "actual_end_date": project.actual_end_date,
            "status": project.status.value if project.status else "UNKNOWN",
            "location": project.location.name if project.location else "Not specified",
            "project_manager": project.project_manager.full_name if project.project_manager else "Not assigned",
            "technical_lead": project.technical_lead.full_name if project.technical_lead else "Not assigned",
            "planned_team_size": project.planned_team_size,
            "current_team_size": project.current_team_size,
            "employee_count": employee_count,
            "contract_value": project.contract_value,
            "currency": project.currency,
            "is_active": project.is_active,
            "is_billable": project.is_billable,
            "created_at": project.created_at
        }
        projects_data.append(project_data)
    
    return templates.TemplateResponse("projects/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "projects",
        "projects": projects_data
    })

# Project Detail View
@admin_router.get("/projects/{project_id}", response_class=HTMLResponse)
async def project_detail(
    project_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific project"""
    # Get the project with all relationships
    project_result = await db.execute(
        select(Project)
        .options(
            selectinload(Project.location),
            selectinload(Project.project_manager),
            selectinload(Project.technical_lead),
            selectinload(Project.presales),
            selectinload(Project.sales),
            selectinload(Project.delivery_head)
        )
        .where(Project.id == project_id)
    )
    project = project_result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Get employees assigned to this project
    employees_result = await db.execute(
        select(Employee)
        .where(Employee.current_project_id == project.id)
        .options(
            selectinload(Employee.department),
            selectinload(Employee.base_location),
            selectinload(Employee.manager_l1)
        )
        .order_by(Employee.first_name, Employee.last_name)
    )
    employees = employees_result.scalars().all()
    
    # Prepare project data
    project_data = {
        "id": str(project.id),
        "name": project.name,
        "project_code": project.project_code,
        "description": project.description,
        "client_name": project.client_name,
        "client_contact_email": project.client_contact_email,
        "client_contact_phone": project.client_contact_phone,
        "domain": project.domain,
        "start_date": project.start_date,
        "planned_end_date": project.planned_end_date,
        "actual_end_date": project.actual_end_date,
        "status": project.status.value if project.status else "UNKNOWN",
        "location": project.location.name if project.location else "Not specified",
        "project_manager": project.project_manager.full_name if project.project_manager else "Not assigned",
        "technical_lead": project.technical_lead.full_name if project.technical_lead else "Not assigned",
        "presales": project.presales.full_name if project.presales else "Not assigned",
        "sales": project.sales.full_name if project.sales else "Not assigned",
        "delivery_head": project.delivery_head.full_name if project.delivery_head else "Not assigned",
        "planned_team_size": project.planned_team_size,
        "current_team_size": project.current_team_size,
        "contract_value": project.contract_value,
        "currency": project.currency,
        "sow_document_url": project.sow_document_url,
        "is_active": project.is_active,
        "is_billable": project.is_billable,
        "created_at": project.created_at
    }
    
    # Prepare employees data
    employees_data = []
    for employee in employees:
        emp_data = {
            "id": str(employee.id),
            "employee_id": employee.employee_id,
            "full_name": employee.full_name,
            "email": employee.email,
            "job_title": employee.job_title,
            "department": employee.department.name if employee.department else "Not assigned",
            "location": employee.base_location.name if employee.base_location else "Not specified",
            "manager": employee.manager_l1.full_name if employee.manager_l1 else "No manager",
            "is_active": employee.is_active
        }
        employees_data.append(emp_data)
    
    # Calculate project metrics
    total_employees = len(employees)
    active_employees = len([e for e in employees if e.is_active])
    
    # Calculate project duration
    project_duration_days = None
    if project.start_date:
        end_date = project.actual_end_date or project.planned_end_date
        if end_date:
            project_duration_days = (end_date - project.start_date).days
    
    # Calculate team utilization
    team_utilization = None
    if project.planned_team_size and project.planned_team_size > 0:
        team_utilization = round((total_employees / project.planned_team_size * 100), 1)
    
    stats = {
        "total_employees": total_employees,
        "active_employees": active_employees,
        "inactive_employees": total_employees - active_employees,
        "planned_team_size": project.planned_team_size,
        "team_utilization": team_utilization,
        "project_duration_days": project_duration_days,
        "contract_value": project.contract_value,
        "currency": project.currency
    }
    
    return templates.TemplateResponse("projects/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "projects",
        "project": project_data,
        "employees": employees_data,
        "stats": stats
    })


# Shifts Management
@admin_router.get("/shifts", response_class=HTMLResponse)
async def shifts_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all shifts"""
    result = await db.execute(
        select(Shift)
        .where(Shift.is_active == True)
        .order_by(Shift.shift_type, Shift.start_time)
    )
    shifts = result.scalars().all()
    
    # Group shifts by type for better display
    shifts_by_type = {}
    total_shifts = len(shifts)
    overnight_shifts = 0
    
    for shift in shifts:
        shift_type = shift.shift_type or "UNDEFINED"
        if shift_type not in shifts_by_type:
            shifts_by_type[shift_type] = []
        
        shift_data = {
            "id": str(shift.id),
            "name": shift.name,
            "code": shift.code,
            "description": shift.description,
            "start_time": shift.start_time.strftime('%H:%M'),
            "end_time": shift.calculated_end_time.strftime('%H:%M'),
            "duration_hours": shift.duration_hours,
            "total_work_hours": shift.total_work_hours,
            "is_overnight": shift.is_overnight,
            "is_default": shift.is_default,
            "shift_type": shift_type,
            "color_code": shift.color_code,
            "break_duration_minutes": shift.break_duration_minutes or 0,
            "meal_break_duration_minutes": shift.meal_break_duration_minutes or 0,
            "created_at": shift.created_at,
            "spans_midnight": shift.spans_midnight
        }
        shifts_by_type[shift_type].append(shift_data)
        
        if shift.is_overnight:
            overnight_shifts += 1
    
    # Calculate statistics
    stats = {
        "total_shifts": total_shifts,
        "overnight_shifts": overnight_shifts,
        "day_shifts": total_shifts - overnight_shifts,
        "shift_types": len(shifts_by_type),
        "default_shifts": len([s for s in shifts if s.is_default])
    }
    
    return templates.TemplateResponse("shifts/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "shifts",
        "shifts_by_type": shifts_by_type,
        "stats": stats
    })


# Shift Detail View
@admin_router.get("/shifts/{shift_id}", response_class=HTMLResponse)
async def shift_detail(
    shift_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """View detailed information about a specific shift"""
    # Get the shift with creator information
    shift_result = await db.execute(
        select(Shift)
        .options(selectinload(Shift.created_by))
        .where(Shift.id == shift_id)
    )
    shift = shift_result.scalar_one_or_none()
    
    if not shift:
        raise HTTPException(status_code=404, detail="Shift not found")
    
    # Prepare shift data
    shift_data = {
        "id": str(shift.id),
        "name": shift.name,
        "code": shift.code,
        "description": shift.description,
        "start_time": shift.start_time.strftime('%H:%M'),
        "end_time": shift.calculated_end_time.strftime('%H:%M'),
        "duration_hours": shift.duration_hours,
        "total_work_hours": shift.total_work_hours,
        "is_overnight": shift.is_overnight,
        "is_active": shift.is_active,
        "is_default": shift.is_default,
        "shift_type": shift.shift_type or "UNDEFINED",
        "color_code": shift.color_code,
        "break_duration_minutes": shift.break_duration_minutes or 0,
        "meal_break_duration_minutes": shift.meal_break_duration_minutes or 0,
        "created_at": shift.created_at,
        "updated_at": shift.updated_at,
        "spans_midnight": shift.spans_midnight,
        "created_by": shift.created_by.full_name if shift.created_by else "System"
    }
    
    # Calculate additional metrics
    effective_hours = shift.total_work_hours
    efficiency = round((effective_hours / shift.duration_hours * 100), 1) if shift.duration_hours > 0 else 0
    
    metrics = {
        "total_duration": shift.duration_hours,
        "effective_work_hours": effective_hours,
        "break_hours": (shift.break_duration_minutes or 0) / 60,
        "meal_hours": (shift.meal_break_duration_minutes or 0) / 60,
        "efficiency_percentage": efficiency,
        "spans_days": 2 if shift.spans_midnight else 1
    }
    
    return templates.TemplateResponse("shifts/detail.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "shifts",
        "shift": shift_data,
        "metrics": metrics
    })


# File Upload Utility (HR/Manager/Admin Only)
async def require_hr_manager_admin(current_user: Employee = Depends(get_current_admin_user)):
    """Dependency to require HR, Manager, or Admin access"""
    if not (current_user.is_admin or current_user.is_hr or current_user.is_manager):
        raise HTTPException(
            status_code=403,
            detail="HR, Manager, or Admin access required"
        )
    return current_user


@admin_router.get("/file-upload", response_class=HTMLResponse)
async def file_upload_page(
    request: Request,
    current_user: Employee = Depends(require_hr_manager_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """File upload utility page for HR/Manager/Admin users"""
    
    # Get recent uploads
    recent_uploads_result = await db.execute(
        select(UploadedFile)
        .where(UploadedFile.is_active == True)
        .order_by(UploadedFile.uploaded_at.desc())
        .limit(10)
    )
    recent_uploads = recent_uploads_result.scalars().all()
    
    # Prepare uploads data
    uploads_data = []
    for upload in recent_uploads:
        upload_data = {
            "id": str(upload.id),
            "original_filename": upload.original_filename,
            "stored_filename": upload.stored_filename,
            "category": upload.category,
            "size_mb": upload.size_mb,
            "uploaded_at": upload.uploaded_at,
            "is_processed": upload.is_processed,
            "processing_status": upload.processing_status,
            "file_exists": upload.file_exists
        }
        uploads_data.append(upload_data)
    
    # Calculate stats
    total_uploads_result = await db.execute(
        select(func.count(UploadedFile.id))
        .where(UploadedFile.is_active == True)
    )
    total_uploads = total_uploads_result.scalar() or 0
    
    shift_uploads_result = await db.execute(
        select(func.count(UploadedFile.id))
        .where(UploadedFile.category == "shifts")
        .where(UploadedFile.is_active == True)
    )
    shift_uploads = shift_uploads_result.scalar() or 0
    
    pending_uploads_result = await db.execute(
        select(func.count(UploadedFile.id))
        .where(UploadedFile.processing_status == "pending")
        .where(UploadedFile.is_active == True)
    )
    pending_uploads = pending_uploads_result.scalar() or 0
    
    stats = {
        "total_uploads": total_uploads,
        "shift_uploads": shift_uploads,
        "general_uploads": total_uploads - shift_uploads,
        "pending_uploads": pending_uploads
    }
    
    return templates.TemplateResponse("file-upload/upload.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "file-upload",
        "recent_uploads": uploads_data,
        "stats": stats
    })


@admin_router.post("/file-upload/submit")
async def handle_file_upload(
    request: Request,
    file: UploadFile = File(...),
    category: str = Form(default="uploads"),
    description: Optional[str] = Form(default=None),
    current_user: Employee = Depends(require_hr_manager_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Handle file upload from admin portal"""
    
    try:
        # Save file using the upload service
        file_info = await file_upload_service.save_file(
            file=file,
            category=category,
            user_id=str(current_user.id)
        )
        
        # Create database record for audit tracking
        uploaded_file = UploadedFile(
            original_filename=file_info['original_filename'],
            stored_filename=file_info['stored_filename'],
            file_hash=file_info['file_hash'],
            file_path=file_info['file_path'],
            relative_path=file_info['relative_path'],
            category=file_info['category'],
            mime_type=file_info['mime_type'],
            file_extension=file_info['extension'],
            size_bytes=file_info['size_bytes'],
            size_mb=file_info['size_mb'],
            uploaded_by=current_user.id,
            file_metadata=json.dumps({
                'description': description,
                'upload_method': 'admin_portal',
                'client_info': 'Admin Portal File Upload'
            })
        )
        
        db.add(uploaded_file)
        await db.commit()
        await db.refresh(uploaded_file)
        
        # If this is a shift schedule, create additional tracking record
        if category == "shifts":
            shift_upload = ShiftScheduleUpload(
                file_id=uploaded_file.id,
                uploaded_by=current_user.id,
                import_status="pending"
            )
            db.add(shift_upload)
            await db.commit()
        
        # Return success response (redirect to upload page with success message)
        return RedirectResponse(
            url=f"/admin/file-upload?success=File uploaded successfully: {file_info['stored_filename']}",
            status_code=302
        )
        
    except HTTPException as e:
        # Return error response (redirect to upload page with error message)
        return RedirectResponse(
            url=f"/admin/file-upload?error={e.detail}",
            status_code=302
        )
    except Exception as e:
        # Return error response (redirect to upload page with error message)
        return RedirectResponse(
            url=f"/admin/file-upload?error=Upload failed: {str(e)}",
            status_code=302
        )


@admin_router.get("/file-upload/list", response_class=HTMLResponse)
async def file_upload_list(
    request: Request,
    category: Optional[str] = None,
    current_user: Employee = Depends(require_hr_manager_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """List all uploaded files"""
    
    # Build query
    query = select(UploadedFile).where(UploadedFile.is_active == True)
    
    if category:
        query = query.where(UploadedFile.category == category)
    
    query = query.order_by(UploadedFile.uploaded_at.desc()).limit(100)
    
    # Execute query
    result = await db.execute(query)
    files = result.scalars().all()
    
    # Prepare files data
    files_data = []
    for file in files:
        file_data = {
            "id": str(file.id),
            "original_filename": file.original_filename,
            "stored_filename": file.stored_filename,
            "category": file.category,
            "size_mb": file.size_mb,
            "uploaded_at": file.uploaded_at,
            "is_processed": file.is_processed,
            "processing_status": file.processing_status,
            "file_exists": file.file_exists,
            "relative_path": file.relative_path
        }
        files_data.append(file_data)
    
    return templates.TemplateResponse("file-upload/list.html", {
        "request": request,
        "current_user": current_user,
        "active_page": "file-upload",
        "files": files_data,
        "category_filter": category
    })


# ============================================================================
# ROSTER MANAGEMENT ROUTES
# ============================================================================

@admin_router.get("/rosters", response_class=HTMLResponse)
async def roster_list(
    request: Request,
    page: int = 1,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user)
):
    """List all roster submissions with pagination and filtering"""
    if not current_user:
        return RedirectResponse(url="/admin/login", status_code=302)
    
    logger = get_logger(__name__)
    page_size = 25
    offset = (page - 1) * page_size
    
    try:
        # Build base query
        query = select(RosterSubmission).options(
            selectinload(RosterSubmission.submitted_by),
            selectinload(RosterSubmission.processed_by)
        )
        
        # Apply status filter
        if status and status != 'all':
            query = query.where(RosterSubmission.status == status.upper())
        
        # Add ordering and pagination
        query = query.order_by(RosterSubmission.created_at.desc())
        
        # Get total count for pagination
        count_query = select(func.count(RosterSubmission.id))
        if status and status != 'all':
            count_query = count_query.where(RosterSubmission.status == status.upper())
        
        total_result = await db.execute(count_query)
        total_rosters = total_result.scalar()
        
        # Get paginated results
        paginated_query = query.offset(offset).limit(page_size)
        result = await db.execute(paginated_query)
        rosters = result.scalars().all()
        
        # Calculate pagination info
        total_pages = (total_rosters + page_size - 1) // page_size
        has_prev = page > 1
        has_next = page < total_pages
        
        # Prepare roster data for template
        rosters_data = []
        for roster in rosters:
            roster_data = {
                "id": str(roster.id),
                "title": roster.title,
                "description": roster.description or "",
                "roster_start_date": roster.roster_start_date,
                "roster_end_date": roster.roster_end_date,
                "total_employees": roster.total_employees,
                "total_rows": roster.total_rows,
                "status": roster.status.value,
                "status_color": get_roster_status_color(roster.status.value),
                "successful_entries": roster.successful_entries,
                "failed_entries": roster.failed_entries,
                "submitted_by": {
                    "name": f"{roster.submitted_by.first_name} {roster.submitted_by.last_name}",
                    "email": roster.submitted_by.email
                } if roster.submitted_by else None,
                "submitted_at": roster.submitted_at,
                "processed_by": {
                    "name": f"{roster.processed_by.first_name} {roster.processed_by.last_name}",
                    "email": roster.processed_by.email
                } if roster.processed_by else None,
                "processed_at": roster.processed_at,
                "created_at": roster.created_at,
                "updated_at": roster.updated_at
            }
            rosters_data.append(roster_data)
        
        # Get status counts for filter tabs
        status_counts = {}
        for status_val in ['DRAFT', 'SUBMITTED', 'PROCESSING', 'COMPLETED', 'FAILED', 'CANCELLED']:
            count_query = select(func.count(RosterSubmission.id)).where(RosterSubmission.status == status_val)
            result = await db.execute(count_query)
            status_counts[status_val.lower()] = result.scalar()
        
        return templates.TemplateResponse("rosters/list.html", {
            "request": request,
            "current_user": current_user,
            "active_page": "rosters",
            "rosters": rosters_data,
            "status_filter": status or 'all',
            "status_counts": status_counts,
            "total_rosters": total_rosters,
            "page": page,
            "total_pages": total_pages,
            "has_prev": has_prev,
            "has_next": has_next,
            "prev_page": page - 1 if has_prev else None,
            "next_page": page + 1 if has_next else None
        })
        
    except Exception as e:
        logger.error(f"Error loading roster list: {e}")
        raise HTTPException(status_code=500, detail="Failed to load roster list")


@admin_router.get("/rosters/{roster_id}", response_class=HTMLResponse)
async def roster_detail(
    request: Request,
    roster_id: str,
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_admin_user)
):
    """View detailed information about a specific roster submission"""
    if not current_user:
        return RedirectResponse(url="/admin/login", status_code=302)
    
    logger = get_logger(__name__)
    
    try:
        # Get roster with related data
        query = select(RosterSubmission).options(
            selectinload(RosterSubmission.submitted_by),
            selectinload(RosterSubmission.processed_by)
        ).where(RosterSubmission.id == roster_id)
        
        result = await db.execute(query)
        roster = result.scalar_one_or_none()
        
        if not roster:
            raise HTTPException(status_code=404, detail="Roster submission not found")
        
        # Get processing logs
        logs_query = select(RosterProcessingLog).where(
            RosterProcessingLog.roster_submission_id == roster_id
        ).order_by(RosterProcessingLog.logged_at.desc())
        
        logs_result = await db.execute(logs_query)
        processing_logs = logs_result.scalars().all()
        
        # Prepare roster data
        roster_data = {
            "id": str(roster.id),
            "title": roster.title,
            "description": roster.description or "",
            "roster_start_date": roster.roster_start_date,
            "roster_end_date": roster.roster_end_date,
            "total_employees": roster.total_employees,
            "total_rows": roster.total_rows,
            "status": roster.status.value,
            "status_color": get_roster_status_color(roster.status.value),
            "successful_entries": roster.successful_entries,
            "failed_entries": roster.failed_entries,
            "week_off_config": roster.week_off_config,
            "validation_errors": roster.validation_errors,
            "processing_logs_data": roster.processing_logs,
            "submitted_by": {
                "name": f"{roster.submitted_by.first_name} {roster.submitted_by.last_name}",
                "email": roster.submitted_by.email,
                "id": str(roster.submitted_by.id)
            } if roster.submitted_by else None,
            "submitted_at": roster.submitted_at,
            "processed_by": {
                "name": f"{roster.processed_by.first_name} {roster.processed_by.last_name}",
                "email": roster.processed_by.email,
                "id": str(roster.processed_by.id)
            } if roster.processed_by else None,
            "processed_at": roster.processed_at,
            "created_at": roster.created_at,
            "updated_at": roster.updated_at
        }
        
        # Prepare processing logs
        logs_data = []
        for log in processing_logs:
            log_data = {
                "id": str(log.id),
                "step": log.step,
                "message": log.message,
                "level": log.level,
                "level_color": get_log_level_color(log.level),
                "context_data": log.context_data,
                "logged_at": log.logged_at
            }
            logs_data.append(log_data)
        
        return templates.TemplateResponse("rosters/detail.html", {
            "request": request,
            "current_user": current_user,
            "active_page": "rosters",
            "roster": roster_data,
            "processing_logs": logs_data
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error loading roster detail: {e}")
        raise HTTPException(status_code=500, detail="Failed to load roster details")


def get_roster_status_color(status: str) -> str:
    """Get color class for roster status"""
    status_colors = {
        'DRAFT': 'warning',
        'SUBMITTED': 'info',
        'PROCESSING': 'primary',
        'COMPLETED': 'success',
        'FAILED': 'danger',
        'CANCELLED': 'secondary'
    }
    return status_colors.get(status, 'secondary')


def get_log_level_color(level: str) -> str:
    """Get color class for log level"""
    level_colors = {
        'INFO': 'info',
        'WARNING': 'warning',
        'ERROR': 'danger',
        'SUCCESS': 'success'
    }
    return level_colors.get(level, 'secondary')


# Roster delete endpoint
@admin_router.delete("/rosters/{roster_id}")
async def delete_roster(
    request: Request,  
    roster_id: str,
    db: AsyncSession = Depends(get_async_session)
):
    """Delete a roster submission (soft delete)"""
    try:
        from src.services.roster_service import RosterService
        
        service = RosterService(db)
        success = await service.delete_roster_submission(UUID(roster_id))
        
        if not success:
            return JSONResponse(
                status_code=404,
                content={"success": False, "message": "Roster not found"}
            )
        
        return JSONResponse(
            content={
                "success": True, 
                "message": "Roster deleted successfully",
                "redirect": "/admin/rosters"
            }
        )
        
    except Exception as e:
        logger = get_logger(__name__)
        logger.error(f"Error deleting roster {roster_id}: {e}")
        return JSONResponse(
            status_code=500,
            content={"success": False, "message": f"Failed to delete roster: {str(e)}"}
        )
