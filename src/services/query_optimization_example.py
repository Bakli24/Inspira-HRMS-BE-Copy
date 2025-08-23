"""
Example of how to use query helpers to prevent N+1 queries in services.

This file demonstrates the BEFORE and AFTER patterns for common operations,
showing how to migrate from N+1 query patterns to optimized ones.
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.regularization import RegularizationRequest
from src.utils.query_helpers import EmployeeQueries, RegularizationQueries


class ExampleService:
    """Examples of optimized database queries"""

    @staticmethod
    async def get_employee_profile_BEFORE(session: AsyncSession, employee_id: UUID):
        """
        ❌ PROBLEMATIC: This causes N+1 queries

        Each relationship access triggers a separate query:
        - 1 query to get employee
        - 1 query to get department (when employee.department is accessed)
        - 1 query to get manager_l1 (when employee.manager_l1 is accessed)
        - 1 query to get grade (when employee.grade is accessed)
        - etc.

        Total: 5+ database round trips
        """
        result = await session.execute(select(Employee).where(Employee.id == employee_id))
        employee = result.scalar_one_or_none()

        if employee:
            # Each of these accesses triggers a separate query!
            department_name = employee.department.name if employee.department else None
            manager_name = (
                f"{employee.manager_l1.first_name} {employee.manager_l1.last_name}"
                if employee.manager_l1
                else None
            )
            grade_name = employee.grade.name if employee.grade else None

        return employee

    @staticmethod
    async def get_employee_profile_AFTER(session: AsyncSession, employee_id: UUID):
        """
        ✅ OPTIMIZED: Uses eager loading to prevent N+1 queries

        All relationships are loaded in a single query using selectinload.
        Total: 1-2 database round trips (depending on selectinload strategy)
        """
        result = await session.execute(
            EmployeeQueries.with_basic_relations().where(Employee.id == employee_id)
        )
        employee = result.scalar_one_or_none()

        if employee:
            # These accesses don't trigger additional queries - data is already loaded!
            department_name = employee.department.name if employee.department else None
            manager_name = (
                f"{employee.manager_l1.first_name} {employee.manager_l1.last_name}"
                if employee.manager_l1
                else None
            )
            grade_name = employee.grade.name if employee.grade else None

        return employee

    @staticmethod
    async def get_regularization_requests_BEFORE(session: AsyncSession, manager_id: UUID):
        """
        ❌ PROBLEMATIC: N+1 queries when processing requests

        For each request, accessing employee data triggers separate queries:
        - 1 query to get regularization requests
        - N queries to get employee data (where N = number of requests)
        - N queries to get department data

        Total: 1 + 2N database round trips
        """
        result = await session.execute(
            select(RegularizationRequest).where(RegularizationRequest.approver_id == manager_id)
        )
        requests = result.scalars().all()

        # Process requests - each employee access triggers a query!
        for request in requests:
            employee_name = f"{request.employee.first_name} {request.employee.last_name}"
            department_name = (
                request.employee.department.name if request.employee.department else None
            )

        return requests

    @staticmethod
    async def get_regularization_requests_AFTER(session: AsyncSession, manager_id: UUID):
        """
        ✅ OPTIMIZED: Uses eager loading for all related data

        All employee and department data is loaded upfront.
        Total: 1-2 database round trips
        """
        result = await session.execute(RegularizationQueries.for_approval_list(manager_id))
        requests = result.scalars().all()

        # Process requests - no additional queries needed!
        for request in requests:
            employee_name = f"{request.employee.first_name} {request.employee.last_name}"
            department_name = (
                request.employee.department.name if request.employee.department else None
            )

        return requests

    @staticmethod
    async def update_existing_service_example(session: AsyncSession):
        """
        Example of how to update an existing service method:

        1. Identify the main entity being queried
        2. Determine which relationships will be accessed
        3. Replace the base select() with appropriate query helper
        4. Test performance improvement
        """

        # BEFORE: Basic query
        # result = await session.execute(select(Employee).where(Employee.is_active == True))

        # AFTER: Use query helper based on what relationships you need
        result = await session.execute(
            EmployeeQueries.with_basic_relations().where(Employee.is_active == True)
        )

        employees = result.scalars().all()
        return employees


# Migration checklist for existing services:
#
# 🔄 MIGRATION CHECKLIST:
#
# 1. ✅ Identify N+1 patterns:
#    - Look for loops that access relationships: for item in items: item.related_field
#    - Look for individual entity queries followed by relationship access
#    - Check for multiple database queries in a single request
#
# 2. ✅ Choose appropriate query helper:
#    - EmployeeQueries.with_basic_relations() - for general employee data
#    - EmployeeQueries.with_management_hierarchy() - for approval workflows
#    - EmployeeQueries.with_leave_data() - for leave operations
#    - RegularizationQueries.with_full_context() - for processing regularizations
#
# 3. ✅ Test the changes:
#    - Enable SQL query logging (echo=True) to verify query count reduction
#    - Use database monitoring to confirm performance improvement
#    - Test edge cases (empty results, missing relationships)
#
# 4. ✅ Monitor in production:
#    - Watch database connection pool usage
#    - Monitor query execution times
#    - Check for any unexpected lazy loading warnings
#
# 🎯 EXPECTED IMPROVEMENTS:
# - 50-90% reduction in database queries
# - 30-70% faster response times for list operations
# - Reduced database connection pool pressure
# - Better scalability under load
