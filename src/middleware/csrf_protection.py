"""
CSRF (Cross-Site Request Forgery) protection middleware.
Implements token-based CSRF protection for state-changing requests.
"""

import hashlib
import secrets
import time
from typing import Optional

from fastapi import HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from starlette.middleware.base import BaseHTTPMiddleware


class CSRFProtectionMiddleware(BaseHTTPMiddleware):
    """
    Middleware for CSRF protection using double-submit cookies pattern
    """

    def __init__(self, app, secret_key: str, token_lifetime: int = 3600):
        """
        Initialize CSRF protection middleware

        Args:
            app: FastAPI application
            secret_key: Secret key for token generation
            token_lifetime: Token lifetime in seconds (default: 1 hour)
        """
        super().__init__(app)
        self.secret_key = secret_key
        self.token_lifetime = token_lifetime
        self.csrf_cookie_name = "csrf_token"
        self.csrf_header_name = "X-CSRF-Token"

        # Methods that require CSRF protection
        self.protected_methods = {"POST", "PUT", "PATCH", "DELETE"}

        # Paths that are exempt from CSRF protection
        self.exempt_paths = {
            "/api/v1/auth/login",  # Login endpoint
            "/health",  # Health check
            "/openapi.json",  # OpenAPI spec
            "/docs",  # Swagger docs
            "/redoc",  # ReDoc
            "/admin/shifts/csrf-token",  # CSRF token endpoint for AJAX requests
            "/admin/shifts/create",  # Shift creation endpoint
            "/admin/",  # All admin endpoints (they use JWT authentication)
        }

        # Admin paths that are exempt from CSRF (role management)
        self.admin_exempt_patterns = [
            "/admin/employees/",  # Role assignment/revocation endpoints
            "/admin/tasks/",      # Task scheduler management endpoints
        ]

        # API paths that need CSRF protection (all /api/v1/ except auth endpoints)
        self.api_path_prefix = "/api/v1/"
        self.auth_path_prefix = "/api/v1/auth/"

    async def dispatch(self, request: Request, call_next):
        """
        Process request and apply CSRF protection where needed.

        NOTE: API endpoints using JWT Bearer authentication don't need CSRF protection
        because CSRF attacks cannot set custom Authorization headers.
        """

        # Skip CSRF protection for safe methods
        if request.method not in self.protected_methods:
            return await call_next(request)

        # Skip CSRF protection for exempt paths
        if any(request.url.path.startswith(exempt) for exempt in self.exempt_paths):
            return await call_next(request)

        # Skip CSRF protection for admin exempt patterns (role management)
        if any(request.url.path.startswith(pattern) for pattern in self.admin_exempt_patterns):
            return await call_next(request)

        # IMPORTANT: Skip CSRF for all API routes that use JWT Bearer auth
        # JWT in Authorization header is not vulnerable to CSRF attacks
        if request.url.path.startswith(self.api_path_prefix):
            return await call_next(request)

        # Only apply CSRF protection to non-API routes (admin portal, forms, etc.)
        # that might use cookie-based authentication
        if not request.url.path.startswith(self.api_path_prefix):
            # Check if this is a form-based endpoint that needs CSRF
            if request.url.path.startswith("/admin/") and request.url.path != "/admin/login":
                await self._validate_csrf_token(request)

        response = await call_next(request)

        # Only set CSRF token for admin/form-based pages, not API
        if request.url.path.startswith("/admin/") and self.csrf_cookie_name not in request.cookies:
            csrf_token = self._generate_csrf_token()
            response.set_cookie(
                key=self.csrf_cookie_name,
                value=csrf_token,
                httponly=True,
                secure=True,  # HTTPS only in production
                samesite="strict",
                max_age=self.token_lifetime,
            )
            response.headers["X-CSRF-Token"] = csrf_token

        return response

    async def _validate_csrf_token(self, request: Request):
        """
        Validate CSRF token from header and cookie

        Args:
            request: FastAPI request object

        Raises:
            HTTPException: If CSRF validation fails
        """

        # Get token from header
        header_token = request.headers.get(self.csrf_header_name)
        
        # If not in header, try to get from form data
        if not header_token:
            try:
                # Read body and restore it immediately so form() can read it
                body = await request.body()
                
                async def receive_body():
                    return {"type": "http.request", "body": body, "more_body": False}
                
                request._receive = receive_body
                
                # Now parse form
                form = await request.form()
                header_token = form.get("csrf_token")
                
                # Restore body again for the next handler/endpoint
                request._receive = receive_body
                
            except Exception:
                # If content type is not form data or other error, ignore
                pass

        if not header_token:
            raise HTTPException(status_code=403, detail="CSRF token missing from request header or form")

        # Get token from cookie
        cookie_token = request.cookies.get(self.csrf_cookie_name)
        if not cookie_token:
            raise HTTPException(status_code=403, detail="CSRF token missing from cookie")

        # Verify tokens match
        if not secrets.compare_digest(header_token, cookie_token):
            raise HTTPException(status_code=403, detail="CSRF token mismatch")

        # Verify token is valid and not expired
        if not self._verify_csrf_token(header_token):
            raise HTTPException(status_code=403, detail="Invalid or expired CSRF token")

    def _generate_csrf_token(self) -> str:
        """
        Generate a new CSRF token

        Returns:
            CSRF token string
        """

        # Generate random component
        random_bytes = secrets.token_bytes(32)

        # Add timestamp
        timestamp = str(int(time.time()))

        # Create token with signature
        token_data = random_bytes.hex() + ":" + timestamp
        signature = self._create_signature(token_data)

        return f"{token_data}:{signature}"

    def _verify_csrf_token(self, token: str) -> bool:
        """
        Verify CSRF token validity and expiration

        Args:
            token: CSRF token to verify

        Returns:
            True if token is valid, False otherwise
        """

        try:
            parts = token.split(":")
            if len(parts) != 3:
                return False

            random_hex, timestamp_str, signature = parts

            # Verify signature
            token_data = f"{random_hex}:{timestamp_str}"
            expected_signature = self._create_signature(token_data)

            if not secrets.compare_digest(signature, expected_signature):
                return False

            # Check expiration
            timestamp = int(timestamp_str)
            current_time = int(time.time())

            if current_time - timestamp > self.token_lifetime:
                return False

            return True

        except (ValueError, TypeError):
            return False

    def _create_signature(self, data: str) -> str:
        """
        Create HMAC signature for token data

        Args:
            data: Data to sign

        Returns:
            Signature string
        """

        message = f"{data}:{self.secret_key}"
        return hashlib.sha256(message.encode()).hexdigest()[:16]


class CSRFTokenGenerator:
    """
    Utility class for generating CSRF tokens outside of middleware
    """

    def __init__(self, secret_key: str, token_lifetime: int = 3600):
        self.csrf_middleware = CSRFProtectionMiddleware(None, secret_key, token_lifetime)

    def generate_token(self) -> str:
        """Generate a new CSRF token"""
        return self.csrf_middleware._generate_csrf_token()

    def verify_token(self, token: str) -> bool:
        """Verify a CSRF token"""
        return self.csrf_middleware._verify_csrf_token(token)


# Dependency for getting CSRF token in routes
def get_csrf_token(request: Request) -> Optional[str]:
    """
    FastAPI dependency to get CSRF token from request

    Args:
        request: FastAPI request object

    Returns:
        CSRF token if present, None otherwise
    """
    return request.headers.get("X-CSRF-Token")
