from datetime import date, datetime
from typing import Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, String, Text, UUID
from sqlalchemy.orm import Mapped, mapped_column
from src.db.database import Base

class GroupTermInsurance(Base):
    __tablename__ = "group_term_insurance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    emp_id: Mapped[str] = mapped_column(String(50))
    dependant_name: Mapped[str] = mapped_column(String(255))
    relation: Mapped[str] = mapped_column(String(50))
    nominee_percentage: Mapped[int] = mapped_column(Integer)
    date_of_birth: Mapped[date] = mapped_column(Date)
    age: Mapped[int] = mapped_column(Integer)
    gender: Mapped[str] = mapped_column(String(10))
    mobile_no: Mapped[str] = mapped_column(String(20))
    email_id: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime | None] = mapped_column(DateTime)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime)
