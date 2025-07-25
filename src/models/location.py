from datetime import datetime
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Enum, Numeric
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid

from src.db.database import Base
from src.core.enums import LocationTypeEnum


class Location(Base):
    """Office locations and work sites"""
    __tablename__ = "locations"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    location_code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    location_type: Mapped[LocationTypeEnum] = mapped_column(Enum(LocationTypeEnum), nullable=False)
    
    # Address details
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[Optional[str]] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    country_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("countries.id"), nullable=False)
    
    # Geographic coordinates
    latitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 8), nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Numeric(11, 8), nullable=True)
    
    # Contact information
    phone: Mapped[Optional[str]] = mapped_column(String(20))
    email: Mapped[Optional[str]] = mapped_column(String(255))
    
    # Operational details
    timezone: Mapped[Optional[str]] = mapped_column(String(50))  # e.g., "Asia/Kolkata"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    capacity: Mapped[Optional[int]] = mapped_column()  # Maximum occupancy
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    country = relationship("Country", back_populates="locations")
    employees = relationship("Employee", foreign_keys="Employee.base_location_id", back_populates="base_location")
    projects = relationship("Project", back_populates="location")
    holidays = relationship("Holiday", back_populates="location", lazy="dynamic")
    created_by_user = relationship("Employee", foreign_keys=[created_by])