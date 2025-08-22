#!/usr/bin/env python3
"""Script to process punch records into attendance records"""

import asyncio
import sys
import os
from datetime import date

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.db.database import get_async_session
from src.services.attendance_processing_service import AttendanceProcessingService

async def process_attendance_records():
    """Process attendance records for dates with punch data"""
    
    async for session in get_async_session():
        try:
            service = AttendanceProcessingService(session)
            
            # Process the dates we know have punch data
            dates_to_process = [
                date(2025, 8, 17),
                date(2025, 8, 12)
            ]
            
            for target_date in dates_to_process:
                print(f"\nProcessing attendance for {target_date}...")
                
                # Process all employees for this date
                processed_records = await service._process_all_employees_for_date_internal(target_date)
                
                print(f"Processed {len(processed_records)} attendance records for {target_date}")
                for record in processed_records:
                    print(f"  - Employee {record.employee_id}: {record.attendance_status} ({record.total_hours_worked}h)")
            
            print("\nAttendance processing completed!")
            
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(process_attendance_records())