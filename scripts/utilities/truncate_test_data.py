#!/usr/bin/env python3
"""
Truncate all test data for clean testing
Clears punch records, comp-off data, and notifications for testing purposes
"""

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import text
from src.db.database import get_async_session

async def clean_duplicate_compoff_applications():
    """Clean up duplicate comp-off applications for same employee and date"""
    print("🧹 Cleaning Duplicate Comp-Off Applications")
    print("=" * 50)
    
    session = await anext(get_async_session())
    
    try:
        # Find and remove duplicate comp-off applications
        duplicate_query = text("""
            WITH duplicates AS (
                SELECT 
                    id,
                    employee_id,
                    start_date,
                    end_date,
                    leave_type,
                    status,
                    created_at,
                    ROW_NUMBER() OVER (
                        PARTITION BY employee_id, start_date, end_date, leave_type 
                        ORDER BY created_at ASC
                    ) as rn
                FROM leave_applications 
                WHERE leave_type = 'COMP_OFF' 
                AND status = 'APPROVED'
            )
            SELECT 
                id, employee_id, start_date, end_date, status, created_at
            FROM duplicates 
            WHERE rn > 1
            ORDER BY employee_id, start_date, created_at
        """)
        
        duplicates_result = await session.execute(duplicate_query)
        duplicates = duplicates_result.fetchall()
        
        if duplicates:
            print(f"   Found {len(duplicates)} duplicate comp-off applications:")
            for dup in duplicates:
                print(f"     - ID: {dup.id}, Employee: {dup.employee_id}, Date: {dup.start_date}, Created: {dup.created_at}")
            
            # Delete the duplicates (keeping the first one created)
            duplicate_ids = [str(dup.id) for dup in duplicates]
            delete_query = text(f"""
                DELETE FROM leave_applications 
                WHERE id IN ('{"', '".join(duplicate_ids)}')
            """)
            
            result = await session.execute(delete_query)
            deleted_count = result.rowcount
            
            print(f"   ✅ Deleted {deleted_count} duplicate applications")
            await session.commit()
        else:
            print("   ✅ No duplicate comp-off applications found")
        
        return len(duplicates) if duplicates else 0
        
    except Exception as e:
        await session.rollback()
        print(f"   ❌ Error cleaning duplicates: {e}")
        import traceback
        traceback.print_exc()
        return 0
    
    finally:
        await session.close()

async def truncate_test_data():
    """Truncate all test data tables"""
    print("🧹 Truncating Test Data for Clean Testing")
    print("=" * 60)
    
    # First clean up duplicate comp-off applications
    duplicates_cleaned = await clean_duplicate_compoff_applications()
    print(f"\n📋 Cleaned up {duplicates_cleaned} duplicate comp-off applications\n")
    
    session = await anext(get_async_session())
    
    try:
        # List of tables to truncate in correct order (respecting foreign keys)
        tables = [
            # Workflow and approval instances (dependent on other tables)
            "workflow_instances",
            "approval_step_actions",
            "approval_steps",
            
            # Notifications (has foreign key dependencies)
            "notifications",
            
            # Roster related tables (dependent tables first)
            "roster_processing_logs",
            "roster_entries",
            "roster_submissions",
            
            # Comp-off related tables (dependent tables first)
            "compoff_avail_requests", 
            "compoff_credit_requests",
            "comp_off_balances",
            "compoff",  # Legacy table
            
            # Approval related tables (dependent tables first)
            "approval_requests",
            
            # Attendance and punch data (dependent tables first)
            "attendance_regularization_requests",
            "regularization_requests",
            "attendance_records", 
            "punch_records",
            
            # Attendance lookup tables (independent)
            "attendance_remarks",
            
            # Leave applications (now included for cleanup)
            "leave_applications",
        ]
        
        total_deleted = 0
        
        for table in tables:
            try:
                # Get count before deletion
                count_result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = count_result.scalar()
                
                if count > 0:
                    print(f"   🗑️  Truncating {table}: {count} records")
                    
                    # Truncate with CASCADE to handle foreign keys
                    await session.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))
                    total_deleted += count
                else:
                    print(f"   ✅ {table}: already empty")
                    
            except Exception as e:
                # Table might not exist or have foreign key issues
                if "does not exist" in str(e):
                    print(f"   ⚠️  {table}: table does not exist")
                else:
                    print(f"   ❌ {table}: error - {str(e)}")
                continue
        
        # Commit all truncations
        await session.commit()
        
        print(f"\n✅ Truncation Complete!")
        print(f"   Total records deleted: {total_deleted}")
        
        # Reset regularization quotas (since all requests are deleted, quota should be 0)
        print(f"\n🔄 Resetting regularization quotas...")
        try:
            result = await session.execute(text("UPDATE regularization_quotas SET regularizations_used = 0, updated_at = CURRENT_TIMESTAMP"))
            quota_count = result.rowcount
            print(f"   ✅ Regularization quotas reset: {quota_count} records updated")
            await session.commit()
        except Exception as e:
            print(f"   ⚠️  Could not reset regularization quotas: {e}")
        
        # Reset sequences to ensure clean IDs
        print(f"\n🔄 Resetting ID sequences...")
        sequences_to_reset = [
            "approval_requests_id_seq",
        ]
        
        for sequence in sequences_to_reset:
            try:
                await session.execute(text(f"ALTER SEQUENCE {sequence} RESTART WITH 1"))
                print(f"   ✅ Reset {sequence}")
            except Exception as e:
                if "does not exist" in str(e):
                    print(f"   ⚠️  {sequence}: does not exist")
                else:
                    print(f"   ❌ {sequence}: error - {str(e)}")
        
        await session.commit()
        
        return True
        
    except Exception as e:
        await session.rollback()
        print(f"❌ Error during truncation: {e}")
        import traceback
        traceback.print_exc()
        return False
        
    finally:
        await session.close()

