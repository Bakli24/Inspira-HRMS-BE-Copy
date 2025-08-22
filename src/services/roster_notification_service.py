"""Roster notification service for employee shift notifications"""

from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List
from uuid import UUID, uuid4

from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.roster import RosterEntry, RosterSubmission
from src.models.shift import Shift
from src.services.notification_service import NotificationService, NotificationCategory, NotificationType, NotificationPriority
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class RosterNotificationService(BaseService[RosterEntry]):
    """Service for roster-related notifications to employees"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, RosterEntry)
        # Use the same async session for NotificationService
        self.notification_service = NotificationService(db)

    async def send_roster_submission_notifications(
        self, 
        submission: RosterSubmission,
        submitted_by_name: str
    ) -> List[str]:
        """
        Send notifications to all employees affected by roster submission
        
        Returns list of notification IDs sent
        """
        # Validate inputs
        if submission:
            validate.validate_uuid(submission.id, "Submission ID")
        validate.validate_required_field(submitted_by_name, "Submitted By Name")
        print("📧 ===== ROSTER NOTIFICATION SERVICE DEBUG =====")
        print(f"📧 Method: send_roster_submission_notifications")
        print(f"📧 Submission ID: {submission.id}")
        print(f"📧 Submission Title: {submission.title}")
        print(f"📧 Submitted By: {submitted_by_name}")
        print(f"📧 Start Date: {submission.roster_start_date}")
        print(f"📧 End Date: {submission.roster_end_date}")
        
        notification_ids = []
        
        try:
            print("📧 Step A: Getting affected employees...")
            # Get all employees affected by this roster submission
            affected_employees = await self._get_affected_employees(submission.id)
            print(f"📧 Step A: Found {len(affected_employees)} affected employees:")
            for i, (emp_id, emp_name) in enumerate(affected_employees):
                print(f"📧   {i+1}. {emp_name} (ID: {emp_id})")
            
            if not affected_employees:
                print("📧 ⚠️ WARNING: No affected employees found - no notifications will be sent!")
                return notification_ids
            
            # Get submission date range for notification message
            start_date = submission.roster_start_date.strftime('%B %d, %Y')
            end_date = submission.roster_end_date.strftime('%B %d, %Y')
            print(f"📧 Date range: {start_date} to {end_date}")
            
            print("📧 Step B: Using async notification service...")
            
            for i, (employee_id, employee_name) in enumerate(affected_employees):
                print(f"📧 Step C.{i+1}: Processing employee {employee_name}...")
                try:
                    # Create personalized notification message
                    title = f"Your shift schedule has been updated"
                    message = f"Your shift schedule has been mapped from {start_date} to {end_date} by {submitted_by_name}. Please check your roster for the updated assignments."
                    
                    print(f"📧   Title: {title}")
                    print(f"📧   Message: {message[:100]}...")
                    print(f"📧   Employee ID: {employee_id}")
                    print(f"📧   Employee Name: {employee_name}")
                    
                    # Create notification
                    print(f"📧   Creating notification...")
                    notification = await self.notification_service.create_notification(
                            recipient_id=employee_id,
                            notification_type=NotificationType.READ,
                            category=NotificationCategory.ROSTER_UPDATE,
                            title=title,
                            message=message,
                            priority=NotificationPriority.NORMAL,
                            action_text="View Roster",
                            action_url="/employee/roster",
                            reference_type="roster_submission",
                            reference_id=submission.id,
                            notification_metadata={
                                "submission_id": str(submission.id),
                                "submission_title": submission.title,
                                "roster_start_date": start_date,
                                "roster_end_date": end_date,
                                "submitted_by": submitted_by_name,
                                "notification_type": "ROSTER_SUBMISSION"
                            },
                            tags=["roster", "shift_mapping", "schedule_update"]
                        )
                        
                    notification_id = str(notification.id)
                    notification_ids.append(notification_id)
                    print(f"📧   ✅ Notification created with ID: {notification_id}")
                    
                except Exception as e:
                    print(f"📧   ❌ Failed to send notification to employee {employee_id}: {str(e)}")
                    print(f"📧   ❌ Error type: {type(e).__name__}")
                    import traceback
                    print(f"📧   ❌ Traceback:")
                    traceback.print_exc()
                    continue
            
            print(f"📧 Final result: {len(notification_ids)} notifications sent successfully")
                    
        except Exception as e:
            print(f"📧 ❌ CRITICAL ERROR in send_roster_submission_notifications: {str(e)}")
            print(f"📧 ❌ Error type: {type(e).__name__}")
            import traceback
            print(f"📧 ❌ Full traceback:")
            traceback.print_exc()
            
        print("📧 ===== ROSTER NOTIFICATION SERVICE DEBUG END =====")
        return notification_ids

    async def send_roster_update_notifications(
        self,
        submission: RosterSubmission,
        updated_by_name: str,
        affected_employee_changes: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Send notifications to employees affected by roster updates/changes
        
        Args:
            submission: The roster submission being updated
            updated_by_name: Name of the person who made the updates
            affected_employee_changes: List of employee changes with old/new shift details
            
        Returns list of notification IDs sent
        """
        # Validate inputs
        if submission:
            validate.validate_uuid(submission.id, "Submission ID")
        validate.validate_required_field(updated_by_name, "Updated By Name")
        
        print("📧 ===== ROSTER UPDATE NOTIFICATION SERVICE DEBUG =====")
        print(f"📧 Method: send_roster_update_notifications")
        print(f"📧 Submission ID: {submission.id}")
        print(f"📧 Updated By: {updated_by_name}")
        print(f"📧 Number of changes: {len(affected_employee_changes)}")
        
        notification_ids = []
        
        try:
            # Group changes by employee
            employee_changes = {}
            for change in affected_employee_changes:
                emp_id = change.get("employee_id")
                if emp_id not in employee_changes:
                    employee_changes[emp_id] = {
                        "employee_name": change.get("employee_name", "Employee"),
                        "changes": []
                    }
                employee_changes[emp_id]["changes"].append(change)
            
            print(f"📧 Processing notifications for {len(employee_changes)} employees...")
            
            # Send notification to each affected employee
            for employee_id, emp_data in employee_changes.items():
                try:
                    employee_name = emp_data["employee_name"]
                    changes = emp_data["changes"]
                    
                    print(f"📧 Creating notification for {employee_name} ({len(changes)} changes)...")
                    
                    # Create detailed message about changes
                    if len(changes) == 1:
                        change = changes[0]
                        change_date = change.get("roster_date", "")
                        old_shift = change.get("old_shift_code", "None")
                        new_shift = change.get("new_shift_code", "None")
                        
                        title = f"Your shift has been updated for {change_date}"
                        message = f"Your shift assignment has been changed from {old_shift} to {new_shift} for {change_date}. "
                    else:
                        title = f"Your shifts have been updated ({len(changes)} changes)"
                        # Create a summary of changes
                        dates = [c.get("roster_date", "") for c in changes[:3]]  # Show first 3 dates
                        dates_str = ", ".join(dates)
                        if len(changes) > 3:
                            dates_str += f" and {len(changes) - 3} more dates"
                        message = f"Your shift assignments have been updated for {dates_str}. "
                    
                    # Add submitter info
                    message += f"Updated by {updated_by_name}. Please check your roster for the latest assignments."
                    
                    # Create notification
                    notification = await self.notification_service.create_notification(
                            recipient_id=UUID(employee_id),
                            notification_type=NotificationType.READ,
                            category=NotificationCategory.ROSTER_UPDATE,
                            title=title,
                            message=message,
                            priority=NotificationPriority.HIGH,  # Updates are high priority
                            action_text="View Updated Roster",
                            action_url="/employee/roster",
                            reference_type="roster_update",
                            reference_id=submission.id,
                            notification_metadata={
                                "submission_id": str(submission.id),
                                "submission_title": submission.title,
                                "updated_by": updated_by_name,
                                "total_changes": len(changes),
                                "changes": changes,
                                "notification_type": "ROSTER_UPDATE"
                            },
                            tags=["roster", "update", "schedule_change"]
                        )
                        
                    notification_ids.append(str(notification.id))
                    print(f"📧 ✅ Notification created for {employee_name}: {notification.id}")
                    
                except Exception as e:
                    print(f"📧 ❌ Failed to send update notification to employee {employee_id}: {str(e)}")
                    continue
            
            print(f"📧 Final result: {len(notification_ids)} notifications sent successfully")
                    
        except Exception as e:
            print(f"📧 ❌ Failed to send roster update notifications: {str(e)}")
            
        print("📧 ===== ROSTER UPDATE NOTIFICATION SERVICE DEBUG END =====")
        return notification_ids

    async def send_roster_override_notifications(
        self,
        submission: RosterSubmission,
        submitted_by_name: str,
        override_reason: str,
        affected_employee_changes: List[Dict[str, Any]]
    ) -> List[str]:
        """
        Send notifications to employees affected by roster override
        
        Args:
            submission: The new roster submission
            submitted_by_name: Name of the person who submitted the override
            override_reason: Reason provided for the override
            affected_employee_changes: List of employee changes with old/new shift details
            
        Returns list of notification IDs sent
        """
        # Validate inputs
        if submission:
            validate.validate_uuid(submission.id, "Submission ID")
        validate.validate_required_field(submitted_by_name, "Submitted By Name")
        validate.validate_required_field(override_reason, "Override Reason")
        notification_ids = []
        
        try:
            # Group changes by employee
            employee_changes = {}
            for change in affected_employee_changes:
                emp_id = change.get("employee_id")
                if emp_id not in employee_changes:
                    employee_changes[emp_id] = {
                        "employee_name": change.get("employee_name", "Employee"),
                        "changes": []
                    }
                employee_changes[emp_id]["changes"].append(change)
            
            # Send notification to each affected employee
            for employee_id, emp_data in employee_changes.items():
                try:
                    employee_name = emp_data["employee_name"]
                    changes = emp_data["changes"]
                    
                    # Create detailed message about changes
                    if len(changes) == 1:
                        change = changes[0]
                        change_date = change.get("roster_date", "")
                        old_shift = change.get("old_shift_code", "None")
                        new_shift = change.get("new_shift_code", "None")
                        
                        title = f"Your shift has been updated for {change_date}"
                        message = f"Your shift assignment has been changed from {old_shift} to {new_shift} for {change_date}. "
                    else:
                        title = f"Your shifts have been updated ({len(changes)} changes)"
                        message = f"{len(changes)} of your shift assignments have been updated. "
                    
                    # Add reason and submitter info
                    message += f"This change was made by {submitted_by_name}. "
                    if override_reason:
                        message += f"Reason: {override_reason}"
                    
                    # Create notification
                    notification = await self.notification_service.create_notification(
                            recipient_id=UUID(employee_id),
                            notification_type=NotificationType.READ,
                            category=NotificationCategory.ROSTER_UPDATE,
                            title=title,
                            message=message,
                            priority=NotificationPriority.HIGH,  # Override notifications are high priority
                            action_text="View Updated Roster",
                            action_url="/employee/roster",
                            reference_type="roster_override",
                            reference_id=submission.id,
                            notification_metadata={
                                "submission_id": str(submission.id),
                                "submission_title": submission.title,
                                "override_reason": override_reason,
                                "submitted_by": submitted_by_name,
                                "total_changes": len(changes),
                                "changes": changes,
                                "notification_type": "ROSTER_OVERRIDE"
                            },
                            tags=["roster", "override", "urgent_update", "schedule_change"]
                        )
                        
                    notification_ids.append(str(notification.id))
                    
                except Exception as e:
                    print(f"Failed to send override notification to employee {employee_id}: {str(e)}")
                    continue
                    
        except Exception as e:
            print(f"Failed to send roster override notifications: {str(e)}")
            
        return notification_ids

    async def _get_affected_employees(self, submission_id: UUID) -> List[tuple[UUID, str]]:
        """Get all employees affected by a roster submission"""
        # Validate inputs
        submission_id = validate.validate_uuid(submission_id, "Submission ID")
        print(f"🔍 _get_affected_employees called with submission_id: {submission_id}")
        
        try:
            # Query to get unique employees from roster entries
            print(f"🔍 Building query to find employees for submission {submission_id}...")
            query = (
                select(Employee.id, Employee.first_name, Employee.last_name)
                .join(RosterEntry, RosterEntry.employee_id == Employee.id)
                .where(RosterEntry.roster_submission_id == submission_id)
                .distinct()
            )
            
            print(f"🔍 Query built: {query}")
            print(f"🔍 Executing query...")
            result = await self.db.execute(query)
            employees = result.fetchall()
            print(f"🔍 Query executed, raw result count: {len(employees)}")
            
            if not employees:
                print(f"🔍 ⚠️ No employees found in roster_entries for submission_id: {submission_id}")
                # Let's debug: check if roster entries exist at all
                print(f"🔍 Debug: Checking if any roster entries exist for this submission...")
                count_query = select(func.count()).select_from(RosterEntry).where(RosterEntry.roster_submission_id == submission_id)
                count_result = await self.db.execute(count_query)
                entry_count = count_result.scalar()
                print(f"🔍 Debug: Found {entry_count} roster entries for submission {submission_id}")
                
                if entry_count > 0:
                    print(f"🔍 Debug: Entries exist but no employees found - checking employee join...")
                    # Check roster entries without employee join
                    raw_query = select(RosterEntry.employee_id).where(RosterEntry.roster_submission_id == submission_id).distinct()
                    raw_result = await self.db.execute(raw_query)
                    employee_ids = raw_result.fetchall()
                    print(f"🔍 Debug: Found {len(employee_ids)} unique employee IDs in roster entries:")
                    for emp_id in employee_ids[:5]:  # Show first 5
                        print(f"🔍   Employee ID: {emp_id[0]}")
            
            # Return list of (employee_id, full_name) tuples
            result_list = [
                (emp.id, f"{emp.first_name} {emp.last_name}".strip())
                for emp in employees
            ]
            
            print(f"🔍 Final result: {len(result_list)} employees will receive notifications")
            return result_list
            
        except Exception as e:
            print(f"🔍 ❌ Failed to get affected employees: {str(e)}")
            print(f"🔍 ❌ Error type: {type(e).__name__}")
            import traceback
            print(f"🔍 ❌ Traceback:")
            traceback.print_exc()
            return []

    async def get_employee_shift_details(
        self, 
        employee_id: UUID, 
        start_date: date, 
        end_date: date
    ) -> List[Dict[str, Any]]:
        """Get shift details for an employee within date range"""
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        start_date, end_date = validate.validate_date_range(start_date, end_date)
        try:
            # Query roster entries with shift information
            query = (
                select(RosterEntry, Shift)
                .outerjoin(Shift, RosterEntry.shift_id == Shift.id)
                .where(
                    and_(
                        RosterEntry.employee_id == employee_id,
                        RosterEntry.roster_date >= start_date,
                        RosterEntry.roster_date <= end_date
                    )
                )
                .order_by(RosterEntry.roster_date)
            )
            
            result = await self.db.execute(query)
            entries = result.fetchall()
            
            shift_details = []
            for roster_entry, shift in entries:
                shift_details.append({
                    "date": roster_entry.roster_date.isoformat(),
                    "shift_code": shift.shift_code if shift else "WO",
                    "shift_name": shift.shift_name if shift else "Week Off",
                    "start_time": shift.start_time.strftime("%H:%M") if shift and shift.start_time else None,
                    "end_time": shift.end_time.strftime("%H:%M") if shift and shift.end_time else None,
                })
            
            return shift_details
            
        except Exception as e:
            print(f"Failed to get employee shift details: {str(e)}")
            return []

    async def create_shift_reminder_notifications(self, reminder_date: date = None) -> List[str]:
        """
        Create reminder notifications for employees about their upcoming shifts
        
        Args:
            reminder_date: Date to send reminders for (default: tomorrow)
            
        Returns list of notification IDs sent
        """
        # Validate inputs
        if reminder_date:
            # Basic date validation - just check it's not too far in the past/future
            today = date.today()
            if reminder_date < today - timedelta(days=7) or reminder_date > today + timedelta(days=365):
                raise ValueError("Reminder date must be within reasonable range")
        if reminder_date is None:
            reminder_date = date.today() + timedelta(days=1)
            
        notification_ids = []
        
        try:
            # Get all roster entries for the reminder date
            query = (
                select(RosterEntry, Employee, Shift)
                .join(Employee, RosterEntry.employee_id == Employee.id)
                .outerjoin(Shift, RosterEntry.shift_id == Shift.id)
                .where(RosterEntry.roster_date == reminder_date)
            )
            
            result = await self.db.execute(query)
            entries = result.fetchall()
            
            for roster_entry, employee, shift in entries:
                try:
                    employee_name = f"{employee.first_name} {employee.last_name}".strip()
                    
                    if shift and shift.shift_code != "WO":
                        # Work day reminder
                        title = f"Shift Reminder for {reminder_date.strftime('%B %d, %Y')}"
                        message = f"You have {shift.shift_name} shift tomorrow ({shift.start_time.strftime('%H:%M')} - {shift.end_time.strftime('%H:%M')}). Please be on time!"
                        
                        notification = await self.notification_service.create_notification(
                                recipient_id=employee.id,
                                notification_type=NotificationType.READ,
                                category=NotificationCategory.SHIFT_REMINDER,
                                title=title,
                                message=message,
                                priority=NotificationPriority.NORMAL,
                                action_text="View Roster",
                                action_url="/employee/roster",
                                expires_at=datetime.combine(reminder_date, datetime.min.time()) + timedelta(hours=23, minutes=59),
                                notification_metadata={
                                    "reminder_date": reminder_date.isoformat(),
                                    "shift_code": shift.shift_code,
                                    "shift_name": shift.shift_name,
                                    "start_time": shift.start_time.strftime("%H:%M"),
                                    "end_time": shift.end_time.strftime("%H:%M"),
                                    "notification_type": "SHIFT_REMINDER"
                                },
                                tags=["reminder", "shift", "tomorrow"]
                            )
                            
                        notification_ids.append(str(notification.id))
                        
                except Exception as e:
                    print(f"Failed to send shift reminder to employee {employee.id}: {str(e)}")
                    continue
                    
        except Exception as e:
            print(f"Failed to create shift reminder notifications: {str(e)}")
            
        return notification_ids