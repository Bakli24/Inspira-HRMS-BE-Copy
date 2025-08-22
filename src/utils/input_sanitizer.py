"""
Input sanitization utilities for preventing XSS and injection attacks.
Provides comprehensive sanitization for user-generated content.
"""

import html
import re
import bleach
from urllib.parse import urlparse
from typing import Any, Dict, List, Optional, Union


class InputSanitizer:
    """Service for sanitizing user input to prevent security vulnerabilities"""

    def __init__(self):
        # Allowed HTML tags for rich text content (very restrictive)
        self.allowed_tags = [
            'p', 'br', 'strong', 'em', 'u', 'ol', 'ul', 'li',
            'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'blockquote'
        ]
        
        # Allowed HTML attributes
        self.allowed_attributes = {
            '*': ['class'],
            'a': ['href', 'title'],
            'abbr': ['title'],
            'acronym': ['title']
        }
        
        # URL protocols that are allowed
        self.allowed_protocols = ['http', 'https', 'mailto']

    def sanitize_string(self, value: str, max_length: Optional[int] = None, 
                       allow_html: bool = False) -> str:
        """
        Sanitize a string input
        
        Args:
            value: Input string to sanitize
            max_length: Maximum allowed length
            allow_html: Whether to allow safe HTML tags
            
        Returns:
            Sanitized string
        """
        if not isinstance(value, str):
            return ""
        
        # Remove null bytes and control characters
        sanitized = self._remove_control_characters(value)
        
        # Trim whitespace
        sanitized = sanitized.strip()
        
        if allow_html:
            # Clean HTML while allowing safe tags
            sanitized = bleach.clean(
                sanitized,
                tags=self.allowed_tags,
                attributes=self.allowed_attributes,
                protocols=self.allowed_protocols,
                strip=True
            )
        else:
            # Escape HTML entities
            sanitized = html.escape(sanitized)
        
        # Limit length if specified
        if max_length and len(sanitized) > max_length:
            sanitized = sanitized[:max_length].rstrip()
        
        return sanitized

    def sanitize_email(self, email: str) -> str:
        """
        Sanitize and validate email address
        
        Args:
            email: Email address to sanitize
            
        Returns:
            Sanitized email or empty string if invalid
        """
        if not isinstance(email, str):
            return ""
        
        # Basic sanitization
        sanitized = self.sanitize_string(email, max_length=254, allow_html=False)
        
        # Basic email validation
        email_pattern = re.compile(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$')
        if not email_pattern.match(sanitized):
            return ""
        
        return sanitized.lower()

    def sanitize_phone(self, phone: str) -> str:
        """
        Sanitize phone number
        
        Args:
            phone: Phone number to sanitize
            
        Returns:
            Sanitized phone number
        """
        if not isinstance(phone, str):
            return ""
        
        # Remove all non-digit and non-plus characters
        sanitized = re.sub(r'[^\d+\-\(\)\s]', '', phone.strip())
        
        # Limit length
        return sanitized[:20]

    def sanitize_url(self, url: str) -> str:
        """
        Sanitize URL and ensure it's safe
        
        Args:
            url: URL to sanitize
            
        Returns:
            Sanitized URL or empty string if unsafe
        """
        if not isinstance(url, str):
            return ""
        
        sanitized = self.sanitize_string(url, max_length=2048, allow_html=False)
        
        # Parse URL to validate structure
        try:
            parsed = urlparse(sanitized)
            
            # Only allow http/https protocols
            if parsed.scheme not in ['http', 'https']:
                return ""
            
            # Ensure domain exists
            if not parsed.netloc:
                return ""
            
            return sanitized
        except Exception:
            return ""

    def sanitize_json(self, data: Union[Dict, List, Any], max_depth: int = 10) -> Any:
        """
        Recursively sanitize JSON data structure
        
        Args:
            data: JSON data to sanitize
            max_depth: Maximum nesting depth to prevent DoS
            
        Returns:
            Sanitized data structure
        """
        if max_depth <= 0:
            return None
        
        if isinstance(data, dict):
            sanitized = {}
            for key, value in data.items():
                # Sanitize keys
                clean_key = self.sanitize_string(str(key), max_length=100)
                if clean_key:
                    sanitized[clean_key] = self.sanitize_json(value, max_depth - 1)
            return sanitized
        
        elif isinstance(data, list):
            # Limit array size to prevent DoS
            if len(data) > 1000:
                data = data[:1000]
            return [self.sanitize_json(item, max_depth - 1) for item in data]
        
        elif isinstance(data, str):
            return self.sanitize_string(data, max_length=10000)
        
        elif isinstance(data, (int, float, bool)) or data is None:
            return data
        
        else:
            # Convert unknown types to string and sanitize
            return self.sanitize_string(str(data), max_length=1000)

    def sanitize_filename(self, filename: str) -> str:
        """
        Sanitize filename for safe storage
        
        Args:
            filename: Filename to sanitize
            
        Returns:
            Sanitized filename
        """
        if not isinstance(filename, str):
            return ""
        
        # Remove path separators and control characters
        sanitized = re.sub(r'[/\\:*?"<>|]', '', filename.strip())
        
        # Remove leading dots to prevent hidden files
        sanitized = re.sub(r'^\.+', '', sanitized)
        
        # Limit length
        if len(sanitized) > 255:
            name, ext = sanitized.rsplit('.', 1) if '.' in sanitized else (sanitized, '')
            max_name_len = 255 - len(ext) - 1 if ext else 255
            sanitized = name[:max_name_len] + ('.' + ext if ext else '')
        
        return sanitized or "unnamed"

    def sanitize_search_query(self, query: str) -> str:
        """
        Sanitize search query to prevent injection attacks
        
        Args:
            query: Search query to sanitize
            
        Returns:
            Sanitized search query
        """
        if not isinstance(query, str):
            return ""
        
        # Basic sanitization
        sanitized = self.sanitize_string(query, max_length=200, allow_html=False)
        
        # Remove SQL-like operators that could be dangerous
        dangerous_patterns = [
            r'\bUNION\b', r'\bSELECT\b', r'\bINSERT\b', r'\bUPDATE\b',
            r'\bDELETE\b', r'\bDROP\b', r'\bCREATE\b', r'\bALTER\b',
            r'--', r'/\*', r'\*/', r';'
        ]
        
        for pattern in dangerous_patterns:
            sanitized = re.sub(pattern, '', sanitized, flags=re.IGNORECASE)
        
        return sanitized.strip()

    def _remove_control_characters(self, text: str) -> str:
        """
        Remove control characters from text
        
        Args:
            text: Input text
            
        Returns:
            Text with control characters removed
        """
        # Remove null bytes and other control characters except tab, newline, carriage return
        return re.sub(r'[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]', '', text)

    def validate_and_sanitize_pagination(self, page: int, size: int, 
                                       max_size: int = 100) -> tuple[int, int]:
        """
        Validate and sanitize pagination parameters
        
        Args:
            page: Page number
            size: Page size
            max_size: Maximum allowed page size
            
        Returns:
            Tuple of (sanitized_page, sanitized_size)
        """
        # Ensure page is positive
        clean_page = max(1, int(page) if isinstance(page, (int, str)) and str(page).isdigit() else 1)
        
        # Ensure size is within reasonable bounds
        clean_size = max(1, min(max_size, int(size) if isinstance(size, (int, str)) and str(size).isdigit() else 10))
        
        return clean_page, clean_size


# Global instance
input_sanitizer = InputSanitizer()