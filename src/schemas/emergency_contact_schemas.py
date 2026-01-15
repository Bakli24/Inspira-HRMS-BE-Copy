from uuid import UUID
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, model_validator

class EmergencyContactBase(BaseModel):
    contact_name: Optional[str] = Field(None, max_length=200)
    mobile_number: Optional[str] = Field(None, max_length=20)
    relation: Optional[str] = Field(None, max_length=100)
    is_active: bool = True

    @model_validator(mode='before')
    @classmethod
    def map_fields(cls, data: dict) -> dict:
        if not isinstance(data, dict):
            return data
            
        # Map name variations
        if not data.get('contact_name'):
            data['contact_name'] = data.get('emergency_contact_name') or data.get('name')
            
        # Map phone variations
        if not data.get('mobile_number'):
            data['mobile_number'] = data.get('emergency_contact_phone') or data.get('phone')
            
        # Map relation variations
        if not data.get('relation'):
            data['relation'] = data.get('emergency_contact_relation')
            
        return data

class EmergencyContactCreate(EmergencyContactBase):
    emp_id: UUID

class EmergencyContactUpdate(BaseModel):
    contact_name: Optional[str] = Field(None, max_length=200)
    mobile_number: Optional[str] = Field(None, max_length=20)
    relation: Optional[str] = Field(None, max_length=100)
    is_active: Optional[bool] = None

class EmergencyContactResponse(EmergencyContactBase):
    id: UUID
    emp_id: UUID
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
