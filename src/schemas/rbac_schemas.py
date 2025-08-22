from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

from src.core.enums import (
    ContextTypeEnum,
    ModuleEnum,
    PermissionLevelEnum,
    PermissionScopeEnum,
    RoleTypeEnum,
    UserStatusEnum,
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
    department_id: UUID | None = None
    manager_id: UUID | None = None


class UserUpdate(BaseSchema):
    email: str | None = None
    username: str | None = None
    full_name: str | None = None
    status: UserStatusEnum | None = None
    department_id: UUID | None = None
    manager_id: UUID | None = None


class User(UserBase):
    id: UUID
    department_id: UUID | None
    manager_id: UUID | None
    created_at: datetime
    updated_at: datetime
    last_login: datetime | None


class UserWithRoles(User):
    roles: list["RoleSummary"]


# Role schemas
class RoleBase(BaseSchema):
    name: str
    display_name: str
    description: str | None = None
    role_type: RoleTypeEnum


class RoleCreate(RoleBase):
    parent_role_id: UUID | None = None
    is_system_role: bool = False


class RoleUpdate(BaseSchema):
    display_name: str | None = None
    description: str | None = None
    parent_role_id: UUID | None = None
    is_active: bool | None = None


class RoleSummary(BaseSchema):
    id: UUID
    name: str
    display_name: str
    role_type: RoleTypeEnum


class Role(RoleBase):
    id: UUID
    parent_role_id: UUID | None
    is_system_role: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RoleWithPermissions(Role):
    permissions: list["PermissionSummary"]
    users_count: int = 0


# Permission schemas
class PermissionBase(BaseSchema):
    name: str
    display_name: str
    description: str | None = None
    module: ModuleEnum
    action: PermissionLevelEnum
    scope: PermissionScopeEnum


class PermissionCreate(PermissionBase):
    resource_type: str | None = None
    resource_id: str | None = None
    is_system_permission: bool = False


class PermissionUpdate(BaseSchema):
    display_name: str | None = None
    description: str | None = None
    is_active: bool | None = None


class PermissionSummary(BaseSchema):
    id: UUID
    name: str
    display_name: str
    module: ModuleEnum
    action: PermissionLevelEnum
    scope: PermissionScopeEnum


class Permission(PermissionBase):
    id: UUID
    resource_type: str | None
    resource_id: str | None
    is_system_permission: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


# UserRole schemas
class UserRoleBase(BaseSchema):
    user_id: UUID
    role_id: UUID
    context_type: ContextTypeEnum | None = None
    context_id: str | None = None


class UserRoleCreate(UserRoleBase):
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_primary: bool = False


class UserRoleUpdate(BaseSchema):
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_active: bool | None = None
    is_primary: bool | None = None


class UserRole(UserRoleBase):
    id: UUID
    effective_from: datetime | None
    effective_to: datetime | None
    is_active: bool
    is_primary: bool
    assigned_at: datetime
    assigned_by: UUID | None
    revoked_at: datetime | None
    revoked_by: UUID | None


class UserRoleWithDetails(UserRole):
    user: UserSummary
    role: RoleSummary


# RolePermission schemas
class RolePermissionBase(BaseSchema):
    role_id: UUID
    permission_id: UUID


class RolePermissionCreate(RolePermissionBase):
    is_granted: bool = True
    context_restrictions: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class RolePermissionUpdate(BaseSchema):
    is_granted: bool | None = None
    context_restrictions: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_active: bool | None = None


class RolePermission(RolePermissionBase):
    id: UUID
    is_granted: bool
    is_inherited: bool
    context_restrictions: str | None
    effective_from: datetime | None
    effective_to: datetime | None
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
    conditions: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class ResourcePermissionUpdate(BaseSchema):
    is_granted: bool | None = None
    conditions: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    is_active: bool | None = None


class ResourcePermission(ResourcePermissionBase):
    id: UUID
    is_granted: bool
    conditions: str | None
    effective_from: datetime | None
    effective_to: datetime | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


# Permission check schemas
class PermissionCheckRequest(BaseSchema):
    user_id: UUID
    module: ModuleEnum
    action: PermissionLevelEnum
    resource_type: str | None = None
    resource_id: str | None = None
    context: dict[str, Any] | None = None


class PermissionCheckResponse(BaseSchema):
    has_permission: bool
    reason: str
    module: ModuleEnum
    action: PermissionLevelEnum
    user_id: UUID
    checked_at: datetime


# Bulk operations schemas
class BulkRoleAssignment(BaseSchema):
    user_ids: list[UUID]
    role_id: UUID
    context_type: ContextTypeEnum | None = None
    context_id: str | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None


class BulkPermissionAssignment(BaseSchema):
    role_id: UUID
    permission_ids: list[UUID]
    is_granted: bool = True
    effective_from: datetime | None = None
    effective_to: datetime | None = None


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
    description: str | None = None


class Department(DepartmentBase):
    id: UUID
    parent_department_id: UUID | None
    department_head_id: UUID | None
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
    permissions: list[PermissionMatrixEntry]
    roles: list[RoleSummary]
    generated_at: datetime


class RolePermissionMatrix(BaseSchema):
    role_id: UUID
    role_name: str
    permissions: list[PermissionMatrixEntry]
    users_count: int
    generated_at: datetime


# Audit schemas
class AuditLogBase(BaseSchema):
    user_id: UUID | None
    action: str
    resource_type: str | None
    resource_id: str | None
    module: ModuleEnum | None
    permission_checked: str | None
    result: str | None
    details: str | None
    ip_address: str | None
    user_agent: str | None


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
    data: list[Any]
    total: int
    page: int = 1
    page_size: int = 50


class PermissionListResponse(ResponseBase):
    data: list[Permission]
    total: int
    page: int = 1
    page_size: int = 50


class RoleListResponse(ResponseBase):
    data: list[Role]
    total: int
    page: int = 1
    page_size: int = 50


class UserListResponse(ResponseBase):
    data: list[User]
    total: int
    page: int = 1
    page_size: int = 50


# Update forward references
UserWithRoles.model_rebuild()
RoleWithPermissions.model_rebuild()
UserRoleWithDetails.model_rebuild()
