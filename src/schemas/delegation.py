from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.core.enums import ModuleEnum


class DelegationBase(BaseModel):
    delegate_id: UUID
    module: ModuleEnum
    start_date: datetime = Field(default_factory=datetime.utcnow)
    end_date: datetime | None = None
    notes: str | None = None

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def make_naive(cls, v):
        if isinstance(v, str):
            try:
                dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
                return dt.replace(tzinfo=None)
            except ValueError:
                return v
        if isinstance(v, datetime) and v.tzinfo:
            return v.replace(tzinfo=None)
        return v


class DelegationCreate(DelegationBase):
    pass


class DelegationUpdate(BaseModel):
    end_date: datetime | None = None
    is_active: bool | None = None
    notes: str | None = None


class DelegationResponse(DelegationBase):
    id: UUID
    delegator_id: UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DelegationWithDetails(DelegationResponse):
    delegator_name: str
    delegate_name: str
