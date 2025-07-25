from datetime import datetime
from typing import Optional, List
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Text, Enum, UniqueConstraint, Index
from sqlalchemy.orm import relationship, Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
import uuid

from src.db.database import Base
from src.core.enums import (
    ModuleEnum, PermissionLevelEnum, PermissionScopeEnum, 
    RoleTypeEnum, AuditActionEnum, ContextTypeEnum
)


# User model has been removed - now using unified Employee model with RBAC integration


class Role(Base):
    """Role model for RBAC system"""
    __tablename__ = "roles"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    role_type: Mapped[RoleTypeEnum] = mapped_column(Enum(RoleTypeEnum), nullable=False)
    
    # Role hierarchy
    parent_role_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"))
    is_system_role: Mapped[bool] = mapped_column(Boolean, default=False)  # Cannot be deleted
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    parent_role = relationship("Role", remote_side=[id], foreign_keys=[parent_role_id], back_populates="child_roles")
    child_roles = relationship("Role", foreign_keys=[parent_role_id], back_populates="parent_role")
    employee_roles = relationship("EmployeeRole", foreign_keys="EmployeeRole.role_id", back_populates="role")
    role_permissions = relationship("RolePermission", foreign_keys="RolePermission.role_id", back_populates="role", cascade="all, delete-orphan")
    created_by_employee = relationship("Employee", foreign_keys=[created_by])

    @property
    def employees(self) -> List["Employee"]:
        """Get all employees assigned to this role"""
        return [emp_role.employee for emp_role in self.employee_roles if emp_role.is_active]


class Permission(Base):
    """Permission model defining granular access controls"""
    __tablename__ = "permissions"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Permission definition
    module: Mapped[ModuleEnum] = mapped_column(Enum(ModuleEnum), nullable=False, index=True)
    action: Mapped[PermissionLevelEnum] = mapped_column(Enum(PermissionLevelEnum), nullable=False)
    scope: Mapped[PermissionScopeEnum] = mapped_column(Enum(PermissionScopeEnum), nullable=False)
    
    # Resource specification (optional)
    resource_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    is_system_permission: Mapped[bool] = mapped_column(Boolean, default=False)  # Cannot be deleted
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    role_permissions = relationship("RolePermission", foreign_keys="RolePermission.permission_id", back_populates="permission")
    resource_permissions = relationship("ResourcePermission", foreign_keys="ResourcePermission.permission_id", back_populates="permission")
    created_by_employee = relationship("Employee", foreign_keys=[created_by])
    
    __table_args__ = (
        UniqueConstraint('module', 'action', 'scope', 'resource_type', 'resource_id', name='_permission_unique'),
        Index('ix_permission_module_action', 'module', 'action'),
        Index('ix_permission_scope', 'scope'),
    )


# UserRole has been replaced by EmployeeRole in the unified Employee model (see src/models/employee.py)


class RolePermission(Base):
    """Many-to-many relationship between roles and permissions"""
    __tablename__ = "role_permissions"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False)
    permission_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permissions.id"), nullable=False)
    
    # Permission modifiers
    is_granted: Mapped[bool] = mapped_column(Boolean, default=True)  # True=grant, False=deny
    is_inherited: Mapped[bool] = mapped_column(Boolean, default=False)  # Inherited from parent role
    
    # Context restrictions
    context_restrictions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON string for complex restrictions
    
    # Time-based permissions
    effective_from: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    effective_to: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    role = relationship("Role", foreign_keys=[role_id], back_populates="role_permissions")
    permission = relationship("Permission", foreign_keys=[permission_id], back_populates="role_permissions")
    created_by_employee = relationship("Employee", foreign_keys=[created_by])
    
    __table_args__ = (
        UniqueConstraint('role_id', 'permission_id', name='_role_permission_unique'),
        Index('ix_role_permission_active', 'role_id', 'is_active'),
        Index('ix_role_permission_granted', 'is_granted'),
    )


class ResourcePermission(Base):
    """Context-specific permissions for resources like departments, projects"""
    __tablename__ = "resource_permissions"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"), nullable=False)
    permission_id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("permissions.id"), nullable=False)
    
    # Resource specification
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)  # 'department', 'project', etc.
    resource_id: Mapped[str] = mapped_column(String(100), nullable=False)
    
    # Permission modifiers
    is_granted: Mapped[bool] = mapped_column(Boolean, default=True)
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON conditions
    
    # Time-based permissions
    effective_from: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    effective_to: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    employee = relationship("Employee", foreign_keys=[employee_id])
    permission = relationship("Permission", foreign_keys=[permission_id], back_populates="resource_permissions")
    created_by_employee = relationship("Employee", foreign_keys=[created_by])
    
    __table_args__ = (
        UniqueConstraint('employee_id', 'permission_id', 'resource_type', 'resource_id', name='_resource_permission_unique'),
        Index('ix_resource_permission_type', 'resource_type', 'resource_id'),
        Index('ix_resource_permission_employee', 'employee_id', 'is_active'),
    )


class AuditLog(Base):
    """Audit log for tracking all permission-related activities"""
    __tablename__ = "audit_logs"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    employee_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Action details
    action: Mapped[AuditActionEnum] = mapped_column(Enum(AuditActionEnum), nullable=False, index=True)
    resource_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    resource_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # Context
    module: Mapped[Optional[ModuleEnum]] = mapped_column(Enum(ModuleEnum), nullable=True)
    permission_checked: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    result: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # 'GRANTED', 'DENIED'
    
    # Additional details
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # JSON details
    ip_address: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    # Timestamp
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    employee = relationship("Employee", foreign_keys=[employee_id], back_populates="audit_logs")
    
    __table_args__ = (
        Index('ix_audit_log_employee_action', 'employee_id', 'action'),
        Index('ix_audit_log_resource', 'resource_type', 'resource_id'),
        Index('ix_audit_log_timestamp', 'timestamp'),
    )


class Department(Base):
    """Department model for organizational structure"""
    __tablename__ = "departments"

    id: Mapped[UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # Hierarchy
    parent_department_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("departments.id"))
    department_head_id: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # Audit fields
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    created_by: Mapped[Optional[UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("employees.id"))
    
    # Relationships
    parent_department = relationship("Department", remote_side=[id], foreign_keys=[parent_department_id], back_populates="child_departments")
    child_departments = relationship("Department", foreign_keys=[parent_department_id], back_populates="parent_department")
    employees = relationship("Employee", foreign_keys="Employee.department_id", back_populates="department")
    department_head = relationship("Employee", foreign_keys=[department_head_id])
    created_by_employee = relationship("Employee", foreign_keys=[created_by])