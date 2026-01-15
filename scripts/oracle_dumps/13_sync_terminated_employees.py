#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sync Terminated Employees from Oracle HCM API

This script fetches employee data from the Oracle HCM API, identifies employees
with ActionCode = "RESIGNATION" in their workRelationships, and updates their
status in the local database.

Updates made for terminated employees:
- termination_date: From workRelationships.TerminationDate
- termination_reason: "RESIGNATION"
- date_of_exit: Same as termination_date
- status: TERMINATED
- manager_l1_id: NULL
- manager_l2_id: NULL
- is_active: False
- updated_at: NOW()

Only updates employees that:
1. Exist in the database (PersonNumber matches employee_id)
2. Don't already have a termination_date set
"""

import asyncio
import os
import logging.handlers
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests
from dotenv import load_dotenv
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.config import get_settings
from src.core.enums import EmployeeStatusEnum
from src.core.logging_config import get_logger, setup_logging
from src.db.database import AsyncSessionLocal
from src.models import Employee

# Load environment variables from .env file
load_dotenv()

# Initialize logging system
setup_logging(log_level="DEBUG")


class Config:
    """Configuration for the termination sync script"""
    DRY_RUN = False  # Set to True for dry run (logging only)
    BATCH_SIZE = 50  # Number of records to process in each batch
    API_LIMIT = 200  # Number of records to fetch per API call


def setup_script_logging():
    """Setup dedicated file logging for termination sync script"""
    # Create timestamp for log filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"termination_sync_{timestamp}.log"
    log_dir = Path("logs") / "oracle_syncup_log"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / log_filename

    # Create the script-specific logger
    script_logger = logging.getLogger("scripts.oracle_dumps.termination_sync")
    script_logger.setLevel(logging.DEBUG)

    # Create dedicated file handler for this script
    script_file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=50 * 1024 * 1024,  # 50MB
        backupCount=3,
        encoding="utf-8",
    )
    script_file_handler.setLevel(logging.DEBUG)

    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    # Create formatter for script logs
    script_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S",
    )
    script_file_handler.setFormatter(script_formatter)
    console_handler.setFormatter(script_formatter)

    # Add handlers to the script logger
    script_logger.addHandler(script_file_handler)
    script_logger.addHandler(console_handler)

    # Log the startup message
    script_logger.info("=" * 60)
    script_logger.info("🚀 EMPLOYEE TERMINATION SYNC SCRIPT STARTED")
    script_logger.info(f"📁 Log file: {log_path.absolute()}")
    script_logger.info(f"⏰ Started at: {datetime.now().isoformat()}")
    script_logger.info(f"🔧 Dry run mode: {Config.DRY_RUN}")
    script_logger.info("=" * 60)

    return script_logger, log_path


# Setup script logging
logger, script_log_path = setup_script_logging()
settings = get_settings()

# Oracle API credentials from settings/env
oracle_username = settings.oracle_username
oracle_password = settings.oracle_password

# Oracle HCM API base URL for workers with work relationships
ORACLE_WORKERS_API = "https://eijs.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/workers"


class OracleTerminationFetcher:
    """Fetches terminated employee data from Oracle HCM API"""

    def __init__(self, base_url: str, username: str, password: str):
        """
        Initialize the Oracle HCM Termination Fetcher

        Args:
            base_url: Base URL for Oracle HCM API
            username: Username for basic auth
            password: Password for basic auth
        """
        self.base_url = base_url
        self.session = requests.Session()
        self.session.auth = (username, password)
        self.session.headers.update({"Content-Type": "application/json"})

    def fetch_all_workers(self) -> List[Dict[str, Any]]:
        """
        Fetch all worker data from the Oracle HCM API with pagination

        Returns:
            List of worker records with workRelationships data
        """
        logger.info("Fetching worker data from Oracle HCM API...")

        all_workers = []
        offset = 0
        limit = Config.API_LIMIT
        total_results = None

        while True:
            try:
                # Build URL with pagination and expand workRelationships
                url = (
                    f"{self.base_url}"
                    f"?expand=workRelationships.assignments"
                    f"&totalResults=true"
                    f"&limit={limit}"
                    f"&offset={offset}"
                )

                logger.info(f"Fetching workers: offset={offset}, limit={limit}")
                response = self.session.get(url)
                logger.debug(f"API response status: {response.status_code}")
                response.raise_for_status()

                data = response.json()

                # Get total results on first call
                if total_results is None:
                    total_results = data.get("totalResults", 0)
                    logger.info(f"Total workers in Oracle: {total_results}")

                items = data.get("items", [])
                if not items:
                    logger.info("No more items to fetch")
                    break

                all_workers.extend(items)
                logger.info(f"Fetched {len(items)} workers (total so far: {len(all_workers)})")

                # Check if we've fetched all records
                count = data.get("count", 0)
                if count < limit:
                    logger.info("Reached end of data (count < limit)")
                    break

                # Move to next page
                offset += limit

            except requests.exceptions.RequestException as e:
                logger.error(f"API request failed: {e}")
                break
            except Exception as e:
                logger.exception(f"Error fetching workers: {e}")
                break

        logger.info(f"Successfully fetched {len(all_workers)} total workers")
        return all_workers

    def extract_terminated_employees(self, workers: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extract employees with ActionCode = "RESIGNATION" from workers data

        Args:
            workers: List of worker records from Oracle API

        Returns:
            List of terminated employee records with relevant fields
        """
        terminated = []
        all_action_codes = set()  # Collect all unique action codes for debugging
        all_actions = set()  # Collect all unique Action values for debugging
        employees_with_termination_date = []  # Track all employees with termination dates

        # Log first worker structure for debugging
        if workers:
            first_worker = workers[0]
            work_rels = first_worker.get("workRelationships", [])
            if work_rels:
                first_wr = work_rels[0]
                logger.debug(f"Sample workRelationship keys: {list(first_wr.keys())}")
                print(f"\n🔍 Sample workRelationship keys: {list(first_wr.keys())}")
                
                # Check for assignments
                assignments = first_wr.get("assignments", [])
                if assignments:
                    first_assignment = assignments[0]
                    logger.debug(f"Sample assignment keys: {list(first_assignment.keys())}")
                    print(f"🔍 Sample assignment keys: {list(first_assignment.keys())}")

        for worker in workers:
            person_number = worker.get("PersonNumber")
            
            # Try to get name from FirstName/LastName or 'names' child collection
            first_name = worker.get("FirstName", "")
            last_name = worker.get("LastName", "")
            
            if not first_name and not last_name:
                names = worker.get("names", [])
                if names:
                    # Usually the first name in the list is the primary/current one
                    first_name = names[0].get("FirstName", "")
                    last_name = names[0].get("LastName", "")
            
            person_name = f"{first_name} {last_name}".strip()

            work_relationships = worker.get("workRelationships", [])
            if not work_relationships:
                continue

            for work_rel in work_relationships:
                # Check ActionCode at workRelationship level
                action_code = work_rel.get("ActionCode")
                termination_date = work_rel.get("TerminationDate")
                
                # Also check for "Action" field (alternative name)
                action = work_rel.get("Action")
                
                # Check in assignments if not found
                assignments = work_rel.get("assignments", [])
                for assignment in assignments:
                    if not action_code:
                        action_code = assignment.get("ActionCode")
                    if not action:
                        action = assignment.get("Action")
                
                # Collect all action codes and actions for debugging
                if action_code:
                    all_action_codes.add(action_code)
                if action:
                    all_actions.add(action)
                
                # Track employees with termination dates regardless of action code
                if termination_date:
                    employees_with_termination_date.append({
                        "person_number": person_number,
                        "person_name": person_name,
                        "action_code": action_code,
                        "action": action,
                        "termination_date": termination_date,
                    })

                # Check for RESIGNATION in ActionCode or Action
                if action_code == "RESIGNATION" or action == "RESIGNATION":
                    logger.info(
                        f"Found RESIGNATION: PersonNumber={person_number}, "
                        f"Name={person_name}, TerminationDate={termination_date}"
                    )

                    terminated.append({
                        "person_number": person_number,
                        "person_name": person_name,
                        "action_code": action_code or action,
                        "termination_date": termination_date,
                        "work_relationship": work_rel,
                    })
                    break  # Only need one resignation record per employee

        # Log all unique action codes found (for debugging)
        logger.info(f"All unique ActionCodes found: {sorted(all_action_codes)}")
        logger.info(f"All unique Actions found: {sorted(all_actions)}")
        print(f"\n📊 All unique ActionCodes found ({len(all_action_codes)}): {sorted(all_action_codes)}")
        print(f"📊 All unique Actions found ({len(all_actions)}): {sorted(all_actions)}")
        
        # Log employees with termination dates
        logger.info(f"Found {len(employees_with_termination_date)} employees with termination dates")
        print(f"👥 Employees with TerminationDate: {len(employees_with_termination_date)}")
        
        if employees_with_termination_date:
            print("\n📋 Sample employees with TerminationDate (first 10):")
            for emp in employees_with_termination_date[:10]:
                print(f"   - {emp['person_number']}: {emp['person_name']} | ActionCode: {emp['action_code']} | Action: {emp.get('action')} | Termination: {emp['termination_date']}")
        
        logger.info(f"Found {len(terminated)} employees with RESIGNATION action code")
        return terminated


