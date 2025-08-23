"""
New workflow system models - separate from the approval system.
This provides a more flexible workflow management system.
"""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from src.db.database import Base


class WorkflowType(enum.Enum):
    ATTENDANCE_REGULARIZATION = "ATTENDANCE_REGULARIZATION"
    COMP_OFF_APPLICATION = "COMP_OFF_APPLICATION"
    COMP_OFF_REDEMPTION = "COMP_OFF_REDEMPTION"
    LEAVE_APPLICATION = "LEAVE_APPLICATION"
    PERFORMANCE_EVALUATION = "PERFORMANCE_EVALUATION"
    REIMBURSEMENT = "REIMBURSEMENT"
    OVERTIME_REQUEST = "OVERTIME_REQUEST"
    WFH_REQUEST = "WFH_REQUEST"
    CUSTOM = "CUSTOM"


class WorkflowStatus(enum.Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    IN_PROGRESS = "IN_PROGRESS"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class ApprovalStepStatus(enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SKIPPED = "SKIPPED"
    DELEGATED = "DELEGATED"


class WorkflowDefinition(Base):
    """Workflow definition/template."""

    __tablename__ = "workflow_definitions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    name = Column(String(200), nullable=False)
    workflow_type = Column(Enum(WorkflowType, name="workflowtype"), nullable=False, index=True)
    description = Column(Text)
    version = Column(String(20), default="1.0")
    max_approval_days = Column(Integer, default=30)
    requires_hr_approval = Column(Boolean, default=False)
    allow_self_approval = Column(Boolean, default=False)
    approval_chain = Column(JSON)  # Stores the approval chain configuration
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workflow_instances = relationship("WorkflowInstance", back_populates="workflow_definition")


class WorkflowInstance(Base):
    """Individual workflow instance."""

    __tablename__ = "workflow_instances"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    workflow_definition_id = Column(
        UUID(as_uuid=True), ForeignKey("workflow_definitions.id"), nullable=False
    )
    requester_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    title = Column(String(300), nullable=False)
    status = Column(
        Enum(WorkflowStatus, name="workflowstatus"), default=WorkflowStatus.DRAFT, index=True
    )
    priority = Column(String(20), default="NORMAL")  # LOW, NORMAL, HIGH, URGENT
    is_urgent = Column(Boolean, default=False)
    current_level = Column(Integer, default=1)
    data = Column(JSON)  # Workflow-specific data
    reference_type = Column(String(50))  # Related entity type
    reference_id = Column(UUID(as_uuid=True))  # Related entity ID

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    submitted_at = Column(DateTime)
    completed_at = Column(DateTime)
    expires_at = Column(DateTime)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workflow_definition = relationship("WorkflowDefinition", back_populates="workflow_instances")
    requester = relationship("Employee", foreign_keys=[requester_id])
    approval_steps = relationship(
        "ApprovalStep", back_populates="workflow_instance", order_by="ApprovalStep.step_level"
    )


class ApprovalStep(Base):
    """Individual approval step within a workflow instance."""

    __tablename__ = "approval_steps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    workflow_instance_id = Column(
        UUID(as_uuid=True), ForeignKey("workflow_instances.id"), nullable=False
    )
    step_level = Column(Integer, nullable=False)
    step_name = Column(String(200), nullable=False)
    approver_type = Column(String(50), nullable=False)  # MANAGER, HR, ADMIN, etc.
    assigned_to_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"))
    delegated_from_id = Column(UUID(as_uuid=True), ForeignKey("employees.id"))
    status = Column(
        Enum(ApprovalStepStatus, name="approvalstatus"), default=ApprovalStepStatus.PENDING
    )
    action = Column(Enum(ApprovalStepStatus, name="approvalstatus"))  # The actual action taken
    comments = Column(Text)
    is_required = Column(Boolean, default=True)
    can_delegate = Column(Boolean, default=True)
    auto_approve_after_hours = Column(Integer)
    attachments = Column(JSON)

    # Timestamps
    assigned_at = Column(DateTime, default=datetime.utcnow)
    due_date = Column(DateTime)
    responded_at = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    workflow_instance = relationship("WorkflowInstance", back_populates="approval_steps")
    assigned_to = relationship("Employee", foreign_keys=[assigned_to_id])
    delegated_from = relationship("Employee", foreign_keys=[delegated_from_id])
