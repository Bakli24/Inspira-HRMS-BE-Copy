"""Dashboard statistics service"""

from datetime import datetime, timedelta
from typing import Any, Dict

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.departments import Department
from src.models.employee import Employee
from src.models.project import Project


async def get_dashboard_stats(db: AsyncSession) -> Dict[str, Any]:
    """Get dashboard statistics with optimized queries"""

    # Use single query with multiple aggregations where possible
    stats_result = await db.execute(
        select(
            func.count(Employee.id).label("total_employees"),
            func.count(Employee.id)
            .filter(Employee.is_system_user is True)
            .label("total_system_users"),
            func.count(Employee.id).filter(Employee.is_active is True).label("active_employees"),
            func.count(Employee.id)
            .filter(Employee.last_login >= datetime.utcnow() - timedelta(hours=24))
            .label("recent_logins"),
        )
    )
    stats = stats_result.first()

    # Get department and project counts separately (different tables)
    total_departments = await db.scalar(select(func.count(Department.id)))
    total_projects = await db.scalar(select(func.count(Project.id)))

    return {
        "total_users": stats.total_system_users or 0,
        "total_employees": stats.total_employees or 0,
        "total_departments": total_departments or 0,
        "total_projects": total_projects or 0,
        "active_employees": stats.active_employees or 0,
        "recent_logins": stats.recent_logins or 0,
    }
