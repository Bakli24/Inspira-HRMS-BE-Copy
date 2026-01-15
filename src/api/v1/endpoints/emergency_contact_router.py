from uuid import UUID
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.database import get_async_session
from src.schemas.emergency_contact_schemas import (
    EmergencyContactBase,
    EmergencyContactUpdate,
    EmergencyContactResponse,
)
from src.services.emergency_contact_service import EmergencyContactService

router = APIRouter()

@router.get("/employee/{emp_id}", response_model=List[EmergencyContactResponse])
async def get_employee_emergency_contacts(
    emp_id: UUID,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Get all emergency contacts for a specific employee.
    """
    service = EmergencyContactService(db)
    return await service.get_by_employee_id(emp_id)

@router.post("/employee/{emp_id}", response_model=EmergencyContactResponse, status_code=status.HTTP_201_CREATED)
async def create_emergency_contact(
    emp_id: UUID,
    contact_in: EmergencyContactBase,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Create a new emergency contact for a specific employee.
    Deactivates previous active contacts and syncs with Employee model.
    """
    service = EmergencyContactService(db)
    contact = await service.create_contact(emp_id, contact_in)
    if not contact:
        raise HTTPException(status_code=404, detail="Employee not found")
    return contact

@router.put("/{contact_id}", response_model=EmergencyContactResponse)
async def update_emergency_contact(
    contact_id: UUID,
    contact_in: EmergencyContactUpdate,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Update an emergency contact.
    """
    service = EmergencyContactService(db)
    contact = await service.update_contact(contact_id, contact_in)
    if not contact:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    return contact

@router.delete("/{contact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_emergency_contact(
    contact_id: UUID,
    db: AsyncSession = Depends(get_async_session)
):
    """
    Deactivate an emergency contact.
    """
    service = EmergencyContactService(db)
    success = await service.delete_contact(contact_id)
    if not success:
        raise HTTPException(status_code=404, detail="Emergency contact not found")
    return None