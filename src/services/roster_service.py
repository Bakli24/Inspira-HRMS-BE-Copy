from datetime import date, datetime, timedelta, timezone
from typing import Any, TYPE_CHECKING
from uuid import UUID

from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, aliased

if TYPE_CHECKING:
    from src.models.employee import Employee
else:
    from src.models.employee import Employee
from src.models.location import Location
from src.models.leave import Holiday, HolidayCategory, HolidayType
from src.models.roster import RosterEntry, RosterProcessingLog, RosterStatus, RosterSubmission
from src.models.shift import Shift
from src.schemas.roster_schemas import (
    RosterConflictCheckRequest,
    RosterConflictCheckResponse,
    RosterConflictEntry,
    RosterEntryListQuery,
    RosterMappingRequestEnhanced,
    RosterSubmissionCreate,
    RosterSubmissionListQuery,
    RosterSubmissionUpdate,
    RosterUpdateRequest,
    RosterUpdateResponse,
    RosterUpdateResult,
)
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class RosterService(BaseService[RosterSubmission]):
    """Service layer for roster management operations"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, RosterSubmission)
        self.db = db

    # Roster Submission Management
    async def create_roster_submission(
        self, submission_data: RosterSubmissionCreate, submitted_by_id: UUID
    ) -> RosterSubmission:
        """Create a new roster submission"""
        submission = RosterSubmission(
            title=submission_data.title,
            description=submission_data.description,
            roster_start_date=submission_data.roster_start_date,
            roster_end_date=submission_data.roster_end_date,
            original_filename=submission_data.original_filename,
            file_size=submission_data.file_size,
            total_rows=submission_data.total_rows,
            total_employees=submission_data.total_employees,
            week_off_config=submission_data.week_off_config,
            submitted_by_id=submitted_by_id,
            status=RosterStatus.DRAFT,
        )

        self.db.add(submission)
        await self.db.commit()
        await self.db.refresh(submission)

        # Log the creation
        await self._log_processing_step(
            submission.id,
            "creation",
            f"Roster submission '{submission.title}' created",
            "INFO",
        )

        return submission

    async def get_roster_submission(self, submission_id: UUID) -> RosterSubmission | None:
        """Get roster submission by ID with relationships"""
        result = await self.db.execute(
            select(RosterSubmission)
            .options(
                selectinload(RosterSubmission.submitted_by),
                selectinload(RosterSubmission.processed_by),
            )
            .where(RosterSubmission.id == submission_id)
        )
        return result.scalar_one_or_none()

    async def get_roster_submissions(
        self,
        query_params: RosterSubmissionListQuery,
        current_user_id: UUID | None = None,
        is_hr_or_admin: bool = False,
    ) -> tuple[list[RosterSubmission], int]:
        """Get roster submissions with filtering and access control"""

        # Base query with relationships
        base_query = select(RosterSubmission).options(
            selectinload(RosterSubmission.submitted_by),
            selectinload(RosterSubmission.processed_by),
        )

        # Apply filters
        conditions = [RosterSubmission.is_active == True]

        # Access control: non-HR users can only see their own submissions or delegated ones
        if not is_hr_or_admin and current_user_id:
            from src.models.delegation import Delegation
            from src.core.enums import ModuleEnum
            current_time = datetime.utcnow()
            
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == current_user_id,
                    Delegation.module == ModuleEnum.SHIFT,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
            
            conditions.append(
                or_(
                    RosterSubmission.submitted_by_id == current_user_id,
                    RosterSubmission.submitted_by_id.in_(delegator_subquery)
                )
            )

        if query_params.status:
            conditions.append(RosterSubmission.status == query_params.status)

        if query_params.submitted_by_id:
            conditions.append(
                RosterSubmission.submitted_by_id == UUID(query_params.submitted_by_id)
            )

        if query_params.start_date:
            conditions.append(RosterSubmission.roster_start_date >= query_params.start_date)

        if query_params.end_date:
            conditions.append(RosterSubmission.roster_end_date <= query_params.end_date)

        if query_params.year:
            conditions.append(
                extract("year", RosterSubmission.roster_start_date) == query_params.year
            )

        if query_params.month:
            conditions.append(
                extract("month", RosterSubmission.roster_start_date) == query_params.month
            )

        # Apply conditions
        query = base_query.where(and_(*conditions))

        # Get total count
        count_query = select(func.count(RosterSubmission.id)).where(and_(*conditions))
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # Get paginated results, ordered by most recent first
        query = (
            query.order_by(RosterSubmission.submitted_at.desc())
            .offset(query_params.skip)
            .limit(query_params.limit)
        )
        result = await self.db.execute(query)
        submissions = result.scalars().all()

        return list(submissions), total

    async def update_roster_submission(
        self,
        submission_id: UUID,
        update_data: RosterSubmissionUpdate,
        updated_by_id: UUID,
    ) -> RosterSubmission | None:
        """Update roster submission"""
        submission = await self.get_roster_submission(submission_id)
        if not submission:
            return None

        # Update fields
        update_dict = update_data.dict(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(submission, field, value)

        await self.db.commit()
        await self.db.refresh(submission)

        # Log the update
        await self._log_processing_step(
            submission.id,
            "update",
            f"Roster submission updated by {updated_by_id}",
            "INFO",
            {"updated_fields": list(update_dict.keys())},
        )

        return submission

    async def delete_roster_submission(self, submission_id: UUID) -> bool:
        """Soft delete roster submission"""
        submission = await self.get_roster_submission(submission_id)
        if not submission:
            return False

        submission.is_active = False
        await self.db.commit()

        # Log the deletion
        await self._log_processing_step(
            submission.id, "deletion", "Roster submission soft deleted", "INFO"
        )

        return True

    # Roster Processing
    async def process_roster_submission(
        self, request_data: RosterMappingRequestEnhanced, submitted_by_id: UUID, current_user: "Employee" = None
    ) -> RosterSubmission:
        """Process validated roster data and create submission with entries"""

        # Access Control: Validate manager access to employees in roster data
        if current_user:
            # Extract unique employee IDs from roster data
            employee_ids_in_roster = list(set(
                row.get("EMP_ID", "").strip()
                for row in request_data.roster_data
                if row.get("EMP_ID", "").strip()
            ))

            # Validate access
            is_valid, error_message, invalid_employee_ids = await self._validate_manager_access_to_employees(
                current_user, employee_ids_in_roster
            )

            if not is_valid:
                raise PermissionError(error_message)

        # Create the roster submission
        submission_data = RosterSubmissionCreate(
            title=request_data.title,
            description=request_data.description,
            roster_start_date=request_data.roster_start_date,
            roster_end_date=request_data.roster_end_date,
            original_filename=getattr(request_data, "original_filename", None),
            file_path=getattr(request_data, "file_path", None),
            file_size=getattr(request_data, "file_size", None),
            total_rows=len(request_data.roster_data),
            total_employees=len(
                set(row.get("EMP_ID") for row in request_data.roster_data if row.get("EMP_ID"))
            ),
            week_off_config=request_data.week_off_config,
        )

        submission = await self.create_roster_submission(submission_data, submitted_by_id)

        # Update status to processing
        submission.status = RosterStatus.PROCESSING
        await self.db.commit()

        await self._log_processing_step(
            submission.id,
            "processing_start",
            f"Started processing {len(request_data.roster_data)} roster rows",
            "INFO",
        )

        try:
            # 1. Fetch all active holidays for the roster period
            holidays_query = select(Holiday).where(
                and_(
                    Holiday.holiday_date >= request_data.roster_start_date,
                    Holiday.holiday_date <= request_data.roster_end_date,
                    Holiday.is_active == True,
                )
            )
            holidays_result = await self.db.execute(holidays_query)
            period_holidays = holidays_result.scalars().all()

            # 2. Build holiday lookup
            # national_holidays: {date: type}
            # regional_holidays: {date: {state: type}}
            national_holidays = {}
            regional_holidays = {}

            for h in period_holidays:
                # Skip Optional holidays as requested
                if h.type == HolidayType.OPTIONAL:
                    continue

                # Use category (NH/PH) or name
                h_cat = h.category.value if hasattr(h.category, "value") else str(h.category)
                
                if not h.state or len(h.state) == 0 or "All States" in h.state:
                    national_holidays[h.holiday_date] = h_cat
                else:
                    if h.holiday_date not in regional_holidays:
                        regional_holidays[h.holiday_date] = {}
                    for s in h.state:
                        regional_holidays[h.holiday_date][s] = h_cat

            # Pre-fetch location states for all locations referenced in roster
            location_codes = list(set(
                row.get("Location", "").strip()
                for row in request_data.roster_data
                if row.get("Location", "").strip()
            ))
            location_states_map = {}
            if location_codes:
                loc_states_result = await self.db.execute(
                    select(Location.location_code, Location.state)
                    .where(Location.location_code.in_(location_codes))
                )
                location_states_map = {row[0]: row[1] for row in loc_states_result.all()}

            # 3. Fetch all employees in the roster to get their locations/states
            employee_ids_str = list(set(
                row.get("EMP_ID", "").strip()
                for row in request_data.roster_data
                if row.get("EMP_ID", "").strip()
            ))

            employees_result = await self.db.execute(
                select(Employee)
                .options(
                    selectinload(Employee.base_location),
                    selectinload(Employee.work_location)
                )
                .where(Employee.employee_id.in_(employee_ids_str))
            )
            employees_map = {e.employee_id: e for e in employees_result.scalars().all()}

            # Process each roster row
            successful_entries = 0
            failed_entries = 0

            # Group roster data by employee and date for efficient processing
            entries_to_create = []

            for row_index, row_data in enumerate(request_data.roster_data):
                try:
                    employee_id = row_data.get("EMP_ID")
                    if not employee_id:
                        failed_entries += 1
                        continue

                    # Get employee UUID from employee_id string
                    employee_result = await self.db.execute(
                        select(Employee.id).where(Employee.employee_id == employee_id)
                    )
                    employee_uuid = employee_result.scalar_one_or_none()

                    if not employee_uuid:
                        failed_entries += 1
                        continue

                    # Get location UUID
                    location_code = row_data.get("Location")
                    location_uuid = None
                    if location_code:
                        location_result = await self.db.execute(
                            select(Location.id).where(Location.location_code == location_code)
                        )
                        location_uuid = location_result.scalar_one_or_none()

                    # Process each day column - Fixed mapping issue
                    current_date = request_data.roster_start_date

                    # Calculate how many days since roster start date to map to correct day_X field
                    while current_date <= request_data.roster_end_date:
                        days_from_start = (current_date - request_data.roster_start_date).days + 1
                        day_field = f"day_{days_from_start}"
                        shift_code = row_data.get(day_field, "").strip()

                        # Check for holiday immutability with correct priority (Roster Location > Work > Base)
                        employee_state = location_states_map.get(location_code) if location_code else None
                        
                        if not employee_state:
                            target_emp = employees_map.get(employee_id)
                            if target_emp:
                                # Prioritize work_location (deputed) over base_location (registered)
                                loc = target_emp.work_location or target_emp.base_location
                                if loc:
                                    employee_state = loc.state

                        h_type_for_emp = None
                        if current_date in national_holidays:
                            h_type_for_emp = national_holidays[current_date]
                        elif current_date in regional_holidays and employee_state in regional_holidays[current_date]:
                            h_type_for_emp = regional_holidays[current_date][employee_state]

                        if h_type_for_emp:
                            # Force shift_code = h_type_for_emp (PH/GH/NH) and is_holiday = True
                            shift_code = h_type_for_emp

                        if shift_code:  # Only process non-empty shifts
                            # Get shift UUID
                            shift_uuid = None
                            if shift_code and shift_code not in ["WO", "Holiday", "PH", "GH", "NH", ""]:
                                shift_result = await self.db.execute(
                                    select(Shift.id).where(Shift.code == shift_code)
                                )
                                shift_uuid = shift_result.scalar_one_or_none()

                            # Determine if this is a week-off or holiday based on shift code
                            is_week_off = shift_code == "WO"
                            is_holiday = shift_code in ["Holiday", "PH", "NH", "Public Holiday", "National Holiday"]

                            # DISABLED: Week-off config validation - data stored as-is
                            # Special case: if no explicit shift is assigned but it's a configured week-off day,
                            # only then mark as week-off (this handles empty cells on weekends)
                            # if not shift_code or shift_code.strip() == '':
                            #     is_week_off = self._is_week_off_day(current_date, request_data.week_off_config)
                            # else:

                            # Create roster entry
                            entry_data = {
                                "roster_submission_id": submission.id,
                                "employee_id": employee_uuid,
                                "shift_id": shift_uuid,
                                "location_id": location_uuid,
                                "roster_date": current_date,
                                "shift_code": shift_code,
                                "original_data": row_data,
                                "effective_from": request_data.effective_from or current_date,
                                "is_week_off": is_week_off,
                                "is_holiday": is_holiday,
                                "is_processed": True,
                            }

                            entries_to_create.append(entry_data)
                            successful_entries += 1

                        current_date += timedelta(days=1)

                except Exception as e:
                    failed_entries += 1
                    await self._log_processing_step(
                        submission.id,
                        "row_processing_error",
                        f"Error processing row {row_index + 1}: {str(e)}",
                        "ERROR",
                        {"row_data": row_data, "error": str(e)},
                    )
                    continue

            # Process entries: Update existing ones or create new ones
            if entries_to_create:
                created_count = 0
                updated_count = 0

                # Create new entries and handle existing ones properly
                for i, entry_data in enumerate(entries_to_create):
                    try:
                        # Check if entry already exists for this employee+date using precedence logic
                        from src.services.roster_precedence import get_active_roster_entry
                        existing_entry = await get_active_roster_entry(self.db, entry_data["employee_id"], entry_data["roster_date"])

                        if existing_entry:
                            # Latest change wins - always update existing entry regardless of source
                            # Check if the new entry has the same shift as existing entry - skip if identical
                            if existing_entry.shift_code == entry_data["shift_code"]:
                                # Don't create duplicate entries with same shift
                                failed_entries += 1
                                successful_entries -= 1  # Adjust count since we added it earlier
                                continue

                            # Different shift - update existing entry instead of creating new one
                            # This implements "latest change wins" regardless of whether it was manual or roster upload

                            # Store original shift info in original_data
                            if existing_entry.original_data:
                                existing_entry.original_data["previous_shift"] = existing_entry.shift_code
                                existing_entry.original_data["updated_by_submission"] = str(entry_data["roster_submission_id"])
                                existing_entry.original_data["updated_at"] = datetime.now(timezone.utc).isoformat()
                            else:
                                existing_entry.original_data = {
                                    "previous_shift": existing_entry.shift_code,
                                    "updated_by_submission": str(entry_data["roster_submission_id"]),
                                    "updated_at": datetime.now(timezone.utc).isoformat(),
                                }

                            # Update the existing entry with new shift data
                            existing_entry.shift_id = entry_data["shift_id"]
                            existing_entry.shift_code = entry_data["shift_code"]
                            existing_entry.roster_submission_id = entry_data["roster_submission_id"]
                            existing_entry.updated_at = datetime.now(timezone.utc)
                            existing_entry.is_week_off = entry_data.get("is_week_off", False)
                            existing_entry.is_holiday = entry_data.get("is_holiday", False)

                            updated_count += 1
                            # Skip creating new entry since we updated existing one
                            continue

                        # Check if this entry represents a manual override by comparing
                        # the current shift_code with what was originally in the data
                        original_shift_for_date = None
                        if entry_data.get("original_data"):
                            # Calculate which day this roster_date corresponds to
                            roster_start = entry_data.get("effective_from", entry_data["roster_date"])
                            if isinstance(roster_start, str):
                                roster_start = datetime.fromisoformat(roster_start).date()

                            days_diff = (entry_data["roster_date"] - roster_start).days + 1
                            day_key = f"day_{days_diff}"
                            original_shift_for_date = entry_data["original_data"].get(day_key, "").strip()

                        # Determine if this is a manual override
                        is_manual_override = (
                            original_shift_for_date and
                            original_shift_for_date != entry_data["shift_code"] and
                            original_shift_for_date != "" and
                            entry_data["shift_code"] != ""
                        )

                        if is_manual_override:
                            # Create ONLY the override entry, but store original planned shift info
                            entry_data["is_manual_override"] = True

                            # Add comprehensive override metadata to original_data
                            if entry_data["original_data"]:
                                entry_data["original_data"]["is_override"] = True
                                entry_data["original_data"]["original_planned_shift"] = original_shift_for_date
                                entry_data["original_data"]["final_assigned_shift"] = entry_data["shift_code"]
                                entry_data["original_data"]["override_reason"] = "Manual adjustment during roster processing"
                                entry_data["original_data"]["override_detected_at"] = datetime.now(timezone.utc).isoformat()

                            override_entry = RosterEntry(**entry_data)
                            self.db.add(override_entry)
                            created_count += 1

                        else:
                            # Regular entry, no override detected
                            entry_data["is_manual_override"] = False
                            new_entry = RosterEntry(**entry_data)
                            self.db.add(new_entry)
                            created_count += 1

                    except Exception as e:
                        failed_entries += 1
                        successful_entries -= 1  # Adjust count since we added it earlier
                        # Continue processing other entries
                        continue

                await self.db.commit()

                # NEW: Retroactive comp-off generation for WO/Holiday assignments
                try:
                    from src.services.compoff_service import auto_generate_compoff_credit_request
                    from src.models.punch import PunchRecord

                    # Extract unique dates and employee IDs to fetch punches
                    affected_dates = list(set(e["roster_date"] for e in entries_to_create))
                    affected_emp_ids = list(set(e["employee_id"] for e in entries_to_create))

                    # Fetch all existing punches for these employees and dates
                    punch_query = select(PunchRecord).where(
                        and_(
                            PunchRecord.employee_id.in_(affected_emp_ids),
                            PunchRecord.date.in_(affected_dates),
                            PunchRecord.punch_in.isnot(None),
                            PunchRecord.punch_out.isnot(None)
                        )
                    )
                    punch_result = await self.db.execute(punch_query)
                    punches = punch_result.scalars().all()
                    
                    # Create a map for O(1) lookup: (emp_id, date) -> punch
                    punch_map = {(p.employee_id, p.date): p for p in punches}

                    # Check each eligible entry (WO or Holiday)
                    for entry_data in entries_to_create:
                        if entry_data["is_week_off"] or entry_data["is_holiday"]:
                            punch = punch_map.get((entry_data["employee_id"], entry_data["roster_date"]))
                            if punch:
                                # Trigger comp-off credit request (auto_generate handles grade and country checks)
                                work_type = "HOLIDAY" if entry_data["is_holiday"] else "WORK_ON"
                                await auto_generate_compoff_credit_request(
                                    session=self.db,
                                    employee_id=entry_data["employee_id"],
                                    punch_in=punch.punch_in,
                                    punch_out=punch.punch_out,
                                    work_type=work_type,
                                    source_punch_id=punch.punch_id
                                )
                    # Final commit for comp-off requests
                    await self.db.commit()
                except Exception as compoff_error:
                    # Log error but don't fail the roster submission
                    await self._log_processing_step(
                        submission.id,
                        "compoff_trigger_failed",
                        f"Failed to trigger retroactive comp-offs: {str(compoff_error)}",
                        "WARNING"
                    )

            # Update submission statistics
            submission.successful_entries = successful_entries
            submission.failed_entries = failed_entries
            submission.status = RosterStatus.COMPLETED  # Always set to COMPLETED for now
            submission.processed_by_id = submitted_by_id
            submission.processed_at = datetime.now(timezone.utc)

            await self.db.commit()

            await self._log_processing_step(
                submission.id,
                "processing_complete",
                f"Processing completed: {successful_entries} successful, {failed_entries} failed",
                "INFO",  # Always log as INFO since status is always COMPLETED
                {
                    "successful_entries": successful_entries,
                    "failed_entries": failed_entries,
                    "total_entries": len(entries_to_create),
                },
            )

            # Send notifications to affected employees
            try:
                from src.services.roster_notification_service import RosterNotificationService

                # Get submitter name
                submitter_result = await self.db.execute(
                    select(Employee.first_name, Employee.last_name).where(
                        Employee.id == submitted_by_id
                    )
                )
                submitter = submitter_result.first()
                submitter_name = (
                    f"{submitter.first_name} {submitter.last_name}".strip()
                    if submitter
                    else "HR Team"
                )

                # Initialize notification service
                notification_service = RosterNotificationService(self.db)

                # Send notifications
                notification_ids = await notification_service.send_roster_submission_notifications(
                    submission=submission, submitted_by_name=submitter_name
                )

                await self._log_processing_step(
                    submission.id,
                    "notifications_sent",
                    f"Sent {len(notification_ids)} notifications to affected employees",
                    "INFO",
                    {
                        "notification_ids": notification_ids,
                        "notifications_count": len(notification_ids),
                        "submitter_name": submitter_name,
                    },
                )

            except Exception as notification_error:
                # Log notification failure but don't fail the entire process
                await self._log_processing_step(
                    submission.id,
                    "notification_failed",
                    f"Failed to send notifications: {str(notification_error)}",
                    "WARNING",
                    {
                        "error": str(notification_error),
                        "error_type": type(notification_error).__name__,
                        "submitter_name": (
                            submitter_name if "submitter_name" in locals() else "Unknown"
                        ),
                    },
                )

        except Exception as e:
            # Mark submission as failed
            submission.status = RosterStatus.FAILED
            submission.failed_entries = len(request_data.roster_data)
            await self.db.commit()

            await self._log_processing_step(
                submission.id,
                "processing_failed",
                f"Processing failed with error: {str(e)}",
                "ERROR",
                {"error": str(e)},
            )

            raise e

        return submission

    # Roster Entry Management
    async def get_roster_entries(
        self,
        query_params: RosterEntryListQuery,
        current_user_id: UUID | None = None,
        is_hr_or_admin: bool = False,
    ) -> tuple[list[RosterEntry], int]:
        """Get roster entries with filtering"""

        # Base query with relationships
        base_query = select(RosterEntry).options(
            selectinload(RosterEntry.employee),
            selectinload(RosterEntry.shift),
            selectinload(RosterEntry.location),
            selectinload(RosterEntry.roster_submission),
        )

        # Apply filters
        conditions = []

        # Access control: non-HR users can only see entries from their submissions or their own entries or delegated ones
        if not is_hr_or_admin and current_user_id:
            from src.models.delegation import Delegation
            from src.core.enums import ModuleEnum
            current_time = datetime.utcnow()
            
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == current_user_id,
                    Delegation.module == ModuleEnum.SHIFT,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
            
            conditions.append(
                or_(
                    RosterEntry.employee_id == current_user_id,
                    RosterEntry.roster_submission.has(
                        or_(
                            RosterSubmission.submitted_by_id == current_user_id,
                            RosterSubmission.submitted_by_id.in_(delegator_subquery)
                        )
                    )
                )
            )

        if query_params.roster_submission_id:
            conditions.append(
                RosterEntry.roster_submission_id == UUID(query_params.roster_submission_id)
            )

        if query_params.employee_id:
            conditions.append(RosterEntry.employee_id == UUID(query_params.employee_id))

        if query_params.roster_date:
            conditions.append(RosterEntry.roster_date == query_params.roster_date)

        if query_params.start_date:
            conditions.append(RosterEntry.roster_date >= query_params.start_date)

        if query_params.end_date:
            conditions.append(RosterEntry.roster_date <= query_params.end_date)

        if query_params.shift_id:
            conditions.append(RosterEntry.shift_id == UUID(query_params.shift_id))

        if query_params.location_id:
            conditions.append(RosterEntry.location_id == UUID(query_params.location_id))

        if query_params.is_current is not None:
            today = date.today()
            if query_params.is_current:
                conditions.append(
                    and_(
                        RosterEntry.effective_from <= today,
                        or_(
                            RosterEntry.effective_to.is_(None),
                            RosterEntry.effective_to >= today,
                        ),
                    )
                )
            else:
                conditions.append(
                    or_(
                        RosterEntry.effective_from > today,
                        RosterEntry.effective_to < today,
                    )
                )

        if query_params.is_week_off is not None:
            conditions.append(RosterEntry.is_week_off == query_params.is_week_off)

        if query_params.is_holiday is not None:
            conditions.append(RosterEntry.is_holiday == query_params.is_holiday)

        # Apply conditions
        if conditions:
            query = base_query.where(and_(*conditions))
        else:
            query = base_query

        # Get total count
        count_query = select(func.count(RosterEntry.id))
        if conditions:
            count_query = count_query.where(and_(*conditions))

        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # Get paginated results, ordered by date and employee
        # For duplicate entries (same employee+date), prioritize manual overrides and newer entries
        query = (
            query.order_by(
                RosterEntry.roster_date.desc(),
                RosterEntry.employee_id,
                RosterEntry.is_manual_override.desc(),
                RosterEntry.created_at.desc(),
            )
            .offset(query_params.skip)
            .limit(query_params.limit)
        )
        result = await self.db.execute(query)
        entries = result.scalars().all()

        return list(entries), total

    async def get_employee_current_shift(
        self, employee_id: UUID, target_date: date = None
    ) -> RosterEntry | None:
        """Get employee's current shift for a specific date"""
        if target_date is None:
            target_date = date.today()

        result = await self.db.execute(
            select(RosterEntry)
            .options(
                selectinload(RosterEntry.shift),
                selectinload(RosterEntry.location),
                selectinload(RosterEntry.roster_submission),
            )
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == target_date,
                    RosterEntry.effective_from <= target_date,
                    or_(
                        RosterEntry.effective_to.is_(None),
                        RosterEntry.effective_to >= target_date,
                    ),
                    RosterEntry.is_processed == True,
                )
            )
            .order_by(
                RosterEntry.is_manual_override.desc(),
                RosterEntry.created_at.desc()
            )
            .limit(1)
        )

        return result.scalar_one_or_none()

    async def get_roster_statistics(
        self, current_user_id: UUID | None = None, is_hr_or_admin: bool = False
    ) -> dict[str, Any]:
        """Get roster statistics for dashboard"""

        # Base conditions for access control
        access_conditions = []
        if not is_hr_or_admin and current_user_id:
            access_conditions.append(RosterSubmission.submitted_by_id == current_user_id)

        # Get submission counts by status
        status_query = select(
            RosterSubmission.status, func.count(RosterSubmission.id).label("count")
        ).where(RosterSubmission.is_active == True)

        if access_conditions:
            status_query = status_query.where(and_(*access_conditions))

        status_query = status_query.group_by(RosterSubmission.status)
        status_result = await self.db.execute(status_query)
        status_counts = {row.status: row.count for row in status_result}

        # Get recent submissions
        recent_query = (
            select(RosterSubmission)
            .options(selectinload(RosterSubmission.submitted_by))
            .where(RosterSubmission.is_active == True)
        )

        if access_conditions:
            recent_query = recent_query.where(and_(*access_conditions))

        recent_query = recent_query.order_by(RosterSubmission.submitted_at.desc()).limit(5)
        recent_result = await self.db.execute(recent_query)
        recent_submissions = list(recent_result.scalars().all())

        # Calculate processing times and success rates
        processing_query = select(
            func.avg(
                func.extract(
                    "epoch",
                    RosterSubmission.processed_at - RosterSubmission.submitted_at,
                )
                / 60
            ).label("avg_processing_minutes"),
            func.avg(
                RosterSubmission.successful_entries
                * 100.0
                / func.nullif(
                    RosterSubmission.successful_entries + RosterSubmission.failed_entries,
                    0,
                )
            ).label("avg_success_rate"),
        ).where(
            and_(
                RosterSubmission.is_active == True,
                RosterSubmission.processed_at.isnot(None),
                RosterSubmission.status.in_([RosterStatus.COMPLETED, RosterStatus.FAILED]),
            )
        )

        if access_conditions:
            processing_query = processing_query.where(and_(*access_conditions))

        processing_result = await self.db.execute(processing_query)
        processing_stats = processing_result.first()

        # Get employee coverage statistics
        coverage_query = (
            select(
                func.count(func.distinct(RosterEntry.employee_id)).label("total_employees"),
                func.count(RosterEntry.id).label("active_entries"),
            )
            .select_from(RosterEntry.join(RosterSubmission))
            .where(
                and_(
                    RosterEntry.effective_from <= date.today(),
                    or_(
                        RosterEntry.effective_to.is_(None),
                        RosterEntry.effective_to >= date.today(),
                    ),
                    RosterSubmission.is_active == True,
                )
            )
        )

        if access_conditions:
            coverage_query = coverage_query.where(and_(*access_conditions))

        coverage_result = await self.db.execute(coverage_query)
        coverage_stats = coverage_result.first()

        return {
            "total_submissions": sum(status_counts.values()),
            "pending_submissions": status_counts.get(RosterStatus.PENDING, 0)
            + status_counts.get(RosterStatus.PROCESSING, 0),
            "completed_submissions": status_counts.get(RosterStatus.COMPLETED, 0),
            "failed_submissions": status_counts.get(RosterStatus.FAILED, 0),
            "recent_submissions": recent_submissions,
            "avg_processing_time": float(processing_stats.avg_processing_minutes or 0),
            "success_rate": float(processing_stats.avg_success_rate or 0),
            "total_employees_covered": coverage_stats.total_employees or 0,
            "active_roster_entries": coverage_stats.active_entries or 0,
        }

    # Helper methods
    async def _validate_manager_access_to_employees(
        self,
        current_user: "Employee",
        employee_ids: list[str]
    ) -> tuple[bool, str, list[str]]:
        """
        Validate that a manager can only access their direct reportees for roster operations.
        HR and Admin users have access to all employees.

        Args:
            current_user: The current authenticated user
            employee_ids: List of employee IDs to validate access for

        Returns:
            Tuple of (is_valid, error_message, invalid_employee_ids)
        """

        # HR, Admin, and System users have access to all employees
        if current_user.is_hr or current_user.is_admin:
            return True, "", []

        # For non-HR/Admin, check if they are a manager or a delegate
        if True:  # We check for both manager and delegate status below
            try:
                # Support delegation for SHIFT module
                from src.models.delegation import Delegation
                from src.core.enums import ModuleEnum
                current_time = datetime.utcnow()
                delegator_ids_query = select(Delegation.delegator_id).where(
                    and_(
                        Delegation.delegate_id == current_user.id,
                        Delegation.module == ModuleEnum.SHIFT,
                        Delegation.is_active == True,
                        Delegation.start_date <= current_time,
                        or_(
                            Delegation.end_date.is_(None),
                            Delegation.end_date >= current_time
                        )
                    )
                )

                # Get all direct reportees for this manager PLUS reportees of their delegators
                direct_reportees_result = await self.db.execute(
                    select(Employee.employee_id).where(
                        and_(
                            or_(
                                Employee.manager_l1_id == current_user.id,
                                Employee.manager_l1_id.in_(delegator_ids_query)
                            ),
                            Employee.is_active == True
                        )
                    )
                )
                manager_reportee_ids = set(direct_reportees_result.scalars().all())

                # Check which employee IDs are not in manager's direct reports
                invalid_employee_ids = [
                    emp_id for emp_id in employee_ids
                    if emp_id not in manager_reportee_ids
                ]

                if invalid_employee_ids:
                    return False, f"Access denied. You can only manage rosters for your direct reportees or employees delegated to you. Invalid employees: {', '.join(invalid_employee_ids)}", invalid_employee_ids

                return True, "", []

            except Exception as e:
                return False, f"Error validating manager access: {str(e)}", employee_ids

        # Regular employees cannot manage rosters for others
        return False, "Access denied. You do not have permission to manage rosters for other employees.", employee_ids

    def _is_week_off_day(self, target_date: date, week_off_config: list[str]) -> bool:
        """Check if a date falls on a configured week-off day"""
        if not week_off_config:
            return False

        day_names = [
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        ]
        day_name = day_names[target_date.weekday()]

        return day_name in week_off_config

    async def _log_processing_step(
        self,
        roster_submission_id: UUID,
        step: str,
        message: str,
        level: str,
        context_data: dict[str, Any] | None = None,
    ):
        """Log a processing step"""
        log_entry = RosterProcessingLog(
            roster_submission_id=roster_submission_id,
            step=step,
            message=message,
            level=level,
            context_data=context_data,
        )

        self.db.add(log_entry)
        # Note: Don't commit here, let the calling method handle commits

    async def update_roster_entries(
        self,
        submission_id: UUID,
        update_request: RosterUpdateRequest,
        updated_by_id: UUID,
        current_user: "Employee" = None,
    ) -> RosterUpdateResponse:
        """
        Update roster entries for a specific submission.

        This method processes the update request and modifies existing roster entries
        based on the provided changes.
        """
        # Access Control: Validate manager access to employees being updated
        if current_user:
            # Extract unique employee IDs from update request
            employee_ids_to_update = list(set(
                employee_update.employee_id
                for employee_update in update_request.changes
            ))

            # Validate access
            is_valid, error_message, invalid_employee_ids = await self._validate_manager_access_to_employees(
                current_user, employee_ids_to_update
            )

            if not is_valid:
                raise PermissionError(error_message)

        results = []
        successful_changes = 0
        failed_changes = 0

        # Process each employee's changes
        for employee_update in update_request.changes:
            # First, get the employee by employee_id (not UUID)
            employee_result = await self.db.execute(
                select(Employee).where(Employee.employee_id == employee_update.employee_id)
            )
            employee = employee_result.scalar_one_or_none()

            if not employee:
                # Employee not found - mark all changes as failed
                for date_str, change in employee_update.changes.items():
                    results.append(
                        RosterUpdateResult(
                            employee_id=employee_update.employee_id,
                            date=date_str,
                            status="failed",
                            message=f"Employee {employee_update.employee_id} not found",
                            old_value=change.from_value,
                            new_value=change.to_value,
                        )
                    )
                    failed_changes += 1
                continue

            # Process each date change for this employee
            for date_str, change in employee_update.changes.items():
                try:
                    # Parse the date
                    roster_date = datetime.strptime(date_str, "%Y-%m-%d").date()

                    # Find the existing roster entry
                    entry_result = await self.db.execute(
                        select(RosterEntry)
                        .options(selectinload(RosterEntry.shift))
                        .where(
                            and_(
                                RosterEntry.roster_submission_id == submission_id,
                                RosterEntry.employee_id == employee.id,
                                RosterEntry.roster_date == roster_date,
                            )
                        )
                    )
                    existing_entry = entry_result.scalar_one_or_none()

                    if not existing_entry:
                        results.append(
                            RosterUpdateResult(
                                employee_id=employee_update.employee_id,
                                date=date_str,
                                status="failed",
                                message=f"No roster entry found for {employee_update.employee_id} on {date_str}",
                                old_value=change.from_value,
                                new_value=change.to_value,
                            )
                        )
                        failed_changes += 1
                        continue

                    # Validate the change field
                    if change.field != "shift_code":
                        results.append(
                            RosterUpdateResult(
                                employee_id=employee_update.employee_id,
                                date=date_str,
                                status="failed",
                                message=f"Unsupported field: {change.field}. Only 'shift_code' is currently supported.",
                                old_value=change.from_value,
                                new_value=change.to_value,
                            )
                        )
                        failed_changes += 1
                        continue

                    # Verify the current value matches what the frontend expects
                    current_value = existing_entry.shift_code or ""
                    if current_value != change.from_value:
                        results.append(
                            RosterUpdateResult(
                                employee_id=employee_update.employee_id,
                                date=date_str,
                                status="failed",
                                message=f"Current value '{current_value}' doesn't match expected '{change.from_value}'. Data may have changed.",
                                old_value=current_value,
                                new_value=change.to_value,
                            )
                        )
                        failed_changes += 1
                        continue

                    # Validate the new shift code exists (if not empty or special codes)
                    new_shift_id = None
                    if change.to_value and change.to_value not in ["WO", "Holiday", "Comp OFF", ""]:
                        shift_result = await self.db.execute(
                            select(Shift).where(
                                and_(Shift.code == change.to_value, Shift.is_active == True)
                            )
                        )
                        shift = shift_result.scalar_one_or_none()
                        if shift:
                            new_shift_id = shift.id
                        else:
                            results.append(
                                RosterUpdateResult(
                                    employee_id=employee_update.employee_id,
                                    date=date_str,
                                    status="failed",
                                    message=f"Invalid shift code: {change.to_value}",
                                    old_value=change.from_value,
                                    new_value=change.to_value,
                                )
                            )
                            failed_changes += 1
                            continue

                    # Update the roster entry
                    existing_entry.shift_code = change.to_value
                    existing_entry.shift_id = new_shift_id
                    existing_entry.is_week_off = (
                        False  # Always False - roster data is authoritative
                    )
                    existing_entry.is_holiday = change.to_value == "Holiday"
                    existing_entry.is_manual_override = True
                    existing_entry.updated_at = datetime.now(timezone.utc)

                    # Log the change
                    await self._log_processing_step(
                        roster_submission_id=submission_id,
                        step="roster_update",
                        message=f"Updated {employee_update.employee_id} roster for {date_str}: {change.from_value} -> {change.to_value}",
                        level="INFO",
                        context_data={
                            "employee_id": employee_update.employee_id,
                            "date": date_str,
                            "field": change.field,
                            "old_value": change.from_value,
                            "new_value": change.to_value,
                            "updated_by": str(updated_by_id),
                        },
                    )

                    results.append(
                        RosterUpdateResult(
                            employee_id=employee_update.employee_id,
                            date=date_str,
                            status="success",
                            message="Successfully updated roster entry",
                            old_value=change.from_value,
                            new_value=change.to_value,
                        )
                    )
                    successful_changes += 1

                except ValueError as e:
                    results.append(
                        RosterUpdateResult(
                            employee_id=employee_update.employee_id,
                            date=date_str,
                            status="failed",
                            message=f"Invalid date format: {date_str}",
                            old_value=change.from_value,
                            new_value=change.to_value,
                        )
                    )
                    failed_changes += 1

                except Exception as e:
                    results.append(
                        RosterUpdateResult(
                            employee_id=employee_update.employee_id,
                            date=date_str,
                            status="failed",
                            message=f"Unexpected error: {str(e)}",
                            old_value=change.from_value,
                            new_value=change.to_value,
                        )
                    )
                    failed_changes += 1

        # Commit all changes
        await self.db.commit()

        # Get current user info for response
        user_result = await self.db.execute(select(Employee).where(Employee.id == updated_by_id))
        updated_by_user = user_result.scalar_one_or_none()
        updated_by_name = updated_by_user.employee_id if updated_by_user else str(updated_by_id)

        # Send notifications if there were successful changes
        if successful_changes > 0:
            try:
                # Import notification service
                from src.services.roster_notification_service import RosterNotificationService

                # Get submission details for context
                submission = await self.get_roster_submission(submission_id)
                if submission:
                    # Get updater's full name
                    updater_name = (
                        f"{updated_by_user.first_name} {updated_by_user.last_name}".strip()
                        if updated_by_user
                        else "HR Team"
                    )

                    # Prepare affected employee changes for notification
                    affected_employee_changes = []
                    for result in results:
                        if result.status == "success":
                            # Get the employee's UUID and name
                            emp_result = await self.db.execute(
                                select(Employee).where(Employee.employee_id == result.employee_id)
                            )
                            employee = emp_result.scalar_one_or_none()

                            if employee:
                                affected_employee_changes.append(
                                    {
                                        "employee_id": str(employee.id),
                                        "employee_name": f"{employee.first_name} {employee.last_name}".strip(),
                                        "roster_date": result.date,
                                        "old_shift_code": result.old_value,
                                        "new_shift_code": result.new_value,
                                    }
                                )

                    # Initialize notification service and send notifications
                    notification_service = RosterNotificationService(self.db)
                    notification_ids = await notification_service.send_roster_update_notifications(
                        submission=submission,
                        updated_by_name=updater_name,
                        affected_employee_changes=affected_employee_changes,
                    )

                    # Log notification step
                    await self._log_processing_step(
                        submission_id,
                        "update_notifications_sent",
                        f"Sent {len(notification_ids)} notifications for roster updates",
                        "INFO",
                        {
                            "notification_ids": notification_ids,
                            "updater_name": updater_name,
                            "successful_changes": successful_changes,
                        },
                    )
                    await self.db.commit()  # Commit the log entry

            except Exception as notification_error:
                # Log failure but don't fail the update
                await self._log_processing_step(
                    submission_id,
                    "update_notification_failed",
                    f"Failed to send update notifications: {str(notification_error)}",
                    "WARNING",
                    {"error": str(notification_error)},
                )
                await self.db.commit()  # Commit the log entry

        return RosterUpdateResponse(
            submission_id=str(submission_id),
            total_changes=len(results),
            successful_changes=successful_changes,
            failed_changes=failed_changes,
            results=results,
            updated_at=datetime.now(timezone.utc),
            updated_by=updated_by_name,
        )

    async def check_roster_conflicts(
        self, conflict_request: RosterConflictCheckRequest, current_user_id: UUID
    ) -> RosterConflictCheckResponse:
        """
        Check for conflicts with existing roster entries before submission.

        This method identifies overlapping roster assignments that would
        conflict with existing active roster entries in the system.
        """
        conflicts = []
        conflict_summary = {"by_employee": {}, "by_date": {}}

        # Helper function to parse date from roster data header
        def calculate_roster_date(day_field: str, start_date: date) -> date:
            """Calculate actual date from day_X field and start date"""
            day_number = int(day_field.split("_")[1])
            return start_date + timedelta(days=day_number - 1)

        # Process each row in the roster data
        for row_data in conflict_request.roster_data:
            employee_id = row_data.get("EMP_ID", "").strip()
            employee_name = row_data.get("NAME", "").strip()

            if not employee_id:
                continue

            # Get the employee record
            employee_result = await self.db.execute(
                select(Employee).where(Employee.employee_id == employee_id)
            )
            employee = employee_result.scalar_one_or_none()

            if not employee:
                continue

            # Check each day field for conflicts
            for field_name, shift_value in row_data.items():
                if not field_name.startswith("day_") or not shift_value:
                    continue

                try:
                    roster_date = calculate_roster_date(
                        field_name, conflict_request.roster_start_date
                    )

                    # Skip dates outside the roster period
                    if (
                        roster_date < conflict_request.roster_start_date
                        or roster_date > conflict_request.roster_end_date
                    ):
                        continue

                    # Check for existing roster entries for this employee and date
                    existing_entry_result = await self.db.execute(
                        select(
                            RosterEntry,
                            RosterSubmission,
                            Employee.employee_id.label("submitted_by_employee_id"),
                        )
                        .join(
                            RosterSubmission,
                            RosterEntry.roster_submission_id == RosterSubmission.id,
                        )
                        .join(Employee, RosterSubmission.submitted_by_id == Employee.id)
                        .where(
                            and_(
                                RosterEntry.employee_id == employee.id,
                                RosterEntry.roster_date == roster_date,
                                RosterSubmission.status.in_(
                                    [
                                        RosterStatus.SUBMITTED,
                                        RosterStatus.PROCESSING,
                                        RosterStatus.COMPLETED,
                                    ]
                                ),  # Check all active submissions (not drafts, failed, or cancelled)
                            )
                        )
                        .order_by(RosterEntry.created_at.desc())  # Get most recent entries first
                    )

                    existing_entries = existing_entry_result.all()

                    for (
                        existing_entry,
                        existing_submission,
                        submitted_by_employee_id,
                    ) in existing_entries:
                        # Report any existing entry as a potential conflict/overwrite
                        existing_shift_code = existing_entry.shift_code or ""
                        new_shift_code = str(shift_value).strip()

                        # Always report existing entries (both duplicates and conflicts)

                        # Create conflict entry
                        conflict = RosterConflictEntry(
                            employee_id=employee_id,
                            employee_name=employee_name,
                            roster_date=roster_date,
                            existing_shift_code=existing_shift_code,
                            new_shift_code=new_shift_code,
                            existing_submission_id=str(existing_submission.id),
                            existing_submission_title=existing_submission.title,
                            existing_submitted_by=submitted_by_employee_id,
                            existing_submitted_at=existing_submission.submitted_at,
                        )

                        conflicts.append(conflict)

                        # Update summary by employee
                        if employee_id not in conflict_summary["by_employee"]:
                            conflict_summary["by_employee"][employee_id] = {
                                "employee_name": employee_name,
                                "dates": [],
                                "conflicts": 0,
                            }

                        date_str = roster_date.isoformat()
                        if date_str not in conflict_summary["by_employee"][employee_id]["dates"]:
                            conflict_summary["by_employee"][employee_id]["dates"].append(date_str)
                        conflict_summary["by_employee"][employee_id]["conflicts"] += 1

                        # Update summary by date
                        if date_str not in conflict_summary["by_date"]:
                            conflict_summary["by_date"][date_str] = {
                                "employees": [],
                                "conflicts": 0,
                            }

                        if employee_id not in conflict_summary["by_date"][date_str]["employees"]:
                            conflict_summary["by_date"][date_str]["employees"].append(employee_id)
                        conflict_summary["by_date"][date_str]["conflicts"] += 1

                except (ValueError, IndexError):
                    # Skip invalid day fields or date calculations
                    continue

        # Calculate summary statistics
        has_conflicts = len(conflicts) > 0
        total_conflicts = len(conflicts)
        affected_employees = len(conflict_summary["by_employee"])
        affected_dates = len(conflict_summary["by_date"])

        # Determine if submission can proceed
        # For now, conflicts prevent submission, but this could be configurable
        can_proceed = not has_conflicts

        # Check for back-to-back night shift violations
        night_shift_violations = await self._check_night_shift_violations(conflict_request)

        # Update conflict status if night shift violations found
        if night_shift_violations:
            has_conflicts = True
            conflicts.extend(night_shift_violations)
            total_conflicts = len(conflicts)
            can_proceed = False

        return RosterConflictCheckResponse(
            has_conflicts=has_conflicts,
            total_conflicts=total_conflicts,
            affected_employees=affected_employees,
            affected_dates=affected_dates,
            conflicts=conflicts,
            conflict_summary=conflict_summary,
            checked_at=datetime.now(timezone.utc),
            can_proceed=can_proceed,
        )

    async def _check_night_shift_violations(
        self, conflict_request: RosterConflictCheckRequest
    ) -> list[RosterConflictEntry]:
        """
        Check for back-to-back night shift violations (maximum of 6 continuous days).

        This method validates that no employee is assigned more than 6 consecutive
        night shifts, as per regulatory and safety requirements.
        """
        violations = []

        # Helper function to calculate roster date from day field
        def calculate_roster_date(day_field: str, start_date: date) -> date:
            day_number = int(day_field.split("_")[1])
            return start_date + timedelta(days=day_number - 1)

        # Get all night shifts from the database
        night_shift_result = await self.db.execute(
            select(Shift).where(
                and_(
                    Shift.is_active == True,
                    or_(Shift.shift_type == "NIGHT", Shift.is_overnight == True),
                )
            )
        )
        night_shifts = night_shift_result.scalars().all()
        night_shift_codes = {shift.code for shift in night_shifts}

        # Group roster data by employee
        employee_schedules = {}

        for row_data in conflict_request.roster_data:
            employee_id = row_data.get("EMP_ID", "").strip()
            employee_name = row_data.get("NAME", "").strip()

            if not employee_id:
                continue

            if employee_id not in employee_schedules:
                employee_schedules[employee_id] = {"name": employee_name, "shifts": {}}

            # Extract shift data for each day
            for field_name, shift_value in row_data.items():
                if not field_name.startswith("day_") or not shift_value:
                    continue

                try:
                    roster_date = calculate_roster_date(
                        field_name, conflict_request.roster_start_date
                    )

                    # Skip dates outside the roster period
                    if (
                        roster_date < conflict_request.roster_start_date
                        or roster_date > conflict_request.roster_end_date
                    ):
                        continue

                    shift_code = str(shift_value).strip()
                    employee_schedules[employee_id]["shifts"][roster_date] = shift_code

                except (ValueError, IndexError):
                    continue

        # Check each employee for night shift violation
        for employee_id, schedule_data in employee_schedules.items():
            employee_name = schedule_data["name"]
            shifts = schedule_data["shifts"]

            # Get existing roster entries for this employee to include in analysis
            employee_result = await self.db.execute(
                select(Employee).where(Employee.employee_id == employee_id)
            )
            employee = employee_result.scalar_one_or_none()

            if not employee:
                continue

            # Get existing roster entries for 14 days before and after the roster period
            # to check for continuous night shifts across roster boundaries
            analysis_start = conflict_request.roster_start_date - timedelta(days=14)
            analysis_end = conflict_request.roster_end_date + timedelta(days=14)

            existing_entries_result = await self.db.execute(
                select(RosterEntry)
                .options(selectinload(RosterEntry.shift))
                .where(
                    and_(
                        RosterEntry.employee_id == employee.id,
                        RosterEntry.roster_date >= analysis_start,
                        RosterEntry.roster_date <= analysis_end,
                        RosterEntry.is_processed == True,
                    )
                )
                .order_by(RosterEntry.roster_date)
            )
            existing_entries = existing_entries_result.scalars().all()

            # Build complete schedule combining existing and new data
            complete_schedule = {}

            # Add existing entries
            for entry in existing_entries:
                if entry.shift and entry.shift.code:
                    complete_schedule[entry.roster_date] = entry.shift.code
                elif entry.shift_code:
                    complete_schedule[entry.roster_date] = entry.shift_code

            # Override with new roster data
            complete_schedule.update(shifts)

            # First pass: Identify all consecutive night shift sequences
            night_sequences = []
            consecutive_nights = 0
            night_shift_start = None
            current_date = analysis_start

            while current_date <= analysis_end:
                shift_code = complete_schedule.get(current_date, "")
                is_night_shift = shift_code in night_shift_codes

                if is_night_shift:
                    if consecutive_nights == 0:
                        night_shift_start = current_date
                    consecutive_nights += 1
                else:
                    # End of a night shift sequence
                    if consecutive_nights > 0:
                        night_sequences.append(
                            {
                                "start_date": night_shift_start,
                                "end_date": current_date - timedelta(days=1),
                                "length": consecutive_nights,
                            }
                        )
                    consecutive_nights = 0
                    night_shift_start = None

                current_date += timedelta(days=1)

            # Handle sequence that ends at the last day
            if consecutive_nights > 0:
                night_sequences.append(
                    {
                        "start_date": night_shift_start,
                        "end_date": analysis_end,
                        "length": consecutive_nights,
                    }
                )

            # Second pass: Create violations for sequences exceeding 6 days
            for sequence in night_sequences:
                if sequence["length"] > 6:
                    violation = RosterConflictEntry(
                        employee_id=employee_id,
                        employee_name=employee_name,
                        roster_date=sequence["start_date"],  # Use start date for reference
                        existing_shift_code="",
                        new_shift_code="Night",
                        existing_submission_id="",
                        existing_submission_title="Night Shift Violation",
                        existing_submitted_by="System Validation",
                        existing_submitted_at=datetime.now(timezone.utc),
                    )

                    # Create detailed violation message
                    violation_message = (
                        f"Night shift violation: Employee {employee_name} ({employee_id}) "
                        f"has {sequence['length']} consecutive night shifts "
                        f"from {sequence['start_date'].strftime('%Y-%m-%d')} to {sequence['end_date'].strftime('%Y-%m-%d')}. "
                        f"Maximum allowed is 6 consecutive days."
                    )

                    # Store violation details
                    violation.existing_submission_title = violation_message

                    violations.append(violation)

        return violations

    # Roster Precedence Logic (TDD Implementation)

    async def get_active_roster_entry(
        self, employee_id: UUID, target_date: date
    ) -> RosterEntry | None:
        """
        Get the active (highest priority) roster entry for an employee on a specific date.

        Precedence rules:
        1. Manual assignments (is_manual_override = True) take priority over roster uploads
        2. Among entries of same type, latest created_at wins
        3. Only processed entries are considered
        """
        result = await self.db.execute(
            select(RosterEntry)
            .options(
                selectinload(RosterEntry.shift),
                selectinload(RosterEntry.location),
                selectinload(RosterEntry.roster_submission),
            )
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == target_date,
                    RosterEntry.is_processed == True,
                )
            )
            .order_by(
                # Priority 1: Manual overrides first
                RosterEntry.is_manual_override.desc(),
                # Priority 2: Latest creation time
                RosterEntry.created_at.desc(),
            )
            .limit(1)
        )

        return result.scalar_one_or_none()

    async def get_roster_history(
        self, employee_id: UUID, target_date: date
    ) -> dict[str, Any]:
        """
        Get complete roster assignment history for an employee on a specific date.
        Shows all assignments made over time with their precedence.
        """
        # Get all entries for this employee and date, ordered chronologically
        result = await self.db.execute(
            select(RosterEntry)
            .options(
                selectinload(RosterEntry.shift),
                selectinload(RosterEntry.roster_submission)
                .selectinload(RosterSubmission.submitted_by),
            )
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == target_date,
                )
            )
            .order_by(RosterEntry.created_at.asc())
        )

        all_entries = result.scalars().all()

        # Get active entry using precedence logic
        active_entry = await self.get_active_roster_entry(employee_id, target_date)

        # Format history entries
        history_entries = []
        for entry in all_entries:
            history_entries.append({
                "id": str(entry.id),
                "shift_id": str(entry.shift_id) if entry.shift_id else None,
                "shift_code": entry.shift_code,
                "shift_name": entry.shift.name if entry.shift else None,
                "is_manual_override": entry.is_manual_override,
                "created_at": entry.created_at,
                "submission_title": entry.roster_submission.title if entry.roster_submission else None,
                "is_active": entry.id == active_entry.id if active_entry else False,
            })

        return {
            "active_assignment": {
                "id": str(active_entry.id),
                "shift_id": str(active_entry.shift_id) if active_entry.shift_id else None,
                "shift_code": active_entry.shift_code,
                "shift_name": active_entry.shift.name if active_entry.shift else None,
                "is_manual_override": active_entry.is_manual_override,
                "created_at": active_entry.created_at,
            } if active_entry else None,
            "all_assignments": history_entries,
            "total_changes": len(history_entries),
        }

    async def get_employee_schedule_data(
        self, employee_id: UUID, month: int, year: int
    ) -> list[dict]:
        """
        Get employee schedule data for a month with proper precedence handling.
        This is used by the schedule API to return the correct active shifts.
        """
        # Calculate date range (21st of previous month to 20th of target month)
        if month == 1:
            prev_month, prev_year = 12, year - 1
        else:
            prev_month, prev_year = month - 1, year

        start_date = date(prev_year, prev_month, 21)
        end_date = date(year, month, 20)

        # Get employee's state for holiday filtering
        # Get employee state with priority: work_location -> base_location
        LocationWork = aliased(Location)
        LocationBase = aliased(Location)
        emp_state_query = (
            select(func.coalesce(LocationWork.state, LocationBase.state))
            .select_from(Employee)
            .outerjoin(LocationWork, Employee.work_location_id == LocationWork.id)
            .outerjoin(LocationBase, Employee.base_location_id == LocationBase.id)
            .where(Employee.id == employee_id)
        )
        emp_state_result = await self.db.execute(emp_state_query)
        employee_state = emp_state_result.scalar_one_or_none()

        # Fetch all active holidays for this period
        holidays_query = select(Holiday).where(
            and_(
                Holiday.holiday_date >= start_date,
                Holiday.holiday_date <= end_date,
                Holiday.is_active == True
            )
        )
        holidays_result = await self.db.execute(holidays_query)
        period_holidays = holidays_result.scalars().all()

        # Build holiday lookup {date: {state: type}}
        # national holidays use None as the state key
        holiday_lookup = {}
        for h in period_holidays:
            # Skip Optional holidays as requested
            if h.type == HolidayType.OPTIONAL:
                continue

            h_cat_str = h.category.value if hasattr(h.category, "value") else str(h.category)
            h_date = h.holiday_date
            
            if h_date not in holiday_lookup:
                holiday_lookup[h_date] = {"National": None, "States": {}}
            
            # National if no state specified or empty list
            if not h.state or len(h.state) == 0 or "All States" in h.state:
                holiday_lookup[h_date]["National"] = {"name": h.name, "type": h_cat_str}
            else:
                for s in h.state:
                    holiday_lookup[h_date]["States"][s] = {"name": h.name, "type": h_cat_str}

        # Get all roster entries for this period
        result = await self.db.execute(
            select(RosterEntry, Shift, Location)
            .outerjoin(Shift, RosterEntry.shift_id == Shift.id)
            .outerjoin(Location, RosterEntry.location_id == Location.id)
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date >= start_date,
                    RosterEntry.roster_date <= end_date,
                    RosterEntry.is_processed == True,
                )
            )
            .order_by(RosterEntry.roster_date, RosterEntry.created_at)
        )

        all_entries = result.all()

        # Group entries by date and apply precedence logic
        entries_by_date = {}
        for entry, shift, location in all_entries:
            roster_date = entry.roster_date
            if roster_date not in entries_by_date:
                entries_by_date[roster_date] = []
            entries_by_date[roster_date].append((entry, shift, location))

        # Build schedule using precedence logic
        schedule = []
        current_date = start_date

        while current_date <= end_date:
            active_entry, active_shift, active_location = None, None, None
            if current_date in entries_by_date:
                # Apply precedence rules to get active entry
                date_entries = entries_by_date[current_date]

                # Sort by precedence: manual override first, then latest created_at
                date_entries.sort(
                    key=lambda x: (x[0].is_manual_override, x[0].created_at),
                    reverse=True
                )

                active_entry, active_shift, active_location = date_entries[0]

            # Determine state for holiday filtering
            effective_state = None
            if active_location:
                effective_state = active_location.state
            
            if not effective_state:
                effective_state = employee_state

            # Match holiday
            h_info = None
            if current_date in holiday_lookup:
                day_holidays = holiday_lookup[current_date]
                if day_holidays["National"]:
                    h_info = day_holidays["National"]
                elif effective_state and effective_state in day_holidays["States"]:
                    h_info = day_holidays["States"][effective_state]

            is_holiday = (active_entry.is_holiday if active_entry else False) or h_info is not None
            
            if active_entry:
                shift_timings = None
                if active_shift:
                    shift_timings = f"{active_shift.start_time.strftime('%I:%M %p')} – {active_shift.calculated_end_time.strftime('%I:%M %p')}"

                shift_code = active_entry.shift_code
                shift_name = active_shift.name if active_shift else active_entry.shift_code
                
                if h_info:
                    shift_code = h_info["type"]
                    shift_name = h_info["name"]
                    shift_timings = None # Clear timings for holidays
                    
                schedule.append({
                    "date": current_date,
                    "day_name": current_date.strftime("%a"),
                    "day_number": current_date.day,
                    "month_name": current_date.strftime("%B"),
                    "shift_id": str(active_entry.shift_id) if active_entry.shift_id else None,
                    "shift_code": shift_code,
                    "shift_name": shift_name,
                    "shift_timings": shift_timings,
                    "is_week_off": active_entry.is_week_off and not is_holiday,
                    "is_holiday": is_holiday,
                    "is_working_day": not (active_entry.is_week_off or is_holiday),
                    "can_edit": current_date >= date.today(),
                    "assigned_by": None,
                    "assigned_at": active_entry.created_at,
                    "notes": None,
                    "location": active_location.name if active_location else None,
                    "has_roster_entry": True,
                })
            else:
                # No roster entry
                shift_code = None
                shift_name = "No Schedule"
                
                if h_info:
                    shift_code = h_info["type"]
                    shift_name = h_info["name"]

                schedule.append({
                    "date": current_date,
                    "day_name": current_date.strftime("%a"),
                    "day_number": current_date.day,
                    "month_name": current_date.strftime("%B"),
                    "shift_id": None,
                    "shift_code": shift_code,
                    "shift_name": shift_name,
                    "shift_timings": None,
                    "is_week_off": False, # Removed default Sat/Sun WO logic
                    "is_holiday": is_holiday,
                    "is_working_day": False, # Never a working day if not assigned and not holiday
                    "can_edit": current_date >= date.today(),
                    "assigned_by": None,
                    "assigned_at": None,
                    "notes": None,
                    "location": None,
                    "has_roster_entry": False,
                })

            current_date += timedelta(days=1)

        return schedule

    # Roster Override Methods

    async def compare_roster_with_existing(
        self,
        new_roster_data: list[dict[str, Any]],
        start_date: date,
        end_date: date,
        location_filter: str | None = None,
        current_user: "Employee" = None,
    ) -> dict[str, Any]:
        """
        Compare new roster data with existing roster entries for the same period.

        Returns detailed comparison with added, modified, and removed employees.
        """
        # Access Control: Validate manager access to employees in roster data
        if current_user:
            # Extract unique employee IDs from roster data
            employee_ids_in_roster = list(set(
                row.get("EMP_ID", "").strip()
                for row in new_roster_data
                if row.get("EMP_ID", "").strip()
            ))

            # Validate access
            is_valid, error_message, invalid_employee_ids = await self._validate_manager_access_to_employees(
                current_user, employee_ids_in_roster
            )

            if not is_valid:
                raise PermissionError(error_message)

        from src.schemas.roster_schemas import RosterEmployeeDiff

        # Helper function to calculate roster date from day field
        def calculate_roster_date(day_field: str, start_date: date) -> date:
            day_number = int(day_field.split("_")[1])
            return start_date + timedelta(days=day_number - 1)

        # Step 1: Parse new roster data into a structured format
        new_roster_map = {}  # employee_id -> {date -> shift_code}
        employee_names = {}  # employee_id -> name

        for row_data in new_roster_data:
            employee_id = row_data.get("EMP_ID", "").strip()
            employee_name = row_data.get("NAME", "").strip()
            location = row_data.get("Location", "").strip()

            if not employee_id:
                continue

            # Apply location filter if specified
            if location_filter and location != location_filter:
                continue

            employee_names[employee_id] = employee_name
            new_roster_map[employee_id] = {}

            # Process each day field
            for field_name, shift_value in row_data.items():
                if not field_name.startswith("day_") or not shift_value:
                    continue

                try:
                    roster_date = calculate_roster_date(field_name, start_date)

                    # Skip dates outside the roster period
                    if roster_date < start_date or roster_date > end_date:
                        continue

                    shift_code = str(shift_value).strip()
                    new_roster_map[employee_id][roster_date] = shift_code

                except (ValueError, IndexError):
                    continue

        # Step 2: Get existing roster entries for the same period
        existing_entries_result = await self.db.execute(
            select(RosterEntry, Employee.employee_id)
            .join(Employee, RosterEntry.employee_id == Employee.id)
            .where(
                and_(
                    RosterEntry.roster_date >= start_date,
                    RosterEntry.roster_date <= end_date,
                    RosterSubmission.status.in_(
                        [RosterStatus.SUBMITTED, RosterStatus.PROCESSING, RosterStatus.COMPLETED]
                    ),
                )
            )
            .join(RosterSubmission, RosterEntry.roster_submission_id == RosterSubmission.id)
        )

        existing_entries = existing_entries_result.all()
        existing_roster_map = {}  # employee_id -> {date -> shift_code}
        existing_employee_names = {}

        for entry, employee_id in existing_entries:
            if employee_id not in existing_roster_map:
                existing_roster_map[employee_id] = {}

            existing_roster_map[employee_id][entry.roster_date] = entry.shift_code or ""

            # Get employee name
            if employee_id not in existing_employee_names:
                employee_result = await self.db.execute(
                    select(Employee.first_name, Employee.last_name).where(
                        Employee.employee_id == employee_id
                    )
                )
                emp_data = employee_result.first()
                if emp_data:
                    existing_employee_names[employee_id] = (
                        f"{emp_data.first_name} {emp_data.last_name}".strip()
                    )
                else:
                    existing_employee_names[employee_id] = employee_id

        # Step 3: Compare and categorize differences
        added_employees = []  # New employees not in existing roster
        modified_employees = []  # Employees with shift changes
        removed_employees = []  # Employees removed from roster

        all_employees = set(new_roster_map.keys()) | set(existing_roster_map.keys())

        for employee_id in all_employees:
            employee_name = employee_names.get(employee_id) or existing_employee_names.get(
                employee_id, employee_id
            )
            new_schedule = new_roster_map.get(employee_id, {})
            existing_schedule = existing_roster_map.get(employee_id, {})

            if employee_id in new_roster_map and employee_id not in existing_roster_map:
                # Added employee
                date_changes = {}
                for roster_date, shift_code in new_schedule.items():
                    date_changes[roster_date.isoformat()] = {"old": "", "new": shift_code}

                if date_changes:
                    added_employees.append(
                        RosterEmployeeDiff(
                            employee_id=employee_id,
                            employee_name=employee_name,
                            change_type="added",
                            date_changes=date_changes,
                            total_changes=len(date_changes),
                        )
                    )

            elif employee_id not in new_roster_map and employee_id in existing_roster_map:
                # Removed employee
                date_changes = {}
                for roster_date, shift_code in existing_schedule.items():
                    date_changes[roster_date.isoformat()] = {"old": shift_code, "new": ""}

                if date_changes:
                    removed_employees.append(
                        RosterEmployeeDiff(
                            employee_id=employee_id,
                            employee_name=employee_name,
                            change_type="removed",
                            date_changes=date_changes,
                            total_changes=len(date_changes),
                        )
                    )

            elif employee_id in new_roster_map and employee_id in existing_roster_map:
                # Potentially modified employee - check for changes
                date_changes = {}
                all_dates = set(new_schedule.keys()) | set(existing_schedule.keys())

                for roster_date in all_dates:
                    new_shift = new_schedule.get(roster_date, "")
                    existing_shift = existing_schedule.get(roster_date, "")

                    if new_shift != existing_shift:
                        date_changes[roster_date.isoformat()] = {
                            "old": existing_shift,
                            "new": new_shift,
                        }

                if date_changes:
                    modified_employees.append(
                        RosterEmployeeDiff(
                            employee_id=employee_id,
                            employee_name=employee_name,
                            change_type="modified",
                            date_changes=date_changes,
                            total_changes=len(date_changes),
                        )
                    )

        # Step 4: Get existing submissions for reference
        existing_submissions_result = await self.db.execute(
            select(RosterSubmission, Employee.employee_id)
            .join(Employee, RosterSubmission.submitted_by_id == Employee.id)
            .where(
                and_(
                    or_(
                        and_(
                            RosterSubmission.roster_start_date <= end_date,
                            RosterSubmission.roster_end_date >= start_date,
                        )
                    ),
                    RosterSubmission.status.in_(
                        [RosterStatus.SUBMITTED, RosterStatus.PROCESSING, RosterStatus.COMPLETED]
                    ),
                )
            )
            .order_by(RosterSubmission.submitted_at.desc())
        )

        existing_submissions = []
        for submission, submitter_id in existing_submissions_result.all():
            existing_submissions.append(
                {
                    "id": str(submission.id),
                    "title": submission.title,
                    "submitted_by": submitter_id,
                    "submitted_at": submission.submitted_at,
                    "status": submission.status.value,
                    "date_range": f"{submission.roster_start_date} to {submission.roster_end_date}",
                }
            )

        # Step 5: Calculate summary statistics
        total_changes = (
            len(added_employees)
            + sum(emp.total_changes for emp in modified_employees)
            + len(removed_employees)
        )
        employees_affected = len(added_employees) + len(modified_employees) + len(removed_employees)
        has_changes = total_changes > 0
        can_override = has_changes  # Allow override if there are changes

        comparison_details = {
            "comparison_summary": f"Found {total_changes} changes across {employees_affected} employees",
            "date_range": f"{start_date} to {end_date}",
            "location_filter": location_filter,
            "analysis_completed_at": datetime.now(timezone.utc).isoformat(),
        }

        return {
            "has_changes": has_changes,
            "can_override": can_override,
            "comparison_details": comparison_details,
            "added_employees": added_employees,
            "modified_employees": modified_employees,
            "removed_employees": removed_employees,
            "total_employees_new": len(new_roster_map),
            "total_employees_existing": len(existing_roster_map),
            "total_changes": total_changes,
            "employees_affected": employees_affected,
            "existing_submissions": existing_submissions,
        }

    async def process_roster_override(
        self,
        roster_data: list[dict[str, Any]],
        title: str,
        description: str | None,
        start_date: date,
        end_date: date,
        week_off_config: list[str],
        override_reason: str | None,
        notify_employees: bool,
        effective_immediately: bool,
        submitted_by_id: UUID,
        current_user: "Employee" = None,
    ) -> dict[str, Any]:
        """
        Process roster override by creating new submission and handling existing entries.

        This method:
        1. Creates a new roster submission
        2. Marks conflicting existing entries as replaced
        3. Creates audit log entries
        4. Sends employee notifications if requested
        5. Returns processing results
        """
        processing_logs = []
        processing_logs.append("Started roster override processing")

        # Access Control: Validate manager access to employees in roster data
        if current_user:
            # Extract unique employee IDs from roster data
            employee_ids_in_roster = list(set(
                row.get("EMP_ID", "").strip()
                for row in roster_data
                if row.get("EMP_ID", "").strip()
            ))

            # Validate access
            is_valid, error_message, invalid_employee_ids = await self._validate_manager_access_to_employees(
                current_user, employee_ids_in_roster
            )

            if not is_valid:
                processing_logs.append(f"Access validation failed: {error_message}")
                raise PermissionError(error_message)

            processing_logs.append(f"Access validation passed for {len(employee_ids_in_roster)} employees")

        try:
            # Step 1: Create the new roster submission
            from src.schemas.roster_schemas import RosterMappingRequestEnhanced

            enhanced_request = RosterMappingRequestEnhanced(
                roster_data=roster_data,
                title=title,
                description=(
                    description or f"Roster Override: {override_reason}"
                    if override_reason
                    else "Roster Override"
                ),
                roster_start_date=start_date,
                roster_end_date=end_date,
                week_off_config=week_off_config,
                effective_from=start_date if effective_immediately else None,
                notes=f"Override Reason: {override_reason}" if override_reason else None,
            )

            # Use existing submission processing
            submission = await self.process_roster_submission(enhanced_request, submitted_by_id, current_user)
            processing_logs.append(f"Created new roster submission: {submission.title}")

            # Step 2: Mark existing conflicting entries as replaced
            existing_entries_replaced = await self._mark_existing_entries_as_replaced(
                start_date, end_date, submission.id, roster_data
            )
            processing_logs.append(
                f"Marked {existing_entries_replaced} existing entries as replaced"
            )

            # Step 3: Create audit log entry
            audit_log_id = await self._create_override_audit_log(
                submission.id, submitted_by_id, override_reason, existing_entries_replaced
            )
            processing_logs.append(f"Created audit log entry: {audit_log_id}")

            # Step 4: Send employee notifications if requested
            notifications_sent = 0
            if notify_employees:
                notifications_sent = await self._send_override_notifications(
                    submission.id, roster_data, override_reason
                )
                processing_logs.append(f"Sent notifications to {notifications_sent} employees")

            processing_logs.append("Override completed successfully")

            return {
                "success": True,
                "submission_id": str(submission.id),
                "submission_title": submission.title,
                "total_entries_processed": submission.total_rows,
                "successful_entries": submission.successful_entries,
                "failed_entries": submission.failed_entries,
                "employees_affected": len(
                    set(row.get("EMP_ID", "") for row in roster_data if row.get("EMP_ID"))
                ),
                "existing_entries_replaced": existing_entries_replaced,
                "new_entries_created": submission.successful_entries,
                "notifications_sent": notifications_sent,
                "processing_logs": processing_logs,
                "audit_log_id": audit_log_id,
            }

        except Exception as e:
            processing_logs.append(f"Error during override processing: {str(e)}")
            raise e

    async def _mark_existing_entries_as_replaced(
        self,
        start_date: date,
        end_date: date,
        new_submission_id: UUID,
        roster_data: list[dict[str, Any]],
    ) -> int:
        """Mark existing roster entries as replaced by the new submission"""

        # Helper function to calculate roster date from day field
        def calculate_roster_date(day_field: str, start_date: date) -> date:
            day_number = int(day_field.split("_")[1])
            return start_date + timedelta(days=day_number - 1)

        replaced_count = 0

        # Process each employee in the new roster data
        for row_data in roster_data:
            employee_id = row_data.get("EMP_ID", "").strip()
            if not employee_id:
                continue

            # Get the employee record
            employee_result = await self.db.execute(
                select(Employee).where(Employee.employee_id == employee_id)
            )
            employee = employee_result.scalar_one_or_none()
            if not employee:
                continue

            # Process each day field
            for field_name, shift_value in row_data.items():
                if not field_name.startswith("day_") or not shift_value:
                    continue

                try:
                    roster_date = calculate_roster_date(field_name, start_date)

                    # Skip dates outside the roster period
                    if roster_date < start_date or roster_date > end_date:
                        continue

                    # Find existing entries for this employee and date
                    existing_entries_result = await self.db.execute(
                        select(RosterEntry)
                        .join(
                            RosterSubmission,
                            RosterEntry.roster_submission_id == RosterSubmission.id,
                        )
                        .where(
                            and_(
                                RosterEntry.employee_id == employee.id,
                                RosterEntry.roster_date == roster_date,
                                RosterSubmission.status.in_(
                                    [
                                        RosterStatus.SUBMITTED,
                                        RosterStatus.PROCESSING,
                                        RosterStatus.COMPLETED,
                                    ]
                                ),
                            )
                        )
                    )

                    existing_entries = existing_entries_result.scalars().all()

                    # Mark each existing entry as replaced using versioning approach
                    for entry in existing_entries:
                        # Add a note about replacement
                        if entry.original_data:
                            entry.original_data["replaced_by_submission"] = str(new_submission_id)
                            entry.original_data["replaced_at"] = datetime.now(
                                timezone.utc
                            ).isoformat()
                        else:
                            entry.original_data = {
                                "replaced_by_submission": str(new_submission_id),
                                "replaced_at": datetime.now(timezone.utc).isoformat(),
                            }

                        # Set effective_to to mark when this entry was replaced
                        # Use the roster_date as the replacement date since this is an override
                        entry.effective_to = roster_date - timedelta(days=1)
                        entry.updated_at = datetime.now(timezone.utc)

                        replaced_count += 1

                except (ValueError, IndexError):
                    continue

        await self.db.commit()
        return replaced_count

    async def _create_override_audit_log(
        self,
        submission_id: UUID,
        submitted_by_id: UUID,
        override_reason: str | None,
        entries_replaced: int,
    ) -> str:
        """Create audit log entry for roster override"""

        # For now, create a processing log entry
        # In a full implementation, this would create entries in a dedicated audit table
        await self._log_processing_step(
            submission_id,
            "roster_override",
            f"Roster override completed. Reason: {override_reason or 'Not specified'}. "
            f"Replaced {entries_replaced} existing entries.",
            "INFO",
            {
                "override_reason": override_reason,
                "entries_replaced": entries_replaced,
                "submitted_by": str(submitted_by_id),
                "override_timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )

        # Return a mock audit log ID
        return f"audit_{submission_id}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}"

    async def _send_override_notifications(
        self, submission_id: UUID, roster_data: list[dict[str, Any]], override_reason: str | None
    ) -> int:
        """Send notifications to employees affected by roster override"""

        try:
            from src.services.roster_notification_service import RosterNotificationService

            # Get submission details
            submission = await self.get_roster_submission(submission_id)
            if not submission:
                return 0

            # Get submitter name
            submitter_result = await self.db.execute(
                select(Employee.first_name, Employee.last_name).where(
                    Employee.id == submission.submitted_by_id
                )
            )
            submitter = submitter_result.first()
            submitter_name = (
                f"{submitter.first_name} {submitter.last_name}".strip() if submitter else "HR Team"
            )

            # Get affected employee changes for detailed notifications
            affected_employee_changes = []

            # Group roster data by employee to get their changes
            employee_changes = {}
            for row_data in roster_data:
                employee_id = row_data.get("EMP_ID", "").strip()
                if not employee_id:
                    continue

                if employee_id not in employee_changes:
                    employee_changes[employee_id] = []

                # Process each day column to find changes
                current_date = submission.roster_start_date
                for day_key, shift_code in row_data.items():
                    if day_key.startswith("day_") and shift_code:
                        # Get employee UUID
                        emp_result = await self.db.execute(
                            select(Employee).where(Employee.employee_id == employee_id)
                        )
                        employee = emp_result.scalar_one_or_none()

                        if employee:
                            employee_changes[employee_id].append(
                                {
                                    "employee_id": str(employee.id),
                                    "employee_name": f"{employee.first_name} {employee.last_name}".strip(),
                                    "roster_date": current_date.strftime("%Y-%m-%d"),
                                    "new_shift_code": shift_code,
                                    "old_shift_code": "Existing",  # We could query this if needed
                                }
                            )

                    # Move to next date
                    if day_key.startswith("day_"):
                        day_number = int(day_key.split("_")[1])
                        current_date = submission.roster_start_date + timedelta(days=day_number - 1)

            # Flatten employee changes for notification service
            for emp_id, changes in employee_changes.items():
                affected_employee_changes.extend(changes)

            # Send notifications using roster notification service
            notification_service = RosterNotificationService(self.db)
            notification_ids = await notification_service.send_roster_override_notifications(
                submission=submission,
                submitted_by_name=submitter_name,
                override_reason=override_reason or "Roster override",
                affected_employee_changes=affected_employee_changes,
            )

            return len(notification_ids)

        except Exception as e:
           return 0

    async def get_shift_history(
        self, employee_id: UUID, target_date: date
    ) -> dict[str, Any]:
        """Get complete shift history for an employee on a specific date"""
        from src.schemas.roster_schemas import ShiftHistoryEntry, ShiftHistoryResponse

        # Get all entries for this employee and date, ordered chronologically
        history_query = (
            select(RosterEntry)
            .options(
                selectinload(RosterEntry.shift),
                selectinload(RosterEntry.location),
                selectinload(RosterEntry.roster_submission).selectinload(RosterSubmission.submitted_by),
                selectinload(RosterEntry.employee),
            )
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == target_date,
                )
            )
            .order_by(RosterEntry.created_at.asc())  # Chronological order
        )

        result = await self.db.execute(history_query)
        all_entries = result.scalars().all()

        if not all_entries:
            # No entries found for this employee/date
            return {
                "employee_id": str(employee_id),
                "employee_name": None,
                "target_date": target_date,
                "current_shift": None,
                "history": [],
                "total_changes": 0,
                "first_assigned_at": None,
                "last_changed_at": None,
            }

        employee_name = all_entries[0].employee.full_name if all_entries[0].employee else None

        # Build history entries
        history_entries = []
        current_shift = None

        for entry in all_entries:
            # Determine change method
            if entry.is_manual_override:
                change_method = "manual"
            else:
                change_method = "upload"

            # Check if this is the current active entry for the target date
            is_current = (
                entry.effective_from <= target_date
                and (entry.effective_to is None or entry.effective_to >= target_date)
            )

            # For legacy manual override entries (old logic), check if we need to
            # synthesize the original planned entry for complete history
            if entry.is_manual_override and entry.original_data:
                # Calculate which day this date corresponds to in the original roster
                days_diff = (target_date - entry.effective_from).days + 1
                day_key = f"day_{days_diff}"
                original_planned_shift = entry.original_data.get(day_key, "").strip()

                # If we found the original planned shift and it's different from current
                if (original_planned_shift and
                    original_planned_shift != entry.shift_code and
                    original_planned_shift != ""):

                    # Create a synthetic history entry for the original planned shift
                    synthetic_original = {
                        "id": f"synthetic-{entry.id}",
                        "roster_submission_id": str(entry.roster_submission_id),
                        "shift_code": original_planned_shift,
                        "shift_name": f"{original_planned_shift} (Original Plan)",
                        "is_week_off": original_planned_shift == "WO",
                        "is_holiday": original_planned_shift == "Holiday",
                        "effective_from": entry.effective_from,
                        "effective_to": target_date - timedelta(days=1),  # Ended when overridden
                        "is_current": False,
                        "change_method": "upload",
                        "is_manual_override": False,
                        "changed_by_id": None,
                        "changed_by_name": None,
                        "changed_at": entry.created_at,
                        "submission_title": entry.roster_submission.title if entry.roster_submission else None,
                        "submission_method": "upload",
                        "replaced_by_submission": str(entry.roster_submission_id),
                        "replaced_at": entry.created_at,
                    }

                    history_entries.append(synthetic_original)

            # Extract replacement info from original_data
            replaced_by_submission = None
            replaced_at = None
            if entry.original_data:
                replaced_by_submission = entry.original_data.get("replaced_by_submission")
                replaced_at_str = entry.original_data.get("replaced_at")
                if replaced_at_str:
                    try:
                        replaced_at = datetime.fromisoformat(replaced_at_str)
                    except ValueError:
                        pass

            # Get submitter info
            changed_by_id = None
            changed_by_name = None
            submission_title = None
            if entry.roster_submission:
                changed_by_id = str(entry.roster_submission.submitted_by_id) if entry.roster_submission.submitted_by_id else None
                submission_title = entry.roster_submission.title
                if entry.roster_submission.submitted_by:
                    changed_by_name = entry.roster_submission.submitted_by.full_name

            history_entry = {
                "id": str(entry.id),
                "roster_submission_id": str(entry.roster_submission_id),
                "shift_code": entry.shift_code,
                "shift_name": entry.shift.name if entry.shift else None,
                "is_week_off": entry.is_week_off,
                "is_holiday": entry.is_holiday,
                "effective_from": entry.effective_from,
                "effective_to": entry.effective_to,
                "is_current": is_current,
                "change_method": change_method,
                "is_manual_override": entry.is_manual_override,
                "changed_by_id": changed_by_id,
                "changed_by_name": changed_by_name,
                "changed_at": entry.created_at,
                "submission_title": submission_title,
                "submission_method": change_method,
                "replaced_by_submission": replaced_by_submission,
                "replaced_at": replaced_at,
            }

            history_entries.append(history_entry)

            # Track current shift
            if is_current:
                current_shift = history_entry

        # Calculate summary info
        first_assigned_at = all_entries[0].created_at if all_entries else None
        last_changed_at = all_entries[-1].created_at if all_entries else None

        return {
            "employee_id": str(employee_id),
            "employee_name": employee_name,
            "target_date": target_date,
            "current_shift": current_shift,
            "history": history_entries,
            "total_changes": len(history_entries),
            "first_assigned_at": first_assigned_at,
            "last_changed_at": last_changed_at,
        }
