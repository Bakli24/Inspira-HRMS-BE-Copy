#!/usr/bin/env python3
"""
Test script to verify WO (Week Off) comp-off creation works
"""

import asyncio
from datetime import datetime, date
from uuid import UUID
from sqlalchemy import select, and_, desc
from src.db.database import AsyncSessionLocal
from src.models.employee import Employee
from src.models.approval import ApprovalRequest, ApprovalStatus
from src.models.roster import RosterEntry
from src.services.compoff_service import auto_generate_compoff

async def test_wo_compoff():
    """Test comp-off creation for WO shift"""
    
    async with AsyncSessionLocal() as session:
        try:
            print("🔍 Testing WO (Week Off) Comp-off Creation")
            print("=" * 50)
            
            # Get employee IEIPL2708
            employee_result = await session.execute(
                select(Employee).where(Employee.employee_id == 'IEIPL2708')
            )
            employee = employee_result.scalar_one_or_none()
            
            if not employee:
                print("❌ Employee IEIPL2708 not found")
                return
                
            print(f"👤 Employee: {employee.first_name} {employee.last_name} ({employee.employee_id})")
            
            # Check the roster entry for 2025-08-08 
            roster_result = await session.execute(
                select(RosterEntry)
                .where(
                    and_(
                        RosterEntry.employee_id == employee.id,
                        RosterEntry.roster_date == date(2025, 8, 8)
                    )
                )
                .order_by(desc(RosterEntry.created_at))
                .limit(1)
            )
            roster_entry = roster_result.scalar_one_or_none()
            
            if roster_entry:
                print(f"📅 Roster Entry for 2025-08-08:")
                print(f"   Shift Code: {roster_entry.shift_code}")
                print(f"   Is Week Off: {roster_entry.is_week_off}")
                print(f"   Day of Week: {date(2025, 8, 8).weekday()} (0=Mon, 6=Sun)")
                
                is_weekend = date(2025, 8, 8).weekday() >= 5  # Saturday or Sunday
                is_roster_week_off = roster_entry.is_week_off
                is_wo_shift = roster_entry.shift_code == 'WO'
                should_create_compoff = is_weekend or is_roster_week_off or is_wo_shift
                
                print(f"   Is Weekend: {is_weekend}")
                print(f"   Is Roster Week Off: {is_roster_week_off}")
                print(f"   Is WO Shift: {is_wo_shift}")
                print(f"   Should Create Comp-off: {should_create_compoff}")
                
            else:
                print("❌ No roster entry found for 2025-08-08")
                return
            
            # Test comp-off creation with your actual punch times
            punch_in = datetime(2025, 8, 8, 3, 30)  # Your punch-in time in UTC
            punch_out = datetime(2025, 8, 8, 12, 46)  # Your punch-out time in UTC
            hours_worked = (punch_out - punch_in).total_seconds() / 3600
            
            print(f"\n⏰ Punch Times:")
            print(f"   Punch In: {punch_in}")
            print(f"   Punch Out: {punch_out}")
            print(f"   Hours Worked: {hours_worked:.2f}")
            
            # Check if approval request already exists for this employee and date
            existing_request_result = await session.execute(
                select(ApprovalRequest)
                .where(
                    and_(
                        ApprovalRequest.requester_id == employee.id,
                        ApprovalRequest.entity_type == "compoff",
                        ApprovalRequest.request_data.contains(f'"work_date": "{punch_in.date().isoformat()}"')
                    )
                )
                .order_by(desc(ApprovalRequest.created_at))
                .limit(1)
            )
            existing_request = existing_request_result.scalar_one_or_none()
            
            if existing_request:
                print(f"\n📋 Existing approval request found:")
                print(f"   ID: {existing_request.id}")
                print(f"   Status: {existing_request.status}")
                print(f"   Created: {existing_request.created_at}")
                
                import json
                request_data = json.loads(existing_request.request_data)
                print(f"   Credit: {request_data.get('credit')} day(s)")
                print(f"   Work Date: {request_data.get('work_date')}")
                
            else:
                print(f"\n🎯 No existing request found. Creating comp-off approval request...")
                
                # Create comp-off approval request
                result = await auto_generate_compoff(
                    session=session,
                    person_id=employee.id,
                    punch_in=punch_in,
                    punch_out=punch_out
                )
                
                if result:
                    print(f"✅ Comp-off approval request created successfully")
                    print(f"   Workflow: {result.name} ({result.approval_type})")
                    
                    # Check if approval request was created
                    new_request_result = await session.execute(
                        select(ApprovalRequest)
                        .where(
                            and_(
                                ApprovalRequest.requester_id == employee.id,
                                ApprovalRequest.entity_type == "compoff",
                                ApprovalRequest.status == ApprovalStatus.PENDING
                            )
                        )
                        .order_by(desc(ApprovalRequest.created_at))
                        .limit(1)
                    )
                    new_request = new_request_result.scalar_one_or_none()
                    
                    if new_request:
                        print(f"📋 New approval request created: ID {new_request.id}")
                        
                        import json
                        request_data = json.loads(new_request.request_data)
                        print(f"   Credit: {request_data.get('credit')} day(s)")
                        print(f"   Hours Worked: {request_data.get('hours_worked')}")
                        print(f"   Work Date: {request_data.get('work_date')}")
                    
                else:
                    print(f"❌ Failed to create comp-off approval request")
            
            print(f"\n🎉 WO comp-off test completed!")
            
        except Exception as e:
            print(f"❌ Test failed: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_wo_compoff())