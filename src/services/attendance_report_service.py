"""Attendance reporting service with comprehensive business logic - ASYNC VERSION"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, func, or_, select, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased, selectinload

from src.models.attendance_report import (
    DEFAULT_ATTENDANCE_TYPES,
    AttendanceRemarks,
    AttendanceTypeMaster,
    PayrollPeriod,
)
from src.models.compoff import CompoffAvailRequest, CompOffBalance
from src.models.departments import Department
from src.models.employee import Employee
from src.models.location import Location
from src.models.leave import Holiday, HolidayType, LeaveApplication, LeaveStatus
from src.models.punch import AttendanceRecord, PunchRecord
from src.models.regularization import RegularizationReason, RegularizationStatus
from src.models.roster import RosterEntry
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class AttendanceReportService(BaseService[AttendanceRecord]):
    """Service for attendance reporting and data management - FULLY ASYNC"""

    # Class-level flag for lazy initialization (shared across all instances)
    _types_initialized = False

    def __init__(self, db: AsyncSession, read_db: Optional[AsyncSession] = None):
        super().__init__(db, AttendanceRecord)
        self.read_db = read_db or db  # Read database (read replica or fallback to write)

    async def initialize_attendance_types(self) -> None:
        """
        Initialize default attendance types if they don't exist (with lazy initialization)

        Uses class-level caching to ensure initialization happens only once per application lifecycle.
        Thread-safe for async operations - first request initializes, subsequent requests skip.
        """
        # Skip if already initialized (lazy initialization pattern)
        if AttendanceReportService._types_initialized:
            return

        try:
            result = await self.read_db.execute(
                select(func.count()).select_from(AttendanceTypeMaster)
            )
            existing_types = result.scalar()
            if existing_types > 0:
                # Mark as initialized to skip future checks
                AttendanceReportService._types_initialized = True
                return

            # Create default types
            for type_config in DEFAULT_ATTENDANCE_TYPES:
                attendance_type = AttendanceTypeMaster(**type_config)
                self.db.add(attendance_type)

            await self.db.commit()

            # Mark as initialized after successful creation
            AttendanceReportService._types_initialized = True

        except Exception:
            # Table might not exist, skip initialization
            # Don't set _types_initialized to True so it can retry later
            pass

    async def get_attendance_types(self) -> Dict[str, Dict[str, Any]]:
        """Get all attendance type definitions"""
        try:
            result = await self.read_db.execute(
                select(AttendanceTypeMaster)
                .where(AttendanceTypeMaster.is_active == True)
                .order_by(AttendanceTypeMaster.display_order)
            )
            types = result.scalars().all()

            result = {}
            for att_type in types:
                result[att_type.code] = {
                    "label": att_type.label,
                    "description": att_type.description,
                    "is_payable": att_type.is_payable,
                    "affects_present_count": att_type.affects_present_count,
                    "fraction": float(att_type.fraction),
                    "color_code": att_type.color_code,
                }

            return result
        except Exception:
            # Return default types if table doesn't exist
            return {
                "P": {
                    "label": "Present",
                    "is_payable": True,
                    "affects_present_count": True,
                    "fraction": 1.0,
                    "color_code": "#10B981",
                },
                "A": {
                    "label": "Absent",
                    "is_payable": False,
                    "affects_present_count": False,
                    "fraction": 0.0,
                    "color_code": "#EF4444",
                },
                "L": {
                    "label": "Leave",
                    "is_payable": True,
                    "affects_present_count": False,
                    "fraction": 1.0,
                    "color_code": "#3B82F6",
                },
                "0.5P/0.5A": {
                    "label": "Half Day Present / Half Day Absent",
                    "is_payable": True,
                    "affects_present_count": True,
                    "fraction": 0.5,
                    "color_code": "#F59E0B",
                },
                "0.5P/0.5L": {
                    "label": "Half Day Present / Half Day Leave",
                    "is_payable": True,
                    "affects_present_count": True,
                    "fraction": 1.0,
                    "color_code": "#10B981",
                },
                "0.5L": {
                    "label": "Half Day Leave",
                    "is_payable": True,
                    "affects_present_count": False,
                    "fraction": 0.5,
                    "color_code": "#60A5FA",
                },
                "WO": {
                    "label": "Week Off",
                    "is_payable": True,
                    "affects_present_count": False,
                    "fraction": 0.0,
                    "color_code": "#6B7280",
                },
                "CO": {
                    "label": "Comp Off",
                    "is_payable": True,
                    "affects_present_count": False,
                    "fraction": 0.0,
                    "color_code": "#8B5CF6",
                },
            }

    def _get_attendance_code_from_punch(self, punch_record: Optional[PunchRecord], has_half_day_leave: bool = False) -> str:
        """
        Convert punch record to attendance code based on business logic (aligned with punch history)
        - PRESENT (P): Complete punch in-out for >= 8 hours OR approved CLIENT_HOLIDAY regularization
        - HALF_DAY (0.5P/0.5L or 0.5P/0.5A): Punch in-out for 4-7.99 hours
        - ABSENT (A): No punch, incomplete punch, or < 4 hours

        Args:
            punch_record: The punch record to evaluate
            has_half_day_leave: Whether employee has approved half-day leave for this date
        """
        if not punch_record:
            return "A"  # Absent if no punch record

        # PRIORITY 0: CLIENT_HOLIDAY regularization - Always PRESENT regardless of hours
        # Reverting to broader check: holiday OR identical in/out times (00:00 to 00:00)
        is_holiday_override = punch_record.is_holiday or (punch_record.punch_in and punch_record.punch_in == punch_record.punch_out)
        
        if is_holiday_override and punch_record.punch_status == "REGULARIZED":
            return "P"

        if hasattr(punch_record, 'regularization_request') and punch_record.regularization_request:
            reg_request = punch_record.regularization_request
            # Check if it's an approved CLIENT_HOLIDAY regularization
            if (reg_request.reason_code == RegularizationReason.CLIENT_HOLIDAY and
                reg_request.status == RegularizationStatus.APPROVED):
                return "P"

        # Check if both punch in and out exist
        if not punch_record.punch_in or not punch_record.punch_out:
            if has_half_day_leave:
                return "0.5L"
            return "A"  # Incomplete punch is considered absent

        # Calculate total hours
        hours = float(punch_record.total_hours or 0)

        if hours >= 8.0:
            # Business Rule: If employee works 8+ hours, mark as full Present (P)
            # This overrides any half-day leave - working full day cancels the half-day leave
            return "P"  # Present - full day (>= 8 hours, aligned with payroll logic)
        elif hours >= 4.0:
            # Half day (4-6.99 hours) - determine based on leave status
            if has_half_day_leave:
                return "0.5P/0.5L"  # Half day worked + half day leave
            else:
                return "0.5P/0.5A"  # Half day worked + half day absent
        else:
            # If worked < 4 hours but has half-day leave, mark as 0.5L (0.5 leave + 0.5 absent)
            if has_half_day_leave:
                return "0.5L"
            return "A"  # Absent - insufficient hours (< 4 hours)

    async def get_departments_list(self) -> List[str]:
        """Get list of all active departments"""
        departments = []

        # Get departments from the departments table joined with employees
        try:
            result = await self.db.execute(
                text(
                    """
                    SELECT DISTINCT d.name
                    FROM departments d
                    INNER JOIN employees e ON d.id = e.department_id
                    WHERE d.is_active = true
                    ORDER BY d.name
                """
                )
            )
            dept_rows = result.fetchall()
            departments = [row[0] for row in dept_rows if row[0]]
        except Exception as e:
            pass # Removed print statement

        return departments

    async def get_live_attendance_summary(
        self, current_user: Optional[Employee] = None
    ) -> Dict[str, Any]:
        """
        Get today's live attendance status summary with counts
        - HR can see all employees
        - Managers can see only their reportees

        OPTIMIZED: Uses JOINs instead of massive IN clauses for better performance
        """
        from datetime import date as date_type

        today = date_type.today()

        try:
            # Define base employee filter condition based on user role
            employee_filter = Employee.is_active == True

            if current_user:
                if current_user.is_hr or current_user.is_admin:
                    # HR and admin can see all employees - no additional filter
                    pass
                elif current_user.is_manager:
                    # Managers can only see their reportees
                    employee_filter = and_(
                        Employee.is_active == True,
                        Employee.manager_l1_id == current_user.id
                    )
                else:
                    # Regular employees shouldn't access this
                    return {
                        "date": today.isoformat(),
                        "total_staff": 0,
                        "punched_in": 0,
                        "completed": 0,
                        "on_leave": 0,
                        "comp_off": 0,
                        "absent": 0,
                        "last_updated": datetime.now(timezone.utc).isoformat(),
                    }

            # Get total staff count using direct filter
            total_result = await self.read_db.execute(
                select(func.count()).select_from(Employee).where(employee_filter)
            )
            total_staff = total_result.scalar() or 0

            if total_staff == 0:
                return {
                    "date": today.isoformat(),
                    "total_staff": 0,
                    "punched_in": 0,
                    "completed": 0,
                    "on_leave": 0,
                    "comp_off": 0,
                    "absent": 0,
                    "last_updated": datetime.now(timezone.utc).isoformat(),
                }

            # OPTIMIZED: Use JOINs instead of IN clauses for all counts

            # Get punched in count using JOIN
            punched_in_query = (
                select(func.count(func.distinct(PunchRecord.employee_id)))
                .select_from(PunchRecord.__table__.join(Employee.__table__, PunchRecord.employee_id == Employee.id))
                .where(
                    and_(
                        PunchRecord.date == today,  # Use indexed date column
                        PunchRecord.punch_in.isnot(None),
                        employee_filter
                    )
                )
            )
            punched_result = await self.read_db.execute(punched_in_query)
            punched_in = punched_result.scalar() or 0

            # Get completed shift count using JOIN
            completed_query = (
                select(func.count(func.distinct(PunchRecord.employee_id)))
                .select_from(PunchRecord.__table__.join(Employee.__table__, PunchRecord.employee_id == Employee.id))
                .where(
                    and_(
                        PunchRecord.date == today,
                        PunchRecord.punch_in.isnot(None),
                        PunchRecord.punch_out.isnot(None),
                        employee_filter
                    )
                )
            )
            completed_result = await self.read_db.execute(completed_query)
            completed = completed_result.scalar() or 0

            # Get on leave count using JOIN
            leave_query = (
                select(func.count(func.distinct(LeaveApplication.employee_id)))
                .select_from(LeaveApplication.__table__.join(Employee.__table__, LeaveApplication.employee_id == Employee.id))
                .where(
                    and_(
                        LeaveApplication.status == LeaveStatus.APPROVED,
                        LeaveApplication.start_date <= today,
                        LeaveApplication.end_date >= today,
                        employee_filter
                    )
                )
            )
            leave_result = await self.read_db.execute(leave_query)
            on_leave = leave_result.scalar() or 0

            # Comp-off count (placeholder for future implementation)
            comp_off = 0

            # Calculate absent (not punched in, not on leave, not on comp-off)
            absent = max(0, total_staff - punched_in - on_leave - comp_off)

            return {
                "date": today.isoformat(),
                "total_staff": total_staff,
                "punched_in": punched_in,
                "completed": completed,
                "on_leave": on_leave,
                "comp_off": comp_off,
                "absent": absent,
                "last_updated": datetime.now(timezone.utc).isoformat(),
            }

        except Exception as e:
            pass # Removed print statement
            return {
                "date": today.isoformat(),
                "total_staff": 0,
                "punched_in": 0,
                "completed": 0,
                "on_leave": 0,
                "comp_off": 0,
                "absent": 0,
                "last_updated": datetime.now(timezone.utc).isoformat(),
                "error": str(e),
            }

    async def get_attendance_drilldown(
        self,
        status: str,
        page: int = 1,
        limit: int = 50,
        department: Optional[str] = None,
        search: Optional[str] = None,
        current_user: Optional[Employee] = None,
    ) -> Dict[str, Any]:
        """
        Get detailed employee list for a specific attendance status category
        """
        from datetime import date as date_type

        today = date_type.today()

        # Validate status parameter
        valid_statuses = [
            "total_staff",
            "punched_in",
            "completed",
            "on_leave",
            "comp_off",
            "absent",
        ]
        if status not in valid_statuses:
            raise ValueError(f"Invalid status. Must be one of: {', '.join(valid_statuses)}")

        try:
            # Base employee query
            base_query = select(Employee).where(Employee.is_active == True)

            # Apply role-based filtering
            if current_user:
                if current_user.is_hr or current_user.is_admin:
                    pass
                elif current_user.is_manager:
                    base_query = base_query.where(Employee.manager_l1_id == current_user.id)
                else:
                    return {
                        "status": status,
                        "date": today.isoformat(),
                        "employees": [],
                        "pagination": {
                            "current_page": 1,
                            "total_pages": 0,
                            "total_records": 0,
                            "has_next": False,
                            "has_prev": False,
                            "page_size": limit,
                        },
                    }

            # Apply department filter
            if department:
                base_query = base_query.where(
                    Employee.department.has(Department.name == department)
                )

            # Apply search filter
            if search:
                search_pattern = f"%{search}%"
                base_query = base_query.where(
                    or_(
                        Employee.first_name.ilike(search_pattern),
                        Employee.last_name.ilike(search_pattern),
                        Employee.email.ilike(search_pattern),
                        Employee.employee_id.ilike(search_pattern),
                    )
                )

            # Filter by status
            if status == "punched_in":
                punch_subquery = (
                    select(PunchRecord.employee_id)
                    .where(
                        and_(
                            func.date(PunchRecord.punch_in) == today,
                            PunchRecord.punch_in.isnot(None),
                        )
                    )
                    .distinct()
                )
                base_query = base_query.where(Employee.id.in_(punch_subquery))

            elif status == "completed":
                completed_subquery = (
                    select(PunchRecord.employee_id)
                    .where(
                        and_(
                            func.date(PunchRecord.punch_in) == today,
                            PunchRecord.punch_in.isnot(None),
                            PunchRecord.punch_out.isnot(None),
                        )
                    )
                    .distinct()
                )
                base_query = base_query.where(Employee.id.in_(completed_subquery))

            elif status == "on_leave":
                leave_subquery = (
                    select(LeaveApplication.employee_id)
                    .where(
                        and_(
                            LeaveApplication.status == LeaveStatus.APPROVED,
                            LeaveApplication.start_date <= today,
                            LeaveApplication.end_date >= today,
                        )
                    )
                    .distinct()
                )
                base_query = base_query.where(Employee.id.in_(leave_subquery))

            elif status == "absent":
                punch_subquery = (
                    select(PunchRecord.employee_id)
                    .where(
                        and_(
                            func.date(PunchRecord.punch_in) == today,
                            PunchRecord.punch_in.isnot(None),
                        )
                    )
                    .distinct()
                )

                leave_subquery = (
                    select(LeaveApplication.employee_id)
                    .where(
                        and_(
                            LeaveApplication.status == LeaveStatus.APPROVED,
                            LeaveApplication.start_date <= today,
                            LeaveApplication.end_date >= today,
                        )
                    )
                    .distinct()
                )

                base_query = base_query.where(
                    and_(Employee.id.notin_(punch_subquery), Employee.id.notin_(leave_subquery))
                )

            # Get total count for pagination
            count_result = await self.read_db.execute(
                select(func.count()).select_from(base_query.subquery())
            )
            total_records = count_result.scalar() or 0

            # Apply pagination and ordering
            offset = (page - 1) * limit
            base_query = base_query.order_by(Employee.first_name, Employee.last_name)
            base_query = base_query.offset(offset).limit(limit)

            # Execute query
            employees_result = await self.read_db.execute(base_query)
            employees = employees_result.scalars().all()

            # Format employee data
            employee_list = []
            for emp in employees:
                # Get today's punch status
                punch_result = await self.read_db.execute(
                    select(PunchRecord)
                    .where(
                        and_(
                            PunchRecord.employee_id == emp.id,
                            func.date(PunchRecord.punch_in) == today,
                        )
                    )
                    .order_by(PunchRecord.punch_in.desc())
                    .limit(1)
                )
                punch = punch_result.scalars().first()

                punch_status = "Not Punched"
                if punch:
                    if punch.punch_out:
                        punch_status = "Completed"
                    else:
                        punch_status = "Punched In"

                employee_list.append(
                    {
                        "employee_id": emp.employee_id,  # Return employee ID string instead of UUID
                        "employee_name": f"{emp.first_name} {emp.last_name}",
                        "department": emp.department.name if emp.department else "N/A",
                        "punch_status": punch_status,
                        # Removed punch timing information as requested
                    }
                )

            return {
                "status": status,
                "date": today.isoformat(),
                "employees": employee_list,
                "pagination": {
                    "current_page": page,
                    "total_pages": (total_records + limit - 1) // limit if total_records > 0 else 0,
                    "total_records": total_records,
                    "has_next": (
                        page < (total_records + limit - 1) // limit if total_records > 0 else False
                    ),
                    "has_prev": page > 1,
                    "page_size": limit,
                },
            }

        except Exception as e:
            pass # Removed print statement
            return {
                "status": status,
                "date": today.isoformat(),
                "employees": [],
                "pagination": {
                    "current_page": page,
                    "total_pages": 0,
                    "total_records": 0,
                    "has_next": False,
                    "has_prev": False,
                    "page_size": limit,
                },
                "error": str(e),
            }

    async def get_attendance_report(
        self,
        month: int,
        year: int,
        department: Optional[str] = None,
        employee_code: Optional[str] = None,
        attendance_type: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_direction: str = "asc",
        page: int = 1,
        limit: int = 50,
        current_user: Optional[Employee] = None,
        is_export: bool = False,
    ) -> Dict[str, Any]:
        """
        Get comprehensive attendance report with filtering and pagination
        """

        # Validate inputs (month now 1-12)
        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")
        if year < 2000 or year > 2100:
            raise ValueError("Year must be between 2000 and 2100")
        if page < 1:
            raise ValueError("Page must be >= 1")
        if not is_export and (limit < 1 or limit > 500):
            raise ValueError("Limit must be between 1 and 500")
        elif is_export and limit < 1:
            raise ValueError("Limit must be >= 1")

        try:
            # Calculate payroll period dates (21st to 20th), now with 1-12 month indexing
            # Rule: Month M covers (M-1) 21st to (M) 20th
            if month == 1:
                # January: previous year's Dec 21 to Jan 20
                start_date = date(year - 1, 12, 21)
                end_date = date(year, 1, 20)
            else:
                # Other months: previous month's 21st to current month's 20th
                # e.g. February (2) => Jan 21 to Feb 20
                start_date = date(year, month - 1, 21)
                end_date = date(year, month, 20)

            # Build base query for employees - include active employees AND those who left during/after this period
            employee_query = select(Employee).where(
                or_(
                    Employee.is_active == True,
                    and_(
                        Employee.is_active == False,
                        Employee.date_joined <= end_date,
                        or_(
                            Employee.date_of_exit == None,
                            Employee.date_of_exit >= start_date
                        )
                    )
                )
            )

            # Apply role-based filtering
            if current_user:
                if current_user.is_hr or current_user.is_admin:
                    pass
                elif current_user.is_manager:
                    employee_query = employee_query.where(
                        Employee.manager_l1_id == current_user.id
                    )
                else:
                    return self._empty_report_response(start_date, end_date, month, year, limit)

            # Apply filters
            if department:
                employee_query = employee_query.where(
                    Employee.department.has(Department.name == department)
                )

            if employee_code:
                employee_query = employee_query.where(Employee.employee_id == employee_code)

            if search:
                search_pattern = f"%{search}%"
                employee_query = employee_query.where(
                    or_(
                        Employee.first_name.ilike(search_pattern),
                        Employee.last_name.ilike(search_pattern),
                        Employee.email.ilike(search_pattern),
                        Employee.employee_id.ilike(search_pattern),
                    )
                )

            # Get total count
            count_result = await self.db.execute(
                select(func.count()).select_from(employee_query.subquery())
            )
            total_records = count_result.scalar() or 0

            # Apply sorting
            if sort_by:
                order_map = {
                    "empCode": Employee.employee_id,
                    "empName": Employee.first_name,
                    "department": Employee.department,
                    "doj": Employee.date_joined,
                }
                order_col = order_map.get(sort_by, Employee.first_name)

                if sort_direction.lower() == "desc":
                    employee_query = employee_query.order_by(order_col.desc())
                else:
                    employee_query = employee_query.order_by(order_col.asc())
            else:
                employee_query = employee_query.order_by(Employee.first_name, Employee.last_name)

            # Apply pagination
            offset = (page - 1) * limit
            employee_query = employee_query.offset(offset).limit(limit)

            # Execute employee query
            employees_result = await self.db.execute(employee_query)
            employees = employees_result.scalars().all()

            if not employees:
                return self._empty_report_response(start_date, end_date, month, year, limit)

            # Extract employee IDs for bulk data loading
            employee_ids = [emp.id for emp in employees]

            # OPTIMIZATION: Bulk load all related data once instead of N+1 queries (including remarks)
            bulk_data = await self._bulk_load_attendance_data(employee_ids, start_date, end_date, month, year)

            # Build attendance data
            attendance_data = []
            summary_totals = {"total_present": 0, "total_payable": 0, "total_absent": 0}

            for idx, emp in enumerate(employees):
                # Build attendance for this employee using pre-loaded data
                emp_attendance = await self._build_employee_attendance_optimized(
                    emp, start_date, end_date, month, year, offset + idx + 1, bulk_data
                )

                if attendance_type and not any(
                    v == attendance_type for v in emp_attendance["attendance_data"].values()
                ):
                    continue

                attendance_data.append(emp_attendance)
                summary_totals["total_present"] += emp_attendance["totalPresentDays"]
                summary_totals["total_payable"] += emp_attendance["totalPayableDays"]
                summary_totals["total_absent"] += emp_attendance["totalAbsentDays"]

            # Calculate averages
            num_employees = len(attendance_data)
            avg_present = (
                summary_totals["total_present"] / num_employees if num_employees > 0 else 0
            )
            avg_payable = (
                summary_totals["total_payable"] / num_employees if num_employees > 0 else 0
            )
            avg_absent = summary_totals["total_absent"] / num_employees if num_employees > 0 else 0

            return {
                "employees": attendance_data,
                "pagination": {
                    "current_page": page,
                    "total_pages": (total_records + limit - 1) // limit if total_records > 0 else 0,
                    "total_records": total_records,
                    "has_next": (
                        page < (total_records + limit - 1) // limit if total_records > 0 else False
                    ),
                    "has_prev": page > 1,
                    "page_size": limit,
                },
                "summary": {
                    "total_employees": total_records,
                    "avg_present_days": avg_present,
                    "avg_payable_days": avg_payable,
                    "avg_absent_days": avg_absent,
                    "total_days": (end_date - start_date).days + 1,
                },
                "period": {
                    "start_date": start_date.isoformat(),
                    "end_date": end_date.isoformat(),
                    "total_days": (end_date - start_date).days + 1,
                    "month": month,
                    "year": year,
                },
            }

        except Exception as e:
            pass # Removed print statement
            import traceback

            traceback.print_exc()
            raise ValueError(f"Failed to generate attendance report: {str(e)}")

    async def _bulk_load_attendance_data(
        self, employee_ids: List[UUID], start_date: date, end_date: date, month: int = None, year: int = None
    ) -> Dict[str, Any]:
        """
        OPTIMIZATION: Bulk load all attendance-related data for multiple employees and date range
        This replaces hundreds of individual queries with just 5 bulk queries
        """

        # Bulk load all leave applications for the period
        leave_query = select(LeaveApplication).where(
            and_(
                LeaveApplication.employee_id.in_(employee_ids),
                LeaveApplication.status == LeaveStatus.APPROVED,
                or_(
                    and_(
                        LeaveApplication.start_date <= end_date,
                        LeaveApplication.end_date >= start_date,
                    )
                ),
            )
        )
        leave_result = await self.read_db.execute(leave_query)
        leaves = leave_result.scalars().all()

        # Bulk load all comp-off requests for the period (secure status matching)
        comp_off_query = select(CompoffAvailRequest).where(
            and_(
                CompoffAvailRequest.employee_id.in_(employee_ids),
                CompoffAvailRequest.status.in_(["APPROVED", "Approved", "approved"]),
                or_(
                    and_(
                        CompoffAvailRequest.start_date <= end_date,
                        CompoffAvailRequest.end_date >= start_date,
                    )
                ),
            )
        )
        comp_off_result = await self.read_db.execute(comp_off_query)
        comp_offs = comp_off_result.scalars().all()

        # Bulk load all roster entries for the period
        roster_query = select(RosterEntry).where(
            and_(
                RosterEntry.employee_id.in_(employee_ids),
                RosterEntry.roster_date >= start_date,
                RosterEntry.roster_date <= end_date,
            )
        )
        roster_result = await self.read_db.execute(roster_query)
        rosters = roster_result.scalars().all()

        # Bulk load all punch records for the period (with regularization_request)
        punch_query = select(PunchRecord).options(
            selectinload(PunchRecord.regularization_request)
        ).where(
            and_(
                PunchRecord.employee_id.in_(employee_ids),
                PunchRecord.date >= start_date,
                PunchRecord.date <= end_date,
            )
        )
        punch_result = await self.read_db.execute(punch_query)
        punches = punch_result.scalars().all()

        # Bulk load all active holidays for the period
        holidays_query = select(Holiday).where(
            and_(
                Holiday.holiday_date >= start_date,
                Holiday.holiday_date <= end_date,
                Holiday.is_active == True,
            )
        )
        holidays_result = await self.read_db.execute(holidays_query)
        holidays = holidays_result.scalars().all()

        # Bulk load employee states for regional holiday filtering
        # Try work_location_id first, then base_location_id using outer joins
        WorkLocation = aliased(Location)
        BaseLocation = aliased(Location)
        
        state_query = (
            select(
                Employee.id,
                func.coalesce(WorkLocation.state, BaseLocation.state).label("state")
            )
            .outerjoin(WorkLocation, Employee.work_location_id == WorkLocation.id)
            .outerjoin(BaseLocation, Employee.base_location_id == BaseLocation.id)
            .where(Employee.id.in_(employee_ids))
        )
        state_result = await self.read_db.execute(state_query)
        states_dict = {row[0]: row[1] for row in state_result.all()}

        # Bulk load all remarks for the period (if month/year provided)
        remarks_dict = {}
        if month is not None and year is not None:
            # Get employee codes for the given employee IDs
            employee_codes = {emp_id: None for emp_id in employee_ids}

            # We need to load remarks by employee_id, but AttendanceRemarks uses employee_code
            # So we need to get the mapping first - but this would require another query
            # Better approach: load all remarks for this month/year and filter in memory
            try:
                remarks_query = select(AttendanceRemarks).where(
                    and_(
                        AttendanceRemarks.employee_id.in_(employee_ids),
                        AttendanceRemarks.month == month,
                        AttendanceRemarks.year == year,
                    )
                )
                remarks_result = await self.read_db.execute(remarks_query)
                remarks_records = remarks_result.scalars().all()

                # Organize remarks by employee_id for fast lookup
                for remark in remarks_records:
                    remarks_dict[remark.employee_id] = remark.remarks
            except Exception:
                # If remarks loading fails, continue with empty dict
                pass

        # Organize data by employee_id and date for fast lookup
        return {
            "leaves": self._organize_by_employee_date(
                leaves, lambda x: (x.employee_id, x.start_date, x.end_date)
            ),
            "comp_offs": self._organize_by_employee_date(
                comp_offs, lambda x: (x.employee_id, x.start_date, x.end_date)
            ),
            "rosters": self._organize_by_employee_date(
                rosters, lambda x: (x.employee_id, x.roster_date)
            ),
            "holidays": holidays,  # List of holidays to be filtered per-employee
            "employee_states": states_dict,
            "punches": self._organize_by_employee_date(punches, lambda x: (x.employee_id, x.date)),
            "remarks": remarks_dict,
        }

    def _organize_by_employee_date(self, records, key_func):
        """Helper to organize records by employee and date for O(1) lookup"""
        organized = {}
        for record in records:
            if hasattr(record, "start_date") and hasattr(record, "end_date"):
                # For date ranges (leaves, comp-offs)
                emp_id, start_date, end_date = key_func(record)
                if emp_id not in organized:
                    organized[emp_id] = []
                organized[emp_id].append(
                    {"record": record, "start_date": start_date, "end_date": end_date}
                )
            else:
                # For single dates (rosters, punches)
                emp_id, record_date = key_func(record)
                if emp_id not in organized:
                    organized[emp_id] = {}
                organized[emp_id][record_date] = record
        return organized

    async def _build_employee_attendance_optimized(
        self,
        emp: Employee,
        start_date: date,
        end_date: date,
        month: int,
        year: int,
        serial_no: int,
        bulk_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        OPTIMIZED: Build attendance data for a single employee using pre-loaded bulk data
        This eliminates the N+1 query problem by using in-memory lookups
        """

        # Initialize attendance map
        attendance_data_map = {}
        current_date = start_date
        while current_date <= end_date:
            day_key = f"{current_date.day:02d}"
            attendance_data_map[day_key] = ""
            current_date += timedelta(days=1)

        # Counters
        total_present = 0
        total_half_present_with_leave = 0  # 0.5P/0.5L - counts as 1.0 payable
        total_half_present_absent = 0      # 0.5P/0.5A - counts as 0.5 payable
        total_absent = 0
        total_leave = 0
        total_comp_off = 0
        total_week_off = 0

        # Get pre-loaded data for this employee
        employee_leaves = bulk_data["leaves"].get(emp.id, [])
        employee_comp_offs = bulk_data["comp_offs"].get(emp.id, [])
        employee_rosters = bulk_data["rosters"].get(emp.id, {})
        employee_punches = bulk_data["punches"].get(emp.id, {})
        employee_state = bulk_data["employee_states"].get(emp.id)
        all_holidays = bulk_data["holidays"]

        # Process each day
        current_date = start_date
        while current_date <= end_date:
            day_key = f"{current_date.day:02d}"

            # NEW LOGIC: Check if date is outside employee's tenure
            # If employee hasn't joined yet OR has already left, mark as null
            is_before_joining = emp.date_joined and current_date < emp.date_joined
            is_after_exit = (emp.date_of_exit and current_date > emp.date_of_exit) or (emp.termination_date and current_date > emp.termination_date) or (not emp.is_active and not emp.date_of_exit and not emp.termination_date)
            
            if is_before_joining or is_after_exit:
                attendance_data_map[day_key] = None
                current_date += timedelta(days=1)
                continue

            # PRIORITY CHANGE: Check for comp off usage BEFORE regular leave (comp-off has higher priority)
            is_comp_off = False

            # Check approved comp off avail requests (enhanced status check)
            for comp_off_data in employee_comp_offs:
                comp_off = comp_off_data["record"]
                if comp_off_data["start_date"] <= current_date <= comp_off_data["end_date"]:
                    is_comp_off = True
                    break

            # Check roster entry for comp off mapping (EXACT MATCH to prevent false positives like "UCO")
            if not is_comp_off and current_date in employee_rosters:
                roster_entry = employee_rosters[current_date]
                if roster_entry.shift_code:
                    shift_upper = roster_entry.shift_code.upper().strip()
                    # Use exact matching to avoid matching "UCO" as "CO"
                    if shift_upper in ["CO", "COMP OFF", "COMPOFF", "COMP-OFF"]:
                        is_comp_off = True

            if is_comp_off:
                attendance_data_map[day_key] = "CO"
                total_comp_off += 1
                current_date += timedelta(days=1)
                continue

            # Check for approved leave (using pre-loaded data) - AFTER comp-off check
            # Separate handling for full-day vs half-day leaves
            is_on_leave = False
            has_half_day_leave = False
            for leave_data in employee_leaves:
                leave = leave_data["record"]
                if leave_data["start_date"] <= current_date <= leave_data["end_date"]:
                    # Check if it's a half-day leave
                    if hasattr(leave, 'is_half_day') and leave.is_half_day:
                        has_half_day_leave = True
                        # Don't mark as leave yet - will be combined with punch status
                    else:
                        # Full-day leave
                        attendance_data_map[day_key] = "L"
                        total_leave += 1
                        is_on_leave = True
                    break

            if is_on_leave:
                current_date += timedelta(days=1)
                continue

            # NEW LOGIC: Check for holidays dynamically
            is_holiday_for_emp = False
            h_type_found = None
            for h in all_holidays:
                if h.holiday_date == current_date:
                    # Skip Optional holidays as requested
                    if h.type == HolidayType.OPTIONAL:
                        continue
                    is_national = not h.state or len(h.state) == 0 or "All States" in h.state
                    is_state_match = employee_state and h.state and employee_state in h.state
                    if is_national or is_state_match:
                        is_holiday_for_emp = True
                        # Use category (NH/PH) for the label instead of type (FIXED)
                        if hasattr(h.category, "name"):
                            h_type_found = h.category.name
                        elif hasattr(h.category, "value"):
                            h_type_found = h.category.value
                        else:
                            h_type_found = str(h.category).split('.')[-1]
                        break

            # NEW LOGIC: Check for special shifts (PH/GH/WO) and if worked
            # Priority: Dynamic Holiday -> Roster shift_code
            shift_type = None  # Track if it's PH, GH, or WO
            
            if is_holiday_for_emp:
                h_type_str = h_type_found.value if hasattr(h_type_found, "value") else str(h_type_found)
                shift_type = h_type_str
           
            if current_date in employee_rosters:
                roster_entry = employee_rosters[current_date]
                if roster_entry.shift_code:
                    shift_upper = roster_entry.shift_code.upper()
                    # Only allow roster to override if it's also a holiday code 
                    # OR if we haven't found a holiday yet
                    if shift_upper in ["PH", "GH", "NH"] or not is_holiday_for_emp:
                        if shift_upper == "PH":
                            shift_type = "PH"
                        elif shift_upper == "GH":
                            shift_type = "GH"
                        elif shift_upper == "NH":
                            shift_type = "NH"
                        elif shift_upper == "WO" and not is_holiday_for_emp:
                            shift_type = "WO"

            # If it's a special shift, check if employee worked
            if shift_type and current_date in employee_punches:
                punch_record = employee_punches[current_date]
                hours_worked = float(punch_record.total_hours or 0) if punch_record.punch_in and punch_record.punch_out else 0

                if shift_type in ["PH", "GH", "NH"]:
                    # PH/GH/NH: >=4 hours = PW/NW, <4 hours = PH/GH/NH
                    if hours_worked >= 4.0:
                        attendance_data_map[day_key] = "PW" if shift_type in ["PH", "GH"] else "NW"
                        total_present += 1
                    else:
                        attendance_data_map[day_key] = shift_type
                        total_week_off += 1
                elif shift_type == "WO":
                    # WO: >=4 hours = WF (Week Off Worked), <4 hours = WO
                    if hours_worked >= 4.0:
                        attendance_data_map[day_key] = "WF"
                        total_present += 1  # WF counts as present
                    else:
                        attendance_data_map[day_key] = "WO"
                        total_week_off += 1
                current_date += timedelta(days=1)
                continue

            # If it's a special shift without punch, mark as holiday/week off
            if shift_type:
                attendance_data_map[day_key] = shift_type
                total_week_off += 1  # All special shifts count as payable
                current_date += timedelta(days=1)
                continue

            # PRIORITY FIX: Check punch records for normal working days
            # This handles regular attendance (P, 0.5P/0.5A, 0.5P/0.5L, A)
            if current_date in employee_punches:
                punch_record = employee_punches[current_date]
                attendance_code = self._get_attendance_code_from_punch(punch_record, has_half_day_leave)
                attendance_data_map[day_key] = attendance_code

                if attendance_code == "P":
                    total_present += 1
                elif attendance_code == "0.5P/0.5L":
                    total_half_present_with_leave += 1  # Half work + half leave = 1.0 payable
                elif attendance_code == "0.5P/0.5A":
                    total_half_present_absent += 1  # Half work + half absent = 0.5 payable
                    total_absent += 0.5             # Count 0.5 as absent
                elif attendance_code == "0.5L":
                    total_leave += 0.5
                    total_absent += 0.5
                else:
                    total_absent += 1
                current_date += timedelta(days=1)
                continue

            # If employee has half-day leave but NO punch record, mark as half-day leave
            if has_half_day_leave:
                attendance_data_map[day_key] = "0.5L"
                total_leave += 0.5  # Count as 0.5 day of leave
                total_absent += 0.5 # Count as 0.5 day of absence
                current_date += timedelta(days=1)
                continue

            # No punch record found and no roster WO - check if future date or mark as absent
            if current_date > date.today():  # Future date - no data yet
                attendance_data_map[day_key] = None  # Use null for future dates (industry standard)
                # Don't increment absent counter for future dates
            else:  # Past date with no punch/roster
                # If no roster entry exists, we don't assume WO anymore.
                # It will be marked as "A" (Absent) because there's no proof of WO or Work.
                # Alternatively, we could use a different code like "NA" or "Empty", 
                # but "A" is consistent with other past dates without rosters.
                attendance_data_map[day_key] = "A"
                total_absent += 1

            current_date += timedelta(days=1)

        # Calculate payable days correctly
        # 0.5P/0.5L: 0.5 present + 0.5 leave = 1.0 payable
        # 0.5P/0.5A: 0.5 present + 0.0 absent = 0.5 payable
        total_present_days = total_present + (total_half_present_with_leave * 0.5) + (total_half_present_absent * 0.5)
        total_payable_days = (
            total_present +                           # Full days worked (1.0 each)
            total_half_present_with_leave +           # Half work + half leave (1.0 each)
            (total_half_present_absent * 0.5) +       # Half work + half absent (0.5 each)
            total_leave +                              # Full leave days (1.0 each)
            total_comp_off +                           # Comp off days (1.0 each)
            total_week_off                             # Week offs (1.0 each)
        )

        # Get employee remarks from bulk-loaded data (no more N+1 query!)
        remarks = bulk_data["remarks"].get(emp.id, "")

        return {
            "serialNo": serial_no,
            "empCode": emp.employee_id,
            "empName": emp.full_name,
            "doj": emp.date_joined.isoformat() if emp.date_joined else "",
            "function": getattr(emp, "function", "") or "",
            "department": emp.department.name if emp.department else "",
            "totalPayableDays": total_payable_days,
            "totalPresentDays": total_present_days,
            "totalAbsentDays": total_absent,
            "remarks": remarks,
            "attendance_data": attendance_data_map,
        }


    def _empty_report_response(
        self, start_date: date, end_date: date, month: int, year: int, limit: int
    ) -> Dict[str, Any]:
        """Return empty report response structure"""
        return {
            "employees": [],
            "pagination": {
                "current_page": 1,
                "total_pages": 0,
                "total_records": 0,
                "has_next": False,
                "has_prev": False,
                "page_size": limit,
            },
            "summary": {
                "total_employees": 0,
                "avg_present_days": 0,
                "avg_payable_days": 0,
                "avg_absent_days": 0,
                "total_days": (end_date - start_date).days + 1,
            },
            "period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "total_days": (end_date - start_date).days + 1,
                "month": month,
                "year": year,
            },
        }

    async def update_employee_remarks(
        self, employee_code: str, remarks: str, month: int, year: int, modified_by_id: UUID
    ) -> Dict[str, Any]:
        """Update remarks for a specific employee"""

        try:
            # Find employee
            emp_result = await self.db.execute(
                select(Employee).where(Employee.employee_id == employee_code)
            )
            employee = emp_result.scalar_one_or_none()

            if not employee:
                raise ValueError(f"Employee with code {employee_code} not found")

            # Check if remarks exist
            remarks_result = await self.db.execute(
                select(AttendanceRemarks).where(
                    and_(
                        AttendanceRemarks.employee_id == employee.id,
                        AttendanceRemarks.month == month,
                        AttendanceRemarks.year == year,
                    )
                )
            )
            existing_remarks = remarks_result.scalar_one_or_none()

            if existing_remarks:
                existing_remarks.remarks = remarks
                existing_remarks.modified_by_id = modified_by_id
                existing_remarks.modified_at = datetime.now(timezone.utc)
            else:
                new_remarks = AttendanceRemarks(
                    employee_id=employee.id,
                    month=month,
                    year=year,
                    remarks=remarks,
                    created_by_id=modified_by_id,
                    modified_by_id=modified_by_id,
                )
                self.db.add(new_remarks)

            await self.db.commit()

            return {
                "success": True,
                "message": "Remarks updated successfully",
                "data": {
                    "employee_code": employee_code,
                    "remarks": remarks,
                    "month": month,
                    "year": year,
                },
            }

        except Exception as e:
            await self.db.rollback()
            raise ValueError(f"Failed to update remarks: {str(e)}")