"""
CSRF token helpers for admin templates and forms.
Provides utilities for generating and validating CSRF tokens in admin interfaces.
"""

from fastapi import Request
from src.middleware.csrf_protection import CSRFTokenGenerator
from src.core.config import get_settings

settings = get_settings()
csrf_generator = CSRFTokenGenerator(settings.secret_key)


def get_csrf_token_for_template(request: Request = None) -> str:
    """
    Get CSRF token for use in templates
    
    Args:
        request: FastAPI request object (optional)
        
    Returns:
        CSRF token string
    """
    # Try to get existing token from request/cookie first
    if request and hasattr(request, 'cookies'):
        existing_token = request.cookies.get('csrf_token')
        if existing_token and csrf_generator.verify_token(existing_token):
            return existing_token
    
    # Generate new token
    return csrf_generator.generate_token()


def csrf_token_input(token: str) -> str:
    """
    Generate HTML for CSRF token hidden input
    
    Args:
        token: CSRF token
        
    Returns:
        HTML string for hidden input
    """
    return f'<input type="hidden" name="csrf_token" value="{token}" />'


def add_csrf_to_context(context: dict, request: Request = None) -> dict:
    """
    Add CSRF token to template context
    
    Args:
        context: Existing template context
        request: FastAPI request object
        
    Returns:
        Updated context with CSRF token
    """
    csrf_token = get_csrf_token_for_template(request)
    context.update({
        'csrf_token': csrf_token,
        'csrf_input': csrf_token_input(csrf_token)
    })
    return context