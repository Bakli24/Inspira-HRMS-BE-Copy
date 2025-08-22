"""
Comprehensive user profile schemas for detailed profile views
"""

from datetime import date, datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class LocationInfo(BaseModel):
    """Location information"""
    id: str
    name: str
    location_code: str
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    timezone: Optional[str] = None
    address_line1: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None

    class Config:
        from_attributes = True


class DepartmentInfo(BaseModel):
    """Department information"""
    id: str
    name: str
    department_code: Optional[str] = None
    description: Optional[str] = None
    head_of_department: Optional[str] = None

    class Config:
        from_attributes = True


class GradeInfo(BaseModel):
    """Grade information"""
    id: str
    name: str
    grade_code: Optional[str] = None
    level: Optional[str] = None  # Changed from int to str to match enum value
    description: Optional[str] = None

    class Config:
        from_attributes = True


class ProjectInfo(BaseModel):
    """Project information"""
    id: str
    name: str
    project_code: Optional[str] = None
    description: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = None

    class Config:
        from_attributes = True


class ManagerInfo(BaseModel):
    """Manager information"""
    id: str
    employee_id: str
    full_name: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    position: Optional[str] = None

    class Config:
        from_attributes = True


class ShiftInfo(BaseModel):
    """Current shift information"""
    id: str
    name: str
    code: Optional[str] = None
    start_time: str
    end_time: Optional[str] = None
    duration_hours: float
    is_overnight: bool
    shift_type: Optional[str] = None
    description: Optional[str] = None

    class Config:
        from_attributes = True


class RoleInfo(BaseModel):
    """Role information"""
    id: str
    name: str
    description: Optional[str] = None
    permissions: list[str] = Field(default=[])

    class Config:
        from_attributes = True


class ComprehensiveUserProfile(BaseModel):
    """Comprehensive user profile with all related information"""

    # Basic Identity
    id: str = Field(..., description="Employee UUID")
    employee_id: str = Field(..., description="Employee ID (e.g., EMPID1001)")
    
    # Personal Information
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    full_name: str = Field(..., description="Full name")
    display_name: Optional[str] = None
    middle_name: Optional[str] = None
    
    # Contact Information
    email: str = Field(..., description="Work email address")
    personal_email: Optional[str] = None
    phone: Optional[str] = None
    personal_phone: Optional[str] = None
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    
    # Personal Details
    date_of_birth: Optional[date] = None
    gender: Optional[str] = None
    marital_status: Optional[str] = None
    nationality: Optional[str] = None
    
    # Address Information
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    postal_code: Optional[str] = None
    country: Optional[str] = None
    
    # Employment Information
    position: Optional[str] = None
    employment_type: Optional[str] = None
    employee_status: Optional[str] = None
    hire_date: Optional[date] = None
    probation_end_date: Optional[date] = None
    confirmation_date: Optional[date] = None
    termination_date: Optional[date] = None
    
    # Work Arrangement
    work_arrangement: Optional[str] = None
    work_from_home_eligible: bool = False
    
    # Salary Information
    current_salary: Optional[float] = None
    currency: Optional[str] = None
    pay_frequency: Optional[str] = None
    
    # Bank Information
    bank_name: Optional[str] = None
    account_number: Optional[str] = None
    ifsc_code: Optional[str] = None
    
    # Government IDs
    pan_number: Optional[str] = None
    aadhar_number: Optional[str] = None
    passport_number: Optional[str] = None
    visa_status: Optional[str] = None
    
    # System Permissions
    is_active: bool = Field(default=True)
    is_admin: bool = Field(default=False)
    is_hr: bool = Field(default=False)
    is_manager: bool = Field(default=False)
    is_system_user: bool = Field(default=False)
    
    # Related Information
    department: Optional[DepartmentInfo] = None
    grade: Optional[GradeInfo] = None
    base_location: Optional[LocationInfo] = None
    work_location: Optional[LocationInfo] = None
    current_projects: list[ProjectInfo] = Field(default=[])
    
    # Management Hierarchy
    manager_l1: Optional[ManagerInfo] = None
    manager_l2: Optional[ManagerInfo] = None
    hr_partner: Optional[ManagerInfo] = None
    
    # Current Shift
    current_shift: Optional[ShiftInfo] = None
    
    # Roles and Permissions
    roles: list[RoleInfo] = Field(default=[])
    
    # Statistics
    total_direct_reports: int = Field(default=0)
    total_skip_reports: int = Field(default=0)
    total_hr_managed: int = Field(default=0)
    
    # Audit Information
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime] = None
    
    # Additional Profile Data
    bio: Optional[str] = None
    skills: list[str] = Field(default=[])
    certifications: list[str] = Field(default=[])
    languages: list[str] = Field(default=[])
    
    # Work Schedule
    weekly_hours: Optional[float] = None
    time_zone: Optional[str] = None
    
    class Config:
        from_attributes = True
        json_schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "employee_id": "EMPID1001",
                "first_name": "John",
                "last_name": "Doe",
                "full_name": "John Doe",
                "email": "john.doe@company.com",
                "phone": "+1-555-123-4567",
                "position": "Senior Software Engineer",
                "employment_type": "FULL_TIME",
                "hire_date": "2023-01-15",
                "is_active": True,
                "is_admin": False,
                "is_hr": False,
                "is_manager": True,
                "department": {
                    "id": "dept-123",
                    "name": "Engineering",
                    "department_code": "ENG"
                },
                "work_location": {
                    "id": "loc-123",
                    "name": "New York Office",
                    "location_code": "NYC",
                    "city": "New York",
                    "timezone": "America/New_York"
                },
                "current_projects": [
                    {
                        "id": "proj-123",
                        "name": "Mobile App Development",
                        "project_code": "MOBILE_V2",
                        "status": "ACTIVE"
                    }
                ],
                "manager_l1": {
                    "id": "mgr-123",
                    "employee_id": "EMPID2001",
                    "full_name": "Jane Smith",
                    "email": "jane.smith@company.com"
                },
                "current_shift": {
                    "id": "shift-123",
                    "name": "General",
                    "start_time": "09:00:00",
                    "duration_hours": 9.0,
                    "is_overnight": False
                },
                "roles": [
                    {
                        "id": "role-123",
                        "name": "Manager",
                        "permissions": ["read_reports", "manage_team"]
                    }
                ],
                "total_direct_reports": 5,
                "created_at": "2023-01-15T10:00:00Z",
                "updated_at": "2024-08-07T10:00:00Z"
            }
        }