import uuid
from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from src.db.database import Base

class EmployeeBenefit(Base):
    """
    Model for Employee Benefits configuration (e.g., Group Term Insurance Sum Assured).
    Maps grades to benefit amounts.
    """
    __tablename__ = "employee_benefits"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    policy_type: Mapped[str] = mapped_column(String(50), default="GTL", nullable=False)
    
    # Grade mapping
    min_grade_code: Mapped[str | None] = mapped_column(String(20)) # e.g. "M0"
    max_grade_code: Mapped[str | None] = mapped_column(String(20)) # e.g. "M2"
    grade: Mapped[str | None] = mapped_column(String(20)) # Specific grade code if applicable
    
    amount: Mapped[float] = mapped_column(Numeric(15, 2), nullable=False)
    
    valid_from: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    valid_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<EmployeeBenefit {self.policy_type} {self.min_grade_code}-{self.max_grade_code}: {self.amount}>"
