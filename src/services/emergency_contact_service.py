import uuid
from typing import List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime
from sqlalchemy import select, update
from src.models.emergency_contact import EmergencyContact
from src.models.employee import Employee
from src.schemas.emergency_contact_schemas import EmergencyContactBase, EmergencyContactCreate, EmergencyContactUpdate
from src.services.base_service import BaseService

class EmergencyContactService(BaseService[EmergencyContact]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, EmergencyContact)

    async def get_by_employee_id(self, emp_id: uuid.UUID) -> List[EmergencyContact]:
        """
        Get all emergency contacts for a specific employee.
        """
        result = await self.db.execute(
            select(EmergencyContact).where(EmergencyContact.emp_id == emp_id)
        )
        return list(result.scalars().all())

    async def create_contact(self, emp_id: uuid.UUID, contact_in: EmergencyContactBase) -> Optional[EmergencyContact]:
        """
        Create a new emergency contact for an employee.
        Deactivates previous active contacts and syncs with the Employee model.
        """
        # 1. Validate employee exists
        employee = await self.db.get(Employee, emp_id)
        if not employee:
            return None

        # 2. Deactivate previous active contacts for this employee
        await self.db.execute(
            update(EmergencyContact)
            .where(EmergencyContact.emp_id == emp_id, EmergencyContact.is_active == True)
            .values(is_active=False, updated_at=datetime.utcnow())
        )

        # 3. Create new contact
        db_contact = EmergencyContact(
            emp_id=emp_id,
            contact_name=contact_in.contact_name,
            mobile_number=contact_in.mobile_number,
            relation=contact_in.relation,
            is_active=True
        )
        self.db.add(db_contact)

        # 4. Sync Employee record
        employee.emergency_contact_name = contact_in.contact_name
        employee.emergency_contact_phone = contact_in.mobile_number
        employee.emergency_contact_relation = contact_in.relation

        await self.db.commit()
        await self.db.refresh(db_contact)
        return db_contact

    async def update_contact(self, contact_id: uuid.UUID, contact_in: EmergencyContactUpdate) -> Optional[EmergencyContact]:
        """
        Update an emergency contact and sync with Employee if it's the active one.
        """
        contact = await self.get_by_id(contact_id)
        if not contact:
            return None

        # Update the contact record - convert schema to dict for BaseService.update
        update_data = contact_in.model_dump(exclude_unset=True)
        updated_contact = await self.update(contact_id, update_data)

        # If this is the active contact, sync with Employee
        if updated_contact and updated_contact.is_active:
            employee = await self.db.get(Employee, updated_contact.emp_id)
            if employee:
                if contact_in.contact_name is not None:
                    employee.emergency_contact_name = contact_in.contact_name
                if contact_in.mobile_number is not None:
                    employee.emergency_contact_phone = contact_in.mobile_number
                if contact_in.relation is not None:
                    employee.emergency_contact_relation = contact_in.relation
                await self.db.commit()

        return updated_contact

    async def delete_contact(self, contact_id: uuid.UUID) -> bool:
        """
        Deactivate an emergency contact (soft delete) and clear Employee fields if it was active.
        """
        contact = await self.get_by_id(contact_id)
        if not contact:
            return False

        # If it was active, clear employee fields
        if contact.is_active:
            employee = await self.db.get(Employee, contact.emp_id)
            if employee:
                employee.emergency_contact_name = None
                employee.emergency_contact_phone = None
                employee.emergency_contact_relation = None

        await self.update(contact_id, {"is_active": False})
        await self.db.commit()
        return True
