from datetime import date
from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class RequesterDetails(BaseModel):
    employee_id: UUID
    employee_name: str
    email: str


class ApproverDetails(BaseModel):
    employee_id: Optional[UUID] = None
    employee_name: Optional[str] = None
    role_name: Optional[str] = None


class ApprovalInboxItem(BaseModel):
    id: int
    requester_id: UUID
    subject: str
    entity_type: str
    date: date
    requester_details: RequesterDetails
    approver_details: ApproverDetails


class ApprovalStatusUpdate(BaseModel):
    approval_request_id: int
    new_status: str  # 'APPROVED' or 'REJECTED'
    comments: Optional[str] = None  # Manager's decision reason/comments
