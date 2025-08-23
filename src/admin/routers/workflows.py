from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import and_, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.database import get_async_session
from src.models.employee import Employee
from src.models.workflow_system import (
    ApprovalStep,
    WorkflowDefinition,
    WorkflowInstance,
    WorkflowStatus,
    WorkflowType,
)

from ..dependencies.auth import require_admin

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("", response_class=HTMLResponse)
async def workflows_dashboard(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """Workflow analytics and management dashboard"""
    try:
        # Get workflow statistics using new workflow system
        stats_query = select(
            func.count(WorkflowInstance.id).label("total_requests"),
            func.count(WorkflowInstance.id)
            .filter(WorkflowInstance.status == WorkflowStatus.IN_PROGRESS)
            .label("pending_requests"),
            func.count(WorkflowInstance.id)
            .filter(WorkflowInstance.status == WorkflowStatus.APPROVED)
            .label("approved_requests"),
            func.count(WorkflowInstance.id)
            .filter(WorkflowInstance.status == WorkflowStatus.REJECTED)
            .label("rejected_requests"),
        )
        stats_result = await db.execute(stats_query)
        stats = stats_result.first()

        # Get recent workflow activity
        recent_query = (
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.requester),
                selectinload(WorkflowInstance.workflow_definition),
            )
            .order_by(desc(WorkflowInstance.created_at))
            .limit(10)
        )
        recent_result = await db.execute(recent_query)
        recent_workflows = recent_result.scalars().all()

        # Get workflow types distribution
        types_query = (
            select(WorkflowDefinition.workflow_type, func.count(WorkflowInstance.id).label("count"))
            .join(WorkflowInstance)
            .group_by(WorkflowDefinition.workflow_type)
        )
        types_result = await db.execute(types_query)
        workflow_types = types_result.all()

        # Get approval time metrics (last 30 days)
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        metrics_query = select(WorkflowInstance).where(
            and_(
                WorkflowInstance.created_at >= thirty_days_ago,
                WorkflowInstance.status.in_([WorkflowStatus.APPROVED, WorkflowStatus.REJECTED]),
            )
        )
        metrics_result = await db.execute(metrics_query)
        completed_workflows = metrics_result.scalars().all()

        # Calculate average approval time
        approval_times = []
        for workflow in completed_workflows:
            if workflow.completed_at and workflow.created_at:
                time_diff = workflow.completed_at - workflow.created_at
                approval_times.append(time_diff.total_seconds() / 3600)  # in hours

        avg_approval_time = sum(approval_times) / len(approval_times) if approval_times else 0

        # Get pending workflows by approver
        from src.models.workflow_system import ApprovalStepStatus

        pending_query = (
            select(ApprovalStep)
            .options(
                selectinload(ApprovalStep.assigned_to), selectinload(ApprovalStep.workflow_instance)
            )
            .where(ApprovalStep.status == ApprovalStepStatus.PENDING)
            .limit(5)
        )
        pending_result = await db.execute(pending_query)
        pending_by_approver = pending_result.scalars().all()

        return templates.TemplateResponse(
            "workflows/dashboard.html",
            {
                "request": request,
                "current_user": current_user,
                "stats": {
                    "total_requests": stats.total_requests or 0,
                    "pending_requests": stats.pending_requests or 0,
                    "approved_requests": stats.approved_requests or 0,
                    "rejected_requests": stats.rejected_requests or 0,
                    "approval_rate": round(
                        (stats.approved_requests or 0) / max(stats.total_requests or 1, 1) * 100, 1
                    ),
                    "avg_approval_time": round(avg_approval_time, 1),
                },
                "recent_workflows": recent_workflows,
                "workflow_types": workflow_types,
                "pending_by_approver": pending_by_approver,
            },
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading workflows dashboard: {str(e)}")


@router.get("/list", response_class=HTMLResponse)
async def workflows_list(
    request: Request,
    status: str = None,
    request_type: str = None,
    approver_id: str = None,
    page: int = 1,
    per_page: int = 25,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """List all workflows with filtering"""
    try:
        # Build filter conditions using new workflow system
        conditions = []
        if status:
            if status == "pending":
                conditions.append(WorkflowInstance.status == WorkflowStatus.IN_PROGRESS)
            elif status == "approved":
                conditions.append(WorkflowInstance.status == WorkflowStatus.APPROVED)
            elif status == "rejected":
                conditions.append(WorkflowInstance.status == WorkflowStatus.REJECTED)
        if request_type:
            conditions.append(WorkflowDefinition.workflow_type == request_type)
        # TODO: Add approver_id filter with approval steps join

        # Get total count
        count_query = select(func.count(WorkflowInstance.id))
        if request_type:
            count_query = count_query.join(WorkflowDefinition)
        if conditions:
            count_query = count_query.where(and_(*conditions))

        count_result = await db.execute(count_query)
        total_workflows = count_result.scalar()

        # Get workflows with pagination
        offset = (page - 1) * per_page
        workflows_query = (
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.requester),
                selectinload(WorkflowInstance.workflow_definition),
                selectinload(WorkflowInstance.approval_steps).selectinload(
                    ApprovalStep.assigned_to
                ),
            )
            .join(WorkflowDefinition)
            .order_by(desc(WorkflowInstance.created_at))
        )

        if conditions:
            workflows_query = workflows_query.where(and_(*conditions))

        workflows_query = workflows_query.offset(offset).limit(per_page)
        workflows_result = await db.execute(workflows_query)
        workflows = workflows_result.scalars().all()

        # Get unique request types for filter
        types_query = select(WorkflowDefinition.workflow_type).distinct()
        types_result = await db.execute(types_query)
        request_types = [t[0].value for t in types_result.all() if t[0]]

        # Get approvers from approval steps
        approvers_query = (
            select(ApprovalStep)
            .options(selectinload(ApprovalStep.assigned_to))
            .where(ApprovalStep.assigned_to_id.isnot(None))
        )
        approvers_result = await db.execute(approvers_query)
        approval_steps = approvers_result.scalars().all()
        approvers = []
        seen_ids = set()
        for step in approval_steps:
            if step.assigned_to and step.assigned_to.id not in seen_ids:
                approvers.append(step.assigned_to)
                seen_ids.add(step.assigned_to.id)

        total_pages = (total_workflows + per_page - 1) // per_page

        return templates.TemplateResponse(
            "workflows/list.html",
            {
                "request": request,
                "current_user": current_user,
                "workflows": workflows,
                "total_workflows": total_workflows,
                "page": page,
                "per_page": per_page,
                "total_pages": total_pages,
                "current_status": status,
                "current_request_type": request_type,
                "current_approver_id": approver_id,
                "request_types": request_types,
                "approvers": approvers,
            },
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading workflows: {str(e)}")


@router.get("/{workflow_id}", response_class=HTMLResponse)
async def workflow_detail(
    workflow_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """View detailed workflow information"""
    try:
        query = (
            select(WorkflowInstance)
            .options(
                selectinload(WorkflowInstance.requester),
                selectinload(WorkflowInstance.workflow_definition),
                selectinload(WorkflowInstance.approval_steps).selectinload(
                    ApprovalStep.assigned_to
                ),
            )
            .where(WorkflowInstance.id == workflow_id)
        )

        result = await db.execute(query)
        workflow = result.scalar_one_or_none()

        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")

        return templates.TemplateResponse(
            "workflows/detail.html",
            {"request": request, "current_user": current_user, "workflow": workflow},
        )

    except Exception as e:
        if isinstance(e, HTTPException):
            raise e
        raise HTTPException(status_code=500, detail=f"Error loading workflow: {str(e)}")


@router.get("/definitions", response_class=HTMLResponse)
async def workflow_definitions_list(
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session),
):
    """List workflow definitions/templates"""
    try:
        # Get workflow definitions
        definitions_query = (
            select(WorkflowDefinition)
            .options(selectinload(WorkflowDefinition.workflow_instances))
            .order_by(WorkflowDefinition.created_at.desc())
        )

        result = await db.execute(definitions_query)
        workflow_definitions = result.scalars().all()

        # Calculate statistics
        total_templates = len(workflow_definitions)
        active_templates = len([wd for wd in workflow_definitions if wd.is_active])

        # Get workflows this month
        thirty_days_ago = datetime.utcnow() - timedelta(days=30)
        workflows_this_month_query = select(func.count(WorkflowInstance.id)).where(
            WorkflowInstance.created_at >= thirty_days_ago
        )
        workflows_this_month_result = await db.execute(workflows_this_month_query)
        total_workflows_this_month = workflows_this_month_result.scalar() or 0

        # Calculate average approval time
        completed_query = select(WorkflowInstance).where(
            and_(
                WorkflowInstance.completed_at.isnot(None),
                WorkflowInstance.created_at >= thirty_days_ago,
            )
        )
        completed_result = await db.execute(completed_query)
        completed_workflows = completed_result.scalars().all()

        approval_times = []
        for workflow in completed_workflows:
            if workflow.completed_at and workflow.created_at:
                time_diff = workflow.completed_at - workflow.created_at
                approval_times.append(time_diff.total_seconds() / 3600)

        avg_approval_time = (
            f"{sum(approval_times) / len(approval_times):.1f}h" if approval_times else "N/A"
        )

        # Get workflow types for form
        workflow_types = list(WorkflowType)

        stats = {
            "total_templates": total_templates,
            "active_templates": active_templates,
            "total_workflows_this_month": total_workflows_this_month,
            "avg_approval_time": avg_approval_time,
        }

        return templates.TemplateResponse(
            "workflow-definitions/list.html",
            {
                "request": request,
                "current_user": current_user,
                "workflow_definitions": workflow_definitions,
                "stats": stats,
                "workflow_types": workflow_types,
            },
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error loading workflow definitions: {str(e)}")
