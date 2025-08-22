"""
Audit log retention and archival service
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text, select, func, and_
from sqlalchemy.orm import sessionmaker

from src.core.config import get_settings
from src.core.logging_config import get_logger
from src.db.database import async_engine
from src.models.rbac import AuditLog

logger = get_logger(__name__)
settings = get_settings()


class AuditRetentionService:
    """Service for managing audit log retention and archival"""
    
    # Retention periods by action type (in days)
    RETENTION_POLICIES = {
        'LOGIN': 90,                    # Login/logout activities
        'LOGOUT': 90,
        'PERMISSION_CHECK': 30,         # Permission checks
        'CREATE': 365,                  # Data creation
        'UPDATE': 365,                  # Data updates  
        'DELETE': 2555,                 # Data deletion (7 years)
        'VIEW': 30,                     # Data access
        'SYSTEM': 365,                  # System activities
        'ROLE_ASSIGNED': 2555,          # Role changes (7 years)
        'ROLE_REVOKED': 2555,
        'DEFAULT': 365                  # Default retention
    }
    
    # High-value retention (longer periods for compliance)
    HIGH_VALUE_RESOURCES = {
        'employee': 2555,               # 7 years
        'punch_record': 2555,           # 7 years
        'compoff_avail_request': 2555,  # 7 years
        'employee_role': 2555,          # 7 years
        'workflow_instance': 1095       # 3 years
    }
    
    def __init__(self):
        self.session_factory = sessionmaker(
            async_engine, 
            class_=AsyncSession, 
            expire_on_commit=False
        )
    
    async def get_retention_period(self, audit_log: AuditLog) -> int:
        """
        Calculate retention period for an audit log entry
        
        Returns:
            Retention period in days
        """
        # Check for high-value resources first
        if audit_log.resource_type in self.HIGH_VALUE_RESOURCES:
            return self.HIGH_VALUE_RESOURCES[audit_log.resource_type]
        
        # Check action-based retention
        action_key = audit_log.action.value if hasattr(audit_log.action, 'value') else str(audit_log.action)
        return self.RETENTION_POLICIES.get(action_key, self.RETENTION_POLICIES['DEFAULT'])
    
    async def get_audit_statistics(self, session: AsyncSession) -> Dict[str, Any]:
        """Get audit log statistics for monitoring"""
        
        # Total audit logs
        total_result = await session.execute(
            select(func.count()).select_from(AuditLog)
        )
        total_logs = total_result.scalar() or 0
        
        # Logs by action type
        action_stats_result = await session.execute(
            select(AuditLog.action, func.count().label('count'))
            .group_by(AuditLog.action)
            .order_by(func.count().desc())
        )
        action_stats = {str(action): count for action, count in action_stats_result}
        
        # Logs by age ranges
        now = datetime.utcnow()
        age_ranges = {
            'last_24h': now - timedelta(days=1),
            'last_week': now - timedelta(days=7),
            'last_month': now - timedelta(days=30),
            'last_year': now - timedelta(days=365)
        }
        
        age_stats = {}
        for range_name, cutoff_date in age_ranges.items():
            result = await session.execute(
                select(func.count()).select_from(AuditLog)
                .where(AuditLog.timestamp >= cutoff_date)
            )
            age_stats[range_name] = result.scalar() or 0
        
        # Logs eligible for archival (older than 1 year)
        archival_cutoff = now - timedelta(days=365)
        archival_result = await session.execute(
            select(func.count()).select_from(AuditLog)
            .where(AuditLog.timestamp < archival_cutoff)
        )
        eligible_for_archival = archival_result.scalar() or 0
        
        # Storage size estimate (rough calculation)
        avg_log_size = 1024  # Approximate bytes per log entry
        estimated_size_mb = (total_logs * avg_log_size) / (1024 * 1024)
        
        return {
            'total_logs': total_logs,
            'action_statistics': action_stats,
            'age_statistics': age_stats,
            'eligible_for_archival': eligible_for_archival,
            'estimated_size_mb': round(estimated_size_mb, 2),
            'retention_policies': self.RETENTION_POLICIES,
            'high_value_resources': self.HIGH_VALUE_RESOURCES
        }
    
    async def identify_expired_logs(self, session: AsyncSession, limit: int = 1000) -> list:
        """Identify audit logs that have exceeded their retention period"""
        
        now = datetime.utcnow()
        expired_logs = []
        
        # Query logs in batches to avoid memory issues
        result = await session.execute(
            select(AuditLog)
            .order_by(AuditLog.timestamp.asc())
            .limit(limit)
        )
        logs = result.scalars().all()
        
        for log in logs:
            retention_days = await self.get_retention_period(log)
            expiry_date = log.timestamp + timedelta(days=retention_days)
            
            if now > expiry_date:
                expired_logs.append({
                    'id': log.id,
                    'timestamp': log.timestamp,
                    'action': str(log.action),
                    'resource_type': log.resource_type,
                    'retention_days': retention_days,
                    'expired_by_days': (now - expiry_date).days
                })
        
        return expired_logs
    
    async def archive_expired_logs(
        self, 
        session: AsyncSession, 
        batch_size: int = 100,
        dry_run: bool = True
    ) -> Dict[str, Any]:
        """
        Archive or delete expired audit logs
        
        Args:
            session: Database session
            batch_size: Number of logs to process per batch
            dry_run: If True, only simulate the operation
            
        Returns:
            Operation summary
        """
        archived_count = 0
        deleted_count = 0
        errors = []
        
        try:
            expired_logs = await self.identify_expired_logs(session, limit=batch_size)
            
            if not expired_logs:
                return {
                    'status': 'completed',
                    'archived_count': 0,
                    'deleted_count': 0,
                    'errors': [],
                    'message': 'No expired logs found'
                }
            
            for log_info in expired_logs:
                try:
                    if dry_run:
                        logger.info(f"DRY RUN: Would archive log {log_info['id']} "
                                  f"(expired by {log_info['expired_by_days']} days)")
                        archived_count += 1
                    else:
                        # For now, we'll delete old logs
                        # In production, you might want to move to archive table first
                        result = await session.execute(
                            text("DELETE FROM audit_logs WHERE id = :log_id"),
                            {"log_id": log_info['id']}
                        )
                        
                        if result.rowcount > 0:
                            deleted_count += 1
                            logger.info(f"Deleted expired audit log {log_info['id']}")
                        
                except Exception as e:
                    error_msg = f"Failed to process log {log_info['id']}: {e}"
                    errors.append(error_msg)
                    logger.error(error_msg)
            
            if not dry_run:
                await session.commit()
                
        except Exception as e:
            await session.rollback()
            error_msg = f"Archival operation failed: {e}"
            errors.append(error_msg)
            logger.error(error_msg)
        
        return {
            'status': 'completed' if not errors else 'partial_failure',
            'archived_count': archived_count,
            'deleted_count': deleted_count,
            'errors': errors,
            'dry_run': dry_run
        }
    
    async def cleanup_old_logs(self, days_to_keep: int = 365) -> Dict[str, Any]:
        """
        Emergency cleanup to remove very old logs
        
        Args:
            days_to_keep: Number of days to retain
            
        Returns:
            Cleanup summary
        """
        async with self.session_factory() as session:
            cutoff_date = datetime.utcnow() - timedelta(days=days_to_keep)
            
            # Count logs to be deleted
            count_result = await session.execute(
                select(func.count()).select_from(AuditLog)
                .where(AuditLog.timestamp < cutoff_date)
            )
            logs_to_delete = count_result.scalar() or 0
            
            if logs_to_delete == 0:
                return {
                    'status': 'completed',
                    'deleted_count': 0,
                    'message': f'No logs older than {days_to_keep} days found'
                }
            
            # Delete old logs
            delete_result = await session.execute(
                text("DELETE FROM audit_logs WHERE timestamp < :cutoff_date"),
                {"cutoff_date": cutoff_date}
            )
            
            await session.commit()
            
            logger.info(f"Emergency cleanup: deleted {delete_result.rowcount} logs older than {days_to_keep} days")
            
            return {
                'status': 'completed',
                'deleted_count': delete_result.rowcount,
                'cutoff_date': cutoff_date.isoformat(),
                'days_kept': days_to_keep
            }
    
    async def run_maintenance(self, dry_run: bool = True) -> Dict[str, Any]:
        """
        Run complete audit log maintenance
        
        Args:
            dry_run: If True, only simulate operations
            
        Returns:
            Maintenance summary
        """
        logger.info(f"Starting audit log maintenance (dry_run={dry_run})")
        
        async with self.session_factory() as session:
            # Get current statistics
            stats_before = await self.get_audit_statistics(session)
            
            # Archive expired logs
            archival_result = await self.archive_expired_logs(
                session, 
                batch_size=1000, 
                dry_run=dry_run
            )
            
            # Get statistics after operation
            stats_after = await self.get_audit_statistics(session)
            
            maintenance_summary = {
                'timestamp': datetime.utcnow().isoformat(),
                'dry_run': dry_run,
                'statistics_before': stats_before,
                'statistics_after': stats_after,
                'archival_operation': archival_result,
                'space_saved_mb': round(
                    (stats_before['total_logs'] - stats_after['total_logs']) * 1024 / (1024 * 1024), 
                    2
                ) if not dry_run else 0
            }
            
            logger.info(f"Audit log maintenance completed: {archival_result}")
            return maintenance_summary


# Convenience functions for scheduled tasks
async def run_daily_maintenance():
    """Run daily audit log maintenance"""
    service = AuditRetentionService()
    return await service.run_maintenance(dry_run=False)


async def run_maintenance_dry_run():
    """Run maintenance in dry-run mode for testing"""
    service = AuditRetentionService()
    return await service.run_maintenance(dry_run=True)


async def get_audit_health_report():
    """Get audit log health report"""
    service = AuditRetentionService()
    async with service.session_factory() as session:
        return await service.get_audit_statistics(session)


# Command-line interface for manual execution
if __name__ == "__main__":
    import sys
    
    async def main():
        service = AuditRetentionService()
        
        if len(sys.argv) > 1:
            command = sys.argv[1]
            
            if command == "stats":
                stats = await get_audit_health_report()
                print("Audit Log Statistics:")
                for key, value in stats.items():
                    print(f"  {key}: {value}")
                    
            elif command == "dry-run":
                result = await run_maintenance_dry_run()
                print("Dry Run Results:")
                print(f"  Would archive: {result['archival_operation']['archived_count']} logs")
                print(f"  Errors: {len(result['archival_operation']['errors'])}")
                
            elif command == "cleanup":
                days = int(sys.argv[2]) if len(sys.argv) > 2 else 365
                result = await service.cleanup_old_logs(days)
                print(f"Cleanup Results: {result}")
                
            else:
                print("Available commands: stats, dry-run, cleanup [days]")
        else:
            print("Usage: python audit_retention_service.py [stats|dry-run|cleanup]")
    
    asyncio.run(main())