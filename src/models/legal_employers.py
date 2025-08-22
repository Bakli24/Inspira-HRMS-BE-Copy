import uuid
from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


class LegalEmployer(Base):
    """Legal employer entity"""

    __tablename__ = "legal_employers"

    id: Mapped[UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)

    # Relationships
    employees = relationship("Employee", back_populates="legal_employer")

    def __repr__(self) -> str:
        return f"<LegalEmployer(id={self.id}, name='{self.name}')>"
