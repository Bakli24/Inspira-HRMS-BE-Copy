"""
Comprehensive data retention service for GDPR compliance and employee data management.
Handles automated data deletion, anonymization, and retention policy enforcement.
"""

import asyncio
import logging
from datetime import datetime, timedelta, date
from typing import Dict, List, Optional, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, and_, or_, text, func
from sqlalchemy.orm import sessionmaker
from uuid import uuid4

from src.core.config import get_settings
from src.core.logging_config import get_logger
from src.db.database import async_engine
from src.models.employee import Employee
from src.core.enums import EmployeeStatusEnum
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate

logger = get_logger(__name__)
settings = get_settings()


class DataRetentionService(BaseService[Employee]):
    """Comprehensive data retention and GDPR compliance service"""
    
    def __init__(self, db: AsyncSession):
        super().__init__(db, Employee)
    
    # Data retention policies in days
    RETENTION_POLICIES = {
        'active_employee': None,  # Keep while active (no auto-deletion)
        'terminated_employee_core': 2555,  # 7 years for tax/legal compliance
        'terminated_employee_pii': 90,  # 90 days for PII after termination
        'attendance_records': 2555,  # 7 years for labor law compliance
        'leave_records': 1095,  # 3 years
        'performance_data': 1095,  # 3 years
        'recruitment_data': 365,  # 1 year for unsuccessful candidates
        'temporary_data': 30,  # 30 days for temporary/processing data
        'audit_logs': 365,  # 1 year for general audit logs
        'security_logs': 2555,  # 7 years for security-related logs
        'financial_records': 2555,  # 7 years for financial/payroll data
        'training_records': 1095,  # 3 years
    }
    
    # Fields that can be safely anonymized (non-essential for legal/business purposes)
    ANONYMIZABLE_FIELDS = {
        'first_name', 'middle_name', 'last_name', 'preferred_name',
        'personal_email', 'phone', 'mobile',
        'emergency_contact_name', 'emergency_contact_phone', 'emergency_contact_relation',
        'date_of_birth', 'nationality', 'bio', 'profile_picture_url', 'linkedin_url',
        'national_id', 'passport_number', 'driver_license', 'social_security_number',
        'bank_account_number', 'bank_routing_number', 'bank_name',
        'home_address_line1', 'home_address_line2', 'home_city', 
        'home_state', 'home_postal_code'
    }
    
    # Fields that must be retained for legal/business purposes (cannot be anonymized)
    LEGALLY_REQUIRED_FIELDS = {
        'employee_id', 'email', 'username', 'date_joined', 'date_of_exit',
        'employment_type', 'status', 'termination_reason', 'department_id',
        'legal_employer_id', 'created_at', 'updated_at'
    }
    
    def __init__(self):
        self.session_factory = sessionmaker(
            async_engine, 
            class_=AsyncSession, 
            expire_on_commit=False
        )
    
    async def get_retention_statistics(self, session: AsyncSession) -> Dict[str, Any]:
        """Get comprehensive retention statistics"""
        now = datetime.utcnow()
        
        # Active employees
        active_count = await session.scalar(
            select(func.count()).select_from(Employee)
            .where(Employee.status == EmployeeStatusEnum.ACTIVE)
        )
        
        # Terminated employees
        terminated_count = await session.scalar(
            select(func.count()).select_from(Employee)
            .where(Employee.status == EmployeeStatusEnum.TERMINATED)
        )
        
        # Anonymized employees
        anonymized_count = await session.scalar(
            select(func.count()).select_from(Employee)
            .where(Employee.is_anonymized == True)
        )
        
        # Employees eligible for PII anonymization (terminated > 90 days)
        pii_cutoff = now - timedelta(days=self.RETENTION_POLICIES['terminated_employee_pii'])
        eligible_for_pii_anonymization = await session.scalar(
            select(func.count()).select_from(Employee)
            .where(
                and_(
                    Employee.status == EmployeeStatusEnum.TERMINATED,
                    Employee.date_of_exit < pii_cutoff.date(),
                    Employee.is_anonymized == False,
                    Employee.has_legal_hold == False
                )
            )
        )
        
        # Employees eligible for full anonymization (terminated > 7 years)
        full_cutoff = now - timedelta(days=self.RETENTION_POLICIES['terminated_employee_core'])
        eligible_for_full_anonymization = await session.scalar(
            select(func.count()).select_from(Employee)
            .where(
                and_(
                    Employee.status == EmployeeStatusEnum.TERMINATED,
                    Employee.date_of_exit < full_cutoff.date(),
                    Employee.has_legal_hold == False
                )
            )
        )
        
        # Employees under legal hold
        legal_hold_count = await session.scalar(
            select(func.count()).select_from(Employee)
            .where(Employee.has_legal_hold == True)
        )
        
        return {
            'total_employees': active_count + terminated_count,
            'active_employees': active_count,
            'terminated_employees': terminated_count,
            'anonymized_employees': anonymized_count,
            'eligible_for_pii_anonymization': eligible_for_pii_anonymization,
            'eligible_for_full_anonymization': eligible_for_full_anonymization,
            'employees_under_legal_hold': legal_hold_count,
            'retention_policies': self.RETENTION_POLICIES,
            'timestamp': now.isoformat()
        }
    
    async def anonymize_employee_pii(
        self, 
        session: AsyncSession, 
        employee_id: str,
        reason: str = "Automatic retention policy"
    ) -> bool:
        """
        Anonymize employee PII while retaining legally required data
        """
        try:
            employee = await self.get_by_id(employee_id)
            if not employee:
                logger.warning(f"Employee {employee_id} not found for anonymization")
                return False
            
            # Check if already anonymized
            if employee.is_anonymized:
                logger.info(f"Employee {employee_id} already anonymized")
                return True
            
            # Check for legal hold
            if employee.has_legal_hold:
                logger.warning(f"Cannot anonymize employee {employee_id} - under legal hold")
                return False
            
            # Generate anonymous identifier
            anon_timestamp = int(datetime.utcnow().timestamp())
            anon_id = f"ANON_{anon_timestamp}_{str(uuid4())[:8]}"
            
            # Anonymize PII fields
            anonymization_map = {
                'first_name': 'Anonymous',
                'middle_name': None,
                'last_name': 'User',
                'preferred_name': None,
                'personal_email': None,
                'phone': None,
                'mobile': None,
                'emergency_contact_name': None,
                'emergency_contact_phone': None,
                'emergency_contact_relation': None,
                'date_of_birth': None,
                'nationality': None,
                'bio': None,
                'profile_picture_url': None,
                'linkedin_url': None,
                'national_id': None,
                'passport_number': None,
                'driver_license': None,
                'social_security_number': None,
                'bank_account_number': None,
                'bank_routing_number': None,
                'bank_name': None,
                'home_address_line1': None,
                'home_address_line2': None,
                'home_city': None,
                'home_state': None,
                'home_postal_code': None,
            }
            
            # Apply anonymization
            for field, value in anonymization_map.items():
                if hasattr(employee, field):
                    setattr(employee, field, value)
            
            # Update anonymization metadata
            employee.is_anonymized = True
            employee.anonymized_at = datetime.utcnow()
            
            # Create anonymized username but keep employee_id for audit trail
            employee.username = anon_id
            
            await self.db.commit()
            
            logger.info(f"Successfully anonymized employee {employee_id} (reason: {reason})")
            return True
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to anonymize employee {employee_id}: {e}")
            return False
    
    async def identify_employees_for_pii_anonymization(
        self, 
        session: AsyncSession,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Identify employees eligible for PII anonymization"""
        
        cutoff_date = datetime.utcnow() - timedelta(
            days=self.RETENTION_POLICIES['terminated_employee_pii']
        )
        
        result = await self.db.execute(
            select(Employee)
            .where(
                and_(
                    Employee.status == EmployeeStatusEnum.TERMINATED,
                    Employee.date_of_exit < cutoff_date.date(),
                    Employee.is_anonymized == False,
                    Employee.has_legal_hold == False
                )
            )
            .limit(limit)
        )
        
        employees = result.scalars().all()
        eligible = []
        
        for emp in employees:
            days_since_exit = (datetime.utcnow().date() - emp.date_of_exit).days
            eligible.append({
                'id': emp.id,
                'employee_id': emp.employee_id,
                'full_name': emp.full_name,
                'date_of_exit': emp.date_of_exit,
                'days_since_exit': days_since_exit,
                'department': emp.department.name if emp.department else None
            })
        
        return eligible
    
    async def apply_retention_policy(
        self, 
        session: AsyncSession, 
        dry_run: bool = True,
        batch_size: int = 50
    ) -> Dict[str, Any]:
        """Apply comprehensive data retention policies"""
        
        results = {
            'pii_anonymized': 0,
            'records_cleaned': 0,
            'errors': [],
            'dry_run': dry_run,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        try:
            # 1. Anonymize PII for terminated employees past retention period
            eligible_employees = await self.identify_employees_for_pii_anonymization(
                session, limit=batch_size
            )
            
            for emp_info in eligible_employees:
                if dry_run:
                    logger.info(f"DRY RUN: Would anonymize PII for employee {emp_info['employee_id']}")
                    results['pii_anonymized'] += 1
                else:
                    success = await self.anonymize_employee_pii(
                        session, 
                        emp_info['id'],
                        reason=f"Automatic retention policy - {emp_info['days_since_exit']} days since exit"
                    )
                    if success:
                        results['pii_anonymized'] += 1
                    else:
                        results['errors'].append(f"Failed to anonymize {emp_info['employee_id']}")
            
            # 2. Clean up old attendance records (if attendance table exists)
            try:
                attendance_cutoff = datetime.utcnow() - timedelta(
                    days=self.RETENTION_POLICIES['attendance_records']
                )
                
                if dry_run:
                    # Count records that would be deleted
                    count_result = await self.db.execute(
                        text("""
                            SELECT COUNT(*) FROM attendance_records 
                            WHERE attendance_date < :cutoff_date
                        """),
                        {"cutoff_date": attendance_cutoff.date()}
                    )
                    count = count_result.scalar() or 0
                    if count > 0:
                        logger.info(f"DRY RUN: Would delete {count} old attendance records")
                        results['records_cleaned'] += count
                else:
                    # Actually delete old records
                    delete_result = await self.db.execute(
                        text("""
                            DELETE FROM attendance_records 
                            WHERE attendance_date < :cutoff_date
                        """),
                        {"cutoff_date": attendance_cutoff.date()}
                    )
                    deleted_count = delete_result.rowcount
                    if deleted_count > 0:
                        logger.info(f"Deleted {deleted_count} old attendance records")
                        results['records_cleaned'] += deleted_count
                        
            except Exception as e:
                # Table might not exist, log and continue
                logger.warning(f"Could not clean attendance records: {e}")
            
            # 3. Clean up old leave records (if leave table exists)
            try:
                leave_cutoff = datetime.utcnow() - timedelta(
                    days=self.RETENTION_POLICIES['leave_records']
                )
                
                if dry_run:
                    count_result = await self.db.execute(
                        text("""
                            SELECT COUNT(*) FROM leave_applications 
                            WHERE end_date < :cutoff_date
                        """),
                        {"cutoff_date": leave_cutoff.date()}
                    )
                    count = count_result.scalar() or 0
                    if count > 0:
                        logger.info(f"DRY RUN: Would delete {count} old leave records")
                        results['records_cleaned'] += count
                else:
                    delete_result = await self.db.execute(
                        text("""
                            DELETE FROM leave_applications 
                            WHERE end_date < :cutoff_date
                        """),
                        {"cutoff_date": leave_cutoff.date()}
                    )
                    deleted_count = delete_result.rowcount
                    if deleted_count > 0:
                        logger.info(f"Deleted {deleted_count} old leave records")
                        results['records_cleaned'] += deleted_count
                        
            except Exception as e:
                logger.warning(f"Could not clean leave records: {e}")
            
            if not dry_run:
                await self.db.commit()
                
        except Exception as e:
            await self.db.rollback()
            error_msg = f"Data retention policy application failed: {e}"
            results['errors'].append(error_msg)
            logger.error(error_msg)
        
        return results
    
    async def handle_gdpr_deletion_request(
        self, 
        employee_id: str,
        requestor_id: str,
        reason: str,
        force: bool = False,
        session: AsyncSession = None
    ) -> Dict[str, Any]:
        """
        Handle GDPR right-to-be-forgotten request
        """
        # Validate inputs
        employee_id = validate.validate_uuid(employee_id, "Employee ID")
        requestor_id = validate.validate_uuid(requestor_id, "Requestor ID")
        validate.validate_required_field(reason, "Reason")
        
        session = session or self.db
        logger.info(f"Processing GDPR deletion request for employee {employee_id} by {requestor_id}")
        
        try:
            employee = await self.get_by_id(employee_id)
            if not employee:
                return {
                    'success': False, 
                    'reason': 'Employee not found',
                    'employee_id': employee_id
                }
            
            # Validation checks
            if employee.status == EmployeeStatusEnum.ACTIVE and not force:
                return {
                    'success': False, 
                    'reason': 'Cannot delete data for active employee without force flag',
                    'employee_id': employee_id
                }
            
            if employee.has_legal_hold and not force:
                return {
                    'success': False, 
                    'reason': 'Employee data is under legal hold',
                    'employee_id': employee_id
                }
            
            if employee.is_anonymized:
                return {
                    'success': True, 
                    'reason': 'Employee data already anonymized',
                    'employee_id': employee_id,
                    'anonymized_at': employee.anonymized_at.isoformat() if employee.anonymized_at else None
                }
            
            # Proceed with anonymization
            success = await self.anonymize_employee_pii(
                session, 
                employee_id,
                reason=f"GDPR deletion request by {requestor_id}: {reason}"
            )
            
            if success:
                # Log the GDPR request for audit purposes
                logger.info(f"GDPR deletion completed for employee {employee_id}")
                
                return {
                    'success': True,
                    'employee_id': employee_id,
                    'anonymized_at': datetime.utcnow().isoformat(),
                    'requestor': requestor_id,
                    'reason': reason,
                    'force_applied': force
                }
            else:
                return {
                    'success': False,
                    'reason': 'Anonymization failed',
                    'employee_id': employee_id
                }
                
        except Exception as e:
            logger.error(f"GDPR deletion request failed for employee {employee_id}: {e}")
            return {
                'success': False,
                'reason': f'Processing error: {str(e)}',
                'employee_id': employee_id
            }
    
    async def set_legal_hold(
        self, 
        session: AsyncSession, 
        employee_id: str,
        hold_reason: str,
        set_by: str
    ) -> bool:
        """Set legal hold on employee data to prevent deletion"""
        try:
            employee = await self.get_by_id(employee_id)
            if not employee:
                logger.warning(f"Employee {employee_id} not found for legal hold")
                return False
            
            employee.has_legal_hold = True
            await self.db.commit()
            
            logger.info(f"Legal hold set on employee {employee_id} by {set_by}: {hold_reason}")
            return True
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to set legal hold on employee {employee_id}: {e}")
            return False
    
    async def remove_legal_hold(
        self, 
        session: AsyncSession, 
        employee_id: str,
        removed_by: str,
        reason: str
    ) -> bool:
        """Remove legal hold from employee data"""
        try:
            employee = await self.get_by_id(employee_id)
            if not employee:
                logger.warning(f"Employee {employee_id} not found for legal hold removal")
                return False
            
            employee.has_legal_hold = False
            await self.db.commit()
            
            logger.info(f"Legal hold removed from employee {employee_id} by {removed_by}: {reason}")
            return True
            
        except Exception as e:
            await self.db.rollback()
            logger.error(f"Failed to remove legal hold from employee {employee_id}: {e}")
            return False
    
    async def run_maintenance(self, dry_run: bool = True) -> Dict[str, Any]:
        """Run complete data retention maintenance"""
        logger.info(f"Starting data retention maintenance (dry_run={dry_run})")
        
        async with self.session_factory() as session:
            # Get statistics before
            stats_before = await self.get_retention_statistics(session)
            
            # Apply retention policies
            retention_result = await self.apply_retention_policy(
                session, 
                dry_run=dry_run,
                batch_size=100
            )
            
            # Get statistics after
            stats_after = await self.get_retention_statistics(session)
            
            summary = {
                'timestamp': datetime.utcnow().isoformat(),
                'dry_run': dry_run,
                'statistics_before': stats_before,
                'statistics_after': stats_after,
                'retention_operations': retention_result,
                'employees_processed': retention_result['pii_anonymized'],
                'records_cleaned': retention_result['records_cleaned'],
                'errors': retention_result['errors']
            }
            
            logger.info(f"Data retention maintenance completed. "
                       f"Processed: {retention_result['pii_anonymized']} employees, "
                       f"Cleaned: {retention_result['records_cleaned']} records")
            
            return summary


# Convenience functions for scheduled tasks
async def run_daily_retention_policy():
    """Run daily data retention policy (production)"""
    # Validate inputs
    from sqlalchemy.ext.asyncio import AsyncSession
    session_factory = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        service = DataRetentionService(session)
        return await service.apply_retention_policy(dry_run=False)


async def run_retention_dry_run():
    """Run retention policy in dry-run mode for testing"""
    from sqlalchemy.ext.asyncio import AsyncSession
    session_factory = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        service = DataRetentionService(session)
        return await service.apply_retention_policy(dry_run=True)


async def get_retention_health_report():
    """Get data retention health report"""
    from sqlalchemy.ext.asyncio import AsyncSession
    session_factory = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        service = DataRetentionService(session)
        return await service.get_retention_statistics()


async def process_gdpr_request(employee_id: str, requestor_id: str, reason: str, force: bool = False):
    """Process GDPR deletion request"""
    # Validate inputs
    employee_id = validate.validate_uuid(employee_id, "Employee ID")
    requestor_id = validate.validate_uuid(requestor_id, "Requestor ID")
    validate.validate_required_field(reason, "Reason")
    
    from sqlalchemy.ext.asyncio import AsyncSession
    session_factory = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        service = DataRetentionService(session)
        return await service.handle_gdpr_deletion_request(
            employee_id, requestor_id, reason, force
        )


# Command-line interface for manual execution
if __name__ == "__main__":
    import sys
    
    async def main():
        from sqlalchemy.ext.asyncio import AsyncSession
        session_factory = sessionmaker(async_engine, class_=AsyncSession, expire_on_commit=False)
        async with session_factory() as session:
            service = DataRetentionService(session)
        
        if len(sys.argv) > 1:
            command = sys.argv[1]
            
            if command == "stats":
                stats = await get_retention_health_report()
                print("Data Retention Statistics:")
                for key, value in stats.items():
                    print(f"  {key}: {value}")
                    
            elif command == "dry-run":
                result = await run_retention_dry_run()
                print("Dry Run Results:")
                print(f"  Would anonymize: {result['pii_anonymized']} employees")
                print(f"  Would clean: {result['records_cleaned']} records")
                print(f"  Errors: {len(result['errors'])}")
                
            elif command == "maintenance":
                dry_run = sys.argv[2] != "execute" if len(sys.argv) > 2 else True
                async with service.session_factory() as session:
                    result = await service.run_maintenance(dry_run=dry_run)
                    print(f"Maintenance Results: {result}")
                    
            elif command == "gdpr":
                if len(sys.argv) < 5:
                    print("Usage: python data_retention_service.py gdpr <employee_id> <requestor_id> <reason>")
                    return
                    
                employee_id = sys.argv[2]
                requestor_id = sys.argv[3]
                reason = " ".join(sys.argv[4:])
                
                result = await process_gdpr_request(employee_id, requestor_id, reason)
                print(f"GDPR Request Result: {result}")
                
            else:
                print("Available commands: stats, dry-run, maintenance [execute], gdpr <employee_id> <requestor_id> <reason>")
        else:
            print("Usage: python data_retention_service.py [stats|dry-run|maintenance|gdpr]")
    
    asyncio.run(main())