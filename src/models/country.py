from datetime import datetime
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid

from src.db.database import Base


class Country(Base):
    """Country master data"""
    __tablename__ = "countries"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    iso_code_2: Mapped[str] = mapped_column(String(2), unique=True, nullable=False)  # ISO 3166-1 alpha-2
    iso_code_3: Mapped[str] = mapped_column(String(3), unique=True, nullable=False)  # ISO 3166-1 alpha-3
    phone_code: Mapped[str] = mapped_column(String(10), nullable=False)
    currency_code: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)  # ISO 4217
    currency_symbol: Mapped[Optional[str]] = mapped_column(String(5), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    locations = relationship("Location", back_populates="country")
    created_by_user = relationship("Employee", foreign_keys=[created_by])