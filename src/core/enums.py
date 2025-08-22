from enum import Enum


class ModuleEnum(str, Enum):
    """HRMS modules that can have permissions assigned"""

    LEAVES = "LEAVES"
    PUNCH = "PUNCH"
    SHIFT = "SHIFT"
    EMPLOYEE = "EMPLOYEE"
    DEPARTMENT = "DEPARTMENT"
    PROJECT = "PROJECT"
    REGULARIZATION = "REGULARIZATION"
    COMP_OFF = "COMP_OFF"
    REPORTS = "REPORTS"
    SETTINGS = "SETTINGS"
    HR = "HR"
    FINANCE = "FINANCE"
    
    # Additional modules for audit logging
    AUTHENTICATION = "AUTHENTICATION"
    USER_MANAGEMENT = "USER_MANAGEMENT"
    ATTENDANCE = "ATTENDANCE"
    LEAVE_MANAGEMENT = "leave_management"
    SYSTEM = "system"
    GENERAL = "general"


class PermissionLevelEnum(str, Enum):
    """Permission levels for granular access control"""

    READ = "READ"
    READ_WRITE = "READ_WRITE"
    DELETE = "DELETE"
    APPROVE = "APPROVE"
    ADMIN = "ADMIN"


class PermissionScopeEnum(str, Enum):
    """Scope of permission application"""

    SELF = "SELF"  # Only own records
    TEAM = "TEAM"  # Direct reports/team members
    DEPARTMENT = "DEPARTMENT"  # Department-wide access
    ORGANIZATION = "ORGANIZATION"  # Organization-wide access
    ALL = "ALL"  # Global access (superadmin)


class RoleTypeEnum(str, Enum):
    """Predefined system role types"""

    EMPLOYEE = "EMPLOYEE"
    TEAM_LEAD = "TEAM_LEAD"
    MANAGER = "MANAGER"
    DEPARTMENT_HEAD = "DEPARTMENT_HEAD"
    HR = "HR"
    HR_MANAGER = "HR_MANAGER"
    ADMIN = "ADMIN"
    SUPER_ADMIN = "SUPER_ADMIN"
    CUSTOM = "CUSTOM"  # For user-defined custom roles


# UserStatusEnum removed - now using EmployeeStatusEnum for unified model


class AuditActionEnum(str, Enum):
    """Actions that can be audited"""

    CREATE = "CREATE"
    READ = "READ"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    PERMISSION_CHECK = "PERMISSION_CHECK"
    ROLE_ASSIGNED = "ROLE_ASSIGNED"
    ROLE_REVOKED = "ROLE_REVOKED"
    GENERATE_JWT_TOKEN = "GENERATE_JWT_TOKEN"
    GENERATE_JWT_TOKEN_BY_CREDENTIALS = "GENERATE_JWT_TOKEN_BY_CREDENTIALS"
    SYSTEM = "SYSTEM"


class ContextTypeEnum(str, Enum):
    """Types of context for resource-specific permissions"""

    DEPARTMENT = "DEPARTMENT"
    PROJECT = "PROJECT"
    LOCATION = "LOCATION"
    TIME_PERIOD = "TIME_PERIOD"


# Employee-specific enums
class EmployeeStatusEnum(str, Enum):
    """Employee status in the organization"""

    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    TERMINATED = "TERMINATED"
    ON_LEAVE = "ON_LEAVE"
    PROBATION = "PROBATION"


class EmploymentTypeEnum(str, Enum):
    """Type of employment"""

    FULL_TIME = "FULL_TIME"
    PART_TIME = "PART_TIME"
    CONTRACT = "CONTRACT"
    INTERN = "INTERN"
    CONSULTANT = "CONSULTANT"


class GenderEnum(str, Enum):
    """Gender options"""

    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"
    PREFER_NOT_TO_SAY = "PREFER_NOT_TO_SAY"


class MaritalStatusEnum(str, Enum):
    """Marital status options"""

    SINGLE = "SINGLE"
    MARRIED = "MARRIED"
    DIVORCED = "DIVORCED"
    WIDOWED = "WIDOWED"
    OTHER = "OTHER"


class ProjectStatusEnum(str, Enum):
    """Project status options"""

    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    ON_HOLD = "ON_HOLD"
    CANCELLED = "CANCELLED"
    PLANNING = "PLANNING"


class GradeLevelEnum(str, Enum):
    """Employee grade levels"""

    TRAINEE = "TRAINEE"
    JUNIOR = "JUNIOR"
    SENIOR = "SENIOR"
    LEAD = "LEAD"
    PRINCIPAL = "PRINCIPAL"
    ARCHITECT = "ARCHITECT"
    DIRECTOR = "DIRECTOR"
    VP = "VP"


class LocationTypeEnum(str, Enum):
    """Location type classification"""

    HEADQUARTERS = "HEADQUARTERS"
    BRANCH_OFFICE = "BRANCH_OFFICE"
    REMOTE_OFFICE = "REMOTE_OFFICE"
    CLIENT_SITE = "CLIENT_SITE"
    HOME_OFFICE = "HOME_OFFICE"
