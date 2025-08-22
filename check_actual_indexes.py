"""Check what indexes actually exist in the database"""

import asyncio
import asyncpg
from src.core.config import get_settings

settings = get_settings()

async def check_indexes():
    """Check actual indexes in the database"""
    
    conn = await asyncpg.connect(settings.database_url)
    
    try:
        # Get all indexes on key tables  
        indexes_query = """
        SELECT 
            i.tablename,
            i.indexname,
            i.indexdef
        FROM 
            pg_indexes i
        WHERE 
            i.tablename IN ('employees', 'punch_records', 'attendance_records', 'leave_applications', 'workflow_instances')
            AND i.indexname NOT LIKE '%pkey%'
        ORDER BY i.tablename, i.indexname;
        """
        
        result = await conn.fetch(indexes_query)
        
        print("=== ACTUAL DATABASE INDEXES ===")
        current_table = None
        
        for row in result:
            if row['tablename'] != current_table:
                current_table = row['tablename']
                print(f"\nTABLE: {current_table}")
                print("-" * 50)
                
            print(f"  [OK] {row['indexname']}")
            print(f"    {row['indexdef']}")
            
        # Check for our performance indexes specifically
        our_indexes = [
            'idx_employee_department_status',
            'idx_employee_manager_active', 
            'idx_employee_email_active',
            'idx_employee_id_active',
            'idx_employee_search_names',
            'idx_leave_employee_date',
            'idx_attendance_employee_date',
            'idx_punch_employee_date'
        ]
        
        print(f"\n=== CHECKING OUR PERFORMANCE INDEXES ===")
        for idx_name in our_indexes:
            exists = any(row['indexname'] == idx_name for row in result)
            status = "[EXISTS]" if exists else "[MISSING]"
            print(f"{status}: {idx_name}")
            
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(check_indexes())