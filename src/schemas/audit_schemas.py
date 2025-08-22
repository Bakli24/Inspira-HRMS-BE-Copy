"""Audit-related Pydantic schemas"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class AuditLogResponse(BaseModel):
    """Response schema for audit log entries"""
    
    id: UUID
    action: str
    description: str
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    timestamp: datetime
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class AuditLogListResponse(BaseModel):
    """Response schema for paginated audit log list"""
    
    items: List[AuditLogResponse]
    total: int
    page: int
    limit: int
    has_next: bool
    has_prev: bool


class AuditActivityQuery(BaseModel):
    """Query parameters for audit activity endpoint"""
    
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)
    action_filter: Optional[str] = None  # Comma-separated action types
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None