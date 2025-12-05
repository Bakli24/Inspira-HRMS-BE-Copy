"""
API endpoints for Group Term Insurance nominee management
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.core.enums import AuditActionEnum, ModuleEnum
from src.db.database import get_async_session
from src.models.employee import Employee
from src.schemas.group_term_insurance_schemas import (
    NomineeResponse,
    NomineesCreateRequest,
    NomineesResponse,
    NomineesUpdateRequest,
)
from src.services.audit_service import AuditService
from src.services.group_term_insurance_service import GroupTermInsuranceService
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors

router = APIRouter(prefix="/nominees", tags=["Group Term Insurance"])


@router.get("")
@handle_service_errors("Get nominees")
async def get_nominees(
    employee_id: Optional[UUID] = None,
    active: bool = True,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Fetch nominees for an employee
    
    - **employee_id**: Optional. If not provided, uses current user's ID
    - **active**: Filter by active status (default: true)
    
    Authorization:
    - Employees can only view their own nominees
    - HR/Managers can view any employee's nominees
    """
    target_employee_id = employee_id or current_user.id

    # Authorization check
    if target_employee_id != current_user.id:
        if not (current_user.is_hr or current_user.is_manager):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own nominees. HR/Manager access required to view others.",
            )

    service = GroupTermInsuranceService(session)
    nominees = await service.get_active_nominees(target_employee_id, active_only=active)

    nominees_data = [NomineeResponse.model_validate(nominee) for nominee in nominees]

    response = NomineesResponse(
        nominees=nominees_data,
        total_count=len(nominees_data),
        employee_id=target_employee_id,
    )

    return APIResponse.success(data=response, message="Nominees retrieved successfully")


@router.post("", status_code=status.HTTP_201_CREATED)
@handle_db_transaction(
    commit_transaction=True, success_message="Nominees created successfully"
)
@handle_service_errors("Create nominees")
async def create_nominees(
    request: Request,
    nominees_request: NomineesCreateRequest,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Create new nominees for an employee (deactivates old ones first)
    
    - **employee_id**: Optional. If not provided, uses current user's ID
    - **nominees**: List of nominee objects (minimum 3 required)
    
    Business Logic:
    - Validates total nominee_percentage equals 100
    - Validates minimum 3 nominees
    - Sets active=false for all existing active nominees
    - Inserts new nominees with active=true
    - Uses database transaction (rollback on failure)
    
    Authorization:
    - Employees can only create their own nominees
    - HR can create nominees for any employee
    """
    target_employee_id = employee_id or current_user.id

    # Authorization check
    if target_employee_id != current_user.id:
        if not current_user.is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only create your own nominees. HR access required to create for others.",
            )

    service = GroupTermInsuranceService(session)

    # Convert Pydantic models to dictionaries
    nominees_data = [nominee.model_dump() for nominee in nominees_request.nominees]

    # Create nominees
    created_nominees = await service.create_nominees(target_employee_id, nominees_data)

    # Audit logging
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.CREATE,
        resource_type="group_term_insurance_nominees",
        resource_id=str(target_employee_id),
        module=ModuleEnum.HR,
        request=request,
        details={
            "action": "nominees_created",
            "employee_id": str(target_employee_id),
            "nominee_count": len(created_nominees),
            "total_percentage": sum(n.nominee_percentage for n in created_nominees),
        },
    )

    nominees_response = [NomineeResponse.model_validate(nominee) for nominee in created_nominees]

    response = NomineesResponse(
        nominees=nominees_response,
        total_count=len(nominees_response),
        employee_id=target_employee_id,
    )

    return response


@router.put("")
@handle_db_transaction(
    commit_transaction=True, success_message="Nominees updated successfully"
)
@handle_service_errors("Update nominees")
async def update_nominees(
    request: Request,
    nominees_request: NomineesUpdateRequest,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Update nominees (same as POST - deactivate old, insert new)
    
    - **employee_id**: Optional. If not provided, uses current user's ID
    - **nominees**: List of nominee objects (minimum 3 required)
    
    Same logic as POST endpoint
    
    Authorization:
    - Employees can only update their own nominees
    - HR can update nominees for any employee
    """
    target_employee_id = employee_id or current_user.id

    # Authorization check
    if target_employee_id != current_user.id:
        if not current_user.is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own nominees. HR access required to update for others.",
            )

    service = GroupTermInsuranceService(session)

    # Convert Pydantic models to dictionaries
    nominees_data = [nominee.model_dump() for nominee in nominees_request.nominees]

    # Update nominees
    updated_nominees = await service.update_nominees(target_employee_id, nominees_data)

    # Audit logging
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.UPDATE,
        resource_type="group_term_insurance_nominees",
        resource_id=str(target_employee_id),
        module=ModuleEnum.HR,
        request=request,
        details={
            "action": "nominees_updated",
            "employee_id": str(target_employee_id),
            "nominee_count": len(updated_nominees),
            "total_percentage": sum(n.nominee_percentage for n in updated_nominees),
        },
    )

    nominees_response = [NomineeResponse.model_validate(nominee) for nominee in updated_nominees]

    response = NomineesResponse(
        nominees=nominees_response,
        total_count=len(nominees_response),
        employee_id=target_employee_id,
    )

    return response


@router.get("/history")
@handle_service_errors("Get nominee history")
async def get_nominee_history(
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Get all nominees including inactive (audit trail)
    
    - **employee_id**: Optional. If not provided, uses current user's ID
    
    Returns all nominees with active status, ordered by created_at descending
    
    Authorization:
    - Employees can only view their own history
    - HR/Managers can view any employee's history
    """
    target_employee_id = employee_id or current_user.id

    # Authorization check
    if target_employee_id != current_user.id:
        if not (current_user.is_hr or current_user.is_manager):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own nominee history. HR/Manager access required to view others.",
            )

    service = GroupTermInsuranceService(session)
    all_nominees = await service.get_nominee_history(target_employee_id)

    nominees_data = [NomineeResponse.model_validate(nominee) for nominee in all_nominees]

    response = NomineesResponse(
        nominees=nominees_data,
        total_count=len(nominees_data),
        employee_id=target_employee_id,
    )

    return APIResponse.success(
        data=response, message="Nominee history retrieved successfully"
    )


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
@handle_db_transaction(
    commit_transaction=True, success_message="Nominees deactivated successfully"
)
@handle_service_errors("Delete nominees")
async def delete_nominees(
    request: Request,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Soft delete - set all active nominees to inactive
    
    - **employee_id**: Optional. If not provided, uses current user's ID
    
    Returns 204 No Content on success
    
    Authorization:
    - Employees can only delete their own nominees
    - HR can delete nominees for any employee
    """
    target_employee_id = employee_id or current_user.id

    # Authorization check
    if target_employee_id != current_user.id:
        if not current_user.is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own nominees. HR access required to delete for others.",
            )

    service = GroupTermInsuranceService(session)
    deactivated_count = await service.deactivate_nominees(target_employee_id)

    # Audit logging
    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.DELETE,
        resource_type="group_term_insurance_nominees",
        resource_id=str(target_employee_id),
        module=ModuleEnum.HR,
        request=request,
        details={
            "action": "nominees_deactivated",
            "employee_id": str(target_employee_id),
            "deactivated_count": deactivated_count,
        },
    )

    return None  # 204 No Content
