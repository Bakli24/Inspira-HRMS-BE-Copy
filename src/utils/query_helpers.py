"""
Query helpers for consistent eager loading and N+1 prevention.

This module provides pre-configured query patterns to avoid N+1 queries
and ensure consistent loading strategies across the application.
"""

from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from src.models.departments import Department
from src.models.employee import Employee
from src.models.notification import Notification
from src.models.regularization import RegularizationQuota, RegularizationRequest


class EmployeeQueries:
    """Pre-configured Employee queries with optimized loading strategies"""

    @staticmethod
    def with_basic_relations():
        """Employee with commonly accessed relationships for general use"""
        return select(Employee).options(
            selectinload(Employee.department),
            selectinload(Employee.grade),
            selectinload(Employee.base_location),
            selectinload(Employee.work_location),
            selectinload(Employee.legal_employer),
        )

    @staticmethod
    def with_management_hierarchy():
        """Employee with manager relationships for approval workflows"""
        return select(Employee).options(
            selectinload(Employee.department),
            selectinload(Employee.manager_l1),
            selectinload(Employee.manager_l2),
            selectinload(Employee.hr_partner),
        )

    @staticmethod
    def with_leave_data():
        """Employee with leave-related data for leave operations"""
        return select(Employee).options(
            selectinload(Employee.department),
            selectinload(Employee.manager_l1),
            selectinload(Employee.leave_balances),
            selectinload(Employee.grade),
        )

    @staticmethod
    def with_attendance_data():
        """Employee with attendance-related data"""
        return select(Employee).options(
            selectinload(Employee.department),
            selectinload(Employee.work_location),
            selectinload(Employee.regularization_quotas),
        )

    @staticmethod
    def with_rbac_permissions():
        """Employee with role and permission data for authorization"""
        return select(Employee).options(
            selectinload(Employee.employee_roles), selectinload(Employee.department)
        )

    @staticmethod
    def for_approval_workflows():
        """Employee optimized for approval workflow processing"""
        return select(Employee).options(
            selectinload(Employee.department),
            selectinload(Employee.manager_l1),
            selectinload(Employee.employee_roles),
        )


class DepartmentQueries:
    """Pre-configured Department queries"""

    @staticmethod
    def with_hierarchy():
        """Department with parent/child relationships"""
        return select(Department).options(
            selectinload(Department.parent_department), selectinload(Department.department_head)
        )

    @staticmethod
    def with_employees():
        """Department with employee list (use carefully - can be large)"""
        return select(Department).options(
            selectinload(Department.department_head),
            # Note: employees relationship uses lazy="select" to avoid loading all employees by default
        )


class NotificationQueries:
    """Pre-configured Notification queries"""

    @staticmethod
    def with_participants():
        """Notification with sender and recipient data"""
        return select(Notification).options(
            selectinload(Notification.recipient), selectinload(Notification.sender)
        )

    @staticmethod
    def for_inbox(recipient_id):
        """Optimized query for notification inbox"""
        return (
            select(Notification)
            .options(selectinload(Notification.sender))
            .where(Notification.recipient_id == recipient_id)
        )


class RegularizationQueries:
    """Pre-configured Regularization queries"""

    @staticmethod
    def with_full_context():
        """Regularization request with all related data for processing"""
        return select(RegularizationRequest).options(
            selectinload(RegularizationRequest.employee).options(
                selectinload(Employee.department), selectinload(Employee.manager_l1)
            ),
            selectinload(RegularizationRequest.approver),
            selectinload(RegularizationRequest.approval_request),
            selectinload(RegularizationRequest.punch_record),
        )

    @staticmethod
    def for_approval_list(approver_id):
        """Regularization requests pending approval by specific approver"""
        return (
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.employee).options(
                    selectinload(Employee.department)
                )
            )
            .where(RegularizationRequest.approver_id == approver_id)
        )

    @staticmethod
    def for_employee_history(employee_id):
        """Employee's regularization history"""
        return (
            select(RegularizationRequest)
            .options(
                selectinload(RegularizationRequest.approver),
                selectinload(RegularizationRequest.punch_record),
            )
            .where(RegularizationRequest.employee_id == employee_id)
        )


class QueryHelpers:
    """Generic query helper functions"""

    @staticmethod
    def get_employee_by_id(employee_id, include_relations=True):
        """Get employee by ID with standard relations"""
        if include_relations:
            return EmployeeQueries.with_basic_relations().where(Employee.id == employee_id)
        return select(Employee).where(Employee.id == employee_id)

    @staticmethod
    def get_employees_in_department(department_id, include_relations=True):
        """Get all employees in a department"""
        query = select(Employee).where(Employee.department_id == department_id)
        if include_relations:
            query = query.options(selectinload(Employee.grade), selectinload(Employee.manager_l1))
        return query

    @staticmethod
    def get_department_with_head(department_id):
        """Get department with its head"""
        return (
            select(Department)
            .options(
                selectinload(Department.department_head), selectinload(Department.parent_department)
            )
            .where(Department.id == department_id)
        )

    @staticmethod
    def get_pending_notifications(recipient_id, limit=50):
        """Get pending notifications for a user"""
        return (
            select(Notification)
            .options(selectinload(Notification.sender))
            .where(Notification.recipient_id == recipient_id, Notification.is_read is False)
            .limit(limit)
            .order_by(Notification.created_at.desc())
        )

    @staticmethod
    def get_employee_punch_records(employee_id, start_date=None, end_date=None):
        """Get punch records for an employee with optimal loading"""
        from src.models.punch import PunchRecord

        query = (
            select(PunchRecord)
            .options(
                selectinload(PunchRecord.work_location),
                selectinload(PunchRecord.regularization_request),
            )
            .where(PunchRecord.employee_id == employee_id)
        )

        if start_date:
            query = query.where(PunchRecord.date >= start_date)
        if end_date:
            query = query.where(PunchRecord.date <= end_date)

        return query.order_by(PunchRecord.date.desc())


# Usage examples:
#
# In a service or API endpoint:
# from src.utils.query_helpers import EmployeeQueries, QueryHelpers
#
# async def get_employee_profile(session, employee_id):
#     # Use pre-configured query to avoid N+1
#     result = await session.execute(
#         EmployeeQueries.with_basic_relations().where(Employee.id == employee_id)
#     )
#     return result.scalar_one_or_none()
#
# async def get_approval_requests(session, manager_id):
#     # Optimized query for approval workflow
#     result = await session.execute(
#         RegularizationQueries.for_approval_list(manager_id)
#     )
#     return result.scalars().all()
#
# async def get_employee_for_auth(session, employee_id):
#     # Load only what's needed for authentication/authorization
#     result = await session.execute(
#         EmployeeQueries.with_rbac_permissions().where(Employee.id == employee_id)
#     )
#     return result.scalar_one_or_none()
