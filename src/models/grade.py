import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.enums import GradeLevelEnum
from src.db.database import Base


class Grade(Base):
    """Employee grade/level structure"""

    __tablename__ = "grades"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    level: Mapped[GradeLevelEnum] = mapped_column(Enum(GradeLevelEnum), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)

    # Compensation bands (optional - could be in separate compensation module)
    min_salary: Mapped[float | None] = mapped_column(Numeric(15, 2))
    max_salary: Mapped[float | None] = mapped_column(Numeric(15, 2))
    # currency: Mapped[str | None] = mapped_column(String(3), default="USD")

    # Hierarchy
    parent_grade_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("grades.id")
    )
    # sort_order: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # Relationships
    parent_grade = relationship(
        "Grade", remote_side=[id], foreign_keys=[parent_grade_id]
    )
    employees = relationship(
        "Employee", foreign_keys="Employee.grade_id", back_populates="grade"
    )
    created_by_user = relationship("Employee", foreign_keys=[created_by])
