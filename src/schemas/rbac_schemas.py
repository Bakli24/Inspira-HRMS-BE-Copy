from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, validator
from uuid import UUID

from src.core.enums import (
    ModuleEnum, PermissionLevelEnum, PermissionScopeEnum,
    RoleTypeEnum, UserStatusEnum, ContextTypeEnum
)


# Base schemas
class BaseSchema(BaseModel):
    class Config:
        from_attributes = True


# User schemas
class UserBase(BaseSchema):
    employee_id: str
    email: str
    username: str
    full_name: str
    status: UserStatusEnum = UserStatusEnum.ACTIVE


class UserCreate(UserBase):
    password: str
    department_id: Optional[UUID] = None
    manager_id: Optional[UUID] = None


class UserUpdate(BaseSchema):
    email: Optional[str] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
    status: Optional[UserStatusEnum] = None
    department_id: Optional[UUID] = None
    manager_id: Optional[UUID] = None


class User(UserBase):
    id: UUID
    department_id: Optional[UUID]
    manager_id: Optional[UUID]
    created_at: datetime
    updated_at: datetime
    last_login: Optional[datetime]


class UserWithRoles(User):
    roles: List['RoleSummary']


# Role schemas
class RoleBase(BaseSchema):
    name: str
    display_name: str
    description: Optional[str] = None
    role_type: RoleTypeEnum


class RoleCreate(RoleBase):
    parent_role_id: Optional[UUID] = None
    is_system_role: bool = False


class RoleUpdate(BaseSchema):
    display_name: Optional[str] = None
    description: Optional[str] = None
    parent_role_id: Optional[UUID] = None
    is_active: Optional[bool] = None


class RoleSummary(BaseSchema):
    id: UUID
    name: str
    display_name: str
    role_type: RoleTypeEnum


class Role(RoleBase):
    id: UUID
    parent_role_id: Optional[UUID]
    is_system_role: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RoleWithPermissions(Role):
    permissions: List['PermissionSummary']
    users_count: int = 0


# Permission schemas
class PermissionBase(BaseSchema):
    name: str
    display_name: str
    description: Optional[str] = None
    module: ModuleEnum
    action: PermissionLevelEnum
    scope: PermissionScopeEnum


class PermissionCreate(PermissionBase):
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    is_system_permission: bool = False


class PermissionUpdate(BaseSchema):
    display_name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None


class PermissionSummary(BaseSchema):
    id: UUID
    name: str
    display_name: str
    module: ModuleEnum
    action: PermissionLevelEnum
    scope: PermissionScopeEnum


class Permission(PermissionBase):
    id: UUID
    resource_type: Optional[str]
    resource_id: Optional[str]
    is_system_permission: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


# UserRole schemas
class UserRoleBase(BaseSchema):
    user_id: UUID
    role_id: UUID
    context_type: Optional[ContextTypeEnum] = None
    context_id: Optional[str] = None


class UserRoleCreate(UserRoleBase):
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    is_primary: bool = False


class UserRoleUpdate(BaseSchema):
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    is_active: Optional[bool] = None
    is_primary: Optional[bool] = None


class UserRole(UserRoleBase):
    id: UUID
    effective_from: Optional[datetime]
    effective_to: Optional[datetime]
    is_active: bool
    is_primary: bool
    assigned_at: datetime
    assigned_by: Optional[UUID]
    revoked_at: Optional[datetime]
    revoked_by: Optional[UUID]


class UserRoleWithDetails(UserRole):
    user: UserSummary
    role: RoleSummary


# RolePermission schemas
class RolePermissionBase(BaseSchema):
    role_id: UUID
    permission_id: UUID


class RolePermissionCreate(RolePermissionBase):
    is_granted: bool = True
    context_restrictions: Optional[str] = None
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


class RolePermissionUpdate(BaseSchema):
    is_granted: Optional[bool] = None
    context_restrictions: Optional[str] = None
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    is_active: Optional[bool] = None