async def verify_cleanup():
    """Verify that tables are empty"""
    print(f"\n🔍 Verifying cleanup...")
    
    session = await anext(get_async_session())
    
    try:
        verification_tables = [
            "punch_records",
            "attendance_records",
            "attendance_regularization_requests",
            "attendance_remarks",
            "roster_entries",
            "roster_submissions", 
            "roster_processing_logs",
            "comp_off_balances", 
            "compoff_credit_requests",
            "compoff_avail_requests",
            "compoff",
            "leave_applications",
            "notifications",
            "approval_requests",
            "approval_steps",
            "approval_step_actions",
            "workflow_instances"
        ]
        
        all_empty = True
        
        for table in verification_tables:
            try:
                count_result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = count_result.scalar()
                
                if count == 0:
                    print(f"   ✅ {table}: empty ({count} records)")
                else:
                    print(f"   ❌ {table}: {count} records remaining")
                    all_empty = False
                    
            except Exception as e:
                if "does not exist" in str(e):
                    print(f"   ⚠️  {table}: table does not exist")
                else:
                    print(f"   ❌ {table}: verification error - {str(e)}")
        
        return all_empty
        
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        return False
        
    finally:
        await session.close()

def show_usage():
    """Show script usage information"""
    print("""
📖 Test Data Truncation Script

This script will DELETE ALL DATA from the following tables:

🧹 CLEANUP OPERATIONS:
• Removes duplicate comp-off applications (keeps oldest)

📋 ATTENDANCE & PUNCH DATA:
• punch_records (all punch in/out records)
• attendance_records (all attendance summaries)
• attendance_regularization_requests (regularization requests)
• attendance_remarks (attendance comments)

📅 ROSTER DATA:
• roster_entries (roster schedules)
• roster_submissions (roster submissions)
• roster_processing_logs (processing history)

💰 COMP-OFF DATA:
• comp_off_balances (all comp-off credits)  
• compoff_credit_requests (credit requests)
• compoff_avail_requests (availability requests)
• compoff (legacy comp-off data)
• leave_applications (comp-off leave applications)

🔔 NOTIFICATIONS:
• notifications (all system notifications)

✅ APPROVAL & WORKFLOW DATA:
• approval_requests (all approval requests)
• approval_steps (approval step instances)
• approval_step_actions (approval actions)
• workflow_instances (workflow instances)

🚫 PRESERVED TABLES (NOT TRUNCATED):
• workflow_definitions (workflow templates)
• approval_workflows (approval workflow configs)
• approval_workflow_steps (approval step configs)

⚠️  WARNING: This is IRREVERSIBLE! Only use for testing!

Usage:
  python truncate_test_data.py --confirm

The --confirm flag is required to prevent accidental execution.
""")

async def main():
    """Main function"""
    print("🚀 Test Data Truncation Tool")
    print("For clean testing environment setup")
    print()
    
    # Check for confirmation flag
    if "--confirm" not in sys.argv:
        show_usage()
        return False
    
    # Show warning
    print("⚠️  WARNING: This will DELETE ALL test data!")
    print("   Tables affected:")
    print("   🧹 Cleanup: duplicate comp-off applications")
    print("   📋 Attendance: punch_records, attendance_records, regularization_requests")  
    print("   📅 Roster: roster_entries, roster_submissions, roster_processing_logs")
    print("   💰 Comp-off: comp_off_balances, compoff_*_requests, leave_applications")
    print("   🔔 Notifications: notifications")
    print("   ✅ Workflows: workflow_instances, approval_requests, approval_steps")
    print("   🚫 Preserved: workflow_definitions, approval_workflows (workflow configs)")
    print()
    
    # Skip confirmation if --confirm flag is used
    if "--confirm" in sys.argv:
        print("✅ Auto-confirmed via --confirm flag")
    else:
        response = input("Are you sure you want to continue? (type 'yes' to confirm): ")
        if response.lower() != 'yes':
            print("❌ Operation cancelled.")
            return False
    
    print()
    
    # Perform truncation
    success = await truncate_test_data()
    
    if success:
        # Verify cleanup
        clean = await verify_cleanup()
        
        if clean:
            print(f"\n🎉 SUCCESS!")
            print(f"✅ All test data has been cleaned")
            print(f"✅ Database is ready for fresh testing")
            print(f"\n💡 You can now:")
            print(f"   1. 📋 Punch in/out to create fresh attendance records")
            print(f"   2. 📅 Submit rosters and test roster processing")
            print(f"   3. 💰 Generate comp-off requests and test approval workflows")
            print(f"   4. 🔔 Verify notifications work correctly")
            print(f"   5. ✅ Test end-to-end approval workflows (configs preserved)")
            print(f"   6. 🧹 No more duplicate comp-off applications")
            return True
        else:
            print(f"\n⚠️  Cleanup partially successful")
            print(f"Some tables may still contain data")
            return False
    else:
        print(f"\n❌ Cleanup failed")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)