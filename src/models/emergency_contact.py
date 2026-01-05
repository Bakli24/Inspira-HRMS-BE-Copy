import uuid
from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from src.db.database import Base
from src.services.encryption_service import EncryptedType

class EmergencyContact(Base):
    """
    Model for storing multiple emergency contacts for an employee.
    """
    __tablename__ = "emergency_contacts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    emp_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    
    contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    mobile_number: Mapped[str | None] = mapped_column(EncryptedType(20), nullable=True)
    relation: Mapped[str | None] = mapped_column(String(100), nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationship
    employee: Mapped["Employee"] = relationship("Employee", back_populates="emergency_contacts")

    def __repr__(self):
        return f"<EmergencyContact {self.contact_name} ({self.relation}) for Employee {self.emp_id}>"