async def get_existing_employees(
    session: AsyncSession, person_numbers: List[str]
) -> Dict[str, Employee]:
    """
    Get existing employees from database by their employee_id (PersonNumber)

    Args:
        session: Database session
        person_numbers: List of PersonNumbers to look up

    Returns:
        Dictionary mapping employee_id to Employee objects
    """
    if not person_numbers:
        return {}

    result = await session.execute(
        select(Employee).where(Employee.employee_id.in_(person_numbers))
    )
    employees = result.scalars().all()

    employee_map = {emp.employee_id: emp for emp in employees}
    logger.info(f"Found {len(employee_map)} existing employees in database")

    return employee_map


async def update_terminated_employees(
    session: AsyncSession,
    terminated_data: List[Dict[str, Any]],
    dry_run: bool = True
) -> Dict[str, Any]:
    """
    Update terminated employees in the database

    Args:
        session: Database session
        terminated_data: List of terminated employee data from Oracle
        dry_run: If True, only log changes without committing

    Returns:
        Summary of updates performed
    """
    if not terminated_data:
        logger.info("No terminated employees to process")
        return {"success": True, "updated": 0, "skipped": 0, "not_found": 0}

    # Get list of person numbers
    person_numbers = [emp["person_number"] for emp in terminated_data]

    # Get existing employees from database
    existing_employees = await get_existing_employees(session, person_numbers)

    updated_count = 0
    skipped_count = 0
    not_found_count = 0
    updated_employees = []
    skipped_employees = []
    not_found_employees = []

    for emp_data in terminated_data:
        person_number = emp_data["person_number"]
        person_name = emp_data["person_name"]
        termination_date_str = emp_data["termination_date"]

        # Check if employee exists in database
        if person_number not in existing_employees:
            logger.warning(
                f"Employee not found in database: PersonNumber={person_number}, Name={person_name}"
            )
            not_found_count += 1
            not_found_employees.append({
                "person_number": person_number,
                "name": person_name
            })
            continue

        employee = existing_employees[person_number]

        # Check if employee already has termination_date
        if employee.termination_date is not None:
            logger.info(
                f"Skipping already terminated employee: {person_number} ({person_name}), "
                f"existing termination_date={employee.termination_date}"
            )
            skipped_count += 1
            skipped_employees.append({
                "person_number": person_number,
                "name": person_name,
                "existing_termination_date": str(employee.termination_date)
            })
            continue

        # Parse termination date
        termination_date = None
        if termination_date_str:
            try:
                termination_date = datetime.strptime(
                    termination_date_str.split("T")[0], "%Y-%m-%d"
                ).date()
            except ValueError as e:
                logger.error(
                    f"Failed to parse termination date '{termination_date_str}' "
                    f"for employee {person_number}: {e}"
                )
                continue

        # Log the update
        logger.info(
            f"{'[DRY RUN] ' if dry_run else ''}Updating employee: {person_number} ({person_name})"
        )
        logger.info(f"  - termination_date: {termination_date}")
        logger.info(f"  - termination_reason: RESIGNATION")
        logger.info(f"  - date_of_exit: {termination_date}")
        logger.info(f"  - status: TERMINATED")
        logger.info(f"  - manager_l1_id: NULL")
        logger.info(f"  - manager_l2_id: NULL")
        logger.info(f"  - is_active: False")

        if not dry_run:
            # Update the employee record
            employee.termination_date = termination_date
            employee.termination_reason = "RESIGNATION"
            employee.date_of_exit = termination_date
            employee.status = EmployeeStatusEnum.TERMINATED
            employee.manager_l1_id = None
            employee.manager_l2_id = None
            employee.is_active = False
            employee.updated_at = datetime.utcnow()

        updated_count += 1
        updated_employees.append({
            "person_number": person_number,
            "name": person_name,
            "termination_date": str(termination_date) if termination_date else None
        })

    # Commit changes if not dry run
    if not dry_run and updated_count > 0:
        try:
            await session.commit()
            logger.info(f"Successfully committed {updated_count} employee updates")
        except Exception as e:
            await session.rollback()
            logger.error(f"Failed to commit updates: {e}")
            return {"success": False, "error": str(e)}

    # Log summary to log file
    logger.info("=" * 60)
    logger.info("TERMINATION SYNC SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Updated: {updated_count}")
    logger.info(f"Skipped: {skipped_count}")
    logger.info(f"Not found: {not_found_count}")
    logger.info("=" * 60)

    return {
        "success": True,
        "updated": updated_count,
        "skipped": skipped_count,
        "not_found": not_found_count,
        "dry_run": dry_run,
        "updated_employees": updated_employees,
        "skipped_employees": skipped_employees,
        "not_found_employees": not_found_employees,
    }


