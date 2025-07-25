from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, extract
from sqlalchemy.orm import selectinload
from uuid import UUID

from src.models.leave import Holiday, LeaveApplication, LeaveBalance, HolidayType, LeaveType, LeaveStatus
from src.models.employee import Employee
from src.models.location import Location
from src.schemas.leave_schemas import (
    HolidayCreate, HolidayUpdate, LeaveApplicationCreate, LeaveApplicationUpdate,
    LeaveBalanceCreate, LeaveBalanceUpdate, LeaveApplicationApproval
)


class LeaveService:
    """Service layer for leave management operations"""
    
    def __init__(self, db: AsyncSession):
        self.db = db
    
    # Holiday Management
    async def create_holiday(self, holiday_data: HolidayCreate, created_by_id: UUID) -> Holiday:
        """Create a new holiday"""
        holiday = Holiday(
            name=holiday_data.name,
            description=holiday_data.description,
            holiday_date=holiday_data.holiday_date,
            type=holiday_data.type,
            location_id=UUID(holiday_data.location_id) if holiday_data.location_id else None,
            is_active=holiday_data.is_active,
            is_recurring=holiday_data.is_recurring,
            created_by_id=created_by_id
        )
        
        self.db.add(holiday)
        await self.db.commit()
        await self.db.refresh(holiday)
        return holiday
    
    async def get_holiday(self, holiday_id: UUID) -> Optional[Holiday]:
        """Get holiday by ID"""
        result = await self.db.execute(
            select(Holiday)
            .options(selectinload(Holiday.location), selectinload(Holiday.created_by))
            .where(Holiday.holiday_id == holiday_id)
        )
        return result.scalar_one_or_none()
    
    async def get_holidays(
        self, 
        year: Optional[int] = None,
        month: Optional[int] = None,
        holiday_type: Optional[HolidayType] = None,
        location_id: Optional[UUID] = None,
        is_active: Optional[bool] = None,
        skip: int = 0,
        limit: int = 100
    ) -> Tuple[List[Holiday], int]:
        """Get holidays with filtering"""
        query = select(Holiday).options(
            selectinload(Holiday.location),
            selectinload(Holiday.created_by)
        )
        
        # Apply filters
        conditions = []
        
        if year:
            conditions.append(extract('year', Holiday.holiday_date) == year)
        
        if month:
            conditions.append(extract('month', Holiday.holiday_date) == month)
        
        if holiday_type:
            conditions.append(Holiday.type == holiday_type)
        
        if location_id:
            conditions.append(Holiday.location_id == location_id)
        
        if is_active is not None:
            conditions.append(Holiday.is_active == is_active)
        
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
    
    async def update_holiday(
        self, 
        holiday_id: UUID, 
        holiday_data: HolidayUpdate, 
        updated_by_id: UUID
    ) -> Optional[Holiday]:
        """Update holiday"""
        holiday = await self.get_holiday(holiday_id)
        if not holiday:
            return None
        
        # Update fields
        update_data = holiday_data.dict(exclude_unset=True)
        for field, value in update_data.items():
            if field == 'location_id' and value:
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
        self, 
        location_id: Optional[UUID] = None, 
        days_ahead: int = 30
    ) -> List[Holiday]:
        """Get upcoming holidays"""
        end_date = date.today() + timedelta(days=days_ahead)
        
        query = select(Holiday).options(selectinload(Holiday.location)).where(
            and_(
                Holiday.holiday_date >= date.today(),
                Holiday.holiday_date <= end_date,
                Holiday.is_active == True
            )
        )
        
        # Include company-wide and location-specific holidays
        if location_id:
            query = query.where(
                or_(
                    Holiday.location_id.is_(None),  # Company-wide
                    Holiday.location_id == location_id  # Location-specific
                )
            )
        else:
            query = query.where(Holiday.location_id.is_(None))  # Only company-wide
        
        result = await self.db.execute(query.order_by(Holiday.holiday_date))
        return list(result.scalars().all())
    
    # Leave Balance Management
    async def create_leave_balance(self, balance_data: LeaveBalanceCreate) -> LeaveBalance:
        """Create leave balance"""
        balance = LeaveBalance(
            employee_id=UUID(balance_data.employee_id),
            leave_type=balance_data.leave_type,
            year=balance_data.year,
            total_entitled=balance_data.total_entitled,
            used=balance_data.used,
            available=balance_data.available,
            carried_forward=balance_data.carried_forward
        )
        
        self.db.add(balance)
        await self.db.commit()
        await self.db.refresh(balance)
        return balance
    
    async def get_employee_leave_balances(
        self, 
        employee_id: UUID, 
        year: Optional[int] = None
    ) -> List[LeaveBalance]:
        """Get leave balances for employee"""
        query = select(LeaveBalance).where(
            and_(
                LeaveBalance.employee_id == employee_id,
                LeaveBalance.is_active == True
            )
        )
        
        if year:
            query = query.where(LeaveBalance.year == year)
        else:
            # Default to current year
            query = query.where(LeaveBalance.year == datetime.now().year)
        
        result = await self.db.execute(query.order_by(LeaveBalance.leave_type))
        return list(result.scalars().all())
    
    async def update_leave_balance(
        self, 
        balance_id: UUID, 
        balance_data: LeaveBalanceUpdate
    ) -> Optional[LeaveBalance]:
        """Update leave balance"""
        result = await self.db.execute(
            select(LeaveBalance).where(LeaveBalance.id == balance_id)
        )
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
        self, 
        employee_id: UUID, 
        year: int,
        leave_policies: Dict[LeaveType, float]
    ) -> List[LeaveBalance]:
        """Initialize leave balances for new employee or new year"""
        balances = []
        
        for leave_type, entitled_days in leave_policies.items():
            balance = LeaveBalance(
                employee_id=employee_id,
                leave_type=leave_type,
                year=year,
                total_entitled=entitled_days,
                used=0.0,
                available=entitled_days,
                carried_forward=0.0
            )
            balances.append(balance)
            self.db.add(balance)
        
        await self.db.commit()
        return balances
    
    # Leave Application Management
    async def create_leave_application(
        self, 
        employee_id: UUID, 
        application_data: LeaveApplicationCreate
    ) -> LeaveApplication:
        """Create leave application"""
        # Calculate working days (simplified - excludes weekends and holidays)
        working_days = await self._calculate_working_days(
            application_data.start_date,
            application_data.end_date,
            employee_id
        )
        
        if application_data.is_half_day:
            working_days = 0.5
        
        total_days = (application_data.end_date - application_data.start_date).days + 1
        
        application = LeaveApplication(
            employee_id=employee_id,
            leave_type=application_data.leave_type,
            start_date=application_data.start_date,
            end_date=application_data.end_date,
            total_days=total_days,
            working_days=working_days,
            reason=application_data.reason,
            emergency_contact=application_data.emergency_contact,
            is_half_day=application_data.is_half_day,
            status=LeaveStatus.PENDING
        )
        
        self.db.add(application)
        await self.db.commit()
        await self.db.refresh(application)
        
        return application
    
    async def get_leave_application(self, application_id: UUID) -> Optional[LeaveApplication]:
        """Get leave application by ID"""
        result = await self.db.execute(
            select(LeaveApplication)
            .options(
                selectinload(LeaveApplication.employee),
                selectinload(LeaveApplication.reviewed_by),
                selectinload(LeaveApplication.hr_approved_by)
            )
            .where(LeaveApplication.id == application_id)
        )
        return result.scalar_one_or_none()
    
    async def get_leave_applications(
        self,
        employee_id: Optional[UUID] = None,
        leave_type: Optional[LeaveType] = None,
        status: Optional[LeaveStatus] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        year: Optional[int] = None,
        skip: int = 0,
        limit: int = 100
    ) -> Tuple[List[LeaveApplication], int]:
        """Get leave applications with filtering"""
        query = select(LeaveApplication).options(
            selectinload(LeaveApplication.employee),
            selectinload(LeaveApplication.reviewed_by),
            selectinload(LeaveApplication.hr_approved_by)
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
            conditions.append(extract('year', LeaveApplication.start_date) == year)
        
        conditions.append(LeaveApplication.is_active == True)
        
        if conditions:
            query = query.where(and_(*conditions))
        
        # Get total count
        count_query = select(func.count(LeaveApplication.id))
        if conditions:
            count_query = count_query.where(and_(*conditions))
        
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()
        
        # Get paginated results
        query = query.order_by(LeaveApplication.applied_on.desc()).offset(skip).limit(limit)
        result = await self.db.execute(query)
        applications = result.scalars().all()
        
        return list(applications), total
    
    async def approve_leave_application(
        self,
        application_id: UUID,
        approval_data: LeaveApplicationApproval,
        reviewer_id: UUID,
        is_hr_approval: bool = False
    ) -> Optional[LeaveApplication]:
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
        self, 
        application_id: UUID, 
        employee_id: UUID
    ) -> Optional[LeaveApplication]:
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
        self, 
        start_date: date, 
        end_date: date, 
        employee_id: UUID
    ) -> float:
        """Calculate working days excluding weekends and holidays"""
        # Get employee's location to check location-specific holidays
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()
        
        # Get holidays in the date range
        holidays_query = select(Holiday.holiday_date).where(
            and_(
                Holiday.holiday_date >= start_date,
                Holiday.holiday_date <= end_date,
                Holiday.is_active == True,
                or_(
                    Holiday.location_id.is_(None),  # Company-wide
                    Holiday.location_id == employee.work_location_id if employee else None
                )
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
                    LeaveBalance.leave_type == application.leave_type,
                    LeaveBalance.year == application.start_date.year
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
                    LeaveBalance.leave_type == application.leave_type,
                    LeaveBalance.year == application.start_date.year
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
        self, 
        year: Optional[int] = None,
        employee_id: Optional[UUID] = None
    ) -> Dict:
        """Get leave statistics"""
        if not year:
            year = datetime.now().year
        
        conditions = [extract('year', LeaveApplication.start_date) == year]
        if employee_id:
            conditions.append(LeaveApplication.employee_id == employee_id)
        
        # Get application counts by status
        stats_query = select(
            LeaveApplication.status,
            func.count(LeaveApplication.id).label('count'),
            func.sum(LeaveApplication.working_days).label('total_days')
        ).where(and_(*conditions)).group_by(LeaveApplication.status)
        
        stats_result = await self.db.execute(stats_query)
        stats = stats_result.all()
        
        # Get applications by type
        type_query = select(
            LeaveApplication.leave_type,
            func.count(LeaveApplication.id).label('count'),
            func.sum(LeaveApplication.working_days).label('total_days')
        ).where(and_(*conditions)).group_by(LeaveApplication.leave_type)
        
        type_result = await self.db.execute(type_query)
        type_stats = type_result.all()
        
        return {
            'by_status': {stat.status.value: {'count': stat.count, 'days': float(stat.total_days or 0)} for stat in stats},
            'by_type': {stat.leave_type.value: {'count': stat.count, 'days': float(stat.total_days or 0)} for stat in type_stats}
        }