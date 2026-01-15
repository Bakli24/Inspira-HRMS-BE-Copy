"""
Pydantic schemas for Group Mediclaim Policy nominee management
"""

from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class GMCNomineeBase(BaseModel):
    """Base schema for GMC nominee data"""
    dependant_name: str = Field(..., min_length=1, max_length=255, description="Name of the nominee/dependant")
    relation: str = Field(..., min_length=1, max_length=50, description="Relationship to employee")
    date_of_birth: date = Field(..., description="Date of birth of the nominee")
    gender: str = Field(..., pattern="^(Male|Female|Other)$", description="Gender of the nominee")
    mobile_no: Optional[str] = Field(None, max_length=20, description="Mobile number")
    email_id: Optional[str] = Field(None, max_length=255, description="Email address")


class GMCNomineeCreate(GMCNomineeBase):
    """Schema for creating a new GMC nominee"""
    pass


class GMCNomineeUpdate(GMCNomineeBase):
    """Schema for updating a GMC nominee"""
    pass


class GMCNomineeResponse(GMCNomineeBase):
    """Schema for GMC nominee response"""
    id: UUID
    emp_id: UUID
    age: Optional[int] = None
    active: bool
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class GMCNomineesCreateRequest(BaseModel):
    """Schema for creating multiple GMC nominees"""
    nominees: List[GMCNomineeCreate] = Field(..., min_length=1, description="List of nominees")


class GMCNomineesUpdateRequest(BaseModel):
    """Schema for updating multiple GMC nominees"""
    nominees: List[GMCNomineeUpdate] = Field(..., min_length=1, description="List of nominees")


class GMCNomineesResponse(BaseModel):
    """Schema for multiple GMC nominees response"""
    nominees: List[GMCNomineeResponse]
    total_count: int
    employee_id: UUID
