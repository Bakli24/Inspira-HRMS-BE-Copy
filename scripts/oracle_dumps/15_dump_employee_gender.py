#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Assign Employee Gender from Title

This script iterates through all employees in the database and assigns their 
gender based on their title value:
- "MR." -> MALE
- "MS.", "MISS", "MRS." -> FEMALE

It includes a DRY_RUN mode to safely preview changes.
"""

import asyncio
import logging.handlers
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.enums import GenderEnum
from src.db.database import AsyncSessionLocal
from src.models import Employee


class Config:
    """Configuration for the gender assignment script"""
    DRY_RUN = False  # Set to False to commit changes
    BATCH_SIZE = 100


def setup_script_logging():
    """Setup dedicated file logging for gender assignment script"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"gender_assignment_{timestamp}.log"
    log_dir = Path("logs") / "oracle_syncup_log"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / log_filename

    script_logger = logging.getLogger("scripts.oracle_dumps.gender_assignment")
    script_logger.setLevel(logging.DEBUG)

    script_file_handler = logging.handlers.RotatingFileHandler(
        log_path,
        maxBytes=50 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    script_file_handler.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)

    script_formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%H:%M:%S",
    )
    script_file_handler.setFormatter(script_formatter)
    console_handler.setFormatter(script_formatter)

    script_logger.addHandler(script_file_handler)
    script_logger.addHandler(console_handler)

    script_logger.info("=" * 60)
    script_logger.info("🚀 EMPLOYEE GENDER ASSIGNMENT SCRIPT STARTED")
    script_logger.info(f"📁 Log file: {log_path.absolute()}")
    script_logger.info(f"⏰ Started at: {datetime.now().isoformat()}")
    script_logger.info(f"🔧 Dry run mode: {Config.DRY_RUN}")
    script_logger.info("=" * 60)

    return script_logger, log_path


logger, script_log_path = setup_script_logging()

TITLE_TO_GENDER = {
    "MR.": GenderEnum.MALE,
    "MS.": GenderEnum.FEMALE,
    "MISS": GenderEnum.FEMALE,
    "MRS.": GenderEnum.FEMALE
}


async def assign_gender_based_on_title(session: AsyncSession, dry_run: bool = True):
    """Fetch all employees and update gender based on title"""
    logger.info("Fetching all employees from database...")
    
    result = await session.execute(select(Employee))
    employees = result.scalars().all()
    
    logger.info(f"Found {len(employees)} employees to check.")
    
    updated_count = 0
    skipped_count = 0
    no_title_count = 0
    ignored_count = 0
    
    for employee in employees:
        title = (employee.title or "").strip().upper()
        
        if not title:
            no_title_count += 1
            continue
            
        target_gender = TITLE_TO_GENDER.get(title)
        
        if not target_gender:
            logger.debug(f"Unknown title '{title}' for employee {employee.employee_id}. Skipping.")
            ignored_count += 1
            continue
            
        if employee.gender == target_gender:
            skipped_count += 1
            continue
            
        # Log the update
        logger.info(
            f"{'[DRY RUN] ' if dry_run else ''}Updating gender for {employee.employee_id} ({employee.full_name}): "
            f"Title='{title}' | Old Gender={employee.gender} -> New Gender={target_gender}"
        )
        
        if not dry_run:
            employee.gender = target_gender
            employee.updated_at = datetime.utcnow()
            
        updated_count += 1
        
        # Periodic commit for large datasets if not dry run
        if not dry_run and updated_count % Config.BATCH_SIZE == 0:
            await session.commit()
            logger.info(f"Committed batch of {Config.BATCH_SIZE} updates.")

    if not dry_run and updated_count > 0:
        await session.commit()
        logger.info(f"Final commit completed. Total updated: {updated_count}")

    return {
        "updated": updated_count,
        "skipped": skipped_count,
        "no_title": no_title_count,
        "ignored": ignored_count,
        "total": len(employees)
    }


async def main():
    """Main execution function"""
    async with AsyncSessionLocal() as session:
        try:
            stats = await assign_gender_based_on_title(session, dry_run=Config.DRY_RUN)
            
            logger.info("=" * 60)
            logger.info("GENDER ASSIGNMENT SUMMARY")
            logger.info("=" * 60)
            logger.info(f"Total Employees Checked: {stats['total']}")
            logger.info(f"Updated: {stats['updated']}")
            logger.info(f"Skipped (Already correct): {stats['skipped']}")
            logger.info(f"No Title found: {stats['no_title']}")
            logger.info(f"Unknown Titles (ignored): {stats['ignored']}")
            logger.info("=" * 60)
            
            print("\n" + "=" * 60)
            print("GENDER ASSIGNMENT SUMMARY")
            print("=" * 60)
            print(f"Update Mode: {'DRY RUN' if Config.DRY_RUN else 'LIVE'}")
            print(f"Total: {stats['total']}")
            print(f"✅ Updated: {stats['updated']}")
            print(f"⏭️  Skipped: {stats['skipped']}")
            print(f"⚠️  No Title: {stats['no_title']}")
            print(f"❓ Unknown: {stats['ignored']}")
            print("=" * 60)
            
        except Exception as e:
            logger.exception(f"An error occurred during gender assignment: {e}")
            await session.rollback()
        finally:
            logger.info("Script execution finished.")


if __name__ == "__main__":
    asyncio.run(main())
