"""
Approval workflow models for managing approval processes.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from src.db.database import Base

from .rbac import Role


class ApprovalStatus(enum.Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class ApprovalType(enum.Enum):
    LEAVE_REQUEST = "LEAVE_REQUEST"
    TIMESHEET = "TIMESHEET"
    OVERTIME = "OVERTIME"
    EXPENSE = "EXPENSE"
    GENERAL = "GENERAL"
    COMPOFF = "COMPOFF"
    REGULARISATION = "REGULARISATION"


class ApprovalWorkflow(Base):
    """Approval workflow definition."""

    __tablename__ = "approval_workflows"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    description = Column(String(200))
    approval_type = Column(Enum(ApprovalType), nullable=False)
    model_name = Column(String(50), nullable=False)  # leave_request, timesheet, etc.
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workflow_steps = relationship(
        "ApprovalWorkflowStep",
        back_populates="workflow",
        order_by="ApprovalWorkflowStep.step_order",
    )
    approval_requests = relationship("ApprovalRequest", back_populates="workflow")


class ApprovalWorkflowStep(Base):
    """Individual steps in an approval workflow."""

    __tablename__ = "approval_workflow_steps"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("approval_workflows.id"), nullable=False)
    step_order = Column(Integer, nullable=False)
    step_name = Column(String(100), nullable=False)
    approver_role_id = Column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    is_required = Column(Boolean, default=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    workflow = relationship("ApprovalWorkflow", back_populates="workflow_steps")
    approver_role = relationship("Role")
    approval_step_actions = relationship("ApprovalStepAction", back_populates="workflow_step")


class ApprovalRequest(Base):
    """Individual approval request instances."""

    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    workflow_id = Column(Integer, ForeignKey("approval_workflows.id"), nullable=False)
    requester_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    entity_type = Column(String(50), nullable=False)  # leave_request, timesheet
    entity_id = Column(Integer, nullable=False)
    current_step = Column(Integer, default=1)
    status = Column(Enum(ApprovalStatus), default=ApprovalStatus.PENDING)
    request_data = Column(Text)  # JSON data about the request
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    completed_at = Column(DateTime)

    # Relationships
    workflow = relationship("ApprovalWorkflow", back_populates="approval_requests")
    requester = relationship("Employee", foreign_keys=[requester_id])
    step_actions = relationship("ApprovalStepAction", back_populates="approval_request")
    regularization_request = relationship(
        "RegularizationRequest", back_populates="approval_request", uselist=False
    )


class ApprovalStepAction(Base):
    """Actions taken at each step of an approval request."""

    __tablename__ = "approval_step_actions"

    id = Column(Integer, primary_key=True, index=True)
    approval_request_id = Column(Integer, ForeignKey("approval_requests.id"), nullable=False)
    workflow_step_id = Column(Integer, ForeignKey("approval_workflow_steps.id"), nullable=False)
    approver_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    action = Column(Enum(ApprovalStatus), nullable=False)  # approved, rejected
    comments = Column(Text)
    action_taken_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    approval_request = relationship("ApprovalRequest", back_populates="step_actions")
    workflow_step = relationship("ApprovalWorkflowStep", back_populates="approval_step_actions")
    approver = relationship(
        "Employee",
        foreign_keys=[approver_id],
        lazy="selectin",  # Often needed for approval display
        # Note: No back_populates as Employee doesn't track approval_step_actions
    )
