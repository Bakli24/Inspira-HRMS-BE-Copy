from datetime import datetime, date, timedelta, timezone
from typing import List, Dict, Optional, Tuple, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, extract, text
from sqlalchemy.orm import selectinload
from uuid import UUID
import json

from src.models.roster import RosterSubmission, RosterEntry, RosterProcessingLog, RosterStatus
from src.models.employee import Employee
from src.models.shift import Shift
from src.models.location import Location
from src.schemas.roster_schemas import (
    RosterSubmissionCreate, RosterSubmissionUpdate, RosterEntryCreate,
    RosterMappingRequestEnhanced, RosterSubmissionListQuery, RosterEntryListQuery
)


class RosterService:
    """Service layer for roster management operations"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    # Roster Submission Management
    async def create_roster_submission(
        self, 
        submission_data: RosterSubmissionCreate, 
        submitted_by_id: UUID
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
            status=RosterStatus.DRAFT
        )
        
        self.db.add(submission)
        await self.db.commit()
        await self.db.refresh(submission)
        
        # Log the creation
        await self._log_processing_step(
            submission.id,
            "creation",
            f"Roster submission '{submission.title}' created",
            "INFO"
        )
        
        return submission
    
    async def get_roster_submission(self, submission_id: UUID) -> Optional[RosterSubmission]:
        """Get roster submission by ID with relationships"""
        result = await self.db.execute(
            select(RosterSubmission)
            .options(
                selectinload(RosterSubmission.submitted_by),
                selectinload(RosterSubmission.processed_by)
            )
            .where(RosterSubmission.id == submission_id)
        )
        return result.scalar_one_or_none()
    
    async def get_roster_submissions(
        self,
        query_params: RosterSubmissionListQuery,
        current_user_id: Optional[UUID] = None,
        is_hr_or_admin: bool = False
    ) -> Tuple[List[RosterSubmission], int]:
        """Get roster submissions with filtering and access control"""
        
        # Base query with relationships
        base_query = select(RosterSubmission).options(
            selectinload(RosterSubmission.submitted_by),
            selectinload(RosterSubmission.processed_by)
        )
        
        # Apply filters
        conditions = [RosterSubmission.is_active == True]
        
        # Access control: non-HR users can only see their own submissions
        if not is_hr_or_admin and current_user_id:
            conditions.append(RosterSubmission.submitted_by_id == current_user_id)
        
        if query_params.status:
            conditions.append(RosterSubmission.status == query_params.status)
        
        if query_params.submitted_by_id:
            conditions.append(RosterSubmission.submitted_by_id == UUID(query_params.submitted_by_id))
        
        if query_params.start_date:
            conditions.append(RosterSubmission.roster_start_date >= query_params.start_date)
        
        if query_params.end_date:
            conditions.append(RosterSubmission.roster_end_date <= query_params.end_date)
        
        if query_params.year:
            conditions.append(extract('year', RosterSubmission.roster_start_date) == query_params.year)
        
        if query_params.month:
            conditions.append(extract('month', RosterSubmission.roster_start_date) == query_params.month)
        
        # Apply conditions
        query = base_query.where(and_(*conditions))
        
        # Get total count
        count_query = select(func.count(RosterSubmission.id)).where(and_(*conditions))
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()
        
        # Get paginated results, ordered by most recent first
        query = query.order_by(RosterSubmission.submitted_at.desc()).offset(query_params.skip).limit(query_params.limit)
        result = await self.db.execute(query)
        submissions = result.scalars().all()
        
        return list(submissions), total
    
    async def update_roster_submission(
        self, 
        submission_id: UUID, 
        update_data: RosterSubmissionUpdate,
        updated_by_id: UUID
    ) -> Optional[RosterSubmission]:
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
            {"updated_fields": list(update_dict.keys())}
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
            submission.id,
            "deletion",
            "Roster submission soft deleted",
            "INFO"
        )
        
        return True
    
    # Roster Processing
    async def process_roster_submission(
        self,
        request_data: RosterMappingRequestEnhanced,
        submitted_by_id: UUID
    ) -> RosterSubmission:
        """Process validated roster data and create submission with entries"""
        
        # Create the roster submission
        submission_data = RosterSubmissionCreate(
            title=request_data.title,
            description=request_data.description,
            roster_start_date=request_data.roster_start_date,
            roster_end_date=request_data.roster_end_date,
            total_rows=len(request_data.roster_data),
            total_employees=len(set(row.get('EMP_ID') for row in request_data.roster_data if row.get('EMP_ID'))),
            week_off_config=request_data.week_off_config
        )
        
        submission = await self.create_roster_submission(submission_data, submitted_by_id)
        
        # Update status to processing
        submission.status = RosterStatus.PROCESSING
        await self.db.commit()
        
        await self._log_processing_step(
            submission.id,
            "processing_start",
            f"Started processing {len(request_data.roster_data)} roster rows",
            "INFO"
        )
        
        try:
            # Process each roster row
            successful_entries = 0
            failed_entries = 0
            
            # Group roster data by employee and date for efficient processing
            entries_to_create = []
            
            for row_index, row_data in enumerate(request_data.roster_data):
                try:
                    employee_id = row_data.get('EMP_ID')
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
                    location_code = row_data.get('Location')
                    location_uuid = None
                    if location_code:
                        location_result = await self.db.execute(
                            select(Location.id).where(Location.location_code == location_code)
                        )
                        location_uuid = location_result.scalar_one_or_none()
                    
                    # Process each day column
                    current_date = request_data.roster_start_date
                    day_count = 1
                    
                    while current_date <= request_data.roster_end_date:
                        day_field = f'day_{day_count}'
                        shift_code = row_data.get(day_field, '').strip()
                        
                        if shift_code:  # Only process non-empty shifts
                            # Get shift UUID
                            shift_uuid = None
                            if shift_code and shift_code not in ['WO', 'Holiday', '']:
                                shift_result = await self.db.execute(
                                    select(Shift.id).where(Shift.code == shift_code)
                                )
                                shift_uuid = shift_result.scalar_one_or_none()
                            
                            # Determine if it's week-off or holiday
                            is_week_off = shift_code == 'WO' or self._is_week_off_day(current_date, request_data.week_off_config)
                            is_holiday = shift_code == 'Holiday'
                            
                            # Create roster entry
                            entry_data = {
                                'roster_submission_id': submission.id,
                                'employee_id': employee_uuid,
                                'shift_id': shift_uuid,
                                'location_id': location_uuid,
                                'roster_date': current_date,
                                'shift_code': shift_code,
                                'original_data': row_data,
                                'effective_from': request_data.effective_from or current_date,
                                'is_week_off': is_week_off,
                                'is_holiday': is_holiday,
                                'is_processed': True
                            }
                            
                            entries_to_create.append(entry_data)
                            successful_entries += 1
                        
                        current_date += timedelta(days=1)
                        day_count += 1
                
                except Exception as e:
                    failed_entries += 1
                    await self._log_processing_step(
                        submission.id,
                        "row_processing_error",
                        f"Error processing row {row_index + 1}: {str(e)}",
                        "ERROR",
                        {"row_data": row_data, "error": str(e)}
                    )
                    continue
            
            # Bulk create entries
            if entries_to_create:
                roster_entries = [RosterEntry(**entry_data) for entry_data in entries_to_create]
                self.db.add_all(roster_entries)
                await self.db.commit()
            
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
                    "total_entries": len(entries_to_create)
                }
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
                {"error": str(e)}
            )
            
            raise e
        
        return submission
    
    # Roster Entry Management
    async def get_roster_entries(
        self,
        query_params: RosterEntryListQuery,
        current_user_id: Optional[UUID] = None,
        is_hr_or_admin: bool = False
    ) -> Tuple[List[RosterEntry], int]:
        """Get roster entries with filtering"""
        
        # Base query with relationships
        base_query = select(RosterEntry).options(
            selectinload(RosterEntry.employee),
            selectinload(RosterEntry.shift),
            selectinload(RosterEntry.location),
            selectinload(RosterEntry.roster_submission)
        )
        
        # Apply filters
        conditions = []
        
        # Access control: non-HR users can only see entries from their submissions or their own entries
        if not is_hr_or_admin and current_user_id:
            conditions.append(
                or_(
                    RosterEntry.employee_id == current_user_id,
                    RosterEntry.roster_submission.has(RosterSubmission.submitted_by_id == current_user_id)
                )
            )
        
        if query_params.roster_submission_id:
            conditions.append(RosterEntry.roster_submission_id == UUID(query_params.roster_submission_id))
        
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
                            RosterEntry.effective_to >= today
                        )
                    )
                )
            else:
                conditions.append(
                    or_(
                        RosterEntry.effective_from > today,
                        RosterEntry.effective_to < today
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
        query = query.order_by(RosterEntry.roster_date.desc(), RosterEntry.employee_id).offset(query_params.skip).limit(query_params.limit)
        result = await self.db.execute(query)
        entries = result.scalars().all()
        
        return list(entries), total
    
    async def get_employee_current_shift(self, employee_id: UUID, target_date: date = None) -> Optional[RosterEntry]:
        """Get employee's current shift for a specific date"""
        if target_date is None:
            target_date = date.today()
        
        result = await self.db.execute(
            select(RosterEntry)
            .options(selectinload(RosterEntry.shift))
            .where(
                and_(
                    RosterEntry.employee_id == employee_id,
                    RosterEntry.roster_date == target_date,
                    RosterEntry.effective_from <= target_date,
                    or_(
                        RosterEntry.effective_to.is_(None),
                        RosterEntry.effective_to >= target_date
                    ),
                    RosterEntry.is_processed == True
                )
            )
            .order_by(RosterEntry.created_at.desc())
            .limit(1)
        )
        
        return result.scalar_one_or_none()
    
    async def get_roster_statistics(
        self,
        current_user_id: Optional[UUID] = None,
        is_hr_or_admin: bool = False
    ) -> Dict[str, Any]:
        """Get roster statistics for dashboard"""
        
        # Base conditions for access control
        access_conditions = []
        if not is_hr_or_admin and current_user_id:
            access_conditions.append(RosterSubmission.submitted_by_id == current_user_id)
        
        # Get submission counts by status
        status_query = select(
            RosterSubmission.status,
            func.count(RosterSubmission.id).label('count')
        ).where(RosterSubmission.is_active == True)
        
        if access_conditions:
            status_query = status_query.where(and_(*access_conditions))
        
        status_query = status_query.group_by(RosterSubmission.status)
        status_result = await self.db.execute(status_query)
        status_counts = {row.status: row.count for row in status_result}
        
        # Get recent submissions
        recent_query = select(RosterSubmission).options(
            selectinload(RosterSubmission.submitted_by)
        ).where(RosterSubmission.is_active == True)
        
        if access_conditions:
            recent_query = recent_query.where(and_(*access_conditions))
        
        recent_query = recent_query.order_by(RosterSubmission.submitted_at.desc()).limit(5)
        recent_result = await self.db.execute(recent_query)
        recent_submissions = list(recent_result.scalars().all())
        
        # Calculate processing times and success rates
        processing_query = select(
            func.avg(
                func.extract('epoch', RosterSubmission.processed_at - RosterSubmission.submitted_at) / 60
            ).label('avg_processing_minutes'),
            func.avg(RosterSubmission.successful_entries * 100.0 / 
                    func.nullif(RosterSubmission.successful_entries + RosterSubmission.failed_entries, 0)
            ).label('avg_success_rate')
        ).where(
            and_(
                RosterSubmission.is_active == True,
                RosterSubmission.processed_at.isnot(None),
                RosterSubmission.status.in_([RosterStatus.COMPLETED, RosterStatus.FAILED])
            )
        )
        
        if access_conditions:
            processing_query = processing_query.where(and_(*access_conditions))
        
        processing_result = await self.db.execute(processing_query)
        processing_stats = processing_result.first()
        
        # Get employee coverage statistics
        coverage_query = select(
            func.count(func.distinct(RosterEntry.employee_id)).label('total_employees'),
            func.count(RosterEntry.id).label('active_entries')
        ).select_from(
            RosterEntry.join(RosterSubmission)
        ).where(
            and_(
                RosterEntry.effective_from <= date.today(),
                or_(
                    RosterEntry.effective_to.is_(None),
                    RosterEntry.effective_to >= date.today()
                ),
                RosterSubmission.is_active == True
            )
        )
        
        if access_conditions:
            coverage_query = coverage_query.where(and_(*access_conditions))
        
        coverage_result = await self.db.execute(coverage_query)
        coverage_stats = coverage_result.first()
        
        return {
            'total_submissions': sum(status_counts.values()),
            'pending_submissions': status_counts.get(RosterStatus.PENDING, 0) + status_counts.get(RosterStatus.PROCESSING, 0),
            'completed_submissions': status_counts.get(RosterStatus.COMPLETED, 0),
            'failed_submissions': status_counts.get(RosterStatus.FAILED, 0),
            'recent_submissions': recent_submissions,
            'avg_processing_time': float(processing_stats.avg_processing_minutes or 0),
            'success_rate': float(processing_stats.avg_success_rate or 0),
            'total_employees_covered': coverage_stats.total_employees or 0,
            'active_roster_entries': coverage_stats.active_entries or 0
        }
    
    # Helper methods
    def _is_week_off_day(self, target_date: date, week_off_config: List[str]) -> bool:
        """Check if a date falls on a configured week-off day"""
        if not week_off_config:
            return False
        
        day_names = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        day_name = day_names[target_date.weekday()]
        
        return day_name in week_off_config
    
    async def _log_processing_step(
        self,
        roster_submission_id: UUID,
        step: str,
        message: str,
        level: str,
        context_data: Optional[Dict[str, Any]] = None
    ):
        """Log a processing step"""
        log_entry = RosterProcessingLog(
            roster_submission_id=roster_submission_id,
            step=step,
            message=message,
            level=level,
            context_data=context_data
        )
        
        self.db.add(log_entry)
        # Note: Don't commit here, let the calling method handle commits