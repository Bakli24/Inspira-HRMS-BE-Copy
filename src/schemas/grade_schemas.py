from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from src.core.enums import GradeLevelEnum


class GradeBase(BaseModel):
    """Base grade schema"""

    name: str = Field(..., min_length=1, max_length=100)
    code: str = Field(..., min_length=1, max_length=20)
    level: GradeLevelEnum
    description: Optional[str] = None
    min_salary: Optional[Decimal] = Field(None, ge=0)
    max_salary: Optional[Decimal] = Field(None, ge=0)
    parent_grade_id: Optional[UUID] = None
    is_active: bool = True


class GradeCreate(GradeBase):
    """Grade creation schema"""

    pass


class GradeUpdate(BaseModel):
    """Grade update schema"""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    code: Optional[str] = Field(None, min_length=1, max_length=20)
    level: Optional[GradeLevelEnum] = None
    description: Optional[str] = None
    min_salary: Optional[Decimal] = Field(None, ge=0)
    max_salary: Optional[Decimal] = Field(None, ge=0)
    parent_grade_id: Optional[UUID] = None
    is_active: Optional[bool] = None


class GradeInDB(GradeBase):
    """Grade database representation"""

    id: UUID
    created_at: datetime
    updated_at: datetime
    created_by: Optional[UUID] = None

    class Config:
        from_attributes = True


class GradeResponse(GradeInDB):
    """Grade API response schema"""

    pass


class GradeListResponse(BaseModel):
    """Grade list response"""

    items: List[GradeResponse]
    total: int
    page: int
    size: int
    has_next: bool
    has_prev: bool
