from datetime import datetime, date
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, Date, ForeignKey, Text, Enum, Numeric
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid

from src.db.database import Base
from src.core.enums import ProjectStatusEnum


class Project(Base):
    """Project management"""
    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    project_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    
    # Client information
    client_name: Mapped[str] = mapped_column(String(255), nullable=False)
    client_contact_email: Mapped[Optional[str]] = mapped_column(String(255))
    client_contact_phone: Mapped[Optional[str]] = mapped_column(String(20))
    domain: Mapped[Optional[str]] = mapped_column(String(100))  # Technology domain
    
    # Project timeline
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    planned_end_date: Mapped[Optional[date]] = mapped_column(Date)
    actual_end_date: Mapped[Optional[date]] = mapped_column(Date)
    
    # Project team
    project_manager_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    technical_lead_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    presales_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    sales_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    delivery_head_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Location and status
    location_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("locations.id"))
    status: Mapped[ProjectStatusEnum] = mapped_column(Enum(ProjectStatusEnum), default=ProjectStatusEnum.PLANNING)
    
    # Contract details
    sow_document_url: Mapped[Optional[str]] = mapped_column(String(500))  # Statement of Work
    contract_value: Mapped[Optional[float]] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    
    # Team size and effort
    planned_team_size: Mapped[Optional[int]] = mapped_column()
    current_team_size: Mapped[int] = mapped_column(default=0)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_billable: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    project_manager = relationship("Employee", foreign_keys=[project_manager_id])
    technical_lead = relationship("Employee", foreign_keys=[technical_lead_id])
    presales = relationship("Employee", foreign_keys=[presales_id])
    sales = relationship("Employee", foreign_keys=[sales_id])
    delivery_head = relationship("Employee", foreign_keys=[delivery_head_id])
    location = relationship("Location", back_populates="projects")
    employees = relationship("Employee", foreign_keys="Employee.current_project_id", back_populates="project")
    created_by_user = relationship("Employee", foreign_keys=[created_by])