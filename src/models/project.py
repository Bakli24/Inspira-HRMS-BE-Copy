import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.core.enums import ProjectStatusEnum
from src.db.database import Base


class Project(Base):
    """Project management"""

    __tablename__ = "projects"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True) #ProjectName
    project_code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False) #Project Number
    description: Mapped[str | None] = mapped_column(Text) #ProjectDescription
    oracle_project_id: Mapped[str | None] = mapped_column(String(100), unique=True)  # New column for Oracle project ID
    # Client information
    client_name: Mapped[str] = mapped_column(String(255), nullable=False) #PartyName
    client_contact_email: Mapped[str | None] = mapped_column(String(255))
    client_contact_phone: Mapped[str | None] = mapped_column(String(20))
    domain: Mapped[str | None] = mapped_column(String(100))  # Technology domain

    # Project timeline
    start_date: Mapped[date] = mapped_column(Date, nullable=False) #rojectStartDate
    planned_end_date: Mapped[date | None] = mapped_column(Date)#ProjectEndDate
    actual_end_date: Mapped[date | None] = mapped_column(Date)

    # Project team
    project_manager_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )#"ProjectRole": "Project Manager" , "PersonId"
    technical_lead_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    presales_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    sales_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )
    delivery_head_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )#"ProjectRole": "Delivery Head", "PersonId"

    # Location and status
    location_id: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("locations.id")
    )
    status: Mapped[ProjectStatusEnum] = mapped_column(
        Enum(ProjectStatusEnum), default=ProjectStatusEnum.PLANNING
    )#ProjectStatus

    # Contract details
    sow_document_url: Mapped[str | None] = mapped_column(
        String(500)
    )  # Statement of Work
    contract_value: Mapped[float | None] = mapped_column(Numeric(15, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD") #ProjectCurrencyCode

    # Team size and effort
    planned_team_size: Mapped[int | None] = mapped_column()
    current_team_size: Mapped[int] = mapped_column(default=0)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_billable: Mapped[bool] = mapped_column(Boolean, default=True)#"AssignmentType"

    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow) #CreationDate
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    created_by: Mapped[UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("employees.id")
    )#"CreatedBy" string

    # Relationships
    project_manager = relationship("Employee", foreign_keys=[project_manager_id])
    technical_lead = relationship("Employee", foreign_keys=[technical_lead_id])
    presales = relationship("Employee", foreign_keys=[presales_id])
    sales = relationship("Employee", foreign_keys=[sales_id])
    delivery_head = relationship("Employee", foreign_keys=[delivery_head_id])
    location = relationship("Location", back_populates="projects")
    # employees = relationship(
    #     "Employee", foreign_keys="Employee.current_project_id", back_populates="project"
    # ) # Removed as Employee.current_project_id is now an array of UUIDs
    created_by_user = relationship("Employee", foreign_keys=[created_by])
