from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from src.api import employees
from src.api.v1.endpoints import (
    approval_router,
    attendance_report,
    audit,
    auth,
    compoff_router,
    dev_tools,
    grade,
    leave,
    legal_employer,
    notifications,
    punch,
    rbac,
    regularization,
    roster,
    scheduler,
    shift_management,
)
from src.core.config import get_settings
from src.db.database import get_async_session
from src.services.cache_service import get_cache_service

settings = get_settings()

api_router = APIRouter()


# Health check endpoints for API v1
@api_router.get("/health")
async def health_check():
    """Basic health check endpoint for API v1"""
    return {"status": "healthy", "version": settings.app_version}


@api_router.get("/health/detailed")
async def detailed_health_check(db: AsyncSession = Depends(get_async_session)):
    """Detailed health check including database and Redis status"""
    health_status = {
        "status": "healthy",
        "version": settings.app_version,
        "timestamp": str(datetime.utcnow()),
        "services": {},
    }

    # Check database connectivity
    try:
        await db.execute("SELECT 1")
        health_status["services"]["database"] = {
            "status": "healthy",
            "message": "Database connection successful",
        }
    except Exception as e:
        health_status["status"] = "unhealthy"
        health_status["services"]["database"] = {
            "status": "unhealthy",
            "message": f"Database connection failed: {str(e)}",
        }

    # Check Redis connectivity
    cache_service = get_cache_service()
    redis_healthy = await cache_service.health_check()

    if redis_healthy:
        health_status["services"]["redis"] = {
            "status": "healthy",
            "message": "Redis connection successful",
        }
    else:
        health_status["services"]["redis"] = {
            "status": "degraded",
            "message": "Redis unavailable - using database fallback",
        }

    # Check scheduler service
    try:
        from src.services.scheduler_service import get_scheduler_status

        scheduler_status = get_scheduler_status()

        if scheduler_status["running"]:
            health_status["services"]["scheduler"] = {
                "status": "healthy",
                "message": f"Scheduler running with {scheduler_status['active_jobs']} active jobs",
                "active_jobs": scheduler_status["active_jobs"],
                "next_execution": scheduler_status["next_execution"],
            }
        else:
            health_status["status"] = "degraded"
            health_status["services"]["scheduler"] = {
                "status": "unhealthy",
                "message": "Scheduler is not running",
            }
    except Exception as e:
        health_status["status"] = "degraded"
        health_status["services"]["scheduler"] = {
            "status": "error",
            "message": f"Scheduler health check failed: {str(e)}",
        }

    return health_status


api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(employees.router)
api_router.include_router(rbac.router)
api_router.include_router(dev_tools.router)
api_router.include_router(roster.router)
api_router.include_router(leave.router)
api_router.include_router(punch.router)
api_router.include_router(audit.router)
# Workflow router removed - using lightweight approval.py system
api_router.include_router(notifications.router)
api_router.include_router(attendance_report.router)
# Temporary backward compatibility for frontend - TODO: Remove once frontend is updated
api_router.include_router(attendance_report.router, prefix="/api")
api_router.include_router(legal_employer.router)
api_router.include_router(grade.router)
api_router.include_router(
    shift_management.router, prefix="/shift-management", tags=["shift-management"]
)
# Approval system routers from dev-mansi1 branch
api_router.include_router(regularization.router)
api_router.include_router(compoff_router.router)
api_router.include_router(approval_router.router)
# Scheduler management router
api_router.include_router(scheduler.router)
