"""Employee service with caching support"""

import logging
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.departments import Department
from src.models.employee import Employee
from src.models.location import Location
from src.services.base_service import BaseService
from src.services.cache_service import (
    CacheKeys,
    CacheTTL,
    cache_invalidate_pattern,
    cache_result,
    get_cache_service,
)
from src.utils.validators import CommonValidators as validate

logger = logging.getLogger(__name__)


class EmployeeService(BaseService[Employee]):
    """Employee service with Redis caching"""

    def __init__(self, db: AsyncSession, read_db: Optional[AsyncSession] = None):
        super().__init__(db, Employee)  # Initialize BaseService
        self.read_db = read_db or db  # Read database (read replica or fallback to write)
        self.cache_service = get_cache_service()

    # Removed get_employee_by_id - use get_by_id() from BaseService instead
    # Example usage: await service.get_by_id(employee_id, relationships=['department', 'location', 'manager'])

    @cache_result(expire=CacheTTL.EMPLOYEE_PROFILE, key_prefix="employee_service:")
    async def get_employee_by_email(self, email: str) -> Optional[Employee]:
        """Get employee by email with caching"""
        logger.debug(f"Fetching employee with email {email} from database")

        # Add validation
        email = validate.validate_email(email)

        result = await self.read_db.execute(
            select(Employee)
            .options(
                selectinload(Employee.department),
                selectinload(Employee.location),
                selectinload(Employee.manager),
            )
            .where(Employee.email == email)
        )
        return result.scalar_one_or_none()

    @cache_result(expire=CacheTTL.DEPARTMENT_LIST, key_prefix="employee_service:")
    async def get_employees_by_department(self, department_id: UUID) -> List[Employee]:
        """Get employees by department with caching"""
        logger.debug(f"Fetching employees for department {department_id} from database")

        # Add validation
        department_id = validate.validate_uuid(department_id, "Department ID")

        result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.manager))
            .where(and_(Employee.department_id == department_id, Employee.is_active == True))
            .order_by(Employee.first_name, Employee.last_name)
        )
        return result.scalars().all()

    @cache_result(expire=CacheTTL.EMPLOYEE_PROFILE, key_prefix="employee_service:")
    async def get_employee_manager(self, employee_id: UUID) -> Optional[Employee]:
        """Get employee's manager with caching"""
        logger.debug(f"Fetching manager for employee {employee_id} from database")

        # Add validation
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        result = await self.db.execute(
            select(Employee).join(Employee.manager).where(Employee.id == employee_id)
        )
        employee = result.scalar_one_or_none()
        return employee.manager if employee else None

    @cache_result(expire=CacheTTL.EMPLOYEE_PROFILE, key_prefix="employee_service:")
    async def get_employee_direct_reports(self, manager_id: UUID) -> List[Employee]:
        """Get employee's direct reports with caching"""
        logger.debug(f"Fetching direct reports for manager {manager_id} from database")

        # Add validation
        manager_id = validate.validate_uuid(manager_id, "Manager ID")

        result = await self.db.execute(
            select(Employee)
            .where(and_(Employee.manager_id == manager_id, Employee.is_active == True))
            .order_by(Employee.first_name, Employee.last_name)
        )
        return result.scalars().all()

    async def update_employee(self, employee_id: UUID, update_data: dict) -> Employee:
        """Update employee and invalidate related cache"""
        logger.debug(f"Updating employee {employee_id}")

        # Add validation
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        if "email" in update_data and update_data["email"]:
            update_data["email"] = validate.validate_email(update_data["email"])
        if "phone" in update_data and update_data["phone"]:
            update_data["phone"] = validate.validate_phone(update_data["phone"])

        # Use BaseService update method
        employee = await self.update(employee_id, update_data)

        if not employee:
            raise ValueError(f"Employee {employee_id} not found")

        # Commit and invalidate cache patterns
        await self.db.commit()
        await self._invalidate_employee_cache(employee_id)

        # Trigger manager role assignment if manager was updated
        if "manager_l1_id" in update_data and update_data["manager_l1_id"]:
            try:
                from src.services.manager_role_assignment_service import ManagerRoleAssignmentService
                role_service = ManagerRoleAssignmentService(self.db)
                await role_service.process_single_manager(update_data["manager_l1_id"])
            except Exception as e:
                logger.error(f"Failed to trigger manager role assignment: {e}")

        logger.info(f"Updated employee {employee_id} and invalidated cache")
        return employee

    async def create_employee_validated(self, employee_data: dict) -> Employee:
        """Create employee with validation"""
        logger.debug("Creating new employee with validation")

        # Add validation
        if "email" in employee_data:
            employee_data["email"] = validate.validate_email(employee_data["email"])
        if "phone" in employee_data and employee_data["phone"]:
            employee_data["phone"] = validate.validate_phone(employee_data["phone"])
        if "employee_id" in employee_data:
            employee_data["employee_id"] = validate.validate_employee_id_format(
                employee_data["employee_id"]
            )

        # Use BaseService create method
        employee = await self.create(employee_data)
        await self.db.commit()

        # Trigger manager role assignment if manager is assigned
        if employee.manager_l1_id:
            try:
                from src.services.manager_role_assignment_service import ManagerRoleAssignmentService
                role_service = ManagerRoleAssignmentService(self.db)
                # Fire and forget / background task ideally, but for now await to ensure consistency
                await role_service.process_single_manager(employee.manager_l1_id)
            except Exception as e:
                logger.error(f"Failed to trigger manager role assignment: {e}")

        logger.info(f"Created new employee {employee.id}")
        return employee

    async def deactivate_employee(self, employee_id: UUID) -> Employee:
        """Deactivate employee and invalidate cache"""
        logger.debug(f"Deactivating employee {employee_id}")

        # Use BaseService soft_delete method
        success = await self.soft_delete(employee_id)

        if not success:
            raise ValueError(f"Employee {employee_id} not found")

        # Get the updated employee
        employee = await self.get_by_id(employee_id)
        await self.db.commit()

        # Invalidate cache patterns
        await self._invalidate_employee_cache(employee_id)

        logger.info(f"Deactivated employee {employee_id} and invalidated cache")
        return employee

    async def search_employees(self, query: str, limit: int = 20) -> List[Employee]:
        """Search employees by name or email (not cached due to dynamic nature)"""
        logger.debug(f"Searching employees with query: {query}")

        search_pattern = f"%{query.lower()}%"

        result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.department), selectinload(Employee.location))
            .where(
                and_(
                    Employee.is_active == True,
                    or_(
                        Employee.first_name.ilike(search_pattern),
                        Employee.last_name.ilike(search_pattern),
                        Employee.email.ilike(search_pattern),
                        (Employee.first_name + " " + Employee.last_name).ilike(search_pattern),
                    ),
                )
            )
            .limit(limit)
            .order_by(Employee.first_name, Employee.last_name)
        )
        return result.scalars().all()

    async def _invalidate_employee_cache(self, employee_id: UUID):
        """Invalidate all cache entries related to an employee"""
        patterns = [
            f"employee_service:*employee_by_id*{employee_id}*",
            "employee_service:*employee_by_email*",
            f"employee_service:*employee_manager*{employee_id}*",
            f"employee_service:*employee_direct_reports*{employee_id}*",
            "employee_service:*employees_by_department*",
        ]

        for pattern in patterns:
            await self.cache_service.delete_pattern(pattern)
            logger.debug(f"Invalidated cache pattern: {pattern}")


