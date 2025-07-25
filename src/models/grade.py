from datetime import datetime
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, Enum, Numeric
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid

from src.db.database import Base
from src.core.enums import GradeLevelEnum


class Grade(Base):
    """Employee grade/level structure"""
    __tablename__ = "grades"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    level: Mapped[GradeLevelEnum] = mapped_column(Enum(GradeLevelEnum), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    
    # Compensation bands (optional - could be in separate compensation module)
    min_salary: Mapped[Optional[float]] = mapped_column(Numeric(15, 2))
    max_salary: Mapped[Optional[float]] = mapped_column(Numeric(15, 2))
    currency: Mapped[Optional[str]] = mapped_column(String(3), default="USD")
    
    # Hierarchy
    parent_grade_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("grades.id"))
    sort_order: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    parent_grade = relationship("Grade", remote_side=[id], foreign_keys=[parent_grade_id])
    employees = relationship("Employee", foreign_keys="Employee.grade_id", back_populates="grade")
    created_by_user = relationship("Employee", foreign_keys=[created_by])