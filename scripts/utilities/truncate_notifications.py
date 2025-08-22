#!/usr/bin/env python3
"""
Script to truncate all records in notification tables
Use with caution - this will delete ALL notification data
"""

import asyncio
import sys
from datetime import datetime
from sqlalchemy import text
from src.db.database import AsyncSessionLocal

async def truncate_notification_tables():
    """Truncate all records from notification tables"""
    
    # Tables to truncate (in order to handle foreign key constraints)
    tables_to_truncate = [
        "notifications",
        "attendance_regularization_requests"
    ]
    
    async with AsyncSessionLocal() as session:
        try:
            print("🗑️  Notification Tables Cleanup Script")
            print("=" * 50)
            print(f"⚠️  WARNING: This will DELETE ALL records from notification tables!")
            print(f"📅 Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print()
            
            # Get confirmation from user
            if len(sys.argv) > 1 and sys.argv[1] == "--confirm":
                confirmed = True
                print("✅ Auto-confirmed via --confirm flag")
            else:
                print("Tables to be truncated:")
                for table in tables_to_truncate:
                    print(f"   • {table}")
                print()
                
                response = input("❓ Are you sure you want to proceed? (type 'YES' to confirm): ")
                confirmed = response.strip().upper() == 'YES'
            
            if not confirmed:
                print("❌ Operation cancelled by user")
                return False
            
            print("\n🔍 Checking current record counts...")
            
            # Check current record counts
            record_counts = {}
            for table in tables_to_truncate:
                result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = result.scalar()
                record_counts[table] = count
                print(f"   📊 {table}: {count} records")
            
            total_records = sum(record_counts.values())
            if total_records == 0:
                print("\n✅ No records found. Tables are already empty.")
                return True
            
            print(f"\n🎯 Total records to delete: {total_records}")
            print("\n🚀 Starting truncation process...")
            
            # Truncate tables (in reverse order to handle foreign key constraints)
            for table in reversed(tables_to_truncate):
                print(f"   🗑️  Truncating {table}...")
                
                # Use TRUNCATE for better performance and auto-reset sequences
                await session.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))
                
                # Verify truncation
                result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                remaining_count = result.scalar()
                
                if remaining_count == 0:
                    print(f"   ✅ {table}: {record_counts[table]} records deleted")
                else:
                    print(f"   ⚠️  {table}: {remaining_count} records still remain!")
            
            # Commit the transaction
            await session.commit()
            
            print(f"\n🎉 Truncation completed successfully!")
            print(f"📈 Summary:")
            for table, count in record_counts.items():
                print(f"   • {table}: {count} records deleted")
            print(f"   • Total: {total_records} records deleted")
            
            # Final verification
            print(f"\n🔍 Final verification:")
            all_clean = True
            for table in tables_to_truncate:
                result = await session.execute(text(f"SELECT COUNT(*) FROM {table}"))
                count = result.scalar()
                status = "✅ Clean" if count == 0 else f"⚠️  {count} records remaining"
                print(f"   📊 {table}: {status}")
                if count > 0:
                    all_clean = False
            
            if all_clean:
                print(f"\n✅ All notification tables successfully truncated!")
            else:
                print(f"\n⚠️  Some tables may not be completely clean")
            
            return True
            
        except Exception as e:
            print(f"\n❌ Error during truncation: {e}")
            print("🔄 Rolling back transaction...")
            await session.rollback()
            import traceback
            traceback.print_exc()
            return False

async def show_table_info():
    """Show information about notification tables"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("📋 Notification Tables Information")
            print("=" * 50)
            
            # Get table information
            tables_query = """
            SELECT 
                schemaname,
                tablename,
                hasindexes,
                hasrules,
                hastriggers
            FROM pg_tables 
            WHERE schemaname = 'public' 
            AND (tablename LIKE '%notification%' OR tablename = 'attendance_regularization_requests')
            ORDER BY tablename;
            """
            
            result = await session.execute(text(tables_query))
            tables = result.fetchall()
            
            for table in tables:
                schema, name, has_indexes, has_rules, has_triggers = table
                print(f"\n📝 Table: {schema}.{name}")
                print(f"   🏷️  Indexes: {'Yes' if has_indexes else 'No'}")
                print(f"   📜 Rules: {'Yes' if has_rules else 'No'}")
                print(f"   ⚡ Triggers: {'Yes' if has_triggers else 'No'}")
                
                # Get record count
                count_result = await session.execute(text(f"SELECT COUNT(*) FROM {name}"))
                count = count_result.scalar()
                print(f"   📊 Records: {count}")
                
                # Get recent records info
                if count > 0:
                    try:
                        recent_query = f"""
                        SELECT MIN(created_at) as oldest, MAX(created_at) as newest 
                        FROM {name} 
                        WHERE created_at IS NOT NULL
                        """
                        recent_result = await session.execute(text(recent_query))
                        recent_data = recent_result.fetchone()
                        if recent_data and recent_data[0]:
                            print(f"   📅 Date Range: {recent_data[0].strftime('%Y-%m-%d')} to {recent_data[1].strftime('%Y-%m-%d')}")
                    except:
                        pass  # Table might not have created_at column
            
        except Exception as e:
            print(f"❌ Error getting table information: {e}")

def print_usage():
    """Print script usage information"""
    print("🔧 Notification Tables Cleanup Script")
    print("=" * 50)
    print("Usage:")
    print(f"  python {sys.argv[0]} [options]")
    print()
    print("Options:")
    print("  --help          Show this help message")
    print("  --info          Show table information only")
    print("  --confirm       Auto-confirm truncation (skip interactive prompt)")
    print()
    print("Examples:")
    print(f"  python {sys.argv[0]}              # Interactive mode")
    print(f"  python {sys.argv[0]} --info       # Show table info only")
    print(f"  python {sys.argv[0]} --confirm    # Auto-confirm truncation")
    print()
    print("⚠️  WARNING: This script will permanently delete ALL notification data!")

async def main():
    """Main function"""
    
    # Parse command line arguments
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        
        if arg == "--help":
            print_usage()
            return
        
        elif arg == "--info":
            await show_table_info()
            return
    
    # Show table info first
    await show_table_info()
    print()
    
    # Proceed with truncation
    success = await truncate_notification_tables()
    
    if success:
        print(f"\n🎯 Operation completed successfully!")
        sys.exit(0)
    else:
        print(f"\n💥 Operation failed!")
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())