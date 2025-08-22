import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Numeric, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.enums import LocationTypeEnum
from src.db.database import Base


class Location(Base):
    """Office locations and work sites"""

    __tablename__ = "locations"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    location_code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False) # Increased from String(20)
    location_type: Mapped[LocationTypeEnum] = mapped_column(
        Enum(LocationTypeEnum), nullable=False
    )

    # Address details
    address_line1: Mapped[str] = mapped_column(String(255), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(100), nullable=False)
    state: Mapped[str] = mapped_column(String(100), nullable=False)
    postal_code: Mapped[str] = mapped_column(String(20), nullable=False)
    country_id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("countries.id"), nullable=False
    )

    # Geographic coordinates
    latitude: Mapped[float | None] = mapped_column(Numeric(10, 8), nullable=True)
    longitude: Mapped[float | None] = mapped_column(Numeric(11, 8), nullable=True)

    # Contact information
    phone: Mapped[str | None] = mapped_column(String(50)) # Increased from String(20)
    email: Mapped[str | None] = mapped_column(String(255))

    # Operational details
    timezone: Mapped[str | None] = mapped_column(String(50))  # e.g., "Asia/Kolkata"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    capacity: Mapped[int | None] = mapped_column()  # Maximum occupancy

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )

    # Relationships
    country = relationship("Country", back_populates="locations")
    employees = relationship(
        "Employee",
        foreign_keys="Employee.base_location_id",
        back_populates="base_location",
    )
    projects = relationship("Project", back_populates="location")
    # holidays = relationship("Holiday", back_populates="location", lazy="dynamic") # Removed as Holiday model no longer has location_id
    created_by_user = relationship("Employee", foreign_keys=[created_by])
