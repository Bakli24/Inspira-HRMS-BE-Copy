"""
API endpoints for Group Mediclaim Policy nominee management
"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.v1.dependencies.auth import get_current_user
from src.core.enums import AuditActionEnum, ModuleEnum
from src.db.database import get_async_session
from src.models.employee import Employee
from src.schemas.group_mediclaim_policy_schemas import (
    GMCNomineeResponse,
    GMCNomineesCreateRequest,
    GMCNomineesResponse,
    GMCNomineesUpdateRequest,
)
from src.services.audit_service import AuditService
from src.services.group_mediclaim_policy_service import GroupMediclaimPolicyService
from src.utils.response_handler import APIResponse, handle_db_transaction, handle_service_errors

router = APIRouter(prefix="/group-mediclaim-policy/nominees", tags=["Group Mediclaim Policy"])


@router.get("")
@handle_service_errors("Get GMC nominees")
async def get_nominees(
    employee_id: Optional[UUID] = None,
    active: bool = True,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Fetch nominees for Group Mediclaim Policy"""
    target_employee_id = employee_id or current_user.id

    if target_employee_id != current_user.id:
        if not (current_user.is_hr or current_user.is_manager):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only view your own nominees. HR/Manager access required to view others.",
            )

    service = GroupMediclaimPolicyService(session)
    nominees = await service.get_active_nominees(target_employee_id, active_only=active)

    nominees_data = [GMCNomineeResponse.model_validate(nominee) for nominee in nominees]

    response = GMCNomineesResponse(
        nominees=nominees_data,
        total_count=len(nominees_data),
        employee_id=target_employee_id,
    )

    return APIResponse.success(data=response, message="GMC nominees retrieved successfully")


@router.post("", status_code=status.HTTP_201_CREATED)
@handle_db_transaction(
    commit_transaction=True, success_message="GMC nominees created successfully"
)
@handle_service_errors("Create GMC nominees")
async def create_nominees(
    request: Request,
    nominees_request: GMCNomineesCreateRequest,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Create new GMC nominees"""
    target_employee_id = employee_id or current_user.id

    if target_employee_id != current_user.id:
        if not current_user.is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only create your own nominees. HR access required to create for others.",
            )

    service = GroupMediclaimPolicyService(session)
    nominees_data = [nominee.model_dump() for nominee in nominees_request.nominees]
    created_nominees = await service.create_nominees(target_employee_id, nominees_data)

    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.CREATE,
        resource_type="group_mediclaim_policy_nominees",
        resource_id=str(target_employee_id),
        module=ModuleEnum.HR,
        request=request,
        details={
            "action": "gmc_nominees_created",
            "employee_id": str(target_employee_id),
            "nominee_count": len(created_nominees),
        },
    )

    nominees_response = [GMCNomineeResponse.model_validate(nominee) for nominee in created_nominees]

    response = GMCNomineesResponse(
        nominees=nominees_response,
        total_count=len(nominees_response),
        employee_id=target_employee_id,
    )

    return response


@router.put("")
@handle_db_transaction(
    commit_transaction=True, success_message="GMC nominees updated successfully"
)
@handle_service_errors("Update GMC nominees")
async def update_nominees(
    request: Request,
    nominees_request: GMCNomineesUpdateRequest,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Update GMC nominees"""
    target_employee_id = employee_id or current_user.id

    if target_employee_id != current_user.id:
        if not current_user.is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only update your own nominees. HR access required to update for others.",
            )

    service = GroupMediclaimPolicyService(session)
    nominees_data = [nominee.model_dump() for nominee in nominees_request.nominees]
    updated_nominees = await service.update_nominees(target_employee_id, nominees_data)

    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.UPDATE,
        resource_type="group_mediclaim_policy_nominees",
        resource_id=str(target_employee_id),
        module=ModuleEnum.HR,
        request=request,
        details={
            "action": "gmc_nominees_updated",
            "employee_id": str(target_employee_id),
            "nominee_count": len(updated_nominees),
        },
    )

    nominees_response = [GMCNomineeResponse.model_validate(nominee) for nominee in updated_nominees]

    response = GMCNomineesResponse(
        nominees=nominees_response,
        total_count=len(nominees_response),
        employee_id=target_employee_id,
    )

    return response


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
@handle_db_transaction(
    commit_transaction=True, success_message="GMC nominees deactivated successfully"
)
@handle_service_errors("Delete GMC nominees")
async def delete_nominees(
    request: Request,
    employee_id: Optional[UUID] = None,
    current_user: Employee = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """Soft delete GMC nominees"""
    target_employee_id = employee_id or current_user.id

    if target_employee_id != current_user.id:
        if not current_user.is_hr:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only delete your own nominees. HR access required to delete for others.",
            )

    service = GroupMediclaimPolicyService(session)
    deactivated_count = await service.deactivate_nominees(target_employee_id)

    await AuditService.log_data_access(
        db=session,
        employee_id=str(current_user.id),
        action=AuditActionEnum.DELETE,
        resource_type="group_mediclaim_policy_nominees",
        resource_id=str(target_employee_id),
        module=ModuleEnum.HR,
        request=request,
        details={
            "action": "gmc_nominees_deactivated",
            "employee_id": str(target_employee_id),
            "deactivated_count": deactivated_count,
        },
    )

    return None
