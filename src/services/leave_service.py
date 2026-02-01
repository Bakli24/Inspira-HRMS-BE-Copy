from datetime import date, datetime, timedelta
import html
from uuid import UUID

from sqlalchemy import and_, cast, extract, func, or_, select, String
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.employee import Employee
from src.models.leave import (
    Holiday,
    HolidayCategory,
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

    # Mapping for Oracle Work Locations to States as per requirements
    # These are used to resolve "location_id" field in bulk upload if provided as a city name
    ORACLE_CITY_TO_STATES_MAP = {
        "EAST SIANG": ["Arunachal Pradesh"],
        "ITANAGAR": ["Arunachal Pradesh"],
        "GANGTOK": ["Assam", "Sikkim"],
        "GUWAHATI": ["Assam", "Sikkim"],
        "GAYA": ["Bihar", "Jharkhand"],
        "PATNA": ["Bihar", "Jharkhand"],
        "RANCHI": ["Bihar", "Jharkhand"],
        "DEHRADUN": ["Delhi", "Chandigarh", "Haryana", "Uttarakhand"],
        "JHAJJAR": ["Delhi", "Chandigarh", "Haryana", "Uttarakhand"],
        "NEW DELHI": ["Delhi", "Chandigarh", "Haryana", "Uttarakhand"],
        "DELHI": ["Delhi", "Chandigarh", "Haryana", "Uttarakhand"],
        "NEWDELHI": ["Delhi", "Chandigarh", "Haryana", "Uttarakhand"],
        "AHMEDABAD": ["Gujarat"],
        "JAMMU": ["Jammu and Kashmir"],
        "KARGIL": ["Jammu and Kashmir"],
        "KASHMIR": ["Jammu and Kashmir"],
        "LADAKH": ["Jammu and Kashmir"],
        "LEH": ["Jammu and Kashmir"],
        "SRINAGAR": ["Jammu and Kashmir"],
        "BANGALORE": ["Karnataka"],
        "KOCHI": ["Kerala"],
        "TRIVANDRUM": ["Kerala"],
        "ANDHERI": ["Maharashtra"],
        "PUNE": ["Maharashtra"],
        "VASHI": ["Maharashtra"],
        "IMPHAL": ["Manipur", "Nagaland"],
        "KOHIMA": ["Manipur", "Nagaland"],
        "BHUBANESHWAR": ["Odisha"],
        "JAIPUR": ["Rajasthan"],
        "JODHPUR": ["Rajasthan"],
        "CHENNAI": ["Tamil Nadu"],
        "CHENNAI OFFICE LOCATION": ["Tamil Nadu"],
        "COIMBATORE": ["Tamil Nadu"],
        "HYDERABAD": ["Telangana"],
        "AGRA": ["Uttar Pradesh"],
        "GORAKHPUR": ["Uttar Pradesh"],
        "LUCKNOW": ["Uttar Pradesh"],
        "MEERUT": ["Uttar Pradesh"],
        "KOLKATA": ["West Bengal"],
    }

    INDIAN_STATES = [
        "Andaman and Nicobar", "Arunachal Pradesh", "Assam", "Bihar", "Chandigarh", "Delhi", "Gujarat",
        "Haryana", "Jammu and Kashmir", "Jharkhand", "Karnataka", "Kerala",
        "Madhya Pradesh", "Maharashtra", "Manipur", "Nagaland", "Odisha",
        "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
        "Uttar Pradesh", "Uttarakhand", "West Bengal"
    ]

    INTERNATIONAL_COUNTRIES = [
        "Kenya", "Oman", "Philippines", "Saudi Arabia", 
        "Singapore", "United Arab Emirates", "United States"
    ]

    STATE_GROUPS = {
        "DELHI": ["Delhi", "Chandigarh", "Haryana", "Uttarakhand"],
        "MANIPUR": ["Manipur", "Nagaland"],
        "ASSAM": ["Assam", "Sikkim"],
        "BIHAR": ["Bihar", "Jharkhand"],
    }

    STATE_ALIASES = {
        "J&K": "Jammu and Kashmir",
        "JAMMU & KASHMIR": "Jammu and Kashmir",
        "NEW DELHI": "Delhi",
    }

    def __init__(self, db: AsyncSession):
        super().__init__(db, LeaveApplication)
        self.db = db  # Keep for backward compatibility

    # Holiday Management
    async def create_holiday(self, holiday_data: HolidayCreate, created_by_id: UUID) -> Holiday:
        """Create a new holiday"""
        holiday = Holiday(
            name=html.unescape(holiday_data.name),
            description=html.unescape(holiday_data.description) if holiday_data.description else None,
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

        # Trigger retroactive comp-off credits for employees who worked on this date
        try:
            from src.services.compoff_service import CompOffService
            compoff_service = CompOffService(self.db)
            await compoff_service.process_retroactive_holiday_credits(
                holiday.holiday_date, holiday.state
            )
        except Exception as e:
            print(f"⚠️ Error triggering retroactive comp-off credits: {e}")

        return holiday

    async def bulk_create_holidays(
        self, holiday_data: HolidayBulkCreate, created_by_id: UUID
    ) -> list[Holiday]:
        """Bulk create or update holidays with city-to-state mapping and state merging"""
        holidays_processed = []
        current_year = date.today().year

        # 0. Validate that all holidays are for the current year
        for data in holiday_data.holidays:
            # Unescape early
            data.name = html.unescape(data.name)
            if data.description:
                data.description = html.unescape(data.description)
                
            if data.holiday_date.year != current_year:
                raise ValueError(
                    f"Holiday '{data.name}' date {data.holiday_date} is not in the current year ({current_year}). "
                    "Holidays can only be uploaded for the present year."
                )

        # 1. Resolve and Expand States
        for data in holiday_data.holidays:
            resolved_states = set()
            
            # Combine location_id (if it's a state/city) and state field
            raw_sources = []
            if data.location_id:
                raw_sources.append(data.location_id)
            if data.state:
                raw_sources.extend(data.state if isinstance(data.state, list) else [data.state])

            if not raw_sources:
                # Requirement: If no state mentioned, apply to all Indian states
                resolved_states.update(self.INDIAN_STATES)
            else:
                for source in raw_sources:
                    if not source: continue
                    
                    # Normalize HTML entities and split (handle multiple states in one string)
                    source_str = str(source).replace('&amp;', '&').replace('&amp', '&')
                    parts = [p.strip() for p in source_str.replace(',', ';').split(';')]
                    for part in parts:
                        p_upper = part.upper()
                        
                        # Check for "ALL" or "INDIA"
                        if p_upper in ["ALL", "INDIA", "PAN INDIA"]:
                            resolved_states.update(self.INDIAN_STATES)
                            continue

                        # Check City-to-State Map first
                        if p_upper in self.ORACLE_CITY_TO_STATES_MAP:
                            resolved_states.update(self.ORACLE_CITY_TO_STATES_MAP[p_upper])
                            continue

                        # Check Aliases (e.g., J&K)
                        if p_upper in self.STATE_ALIASES:
                            part = self.STATE_ALIASES[p_upper]
                            p_upper = part.upper()
                        
                        # Check Groups
                        if p_upper in self.STATE_GROUPS:
                            resolved_states.update(self.STATE_GROUPS[p_upper])
                        else:
                            # Validate spelling against recognized Indian states or international countries
                            # Case-insensitive lookup to find canonical name
                            match = next((s for s in self.INDIAN_STATES if s.upper() == p_upper), None)
                            if not match:
                                match = next((c for c in self.INTERNATIONAL_COUNTRIES if c.upper() == p_upper), None)
                            
                            if match:
                                resolved_states.add(match)
                            else:
                                raise ValueError(
                                    f"Unrecognized state or country name: '{part}'. "
                                    "Please check spelling or use a recognized name."
                                )

            # Store resolved/expanded states back
            data.state = list(resolved_states)

        # 2. Group by Name and Date to handle state merging
        grouped_holidays = {}
        for data in holiday_data.holidays:
            key = (data.name, data.holiday_date)
            if key not in grouped_holidays:
                grouped_holidays[key] = data
            else:
                # Merge states for duplicates
                existing = grouped_holidays[key]
                combined_states = set(existing.state) | set(data.state)
                existing.state = list(combined_states)
                # Keep the most "strict" type/category if they differ? 
                # (User said duplicates have different states, assuming other fields are same)

        # 3. Apply to Database
        for key, data in grouped_holidays.items():
            name, h_date = key
            
            # Upsert check: name and date
            existing_query = select(Holiday).where(
                and_(
                    Holiday.name == name,
                    Holiday.holiday_date == h_date
                )
            )
            existing_result = await self.db.execute(existing_query)
            holiday = existing_result.scalar_one_or_none()

            if holiday:
                # Update existing
                holiday.description = html.unescape(data.description) if data.description else None
                holiday.type = data.type
                holiday.category = data.category
                holiday.state = list(set(holiday.state) | set(data.state))
                holiday.is_active = data.is_active
                holiday.is_recurring = data.is_recurring
                holiday.updated_by_id = created_by_id
            else:
                # Create new
                holiday = Holiday(
                    name=name,
                    description=data.description,
                    holiday_date=h_date,
                    type=data.type,
                    category=data.category,
                    state=data.state,
                    is_active=data.is_active,
                    is_recurring=data.is_recurring,
                    created_by_id=created_by_id,
                )
                self.db.add(holiday)
            
            holidays_processed.append(holiday)

        await self.db.commit()
        for h in holidays_processed:
            await self.db.refresh(h)
            
            # Trigger retroactive comp-off credits for each holiday
            try:
                from src.services.compoff_service import CompOffService
                compoff_service = CompOffService(self.db)
                await compoff_service.process_retroactive_holiday_credits(
                    h.holiday_date, h.state
                )
            except Exception as e:
                print(f"⚠️ Error triggering retroactive comp-off credits for {h.name}: {e}")
                
        return holidays_processed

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

        # Region-based filtering: check if state array contains the specified state or country
        query_state = state
        if not query_state and location_id:
            # Fetch location state and country name
            loc_query = select(Location, Country.name.label("country_name")).join(
                Country, Location.country_id == Country.id
            ).where(Location.id == location_id)
            loc_result = await self.db.execute(loc_query)
            loc_row = loc_result.first()
            
            if loc_row:
                loc_obj, country_name = loc_row
                # If country is India, use state. Otherwise use country name if it's international.
                if country_name == "India":
                    query_state = loc_obj.state
                elif country_name in self.INTERNATIONAL_COUNTRIES:
                    query_state = country_name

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
        # Fetch employee and their locations
        employee_result = await self.db.execute(
            select(Employee)
            .options(
                selectinload(Employee.base_location),
                selectinload(Employee.work_location)
            )
            .where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()
        if not employee:
            return []

        # Get state or country from work_location (Primary) or base_location (Fallback)
        location = employee.work_location or employee.base_location
        employee_target_name = None
        
        if location:
            # We need to check the country of the location
            loc_country_query = select(Country.name).where(Country.id == location.country_id)
            loc_country_res = await self.db.execute(loc_country_query)
            country_name = loc_country_res.scalar_one_or_none()
            
            if country_name == "India":
                employee_target_name = location.state
            elif country_name in self.INTERNATIONAL_COUNTRIES:
                employee_target_name = country_name

        # Build query for national (state is empty) or matching regional holidays
        conditions = [Holiday.is_active == True]
        if year:
            conditions.append(extract("year", Holiday.holiday_date) == year)
        else:
            conditions.append(extract("year", Holiday.holiday_date) == date.today().year)

        # Filter: Either state is empty (National) OR state contains employee's state/country
        if employee_target_name:
            conditions.append(
                or_(
                    func.cardinality(Holiday.state) == 0,
                    Holiday.state.any(employee_target_name)
                )
            )
        else:
            # If no state/country known for employee, only return national holidays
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

        # Trigger retroactive comp-off credits (in case date or states changed)
        try:
            from src.services.compoff_service import CompOffService
            compoff_service = CompOffService(self.db)
            await compoff_service.process_retroactive_holiday_credits(
                holiday.holiday_date, holiday.state
            )
        except Exception as e:
            print(f"⚠️ Error triggering retroactive comp-off credits: {e}")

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

        # Regional filtering based on employee or location state/country
        if location_id:
            # Fetch location state and country name
            loc_query = select(Location, Country.name.label("country_name")).join(
                Country, Location.country_id == Country.id
            ).where(Location.id == location_id)
            loc_result = await self.db.execute(loc_query)
            loc_row = loc_result.first()
            
            if loc_row:
                loc_obj, country_name = loc_row
                target_name = None
                if country_name == "India":
                    target_name = loc_obj.state
                elif country_name in self.INTERNATIONAL_COUNTRIES:
                    target_name = country_name
                
                if target_name:
                    query = query.where(
                        or_(
                            func.cardinality(Holiday.state) == 0,
                            Holiday.state.any(target_name)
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
        manager_id: UUID | None = None, # Added manager_id for team filtering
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
        elif manager_id:
            # Filter for manager's team or delegated teams
            from src.models.delegation import Delegation
            from src.core.enums import ModuleEnum
            
            # Subquery for delegators
            current_time = datetime.utcnow()
            delegator_subquery = select(Delegation.delegator_id).where(
                and_(
                    Delegation.delegate_id == manager_id,
                    Delegation.module == ModuleEnum.LEAVES,
                    Delegation.is_active == True,
                    Delegation.start_date <= current_time,
                    or_(
                        Delegation.end_date.is_(None),
                        Delegation.end_date >= current_time
                    )
                )
            )
            
            # Join with Employee to check manager_l1_id
            query = query.join(Employee, LeaveApplication.employee_id == Employee.id)
            conditions.append(
                or_(
                    Employee.manager_l1_id == manager_id,
                    Employee.manager_l1_id.in_(delegator_subquery)
                )
            )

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
