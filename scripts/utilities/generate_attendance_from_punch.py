#!/usr/bin/env python3
"""
Script to generate attendance records from existing punch data
This addresses the issue where HR attendance reports show no data
"""

import sys
import asyncio
from datetime import date, datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.database import AsyncSessionLocal
from src.services.attendance_processing_service import AttendanceProcessingService
from src.models.punch import PunchRecord
from src.models.employee import Employee
from sqlalchemy import select

async def generate_attendance_records():
    """Generate attendance records from punch data for the past month"""
    
    # Date range - let's process from August 1 to August 8, 2025
    start_date = date(2025, 8, 1)
    end_date = date(2025, 8, 8)
    
    print(f"🚀 Generating attendance records from {start_date} to {end_date}")
    
    async with AsyncSessionLocal() as session:
        try:
            # Get all employees with punch records in this period
            employees_query = select(Employee.id, Employee.employee_id, Employee.first_name, Employee.last_name).where(
                Employee.is_active == True
            )
            employees_result = await session.execute(employees_query)
            employees = employees_result.all()
            
            print(f"📊 Found {len(employees)} active employees")
            
            # Process each date
            current_date = start_date
            total_processed = 0
            
            while current_date <= end_date:
                print(f"\n📅 Processing date: {current_date}")
                
                # Check if there are punch records for this date
                punch_query = select(PunchRecord).where(PunchRecord.date == current_date)
                punch_result = await session.execute(punch_query)
                punch_records = punch_result.scalars().all()
                
                print(f"   Found {len(punch_records)} punch records for {current_date}")
                
                if punch_records:
                    # Process attendance for this date
                    try:
                        processed_records = await AttendanceProcessingService.process_all_employees_for_date(
                            current_date, session
                        )
                        print(f"   ✅ Generated {len(processed_records)} attendance records")
                        total_processed += len(processed_records)
                        
                        # Show some details
                        for record in processed_records[:3]:  # Show first 3
                            employee = await session.get(Employee, record.employee_id)
                            if employee:
                                print(f"      - {employee.employee_id}: {record.attendance_status}")
                        
                        if len(processed_records) > 3:
                            print(f"      ... and {len(processed_records) - 3} more")
                            
                    except Exception as e:
                        print(f"   ❌ Error processing {current_date}: {e}")
                
                current_date += timedelta(days=1)
            
            print(f"\n🎉 Successfully processed {total_processed} total attendance records!")
            
            # Verify the results
            from src.models.punch import AttendanceRecord
            count_query = select(AttendanceRecord).where(
                AttendanceRecord.attendance_date >= start_date,
                AttendanceRecord.attendance_date <= end_date
            )
            count_result = await session.execute(count_query)
            final_count = len(count_result.scalars().all())
            
            print(f"📊 Final verification: {final_count} attendance records in database for the period")
            
            await session.commit()
            
        except Exception as e:
            print(f"❌ Error: {e}")
            await session.rollback()
            return False
        finally:
            pass  # Session is automatically closed by async context manager
    
    return True

if __name__ == "__main__":
    print("🔧 Attendance Record Generator")
    print("=" * 50)
    
    try:
        result = asyncio.run(generate_attendance_records())
        if result:
            print("\n✅ Attendance generation completed successfully!")
            print("💡 You can now access the HR attendance report API")
        else:
            print("\n❌ Attendance generation failed!")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n🛑 Process interrupted by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n💥 Unexpected error: {e}")
        sys.exit(1)