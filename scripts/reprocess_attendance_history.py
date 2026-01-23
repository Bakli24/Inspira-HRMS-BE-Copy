import asyncio
import sys
import os
from datetime import date, timedelta

# Add the project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.services.attendance_processing_service import AttendanceProcessingService

async def reprocess_history(start_date: date, end_date: date):
    print(f"🔄 Reprocessing attendance history from {start_date} to {end_date}...")
    
    async with AsyncSessionLocal() as session:
        # Get all active employees
        emp_result = await session.execute(select(Employee).where(Employee.is_active == True))
        employees = emp_result.scalars().all()
        
        processing_service = AttendanceProcessingService(session)
        
        total_days = (end_date - start_date).days + 1
        current_step = 0
        
        for emp in employees:
            current_date = start_date
            while current_date <= end_date:
                try:
                    # process_daily_attendance updates existing records or creates new ones
                    await processing_service.process_daily_attendance(emp.id, current_date)
                    current_step += 1
                    if current_step % 100 == 0:
                        print(f"✅ Processed {current_step} records...")
                except Exception as e:
                    print(f"❌ Error for {emp.employee_id} on {current_date}: {e}")
                
                current_date += timedelta(days=1)
                
        await session.commit()
        print(f"\n✨ SUMMARY")
        print(f"-----------------------------------")
        print(f"Processed Employees: {len(employees)}")
        print(f"Reprocessed Date Range: {start_date} to {end_date}")
        print(f"Total Records Updated: {current_step}")
        print(f"-----------------------------------")
        print("✅ Attendance history reprocessed successfully!")

if __name__ == "__main__":
    import argparse
    from datetime import datetime
    
    parser = argparse.ArgumentParser(description="Reprocess Attendance History")
    parser.add_argument("--start", type=str, required=True, help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end", type=str, required=True, help="End date (YYYY-MM-DD)")
    
    args = parser.parse_args()
    
    try:
        s_date = datetime.strptime(args.start, "%Y-%m-%d").date()
        e_date = datetime.strptime(args.end, "%Y-%m-%d").date()
        
        asyncio.run(reprocess_history(s_date, e_date))
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
