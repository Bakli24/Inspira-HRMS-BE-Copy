"""
Automated task scheduler service using APScheduler
Handles audit log retention, maintenance, and other recurring tasks
"""

import logging
from datetime import datetime
from typing import Any

from apscheduler.events import EVENT_JOB_ERROR, EVENT_JOB_EXECUTED, EVENT_JOB_MISSED
from apscheduler.executors.asyncio import AsyncIOExecutor
from apscheduler.jobstores.memory import MemoryJobStore
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from src.core.config import get_settings
from src.core.logging_config import get_logger
from src.services.audit_retention_service import run_daily_maintenance
from src.services.reminder_service import run_approval_reminders, run_missing_punch_notifications, run_late_punch_reminders
from src.utils.validators import CommonValidators as validate

logger = get_logger(__name__)
settings = get_settings()


class SchedulerService:
    """Service for managing scheduled tasks in the HRMS application"""

    def __init__(self):
        self.scheduler = None
        self.is_running = False
        self.job_history: list[dict[str, Any]] = []
        self.max_history = 100  # Keep last 100 job executions

        # Configure job stores and executors
        jobstores = {"default": MemoryJobStore()}

        executors = {"default": AsyncIOExecutor()}

        job_defaults = {
            "coalesce": True,  # Combine multiple pending executions into one
            "max_instances": 1,  # Only one instance of each job at a time
            "misfire_grace_time": 300,  # 5 minutes grace period for missed jobs
        }

        self.scheduler = AsyncIOScheduler(
            jobstores=jobstores, executors=executors, job_defaults=job_defaults, timezone="UTC"
        )

        # Reduce APScheduler logging verbosity
        logging.getLogger("apscheduler").setLevel(logging.WARNING)

        # Add event listeners
        self.scheduler.add_listener(self._job_executed, EVENT_JOB_EXECUTED)
        self.scheduler.add_listener(self._job_error, EVENT_JOB_ERROR)
        self.scheduler.add_listener(self._job_missed, EVENT_JOB_MISSED)

    def _job_executed(self, event):
        """Handle successful job execution"""
        job_info = {
            "job_id": event.job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "success",
            "runtime": (
                (event.scheduled_run_time - event.scheduled_run_time).total_seconds()
                if event.scheduled_run_time
                else None
            ),
        }
        self._add_to_history(job_info)
        logger.info(f"Job {event.job_id} executed successfully")

    def _job_error(self, event):
        """Handle job execution errors"""
        job_info = {
            "job_id": event.job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "error",
            "error": str(event.exception),
            "traceback": event.traceback,
        }
        self._add_to_history(job_info)
        logger.error(f"Job {event.job_id} failed: {event.exception}")

    def _job_missed(self, event):
        """Handle missed job executions"""
        job_info = {
            "job_id": event.job_id,
            "timestamp": datetime.utcnow().isoformat(),
            "status": "missed",
            "scheduled_time": (
                event.scheduled_run_time.isoformat() if event.scheduled_run_time else None
            ),
        }
        self._add_to_history(job_info)
        logger.warning(f"Job {event.job_id} missed execution at {event.scheduled_run_time}")

    def _add_to_history(self, job_info: dict[str, Any]):
        """Add job execution info to history"""
        self.job_history.append(job_info)

        # Keep only the last N executions
        if len(self.job_history) > self.max_history:
            self.job_history = self.job_history[-self.max_history :]

    async def start(self):
        """Start the scheduler and add default jobs"""
        if self.is_running:
            logger.warning("Scheduler is already running")
            return

        try:
            # Add default scheduled jobs
            await self._add_default_jobs()

            # Start the scheduler
            self.scheduler.start()
            self.is_running = True

            logger.info("Scheduler service started successfully")

        except Exception as e:
            logger.error(f"Failed to start scheduler: {e}")
            raise

    async def stop(self):
        """Stop the scheduler gracefully"""
        if not self.is_running:
            logger.warning("Scheduler is not running")
            return

        try:
            self.scheduler.shutdown(wait=True)
            self.is_running = False
            logger.info("Scheduler service stopped successfully")

        except Exception as e:
            logger.error(f"Error stopping scheduler: {e}")
            raise

    async def _add_default_jobs(self):
        """Add default scheduled jobs for the HRMS system"""

        # Daily audit log maintenance at 2:00 AM UTC
        self.scheduler.add_job(
            func=self._run_audit_maintenance,
            trigger=CronTrigger(hour=2, minute=0, second=0),
            id="daily_audit_maintenance",
            name="Daily Audit Log Maintenance",
            replace_existing=True,
        )

        # Weekly audit health report on Sundays at 3:00 AM UTC
        self.scheduler.add_job(
            func=self._generate_audit_health_report,
            trigger=CronTrigger(day_of_week=6, hour=3, minute=0, second=0),
            id="weekly_audit_health_report",
            name="Weekly Audit Health Report",
            replace_existing=True,
        )

        # Hourly scheduler health check
        self.scheduler.add_job(
            func=self._scheduler_health_check,
            trigger=IntervalTrigger(hours=1),
            id="scheduler_health_check",
            name="Scheduler Health Check",
            replace_existing=True,
        )

        # Daily database maintenance at 3:30 AM UTC
        self.scheduler.add_job(
            func=self._database_maintenance,
            trigger=CronTrigger(hour=3, minute=30, second=0),
            id="daily_database_maintenance",
            name="Daily Database Maintenance",
            replace_existing=True,
        )

        # Oracle dumps every 6 hours starting at 14:00 UTC (14:00, 20:00, 02:00, 08:00)
        self.scheduler.add_job(
            func=self._run_oracle_dumps,
            trigger=CronTrigger(hour="14,20,2,8", minute=0, second=0),
            id="oracle_dumps_6hourly",
            name="Oracle Data Dumps (Every 6 Hours)",
            replace_existing=True,
        )

        # Manager role assignment every 4 hours
        self.scheduler.add_job(
            func=self._run_manager_role_assignment,
            trigger=IntervalTrigger(hours=4),
            id="manager_role_assignment",
            name="Manager Role Assignment",
            replace_existing=True,
        )

        # Daily pending approval reminders at 9:00 AM UTC
        self.scheduler.add_job(
            func=self._run_approval_reminders_job,
            trigger=CronTrigger(hour=9, minute=0, second=0),
            id="daily_approval_reminders",
            name="Daily Pending Approval Reminders",
            replace_existing=True,
        )

        # Daily missing punch notifications at 8:30 AM UTC
        self.scheduler.add_job(
            func=self._run_missing_punch_notifications_job,
            trigger=CronTrigger(hour=8, minute=30, second=0),
            id="daily_missing_punch_notifications",
            name="Daily Missing Punch Notifications",
            replace_existing=True,
        )

        # Late punch reminders every 30 minutes
        self.scheduler.add_job(
            func=self._run_late_punch_reminders_job,
            trigger=IntervalTrigger(minutes=30),
            id="late_punch_reminders_30min",
            name="Late Punch Reminders (Every 30 Minutes)",
            replace_existing=True,
        )

        logger.debug("Default scheduled jobs added successfully")

    async def _run_audit_maintenance(self):
        """Execute daily audit log maintenance"""
        logger.info("Starting scheduled audit log maintenance")

        try:
            result = await run_daily_maintenance()
            logger.info(
                f"Audit maintenance completed: {result['archival_operation']['archived_count']} logs processed"
            )

            # Store result for monitoring
            self._add_to_history(
                {
                    "job_id": "daily_audit_maintenance",
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "result": result,
                }
            )

        except Exception as e:
            logger.error(f"Audit maintenance failed: {e}")
            raise

    async def _generate_audit_health_report(self):
        """Generate weekly audit health report"""
        logger.info("Generating weekly audit health report")

        try:
            from src.services.audit_retention_service import get_audit_health_report

            report = await get_audit_health_report()

            # Log key metrics
            logger.info(
                f"Audit Health Report - Total logs: {report['total_logs']}, "
                f"Eligible for archival: {report['eligible_for_archival']}, "
                f"Estimated size: {report['estimated_size_mb']} MB"
            )

            # Store report for monitoring
            self._add_to_history(
                {
                    "job_id": "weekly_audit_health_report",
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "report": report,
                }
            )

        except Exception as e:
            logger.error(f"Audit health report generation failed: {e}")
            raise

    async def _scheduler_health_check(self):
        """Perform scheduler health check"""
        logger.debug("Performing scheduler health check")

        try:
            # Check if scheduler is running
            if not self.scheduler.running:
                logger.warning("Scheduler is not running!")
                return

            # Get job status
            jobs = self.get_job_status()
            active_jobs = len([job for job in jobs if job["next_run_time"]])

            logger.debug(f"Scheduler health check: {active_jobs} active jobs")

        except Exception as e:
            logger.error(f"Scheduler health check failed: {e}")
            raise

    async def _database_maintenance(self):
        """Perform daily database maintenance tasks"""
        logger.info("Starting scheduled database maintenance")

        try:
            from src.db.database_config import database_maintenance

            await database_maintenance()

            logger.info("Database maintenance completed successfully")

        except Exception as e:
            logger.error(f"Database maintenance failed: {e}")
            raise

    async def _run_oracle_dumps(self):
        """Execute daily Oracle data dumps"""
        logger.info("Starting scheduled Oracle data dumps")

        try:
            import os
            import subprocess
            from pathlib import Path

            # Get the project root directory
            project_root = Path(__file__).parent.parent.parent
            vault_runner_script = project_root / "scripts" / "vault-runner.sh"
            oracle_dumps_script = "scripts/oracle_dumps/run_dumps.py"

            if not vault_runner_script.exists():
                raise FileNotFoundError(f"Vault runner script not found at {vault_runner_script}")

            # Set environment variables
            env = os.environ.copy()
            env["PYTHONPATH"] = str(project_root)

            # Run the Oracle dumps script using vault-runner.sh with virtual environment
            # Command: source .venv/bin/activate && scripts/vault-runner.sh python scripts/oracle_dumps/run_dumps.py
            command = f"source .venv/bin/activate && {vault_runner_script} python {oracle_dumps_script}"
            result = subprocess.run(
                command,
                shell=True,
                cwd=str(project_root),
                env=env,
                capture_output=True,
                text=True,
                timeout=1800,  # 30 minutes timeout for the entire process
            )

            if result.returncode == 0:
                logger.info("Oracle data dumps completed successfully")

                # Store result for monitoring
                self._add_to_history(
                    {
                        "job_id": "oracle_dumps_6hourly",
                        "timestamp": datetime.utcnow().isoformat(),
                        "status": "completed",
                        "message": "Oracle dumps executed successfully",
                    }
                )
            else:
                error_msg = f"Oracle dumps failed with exit code {result.returncode}"
                if result.stderr:
                    error_msg += f": {result.stderr}"
                logger.error(error_msg)
                raise RuntimeError(error_msg)

        except subprocess.TimeoutExpired:
            error_msg = "Oracle dumps timed out after 30 minutes"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        except Exception as e:
            logger.error(f"Oracle dumps execution failed: {e}")
            raise

    async def _run_manager_role_assignment(self):
        """Execute manager role assignment"""
        logger.info("Starting scheduled manager role assignment")

        try:
            from src.services.manager_role_assignment_service import (
                run_manager_role_assignment,
            )

            result = await run_manager_role_assignment()
            logger.info(
                f"Manager role assignment completed: "
                f"{result['assigned']} assigned, "
                f"{result['skipped']} skipped, "
                f"{result['errors']} errors"
            )

            # Store result for monitoring
            self._add_to_history(
                {
                    "job_id": "manager_role_assignment",
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "result": result,
                }
            )

        except Exception as e:
            logger.error(f"Manager role assignment failed: {e}")
            raise

    async def _run_approval_reminders_job(self):
        """Execute daily pending approval reminders"""
        logger.info("Starting scheduled pending approval reminders")

        try:
            from src.db.database import get_async_session

            async with get_async_session() as session:
                result = await run_approval_reminders(session)
                logger.info(
                    f"Approval reminders completed: "
                    f"{result['reminders_sent_emails']} emails sent to "
                    f"{result['unique_approvers_contacted']} approvers"
                )

            # Store result for monitoring
            self._add_to_history(
                {
                    "job_id": "daily_approval_reminders",
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "result": result,
                }
            )

        except Exception as e:
            logger.error(f"Approval reminders failed: {e}")
            raise

    async def _run_missing_punch_notifications_job(self):
        """Execute daily missing punch notifications"""
        logger.info("Starting scheduled missing punch notifications")

        try:
            from src.db.database import get_async_session

            async with get_async_session() as session:
                result = await run_missing_punch_notifications(session)
                logger.info(
                    f"Missing punch notifications completed: "
                    f"{result['notifications_sent']} alerts sent for {result['date_processed']}"
                )

            # Store result for monitoring
            self._add_to_history(
                {
                    "job_id": "daily_missing_punch_notifications",
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "result": result,
                }
            )

        except Exception as e:
            logger.error(f"Missing punch notifications failed: {e}")
            raise

    async def _run_late_punch_reminders_job(self):
        """Execute late punch reminders"""
        logger.debug("Starting scheduled late punch reminders")

        try:
            from src.db.database import get_async_session

            async with get_async_session() as session:
                result = await run_late_punch_reminders(session)
                if result['notifications_sent'] > 0:
                    logger.info(f"Late punch reminders sent: {result['notifications_sent']}")

            # Store result for monitoring
            self._add_to_history(
                {
                    "job_id": "late_punch_reminders_30min",
                    "timestamp": datetime.utcnow().isoformat(),
                    "status": "completed",
                    "result": result,
                }
            )

        except Exception as e:
            logger.error(f"Late punch reminders failed: {e}")
            raise

    def add_job(self, func, trigger, job_id: str, name: str, **kwargs):
        """Add a custom job to the scheduler"""
        # Validate inputs
        validate.validate_required_field(job_id, "Job ID")
        validate.validate_required_field(name, "Name")
        validate.validate_string_length(job_id, min_length=1, max_length=100, field_name="Job ID")
        validate.validate_string_length(name, min_length=1, max_length=200, field_name="Name")
        try:
            self.scheduler.add_job(
                func=func, trigger=trigger, id=job_id, name=name, replace_existing=True, **kwargs
            )
            logger.info(f"Added custom job: {name} ({job_id})")

        except Exception as e:
            logger.error(f"Failed to add job {job_id}: {e}")
            raise

    def remove_job(self, job_id: str):
        """Remove a job from the scheduler"""
        # Validate inputs
        validate.validate_required_field(job_id, "Job ID")
        try:
            self.scheduler.remove_job(job_id)
            logger.info(f"Removed job: {job_id}")

        except Exception as e:
            logger.error(f"Failed to remove job {job_id}: {e}")
            raise

    def pause_job(self, job_id: str):
        """Pause a job"""
        # Validate inputs
        validate.validate_required_field(job_id, "Job ID")
        try:
            self.scheduler.pause_job(job_id)
            logger.info(f"Paused job: {job_id}")

        except Exception as e:
            logger.error(f"Failed to pause job {job_id}: {e}")
            raise

    def resume_job(self, job_id: str):
        """Resume a paused job"""
        # Validate inputs
        validate.validate_required_field(job_id, "Job ID")
        try:
            self.scheduler.resume_job(job_id)
            logger.info(f"Resumed job: {job_id}")

        except Exception as e:
            logger.error(f"Failed to resume job {job_id}: {e}")
            raise

    def run_job_now(self, job_id: str):
        """Manually trigger a job execution"""
        # Validate inputs
        validate.validate_required_field(job_id, "Job ID")
        try:
            job = self.scheduler.get_job(job_id)
            if job:
                job.modify(next_run_time=datetime.utcnow())
                logger.info(f"Manually triggered job: {job_id}")
            else:
                raise ValueError(f"Job {job_id} not found")

        except Exception as e:
            logger.error(f"Failed to run job {job_id}: {e}")
            raise

    def get_job_status(self) -> list[dict[str, Any]]:
        """Get status of all scheduled jobs"""
        jobs = []

        for job in self.scheduler.get_jobs():
            # Handle attributes safely
            next_run_time = None
            if hasattr(job, "next_run_time") and job.next_run_time:
                next_run_time = job.next_run_time.isoformat()

            jobs.append(
                {
                    "id": job.id,
                    "name": job.name,
                    "next_run_time": next_run_time,
                    "trigger": str(job.trigger),
                    "function": f"{job.func.__module__}.{job.func.__name__}",
                    "max_instances": getattr(job, "max_instances", 1),
                    "misfire_grace_time": getattr(job, "misfire_grace_time", 300),
                }
            )

        return jobs

    def get_job_history(self, limit: int = 50) -> list[dict[str, Any]]:
        """Get recent job execution history"""
        # Validate inputs
        if limit is not None:
            validate.validate_positive_number(limit, "Limit")
        return self.job_history[-limit:] if limit else self.job_history

    def get_scheduler_status(self) -> dict[str, Any]:
        """Get overall scheduler status"""
        jobs = self.get_job_status()

        return {
            "running": self.is_running,
            "scheduler_running": self.scheduler.running if self.scheduler else False,
            "total_jobs": len(jobs),
            "active_jobs": len([job for job in jobs if job["next_run_time"]]),
            "recent_executions": len(self.job_history),
            "next_execution": min(
                [job["next_run_time"] for job in jobs if job["next_run_time"]], default=None
            ),
        }


# Global scheduler instance
scheduler_service = SchedulerService()


# Lifecycle management functions
async def start_scheduler():
    """Start the scheduler service"""
    await scheduler_service.start()


async def stop_scheduler():
    """Stop the scheduler service"""
    await scheduler_service.stop()


# Convenience functions for common operations
async def run_audit_maintenance_now():
    """Manually trigger audit maintenance"""
    scheduler_service.run_job_now("daily_audit_maintenance")


async def generate_health_report_now():
    """Manually trigger health report generation"""
    scheduler_service.run_job_now("weekly_audit_health_report")


async def run_oracle_dumps_now():
    """Manually trigger Oracle dumps execution"""
    scheduler_service.run_job_now("oracle_dumps_6hourly")


async def run_manager_role_assignment_now():
    """Manually trigger manager role assignment"""
    scheduler_service.run_job_now("manager_role_assignment")


def get_scheduler_status():
    """Get current scheduler status"""
    return scheduler_service.get_scheduler_status()


def get_job_history(limit: int = 50):
    """Get recent job execution history"""
    # Validate inputs
    if limit is not None:
        validate.validate_positive_number(limit, "Limit")
    return scheduler_service.get_job_history(limit)
