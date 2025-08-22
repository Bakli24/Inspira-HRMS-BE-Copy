"""Pydantic schemas for attendance reporting endpoints"""

from datetime import date
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, validator


class AttendanceReportQuery(BaseModel):
    """Query parameters for attendance report"""
    
    month: int = Field(..., ge=0, le=11, description="Target month (0-11)")
    year: int = Field(..., ge=2000, le=2100, description="Target year")
    department: Optional[str] = Field(None, description="Filter by department")
    employee_code: Optional[str] = Field(None, description="Filter by employee code")
    attendance_type: Optional[str] = Field(None, description="Filter by attendance type")
    search: Optional[str] = Field(None, description="Search across employee data")
    sort_by: Optional[str] = Field(None, description="Column to sort by")
    sort_direction: str = Field("asc", pattern="^(asc|desc)$", description="Sort direction")
    page: int = Field(1, ge=1, description="Page number")
    limit: int = Field(50, ge=1, le=500, description="Records per page")


class AttendanceTypeInfo(BaseModel):
    """Attendance type information"""
    
    label: str
    description: str
    is_payable: bool
    affects_present_count: bool
    fraction: Optional[float] = None
    color_code: Optional[str] = None


class EmployeeAttendanceData(BaseModel):
    """Employee attendance data for a period"""
    
    serialNo: int
    empCode: str
    empName: str
    doj: Optional[str] = None
    function: str
    department: str
    totalPayableDays: float
    totalAbsentDays: float
    totalPresentDays: float
    remarks: str
    attendance_data: Dict[str, str]  # Day number to attendance type mapping


class AttendanceSummary(BaseModel):
    """Summary statistics for attendance report"""
    
    total_employees: int
    avg_present_days: float
    avg_payable_days: float
    avg_absent_days: float


class PeriodInfo(BaseModel):
    """Payroll period information"""
    
    start_date: str  # ISO date
    end_date: str    # ISO date
    total_days: int
    month: int
    year: int


class PaginationInfo(BaseModel):
    """Pagination information"""
    
    current_page: int
    total_pages: int
    total_records: int
    has_next: bool
    has_prev: bool
    page_size: int


class AttendanceReportResponse(BaseModel):
    """Complete attendance report response"""
    
    success: bool = True
    data: Dict[str, Any]
    
    @validator('data')
    def validate_data_structure(cls, v):
        required_keys = ['employees', 'summary', 'period', 'pagination']
        for key in required_keys:
            if key not in v:
                raise ValueError(f"Missing required key: {key}")
        return v

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "data": {
                    "employees": [
                        {
                            "serialNo": 1,
                            "empCode": "EMP1001",
                            "empName": "John Doe",
                            "doj": "2021-01-15",
                            "function": "IT",
                            "department": "Technology",
                            "totalPayableDays": 22.5,
                            "totalAbsentDays": 2.0,
                            "totalPresentDays": 20.5,
                            "remarks": "Good performance",
                            "attendance_data": {
                                "01": "P",
                                "02": "P",
                                "03": "A",
                                "31": "P"
                            }
                        }
                    ],
                    "summary": {
                        "total_employees": 150,
                        "avg_present_days": 20.8,
                        "avg_payable_days": 22.1,
                        "avg_absent_days": 1.9
                    },
                    "period": {
                        "start_date": "2024-01-21",
                        "end_date": "2024-02-20",
                        "total_days": 31,
                        "month": 1,
                        "year": 2024
                    },
                    "pagination": {
                        "current_page": 1,
                        "total_pages": 5,
                        "total_records": 150,
                        "has_next": True,
                        "has_prev": False,
                        "page_size": 50
                    }
                }
            }
        }
    }


class AttendanceTypesResponse(BaseModel):
    """Response for attendance types endpoint"""
    
    success: bool = True
    data: Dict[str, AttendanceTypeInfo]

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "data": {
                    "P": {
                        "label": "Present (Full Day)",
                        "description": "Employee was present for full working day",
                        "is_payable": True,
                        "affects_present_count": True,
                        "color_code": "#28a745"
                    },
                    "A": {
                        "label": "Absent",
                        "description": "Employee was absent",
                        "is_payable": False,
                        "affects_present_count": False,
                        "color_code": "#dc3545"
                    }
                }
            }
        }
    }


class DepartmentsResponse(BaseModel):
    """Response for departments list endpoint"""
    
    success: bool = True
    data: List[str]

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "data": [
                    "Technology",
                    "Finance", 
                    "HR",
                    "Sales",
                    "Operations",
                    "Marketing"
                ]
            }
        }
    }


