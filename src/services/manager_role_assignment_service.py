"""
Manager Role Assignment Service
Automatically assigns MANAGER roles to employees who are L1 managers
"""

import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.enums import RoleTypeEnum
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee, EmployeeRole
from src.models.rbac import Role
from src.services.base_service import BaseService

logger = logging.getLogger(__name__)


class ManagerRoleAssignmentService(BaseService[Employee]):
    """Service for automatically managing MANAGER role assignments"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, Employee)

    async def process_manager_role_assignments(self) -> dict[str, any]:
        """
        Main method to process manager role assignments

        1. Get all unique L1 manager IDs from employees
        2. Check if they already have roles that should prevent MANAGER assignment
        3. Assign MANAGER role to eligible L1 managers

        Returns:
            Dict containing processing results and statistics
        """
        logger.info("Starting manager role assignment process")

        try:
            # Get all unique L1 manager IDs
            l1_manager_ids = await self._get_l1_manager_ids()
            logger.info(f"Found {len(l1_manager_ids)} unique L1 managers")

            if not l1_manager_ids:
                return {
                    "status": "completed",
                    "total_l1_managers": 0,
                    "processed": 0,
                    "assigned": 0,
                    "skipped": 0,
                    "errors": 0,
                    "details": []
                }

            # Get MANAGER role
            manager_role = await self._get_manager_role()
            if not manager_role:
                raise Exception("MANAGER role not found in system")

            # Process each L1 manager
            results = await self._process_managers(l1_manager_ids, manager_role)

            logger.info(
                f"Manager role assignment completed: "
                f"{results['assigned']} assigned, "
                f"{results['skipped']} skipped, "
                f"{results['errors']} errors"
            )

            return results

        except Exception as e:
            logger.error(f"Error in manager role assignment process: {e}")
            raise

    async def _get_l1_manager_ids(self) -> set[UUID]:
        """Get all unique L1 manager IDs from active employees"""
        try:
            # Query to get unique manager_l1_id values where manager is not null
            query = select(Employee.manager_l1_id).where(
                and_(
                    Employee.manager_l1_id.is_not(None),
                    Employee.status == "ACTIVE"
                )
            ).distinct()

            result = await self.db.execute(query)
            manager_ids = {row[0] for row in result.fetchall()}

            return manager_ids

        except Exception as e:
            logger.error(f"Error getting L1 manager IDs: {e}")
            raise

    async def _get_manager_role(self) -> Role:
        """Get the MANAGER role from the database"""
        try:
            query = select(Role).where(
                and_(
                    Role.role_type == RoleTypeEnum.MANAGER,
                    Role.is_active
                )
            )

            result = await self.db.execute(query)
            role = result.scalar_one_or_none()

            if not role:
                logger.error("MANAGER role not found in database")
                return None

            return role

        except Exception as e:
            logger.error(f"Error getting MANAGER role: {e}")
            raise

    async def _process_managers(self, manager_ids: set[UUID], manager_role: Role) -> dict[str, any]:
        """Process managers for role assignment using batch approach"""
        results = {
            "status": "completed",
            "total_l1_managers": len(manager_ids),
            "processed": 0,
            "assigned": 0,
            "skipped": 0,
            "errors": 0,
            "details": []
        }

        # Convert to list for batch processing
        manager_ids_list = list(manager_ids)

        # Process in smaller batches to avoid session issues
        batch_size = 10
        for i in range(0, len(manager_ids_list), batch_size):
            batch = manager_ids_list[i:i + batch_size]

            try:
                # Get all managers in this batch with a single query
                managers_data = await self._get_managers_batch(batch)

                for manager_id in batch:
                    try:
                        manager_info = managers_data.get(manager_id)

                        if not manager_info:
                            results["skipped"] += 1
                            results["details"].append({
                                "manager_id": str(manager_id),
                                "action": "skipped",
                                "reason": "Manager employee not found or inactive"
                            })
                            continue

                        manager = manager_info['employee']
                        existing_roles = manager_info['roles']

                        # Check if they have MANAGER role but is_manager=False first
                        if RoleTypeEnum.MANAGER in existing_roles and not manager.is_manager:
                            # Update is_manager field for existing MANAGER role holders
                            await self._update_manager_flag(manager)
                            results["assigned"] += 1  # Count as assignment since we updated the flag
                            results["details"].append({
                                "manager_id": str(manager_id),
                                "employee_id": manager.employee_id,
                                "name": f"{manager.first_name} {manager.last_name}",
                                "action": "updated",
                                "reason": "Updated is_manager=True for existing MANAGER role"
                            })
                            logger.info(f"Updated is_manager=True for {manager.employee_id} - {manager.first_name} {manager.last_name}")
                        else:
                            # Check if manager should be assigned MANAGER role
                            should_assign, reason = self._should_assign_manager_role_batch(manager, existing_roles, manager_role)

                            if should_assign:
                                # Assign MANAGER role
                                await self._assign_manager_role(manager, manager_role)
                                results["assigned"] += 1
                                results["details"].append({
                                    "manager_id": str(manager_id),
                                    "employee_id": manager.employee_id,
                                    "name": f"{manager.first_name} {manager.last_name}",
                                    "action": "assigned",
                                    "reason": "MANAGER role assigned successfully"
                                })
                                logger.info(f"Assigned MANAGER role to {manager.employee_id} - {manager.first_name} {manager.last_name}")
                            else:
                                results["skipped"] += 1
                                results["details"].append({
                                    "manager_id": str(manager_id),
                                    "employee_id": manager.employee_id,
                                    "name": f"{manager.first_name} {manager.last_name}",
                                    "action": "skipped",
                                    "reason": reason
                                })

                        results["processed"] += 1

                    except Exception as e:
                        results["errors"] += 1
                        results["details"].append({
                            "manager_id": str(manager_id),
                            "action": "error",
                            "reason": str(e)
                        })
                        logger.error(f"Error processing manager {manager_id}: {e}")

            except Exception as e:
                # If batch fails, mark all managers in batch as errors
                for manager_id in batch:
                    results["errors"] += 1
                    results["details"].append({
                        "manager_id": str(manager_id),
                        "action": "error",
                        "reason": f"Batch processing error: {str(e)}"
                    })
                logger.error(f"Error processing batch: {e}")

        return results

    async def _get_managers_batch(self, manager_ids: list[UUID]) -> dict[UUID, dict]:
        """Get manager data in batch with their existing roles"""
        try:
            # Single query to get all managers and their roles
            query = select(
                Employee.id,
                Employee.employee_id,
                Employee.first_name,
                Employee.last_name,
                Employee.status,
                Employee.is_manager,
                EmployeeRole.role_id,
                Role.role_type,
                Role.is_active.label('role_is_active'),
                EmployeeRole.is_active.label('employee_role_is_active')
            ).select_from(
                Employee
            ).outerjoin(
                EmployeeRole, and_(
                    EmployeeRole.employee_id == Employee.id,
                    EmployeeRole.is_active
                )
            ).outerjoin(
                Role, and_(
                    Role.id == EmployeeRole.role_id,
                    Role.is_active
                )
            ).where(
                and_(
                    Employee.id.in_(manager_ids),
                    Employee.status == "ACTIVE"
                )
            )

            result = await self.db.execute(query)
            rows = result.fetchall()

            # Organize data by manager_id
            managers_data = {}
            for row in rows:
                manager_id = row.id

                if manager_id not in managers_data:
                    # Create employee object-like structure
                    managers_data[manager_id] = {
                        'employee': type('Employee', (), {
                            'id': row.id,
                            'employee_id': row.employee_id,
                            'first_name': row.first_name,
                            'last_name': row.last_name,
                            'status': row.status,
                            'is_manager': row.is_manager
                        })(),
                        'roles': []
                    }

                # Add role if exists
                if row.role_type and row.role_is_active and row.employee_role_is_active:
                    managers_data[manager_id]['roles'].append(row.role_type)

            return managers_data

        except Exception as e:
            logger.error(f"Error getting managers batch: {e}")
            return {}

    def _should_assign_manager_role_batch(self, manager, existing_roles: list, manager_role: Role) -> tuple[bool, str]:
        """Check if manager should be assigned MANAGER role (batch version)"""
        try:
            # Check for exclusionary roles
            exclusionary_role_types = {RoleTypeEnum.HR_MANAGER, RoleTypeEnum.HR, RoleTypeEnum.ADMIN}
            current_role_types = set(existing_roles)

            # Check if user has exclusionary roles
            if exclusionary_role_types.intersection(current_role_types):
                exclusionary_roles = exclusionary_role_types.intersection(current_role_types)
                return False, f"User has exclusionary roles: {', '.join(exclusionary_roles)}"

            # Check if user already has MANAGER role
            if RoleTypeEnum.MANAGER in current_role_types:
                return False, "User already has MANAGER role assigned"

            # Should assign MANAGER role
            return True, "Eligible for MANAGER role assignment"

        except Exception as e:
            logger.error(f"Error checking role assignment eligibility for {manager.employee_id}: {e}")
            return False, f"Error checking eligibility: {e}"

    async def _get_manager_employee(self, manager_id: UUID) -> Employee:
        """Get manager employee record"""
        try:
            query = select(Employee).where(
                and_(
                    Employee.id == manager_id,
                    Employee.status == "ACTIVE"
                )
            )

            result = await self.db.execute(query)
            return result.scalar_one_or_none()

        except Exception as e:
            logger.error(f"Error getting manager employee {manager_id}: {e}")
            return None

    async def _should_assign_manager_role(self, manager: Employee, manager_role: Role) -> tuple[bool, str]:
        """
        Check if manager should be assigned MANAGER role

        Rules:
        1. Don't assign if user already has HR_MANAGER, HR, or ADMIN roles active
        2. Don't assign if user already has MANAGER role active
        3. Assign if none of the above conditions are met
        """
        try:
            # Get all active roles for the manager
            query = select(EmployeeRole, Role).join(Role).where(
                and_(
                    EmployeeRole.employee_id == manager.id,
                    EmployeeRole.is_active,
                    Role.is_active
                )
            )

            result = await self.db.execute(query)
            active_roles = result.fetchall()

            # Check for exclusionary roles
            exclusionary_role_types = {RoleTypeEnum.HR_MANAGER, RoleTypeEnum.HR, RoleTypeEnum.ADMIN}
            current_role_types = {role_role.Role.role_type for role_role in active_roles}

            # Check if user has exclusionary roles
            if exclusionary_role_types.intersection(current_role_types):
                exclusionary_roles = exclusionary_role_types.intersection(current_role_types)
                return False, f"User has exclusionary roles: {', '.join(exclusionary_roles)}"

            # Check if user already has MANAGER role
            if RoleTypeEnum.MANAGER in current_role_types:
                return False, "User already has MANAGER role assigned"

            # Should assign MANAGER role
            return True, "Eligible for MANAGER role assignment"

        except Exception as e:
            logger.error(f"Error checking role assignment eligibility for {manager.employee_id}: {e}")
            return False, f"Error checking eligibility: {e}"

    async def process_single_manager(self, manager_id: UUID) -> bool:
        """Process a single manager immediately (called by EmployeeService)"""
        try:
            # Get the manager
            manager = await self._get_manager_employee(manager_id)
            if not manager:
                logger.warning(f"Manager {manager_id} not found for immediate processing")
                return False

            # Get MANAGER role
            manager_role = await self._get_manager_role()
            if not manager_role:
                logger.error("MANAGER role not found")
                return False

            # Check eligibility
            should_assign, reason = await self._should_assign_manager_role(manager, manager_role)
            
            if should_assign:
                await self._assign_manager_role(manager, manager_role)
                return True
            else:
                logger.info(f"Manager {manager.employee_id} not eligible for role: {reason}")
                return False
                
        except Exception as e:
            logger.error(f"Error processing single manager {manager_id}: {e}")
            return False

    async def _assign_manager_role(self, manager: Employee, manager_role: Role):
        """Assign MANAGER role to the manager and set is_manager=True"""
        try:
            # Create new EmployeeRole assignment
            employee_role = EmployeeRole(
                employee_id=manager.id,
                role_id=manager_role.id,
                is_active=True,
                is_primary=False,  # MANAGER is not typically a primary role
                assigned_at=datetime.utcnow()
            )

            # Add role assignment
            self.db.add(employee_role)
            
            # Explicitly update the Employee record in the database
            from sqlalchemy import update
            await self.db.execute(
                update(Employee)
                .where(Employee.id == manager.id)
                .values(is_manager=True)
            )

            await self.db.commit()

            logger.info(f"Successfully assigned MANAGER role and set is_manager=True for {manager.employee_id}")

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error assigning MANAGER role to {manager.employee_id}: {e}")
            raise

    async def _update_manager_flag(self, manager_data):
        """Update is_manager=True for existing MANAGER role holders"""
        try:
            # Get the actual Employee object from database
            query = select(Employee).where(Employee.id == manager_data.id)
            result = await self.db.execute(query)
            actual_manager = result.scalar_one()

            # Update the flag
            actual_manager.is_manager = True
            await self.db.commit()
            logger.info(f"Successfully updated is_manager=True for {actual_manager.employee_id}")

        except Exception as e:
            await self.db.rollback()
            logger.error(f"Error updating is_manager flag for {manager_data.employee_id}: {e}")
            raise

    async def get_assignment_statistics(self) -> dict[str, any]:
        """Get statistics about current manager role assignments"""
        try:
            # Get total L1 managers
            l1_manager_count_query = select(Employee.manager_l1_id).where(
                and_(
                    Employee.manager_l1_id.is_not(None),
                    Employee.status == "ACTIVE"
                )
            ).distinct()

            result = await self.db.execute(l1_manager_count_query)
            total_l1_managers = len(result.fetchall())

            # Get managers with MANAGER role
            manager_role_query = select(EmployeeRole, Role).join(Role).where(
                and_(
                    Role.role_type == RoleTypeEnum.MANAGER,
                    EmployeeRole.is_active,
                    Role.is_active
                )
            )

            result = await self.db.execute(manager_role_query)
            managers_with_role = len(result.fetchall())

            # Get managers with exclusionary roles
            exclusionary_roles_query = select(EmployeeRole, Role).join(Role).where(
                and_(
                    Role.role_type.in_([RoleTypeEnum.HR_MANAGER, RoleTypeEnum.HR, RoleTypeEnum.ADMIN]),
                    EmployeeRole.is_active,
                    Role.is_active
                )
            )

            result = await self.db.execute(exclusionary_roles_query)
            managers_with_exclusionary_roles = len(result.fetchall())

            return {
                "total_l1_managers": total_l1_managers,
                "managers_with_manager_role": managers_with_role,
                "managers_with_exclusionary_roles": managers_with_exclusionary_roles,
                "potential_assignments": max(0, total_l1_managers - managers_with_role - managers_with_exclusionary_roles),
                "generated_at": datetime.utcnow().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting assignment statistics: {e}")
            raise


# Convenience function for scheduler
async def run_manager_role_assignment() -> dict[str, any]:
    """Run manager role assignment process (for scheduler)"""
    logger.info("Running scheduled manager role assignment")

    # Use the proper async session factory pattern like other services
    async with AsyncSessionLocal() as db:
        try:
            service = ManagerRoleAssignmentService(db)
            result = await service.process_manager_role_assignments()
            return result
        except Exception as e:
            logger.error(f"Error in scheduled manager role assignment: {e}")
            raise

