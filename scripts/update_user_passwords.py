#!/usr/bin/env python3
"""
Script to update all user passwords to a standardized format:
"OneI@" + last 4 characters of Employee ID

Example: For employee ID "IEIPL2708", password becomes "OneI@2708"
"""

import asyncio
import sys
import os
from pathlib import Path

# Add the project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.database import get_async_session
from src.models.employee import Employee
from src.core.security import get_password_hash
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def generate_password(employee_id: str) -> str:
    """
    Generate password based on employee ID
    Format: "OneI@" + last 4 characters of employee ID
    
    Args:
        employee_id: The employee ID (e.g., "IEIPL2708")
        
    Returns:
        Generated password (e.g., "OneI@2708")
    """
    if not employee_id or len(employee_id) < 4:
        logger.warning(f"Employee ID '{employee_id}' is too short, using full ID")
        return f"OneI@{employee_id}"
    
    last_4_chars = employee_id[-4:]
    password = f"OneI@{last_4_chars}"
    return password

async def update_all_passwords(dry_run: bool = True):
    """
    Update passwords for all employees
    
    Args:
        dry_run: If True, only show what would be updated without making changes
    """
    logger.info("Starting password update process...")
    logger.info(f"Dry run mode: {dry_run}")
    
    async for session in get_async_session():
        try:
            # Get all employees with employee_id
            query = select(Employee).where(
                Employee.employee_id.isnot(None),
                Employee.employee_id != ""
            )
            result = await session.execute(query)
            employees = result.scalars().all()
            
            if not employees:
                logger.warning("No employees found with valid employee IDs")
                return
            
            logger.info(f"Found {len(employees)} employees to update")
            print("\n" + "="*80)
            print("PASSWORD UPDATE PREVIEW")
            print("="*80)
            
            updated_count = 0
            skipped_count = 0
            
            for employee in employees:
                try:
                    # Generate new password
                    new_password = generate_password(employee.employee_id)
                    
                    # Show preview
                    print(f"Employee: {employee.full_name or 'Unknown'}")
                    print(f"  Employee ID: {employee.employee_id}")
                    print(f"  Email: {employee.email}")
                    print(f"  New Password: {new_password}")
                    print(f"  Status: {'✓ Active' if employee.is_active else '✗ Inactive'}")
                    print("-" * 60)
                    
                    if not dry_run:
                        # Hash the new password
                        hashed_password = get_password_hash(new_password)
                        
                        # Update the employee's password
                        await session.execute(
                            update(Employee)
                            .where(Employee.id == employee.id)
                            .values(
                                password_hash=hashed_password,
                                is_password_set=True,  # Mark password as set
                                password_reset_token=None,  # Clear any existing reset tokens
                                password_reset_expires=None  # Clear reset expiry
                            )
                        )
                        updated_count += 1
                        logger.info(f"Updated password for {employee.employee_id}")
                    else:
                        updated_count += 1
                        
                except Exception as e:
                    logger.error(f"Error processing employee {employee.employee_id}: {e}")
                    skipped_count += 1
                    continue
            
            if not dry_run:
                # Commit all changes
                await session.commit()
                logger.info("All password updates committed to database")
            
            # Summary
            print("\n" + "="*80)
            print("SUMMARY")
            print("="*80)
            print(f"Total employees processed: {len(employees)}")
            print(f"Passwords {'would be ' if dry_run else ''}updated: {updated_count}")
            print(f"Employees skipped: {skipped_count}")
            
            if dry_run:
                print("\n⚠️  This was a DRY RUN - no actual changes were made")
                print("To apply changes, run: python scripts/update_user_passwords.py --execute")
            else:
                print("\n✅ Password update completed successfully!")
                print("🔐 Users can now log in with their new passwords")
            
        except Exception as e:
            await session.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            await session.close()

async def update_single_employee(employee_id: str, dry_run: bool = True):
    """
    Update password for a single employee
    
    Args:
        employee_id: The employee ID to update
        dry_run: If True, only show what would be updated
    """
    logger.info(f"Updating password for employee: {employee_id}")
    
    async for session in get_async_session():
        try:
            # Find the employee
            query = select(Employee).where(Employee.employee_id == employee_id)
            result = await session.execute(query)
            employee = result.scalar_one_or_none()
            
            if not employee:
                logger.error(f"Employee with ID '{employee_id}' not found")
                return
            
            # Generate new password
            new_password = generate_password(employee.employee_id)
            
            print(f"\nEmployee: {employee.full_name or 'Unknown'}")
            print(f"Employee ID: {employee.employee_id}")
            print(f"Email: {employee.email}")
            print(f"New Password: {new_password}")
            print(f"Status: {'✓ Active' if employee.is_active else '✗ Inactive'}")
            
            if not dry_run:
                # Hash and update password
                hashed_password = get_password_hash(new_password)
                
                await session.execute(
                    update(Employee)
                    .where(Employee.id == employee.id)
                    .values(
                        password_hash=hashed_password,
                        is_password_set=True,  # Mark password as set
                        password_reset_token=None,  # Clear any existing reset tokens
                        password_reset_expires=None  # Clear reset expiry
                    )
                )
                await session.commit()
                print("✅ Password updated successfully!")
            else:
                print("⚠️  DRY RUN - no changes made")
                
        except Exception as e:
            await session.rollback()
            logger.error(f"Error updating employee {employee_id}: {e}")
            raise
        finally:
            await session.close()

def main():
    """Main function with command line argument parsing"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Update employee passwords to standardized format: OneI@[last4digits]"
    )
    parser.add_argument(
        "--execute", 
        action="store_true", 
        help="Actually update passwords (default is dry-run)"
    )
    parser.add_argument(
        "--employee-id", 
        type=str, 
        help="Update password for specific employee ID only"
    )
    parser.add_argument(
        "--confirm", 
        action="store_true", 
        help="Skip confirmation prompt"
    )
    
    args = parser.parse_args()
    
    # Determine if this is a dry run
    dry_run = not args.execute
    
    # Show warning for actual execution
    if not dry_run and not args.confirm:
        print("⚠️  WARNING: This will update passwords for all employees!")
        print("🔐 Users will be able to log in with their new passwords immediately")
        response = input("\nAre you sure you want to continue? (yes/no): ")
        if response.lower() not in ['yes', 'y']:
            print("Operation cancelled.")
            return
    
    # Run the update
    if args.employee_id:
        # Update single employee
        asyncio.run(update_single_employee(args.employee_id, dry_run))
    else:
        # Update all employees
        asyncio.run(update_all_passwords(dry_run))

if __name__ == "__main__":
    main()