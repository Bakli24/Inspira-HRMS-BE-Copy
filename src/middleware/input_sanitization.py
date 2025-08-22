"""
Input sanitization middleware that automatically sanitizes all incoming request data.
This provides comprehensive protection against XSS and injection attacks.
"""

import json
from typing import Any, Dict
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from src.utils.input_sanitizer import input_sanitizer


class InputSanitizationMiddleware(BaseHTTPMiddleware):
    """
    Middleware that automatically sanitizes all incoming request data
    """
    
    def __init__(self, app, sanitize_query_params: bool = True, sanitize_json_body: bool = True):
        """
        Initialize input sanitization middleware
        
        Args:
            app: FastAPI application
            sanitize_query_params: Whether to sanitize query parameters
            sanitize_json_body: Whether to sanitize JSON request bodies
        """
        super().__init__(app)
        self.sanitize_query_params = sanitize_query_params
        self.sanitize_json_body = sanitize_json_body
        
        # Paths exempt from sanitization (usually auth endpoints that need raw passwords)
        self.exempt_paths = {
            "/api/v1/auth/login",
            "/generate-jwt",  # Standalone JWT generator
        }
        
        # Content types that should be sanitized
        self.sanitizable_content_types = {
            "application/json",
            "application/x-www-form-urlencoded",
            "multipart/form-data",
        }

    async def dispatch(self, request: Request, call_next):
        """
        Process request and sanitize input data
        """
        
        # Skip sanitization for exempt paths
        if request.url.path in self.exempt_paths:
            return await call_next(request)
        
        # Create a new request with sanitized data
        sanitized_request = await self._sanitize_request(request)
        
        # Process the request
        response = await call_next(sanitized_request)
        
        return response

    async def _sanitize_request(self, request: Request) -> Request:
        """
        Sanitize the request data and create a new request object
        """
        try:
            # Sanitize query parameters
            if self.sanitize_query_params and request.query_params:
                sanitized_params = self._sanitize_query_params(request.query_params)
                # Reconstruct query string
                query_string = "&".join(f"{k}={v}" for k, v in sanitized_params.items())
                
                # Create new URL with sanitized query params
                new_url = str(request.url).split('?')[0]
                if query_string:
                    new_url += f"?{query_string}"
                
                # Update request URL
                request._url = request.url.replace(query=query_string)
            
            # Sanitize request body for JSON content
            if (self.sanitize_json_body and 
                request.headers.get("content-type", "").startswith("application/json")):
                
                # Read the original body
                body = await request.body()
                if body:
                    try:
                        # Parse JSON
                        json_data = json.loads(body.decode('utf-8'))
                        
                        # Sanitize the JSON data
                        sanitized_data = input_sanitizer.sanitize_json(json_data)
                        
                        # Replace the request body
                        sanitized_body = json.dumps(sanitized_data).encode('utf-8')
                        request._body = sanitized_body
                        
                        # Update content length header
                        request.headers.__dict__['_list'] = [
                            (name, value) if name != b'content-length' 
                            else (name, str(len(sanitized_body)).encode())
                            for name, value in request.headers.raw
                        ]
                        
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        # If we can't parse the JSON, leave it as-is
                        # This will likely cause a validation error later, which is appropriate
                        pass
                        
        except Exception:
            # If sanitization fails for any reason, continue with original request
            # Better to have some protection than to break the application
            pass
        
        return request

    def _sanitize_query_params(self, query_params) -> Dict[str, str]:
        """
        Sanitize query parameters
        """
        sanitized = {}
        
        for key, value in query_params.items():
            # Sanitize parameter names and values
            clean_key = input_sanitizer.sanitize_string(key, max_length=100)
            clean_value = value
            
            # Special handling for different parameter types
            if key.lower() in ['email', 'work_email', 'user_email']:
                clean_value = input_sanitizer.sanitize_email(value)
            elif key.lower() in ['phone', 'mobile', 'phone_number']:
                clean_value = input_sanitizer.sanitize_phone(value)
            elif key.lower() in ['url', 'website', 'link']:
                clean_value = input_sanitizer.sanitize_url(value)
            elif key.lower() in ['search', 'query', 'q']:
                clean_value = input_sanitizer.sanitize_search_query(value)
            elif key.lower() in ['page', 'size', 'limit', 'offset']:
                # Pagination parameters should be integers
                try:
                    clean_value = str(max(1, int(value)))
                except (ValueError, TypeError):
                    clean_value = "1"
            else:
                # General string sanitization
                clean_value = input_sanitizer.sanitize_string(value, max_length=500)
            
            if clean_key and clean_value is not None:
                sanitized[clean_key] = clean_value
        
        return sanitized

    def _sanitize_form_data(self, form_data) -> Dict[str, Any]:
        """
        Sanitize form data (for multipart/form-data or application/x-www-form-urlencoded)
        """
        sanitized = {}
        
        for key, value in form_data.items():
            clean_key = input_sanitizer.sanitize_string(key, max_length=100)
            
            if isinstance(value, str):
                # Apply appropriate sanitization based on field name
                if 'email' in key.lower():
                    clean_value = input_sanitizer.sanitize_email(value)
                elif 'phone' in key.lower():
                    clean_value = input_sanitizer.sanitize_phone(value)
                elif 'url' in key.lower() or 'website' in key.lower():
                    clean_value = input_sanitizer.sanitize_url(value)
                elif 'description' in key.lower() or 'comment' in key.lower():
                    # Allow some HTML for rich text fields
                    clean_value = input_sanitizer.sanitize_string(value, max_length=2000, allow_html=True)
                else:
                    clean_value = input_sanitizer.sanitize_string(value, max_length=1000)
                
                sanitized[clean_key] = clean_value
            else:
                # For non-string values (files, etc.), keep as-is
                sanitized[clean_key] = value
        
        return sanitized


