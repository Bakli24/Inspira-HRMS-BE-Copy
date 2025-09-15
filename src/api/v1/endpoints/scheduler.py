"""
Scheduler management API endpoints
"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from src.api.v1.dependencies.auth import get_current_user
from src.models.employee import Employee
from src.services.audit_retention_service import get_audit_health_report
from src.services.scheduler_service import (
    generate_health_report_now,
    get_job_history,
    get_scheduler_status,
    run_audit_maintenance_now,
    run_manager_role_assignment_now,
    run_oracle_dumps_now,
    scheduler_service,
)
from src.utils.response_handler import APIResponse, handle_service_errors
from src.utils.validators import CommonValidators as validate

router = APIRouter(prefix="/scheduler", tags=["Task Scheduler"])


class SchedulerStatusResponse(BaseModel):
    """Scheduler status response"""

    running: bool
    scheduler_running: bool
    total_jobs: int
    active_jobs: int
    recent_executions: int
    next_execution: Optional[str]


class JobStatusResponse(BaseModel):
    """Individual job status response"""

    id: str
    name: str
    next_run_time: Optional[str]
    trigger: str
    function: str
    max_instances: int
    misfire_grace_time: int


class JobHistoryResponse(BaseModel):
    """Job execution history response"""

    job_id: str
    timestamp: str
    status: str
    error: Optional[str] = None
    result: Optional[Dict[str, Any]] = None


class JobActionRequest(BaseModel):
    """Request model for job actions"""

    job_id: str


class ManualJobTriggerResponse(BaseModel):
    """Response for manual job trigger"""

    success: bool
    message: str
    job_id: str
    triggered_at: str


def require_admin_or_hr(current_user: Employee = Depends(get_current_user)) -> Employee:
    """Require admin or HR privileges for scheduler access"""
    if not (current_user.is_admin or current_user.is_hr):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin or HR privileges required for scheduler access",
        )
    return current_user


@router.get("/status")
@handle_service_errors
async def get_scheduler_status_endpoint(current_user: Employee = Depends(require_admin_or_hr)):
    """Get current scheduler status"""
    status_data = get_scheduler_status()
    return APIResponse.success(data=status_data, message="Scheduler status retrieved successfully")


@router.get("/jobs")
@handle_service_errors
async def get_jobs_status(current_user: Employee = Depends(require_admin_or_hr)):
    """Get status of all scheduled jobs"""
    jobs = scheduler_service.get_job_status()
    return APIResponse.success(data=jobs, message="Job statuses retrieved successfully")


@router.get("/history")
@handle_service_errors
async def get_job_execution_history(
    limit: int = 50, current_user: Employee = Depends(require_admin_or_hr)
):
    """Get recent job execution history"""
    # Add validation
    validate.validate_positive_number(limit, "Limit")
    validate.validate_number_range(limit, min_value=1, max_value=1000, field_name="Limit")

    history = get_job_history(limit)
    return APIResponse.success(data=history, message="Job execution history retrieved successfully")


@router.post("/jobs/pause")
@handle_service_errors
async def pause_job(
    request: JobActionRequest, current_user: Employee = Depends(require_admin_or_hr)
):
    """Pause a scheduled job"""
    # Add validation
    validate.validate_required_field(request.job_id, "Job ID")
    validate.validate_string_length(
        request.job_id, min_length=1, max_length=100, field_name="Job ID"
    )

    scheduler_service.pause_job(request.job_id)
    return APIResponse.success(
        data={"job_id": request.job_id}, message=f"Job {request.job_id} paused successfully"
    )


@router.post("/jobs/resume")
@handle_service_errors
async def resume_job(
    request: JobActionRequest, current_user: Employee = Depends(require_admin_or_hr)
):
    """Resume a paused job"""
    # Add validation
    validate.validate_required_field(request.job_id, "Job ID")
    validate.validate_string_length(
        request.job_id, min_length=1, max_length=100, field_name="Job ID"
    )

    scheduler_service.resume_job(request.job_id)
    return APIResponse.success(
        data={"job_id": request.job_id}, message=f"Job {request.job_id} resumed successfully"
    )


@router.post("/jobs/trigger")
@handle_service_errors
async def trigger_job_manually(
    request: JobActionRequest, current_user: Employee = Depends(require_admin_or_hr)
):
    """Manually trigger a job execution"""
    # Add validation
    validate.validate_required_field(request.job_id, "Job ID")
    validate.validate_string_length(
        request.job_id, min_length=1, max_length=100, field_name="Job ID"
    )

    scheduler_service.run_job_now(request.job_id)

    response_data = {
        "success": True,
        "job_id": request.job_id,
        "triggered_at": datetime.utcnow().isoformat(),
    }

    return APIResponse.success(
        data=response_data, message=f"Job {request.job_id} triggered successfully"
    )


@router.post("/maintenance/audit/run")
@handle_service_errors
async def run_audit_maintenance_manually(current_user: Employee = Depends(require_admin_or_hr)):
    """Manually run audit log maintenance"""
    await run_audit_maintenance_now()

    response_data = {
        "success": True,
        "job_id": "daily_audit_maintenance",
        "triggered_at": datetime.utcnow().isoformat(),
    }

    return APIResponse.success(
        data=response_data, message="Audit maintenance triggered successfully"
    )


@router.post("/maintenance/health-report/run")
@handle_service_errors
async def generate_health_report_manually(current_user: Employee = Depends(require_admin_or_hr)):
    """Manually generate audit health report"""
    await generate_health_report_now()

    response_data = {
        "success": True,
        "job_id": "weekly_audit_health_report",
        "triggered_at": datetime.utcnow().isoformat(),
    }

    return APIResponse.success(
        data=response_data, message="Health report generation triggered successfully"
    )


@router.post("/maintenance/oracle-dumps/run")
@handle_service_errors
async def run_oracle_dumps_manually(current_user: Employee = Depends(require_admin_or_hr)):
    """Manually run Oracle data dumps"""
    await run_oracle_dumps_now()

    response_data = {
        "success": True,
        "job_id": "daily_oracle_dumps",
        "triggered_at": datetime.utcnow().isoformat(),
    }

    return APIResponse.success(
        data=response_data, message="Oracle data dumps triggered successfully"
    )


@router.post("/maintenance/manager-roles/run")
@handle_service_errors
async def run_manager_role_assignment_manually(current_user: Employee = Depends(require_admin_or_hr)):
    """Manually run manager role assignment"""
    await run_manager_role_assignment_now()

    response_data = {
        "success": True,
        "job_id": "manager_role_assignment",
        "triggered_at": datetime.utcnow().isoformat(),
    }

    return APIResponse.success(
        data=response_data, message="Manager role assignment triggered successfully"
    )


@router.get("/health/audit")
@handle_service_errors
async def get_audit_health(current_user: Employee = Depends(require_admin_or_hr)):
    """Get current audit system health"""
    health_report = await get_audit_health_report()

    # Add scheduler-specific health info
    scheduler_status = get_scheduler_status()

    health_data = {
        "audit_health": health_report,
        "scheduler_health": scheduler_status,
        "last_maintenance": None,  # Could be enhanced to track last run
        "next_maintenance": scheduler_status.get("next_execution"),
        "overall_status": "healthy" if scheduler_status["running"] else "warning",
    }

    return APIResponse.success(data=health_data, message="Audit health retrieved successfully")


@router.get("/metrics")
@handle_service_errors
async def get_scheduler_metrics(current_user: Employee = Depends(require_admin_or_hr)):
    """Get scheduler performance metrics"""
    status = get_scheduler_status()
    jobs = scheduler_service.get_job_status()
    history = get_job_history(100)  # Last 100 executions

    # Calculate metrics
    successful_jobs = len([h for h in history if h.get("status") == "success"])
    failed_jobs = len([h for h in history if h.get("status") == "error"])
    missed_jobs = len([h for h in history if h.get("status") == "missed"])

    success_rate = (successful_jobs / len(history) * 100) if history else 0

    metrics_data = {
        "scheduler_status": status,
        "job_count": len(jobs),
        "execution_metrics": {
            "total_executions": len(history),
            "successful_executions": successful_jobs,
            "failed_executions": failed_jobs,
            "missed_executions": missed_jobs,
            "success_rate_percent": round(success_rate, 2),
        },
        "jobs": jobs,
        "generated_at": datetime.utcnow().isoformat(),
    }

    return APIResponse.success(
        data=metrics_data, message="Scheduler metrics retrieved successfully"
    )