class DepartmentService(BaseService[Department]):
    """Department service with Redis caching"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, Department)
        self.cache_service = get_cache_service()

    @cache_result(expire=CacheTTL.DEPARTMENT_LIST, key_prefix="department_service:")
    async def get_all_departments(self) -> List[Department]:
        """Get all departments with caching"""
        logger.debug("Fetching all departments from database")

        result = await self.db.execute(
            select(Department).where(Department.is_active == True).order_by(Department.name)
        )
        return result.scalars().all()

    # Removed get_department_by_id - use get_by_id() from BaseService instead

    async def update_department(self, department_id: UUID, update_data: dict) -> Department:
        """Update department and invalidate cache"""
        logger.debug(f"Updating department {department_id}")

        # Use BaseService update method
        department = await self.update(department_id, update_data)

        if not department:
            raise ValueError(f"Department {department_id} not found")

        await self.db.commit()

        # Invalidate department cache
        await self.cache_service.delete_pattern("department_service:*")
        # Also invalidate employee cache as it may include department data
        await self.cache_service.delete_pattern("employee_service:*department*")

        logger.info(f"Updated department {department_id} and invalidated cache")
        return department


class LocationService(BaseService[Location]):
    """Location service with Redis caching"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, Location)
        self.cache_service = get_cache_service()

    @cache_result(expire=CacheTTL.LOCATION_LIST, key_prefix="location_service:")
    async def get_all_locations(self) -> List[Location]:
        """Get all locations with caching"""
        logger.debug("Fetching all locations from database")

        result = await self.db.execute(
            select(Location).where(Location.is_active == True).order_by(Location.name)
        )
        return result.scalars().all()

    # Removed get_location_by_id - use get_by_id() from BaseService instead

    async def update_location(self, location_id: UUID, update_data: dict) -> Location:
        """Update location and invalidate cache"""
        logger.debug(f"Updating location {location_id}")

        # Use BaseService update method
        location = await self.update(location_id, update_data)

        if not location:
            raise ValueError(f"Location {location_id} not found")

        await self.db.commit()

        # Invalidate location cache
        await self.cache_service.delete_pattern("location_service:*")
        # Also invalidate employee cache as it may include location data
        await self.cache_service.delete_pattern("employee_service:*location*")

        logger.info(f"Updated location {location_id} and invalidated cache")
        return location
