# Import all models for Alembic to detect them
from .approval import ApprovalRequest, ApprovalStepAction, ApprovalWorkflow
from .attendance_report import AttendanceRemarks
from .compoff import CompOff, CompoffAvailRequest, CompOffBalance, CompoffCreditRequest
from .country import Country
from .departments import Department  # Import from dedicated departments.py
from .employee import Employee, EmployeeRole
from .grade import Grade
from .leave import (  # Added LeaveType, LeaveStatus
    Holiday,
    LeaveApplication,
    LeaveBalance,
    LeaveStatus,
    LeaveType,
)
from .legal_employers import LegalEmployer  # Added LegalEmployer import
from .location import Location
from .notification import Notification
from .project import Project
from .punch import AttendanceRecord, PunchRecord
from .rbac import AuditLog, Permission, ResourcePermission, Role, RolePermission
from .regularization import RegularizationQuota, RegularizationRequest
from .roster import RosterSubmission
from .shift import EmployeeShiftMapping, Shift
from .workflow_system import ApprovalStep, WorkflowDefinition, WorkflowInstance

from .group_term_insurance import GroupTermInsurance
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
    "LegalEmployer",  # Added LegalEmployer to __all__
    # Notification models
    "Notification",
    # Shift management models
    "Shift",
    "EmployeeShiftMapping",
    # Leave management models
    "Holiday",
    "LeaveBalance",
    "LeaveApplication",
    "LeaveType",  # Added LeaveType
    "LeaveStatus",  # Added LeaveStatus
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
    # Hiring Request models
    "HiringRequest",
    "HiringRequestApproval",
    "HiringRequestStatus",
    "RecruitmentType",
    "EmploymentType",
    "WorkLocationType",
    # ATS models
    "RecruitmentRequest",
    "RecruitmentApproval",
    "ATSNotification",
    "ATSAuditLog",
    "ATSConfiguration",
    "RequestStatus",
    "ApprovalLevel",
    "ApprovalStatus",
    "ATSApprovalWorkflow",
    "RequestApproval",
    "OfferLetter",
    "GroupTermInsurance",
]