class UpdateRemarksRequest(BaseModel):
    """Request to update employee remarks"""
    
    remarks: str = Field(..., max_length=1000, description="Updated remarks text")
    month: int = Field(..., ge=0, le=11, description="Target month (0-11)")
    year: int = Field(..., ge=2000, le=2100, description="Target year")


class UpdateRemarksResponse(BaseModel):
    """Response for update remarks"""
    
    success: bool = True
    message: str = "Remarks updated successfully"
    data: Dict[str, Any]

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "message": "Remarks updated successfully",
                "data": {
                    "empCode": "EMP1001",
                    "remarks": "Updated remarks text",
                    "month": 1,
                    "year": 2024
                }
            }
        }
    }


class UpdateAttendanceRequest(BaseModel):
    """Request to update single day attendance"""
    
    empCode: str = Field(..., description="Employee code")
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    attendance_type: str = Field(..., description="Attendance type code")
    reason: str = Field(..., max_length=500, description="Reason for update")

    @validator('date')
    def validate_date_format(cls, v):
        try:
            date.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError('Date must be in YYYY-MM-DD format')


class BulkAttendanceUpdate(BaseModel):
    """Single update in bulk attendance operation"""
    
    empCode: str = Field(..., description="Employee code")
    date: str = Field(..., description="Date in YYYY-MM-DD format")
    attendance_type: str = Field(..., description="Attendance type code")
    reason: Optional[str] = Field("Bulk update", description="Reason for update")

    @validator('date')
    def validate_date_format(cls, v):
        try:
            date.fromisoformat(v)
            return v
        except ValueError:
            raise ValueError('Date must be in YYYY-MM-DD format')


class BulkUpdateRequest(BaseModel):
    """Request for bulk attendance updates"""
    
    updates: List[BulkAttendanceUpdate] = Field(..., min_items=1, max_items=1000)


class BulkUpdateResponse(BaseModel):
    """Response for bulk update operations"""
    
    success: bool = True
    message: str
    data: Dict[str, Any]

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": True,
                "message": "Bulk update completed: 15 successful, 2 failed",
                "data": {
                    "successful_updates": 15,
                    "failed_updates": 2,
                    "successful": [
                        {
                            "empCode": "EMP1001",
                            "date": "2024-01-15",
                            "attendance_type": "L",
                            "reason": "Leave applied"
                        }
                    ],
                    "failed": [
                        {
                            "empCode": "EMP9999",
                            "date": "2024-01-15",
                            "error": "Employee not found"
                        }
                    ]
                }
            }
        }
    }


class ExportQuery(BaseModel):
    """Query parameters for export functionality"""
    
    month: int = Field(..., ge=0, le=11)
    year: int = Field(..., ge=2000, le=2100)
    department: Optional[str] = None
    employee_code: Optional[str] = None
    attendance_type: Optional[str] = None
    search: Optional[str] = None
    format: str = Field("csv", pattern="^(csv|excel|pdf)$")
    include_summary: bool = Field(True, description="Include summary statistics")


class ErrorResponse(BaseModel):
    """Standard error response format"""
    
    success: bool = False
    error: Dict[str, Any]

    model_config = {
        "json_schema_extra": {
            "example": {
                "success": False,
                "error": {
                    "code": "INVALID_ATTENDANCE_TYPE",
                    "message": "Invalid attendance type provided",
                    "details": {
                        "provided": "X",
                        "allowed": ["P", "A", "L", "PH", "WO", "CO", "0.5P/0.5A"]
                    }
                }
            }
        }
    }


class SuccessResponse(BaseModel):
    """Generic success response"""
    
    success: bool = True
    message: str
    data: Optional[Dict[str, Any]] = None


# Additional utility schemas

class AttendanceValidationError(BaseModel):
    """Validation error details"""
    
    field: str
    message: str
    provided_value: Any
    allowed_values: Optional[List[Any]] = None


class AttendanceAuditLog(BaseModel):
    """Audit log entry for attendance changes"""
    
    employee_code: str
    date: str
    old_value: str
    new_value: str
    reason: str
    modified_by: str
    modified_at: str


class AttendanceStatistics(BaseModel):
    """Detailed attendance statistics"""
    
    present_percentage: float
    absent_percentage: float
    leave_percentage: float
    holiday_percentage: float
    total_working_days: int
    actual_working_days: int