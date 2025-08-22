"""
Utility module for synchronizing employee role boolean flags with role assignments.

This module provides functions to ensure that the boolean flags on the Employee model
(is_hr, is_manager, is_admin, is_finance) are always in sync with the role assignments
in the employee_roles table.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role


class RoleSyncUtility:
    """Utility class for synchronizing employee role flags."""

    # Comprehensive mapping of role names to boolean flags
    ROLE_FLAG_MAPPING = {
        # HR roles
        "hr_manager": {"is_hr": True, "is_manager": True},
        "hr_head": {"is_hr": True, "is_manager": True},
        "hr_director": {"is_hr": True, "is_manager": True},
        "hr": {"is_hr": True},
        "hr_user": {"is_hr": True},
        "hr_assistant": {"is_hr": True},
        # Management roles
        "manager": {"is_manager": True},
        "team_lead": {"is_manager": True},
        "project_manager": {"is_manager": True},
        "department_head": {"is_manager": True},
        "department_manager": {"is_manager": True},
        # Admin roles
        "admin": {"is_admin": True},
        "super_admin": {"is_admin": True},
        "system_admin": {"is_admin": True},
        # Finance roles
        "finance_manager": {"is_finance": True, "is_manager": True},
        "finance_head": {"is_finance": True, "is_manager": True},
        "finance_director": {"is_finance": True, "is_manager": True},
        "finance": {"is_finance": True},
        "accountant": {"is_finance": True},
        "accounts_manager": {"is_finance": True, "is_manager": True},
        # Executive roles
        "ceo": {"is_admin": True, "is_manager": True},
        "cto": {"is_admin": True, "is_manager": True},
        "cfo": {"is_admin": True, "is_manager": True, "is_finance": True},
        "director": {"is_admin": True, "is_manager": True},
        "vp": {"is_admin": True, "is_manager": True},
        "vice_president": {"is_admin": True, "is_manager": True},
        # Combination roles
        "hr_admin": {"is_hr": True, "is_admin": True},
        "finance_admin": {"is_finance": True, "is_admin": True},
        "operations_manager": {"is_manager": True},
        "it_manager": {"is_manager": True},
        "sales_manager": {"is_manager": True},
    }

    @classmethod
    async def sync_employee_flags(
        cls, session: AsyncSession, employee: Employee
    ) -> dict[str, bool]:
        """
        Sync boolean flags for a single employee based on their active role assignments.

        Args:
            session: Database session
            employee: Employee instance to sync

        Returns:
            Dict containing the updated flag values
        """
        # Reset all role-related flags
        employee.is_hr = False
        employee.is_manager = False
        employee.is_admin = False
        employee.is_finance = False

        # Get all active roles for the employee
        result = await session.execute(
            select(Role)
            .join(EmployeeRole, Role.id == EmployeeRole.role_id)
            .where(
                EmployeeRole.employee_id == employee.id,
                EmployeeRole.is_active == True,
                Role.is_active == True,
            )
        )

        roles = result.scalars().all()
        applied_roles = []

        # Apply flags from all active roles
        for role in roles:
            role_name = role.name.lower()
            applied_roles.append(role_name)

            if role_name in cls.ROLE_FLAG_MAPPING:
                flags = cls.ROLE_FLAG_MAPPING[role_name]
                for flag_name, flag_value in flags.items():
                    setattr(employee, flag_name, flag_value)

        # Add employee to session for update
        session.add(employee)

        return {
            "employee_id": str(employee.id),
            "employee_name": f"{employee.first_name} {employee.last_name}",
            "email": employee.email,
            "applied_roles": applied_roles,
            "flags": {
                "is_hr": employee.is_hr,
                "is_manager": employee.is_manager,
                "is_admin": employee.is_admin,
                "is_finance": employee.is_finance,
            },
        }

    @classmethod
    async def sync_employee_by_id(
        cls, session: AsyncSession, employee_id: UUID
    ) -> dict[str, Any] | None:
        """
        Sync flags for an employee by their ID.

        Args:
            session: Database session
            employee_id: UUID of the employee

        Returns:
            Sync result dict or None if employee not found
        """
        result = await session.execute(
            select(Employee).where(Employee.id == employee_id)
        )
        employee = result.scalar_one_or_none()

        if not employee:
            return None

        return await cls.sync_employee_flags(session, employee)

    @classmethod
    async def sync_all_employees(
        cls, session: AsyncSession, active_only: bool = True
    ) -> list[dict[str, Any]]:
        """
        Sync flags for all employees.

        Args:
            session: Database session
            active_only: If True, only sync active employees

        Returns:
            List of sync results for each employee
        """
        query = select(Employee)
        if active_only:
            query = query.where(Employee.is_active == True)

        result = await session.execute(query)
        employees = result.scalars().all()

        sync_results = []
        for employee in employees:
            sync_result = await cls.sync_employee_flags(session, employee)
            sync_results.append(sync_result)

        return sync_results

    @classmethod
    async def sync_employees_with_role(
        cls, session: AsyncSession, role_name: str
    ) -> list[dict[str, Any]]:
        """
        Sync flags for all employees with a specific role.

        Args:
            session: Database session
            role_name: Name of the role to sync

        Returns:
            List of sync results
        """
        result = await session.execute(
            select(Employee)
            .join(EmployeeRole, Employee.id == EmployeeRole.employee_id)
            .join(Role, EmployeeRole.role_id == Role.id)
            .where(
                Role.name == role_name,
                EmployeeRole.is_active == True,
                Role.is_active == True,
                Employee.is_active == True,
            )
        )

        employees = result.scalars().all()
        sync_results = []

        for employee in employees:
            sync_result = await cls.sync_employee_flags(session, employee)
            sync_results.append(sync_result)

        return sync_results

    @classmethod
    async def bulk_sync_by_sql(cls, session: AsyncSession) -> dict[str, int]:
        """
        Perform bulk sync using SQL for better performance on large datasets.

        Args:
            session: Database session

        Returns:
            Dict with sync statistics
        """
        # Reset all flags first
        await session.execute(
            text(
                """
                UPDATE employees 
                SET is_hr = false, is_manager = false, is_admin = false, is_finance = false
                WHERE is_active = true
            """
            )
        )

        # Apply HR flags
        hr_result = await session.execute(
            text(
                """
                UPDATE employees 
                SET is_hr = true
                WHERE id IN (
                    SELECT DISTINCT er.employee_id 
                    FROM employee_roles er
                    JOIN roles r ON er.role_id = r.id 
                    WHERE er.is_active = true 
                    AND r.is_active = true 
                    AND LOWER(r.name) IN ('hr_manager', 'hr_head', 'hr_director', 'hr', 'hr_user', 'hr_assistant', 'hr_admin')
                )
            """
            )
        )

        # Apply Manager flags
        mgr_result = await session.execute(
            text(
                """
                UPDATE employees 
                SET is_manager = true
                WHERE id IN (
                    SELECT DISTINCT er.employee_id 
                    FROM employee_roles er
                    JOIN roles r ON er.role_id = r.id 
                    WHERE er.is_active = true 
                    AND r.is_active = true 
                    AND (
                        LOWER(r.name) IN ('hr_manager', 'hr_head', 'hr_director', 'manager', 'team_lead', 'project_manager', 'department_head', 'department_manager', 'finance_manager', 'finance_head', 'finance_director', 'accounts_manager', 'ceo', 'cto', 'cfo', 'director', 'vp', 'vice_president', 'operations_manager', 'it_manager', 'sales_manager')
                    )
                )
            """
            )
        )

        # Apply Admin flags
        admin_result = await session.execute(
            text(
                """
                UPDATE employees 
                SET is_admin = true
                WHERE id IN (
                    SELECT DISTINCT er.employee_id 
                    FROM employee_roles er
                    JOIN roles r ON er.role_id = r.id 
                    WHERE er.is_active = true 
                    AND r.is_active = true 
                    AND LOWER(r.name) IN ('admin', 'super_admin', 'system_admin', 'ceo', 'cto', 'cfo', 'director', 'vp', 'vice_president', 'hr_admin', 'finance_admin')
                )
            """
            )
        )

        # Apply Finance flags
        finance_result = await session.execute(
            text(
                """
                UPDATE employees 
                SET is_finance = true
                WHERE id IN (
                    SELECT DISTINCT er.employee_id 
                    FROM employee_roles er
                    JOIN roles r ON er.role_id = r.id 
                    WHERE er.is_active = true 
                    AND r.is_active = true 
                    AND LOWER(r.name) IN ('finance_manager', 'finance_head', 'finance_director', 'finance', 'accountant', 'accounts_manager', 'cfo', 'finance_admin')
                )
            """
            )
        )

        return {
            "hr_updated": hr_result.rowcount,
            "manager_updated": mgr_result.rowcount,
            "admin_updated": admin_result.rowcount,
            "finance_updated": finance_result.rowcount,
        }

    @classmethod
    def get_supported_roles(cls) -> list[str]:
        """Get list of all supported role names."""
        return list(cls.ROLE_FLAG_MAPPING.keys())

    @classmethod
    def get_role_flags(cls, role_name: str) -> dict[str, bool]:
        """Get the boolean flags for a specific role name."""
        return cls.ROLE_FLAG_MAPPING.get(role_name.lower(), {})


# Convenience functions for direct use
async def sync_employee_flags(
    session: AsyncSession, employee: Employee
) -> dict[str, Any]:
    """Convenience function to sync a single employee's flags."""
    return await RoleSyncUtility.sync_employee_flags(session, employee)


async def sync_employee_by_id(
    session: AsyncSession, employee_id: UUID
) -> dict[str, Any] | None:
    """Convenience function to sync an employee by ID."""
    return await RoleSyncUtility.sync_employee_by_id(session, employee_id)


async def sync_all_employees(session: AsyncSession) -> list[dict[str, Any]]:
    """Convenience function to sync all employees."""
    return await RoleSyncUtility.sync_all_employees(session)


async def bulk_sync_all_roles(session: AsyncSession) -> dict[str, int]:
    """Convenience function for bulk SQL sync."""
    return await RoleSyncUtility.bulk_sync_by_sql(session)
