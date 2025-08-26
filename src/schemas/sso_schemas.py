"""Pydantic schemas for SSO authentication endpoints"""

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, EmailStr, validator


class SSOLoginRequest(BaseModel):
    """Request schema for SSO login endpoint"""
    
    id_token: str = Field(..., description="Azure AD ID token")
    provider: str = Field(default="azure_ad", description="SSO provider name")
    
    @validator("provider")
    def validate_provider(cls, v):
        if v not in ["azure_ad"]:
            raise ValueError("Unsupported SSO provider")
        return v


class SSOCallbackRequest(BaseModel):
    """Request schema for OAuth callback endpoint"""
    
    code: str = Field(..., description="Authorization code from OAuth flow")
    redirect_uri: str = Field(..., description="Redirect URI used in OAuth flow")
    state: Optional[str] = Field(None, description="State parameter for CSRF protection")


class UserProvisionRequest(BaseModel):
    """Request schema for user provisioning endpoint"""
    
    work_email: EmailStr = Field(..., description="Work email address")
    first_name: str = Field(..., min_length=1, max_length=100, description="First name")
    last_name: str = Field(..., min_length=1, max_length=100, description="Last name")
    display_name: Optional[str] = Field(None, max_length=200, description="Display name")
    azure_ad_object_id: str = Field(..., description="Azure AD user object ID")
    sso_groups: List[str] = Field(default=[], description="List of SSO groups")


class UserInfo(BaseModel):
    """User information schema for responses"""
    
    id: str = Field(..., description="User ID")
    work_email: EmailStr = Field(..., description="Work email address")
    first_name: str = Field(..., description="First name")
    last_name: str = Field(..., description="Last name")
    display_name: str = Field(..., description="Display name")
    employee_id: Optional[str] = Field(None, description="Employee ID")
    roles: List[str] = Field(default=[], description="User roles")
    auth_method: str = Field(..., description="Authentication method")
    is_admin: bool = Field(default=False, description="Is admin user")
    is_hr: bool = Field(default=False, description="Is HR user")
    is_manager: bool = Field(default=False, description="Is manager user")
    department: Optional[str] = Field(None, description="Department name")
    last_login: Optional[datetime] = Field(None, description="Last login timestamp")


class SSOLoginResponse(BaseModel):
    """Response schema for successful SSO login"""
    
    access_token: str = Field(..., description="Internal JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiration time in seconds")
    user: UserInfo = Field(..., description="User information")


class UserProvisionResponse(BaseModel):
    """Response schema for user provisioning"""
    
    user: UserInfo = Field(..., description="User information")
    is_new_user: bool = Field(..., description="Whether the user was newly created")
    roles: List[str] = Field(..., description="Assigned roles")


class SSOErrorResponse(BaseModel):
    """Error response schema for SSO endpoints"""
    
    error: str = Field(..., description="Error type")
    error_description: str = Field(..., description="Error description")
    details: Optional[Dict[str, Any]] = Field(None, description="Additional error details")


class TokenValidationRequest(BaseModel):
    """Request schema for token validation"""
    
    token: str = Field(..., description="Token to validate")
    token_type: str = Field(default="id_token", description="Type of token")


class TokenValidationResponse(BaseModel):
    """Response schema for token validation"""
    
    valid: bool = Field(..., description="Whether token is valid")
    user_info: Optional[Dict[str, Any]] = Field(None, description="User information from token")
    error: Optional[str] = Field(None, description="Error message if validation failed")


class GroupSyncRequest(BaseModel):
    """Request schema for group synchronization"""
    
    access_token: str = Field(..., description="Azure AD access token for Graph API")


class GroupSyncResponse(BaseModel):
    """Response schema for group synchronization"""
    
    groups: List[str] = Field(..., description="Updated group list")
    roles: List[str] = Field(..., description="Updated roles")
    success: bool = Field(..., description="Whether sync was successful")


# Additional schemas for admin endpoints
class SSOUserListResponse(BaseModel):
    """Response schema for listing SSO users"""
    
    users: List[UserInfo] = Field(..., description="List of SSO users")
    total: int = Field(..., description="Total number of SSO users")
    page: int = Field(..., description="Current page number")
    per_page: int = Field(..., description="Items per page")


class SSOStatsResponse(BaseModel):
    """Response schema for SSO statistics"""
    
    total_sso_users: int = Field(..., description="Total SSO users")
    active_sso_users: int = Field(..., description="Active SSO users")
    sso_logins_today: int = Field(..., description="SSO logins today")
    sso_logins_this_month: int = Field(..., description="SSO logins this month")
    popular_groups: List[Dict[str, Any]] = Field(..., description="Popular SSO groups")


class SSOConfigResponse(BaseModel):
    """Response schema for SSO configuration"""
    
    sso_enabled: bool = Field(..., description="Whether SSO is enabled")
    auto_provisioning: bool = Field(..., description="Whether auto-provisioning is enabled")
    default_role: str = Field(..., description="Default role for new SSO users")
    supported_providers: List[str] = Field(..., description="Supported SSO providers")
    azure_tenant_id: Optional[str] = Field(None, description="Azure tenant ID (if configured)")


# Validation helpers
class AzureADClaims(BaseModel):
    """Schema for Azure AD token claims"""
    
    oid: str = Field(..., description="Object ID")
    email: Optional[str] = Field(None, description="Email address")
    preferred_username: Optional[str] = Field(None, description="Preferred username")
    given_name: Optional[str] = Field(None, description="Given name")
    family_name: Optional[str] = Field(None, description="Family name")
    name: Optional[str] = Field(None, description="Full name")
    upn: Optional[str] = Field(None, description="User Principal Name")
    groups: List[str] = Field(default=[], description="Group memberships")
    tid: Optional[str] = Field(None, description="Tenant ID")
    iss: Optional[str] = Field(None, description="Issuer")
    aud: Optional[str] = Field(None, description="Audience")
    exp: Optional[int] = Field(None, description="Expiration timestamp")
    iat: Optional[int] = Field(None, description="Issued at timestamp")
    
    @validator("email", "preferred_username")
    def extract_email(cls, v, values):
        """Extract email if not present in email field"""
        if not values.get("email") and v and "@" in v:
            return v
        return v