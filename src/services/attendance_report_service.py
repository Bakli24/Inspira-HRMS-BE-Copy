"""Attendance reporting service with comprehensive business logic - ASYNC VERSION"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, func, or_, select, text
from sqlalchemy.exc import DBAPIError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.attendance_report import (
    DEFAULT_ATTENDANCE_TYPES,
    AttendanceRemarks,
    AttendanceTypeMaster,
    PayrollPeriod,
)
from src.models.compoff import CompoffAvailRequest, CompOffBalance
from src.models.departments import Department
from src.models.employee import Employee
from src.models.leave import LeaveApplication, LeaveStatus
from src.models.punch import AttendanceRecord, PunchRecord
from src.models.roster import RosterEntry
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class AttendanceReportService(BaseService[AttendanceRecord]):
    """Service for attendance reporting and data management - FULLY ASYNC"""

    def __init__(self, db: AsyncSession, read_db: Optional[AsyncSession] = None):
        super().__init__(db, AttendanceRecord)
        self.read_db = read_db or db  # Read database (read replica or fallback to write)

    async def initialize_attendance_types(self) -> None:
        """Initialize default attendance types if they don't exist"""
        try:
            result = await self.read_db.execute(
                select(func.count()).select_from(AttendanceTypeMaster)
            )
            existing_types = result.scalar()
            if existing_types > 0:
                return

            for type_config in DEFAULT_ATTENDANCE_TYPES:
                attendance_type = AttendanceTypeMaster(**type_config)
                self.db.add(attendance_type)

            await self.db.commit()
        except Exception:
            # Table might not exist, skip initialization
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
                    "fraction": 0.0,
                    "color_code": "#3B82F6",
                },
                "0.5P": {
                    "label": "Half Day",
                    "is_payable": True,
                    "affects_present_count": True,
                    "fraction": 0.5,
                    "color_code": "#F59E0B",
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

    def _get_attendance_code_from_punch(self, punch_record: Optional[PunchRecord]) -> str:
        """
        Convert punch record to attendance code based on business logic
        - PRESENT (P): Complete punch in-out for >= 9 hours
        - 0.5PRESENT (0.5P): Punch in-out for < 4 hours
        - ABSENT (A): No punch or insufficient hours
        """
        if not punch_record:
            return "A"  # Absent if no punch record

        # Check if both punch in and out exist
        if not punch_record.punch_in or not punch_record.punch_out:
            return "A"  # Incomplete punch is considered absent

        # Calculate total hours
        hours = float(punch_record.total_hours or 0)

        if hours >= 9:
            return "P"  # Present - full day
        elif hours < 4:
            return "0.5P"  # Half day (0.5 Present)
        else:
            return "A"  # Absent - insufficient hours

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
                    WHERE d.is_active = true AND e.is_active = true
                    ORDER BY d.name
                """
                )
            )
            dept_rows = result.fetchall()
            departments = [row[0] for row in dept_rows if row[0]]
        except Exception as e:
            print(f"Error getting departments: {e}")

        return departments

    async def get_live_attendance_summary(
        self, current_user: Optional[Employee] = None
    ) -> Dict[str, Any]:
        """
        Get today's live attendance status summary with counts
        - HR can see all employees
        - Managers can see only their reportees
        """
        from datetime import date as date_type

        today = date_type.today()

        try:
            # Base query for employees based on user role
            employee_query = select(Employee).where(Employee.is_active == True)

            # Apply role-based filtering
            if current_user:
                if current_user.is_hr or current_user.is_admin:
                    # HR and admin can see all employees
                    pass
                elif current_user.is_manager:
                    # Managers can only see their reportees
                    employee_query = employee_query.where(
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

            # Get total staff count
            total_result = await self.read_db.execute(
                select(func.count()).select_from(employee_query.subquery())
            )
            total_staff = total_result.scalar() or 0

            # Get filtered employee IDs for manager access
            employee_ids_result = await self.read_db.execute(
                select(Employee.id).select_from(employee_query.subquery())
            )
            employee_ids = [row[0] for row in employee_ids_result.fetchall()]

            # If no employees found (e.g., empty list), return zero counts
            if not employee_ids:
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

            # For managers, use the same logic as drilldown method to get accurate counts
            if current_user and current_user.is_manager:
                # Get counts using drilldown method logic
                punched_in_data = await self.get_attendance_drilldown(
                    status="punched_in", current_user=current_user
                )
                punched_in = punched_in_data.get("pagination", {}).get("total_records", 0)

                completed_data = await self.get_attendance_drilldown(
                    status="completed", current_user=current_user
                )
                completed = completed_data.get("pagination", {}).get("total_records", 0)

                on_leave_data = await self.get_attendance_drilldown(
                    status="on_leave", current_user=current_user
                )
                on_leave = on_leave_data.get("pagination", {}).get("total_records", 0)

                # For now, set comp_off to 0 as the comp_off drilldown logic seems incorrect
                comp_off = 0
            else:
                # For HR/Admin, use the original aggregate queries (they work fine)
                # Get punched in count
                punched_in_query = select(func.count(func.distinct(PunchRecord.employee_id))).where(
                    and_(
                        func.date(PunchRecord.punch_in) == today,
                        PunchRecord.punch_in.isnot(None),
                        PunchRecord.employee_id.in_(employee_ids) if employee_ids else True
                    )
                )
                punched_result = await self.read_db.execute(punched_in_query)
                punched_in = punched_result.scalar() or 0

                # Get completed shift count
                completed_query = select(func.count(func.distinct(PunchRecord.employee_id))).where(
                    and_(
                        func.date(PunchRecord.punch_in) == today,
                        PunchRecord.punch_in.isnot(None),
                        PunchRecord.punch_out.isnot(None),
                        PunchRecord.employee_id.in_(employee_ids) if employee_ids else True
                    )
                )
                completed_result = await self.read_db.execute(completed_query)
                completed = completed_result.scalar() or 0

                # Get on leave count
                leave_query = select(func.count(func.distinct(LeaveApplication.employee_id))).where(
                    and_(
                        LeaveApplication.status == LeaveStatus.APPROVED,
                        LeaveApplication.start_date <= today,
                        LeaveApplication.end_date >= today,
                        LeaveApplication.employee_id.in_(employee_ids) if employee_ids else True
                    )
                )
                leave_result = await self.read_db.execute(leave_query)
                on_leave = leave_result.scalar() or 0

                # Comp-off count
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
            print(f"Error in get_live_attendance_summary: {e}")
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
                punch = punch_result.scalar_one_or_none()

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
            print(f"Error in get_attendance_drilldown: {e}")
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

        # Validate inputs
        if month < 0 or month > 11:
            raise ValueError("Month must be between 0 and 11")
        if year < 2000 or year > 2100:
            raise ValueError("Year must be between 2000 and 2100")
        if page < 1:
            raise ValueError("Page must be >= 1")
        if not is_export and (limit < 1 or limit > 500):
            raise ValueError("Limit must be between 1 and 500")
        elif is_export and limit < 1:
            raise ValueError("Limit must be >= 1")

        try:
            # Calculate payroll period dates (21st to 20th)
            if month == 0:  # January (0-indexed)
                start_date = date(year - 1, 12, 21)
                end_date = date(year, 1, 20)
            else:
                start_date = date(year, month, 21)
                end_date = date(year, month + 1, 20)

            # Build base query for employees - NO eager loading to avoid sync operations
            employee_query = select(Employee).where(Employee.is_active == True)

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

            # OPTIMIZATION: Bulk load all related data once instead of N+1 queries
            bulk_data = await self._bulk_load_attendance_data(employee_ids, start_date, end_date)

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
            print(f"Error in get_attendance_report: {e}")
            import traceback

            traceback.print_exc()
            raise ValueError(f"Failed to generate attendance report: {str(e)}")

    async def _bulk_load_attendance_data(
        self, employee_ids: List[UUID], start_date: date, end_date: date
    ) -> Dict[str, Any]:
        """
        OPTIMIZATION: Bulk load all attendance-related data for multiple employees and date range
        This replaces hundreds of individual queries with just 4 bulk queries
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

        # Bulk load all comp-off requests for the period (enhanced status matching)
        comp_off_query = select(CompoffAvailRequest).where(
            and_(
                CompoffAvailRequest.employee_id.in_(employee_ids),
                or_(
                    CompoffAvailRequest.status.ilike("approved"),
                    CompoffAvailRequest.status.ilike("%approved%"),
                    CompoffAvailRequest.status == "APPROVED",
                    CompoffAvailRequest.status == "Approved"
                ),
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

        # Bulk load all punch records for the period
        punch_query = select(PunchRecord).where(
            and_(
                PunchRecord.employee_id.in_(employee_ids),
                PunchRecord.date >= start_date,
                PunchRecord.date <= end_date,
            )
        )
        punch_result = await self.read_db.execute(punch_query)
        punches = punch_result.scalars().all()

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
            "punches": self._organize_by_employee_date(punches, lambda x: (x.employee_id, x.date)),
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
        total_half_present = 0
        total_absent = 0
        total_leave = 0
        total_comp_off = 0
        total_week_off = 0

        # Get pre-loaded data for this employee
        employee_leaves = bulk_data["leaves"].get(emp.id, [])
        employee_comp_offs = bulk_data["comp_offs"].get(emp.id, [])
        employee_rosters = bulk_data["rosters"].get(emp.id, {})
        employee_punches = bulk_data["punches"].get(emp.id, {})

        # Process each day
        current_date = start_date
        while current_date <= end_date:
            day_key = f"{current_date.day:02d}"

            # PRIORITY CHANGE: Check for comp off usage BEFORE regular leave (comp-off has higher priority)
            is_comp_off = False

            # Check approved comp off avail requests (enhanced status check)
            for comp_off_data in employee_comp_offs:
                comp_off = comp_off_data["record"]
                if comp_off_data["start_date"] <= current_date <= comp_off_data["end_date"]:
                    is_comp_off = True
                    break

            # Check roster entry for comp off mapping
            if not is_comp_off and current_date in employee_rosters:
                roster_entry = employee_rosters[current_date]
                if roster_entry.shift_code and any(
                    co in roster_entry.shift_code.upper()
                    for co in ["CO", "COMP OFF", "COMPOFF", "COMP-OFF"]
                ):
                    is_comp_off = True

            if is_comp_off:
                attendance_data_map[day_key] = "CO"
                total_comp_off += 1
                current_date += timedelta(days=1)
                continue

            # Check for approved leave (using pre-loaded data) - AFTER comp-off check
            is_on_leave = False
            for leave_data in employee_leaves:
                leave = leave_data["record"]
                if leave_data["start_date"] <= current_date <= leave_data["end_date"]:
                    attendance_data_map[day_key] = "L"
                    total_leave += 1
                    is_on_leave = True
                    break

            if is_on_leave:
                current_date += timedelta(days=1)
                continue

            # PRIORITY FIX: Check punch records BEFORE checking for week off
            # This ensures that if someone punches in on a WO day, it shows as Present
            if current_date in employee_punches:
                punch_record = employee_punches[current_date]
                attendance_code = self._get_attendance_code_from_punch(punch_record)
                attendance_data_map[day_key] = attendance_code

                if attendance_code == "P":
                    total_present += 1
                elif attendance_code == "0.5P":
                    total_half_present += 1
                else:
                    total_absent += 1
                current_date += timedelta(days=1)
                continue

            # Check for week off (using pre-loaded roster data) - AFTER punch check
            if current_date in employee_rosters:
                roster_entry = employee_rosters[current_date]
                if roster_entry.shift_code and roster_entry.shift_code.upper() in [
                    "WO",
                    "WEEK OFF",
                    "WEEKOFF",
                ]:
                    attendance_data_map[day_key] = "WO"
                    total_week_off += 1
                    current_date += timedelta(days=1)
                    continue

            # No punch record found and no roster WO - check if weekend
            if current_date.weekday() in [5, 6]:  # Saturday=5, Sunday=6
                attendance_data_map[day_key] = "WO"
                total_week_off += 1
            else:
                attendance_data_map[day_key] = "A"
                total_absent += 1

            current_date += timedelta(days=1)

        # Calculate payable days
        total_payable_days = (
            total_present + total_half_present + total_leave + total_comp_off + total_week_off
        )
        total_present_days = total_present + total_half_present

        # Get employee remarks (this could also be optimized if needed)
        remarks = ""
        try:
            remarks_result = await self.read_db.execute(
                select(AttendanceRemarks.remarks)
                .where(
                    and_(
                        AttendanceRemarks.employee_code == emp.employee_id,
                        AttendanceRemarks.month == month,
                        AttendanceRemarks.year == year,
                    )
                )
                .limit(1)
            )
            remarks_record = remarks_result.scalar_one_or_none()
            remarks = remarks_record if remarks_record else ""
        except Exception:
            remarks = ""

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

    async def _build_employee_attendance(
        self, emp: Employee, start_date: date, end_date: date, month: int, year: int, serial_no: int
    ) -> Dict[str, Any]:
        """Build attendance data for a single employee"""

        # Initialize attendance map
        attendance_data_map = {}
        current_date = start_date
        while current_date <= end_date:
            day_key = f"{current_date.day:02d}"
            attendance_data_map[day_key] = ""
            current_date += timedelta(days=1)

        # Counters
        total_present = 0
        total_half_present = 0
        total_absent = 0
        total_leave = 0
        total_comp_off = 0
        total_week_off = 0

        # Process each day
        current_date = start_date
        while current_date <= end_date:
            day_key = f"{current_date.day:02d}"

            # PRIORITY CHANGE: Check for comp off usage BEFORE regular leave (comp-off has higher priority)
            is_comp_off = False
            try:
                # Check approved comp off avail requests (enhanced status matching)
                comp_off_result = await self.db.execute(
                    select(CompoffAvailRequest)
                    .where(
                        and_(
                            CompoffAvailRequest.employee_id == emp.id,
                            or_(
                                CompoffAvailRequest.status.ilike("approved"),
                                CompoffAvailRequest.status.ilike("%approved%"),
                                CompoffAvailRequest.status == "APPROVED",
                                CompoffAvailRequest.status == "Approved"
                            ),
                            CompoffAvailRequest.start_date <= current_date,
                            CompoffAvailRequest.end_date >= current_date,
                        )
                    )
                    .limit(1)
                )
                comp_off_request = comp_off_result.scalar_one_or_none()

                if comp_off_request:
                    is_comp_off = True
                else:
                    # Check roster entry for comp off mapping (various comp off patterns)
                    roster_co_result = await self.db.execute(
                        select(RosterEntry)
                        .where(
                            and_(
                                RosterEntry.employee_id == emp.id,
                                RosterEntry.roster_date == current_date,
                                or_(
                                    RosterEntry.shift_code.ilike("CO"),
                                    RosterEntry.shift_code.ilike("Comp OFF"),
                                    RosterEntry.shift_code.ilike("CompOff"),
                                    RosterEntry.shift_code.ilike("Comp-Off"),
                                ),
                            )
                        )
                        .limit(1)
                    )
                    roster_co_entry = roster_co_result.scalar_one_or_none()

                    if roster_co_entry:
                        is_comp_off = True

                if is_comp_off:
                    attendance_data_map[day_key] = "CO"
                    total_comp_off += 1
                    current_date += timedelta(days=1)
                    continue
            except Exception:
                pass

            # Check for approved leave - AFTER comp-off check
            try:
                leave_result = await self.db.execute(
                    select(LeaveApplication)
                    .where(
                        and_(
                            LeaveApplication.employee_id == emp.id,
                            LeaveApplication.status == LeaveStatus.APPROVED,
                            LeaveApplication.start_date <= current_date,
                            LeaveApplication.end_date >= current_date,
                        )
                    )
                    .limit(1)
                )
                leave = leave_result.scalar_one_or_none()

                if leave:
                    attendance_data_map[day_key] = "L"
                    total_leave += 1
                    current_date += timedelta(days=1)
                    continue
            except Exception:
                pass

            # Check punch records first (before WO logic)
            punch = None
            attendance_code_from_punch = None
            try:
                punch_result = await self.db.execute(
                    select(PunchRecord)
                    .where(
                        and_(PunchRecord.employee_id == emp.id, PunchRecord.date == current_date)
                    )
                    .order_by(PunchRecord.punch_in.desc())
                    .limit(1)
                )
                punch = punch_result.scalar_one_or_none()

                if punch:
                    attendance_code_from_punch = self._get_attendance_code_from_punch(punch)
            except Exception:
                pass

            # Check if this is a scheduled week off day
            is_week_off_day = False
            try:
                # Check roster entry for scheduled week off (either is_week_off=True OR shift_code=WO)
                roster_result = await self.db.execute(
                    select(RosterEntry)
                    .where(
                        and_(
                            RosterEntry.employee_id == emp.id,
                            RosterEntry.roster_date == current_date,
                            or_(
                                RosterEntry.is_week_off == True,
                                RosterEntry.shift_code.ilike("WO"),
                                RosterEntry.shift_code.ilike("Week Off"),
                                RosterEntry.shift_code.ilike("WeekOff"),
                            ),
                        )
                    )
                    .limit(1)
                )
                roster_entry = roster_result.scalar_one_or_none()

                if roster_entry or current_date.weekday() in [5, 6]:  # Saturday = 5, Sunday = 6
                    is_week_off_day = True
            except Exception:
                if current_date.weekday() in [5, 6]:  # Fallback to weekend check
                    is_week_off_day = True

            # Business logic: If it's a WO day but user punched in, show punch result (0.5P for working on WO)
            if is_week_off_day:
                if punch and punch.punch_in and punch.punch_out:
                    # User worked on WO day - any punch with valid in/out gets 0.5P
                    attendance_data_map[day_key] = "0.5P"
                    total_half_present += 1
                else:
                    # Regular WO day with no punch
                    attendance_data_map[day_key] = "WO"
                    total_week_off += 1
            else:
                # Regular working day - use punch logic
                if punch and attendance_code_from_punch:
                    attendance_data_map[day_key] = attendance_code_from_punch

                    if attendance_code_from_punch == "P":
                        total_present += 1
                    elif attendance_code_from_punch == "0.5P":
                        total_half_present += 1
                    else:
                        total_absent += 1
                else:
                    attendance_data_map[day_key] = "A"
                    total_absent += 1

            current_date += timedelta(days=1)

        # Calculate totals
        total_present_days = total_present + (total_half_present * 0.5)
        total_payable_days = total_present_days + total_leave + total_comp_off + total_week_off
        total_absent_days = total_absent

        # Get remarks
        remarks = ""
        try:
            remarks_result = await self.db.execute(
                select(AttendanceRemarks)
                .where(
                    and_(
                        AttendanceRemarks.employee_id == emp.id,
                        AttendanceRemarks.month == month,
                        AttendanceRemarks.year == year,
                    )
                )
                .limit(1)
            )
            remarks_obj = remarks_result.scalar_one_or_none()
            if remarks_obj:
                remarks = remarks_obj.remarks
        except Exception:
            pass

        return {
            "serialNo": serial_no,
            "empCode": emp.employee_id,
            "empName": f"{emp.first_name} {emp.last_name}",
            "doj": emp.date_joined.isoformat() if emp.date_joined else None,
            "function": getattr(emp, "job_title", "") or "",
            "department": emp.department if hasattr(emp, "department") else "N/A",
            "totalPayableDays": float(total_payable_days),
            "totalAbsentDays": float(total_absent_days),
            "totalPresentDays": float(total_present_days),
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
