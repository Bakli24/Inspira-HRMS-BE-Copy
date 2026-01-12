"""Admin portal routers initialization"""

from fastapi import APIRouter

from .api import router as api_router
from .audit import router as audit_router
from .auth import router as auth_router
from .dashboard import router as dashboard_router
from .departments import router as departments_router
from .employees import router as employees_router
from .grades import router as grades_router
from .leaves import router as leaves_router
from .legal_employers import router as legal_employers_router
from .locations import router as locations_router
from .projects import router as projects_router
from .roles import router as roles_router
from .rosters import router as rosters_router
from .shifts import router as shifts_router
from .tasks import router as tasks_router
from .workflows import router as workflows_router
from .group_term_insurance import router as group_term_insurance_router
from .group_mediclaim_policy import router as group_mediclaim_policy_router
from .employee_benefits import router as employee_benefits_router

# Create main admin router
admin_router = APIRouter(prefix="/admin")

# Include all sub-routers
admin_router.include_router(auth_router, tags=["auth"])
admin_router.include_router(dashboard_router, tags=["dashboard"])
admin_router.include_router(employees_router, prefix="/employees", tags=["employees"])
admin_router.include_router(departments_router, prefix="/departments", tags=["departments"])
admin_router.include_router(roles_router, prefix="/roles", tags=["roles"])
admin_router.include_router(locations_router, prefix="/locations", tags=["locations"])
admin_router.include_router(projects_router, prefix="/projects", tags=["projects"])
admin_router.include_router(
    legal_employers_router, prefix="/legal-employers", tags=["legal-employers"]
)
admin_router.include_router(grades_router, prefix="/grades", tags=["grades"])
admin_router.include_router(workflows_router, prefix="/workflows", tags=["workflows"])
admin_router.include_router(shifts_router, prefix="/shifts", tags=["shifts"])
admin_router.include_router(rosters_router, prefix="/rosters", tags=["rosters"])
admin_router.include_router(leaves_router, prefix="/leaves", tags=["leaves"])
admin_router.include_router(tasks_router, prefix="/tasks", tags=["tasks"])
admin_router.include_router(
    group_term_insurance_router,
    prefix="/group-term-insurance",
    tags=["group-term-insurance"],
)
admin_router.include_router(
    group_mediclaim_policy_router,
    prefix="/group-mediclaim-policy",
    tags=["group-mediclaim-policy"],
)
admin_router.include_router(
    employee_benefits_router,
    prefix="/employee-benefits",
    tags=["employee-benefits"],
)
admin_router.include_router(audit_router, tags=["audit"])
admin_router.include_router(api_router, prefix="/api", tags=["api"])

# Export for backward compatibility
__all__ = ["admin_router"]
