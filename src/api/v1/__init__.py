from fastapi import APIRouter

from src.api.v1.endpoints import auth, rbac, dev_tools, roster, leave, punch
from src.api import employees
from src.core.config import get_settings

settings = get_settings()

api_router = APIRouter()

# Health check endpoint for API v1
@api_router.get("/health")
async def health_check():
    """Health check endpoint for API v1"""
    return {"status": "healthy", "version": settings.app_version}

api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(employees.router)
api_router.include_router(rbac.router)
api_router.include_router(dev_tools.router)
api_router.include_router(roster.router)
api_router.include_router(leave.router)
api_router.include_router(punch.router)