def print_summary(result: Dict[str, Any]):
    """Print a summary of the sync operation"""
    print("\n" + "=" * 70)
    print("EMPLOYEE TERMINATION SYNC SUMMARY")
    print("=" * 70)

    if result.get("dry_run"):
        print("🔸 MODE: DRY RUN (No changes committed to database)")
    else:
        print("🔹 MODE: LIVE (Changes committed to database)")

    print()

    if result.get("success"):
        print(f"✅ Updated: {result.get('updated', 0)} employees")
        print(f"⏭️  Skipped (already terminated): {result.get('skipped', 0)} employees")
        print(f"❌ Not found in database: {result.get('not_found', 0)} employees")

        # Print updated employees
        if result.get("updated_employees"):
            print("\n📋 Updated Employees:")
            for emp in result["updated_employees"]:
                print(f"   - {emp['person_number']}: {emp['name']} (Termination: {emp['termination_date']})")

        # Print skipped employees
        if result.get("skipped_employees"):
            print("\n⏭️  Skipped Employees (already terminated):")
            for emp in result["skipped_employees"]:
                print(f"   - {emp['person_number']}: {emp['name']} (Existing: {emp['existing_termination_date']})")

        # Print not found employees
        if result.get("not_found_employees"):
            print("\n❌ Employees Not Found in Database:")
            for emp in result["not_found_employees"]:
                print(f"   - {emp['person_number']}: {emp['name']}")
    else:
        print(f"❌ Error: {result.get('error', 'Unknown error')}")

    print("\n" + "=" * 70)


