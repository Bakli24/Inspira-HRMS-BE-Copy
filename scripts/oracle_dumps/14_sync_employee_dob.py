#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sync Employee Date of Birth from Oracle HCM API

This script fetches employee data from the Oracle HCM API and updates the
date_of_birth column in the local database.

Only updates employees that:
1. Exist in the database (PersonNumber matches employee_id)
2. Have a DateOfBirth in Oracle (even if they already have one locally, this keeps it in sync)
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
from src.core.logging_config import get_logger, setup_logging
from src.db.database import AsyncSessionLocal
from src.models import Employee

# Load environment variables from .env file
load_dotenv()

# Initialize logging system
setup_logging(log_level="DEBUG")


class Config:
    """Configuration for the DOB sync script"""
    DRY_RUN = False  # Set to True for dry run (logging only)
    BATCH_SIZE = 50  # Number of records to process in each batch
    API_LIMIT = 200  # Number of records to fetch per API call


def setup_script_logging():
    """Setup dedicated file logging for DOB sync script"""
    # Create timestamp for log filename
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"dob_sync_{timestamp}.log"
    log_dir = Path("logs") / "oracle_syncup_log"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / log_filename

    # Create the script-specific logger
    script_logger = logging.getLogger("scripts.oracle_dumps.dob_sync")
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
    script_logger.info("🚀 EMPLOYEE DOB SYNC SCRIPT STARTED")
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

# Oracle HCM API base URL for workers
ORACLE_WORKERS_API = "https://eijs.fa.em2.oraclecloud.com/hcmRestApi/resources/11.13.18.05/workers"


class OracleDOBFetcher:
    """Fetches employee DOB data from Oracle HCM API"""

    def __init__(self, base_url: str, username: str, password: str):
        """
        Initialize the Oracle HCM DOB Fetcher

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
        Fetch worker data from the Oracle HCM API with pagination

        Returns:
            List of worker records with PersonNumber and DateOfBirth
        """
        logger.info("Fetching worker data from Oracle HCM API...")

        all_workers = []
        offset = 0
        limit = Config.API_LIMIT
        total_results = None

        while True:
            try:
                # Build URL with pagination
                # fields=PersonNumber,DateOfBirth to minimize payload
                url = (
                    f"{self.base_url}"
                    f"?fields=PersonNumber,DateOfBirth"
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


async def update_employee_dob(
    session: AsyncSession,
    worker_data: List[Dict[str, Any]],
    dry_run: bool = True
) -> Dict[str, Any]:
    """
    Update employee DOB in the database

    Args:
        session: Database session
        worker_data: List of worker data from Oracle
        dry_run: If True, only log changes without committing

    Returns:
        Summary of updates performed
    """
    if not worker_data:
        logger.info("No worker data to process")
        return {"success": True, "updated": 0, "skipped": 0, "not_found": 0}

    # Filter out workers without DOB
    valid_data = [w for w in worker_data if w.get("DateOfBirth") and w.get("PersonNumber")]
    logger.info(f"Processing {len(valid_data)} workers with DateOfBirth and PersonNumber")

    # Get list of person numbers
    person_numbers = [emp["PersonNumber"] for emp in valid_data]

    # Get existing employees from database
    existing_employees = await get_existing_employees(session, person_numbers)

    updated_count = 0
    skipped_count = 0
    not_found_count = 0
    updated_employees = []
    not_found_employees = []

    for emp_data in valid_data:
        person_number = emp_data["PersonNumber"]
        dob_str = emp_data["DateOfBirth"]

        # Check if employee exists in database
        if person_number not in existing_employees:
            logger.debug(f"Employee not found in database: PersonNumber={person_number}")
            not_found_count += 1
            not_found_employees.append(person_number)
            continue

        employee = existing_employees[person_number]

        # Parse DOB
        try:
            # Oracle DOB usually comes as YYYY-MM-DD
            new_dob = datetime.strptime(dob_str.split("T")[0], "%Y-%m-%d").date()
        except (ValueError, IndexError) as e:
            logger.error(f"Failed to parse DOB '{dob_str}' for employee {person_number}: {e}")
            continue

        # Check if DOB is already the same
        if employee.date_of_birth == new_dob:
            logger.debug(f"DOB already correct for {person_number}: {new_dob}")
            skipped_count += 1
            continue

        # Log the update
        logger.info(
            f"{'[DRY RUN] ' if dry_run else ''}Updating DOB for employee: {person_number} | "
            f"Old: {employee.date_of_birth} -> New: {new_dob}"
        )

        if not dry_run:
            # Update the employee record
            employee.date_of_birth = new_dob
            employee.updated_at = datetime.utcnow()

        updated_count += 1
        updated_employees.append({
            "person_number": person_number,
            "dob": str(new_dob)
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

    # Log summary
    logger.info("=" * 60)
    logger.info("DOB SYNC SUMMARY")
    logger.info("=" * 60)
    logger.info(f"Updated: {updated_count}")
    logger.info(f"Skipped (already correct): {skipped_count}")
    logger.info(f"Not found in DB: {not_found_count}")
    logger.info("=" * 60)

    return {
        "success": True,
        "updated": updated_count,
        "skipped": skipped_count,
        "not_found": not_found_count,
        "dry_run": dry_run,
        "updated_employees": updated_employees[:10], # Show sample
    }


async def main():
    """Main function to run the DOB sync"""
    print("\n" + "=" * 70)
    print("EMPLOYEE DOB SYNC FROM ORACLE HCM")
    print("=" * 70)
    print(f"Dry Run Mode: {Config.DRY_RUN}")
    print(f"API Limit: {Config.API_LIMIT}")
    print("=" * 70 + "\n")

    # Initialize the fetcher
    fetcher = OracleDOBFetcher(
        base_url=ORACLE_WORKERS_API,
        username=oracle_username,
        password=oracle_password
    )

    # Fetch workers from Oracle
    workers = fetcher.fetch_all_workers()
    if not workers:
        logger.error("No workers fetched from Oracle API")
        return

    # Update database
    async with AsyncSessionLocal() as session:
        result = await update_employee_dob(
            session,
            workers,
            dry_run=Config.DRY_RUN
        )

    # Print summary
    print("\n" + "=" * 70)
    print("DOB SYNC SUMMARY")
    print("=" * 70)
    if result.get("dry_run"):
        print("🔸 MODE: DRY RUN (No changes committed)")
    else:
        print("🔹 MODE: LIVE (Changes committed)")
    
    if result.get("success"):
        print(f"✅ Updated: {result.get('updated', 0)} employees")
        print(f"⏭️  Skipped: {result.get('skipped', 0)} employees")
        print(f"❌ Not found: {result.get('not_found', 0)} employees")
    else:
        print(f"❌ Error: {result.get('error')}")
    print("=" * 70)

    logger.info("DOB sync completed")
    logger.info(f"Log file: {script_log_path.absolute()}")


if __name__ == "__main__":
    asyncio.run(main())
