import asyncio
import json
import uuid
from datetime import datetime
from typing import Dict, List, Any, Tuple
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models import Employee, RosterSubmission
from src.models.roster import RosterEntry
from src.core.logging_config import get_logger

logger = get_logger("oracle_dumps.validation")

async def run_pre_execution_validation() -> tuple[Dict[str, Any], str]:
    """
    Run both validation and backup in a single async session to avoid event loop conflicts

    Returns:
        tuple: (validation_results, backup_file_path)
    """
    logger.info("🔍 Starting combined pre-execution validation and backup")

    async with AsyncSessionLocal() as session:
        try:
            # Step 1: Validate roster permissions
            print("🔍 Step 1a: Validating existing roster permissions...")
            validation_results = await _validate_roster_permissions_internal(session)

            # Step 2: Backup manager relationships
            print("💾 Step 1b: Backing up current manager relationships...")
            backup_file = await _backup_manager_relationships_internal(session)

            return validation_results, backup_file

        except Exception as e:
            logger.error(f"Error in combined pre-execution validation: {e}")
            raise

async def _validate_roster_permissions_internal(session: AsyncSession) -> Dict[str, Any]:
    """
    Internal validation function that reuses existing session

    Args:
        session: Existing AsyncSession to reuse

    Returns:
        dict: Validation results with warnings and statistics
    """
    try:
        validation_results = {
            "timestamp": datetime.utcnow().isoformat(),
            "managers_with_rosters": [],
            "pending_submissions": [],
            "orphaned_entries": [],
            "warnings": [],
            "statistics": {}
        }

        # 1. Get all managers who currently have roster entries
        managers_with_rosters_query = select(
            Employee.id,
            Employee.employee_id,
            Employee.first_name,
            Employee.last_name,
            func.count(RosterEntry.id).label('roster_count')
        ).select_from(
            Employee
        ).join(
            RosterEntry, Employee.id == RosterEntry.employee_id
        ).where(
            and_(
                Employee.is_manager == True,
                Employee.is_active == True
            )
        ).group_by(
            Employee.id,
            Employee.employee_id,
            Employee.first_name,
            Employee.last_name
        )

        result = await session.execute(managers_with_rosters_query)
        managers_with_rosters = result.fetchall()

        for manager in managers_with_rosters:
                manager_info = {
                    "manager_uuid": str(manager.id),
                    "employee_id": manager.employee_id,
                    "name": f"{manager.first_name} {manager.last_name}",
                    "active_roster_entries": manager.roster_count
                }
                validation_results["managers_with_rosters"].append(manager_info)
                logger.info(f"✅ Manager {manager.employee_id} has {manager.roster_count} active roster entries")

            # 2. Check for pending roster submissions
            pending_submissions_query = select(
                RosterSubmission.id,
                RosterSubmission.submitted_by_id,
                RosterSubmission.status,
                RosterSubmission.roster_start_date,
                RosterSubmission.roster_end_date,
                Employee.employee_id,
                Employee.first_name,
                Employee.last_name
            ).join(
                Employee, RosterSubmission.submitted_by_id == Employee.id
            ).where(
                RosterSubmission.status.in_(['SUBMITTED', 'PROCESSING'])
            )

            result = await session.execute(pending_submissions_query)
            pending_submissions = result.fetchall()

            for submission in pending_submissions:
                submission_info = {
                    "submission_id": str(submission.id),
                    "submitted_by_uuid": str(submission.submitted_by_id),
                    "submitter_id": submission.employee_id,
                    "submitter_name": f"{submission.first_name} {submission.last_name}",
                    "status": submission.status.value,
                    "period": f"{submission.roster_start_date} to {submission.roster_end_date}"
                }
                validation_results["pending_submissions"].append(submission_info)
                validation_results["warnings"].append(
                    f"⚠️ Pending roster submission {submission.id} by {submission.employee_id} - may be affected by manager changes"
                )
                logger.warning(f"⚠️ Found pending submission {submission.id} by {submission.employee_id}")

            # 3. Check for orphaned roster entries (employees no longer active)
            orphaned_entries_query = select(
                RosterEntry.id,
                RosterEntry.employee_id,
                Employee.employee_id.label('emp_employee_id'),
                Employee.is_active
            ).outerjoin(
                Employee, RosterEntry.employee_id == Employee.id
            ).where(
                or_(
                    Employee.id.is_(None),  # Employee deleted
                    Employee.is_active == False  # Employee inactive
                )
            )

            result = await session.execute(orphaned_entries_query)
            orphaned_entries = result.fetchall()

            for entry in orphaned_entries:
                orphan_info = {
                    "roster_entry_id": str(entry.id),
                    "employee_uuid": str(entry.employee_id),
                    "employee_id": entry.emp_employee_id if entry.emp_employee_id else "DELETED",
                    "status": "inactive" if entry.is_active == False else "deleted"
                }
                validation_results["orphaned_entries"].append(orphan_info)
                validation_results["warnings"].append(
                    f"❌ Orphaned roster entry {entry.id} for employee {entry.emp_employee_id or 'DELETED'}"
                )
                logger.warning(f"❌ Found orphaned roster entry {entry.id}")

            # 4. Generate statistics
            total_managers = await session.execute(
                select(func.count(Employee.id)).where(
                    and_(Employee.is_manager == True, Employee.is_active == True)
                )
            )
            total_active_employees = await session.execute(
                select(func.count(Employee.id)).where(Employee.is_active == True)
            )

            validation_results["statistics"] = {
                "total_active_managers": total_managers.scalar(),
                "managers_with_roster_data": len(managers_with_rosters),
                "total_active_employees": total_active_employees.scalar(),
                "pending_submissions_count": len(pending_submissions),
                "orphaned_entries_count": len(orphaned_entries)
            }

            # Print summary
            print("\n" + "="*60)
            print("🔍 ROSTER PERMISSION VALIDATION SUMMARY")
            print("="*60)
            print(f"📊 Total Active Managers: {validation_results['statistics']['total_active_managers']}")
            print(f"📋 Managers with Roster Data: {validation_results['statistics']['managers_with_roster_data']}")
            print(f"⏳ Pending Submissions: {validation_results['statistics']['pending_submissions_count']}")
            print(f"🚫 Orphaned Entries: {validation_results['statistics']['orphaned_entries_count']}")

            if validation_results["warnings"]:
                print(f"\n⚠️  {len(validation_results['warnings'])} WARNINGS FOUND:")
                for warning in validation_results["warnings"][:5]:  # Show first 5
                    print(f"   {warning}")
                if len(validation_results["warnings"]) > 5:
                    print(f"   ... and {len(validation_results['warnings']) - 5} more warnings")
            else:
                print("\n✅ No critical warnings found!")

            print("="*60 + "\n")

            return validation_results

        except Exception as e:
            logger.error(f"Error in roster permission validation: {e}")
            raise

