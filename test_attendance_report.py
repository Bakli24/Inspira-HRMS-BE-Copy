#!/usr/bin/env python3
"""Test script to verify attendance report works with the correct month"""

import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from src.db.database import get_async_session
from src.services.attendance_report_service import AttendanceReportService

async def test_attendance_report():
    """Test attendance report service directly"""
    
    async for session in get_async_session():
        try:
            service = AttendanceReportService(session, read_db=session)
            
            # Test with month=7 (should include our data: July 21 to Aug 20)
            print("Testing attendance report for month=7 (July 21 to Aug 20)...")
            
            report_data = await service.get_attendance_report(
                month=7,  # This should now correctly cover July 21 to Aug 20, 2025
                year=2025,
                search="IEIPL2708",
                page=1,
                limit=50
            )
            
            print(f"Found {len(report_data['employees'])} employees")
            
            for emp in report_data['employees']:
                print(f"\nEmployee: {emp['empName']} ({emp['empCode']})")
                print(f"  Department: {emp['department']}")
                print(f"  Total Present Days: {emp['totalPresentDays']}")
                print(f"  Total Absent Days: {emp['totalAbsentDays']}")
                print(f"  Total Payable Days: {emp['totalPayableDays']}")
                print(f"  Attendance Data: {emp['attendance_data']}")
            
            print(f"\nPeriod: {report_data['period']['start_date']} to {report_data['period']['end_date']}")
            
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_attendance_report())