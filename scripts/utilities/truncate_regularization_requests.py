#!/usr/bin/env python3
"""
Script to truncate regularization requests table.
This will remove all regularization requests and reset the table.

WARNING: This will permanently delete all regularization requests!
Use with caution in production environments.

Usage:
  python truncate_regularization_requests.py          # Interactive mode (asks for confirmation)
  python truncate_regularization_requests.py --force  # Non-interactive mode (auto-confirms)
"""

import asyncio
import sys
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

# Add the src directory to Python path
sys.path.append('.')

from src.db.database import AsyncSessionLocal
from src.core.config import get_settings

async def truncate_regularization_requests(force=False):
    """Truncate the regularization requests table and related data."""
    
    print("🚨 WARNING: This will permanently delete ALL regularization requests!")
    print("This includes:")
    print("  - All regularization_requests records")
    print("  - All regularization_quota records") 
    print("  - Related approval_requests for regularization")
    print()
    
    if not force:
        try:
            confirmation = input("Are you sure you want to proceed? Type 'YES' to confirm: ")
            if confirmation != 'YES':
                print("❌ Operation cancelled.")
                return
        except EOFError:
            print("❌ Cannot read input. Use --force flag for non-interactive mode.")
            return
    else:
        print("🚀 Force mode: Proceeding without confirmation...")
    
    print("\n🔄 Starting truncation process...")
    
    try:
        async with AsyncSessionLocal() as session:
            print("📊 Checking current record counts...")
            
            # Check current counts
            reg_count_result = await session.execute(text("SELECT COUNT(*) FROM regularization_requests"))
            reg_count = reg_count_result.scalar()
            
            quota_count_result = await session.execute(text("SELECT COUNT(*) FROM regularization_quotas"))
            quota_count = quota_count_result.scalar()
            
            approval_count_result = await session.execute(text(
                "SELECT COUNT(*) FROM approval_requests WHERE entity_type = 'regularization'"
            ))
            approval_count = approval_count_result.scalar()
            
            print(f"  - Regularization requests: {reg_count}")
            print(f"  - Regularization quotas: {quota_count}")
            print(f"  - Related approval requests: {approval_count}")
            
            if reg_count == 0 and quota_count == 0 and approval_count == 0:
                print("✅ No records to delete. Tables are already empty.")
                return
            
            print("\n🗑️  Deleting records...")
            
            # Delete in correct order to respect foreign key constraints
            # regularization_requests references approval_requests, so delete requests first
            
            # 1. Delete regularization requests first (they reference approval_requests)
            if reg_count > 0:
                await session.execute(text("DELETE FROM regularization_requests"))
                print(f"  ✅ Deleted {reg_count} regularization requests")
            
            # 2. Delete related approval requests after regularization_requests
            if approval_count > 0:
                await session.execute(text(
                    "DELETE FROM approval_requests WHERE entity_type = 'regularization'"
                ))
                print(f"  ✅ Deleted {approval_count} approval requests")
            
            # 3. Delete regularization quotas (independent table)
            if quota_count > 0:
                await session.execute(text("DELETE FROM regularization_quotas"))
                print(f"  ✅ Deleted {quota_count} quota records")
            
            # Reset sequences (auto-increment counters) properly
            try:
                # Get the current max ID in approval_requests table
                max_id_result = await session.execute(text("SELECT COALESCE(MAX(id), 0) FROM approval_requests"))
                max_id = max_id_result.scalar()
                
                # Reset sequence to max_id + 1 so next insert will work
                await session.execute(text(
                    f"SELECT setval(pg_get_serial_sequence('approval_requests', 'id'), {max_id + 1}, false)"
                ))
                print(f"  ✅ Reset approval_requests sequence to {max_id + 1}")
            except Exception as e:
                print(f"  ⚠️ Warning: Could not reset sequence: {e}")
                # Continue anyway - this is not critical
            
            # Commit all changes
            await session.commit()
            
            print("\n🎉 Truncation completed successfully!")
            print("\n📋 Summary:")
            print("  - All regularization requests have been deleted")
            print("  - All quota records have been reset")
            print("  - Related approval requests have been cleaned up")
            print("  - You should now see August 1st and 4th as eligible dates")
            print("\n💡 Next steps:")
            print("  1. Restart your backend server")
            print("  2. Refresh the regularization page")
            print("  3. You should now see all 5 eligible working days")
            
    except Exception as e:
        print(f"\n❌ Error during truncation: {str(e)}")
        print("\nPlease check:")
        print("  - Database connection settings")
        print("  - Table names and structure")
        print("  - Foreign key constraints")
        raise

async def main():
    """Main function to run the truncation script."""
    print("🔧 Regularization Requests Truncation Script")
    print("=" * 50)
    
    # Check for force flag
    force = "--force" in sys.argv
    
    await truncate_regularization_requests(force=force)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n❌ Operation cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Script failed: {str(e)}")
        sys.exit(1)