async def _backup_manager_relationships_internal(session: AsyncSession) -> str:
    """
    Internal backup function that reuses existing session

    Args:
        session: Existing AsyncSession to reuse

    Returns:
        str: Path to backup file
    """
    try:
        timestamp = datetime.utcnow().strftime("%Y_%m_%d_%H_%M_%S")
        backup_filename = f"manager_relationships_backup_{timestamp}.json"

        backup_data = {
            "backup_timestamp": datetime.utcnow().isoformat(),
            "backup_purpose": "Pre-Oracle sync manager relationship preservation",
            "employee_manager_relationships": [],
            "manager_statistics": {},
            "roster_assignments": []
        }

        # 1. Backup all employee-manager relationships
        employee_manager_query = select(
            Employee.id,
            Employee.employee_id,
            Employee.employee_number,
            Employee.first_name,
            Employee.last_name,
            Employee.email,
            Employee.manager_l1_id,
            Employee.manager_l2_id,
            Employee.is_manager,
            Employee.is_active,
            Employee.status
        ).where(Employee.manager_l1_id.is_not(None))

        result = await session.execute(employee_manager_query)
        employee_relationships = result.fetchall()

        for emp in employee_relationships:
            # Get manager details
            manager_query = select(
                Employee.employee_id,
                Employee.first_name,
                Employee.last_name
            ).where(Employee.id == emp.manager_l1_id)

            manager_result = await session.execute(manager_query)
            manager = manager_result.fetchone()

            relationship = {
                "employee_uuid": str(emp.id),
                "employee_id": emp.employee_id,
                "employee_number": emp.employee_number,
                "employee_name": f"{emp.first_name} {emp.last_name}",
                "employee_email": emp.email,
                "manager_l1_uuid": str(emp.manager_l1_id),
                "manager_l1_id": manager.employee_id if manager else None,
                "manager_l1_name": f"{manager.first_name} {manager.last_name}" if manager else None,
                "manager_l2_uuid": str(emp.manager_l2_id) if emp.manager_l2_id else None,
                "is_manager": emp.is_manager,
                "is_active": emp.is_active,
                "status": emp.status
            }
            backup_data["employee_manager_relationships"].append(relationship)

        # 2. Backup manager statistics - simplified to avoid join issues
        managers_query = select(Employee).where(Employee.is_manager == True)
        result = await session.execute(managers_query)
        managers = result.scalars().all()

        for manager in managers:
            # Count direct reports for each manager
            direct_reports_result = await session.execute(
                select(func.count(Employee.id)).where(Employee.manager_l1_id == manager.id)
            )
            direct_reports_count = direct_reports_result.scalar() or 0

            backup_data["manager_statistics"][str(manager.id)] = {
                "employee_id": manager.employee_id,
                "name": f"{manager.first_name} {manager.last_name}",
                "direct_reports_count": direct_reports_count
            }

        # 3. Backup current roster assignments
        roster_assignments_query = select(
            RosterSubmission.id,
            RosterSubmission.submitted_by_id,
            RosterSubmission.roster_start_date,
            RosterSubmission.roster_end_date,
            RosterSubmission.status,
            Employee.employee_id,
            func.count(RosterEntry.id).label('entries_count')
        ).join(
            Employee, RosterSubmission.submitted_by_id == Employee.id
        ).outerjoin(
            RosterEntry, RosterSubmission.id == RosterEntry.roster_submission_id
        ).where(
            RosterSubmission.status.in_(['COMPLETED', 'SUBMITTED', 'PROCESSING'])
        ).group_by(
            RosterSubmission.id,
            RosterSubmission.submitted_by_id,
            RosterSubmission.roster_start_date,
            RosterSubmission.roster_end_date,
            RosterSubmission.status,
            Employee.employee_id
        )

        result = await session.execute(roster_assignments_query)
        roster_assignments = result.fetchall()

        for roster in roster_assignments:
            assignment = {
                "submission_id": str(roster.id),
                "submitted_by_uuid": str(roster.submitted_by_id),
                "submitter_employee_id": roster.employee_id,
                "period_start": roster.roster_start_date.isoformat(),
                "period_end": roster.roster_end_date.isoformat(),
                "status": roster.status.value,
                "entries_count": roster.entries_count
            }
            backup_data["roster_assignments"].append(assignment)

        # Save backup to file
        backup_path = f"/tmp/{backup_filename}"
        with open(backup_path, 'w') as f:
            json.dump(backup_data, f, indent=2, default=str)

        # Print summary
        print("\n" + "="*60)
        print("💾 MANAGER RELATIONSHIP BACKUP SUMMARY")
        print("="*60)
        print(f"📁 Backup File: {backup_path}")
        print(f"👥 Employee Relationships: {len(backup_data['employee_manager_relationships'])}")
        print(f"👑 Manager Statistics: {len(backup_data['manager_statistics'])}")
        print(f"📋 Roster Assignments: {len(backup_data['roster_assignments'])}")
        print(f"⏰ Backup Time: {backup_data['backup_timestamp']}")
        print("="*60 + "\n")

        logger.info(f"✅ Manager relationship backup completed: {backup_path}")
        logger.info(f"Backed up {len(backup_data['employee_manager_relationships'])} relationships")

        return backup_path

    except Exception as e:
        logger.error(f"Error in manager relationship backup: {e}")
        raise

