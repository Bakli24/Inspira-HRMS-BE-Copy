"""
Pydantic schemas for Group Term Insurance nominee management
"""

from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator


class NomineeBase(BaseModel):
    """Base schema for nominee data"""
    dependant_name: str = Field(..., min_length=1, max_length=255, description="Name of the nominee/dependant")
    relation: str = Field(..., min_length=1, max_length=50, description="Relationship to employee")
    nominee_percentage: int = Field(..., gt=0, le=100, description="Percentage allocation (1-100)")
    date_of_birth: date = Field(..., description="Date of birth of the nominee")
    gender: str = Field(..., pattern="^(Male|Female|Other)$", description="Gender of the nominee")
    mobile_no: Optional[str] = Field(None, max_length=20, description="Mobile number")
    email_id: Optional[str] = Field(None, max_length=255, description="Email address")


class NomineeCreate(NomineeBase):
    """Schema for creating a new nominee"""
    pass


class NomineeUpdate(NomineeBase):
    """Schema for updating a nominee"""
    pass


class NomineeResponse(NomineeBase):
    """Schema for nominee response"""
    id: UUID
    emp_id: UUID
    age: Optional[int] = None
    active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class NomineesCreateRequest(BaseModel):
    """Schema for creating multiple nominees with validation"""
    nominees: List[NomineeCreate] = Field(..., min_length=1, description="List of nominees (minimum 1 required)")

    @model_validator(mode='after')
    def validate_total_percentage(self):
        """Validate total nominee percentage equals 100"""
        total = sum(nominee.nominee_percentage for nominee in self.nominees)
        if total != 100:
            raise ValueError(f'Total nominee percentage must equal 100, got {total}')
        return self


class NomineesUpdateRequest(BaseModel):
    """Schema for updating multiple nominees with validation"""
    nominees: List[NomineeUpdate] = Field(..., min_length=1, description="List of nominees (minimum 1 required)")

    @model_validator(mode='after')
    def validate_total_percentage(self):
        """Validate total nominee percentage equals 100"""
        total = sum(nominee.nominee_percentage for nominee in self.nominees)
        if total != 100:
            raise ValueError(f'Total nominee percentage must equal 100, got {total}')
        return self


class NomineesResponse(BaseModel):
    """Schema for multiple nominees response"""
    nominees: List[NomineeResponse]
    total_count: int
    employee_id: UUID
