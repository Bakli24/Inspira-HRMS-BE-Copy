from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, cast, extract, func, or_, select, String
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.employee import Employee
from src.models.leave import (
    Holiday,
    HolidayType,
    LeaveApplication,
    LeaveBalance,
    LeaveStatus,
    LeaveType,
)
from src.models.location import Location
from src.schemas.leave_schemas import (
    HolidayCreate,
    HolidayUpdate,
    LeaveApplicationApproval,
    LeaveApplicationCreate,
    LeaveBalanceCreate,
    LeaveBalanceUpdate,
    HolidayBulkCreate,
)
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class LeaveService(BaseService[LeaveApplication]):
    """Service layer for leave management operations"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, LeaveApplication)
        self.db = db  # Keep for backward compatibility

    # Holiday Management
    async def create_holiday(self, holiday_data: HolidayCreate, created_by_id: UUID) -> Holiday:
        """Create a new holiday"""
        holiday = Holiday(
            name=holiday_data.name,
            description=holiday_data.description,
            holiday_date=holiday_data.holiday_date,
            type=holiday_data.type,
            state=holiday_data.state,  # Use state array instead of location_id
            is_active=holiday_data.is_active,
            is_recurring=holiday_data.is_recurring,
            created_by_id=created_by_id,
        )

        self.db.add(holiday)
        await self.db.commit()
        await self.db.refresh(holiday)
        return holiday

    async def bulk_create_holidays(
        self, holiday_data: HolidayBulkCreate, created_by_id: UUID
    ) -> list[Holiday]:
        """Bulk create or update holidays"""
        holidays = []
        
        # Determine which location_ids are actual UUIDs vs state names
        actual_uuid_ids = []
        for data in holiday_data.holidays:
            if data.location_id:
                try:
                    actual_uuid_ids.append(UUID(data.location_id))
                except (ValueError, AttributeError):
                    # Not a UUID, treat as state string directly
                    pass

        location_map = {}
        if actual_uuid_ids:
            loc_result = await self.db.execute(select(Location).where(Location.id.in_(actual_uuid_ids)))
            location_map = {str(loc.id): loc.state for loc in loc_result.scalars().all()}

        for data in holiday_data.holidays:
            # Resolve state from location_id
            final_states = list(data.state)
            if data.location_id:
                if data.location_id in location_map:
                    loc_state = location_map[data.location_id]
                    if loc_state not in final_states:
                        final_states.append(loc_state)
                else:
                    # Treat location_id itself as a state string if not a found UUID
                    if data.location_id not in final_states:
                        final_states.append(data.location_id)

            # Basic upsert check: name and date
            existing_query = select(Holiday).where(
                and_(
                    Holiday.name == data.name,
                    Holiday.holiday_date == data.holiday_date
                )
            )
            existing_result = await self.db.execute(existing_query)
            holiday = existing_result.scalar_one_or_none()

            if holiday:
                # Update existing
                holiday.description = data.description
                holiday.type = data.type
                holiday.state = final_states
                holiday.is_active = data.is_active
                holiday.is_recurring = data.is_recurring
                holiday.updated_by_id = created_by_id
            else:
                # Create new
                holiday = Holiday(
                    name=data.name,
                    description=data.description,
                    holiday_date=data.holiday_date,
                    type=data.type,
                    state=final_states,
                    is_active=data.is_active,
                    is_recurring=data.is_recurring,
                    created_by_id=created_by_id,
                )
                self.db.add(holiday)
            
            holidays.append(holiday)

        await self.db.commit()
        for holiday in holidays:
            await self.db.refresh(holiday)
        return holidays

    async def get_holiday(self, holiday_id: UUID) -> Holiday | None:
        """Get holiday by ID"""
        result = await self.db.execute(
            select(Holiday)
            .options(selectinload(Holiday.created_by))
            .where(Holiday.holiday_id == holiday_id)
        )
        return result.scalar_one_or_none()

    async def get_holidays(
        self,
        year: int | None = None,
        month: int | None = None,
        holiday_type: HolidayType | None = None,
        location_id: UUID | None = None,
        state: str | None = None,
        is_active: bool | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> tuple[list[Holiday], int]:
        """Get holidays with filtering"""
        query = select(Holiday).options(selectinload(Holiday.created_by))

        # Apply filters
        conditions = []

        if year:
            conditions.append(extract("year", Holiday.holiday_date) == year)

        if month:
            conditions.append(extract("month", Holiday.holiday_date) == month)

        if holiday_type:
            conditions.append(Holiday.type == holiday_type)

        # Region-based filtering: check if state array contains the specified state
        query_state = state
        if not query_state and location_id:
            # Fetch location state
            loc_result = await self.db.execute(select(Location.state).where(Location.id == location_id))
            query_state = loc_result.scalar_one_or_none()

        if query_state:
            conditions.append(
                or_(
                    func.cardinality(Holiday.state) == 0,
                    Holiday.state.any(query_state)
                )
            )

        if is_active is not None:
            conditions.append(Holiday.is_active == is_active)

        # Apply state filtering if state is provided
        # Note: 'state' parameter is not in the method signature but used in get_holidays view
        # We should use any() for ARRAY filtering in postgres
        # (Actually Holiday.state.any() is the correct expression for ARRAY columns)

        if conditions:
            query = query.where(and_(*conditions))

        # Get total count
        count_query = select(func.count(Holiday.holiday_id))
        if conditions:
            count_query = count_query.where(and_(*conditions))

        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # Get paginated results
        query = query.order_by(Holiday.holiday_date.desc()).offset(skip).limit(limit)
        result = await self.db.execute(query)
        holidays = result.scalars().all()

        return list(holidays), total

    async def get_holidays_for_employee(
        self, employee_id: UUID, year: int | None = None
    ) -> list[Holiday]:
        """Get holidays relevant for a specific employee based on their location state"""
        # Fetch employee and their location
        employee_result = await self.db.execute(
            select(Employee)
            .options(selectinload(Employee.base_location))
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()
        if not employee:
            return []

        # Get state from base_location or work_location
        location = employee.base_location or employee.work_location
        employee_state = location.state if location else None

        # Build query for national (state is empty) or matching regional holidays
        conditions = [Holiday.is_active == True]
        if year:
            conditions.append(extract("year", Holiday.holiday_date) == year)
        else:
            conditions.append(extract("year", Holiday.holiday_date) == date.today().year)

        # Filter: Either state is empty (National) OR state contains employee's state
        if employee_state:
            conditions.append(
                or_(
                    func.cardinality(Holiday.state) == 0,
                    Holiday.state.any(employee_state)
                )
            )
        else:
            # If no state known for employee, only return national holidays
            conditions.append(func.cardinality(Holiday.state) == 0)

        query = select(Holiday).where(and_(*conditions)).order_by(Holiday.holiday_date)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def update_holiday(
        self, holiday_id: UUID, holiday_data: HolidayUpdate, updated_by_id: UUID
    ) -> Holiday | None:
        """Update holiday"""
        holiday = await self.get_holiday(holiday_id)
        if not holiday:
            return None

        # Update fields
        update_data = holiday_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            if field == "location_id" and value:
                value = UUID(value)
            setattr(holiday, field, value)

        holiday.updated_by_id = updated_by_id
        await self.db.commit()
        await self.db.refresh(holiday)
        return holiday

    async def delete_holiday(self, holiday_id: UUID) -> bool:
        """Soft delete holiday"""
        holiday = await self.get_holiday(holiday_id)
        if not holiday:
            return False

        holiday.is_active = False
        await self.db.commit()
        return True

    async def get_upcoming_holidays(
        self, location_id: UUID | None = None, days_ahead: int = 30
    ) -> list[Holiday]:
        """Get upcoming holidays"""
        end_date = date.today() + timedelta(days=days_ahead)

        query = select(Holiday).where(
            and_(
                Holiday.holiday_date >= date.today(),
                Holiday.holiday_date <= end_date,
                Holiday.is_active == True,
            )
        )

        # Regional filtering based on employee or location state
        if location_id:
            # Fetch location state
            location_result = await self.db.execute(
                select(Location.state).where(Location.id == location_id)
            )
            loc_state = location_result.scalar_one_or_none()
            if loc_state:
                query = query.where(
                    or_(
                        func.cardinality(Holiday.state) == 0,
                        Holiday.state.any(loc_state)
                    )
                )

        result = await self.db.execute(query.order_by(Holiday.holiday_date))
        return list(result.scalars().all())

    # Leave Balance Management
    async def create_leave_balance(self, balance_data: LeaveBalanceCreate) -> LeaveBalance:
        """Create leave balance"""
        balance = LeaveBalance(
            employee_id=UUID(balance_data.employee_id),
            leave_type_id=UUID(balance_data.leave_type_id),
            year=balance_data.year,
            total_entitled=balance_data.total_entitled,
            used=balance_data.used,
            available=balance_data.available,
            carried_forward=balance_data.carried_forward,
        )

        self.db.add(balance)
        await self.db.commit()
        await self.db.refresh(balance)
        return balance

    async def get_employee_leave_balances(
        self, employee_id: UUID, year: int | None = None
    ) -> list[LeaveBalance]:
        """Get leave balances for employee"""
        query = select(LeaveBalance).where(
            and_(LeaveBalance.employee_id == employee_id, LeaveBalance.is_active == True)
        )

        if year:
            query = query.where(LeaveBalance.year == year)
        else:
            # Default to current year
            query = query.where(LeaveBalance.year == datetime.now().year)

        result = await self.db.execute(query.order_by(LeaveBalance.leave_type_id))
        return list(result.scalars().all())

    async def update_leave_balance(
        self, balance_id: UUID, balance_data: LeaveBalanceUpdate
    ) -> LeaveBalance | None:
        """Update leave balance"""
        result = await self.db.execute(select(LeaveBalance).where(LeaveBalance.id == balance_id))
        balance = result.scalar_one_or_none()

        if not balance:
            return None

        # Update fields
        update_data = balance_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(balance, field, value)

        await self.db.commit()
        await self.db.refresh(balance)
        return balance

    async def initialize_employee_leave_balances(
        self, employee_id: UUID, year: int, leave_policies: dict[LeaveType, float]
    ) -> list[LeaveBalance]:
        """Initialize leave balances for new employee or new year"""
        balances = []

        for leave_type, entitled_days in leave_policies.items():
            balance = LeaveBalance(
                employee_id=employee_id,
                leave_type_id=leave_type,
                year=year,
                total_entitled=entitled_days,
                used=0.0,
                available=entitled_days,
                carried_forward=0.0,
            )
            balances.append(balance)
            self.db.add(balance)

        await self.db.commit()
        return balances

    # Leave Application Management
    async def create_leave_application(
        self, employee_id: UUID, application_data: LeaveApplicationCreate
    ) -> LeaveApplication:
        """Create leave application with validation"""

        # ADD VALIDATION
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        start_date, end_date = validate.validate_date_range(
            application_data.start_date,
            application_data.end_date,
            max_days=30,  # Maximum 30 days leave at once
        )

        # Calculate working days (simplified - excludes weekends and holidays)
        working_days = await self._calculate_working_days(start_date, end_date, employee_id)

        if application_data.is_half_day:
            working_days = 0.5

        total_days = (end_date - start_date).days + 1

        application = LeaveApplication(
            employee_id=employee_id,
            leave_type_id=UUID(application_data.leave_type_id),
            start_date=start_date,
            end_date=end_date,
            total_days=total_days,
            working_days=working_days,
            reason=application_data.reason,
            emergency_contact=application_data.emergency_contact,
            is_half_day=application_data.is_half_day,
            status=LeaveStatus.PENDING,
        )

        self.db.add(application)
        await self.db.commit()
        await self.db.refresh(application)

        return application

    async def get_leave_application(self, application_id: UUID) -> LeaveApplication | None:
        """Get leave application by ID"""
        result = await self.db.execute(
            select(LeaveApplication)
            .options(
                selectinload(LeaveApplication.employee),
                selectinload(LeaveApplication.reviewed_by),
                selectinload(LeaveApplication.hr_approved_by),
            )
            .where(LeaveApplication.id == application_id)
        )
        return result.scalar_one_or_none()

    async def get_leave_applications(
        self,
        employee_id: UUID | None = None,
        leave_type: LeaveType | None = None,
        status: LeaveStatus | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
        year: int | None = None,
        skip: int = 0,
        limit: int = 100,
    ) -> tuple[list[LeaveApplication], int]:
        """Get leave applications with filtering"""
        query = select(LeaveApplication).options(
            selectinload(LeaveApplication.employee),
            selectinload(LeaveApplication.reviewed_by),
            selectinload(LeaveApplication.hr_approved_by),
        )

        # Apply filters
        conditions = []

        if employee_id:
            conditions.append(LeaveApplication.employee_id == employee_id)

        if leave_type:
            conditions.append(LeaveApplication.leave_type == leave_type)

        if status:
            conditions.append(LeaveApplication.status == status)

        if start_date:
            conditions.append(LeaveApplication.start_date >= start_date)

        if end_date:
            conditions.append(LeaveApplication.end_date <= end_date)

        if year:
            conditions.append(extract("year", LeaveApplication.start_date) == year)

        conditions.append(LeaveApplication.is_active == True)

        if conditions:
            query = query.where(and_(*conditions))

        # Get total count
        count_query = select(func.count(LeaveApplication.id))
        if conditions:
            count_query = count_query.where(and_(*conditions))

        total_result = await self.db.execute(count_query)
        total = total_result.scalar()

        # Get paginated results - sort by start_date descending (latest leave dates first)
        # Multiple sorts to ensure proper ordering: first by start_date desc, then by applied_on desc
        query = query.order_by(
            LeaveApplication.start_date.desc(),
            LeaveApplication.applied_on.desc()
        ).offset(skip).limit(limit)
        result = await self.db.execute(query)
        applications = result.scalars().all()

        return list(applications), total

    async def approve_leave_application(
        self,
        application_id: UUID,
        approval_data: LeaveApplicationApproval,
        reviewer_id: UUID,
        is_hr_approval: bool = False,
    ) -> LeaveApplication | None:
        """Approve or reject leave application"""
        application = await self.get_leave_application(application_id)
        if not application:
            return None

        if is_hr_approval:
            application.hr_approved_by_id = reviewer_id
            application.hr_approved_on = datetime.now()
            application.hr_comments = approval_data.comments
        else:
            application.reviewed_by_id = reviewer_id
            application.reviewed_on = datetime.now()
            application.reviewer_comments = approval_data.comments

        application.status = approval_data.status

        # If approved, update leave balance
        if approval_data.status == LeaveStatus.APPROVED:
            await self._update_leave_balance_on_approval(application)

        await self.db.commit()
        await self.db.refresh(application)
        return application

    async def cancel_leave_application(
        self, application_id: UUID, employee_id: UUID
    ) -> LeaveApplication | None:
        """Cancel leave application (employee action)"""
        application = await self.get_leave_application(application_id)
        if not application or application.employee_id != employee_id:
            return None

        if application.status not in [LeaveStatus.PENDING, LeaveStatus.APPROVED]:
            return None  # Can only cancel pending or approved applications

        # If was approved, restore leave balance
        if application.status == LeaveStatus.APPROVED:
            await self._restore_leave_balance_on_cancellation(application)

        application.status = LeaveStatus.CANCELLED
        await self.db.commit()
        await self.db.refresh(application)
        return application

    # Helper methods
    async def _calculate_working_days(
        self, start_date: date, end_date: date, employee_id: UUID
    ) -> float:
        """Calculate working days excluding weekends and holidays"""
        # Get employee's location to check location-specific holidays
        employee_result = await self.db.execute(select(Employee).where(Employee.id == employee_id))
        employee = employee_result.scalar_one_or_none()

        # Get holidays in the date range
        holidays_query = select(Holiday.holiday_date).where(
            and_(
                Holiday.holiday_date >= start_date,
                Holiday.holiday_date <= end_date,
                Holiday.is_active == True,
                # TODO: Add proper state-based filtering when employee location is available
            )
        )

        holidays_result = await self.db.execute(holidays_query)
        holiday_dates = set(holidays_result.scalars().all())

        # Calculate working days
        working_days = 0.0
        current_date = start_date

        while current_date <= end_date:
            # Skip weekends (Saturday=5, Sunday=6)
            if current_date.weekday() < 5:  # Monday=0, Friday=4
                # Skip holidays
                if current_date not in holiday_dates:
                    working_days += 1.0

            current_date += timedelta(days=1)

        return working_days

    async def _update_leave_balance_on_approval(self, application: LeaveApplication):
        """Update leave balance when application is approved"""
        # Get current balance
        balance_result = await self.db.execute(
            select(LeaveBalance).where(
                and_(
                    LeaveBalance.employee_id == application.employee_id,
                    LeaveBalance.leave_type_id == application.leave_type_id,
                    LeaveBalance.year == application.start_date.year,
                )
            )
        )
        balance = balance_result.scalar_one_or_none()

        if balance:
            balance.used += application.working_days
            balance.available = max(0, balance.available - application.working_days)
            await self.db.commit()

    async def _restore_leave_balance_on_cancellation(self, application: LeaveApplication):
        """Restore leave balance when approved application is cancelled"""
        # Get current balance
        balance_result = await self.db.execute(
            select(LeaveBalance).where(
                and_(
                    LeaveBalance.employee_id == application.employee_id,
                    LeaveBalance.leave_type_id == application.leave_type_id,
                    LeaveBalance.year == application.start_date.year,
                )
            )
        )
        balance = balance_result.scalar_one_or_none()

        if balance:
            balance.used = max(0, balance.used - application.working_days)
            balance.available += application.working_days
            await self.db.commit()

    # Statistics and reporting
    async def get_leave_statistics(
        self, year: int | None = None, employee_id: UUID | None = None
    ) -> dict:
        """Get leave statistics"""
        if not year:
            year = datetime.now().year

        conditions = [extract("year", LeaveApplication.start_date) == year]
        if employee_id:
            conditions.append(LeaveApplication.employee_id == employee_id)

        # Get application counts by status
        stats_query = (
            select(
                LeaveApplication.status,
                func.count(LeaveApplication.id).label("count"),
                func.sum(LeaveApplication.working_days).label("total_days"),
            )
            .where(and_(*conditions))
            .group_by(LeaveApplication.status)
        )

        stats_result = await self.db.execute(stats_query)
        stats = stats_result.all()

        # Get applications by type
        type_query = (
            select(
                LeaveApplication.leave_type_id,
                func.count(LeaveApplication.id).label("count"),
                func.sum(LeaveApplication.working_days).label("total_days"),
            )
            .where(and_(*conditions))
            .group_by(LeaveApplication.leave_type_id)
        )

        type_result = await self.db.execute(type_query)
        type_stats = type_result.all()

        return {
            "by_status": {
                stat.status.value: {
                    "count": stat.count,
                    "days": float(stat.total_days or 0),
                }
                for stat in stats
            },
            "by_type": {
                str(stat.leave_type_id): {
                    "count": stat.count,
                    "days": float(stat.total_days or 0),
                }
                for stat in type_stats
            },
        }