# Keep original functions for standalone use
async def validate_existing_roster_permissions() -> Dict[str, Any]:
    """Original validation function for standalone use"""
    async with AsyncSessionLocal() as session:
        return await _validate_roster_permissions_internal(session)

async def backup_current_manager_relationships() -> str:
    """
    Backup current manager relationships before making changes

    Returns:
        str: Path to backup file
    """
    logger.info("💾 Starting manager relationship backup")

    async with AsyncSessionLocal() as session:
        try:
            timestamp = datetime.utcnow().strftime("%Y_%m_%d_%H_%M_%S")
            backup_filename = f"manager_relationships_backup_{timestamp}.json"

            backup_data = {
                "backup_timestamp": datetime.utcnow().isoformat(),
                "backup_purpose": "Pre-Oracle sync manager relationship preservation",
                "employee_manager_relationships": [],
                "manager_statistics": {},
                "roster_assignments": []
            }

            # 1. Backup all employee-manager relationships
            employee_manager_query = select(
                Employee.id,
                Employee.employee_id,
                Employee.employee_number,
                Employee.first_name,
                Employee.last_name,
                Employee.email,
                Employee.manager_l1_id,
                Employee.manager_l2_id,
                Employee.is_manager,
                Employee.is_active,
                Employee.status
            ).where(Employee.manager_l1_id.is_not(None))

            result = await session.execute(employee_manager_query)
            employee_relationships = result.fetchall()

            for emp in employee_relationships:
                # Get manager details
                manager_query = select(
                    Employee.employee_id,
                    Employee.first_name,
                    Employee.last_name
                ).where(Employee.id == emp.manager_l1_id)

                manager_result = await session.execute(manager_query)
                manager = manager_result.fetchone()

                relationship = {
                    "employee_uuid": str(emp.id),
                    "employee_id": emp.employee_id,
                    "employee_number": emp.employee_number,
                    "employee_name": f"{emp.first_name} {emp.last_name}",
                    "employee_email": emp.email,
                    "manager_l1_uuid": str(emp.manager_l1_id),
                    "manager_l1_id": manager.employee_id if manager else None,
                    "manager_l1_name": f"{manager.first_name} {manager.last_name}" if manager else None,
                    "manager_l2_uuid": str(emp.manager_l2_id) if emp.manager_l2_id else None,
                    "is_manager": emp.is_manager,
                    "is_active": emp.is_active,
                    "status": emp.status
                }
                backup_data["employee_manager_relationships"].append(relationship)

            # 2. Backup manager statistics - simplified to avoid join issues
            managers_query = select(Employee).where(Employee.is_manager == True)
            result = await session.execute(managers_query)
            managers = result.scalars().all()

            for manager in managers:
                # Count direct reports for each manager
                direct_reports_result = await session.execute(
                    select(func.count(Employee.id)).where(Employee.manager_l1_id == manager.id)
                )
                direct_reports_count = direct_reports_result.scalar() or 0

                backup_data["manager_statistics"][str(manager.id)] = {
                    "employee_id": manager.employee_id,
                    "name": f"{manager.first_name} {manager.last_name}",
                    "direct_reports_count": direct_reports_count
                }

            # 3. Backup current roster assignments
            roster_assignments_query = select(
                RosterSubmission.id,
                RosterSubmission.submitted_by_id,
                RosterSubmission.roster_start_date,
                RosterSubmission.roster_end_date,
                RosterSubmission.status,
                Employee.employee_id,
                func.count(RosterEntry.id).label('entries_count')
            ).join(
                Employee, RosterSubmission.submitted_by_id == Employee.id
            ).outerjoin(
                RosterEntry, RosterSubmission.id == RosterEntry.roster_submission_id
            ).where(
                RosterSubmission.status.in_(['COMPLETED', 'SUBMITTED', 'PROCESSING'])
            ).group_by(
                RosterSubmission.id,
                RosterSubmission.submitted_by_id,
                RosterSubmission.roster_start_date,
                RosterSubmission.roster_end_date,
                RosterSubmission.status,
                Employee.employee_id
            )

            result = await session.execute(roster_assignments_query)
            roster_assignments = result.fetchall()

            for roster in roster_assignments:
                assignment = {
                    "submission_id": str(roster.id),
                    "submitted_by_uuid": str(roster.submitted_by_id),
                    "submitter_employee_id": roster.employee_id,
                    "period_start": roster.roster_start_date.isoformat(),
                    "period_end": roster.roster_end_date.isoformat(),
                    "status": roster.status.value,
                    "entries_count": roster.entries_count
                }
                backup_data["roster_assignments"].append(assignment)

            # Save backup to file
            backup_path = f"/tmp/{backup_filename}"
            with open(backup_path, 'w') as f:
                json.dump(backup_data, f, indent=2, default=str)

            # Print summary
            print("\n" + "="*60)
            print("💾 MANAGER RELATIONSHIP BACKUP SUMMARY")
            print("="*60)
            print(f"📁 Backup File: {backup_path}")
            print(f"👥 Employee Relationships: {len(backup_data['employee_manager_relationships'])}")
            print(f"👑 Manager Statistics: {len(backup_data['manager_statistics'])}")
            print(f"📋 Roster Assignments: {len(backup_data['roster_assignments'])}")
            print(f"⏰ Backup Time: {backup_data['backup_timestamp']}")
            print("="*60 + "\n")

            logger.info(f"✅ Manager relationship backup completed: {backup_path}")
            logger.info(f"Backed up {len(backup_data['employee_manager_relationships'])} relationships")

            return backup_path

        except Exception as e:
            logger.error(f"Error in manager relationship backup: {e}")
            raise

