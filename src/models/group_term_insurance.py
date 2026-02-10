from __future__ import annotations  # needed for forward references
from datetime import date, datetime
from typing import Optional
import uuid
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from src.db.database import Base
from sqlalchemy.orm import relationship
from src.models import Employee  # adjust the import path based on your project


class GroupTermInsurance(Base):
    """
    Model for Group Term Insurance details.
    """
    __tablename__ = "group_term_insurance"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    emp_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    dependant_name: Mapped[str] = mapped_column(String(255), nullable=False)
    relation: Mapped[str] = mapped_column(String(50), nullable=False)
    nominee_percentage: Mapped[int] = mapped_column(Integer, default=0)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(10), nullable=False)
    mobile_no: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email_id: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    employee: Mapped["Employee"] = relationship("Employee", back_populates="term_dependants")
