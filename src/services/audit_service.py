"""
Centralized audit logging service for consistent audit trail implementation
"""
import json
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, Union
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import insert

from src.core.enums import AuditActionEnum, ModuleEnum
from src.core.logging_config import get_logger
from src.models.rbac import AuditLog
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate

logger = get_logger(__name__)


class AuditService(BaseService[AuditLog]):
    """Service for consistent audit logging across the application"""
    
    def __init__(self, db: AsyncSession):
        super().__init__(db, AuditLog)
    
    async def log_action(
        self,
        employee_id: Optional[Union[str, uuid.UUID]],
        action: AuditActionEnum,
        module: Optional[ModuleEnum] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
        result: Optional[str] = None,
        request: Optional[Request] = None,
        permission_checked: Optional[str] = None
    ) -> AuditLog:
        """
        Log an audit action with standardized format
        
        Args:
            db: Database session
            employee_id: ID of the employee performing the action
            action: Type of action being performed
            module: Module/system component where action occurred
            resource_type: Type of resource being acted upon
            resource_id: ID of the specific resource
            details: Additional context information
            result: Result of the action (GRANTED, DENIED, SUCCESS, FAILED)
            request: FastAPI request object for extracting IP/user agent
            permission_checked: Permission that was checked
            
        Returns:
            Created AuditLog instance
        """
        try:
            # Extract request metadata if available
            ip_address = None
            user_agent = None
            
            if request:
                ip_address = AuditService._get_client_ip(request)
                user_agent = request.headers.get("user-agent", "")[:500]  # Limit length
            
            # Serialize details to JSON if provided
            details_json = None
            if details:
                try:
                    details_json = json.dumps(details, default=str, ensure_ascii=False)
                except (TypeError, ValueError) as e:
                    logger.warning(f"Failed to serialize audit details: {e}")
                    details_json = str(details)
            
            # Add validation
            if employee_id:
                employee_id = validate.validate_uuid(employee_id, "Employee ID")
            
            # Create audit log entry
            audit_data = {
                "employee_id": employee_id,
                "action": action,
                "module": module,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "details": details_json,
                "result": result,
                "ip_address": ip_address,
                "user_agent": user_agent,
                "permission_checked": permission_checked,
                "timestamp": datetime.utcnow()
            }
            
            # Use BaseService create method
            audit_log = await self.create(audit_data)
            await self.db.commit()
            
            logger.debug(f"Audit log created: {action.value} by employee {employee_id} on {resource_type}:{resource_id}")
            
            return audit_log
            
        except Exception as e:
            logger.error(f"Failed to create audit log: {e}")
            await self.db.rollback()
            raise
    
    @staticmethod
    def _get_client_ip(request: Request) -> str:
        """Extract client IP from request, considering proxies"""
        # Check for forwarded headers first (proxy scenarios)
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            # Take the first IP in case of multiple proxies
            return forwarded_for.split(",")[0].strip()
        
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()
        
        # Fall back to direct client IP
        if hasattr(request, "client") and request.client:
            return request.client.host
        
        return "unknown"
    
    async def log_authentication(
        self,
        employee_id: Optional[Union[str, uuid.UUID]],
        action: AuditActionEnum,
        result: str,
        request: Optional[Request] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> AuditLog:
        """Log authentication-related actions"""
        return await self.log_action(
            employee_id=employee_id,
            action=action,
            module=ModuleEnum.AUTHENTICATION,
            resource_type="session",
            result=result,
            request=request,
            details=details
        )
    
    async def log_permission_check(
        self,
        employee_id: Union[str, uuid.UUID],
        permission: str,
        result: str,
        module: ModuleEnum,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        request: Optional[Request] = None
    ) -> AuditLog:
        """Log permission check results"""
        return await self.log_action(
            employee_id=employee_id,
            action=AuditActionEnum.PERMISSION_CHECK,
            module=module,
            resource_type=resource_type,
            resource_id=resource_id,
            result=result,
            permission_checked=permission,
            request=request
        )
    
    @staticmethod
    async def log_data_access(
        db: AsyncSession,
        employee_id: Union[str, uuid.UUID],
        action: AuditActionEnum,
        resource_type: str,
        resource_id: Optional[str] = None,
        module: ModuleEnum = ModuleEnum.GENERAL,
        request: Optional[Request] = None,
        details: Optional[Dict[str, Any]] = None
    ) -> AuditLog:
        """Log data access actions (create, read, update, delete)"""
        audit_service = AuditService(db)
        return await audit_service.log_action(
            employee_id=employee_id,
            action=action,
            module=module,
            resource_type=resource_type,
            resource_id=resource_id,
            result="SUCCESS",
            request=request,
            details=details
        )
    
    @staticmethod
    async def log_system_action(
        db: AsyncSession,
        action: AuditActionEnum,
        details: Optional[Dict[str, Any]] = None,
        module: ModuleEnum = ModuleEnum.SYSTEM,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None
    ) -> AuditLog:
        """Log system-level actions (no specific user)"""
        audit_service = AuditService(db)
        return await audit_service.log_action(
            employee_id=None,
            action=action,
            module=module,
            resource_type=resource_type,
            resource_id=resource_id,
            result="SUCCESS",
            details=details
        )


# Convenience functions for common audit scenarios
async def audit_login(db: AsyncSession, employee_id: str, success: bool, request: Request) -> AuditLog:
    """Audit user login attempt"""
    audit_service = AuditService(db)
    return await audit_service.log_authentication(
        employee_id=employee_id,
        action=AuditActionEnum.LOGIN,
        result="SUCCESS" if success else "FAILED",
        request=request
    )


async def audit_logout(db: AsyncSession, employee_id: str, request: Request) -> AuditLog:
    """Audit user logout"""
    audit_service = AuditService(db)
    return await audit_service.log_authentication(
        employee_id=employee_id,
        action=AuditActionEnum.LOGOUT,
        result="SUCCESS",
        request=request
    )


async def audit_permission_denied(
    db: AsyncSession,
    employee_id: str,
    permission: str,
    module: ModuleEnum,
    resource_type: str = None,
    resource_id: str = None,
    request: Request = None
) -> AuditLog:
    """Audit permission denied events"""
    audit_service = AuditService(db)
    return await audit_service.log_permission_check(
        employee_id=employee_id,
        permission=permission,
        result="DENIED",
        module=module,
        resource_type=resource_type,
        resource_id=resource_id,
        request=request
    )


async def audit_permission_granted(
    db: AsyncSession,
    employee_id: str,
    permission: str,
    module: ModuleEnum,
    resource_type: str = None,
    resource_id: str = None,
    request: Request = None
) -> AuditLog:
    """Audit permission granted events"""
    audit_service = AuditService(db)
    return await audit_service.log_permission_check(
        employee_id=employee_id,
        permission=permission,
        result="GRANTED",
        module=module,
        resource_type=resource_type,
        resource_id=resource_id,
        request=request
    )


async def audit_data_modification(
    db: AsyncSession,
    employee_id: str,
    action: AuditActionEnum,
    resource_type: str,
    resource_id: str,
    changes: Dict[str, Any] = None,
    module: ModuleEnum = ModuleEnum.GENERAL,
    request: Request = None
) -> AuditLog:
    """Audit data modification events"""
    return await AuditService.log_data_access(
        db=db,
        employee_id=employee_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        module=module,
        request=request,
        details={"changes": changes} if changes else None
    )