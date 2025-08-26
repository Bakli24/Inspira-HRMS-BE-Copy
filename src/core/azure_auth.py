"""Azure AD authentication utilities for SSO integration"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx
import jwt
from jose import JWTError
from msal import ConfidentialClientApplication

from src.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class AzureADError(Exception):
    """Custom exception for Azure AD authentication errors"""

    pass


class AzureADTokenValidator:
    """Validates Azure AD ID tokens and extracts user information"""

    def __init__(self):
        self.settings = get_settings()
        self.client_id = self.settings.azure_client_id
        self.tenant_id = self.settings.azure_tenant_id
        self.authority = self.settings.azure_authority

        # MSAL client for token validation
        self.msal_app = ConfidentialClientApplication(
            client_id=self.settings.azure_client_id,
            client_credential=self.settings.azure_client_secret,
            authority=self.settings.azure_authority,
        )

        # Cache for JWKs (JSON Web Keys)
        self._jwks_cache = None
        self._jwks_cache_expires = None

    async def get_azure_jwks(self, force_refresh: bool = False) -> Dict[str, Any]:
        """Get Azure AD public keys for token validation"""

        # Check cache first (unless force refresh)
        if (
            not force_refresh
            and self._jwks_cache
            and self._jwks_cache_expires
            and datetime.utcnow() < self._jwks_cache_expires
        ):
            return self._jwks_cache

        # Try multiple JWKS endpoints to handle key rotation and different token issuers
        jwks_urls = [
            # Microsoft Identity Platform v2.0 endpoints
            f"https://login.microsoftonline.com/{self.tenant_id}/discovery/v2.0/keys",
            f"https://login.microsoftonline.com/{self.tenant_id}/discovery/keys",
            "https://login.microsoftonline.com/common/discovery/v2.0/keys",
            "https://login.microsoftonline.com/common/discovery/keys",
            # STS (Security Token Service) endpoints for v1.0 tokens
            f"https://login.windows.net/{self.tenant_id}/discovery/keys",
            "https://login.windows.net/common/discovery/keys",
            # Alternative STS endpoints
            f"https://sts.windows.net/{self.tenant_id}/discovery/keys",
            "https://sts.windows.net/common/discovery/keys"
        ]

        all_keys = []
        last_error = None

        async with httpx.AsyncClient() as client:
            for jwks_url in jwks_urls:
                try:
                    response = await client.get(jwks_url, timeout=10)
                    response.raise_for_status()
                    
                    jwks_data = response.json()
                    keys = jwks_data.get("keys", [])
                    all_keys.extend(keys)
                    
                    logger.info(f"Fetched {len(keys)} keys from {jwks_url}")
                    
                except Exception as e:
                    logger.warning(f"Failed to fetch from {jwks_url}: {str(e)}")
                    last_error = e
                    continue

        if not all_keys:
            logger.error(f"Failed to fetch Azure AD JWKS from all endpoints")
            raise AzureADError(f"Failed to fetch Azure AD public keys: {str(last_error)}")

        # Remove duplicate keys based on kid
        unique_keys = {}
        for key in all_keys:
            kid = key.get("kid")
            if kid:
                unique_keys[kid] = key

        combined_jwks = {"keys": list(unique_keys.values())}
        
        # Cache for 1 hour (shorter cache to handle key rotation better)
        self._jwks_cache = combined_jwks
        self._jwks_cache_expires = datetime.utcnow() + timedelta(hours=1)
        
        logger.info(f"Combined JWKS cache updated with {len(unique_keys)} unique keys")
        return combined_jwks

    def get_key_from_jwks(self, jwks: Dict[str, Any], kid: str) -> Optional[Dict[str, Any]]:
        """Extract specific key from JWKS by key ID"""

        for key in jwks.get("keys", []):
            if key.get("kid") == kid:
                return key
        return None

    async def validate_azure_token(self, id_token: str) -> Dict[str, Any]:
        """
        Validate Azure AD ID token and extract user claims

        Args:
            id_token: The Azure AD ID token to validate

        Returns:
            Dict containing validated user claims

        Raises:
            AzureADError: If token validation fails
        """

        try:
            # Decode token header to get key ID
            unverified_header = jwt.get_unverified_header(id_token)
            kid = unverified_header.get("kid")

            if not kid:
                raise AzureADError("Token missing key ID (kid)")

            # Get Azure AD public keys
            jwks = await self.get_azure_jwks()
            key_data = self.get_key_from_jwks(jwks, kid)

            # If key not found, force refresh from all endpoints and try again
            if not key_data:
                logger.info(f"Key ID {kid} not found in cached JWKS, refreshing from all endpoints...")
                
                # Force refresh from all JWKS endpoints
                jwks = await self.get_azure_jwks(force_refresh=True)
                key_data = self.get_key_from_jwks(jwks, kid)
                
                if not key_data:
                    # Log available keys for debugging
                    available_keys = [key.get("kid") for key in jwks.get("keys", []) if key.get("kid")]
                    logger.error(f"Key ID {kid} not found. Available keys: {available_keys[:5]}...")
                    raise AzureADError(f"Token signed with rotated key '{kid}'. Please refresh your authentication session. This usually happens when Azure AD rotates signing keys and your token is from before the rotation.")

            # Convert JWK to PEM format for PyJWT
            public_key = jwt.algorithms.RSAAlgorithm.from_jwk(key_data)

            # Validate token
            payload = jwt.decode(
                id_token,
                public_key,
                algorithms=["RS256"],
                audience=self.client_id,
                issuer=f"https://login.microsoftonline.com/{self.tenant_id}/v2.0",
                options={
                    "verify_signature": True,
                    "verify_aud": True,
                    "verify_iss": True,
                    "verify_exp": True,
                    "verify_iat": True,
                },
            )

            # Extract user information
            user_info = self._extract_user_info(payload)

            logger.info(f"Successfully validated Azure AD token for user: {user_info.get('email')}")
            return user_info

        except jwt.ExpiredSignatureError:
            raise AzureADError("Token has expired")
        except jwt.InvalidTokenError as e:
            raise AzureADError(f"Invalid token: {str(e)}")
        except Exception as e:
            logger.error(f"Azure AD token validation failed: {str(e)}")
            raise AzureADError(f"Token validation failed: {str(e)}")

    def _extract_user_info(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and normalize user information from Azure AD token payload"""

        # Get user basic info
        user_info = {
            "azure_ad_object_id": payload.get("oid"),  # Object ID
            "work_email": payload.get("email") or payload.get("preferred_username"),
            "first_name": payload.get("given_name", ""),
            "last_name": payload.get("family_name", ""),
            "display_name": payload.get("name", ""),
            "upn": payload.get("upn"),  # User Principal Name
        }

        # Extract group information if present
        groups = payload.get("groups", [])
        if isinstance(groups, list):
            user_info["sso_groups"] = groups
        else:
            user_info["sso_groups"] = []

        # Additional claims
        user_info.update(
            {
                "tenant_id": payload.get("tid"),
                "issuer": payload.get("iss"),
                "audience": payload.get("aud"),
                "token_expires_at": datetime.fromtimestamp(payload.get("exp", 0)),
                "token_issued_at": datetime.fromtimestamp(payload.get("iat", 0)),
            }
        )

        return user_info

    async def get_user_groups(self, access_token: str, user_id: str) -> List[str]:
        """
        Get user's group memberships from Microsoft Graph API

        Args:
            access_token: Valid access token for Microsoft Graph
            user_id: Azure AD user object ID

        Returns:
            List of group display names
        """

        graph_url = f"https://graph.microsoft.com/v1.0/users/{user_id}/memberOf"

        try:
            async with httpx.AsyncClient() as client:
                headers = {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                }

                response = await client.get(graph_url, headers=headers, timeout=10)
                response.raise_for_status()

                data = response.json()
                groups = []

                for item in data.get("value", []):
                    if item.get("@odata.type") == "#microsoft.graph.group":
                        groups.append(item.get("displayName", ""))

                return [g for g in groups if g]  # Filter out empty strings

        except Exception as e:
            logger.warning(f"Failed to fetch user groups from Graph API: {str(e)}")
            return []

    def map_groups_to_roles(self, sso_groups: List[str]) -> List[str]:
        """
        Map Azure AD groups to internal application roles

        Args:
            sso_groups: List of Azure AD group names

        Returns:
            List of internal role names
        """

        # Define group to role mapping
        # This should be configurable in production
        group_role_mapping = {
            "HRMS_Admins": ["admin", "hr", "manager", "employee"],
            "HRMS_HR": ["hr", "manager", "employee"],
            "HRMS_Managers": ["manager", "employee"],
            "HRMS_Employees": ["employee"],
        }

        roles = set()

        for group in sso_groups:
            if group in group_role_mapping:
                roles.update(group_role_mapping[group])

        # Default role if no groups match
        if not roles:
            roles.add(self.settings.sso_default_role)

        return list(roles)

    async def validate_access_token(self, access_token: str) -> Dict[str, Any]:
        """
        Validate Azure AD access token (for Graph API calls)

        Args:
            access_token: The access token to validate

        Returns:
            Dict containing token claims
        """

        try:
            # For access tokens, we typically validate by making a call to Graph API
            graph_url = "https://graph.microsoft.com/v1.0/me"

            async with httpx.AsyncClient() as client:
                headers = {
                    "Authorization": f"Bearer {access_token}",
                    "Content-Type": "application/json",
                }

                response = await client.get(graph_url, headers=headers, timeout=10)
                response.raise_for_status()

                return response.json()

        except Exception as e:
            logger.error(f"Access token validation failed: {str(e)}")
            raise AzureADError(f"Access token validation failed: {str(e)}")


# Global validator instance
azure_validator = AzureADTokenValidator()


async def validate_azure_id_token(id_token: str) -> Dict[str, Any]:
    """Convenience function to validate Azure AD ID token"""
    return await azure_validator.validate_azure_token(id_token)


async def get_user_azure_groups(access_token: str, user_id: str) -> List[str]:
    """Convenience function to get user groups"""
    return await azure_validator.get_user_groups(access_token, user_id)


def map_azure_groups_to_roles(groups: List[str]) -> List[str]:
    """Convenience function to map groups to roles"""
    return azure_validator.map_groups_to_roles(groups)