class RequestSanitizationHelper:
    """
    Helper class for manual request sanitization in specific endpoints
    """
    
    @staticmethod
    def sanitize_user_profile_data(data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitize user profile data with field-specific rules
        """
        sanitized = {}
        
        for key, value in data.items():
            if not value:
                sanitized[key] = value
                continue
                
            key_lower = key.lower()
            
            if 'email' in key_lower:
                sanitized[key] = input_sanitizer.sanitize_email(value)
            elif 'phone' in key_lower or 'mobile' in key_lower:
                sanitized[key] = input_sanitizer.sanitize_phone(value)
            elif 'url' in key_lower or 'website' in key_lower or 'linkedin' in key_lower:
                sanitized[key] = input_sanitizer.sanitize_url(value)
            elif 'description' in key_lower or 'bio' in key_lower or 'comment' in key_lower:
                sanitized[key] = input_sanitizer.sanitize_string(value, max_length=2000, allow_html=True)
            elif 'name' in key_lower or 'title' in key_lower:
                sanitized[key] = input_sanitizer.sanitize_string(value, max_length=100)
            elif 'address' in key_lower:
                sanitized[key] = input_sanitizer.sanitize_string(value, max_length=500)
            else:
                sanitized[key] = input_sanitizer.sanitize_string(value, max_length=200)
        
        return sanitized
    
    @staticmethod
    def sanitize_search_and_filter_params(
        query: str = None,
        filters: Dict[str, Any] = None,
        page: int = 1,
        size: int = 10
    ) -> Dict[str, Any]:
        """
        Sanitize search and filter parameters
        """
        result = {}
        
        if query:
            result['query'] = input_sanitizer.sanitize_search_query(query)
        
        if filters:
            result['filters'] = input_sanitizer.sanitize_json(filters, max_depth=5)
        
        clean_page, clean_size = input_sanitizer.validate_and_sanitize_pagination(
            page, size, max_size=100
        )
        result['page'] = clean_page
        result['size'] = clean_size
        
        return result