async def validate_post_sync_integrity() -> Dict[str, Any]:
    """
    Validate data integrity after Oracle sync completion

    Returns:
        dict: Validation results and recommended actions
    """
    logger.info("🔍 Starting post-sync integrity validation")

    async with AsyncSessionLocal() as session:
        try:
            validation_results = {
                "timestamp": datetime.utcnow().isoformat(),
                "broken_manager_chains": [],
                "roster_access_issues": [],
                "orphaned_permissions": [],
                "recommendations": []
            }

            # Check for broken manager chains (managers who don't exist)
            # Create alias for manager table
            from sqlalchemy.orm import aliased
            Manager = aliased(Employee)

            broken_chains_query = select(
                Employee.id,
                Employee.employee_id,
                Employee.first_name,
                Employee.last_name,
                Employee.manager_l1_id
            ).outerjoin(
                Manager, Employee.manager_l1_id == Manager.id
            ).where(
                and_(
                    Employee.manager_l1_id.is_not(None),
                    Manager.id.is_(None)  # Manager doesn't exist
                )
            )

            result = await session.execute(broken_chains_query)
            broken_chains = result.fetchall()

            for emp in broken_chains:
                validation_results["broken_manager_chains"].append({
                    "employee_id": emp.employee_id,
                    "name": f"{emp.first_name} {emp.last_name}",
                    "broken_manager_uuid": str(emp.manager_l1_id)
                })

            if broken_chains:
                validation_results["recommendations"].append(
                    "🔧 Fix broken manager chains by updating manager_l1_id references"
                )

            # More validation checks can be added here...

            return validation_results

        except Exception as e:
            logger.error(f"Error in post-sync validation: {e}")
            raise