class RolePermission(RolePermissionBase):
    id: UUID
    is_granted: bool
    is_inherited: bool
    context_restrictions: Optional[str]
    effective_from: Optional[datetime]
    effective_to: Optional[datetime]
    is_active: bool
    created_at: datetime
    updated_at: datetime


# ResourcePermission schemas
class ResourcePermissionBase(BaseSchema):
    user_id: UUID
    permission_id: UUID
    resource_type: str
    resource_id: str


class ResourcePermissionCreate(ResourcePermissionBase):
    is_granted: bool = True
    conditions: Optional[str] = None
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


class ResourcePermissionUpdate(BaseSchema):
    is_granted: Optional[bool] = None
    conditions: Optional[str] = None
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None
    is_active: Optional[bool] = None


class ResourcePermission(ResourcePermissionBase):
    id: UUID
    is_granted: bool
    conditions: Optional[str]
    effective_from: Optional[datetime]
    effective_to: Optional[datetime]
    is_active: bool
    created_at: datetime
    updated_at: datetime


# Permission check schemas
class PermissionCheckRequest(BaseSchema):
    user_id: UUID
    module: ModuleEnum
    action: PermissionLevelEnum
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None


class PermissionCheckResponse(BaseSchema):
    has_permission: bool
    reason: str
    module: ModuleEnum
    action: PermissionLevelEnum
    user_id: UUID
    checked_at: datetime


# Bulk operations schemas
class BulkRoleAssignment(BaseSchema):
    user_ids: List[UUID]
    role_id: UUID
    context_type: Optional[ContextTypeEnum] = None
    context_id: Optional[str] = None
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


class BulkPermissionAssignment(BaseSchema):
    role_id: UUID
    permission_ids: List[UUID]
    is_granted: bool = True
    effective_from: Optional[datetime] = None
    effective_to: Optional[datetime] = None


# User summary for relationships
class UserSummary(BaseSchema):
    id: UUID
    employee_id: str
    full_name: str
    email: str
    status: UserStatusEnum


# Department schema
class DepartmentBase(BaseSchema):
    name: str
    code: str
    description: Optional[str] = None


class Department(DepartmentBase):
    id: UUID
    parent_department_id: Optional[UUID]
    department_head_id: Optional[UUID]
    is_active: bool
    created_at: datetime
    updated_at: datetime


# Permission matrix schemas
class PermissionMatrixEntry(BaseSchema):
    module: ModuleEnum
    action: PermissionLevelEnum
    scope: PermissionScopeEnum
    has_permission: bool
    source: str  # "role", "direct", "inherited"


class UserPermissionMatrix(BaseSchema):
    user_id: UUID
    user_name: str
    permissions: List[PermissionMatrixEntry]
    roles: List[RoleSummary]
    generated_at: datetime


class RolePermissionMatrix(BaseSchema):
    role_id: UUID
    role_name: str
    permissions: List[PermissionMatrixEntry]
    users_count: int
    generated_at: datetime


# Audit schemas
class AuditLogBase(BaseSchema):
    user_id: Optional[UUID]
    action: str
    resource_type: Optional[str]
    resource_id: Optional[str]
    module: Optional[ModuleEnum]
    permission_checked: Optional[str]
    result: Optional[str]
    details: Optional[str]
    ip_address: Optional[str]
    user_agent: Optional[str]


class AuditLog(AuditLogBase):
    id: UUID
    timestamp: datetime


# Response schemas
class ResponseBase(BaseSchema):
    success: bool
    message: str


class DataResponse(ResponseBase):
    data: Any


class ListResponse(ResponseBase):
    data: List[Any]
    total: int
    page: int = 1
    page_size: int = 50


class PermissionListResponse(ResponseBase):
    data: List[Permission]
    total: int
    page: int = 1
    page_size: int = 50


class RoleListResponse(ResponseBase):
    data: List[Role]
    total: int
    page: int = 1
    page_size: int = 50


class UserListResponse(ResponseBase):
    data: List[User]
    total: int
    page: int = 1
    page_size: int = 50


# Update forward references
UserWithRoles.model_rebuild()
RoleWithPermissions.model_rebuild()
UserRoleWithDetails.model_rebuild()