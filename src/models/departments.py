import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


class Department(Base):
    """Department management with hierarchical structure"""

    __tablename__ = "departments"
    __table_args__ = {'extend_existing': True}
    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text)

    # Hierarchical structure
    parent_department_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id")
    )
    department_head_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # Status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )
    created_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # Relationships
    parent_department = relationship(
        "Department", 
        remote_side=[id], 
        back_populates="child_departments",
        lazy="selectin"  # Often needed for hierarchy display
    )
    child_departments = relationship(
        "Department", 
        back_populates="parent_department",
        cascade="all, delete-orphan",
        lazy="select",  # Load on demand to avoid large collections
        passive_deletes=True
    )
    department_head = relationship(
        "Employee", 
        foreign_keys=[department_head_id],
        back_populates="headed_department",
        lazy="selectin",  # Often needed when displaying department info
        overlaps="employees"
    )
    employees = relationship(
        "Employee", 
        foreign_keys="Employee.department_id",
        back_populates="department",
        lazy="select",  # Large collections, load on demand
        cascade="save-update",  # Don't delete employees when department is deleted
        overlaps="department_head"
    )
    created_by_user = relationship(
        "Employee", 
        foreign_keys=[created_by],
        lazy="select",  # Rarely accessed
        overlaps="employees,department_head"
    )

    def __repr__(self) -> str:
        return f"<Department(id={self.id}, name='{self.name}', code='{self.code}')>"