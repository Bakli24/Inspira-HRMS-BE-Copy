"""Task schedule routes for admin portal"""

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from src.admin.dependencies.auth import get_current_admin_user, require_admin
from src.db.database import get_async_session
from src.models.employee import Employee
from src.services.scheduler_service import (
    scheduler_service,
    get_scheduler_status,
    run_audit_maintenance_now,
    generate_health_report_now,
    run_oracle_dumps_now
)

router = APIRouter()
templates = Jinja2Templates(directory="src/admin/templates")


@router.get("/schedule", response_class=HTMLResponse)
async def task_schedule(
    request: Request, 
    db: AsyncSession = Depends(get_async_session)
):
    """Task schedule management page"""
    # Check authentication first
    current_user = await get_current_admin_user(request, db)
    if not current_user:
        return RedirectResponse(url="/admin/login", status_code=302)

    try:
        # Get scheduler status and jobs
        scheduler_status = get_scheduler_status()
        jobs = scheduler_service.get_job_status()
        
        return templates.TemplateResponse(
            "tasks/schedule.html",
            {
                "request": request,
                "current_user": current_user,
                "active_page": "tasks",
                "scheduler_status": scheduler_status,
                "jobs": jobs,
            },
        )
    except Exception as e:
        return templates.TemplateResponse(
            "tasks/schedule.html",
            {
                "request": request,
                "current_user": current_user,
                "active_page": "tasks",
                "scheduler_status": {
                    "running": False,
                    "total_jobs": 0,
                    "active_jobs": 0,
                    "recent_executions": 0
                },
                "jobs": [],
                "error": str(e),
            },
        )


@router.get("/schedule/api", response_class=JSONResponse)
async def get_task_schedule_api(
    request: Request, 
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """API endpoint for task schedule data (for auto-refresh)"""
    try:
        scheduler_status = get_scheduler_status()
        jobs = scheduler_service.get_job_status()
        history = scheduler_service.get_job_history(limit=20)
        
        return JSONResponse(content={
            "scheduler_status": scheduler_status,
            "jobs": jobs,
            "history": history
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/trigger/{job_id}")
async def trigger_job_manual(
    job_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Manually trigger a scheduled job"""
    try:
        # Map specific job IDs to their trigger functions
        job_triggers = {
            'daily_audit_maintenance': run_audit_maintenance_now,
            'weekly_audit_health_report': generate_health_report_now,
            'daily_oracle_dumps': run_oracle_dumps_now,
        }
        
        if job_id in job_triggers:
            await job_triggers[job_id]()
        else:
            # For other jobs, use the generic trigger
            scheduler_service.run_job_now(job_id)
        
        return JSONResponse(content={
            "success": True,
            "message": f"Job {job_id} triggered successfully"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/pause/{job_id}")
async def pause_job(
    job_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Pause a scheduled job"""
    try:
        scheduler_service.pause_job(job_id)
        return JSONResponse(content={
            "success": True,
            "message": f"Job {job_id} paused successfully"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/resume/{job_id}")
async def resume_job(
    job_id: str,
    request: Request,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Resume a paused job"""
    try:
        scheduler_service.resume_job(job_id)
        return JSONResponse(content={
            "success": True,
            "message": f"Job {job_id} resumed successfully"
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history", response_class=JSONResponse)
async def get_job_history_api(
    limit: int = 50,
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get job execution history"""
    try:
        history = scheduler_service.get_job_history(limit=limit)
        return JSONResponse(content={"history": history})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/metrics", response_class=JSONResponse)
async def get_scheduler_metrics(
    current_user: Employee = Depends(require_admin),
    db: AsyncSession = Depends(get_async_session)
):
    """Get scheduler performance metrics"""
    try:
        status = get_scheduler_status()
        jobs = scheduler_service.get_job_status()
        history = scheduler_service.get_job_history(100)
        
        # Calculate metrics
        successful_jobs = len([h for h in history if h.get('status') == 'success'])
        failed_jobs = len([h for h in history if h.get('status') == 'error'])
        missed_jobs = len([h for h in history if h.get('status') == 'missed'])
        
        success_rate = (successful_jobs / len(history) * 100) if history else 0
        
        metrics = {
            "scheduler_status": status,
            "job_count": len(jobs),
            "execution_metrics": {
                "total_executions": len(history),
                "successful_executions": successful_jobs,
                "failed_executions": failed_jobs,
                "missed_executions": missed_jobs,
                "success_rate_percent": round(success_rate, 2)
            },
            "jobs": jobs,
        }
        
        return JSONResponse(content=metrics)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))