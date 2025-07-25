# Import all models for Alembic to detect them
from .rbac import (
    Role, Permission, RolePermission, 
    ResourcePermission, AuditLog, Department
)
from .country import Country
from .location import Location
from .grade import Grade
from .project import Project
from .employee import Employee, EmployeeRole
from .shift import Shift, EmployeeShiftMapping
from .leave import Holiday, LeaveBalance, LeaveApplication
from .roster import RosterSubmission
from .punch import PunchRecord, AttendanceRecord

__all__ = [
    # RBAC models (User and UserRole removed - using unified Employee model)
    "Role", "Permission", "RolePermission",
    "ResourcePermission", "AuditLog", "Department",
    # Employee-related models (now includes EmployeeRole)
    "Country", "Location", "Grade", "Project", "Employee", "EmployeeRole",
    # Shift management models
    "Shift", "EmployeeShiftMapping",
    # Leave management models
    "Holiday", "LeaveBalance", "LeaveApplication",
    # Roster management models
    "RosterSubmission",
    # Punch and Attendance models
    "PunchRecord", "AttendanceRecord"
]