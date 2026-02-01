import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Enum, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.enums import ModuleEnum
from src.db.database import Base


class Delegation(Base):
    """
    Model for task delegation from one employee (usually a manager) to another.
    """

    __tablename__ = "delegations"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    # The person who is delegating their authority
    delegator_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # The person who will act on behalf of the delegator
    delegate_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False, index=True
    )

    # The functional area/module being delegated
    module: Mapped[ModuleEnum] = mapped_column(Enum(ModuleEnum), nullable=False, index=True)

    # Validity period
    start_date: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=datetime.utcnow)
    end_date: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)

    # Notes or reason for delegation
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))

    # Relationships
    delegator = relationship("Employee", foreign_keys=[delegator_id], backref="delegations_made")
    delegate = relationship("Employee", foreign_keys=[delegate_id], backref="delegations_received")
    creator = relationship("Employee", foreign_keys=[created_by])

    __table_args__ = (
        Index("ix_delegation_active_period", "is_active", "start_date", "end_date"),
    )

    def __repr__(self):
        return f"<Delegation {self.id}: {self.delegator_id} -> {self.delegate_id} ({self.module})>"
