"""Dashboard statistics service"""

from datetime import datetime, timedelta
from typing import Any, Dict

from sqlalchemy import func, select, distinct
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.departments import Department
from src.models.employee import Employee
from src.models.project import Project
from src.models.grade import Grade
from src.models.group_mediclaim_policy import GroupMediclaimPolicy
from src.models.group_term_insurance import GroupTermInsurance


async def get_dashboard_stats(db: AsyncSession) -> Dict[str, Any]:
    """Get dashboard statistics with optimized queries"""

    # Use single query with multiple aggregations where possible
    stats_result = await db.execute(
        select(
            func.count(Employee.id).label("total_employees"),
            func.count(Employee.id)
            .filter(Employee.is_system_user == True)
            .label("total_system_users"),
            func.count(Employee.id).filter(Employee.is_active == True).label("active_employees"),
            func.count(Employee.id)
            .filter(Employee.last_login >= datetime.utcnow() - timedelta(hours=24))
            .label("recent_logins"),
        )
    )
    stats = stats_result.first()

    # Get department and project counts separately (different tables)
    total_departments = await db.scalar(select(func.count(Department.id)))
    total_projects = await db.scalar(select(func.count(Project.id)))

    # Get total dependents
    mediclaim_dependents = await db.scalar(
        select(func.count(GroupMediclaimPolicy.id)).where(GroupMediclaimPolicy.active == True)
    )
    insurance_dependents = await db.scalar(
        select(func.count(GroupTermInsurance.id)).where(GroupTermInsurance.active == True)
    )

    # Get coverage by grade
    # An employee is "covered" if they have at least one active mediclaim or insurance record
    # We want a count of such employees    # Subqueries for Mediclaim
    mediclaim_emp_ids = select(GroupMediclaimPolicy.emp_id).where(GroupMediclaimPolicy.active == True).distinct().subquery()
    mediclaim_counts_sub = (
        select(GroupMediclaimPolicy.emp_id, func.count(GroupMediclaimPolicy.id).label("cnt"))
        .where(GroupMediclaimPolicy.active == True)
        .group_by(GroupMediclaimPolicy.emp_id)
        .subquery()
    )

    # Subqueries for Insurance
    insurance_emp_ids = select(GroupTermInsurance.emp_id).where(GroupTermInsurance.active == True).distinct().subquery()
    insurance_counts_sub = (
        select(GroupTermInsurance.emp_id, func.count(GroupTermInsurance.id).label("cnt"))
        .where(GroupTermInsurance.active == True)
        .group_by(GroupTermInsurance.emp_id)
        .subquery()
    )
    
    # Mediclaim Coverage Query
    mediclaim_query = (
        select(
            Grade.name, 
            func.count(distinct(mediclaim_emp_ids.c.emp_id)).label("employee_count"),
            func.sum(func.coalesce(mediclaim_counts_sub.c.cnt, 0)).label("dependent_count")
        )
        .select_from(Grade)
        .outerjoin(Employee, Employee.grade_id == Grade.id)
        .outerjoin(mediclaim_emp_ids, mediclaim_emp_ids.c.emp_id == Employee.id)
        .outerjoin(mediclaim_counts_sub, mediclaim_counts_sub.c.emp_id == Employee.id)
        .group_by(Grade.name)
        .order_by(Grade.name)
    )

    # Insurance Coverage Query
    insurance_query = (
        select(
            Grade.name, 
            func.count(distinct(insurance_emp_ids.c.emp_id)).label("employee_count"),
            func.sum(func.coalesce(insurance_counts_sub.c.cnt, 0)).label("dependent_count")
        )
        .select_from(Grade)
        .outerjoin(Employee, Employee.grade_id == Grade.id)
        .outerjoin(insurance_emp_ids, insurance_emp_ids.c.emp_id == Employee.id)
        .outerjoin(insurance_counts_sub, insurance_counts_sub.c.emp_id == Employee.id)
        .group_by(Grade.name)
        .order_by(Grade.name)
    )
    
    mediclaim_result = await db.execute(mediclaim_query)
    insurance_result = await db.execute(insurance_query)

    mediclaim_coverage = []
    for row in mediclaim_result.all():
        mediclaim_coverage.append({
            "grade": row[0], 
            "employee_count": row[1] or 0,
            "dependent_count": int(row[2]) if row[2] else 0
        })

    insurance_coverage = []
    for row in insurance_result.all():
        insurance_coverage.append({
            "grade": row[0], 
            "employee_count": row[1] or 0,
            "dependent_count": int(row[2]) if row[2] else 0
        })

    return {
        "total_users": stats.total_system_users or 0,
        "total_employees": stats.total_employees or 0,
        "total_departments": total_departments or 0,
        "total_projects": total_projects or 0,
        "active_employees": stats.active_employees or 0,
        "recent_logins": stats.recent_logins or 0,
        "mediclaim_dependents": mediclaim_dependents or 0,
        "insurance_dependents": insurance_dependents or 0,
        "mediclaim_coverage": mediclaim_coverage,
        "insurance_coverage": insurance_coverage,
    }
