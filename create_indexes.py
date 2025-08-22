"""Script to create performance indexes directly"""

import asyncio
import asyncpg
from src.core.config import get_settings

settings = get_settings()

async def create_indexes():
    """Create performance indexes on the database"""
    
    # Parse database URL to get connection parameters
    db_url = settings.database_url
    
    # Connect to database
    conn = await asyncpg.connect(db_url)
    
    try:
        indexes = [
            # Employee table indexes
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_employee_department_status 
               ON employees(department_id, status) 
               WHERE is_active = true""",
            
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_employee_manager_active 
               ON employees(manager_l1_id) 
               WHERE is_active = true""",
            
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_employee_email_active 
               ON employees(email) 
               WHERE is_active = true""",
            
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_employee_id_active 
               ON employees(employee_id) 
               WHERE is_active = true""",
            
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_employee_search_names 
               ON employees(first_name, last_name) 
               WHERE is_active = true""",
            
            # Leave application indexes
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_leave_employee_date 
               ON leave_applications(employee_id, start_date, end_date)""",
            
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_leave_status_date 
               ON leave_applications(status, start_date)""",
            
            # Attendance table indexes
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_attendance_employee_date 
               ON attendance_records(employee_id, attendance_date)""",
            
            # Punch records indexes
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_punch_employee_date 
               ON punch_records(employee_id, date)""",
            
            # Workflow instance indexes
            """CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_workflow_requester_status 
               ON workflow_instances(requester_id, current_status)""",
        ]
        
        for i, index_sql in enumerate(indexes, 1):
            try:
                print(f"Creating index {i}/{len(indexes)}...")
                await conn.execute(index_sql)
                print(f"[OK] Index {i} created successfully")
            except Exception as e:
                print(f"[ERROR] Error creating index {i}: {e}")
                
    finally:
        await conn.close()

if __name__ == "__main__":
    asyncio.run(create_indexes())