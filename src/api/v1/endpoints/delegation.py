from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.api.v1.dependencies.auth import get_current_user, get_current_manager_user
from src.db.database import get_async_session
from src.models.delegation import Delegation
from src.models.employee import Employee
from src.schemas.delegation import DelegationCreate, DelegationResponse, DelegationUpdate, DelegationWithDetails
from src.services.delegation_service import DelegationService
from src.utils.response_handler import APIResponse, handle_db_transaction

router = APIRouter(prefix="/delegations", tags=["delegations"])


@router.post("/")
@handle_db_transaction(commit_transaction=True, success_message="Delegation created successfully")
async def create_delegation(
    delegation_in: DelegationCreate,
    current_user: Employee = Depends(get_current_manager_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Create a new delegation. Only managers can delegate.
    """
    service = DelegationService(db)
    
    # Check if delegate exists
    result = await db.execute(select(Employee).where(Employee.id == delegation_in.delegate_id))
    delegate = result.scalar_one_or_none()
    if not delegate:
        raise HTTPException(status_code=404, detail="Delegate employee not found")
        
    # Prevent self-delegation
    if delegation_in.delegate_id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delegate to yourself")

    delegation = await service.create_delegation(
        delegator_id=current_user.id,
        obj_in=delegation_in,
        created_by=current_user.id
    )
    return delegation


@router.get("/", response_model=list[DelegationWithDetails])
async def list_delegations(
    mode: str = Query("my_delegations", description="my_delegations, delegated_to_me"),
    db: AsyncSession = Depends(get_async_session),
    current_user: Employee = Depends(get_current_user),
):
    """
    List delegations. 
    mode='my_delegations': Delegations I have created.
    mode='delegated_to_me': Delegations I have received.
    """
    query = select(Delegation).options(
        selectinload(Delegation.delegator),
        selectinload(Delegation.delegate)
    )
    
    if mode == "my_delegations":
        query = query.where(Delegation.delegator_id == current_user.id)
    else:
        query = query.where(Delegation.delegate_id == current_user.id)
        
    result = await db.execute(query)
    delegations = result.scalars().all()
    
    responses = []
    for d in delegations:
        responses.append(DelegationWithDetails(
            id=d.id,
            delegator_id=d.delegator_id,
            delegate_id=d.delegate_id,
            module=d.module,
            start_date=d.start_date,
            end_date=d.end_date,
            notes=d.notes,
            is_active=d.is_active,
            created_at=d.created_at,
            updated_at=d.updated_at,
            delegator_name=d.delegator.display_name if d.delegator else "Unknown",
            delegate_name=d.delegate.display_name if d.delegate else "Unknown"
        ))
    return responses


@router.put("/{delegation_id}")
@handle_db_transaction(commit_transaction=True, success_message="Delegation updated successfully")
async def update_delegation(
    delegation_id: UUID,
    delegation_in: DelegationUpdate,
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Update or revoke a delegation.
    """
    service = DelegationService(db)
    delegation = await service.get_by_id(delegation_id)
    
    if not delegation:
        raise HTTPException(status_code=404, detail="Delegation not found")
        
    # Only delegator can update
    if delegation.delegator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to update this delegation")
        
    update_data = delegation_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(delegation, field, value)
        
    delegation.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(delegation)
    return delegation


@router.delete("/{delegation_id}")
@handle_db_transaction(commit_transaction=True, success_message="Delegation revoked successfully")
async def revoke_delegation(
    delegation_id: UUID,
    current_user: Employee = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """
    Revoke a delegation.
    """
    service = DelegationService(db)
    delegation = await service.get_by_id(delegation_id)
    
    if not delegation:
        raise HTTPException(status_code=404, detail="Delegation not found")
        
    if delegation.delegator_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to revoke this delegation")
        
    delegation.is_active = False
    delegation.updated_at = datetime.utcnow()
    await db.commit()
    return {"message": "Delegation revoked"}
