from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class LegalEmployerBase(BaseModel):
    """Base legal employer schema"""

    name: str = Field(..., min_length=1, max_length=255)


class LegalEmployerCreate(LegalEmployerBase):
    """Legal employer creation schema"""

    pass


class LegalEmployerUpdate(BaseModel):
    """Legal employer update schema"""

    name: Optional[str] = Field(None, min_length=1, max_length=255)


class LegalEmployerInDB(LegalEmployerBase):
    """Legal employer database representation"""

    id: UUID

    class Config:
        from_attributes = True


class LegalEmployerResponse(LegalEmployerInDB):
    """Legal employer API response schema"""

    pass


class LegalEmployerListResponse(BaseModel):
    """Legal employer list response"""

    items: List[LegalEmployerResponse]
    total: int
    page: int
    size: int
    has_next: bool
    has_prev: bool
