"""Dashboard routes for admin portal"""

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin.dependencies.auth import get_current_admin_user, require_admin
from src.admin.services.stats_service import get_dashboard_stats
from src.db.database import get_async_session
from src.models.employee import Employee

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request, 
    db: AsyncSession = Depends(get_async_session)
):
    """Main admin dashboard"""
    # Check authentication first
    current_user = await get_current_admin_user(request, db)
    if not current_user:
        return RedirectResponse(url="/admin/login", status_code=302)

    # Get stats with optimized queries
    stats = await get_dashboard_stats(db)

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "dashboard",
            "stats": stats,
        },
    )


@router.get("/stats", response_class=JSONResponse)
async def get_stats_api(
    request: Request, 
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """API endpoint for dashboard stats (for auto-refresh)"""
    stats = await get_dashboard_stats(db)
    return JSONResponse(content=stats)


@router.get("/system-health", response_class=HTMLResponse)
async def system_health(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """System health dashboard"""
    from sqlalchemy import select, func
    from src.models.country import Country
    from src.models.location import Location
    from src.models.project import Project
    from src.models.departments import Department
    from datetime import datetime
    
    try:
        # Database connectivity test
        db_status = "healthy"
        await db.execute(select(1))

        # Table row counts with optimized queries
        tables_info = {}
        
        # Use a single query to get multiple counts where possible
        for table_name, model in [
            ("employees", Employee),
            ("countries", Country),
            ("locations", Location),
            ("projects", Project),
            ("departments", Department),
        ]:
            try:
                count = await db.scalar(select(func.count(model.id)))
                tables_info[table_name] = {"count": count, "status": "ok"}
            except Exception as e:
                tables_info[table_name] = {
                    "count": 0,
                    "status": "error",
                    "error": str(e),
                }

        # Add system users count separately
        try:
            system_users_count = await db.scalar(
                select(func.count(Employee.id)).where(Employee.is_system_user == True)
            )
            tables_info["system_users"] = {"count": system_users_count, "status": "ok"}
        except Exception as e:
            tables_info["system_users"] = {
                "count": 0,
                "status": "error",
                "error": str(e),
            }

        health_data = {
            "database": {"status": db_status},
            "tables": tables_info,
            "timestamp": datetime.utcnow(),
        }

    except Exception as e:
        health_data = {
            "database": {"status": "error", "error": str(e)},
            "tables": {},
            "timestamp": datetime.utcnow(),
        }

    return templates.TemplateResponse(
        "system/health.html",
        {
            "request": request,
            "current_user": current_user,
            "active_page": "health",
            "health_data": health_data,
        },
    )
