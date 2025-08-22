"""
Input sanitization dependencies for API endpoints.
Provides automatic input sanitization for all user data.
"""

from typing import Any, Dict, List, Union
from fastapi import Depends, HTTPException
from pydantic import BaseModel
from src.utils.input_sanitizer import input_sanitizer


class SanitizedInput:
    """
    Dependency class for input sanitization that can be used across all endpoints
    """
    
    def __init__(self, allow_html: bool = False, max_length: int = None):
        self.allow_html = allow_html
        self.max_length = max_length
    
    def __call__(self, data: Any) -> Any:
        """
        Sanitize input data based on its type
        """
        return self._sanitize_recursive(data)
    
    def _sanitize_recursive(self, data: Any) -> Any:
        """
        Recursively sanitize data structures
        """
        if isinstance(data, str):
            return input_sanitizer.sanitize_string(
                data, 
                max_length=self.max_length, 
                allow_html=self.allow_html
            )
        elif isinstance(data, dict):
            return {
                input_sanitizer.sanitize_string(str(key)): self._sanitize_recursive(value)
                for key, value in data.items()
            }
        elif isinstance(data, list):
            return [self._sanitize_recursive(item) for item in data]
        elif isinstance(data, BaseModel):
            # For Pydantic models, sanitize the dict representation
            sanitized_dict = self._sanitize_recursive(data.dict())
            return type(data)(**sanitized_dict)
        else:
            return data


def sanitize_input(allow_html: bool = False, max_length: int = None):
    """
    Factory function to create sanitization dependency with custom parameters
    """
    return SanitizedInput(allow_html=allow_html, max_length=max_length)


def sanitize_search_params(
    query: str = None,
    page: int = 1,
    size: int = 10
) -> Dict[str, Any]:
    """
    Sanitize search and pagination parameters
    """
    clean_query = ""
    if query:
        clean_query = input_sanitizer.sanitize_search_query(query)
    
    clean_page, clean_size = input_sanitizer.validate_and_sanitize_pagination(
        page, size, max_size=100
    )
    
    return {
        "query": clean_query,
        "page": clean_page,
        "size": clean_size
    }


class InputSanitizationMixin:
    """
    Mixin class that can be added to Pydantic models to automatically sanitize fields
    """
    
    @classmethod
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        # Add automatic validation for string fields
        for field_name, field_info in cls.__fields__.items():
            if field_info.type_ == str:
                # Add sanitization validator
                cls.__validators__[f'sanitize_{field_name}'] = cls._sanitize_string_field
    
    @classmethod
    def _sanitize_string_field(cls, v: str) -> str:
        """Sanitize string fields in Pydantic models"""
        if not isinstance(v, str):
            return v
        return input_sanitizer.sanitize_string(v, max_length=1000)


def sanitize_profile_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Specifically sanitize user profile data
    """
    sanitized = {}
    
    for key, value in data.items():
        if key == 'email':
            sanitized[key] = input_sanitizer.sanitize_email(value) if value else value
        elif key == 'phone' or 'phone' in key.lower():
            sanitized[key] = input_sanitizer.sanitize_phone(value) if value else value
        elif key == 'url' or 'website' in key.lower() or 'link' in key.lower():
            sanitized[key] = input_sanitizer.sanitize_url(value) if value else value
        elif isinstance(value, str):
            # General string sanitization
            max_len = 500 if 'description' in key.lower() or 'bio' in key.lower() else 100
            sanitized[key] = input_sanitizer.sanitize_string(value, max_length=max_len)
        else:
            sanitized[key] = value
    
    return sanitized


def sanitize_json_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Sanitize arbitrary JSON payload
    """
    return input_sanitizer.sanitize_json(payload, max_depth=10)


# Common sanitization dependencies
sanitize_basic = sanitize_input(allow_html=False, max_length=500)
sanitize_rich_text = sanitize_input(allow_html=True, max_length=2000)
sanitize_short_text = sanitize_input(allow_html=False, max_length=100)