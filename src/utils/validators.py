from datetime import date, datetime
from typing import Optional, Any
from uuid import UUID
import re

class CommonValidators:
    """Centralized validation logic to prevent duplication"""
    
    @staticmethod
    def validate_email(email: str) -> str:
        """Validate and normalize email address"""
        if not email:
            raise ValueError("Email is required")
        
        email = email.strip().lower()
        email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        if not re.match(email_pattern, email):
            raise ValueError(f"Invalid email format: {email}")
        
        return email
    
    @staticmethod
    def validate_uuid(value: Any, field_name: str = "ID") -> UUID:
        """Validate UUID format"""
        if not value:
            raise ValueError(f"{field_name} is required")
        
        try:
            return UUID(str(value))
        except (TypeError, ValueError):
            raise ValueError(f"Invalid {field_name} format: {value}")
    
    @staticmethod
    def validate_date_range(
        start_date: date, 
        end_date: date,
        max_days: Optional[int] = None
    ) -> tuple[date, date]:
        """Validate date range"""
        if not start_date or not end_date:
            raise ValueError("Both start and end dates are required")
        
        if start_date > end_date:
            raise ValueError("Start date must be before or equal to end date")
        
        if max_days:
            delta = (end_date - start_date).days
            if delta > max_days:
                raise ValueError(f"Date range cannot exceed {max_days} days")
        
        return start_date, end_date
    
    @staticmethod
    def validate_phone(phone: str, country_code: str = "+91") -> str:
        """Validate phone number"""
        if not phone:
            raise ValueError("Phone number is required")
        
        # Remove all non-digit characters
        digits = re.sub(r'\D', '', phone)
        
        if len(digits) < 10:
            raise ValueError("Phone number must have at least 10 digits")
        
        return digits
    
    @staticmethod
    def validate_percentage(value: float, field_name: str = "Percentage") -> float:
        """Validate percentage value (0-100)"""
        if value < 0 or value > 100:
            raise ValueError(f"{field_name} must be between 0 and 100")
        return value
    
    @staticmethod
    def validate_required_field(value: Any, field_name: str) -> Any:
        """Validate that a required field has a value"""
        if value is None or (isinstance(value, str) and not value.strip()):
            raise ValueError(f"{field_name} is required")
        return value
    
    @staticmethod
    def validate_positive_number(value: float, field_name: str = "Value") -> float:
        """Validate that a number is positive"""
        if value <= 0:
            raise ValueError(f"{field_name} must be positive")
        return value
    
    @staticmethod
    def validate_non_negative_number(value: float, field_name: str = "Value") -> float:
        """Validate that a number is non-negative"""
        if value < 0:
            raise ValueError(f"{field_name} cannot be negative")
        return value
    
    @staticmethod
    def validate_string_length(
        value: str, 
        min_length: Optional[int] = None, 
        max_length: Optional[int] = None,
        field_name: str = "Field"
    ) -> str:
        """Validate string length constraints"""
        if not isinstance(value, str):
            raise ValueError(f"{field_name} must be a string")
        
        if min_length and len(value) < min_length:
            raise ValueError(f"{field_name} must be at least {min_length} characters long")
        
        if max_length and len(value) > max_length:
            raise ValueError(f"{field_name} cannot exceed {max_length} characters")
        
        return value
    
    @staticmethod
    def validate_employee_id_format(employee_id: str) -> str:
        """Validate employee ID format (alphanumeric, 3-20 chars)"""
        if not employee_id:
            raise ValueError("Employee ID is required")
        
        employee_id = employee_id.strip().upper()
        
        if not re.match(r'^[A-Z0-9]{3,20}$', employee_id):
            raise ValueError("Employee ID must be 3-20 alphanumeric characters")
        
        return employee_id
    
    @staticmethod
    def validate_time_range(start_time: datetime, end_time: datetime) -> tuple[datetime, datetime]:
        """Validate time range"""
        if not start_time or not end_time:
            raise ValueError("Both start and end times are required")
        
        if start_time >= end_time:
            raise ValueError("Start time must be before end time")
        
        return start_time, end_time
    
    @staticmethod
    def validate_choice(value: Any, valid_choices: list, field_name: str = "Field") -> Any:
        """Validate that value is in allowed choices"""
        if value not in valid_choices:
            raise ValueError(f"{field_name} must be one of: {', '.join(map(str, valid_choices))}")
        return value