# Helper function to restore from backup if needed
async def restore_manager_relationships_from_backup(backup_file_path: str) -> bool:
    """
    Restore manager relationships from backup file

    Args:
        backup_file_path: Path to the backup JSON file

    Returns:
        bool: True if restore successful
    """
    logger.info(f"🔄 Starting manager relationship restoration from {backup_file_path}")

    try:
        with open(backup_file_path, 'r') as f:
            backup_data = json.load(f)

        async with AsyncSessionLocal() as session:
            restored_count = 0

            for relationship in backup_data["employee_manager_relationships"]:
                # Find employee by UUID
                result = await session.execute(
                    select(Employee).where(Employee.id == uuid.UUID(relationship["employee_uuid"]))
                )
                employee = result.scalar_one_or_none()

                if employee:
                    # Restore manager relationship
                    employee.manager_l1_id = uuid.UUID(relationship["manager_l1_uuid"]) if relationship["manager_l1_uuid"] else None
                    employee.manager_l2_id = uuid.UUID(relationship["manager_l2_uuid"]) if relationship["manager_l2_uuid"] else None
                    restored_count += 1

            await session.commit()

            logger.info(f"✅ Restored {restored_count} manager relationships")
            return True

    except Exception as e:
        logger.error(f"Error restoring manager relationships: {e}")
        return False