#!/usr/bin/env python3
"""
Script to sync all employee role boolean flags.

This script ensures that all employee boolean flags (is_hr, is_manager, is_admin, is_finance)
are properly synchronized with their role assignments in the employee_roles table.

Usage:
    python scripts/sync_all_role_flags.py [--method bulk|individual] [--verbose]
    
    --method bulk:       Use fast SQL-based bulk sync (default)
    --method individual: Use individual employee sync (more detailed output)
    --verbose:          Show detailed output
"""

import asyncio
import argparse
import sys
from pathlib import Path

# Add src to path to allow imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.db.database import AsyncSessionLocal
from src.utils.role_sync import RoleSyncUtility


async def main():
    parser = argparse.ArgumentParser(description="Sync employee role boolean flags")
    parser.add_argument(
        "--method", 
        choices=["bulk", "individual"], 
        default="bulk",
        help="Sync method to use (default: bulk)"
    )
    parser.add_argument(
        "--verbose", 
        action="store_true",
        help="Show detailed output"
    )
    parser.add_argument(
        "--employee-email",
        help="Sync only a specific employee by email"
    )
    
    args = parser.parse_args()
    
    print("🔄 Employee Role Flag Synchronization")
    print("=" * 50)
    
    async with AsyncSessionLocal() as session:
        try:
            if args.employee_email:
                # Sync specific employee
                print(f"🎯 Syncing employee: {args.employee_email}")
                
                from sqlalchemy import select
                from src.models.employee import Employee
                
                result = await session.execute(
                    select(Employee).where(Employee.email == args.employee_email)
                )
                employee = result.scalar_one_or_none()
                
                if not employee:
                    print(f"❌ Employee with email '{args.employee_email}' not found")
                    return 1
                
                sync_result = await RoleSyncUtility.sync_employee_flags(session, employee)
                await session.commit()
                
                print(f"✅ Synced: {sync_result['employee_name']}")
                print(f"   Applied roles: {sync_result['applied_roles']}")
                print(f"   Flags: {sync_result['flags']}")
                
            elif args.method == "bulk":
                # Use bulk SQL sync
                print("🚀 Using bulk SQL synchronization...")
                
                sync_stats = await RoleSyncUtility.bulk_sync_by_sql(session)
                await session.commit()
                
                print("✅ Bulk synchronization completed!")
                print("\n📊 Statistics:")
                total_updates = 0
                for key, count in sync_stats.items():
                    flag_name = key.replace('_updated', '').replace('_', ' ').title()
                    print(f"   {flag_name:12}: {count:4} employees updated")
                    total_updates += count
                
                print(f"   {'Total':12}: {total_updates:4} flag updates")
                
            else:
                # Use individual employee sync
                print("👥 Using individual employee synchronization...")
                
                sync_results = await RoleSyncUtility.sync_all_employees(session)
                await session.commit()
                
                print(f"✅ Synchronized {len(sync_results)} employees")
                
                if args.verbose:
                    print("\n📋 Detailed Results:")
                    for result in sync_results[:20]:  # Show first 20
                        flags = result['flags']
                        flag_summary = []
                        if flags['is_hr']: flag_summary.append('HR')
                        if flags['is_manager']: flag_summary.append('MGR')
                        if flags['is_admin']: flag_summary.append('ADM')
                        if flags['is_finance']: flag_summary.append('FIN')
                        
                        role_count = len(result['applied_roles'])
                        print(f"   {result['employee_name']:30} | Roles: {role_count:2} | Flags: {', '.join(flag_summary) or 'None'}")
                    
                    if len(sync_results) > 20:
                        print(f"   ... and {len(sync_results) - 20} more employees")
                
                # Summary statistics
                flag_counts = {
                    'hr': sum(1 for r in sync_results if r['flags']['is_hr']),
                    'manager': sum(1 for r in sync_results if r['flags']['is_manager']),
                    'admin': sum(1 for r in sync_results if r['flags']['is_admin']),
                    'finance': sum(1 for r in sync_results if r['flags']['is_finance'])
                }
                
                print("\n📊 Final Flag Distribution:")
                for flag, count in flag_counts.items():
                    print(f"   {flag.title():12}: {count:4} employees")
            
            print("\n🎉 Synchronization completed successfully!")
            return 0
            
        except Exception as e:
            print(f"❌ Error during synchronization: {str(e)}")
            if args.verbose:
                import traceback
                traceback.print_exc()
            return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)