async def main():
    """Main function to run the termination sync"""
    print("\n" + "=" * 70)
    print("EMPLOYEE TERMINATION SYNC FROM ORACLE HCM")
    print("=" * 70)
    print(f"Dry Run Mode: {Config.DRY_RUN}")
    print(f"Batch Size: {Config.BATCH_SIZE}")
    print(f"API Limit: {Config.API_LIMIT}")
    print("=" * 70 + "\n")

    # Initialize the fetcher
    fetcher = OracleTerminationFetcher(
        base_url=ORACLE_WORKERS_API,
        username=oracle_username,
        password=oracle_password
    )

    # Fetch all workers from Oracle
    workers = fetcher.fetch_all_workers()
    if not workers:
        logger.error("No workers fetched from Oracle API")
        return

    # Extract terminated employees
    terminated = fetcher.extract_terminated_employees(workers)
    if not terminated:
        logger.info("No terminated employees found with RESIGNATION action code")
        print("\n✅ No terminated employees found with RESIGNATION action code")
        return

    # Update database
    async with AsyncSessionLocal() as session:
        result = await update_terminated_employees(
            session,
            terminated,
            dry_run=Config.DRY_RUN
        )

    # Print summary
    print_summary(result)

    logger.info("Termination sync completed")
    logger.info(f"Log file: {script_log_path.absolute()}")


if __name__ == "__main__":
    # To run with actual updates, set DRY_RUN to False
    # Config.DRY_RUN = False

    asyncio.run(main())
