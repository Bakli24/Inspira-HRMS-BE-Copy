import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    event,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

if TYPE_CHECKING:
    from src.models.notification import Notification
    from src.models.punch import AttendanceRecord, PunchRecord
    from src.models.rbac import AuditLog
    from src.models.leave import LeaveApplication, LeaveBalance

from src.core.enums import (
    ContextTypeEnum,
    EmployeeStatusEnum,
    EmploymentTypeEnum,
    GenderEnum,
    MaritalStatusEnum,
    ModuleEnum,
    PermissionLevelEnum,
)
from src.db.database import Base
from src.services.encryption_service import EncryptedType
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    # Only imported for type hints, no runtime import -> avoids circular import
    from src.models.group_mediclaim_policy import GroupMediclaimPolicy
    from src.models.group_term_insurance import GroupTermInsurance

class Employee(Base):
    """Comprehensive employee model with industry-standard fields"""

    __tablename__ = "employees"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # Employee identification
    employee_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    employee_number: Mapped[str | None] = mapped_column(String(20), unique=True)  # HR system number

    # Personal information
    title: Mapped[str | None] = mapped_column(String(10))  # Mr., Ms., Dr., etc.
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    suffix: Mapped[str | None] = mapped_column(String(10))  # Jr., Sr., III, etc.
    preferred_name: Mapped[str | None] = mapped_column(String(100))  # What they like to be called

    # Contact information
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    personal_email: Mapped[str | None] = mapped_column(EncryptedType(255))
    phone: Mapped[str | None] = mapped_column(EncryptedType(20))
    mobile: Mapped[str | None] = mapped_column(String(20))
    emergency_contact_name: Mapped[str | None] = mapped_column(String(200))
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(20))
    emergency_contact_relation: Mapped[str | None] = mapped_column(String(50))

    # Login credentials
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255))  # Nullable for first-time setup
    is_password_set: Mapped[bool] = mapped_column(Boolean, default=False)
    password_reset_token: Mapped[str | None] = mapped_column(String(255))
    password_reset_expires: Mapped[datetime | None] = mapped_column(DateTime)
    last_login: Mapped[datetime | None] = mapped_column(DateTime)
    login_attempts: Mapped[int] = mapped_column(default=0)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False)

    # SSO Authentication fields
    azure_ad_object_id: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    auth_method: Mapped[str | None] = mapped_column(
        String(20), default="password"
    )  # password, azure_ad
    sso_groups: Mapped[list[str] | None] = mapped_column(ARRAY(String))

    # Demographics
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[GenderEnum | None] = mapped_column(Enum(GenderEnum))
    marital_status: Mapped[MaritalStatusEnum | None] = mapped_column(Enum(MaritalStatusEnum))
    nationality: Mapped[str | None] = mapped_column(String(100))

    # Government IDs (encrypted for security)
    national_id: Mapped[str | None] = mapped_column(EncryptedType(50))
    passport_number: Mapped[str | None] = mapped_column(EncryptedType(50))
    driver_license: Mapped[str | None] = mapped_column(EncryptedType(50))
    social_security_number: Mapped[str | None] = mapped_column(EncryptedType(20))

    # Banking information (encrypted for security)
    bank_account_number: Mapped[str | None] = mapped_column(EncryptedType(100))
    bank_routing_number: Mapped[str | None] = mapped_column(EncryptedType(50))
    bank_name: Mapped[str | None] = mapped_column(EncryptedType(200))

    # Personal address (encrypted for privacy)
    home_address_line1: Mapped[str | None] = mapped_column(EncryptedType(200))
    home_address_line2: Mapped[str | None] = mapped_column(EncryptedType(200))
    home_city: Mapped[str | None] = mapped_column(EncryptedType(100))
    home_state: Mapped[str | None] = mapped_column(EncryptedType(100))
    home_postal_code: Mapped[str | None] = mapped_column(EncryptedType(20))
    home_country: Mapped[str | None] = mapped_column(
        String(100)
    )  # Not encrypted for reporting purposes

    # Employment details
    date_joined: Mapped[date] = mapped_column(Date, nullable=False)
    date_of_confirmation: Mapped[date | None] = mapped_column(Date)  # End of probation
    employment_type: Mapped[EmploymentTypeEnum] = mapped_column(
        Enum(EmploymentTypeEnum), default=EmploymentTypeEnum.FULL_TIME
    )
    status: Mapped[EmployeeStatusEnum] = mapped_column(
        Enum(EmployeeStatusEnum), default=EmployeeStatusEnum.ACTIVE
    )
    termination_date: Mapped[date | None] = mapped_column(Date)
    termination_reason: Mapped[str | None] = mapped_column(Text)
    notice_period_days: Mapped[int] = mapped_column(default=30)

    # Organizational structure
    department_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id")
    )
    grade_id: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("grades.id"))
    base_location_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id")
    )
    current_project_id: Mapped[list[UUID] | None] = mapped_column(ARRAY(UUID(as_uuid=True)))
    legal_employer_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("legal_employers.id")
    )

    # Reporting structure
    manager_l1_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )  # Direct manager
    manager_l2_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )  # Skip-level manager
    hr_partner_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )  # Assigned HR partner

    # Job information
    job_title: Mapped[str | None] = mapped_column(String(200))
    job_description: Mapped[str | None] = mapped_column(Text)
    skills: Mapped[str | None] = mapped_column(Text)  # JSON or comma-separated
    certifications: Mapped[str | None] = mapped_column(Text)  # JSON or comma-separated

    # Work arrangements
    is_remote_eligible: Mapped[bool] = mapped_column(Boolean, default=False)
    work_from_home_days: Mapped[int] = mapped_column(default=0)  # Days per week
    work_location_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id")
    )  # Current work location

    # System flags & RBAC permissions
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)  # Super admin access
    is_hr: Mapped[bool] = mapped_column(Boolean, default=False)  # HR module access
    is_manager: Mapped[bool] = mapped_column(Boolean, default=False)  # Management permissions
    is_finance: Mapped[bool] = mapped_column(Boolean, default=False)  # Finance access
    is_system_user: Mapped[bool] = mapped_column(Boolean, default=True)  # Can login to system

    # Profile information
    bio: Mapped[str | None] = mapped_column(Text)
    profile_picture_url: Mapped[str | None] = mapped_column(String(500))
    linkedin_url: Mapped[str | None] = mapped_column(String(500))

    # Timezone preference (overrides location timezone)
    timezone: Mapped[str | None] = mapped_column(String(50))  # e.g., "Asia/Kolkata"

    # Data protection and compliance fields
    is_anonymized: Mapped[bool] = mapped_column(Boolean, default=False)
    anonymized_at: Mapped[datetime | None] = mapped_column(DateTime)
    has_legal_hold: Mapped[bool] = mapped_column(Boolean, default=False)
    date_of_exit: Mapped[date | None] = mapped_column(Date)  # For retention policies

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))

    # Relationships
    department = relationship(
        "Department",
        foreign_keys=[department_id],
        back_populates="employees",
        lazy="selectin",  # Commonly accessed, use selectin for efficiency
    )
    headed_department = relationship(
        "Department",
        foreign_keys="Department.department_head_id",
        back_populates="department_head",
        lazy="select",  # Rarely accessed, lazy load
        overlaps="department",
    )
    grade = relationship(
        "Grade",
        foreign_keys=[grade_id],
        back_populates="employees",
        lazy="selectin",  # Commonly accessed with employee data
    )
    base_location = relationship(
        "Location",
        foreign_keys=[base_location_id],
        back_populates="employees",
        lazy="selectin",  # Often needed for reporting
    )
    work_location = relationship(
        "Location",
        foreign_keys=[work_location_id],
        lazy="selectin",  # Often needed for attendance
        overlaps="base_location,employees",
    )
    # project = relationship(
    #     "Project", foreign_keys=[current_project_id], back_populates="employees"
    # ) # Removed as current_project_id is now an array of UUIDs
    legal_employer = relationship(
        "LegalEmployer",
        foreign_keys=[legal_employer_id],
        back_populates="employees",
        lazy="selectin",  # Often needed for payroll/HR operations
    )

    # Reporting relationships
    manager_l1 = relationship(
        "Employee",
        remote_side=[id],
        foreign_keys=[manager_l1_id],
        post_update=True,
        lazy="selectin",  # Frequently accessed for approvals
        overlaps="direct_reports,skip_reports,hr_managed_employees",
    )
    manager_l2 = relationship(
        "Employee",
        remote_side=[id],
        foreign_keys=[manager_l2_id],
        post_update=True,
        lazy="select",  # Less frequently accessed
        overlaps="direct_reports,skip_reports,hr_managed_employees,manager_l1",
    )
    hr_partner = relationship(
        "Employee",
        remote_side=[id],
        foreign_keys=[hr_partner_id],
        post_update=True,
        lazy="select",  # Occasionally accessed
        overlaps="direct_reports,skip_reports,hr_managed_employees,manager_l1,manager_l2",
    )

    # Shift relationships (for future use) - moved to string reference to avoid circular import
    # created_shifts = relationship("Shift", foreign_keys="Shift.created_by_id", back_populates="created_by")

    # Reverse relationships
    direct_reports = relationship(
        "Employee",
        foreign_keys="Employee.manager_l1_id",
        back_populates="manager_l1",
        lazy="select",  # Load on demand to avoid large collections
        overlaps="manager_l1,skip_reports,hr_managed_employees",
    )
    skip_reports = relationship(
        "Employee",
        foreign_keys="Employee.manager_l2_id",
        back_populates="manager_l2",
        lazy="select",
        overlaps="manager_l1,manager_l2,direct_reports,hr_managed_employees",
    )
    hr_managed_employees = relationship(
        "Employee",
        foreign_keys="Employee.hr_partner_id",
        back_populates="hr_partner",
        lazy="select",
        overlaps="manager_l1,manager_l2,hr_partner,direct_reports,skip_reports",
    )

    # RBAC relationships (enhanced from unified model)
    employee_roles = relationship(
        "EmployeeRole",
        foreign_keys="EmployeeRole.employee_id",
        back_populates="employee",
        cascade="all, delete-orphan",
        lazy="selectin",  # Often needed for permission checks
        passive_deletes=True,
    )
    audit_logs = relationship(
        "AuditLog",
        foreign_keys="AuditLog.employee_id",
        back_populates="employee",
        lazy="select",  # Only load when specifically needed
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # Emergency Contact relationship
    emergency_contacts = relationship(
        "EmergencyContact",
        back_populates="employee",
        lazy="select",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # Leave relationships
    leave_balances = relationship(
        "LeaveBalance",
        back_populates="employee",
        lazy="selectin",  # Often needed for leave requests
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    leave_applications = relationship(
        "LeaveApplication",
        foreign_keys="LeaveApplication.employee_id",
        back_populates="employee",  # Fix missing back_populates
        lazy="select",  # Load on demand due to potentially large collections
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # Punch and Attendance relationships
    punch_records = relationship(
        "PunchRecord",
        foreign_keys="PunchRecord.employee_id",
        back_populates="employee",
        lazy="select",  # Large collections, load on demand
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    attendance_records = relationship(
        "AttendanceRecord",
        foreign_keys="AttendanceRecord.employee_id",
        back_populates="employee",  # Fix missing back_populates
        lazy="select",  # Large collections, load on demand
        cascade="all, delete-orphan",
        passive_deletes=True,
        overlaps="punch_records",
    )

    # Notification relationships
    received_notifications = relationship(
        "Notification",
        foreign_keys="Notification.recipient_id",
        back_populates="recipient",
        lazy="select",  # Large collections, load on demand
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    sent_notifications = relationship(
        "Notification",
        foreign_keys="Notification.sender_id",
        back_populates="sender",
        lazy="select",  # Load on demand
        overlaps="received_notifications",
    )

    # Regularization relationships
    regularization_requests_as_employee = relationship(
        "RegularizationRequest",
        foreign_keys="RegularizationRequest.employee_id",
        back_populates="employee",
        lazy="select",  # Load on demand
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    regularization_requests_as_approver = relationship(
        "RegularizationRequest",
        foreign_keys="RegularizationRequest.approver_id",
        back_populates="approver",
        lazy="select",  # Load on demand
        overlaps="regularization_requests_as_employee",
    )
    regularization_quotas = relationship(
        "RegularizationQuota",
        foreign_keys="RegularizationQuota.employee_id",
        back_populates="employee",
        lazy="selectin",  # Small collection, often needed
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    # Created entities - fix overlapping relationships
    created_by_employee = relationship(
        "Employee",
        remote_side=[id],
        foreign_keys=[created_by],
        lazy="select",  # Rarely accessed
        overlaps="direct_reports,skip_reports,hr_managed_employees,manager_l1,manager_l2,hr_partner",
    )
    # Created new relationship fields here to connect to employee
    mediclaim_dependants: Mapped[list["GroupMediclaimPolicy"]] = relationship(
        "GroupMediclaimPolicy", back_populates="employee"
    )
    term_dependants: Mapped[list["GroupTermInsurance"]] = relationship(
        "GroupTermInsurance", back_populates="employee"
    )
    # Constraints and indexes
    __table_args__ = (
        UniqueConstraint("email", name="_employee_email_unique"),
        UniqueConstraint("employee_id", name="_employee_id_unique"),
        UniqueConstraint("username", name="_employee_username_unique"),
        Index("ix_employee_full_name", "first_name", "last_name"),
        Index("ix_employee_status", "status"),
        Index("ix_employee_department", "department_id"),
        Index("ix_employee_manager", "manager_l1_id"),
        Index("ix_employee_date_joined", "date_joined"),
        Index("ix_employee_legal_employer", "legal_employer_id"),
        # Data protection and retention indexes
        Index("ix_employee_retention", "status", "date_of_exit", "is_anonymized"),
        Index("ix_employee_data_protection", "is_anonymized", "has_legal_hold"),
        Index("ix_employee_termination", "date_of_exit"),
    )

    @property
    def full_name(self) -> str:
        """Get the employee's full name"""
        parts = []
        if self.title:
            parts.append(self.title)
        parts.append(self.first_name)
        if self.middle_name:
            parts.append(self.middle_name)
        parts.append(self.last_name)
        if self.suffix:
            parts.append(self.suffix)
        return " ".join(parts)

    @property
    def display_name(self) -> str:
        """Get the employee's preferred display name"""
        if self.preferred_name:
            return self.preferred_name
        return f"{self.first_name} {self.last_name}"

    @property
    def years_of_service(self) -> float:
        """Calculate years of service"""
        end_date = self.termination_date or datetime.now().date()
        delta = end_date - self.date_joined
        return round(delta.days / 365.25, 2)

    @property
    def is_new_hire(self) -> bool:
        """Check if employee is in probation period (< 90 days)"""
        if self.date_of_confirmation:
            return False
        days_since_joining = (datetime.now().date() - self.date_joined).days
        return days_since_joining < 90

    @property
    def needs_password_setup(self) -> bool:
        """Check if employee needs to set up their password"""
        return not self.is_password_set or self.password_hash is None

    @property
    def can_login(self) -> bool:
        """Check if employee can login to the system"""
        return (
            self.is_system_user
            and self.is_active
            and not self.is_locked
            and self.status == EmployeeStatusEnum.ACTIVE
        )

    @property
    def permission_level(self) -> str:
        """Get the highest permission level"""
        if self.is_admin:
            return "SUPER_ADMIN"
        elif self.is_hr:
            return "HR_ADMIN"
        elif self.is_manager:
            return "MANAGER"
        elif self.is_finance:
            return "FINANCE"
        else:
            return "EMPLOYEE"

    # === METHODS ===
    def has_permission(self, module: ModuleEnum, action: PermissionLevelEnum) -> bool:
        """Check if employee has specific permission"""
        # Super admin has all permissions
        if self.is_admin:
            return True

        # Quick checks for common permissions
        if module == ModuleEnum.HR and self.is_hr:
            return True

        if module == ModuleEnum.FINANCE and self.is_finance:
            return True

        # Check role-based permissions (would be implemented with EmployeeRole relationships)
        return self._check_role_permissions(module, action)

    def _check_role_permissions(self, module: ModuleEnum, action: PermissionLevelEnum) -> bool:
        """Check permissions via role assignments"""
        # Implementation would check employee_roles for specific permissions
        # This is where the detailed RBAC logic would go
        return False

    def __repr__(self):
        return f"<Employee {self.employee_id}: {self.full_name} ({self.permission_level})>"


# Event listeners for email normalization
@event.listens_for(Employee.email, 'set', retval=True)
def normalize_email(target, value, oldvalue, initiator):
    """Normalize email to lowercase when setting"""
    if value:
        return value.lower().strip()
    return value


@event.listens_for(Employee.personal_email, 'set', retval=True)
def normalize_personal_email(target, value, oldvalue, initiator):
    """Normalize personal email to lowercase when setting"""
    if value:
        return value.lower().strip()
    return value


class EmployeeRole(Base):
    """Many-to-many relationship between employees and roles"""

    __tablename__ = "employee_roles"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False
    )
    role_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False
    )

    # Context and validity
    context_type: Mapped[ContextTypeEnum | None] = mapped_column(
        Enum(ContextTypeEnum), nullable=True
    )
    context_id: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False)

    # Audit fields
    assigned_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    assigned_by: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    revoked_by: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    employee = relationship("Employee", foreign_keys=[employee_id], back_populates="employee_roles")
    role = relationship("Role", foreign_keys=[role_id], back_populates="employee_roles")
    assigned_by_employee = relationship("Employee", foreign_keys=[assigned_by])
    revoked_by_employee = relationship("Employee", foreign_keys=[revoked_by])

    __table_args__ = (
        UniqueConstraint(
            "employee_id",
            "role_id",
            "context_type",
            "context_id",
            name="_employee_role_context_unique",
        ),
        Index("ix_employee_role_active", "employee_id", "is_active"),
        Index("ix_employee_role_context", "context_type", "context_id"),
    )
