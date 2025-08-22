# Import all models for Alembic to detect them
from .approval import ApprovalWorkflow, ApprovalRequest, ApprovalStepAction
from .compoff import CompOff, CompOffBalance, CompoffCreditRequest, CompoffAvailRequest
from .regularization import RegularizationRequest, RegularizationQuota
from .workflow_system import WorkflowDefinition, WorkflowInstance, ApprovalStep
from .country import Country
from .departments import Department  # Import from dedicated departments.py
from .employee import Employee, EmployeeRole
from .grade import Grade
from .leave import Holiday, LeaveApplication, LeaveBalance, LeaveType, LeaveStatus # Added LeaveType, LeaveStatus
from .legal_employers import LegalEmployer # Added LegalEmployer import
from .location import Location
from .notification import Notification
from .project import Project
from .punch import AttendanceRecord, PunchRecord
from .rbac import (
    AuditLog,
    Permission,
    ResourcePermission,
    Role,
    RolePermission,
)
from .roster import RosterSubmission
from .attendance_report import AttendanceRemarks
from .shift import EmployeeShiftMapping, Shift
# Workflow models removed - using lightweight approval.py system instead

__all__ = [
    # RBAC models (User and UserRole removed - using unified Employee model)
    "Role",
    "Permission",
    "RolePermission",
    "ResourcePermission",
    "AuditLog",
    "Department",
    # Employee-related models (now includes EmployeeRole)
    "Country",
    "Location",
    "Grade",
    "Project",
    "Employee",
    "EmployeeRole",
    "LegalEmployer", # Added LegalEmployer to __all__
    # Notification models
    "Notification",
    # Shift management models
    "Shift",
    "EmployeeShiftMapping",
    # Leave management models
    "Holiday",
    "LeaveBalance",
    "LeaveApplication",
    "LeaveType", # Added LeaveType
    "LeaveStatus", # Added LeaveStatus
    # Roster management models
    "RosterSubmission",
    # Punch and Attendance models
    "PunchRecord",
    "AttendanceRecord",
    "AttendanceRemarks",
    # Workflow models removed - using lightweight approval.py system
    # Approval system models
    "ApprovalWorkflow",
    "ApprovalRequest",
    "ApprovalStepAction",
    "CompOff",
    "CompOffBalance",
    "CompoffCreditRequest",
    "CompoffAvailRequest",
    # Regularization models
    "RegularizationRequest",
    "RegularizationQuota",
    # New workflow system models
    "WorkflowDefinition",
    "WorkflowInstance", 
    "ApprovalStep",
]
