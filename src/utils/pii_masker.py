"""
PII (Personally Identifiable Information) masking utilities.
Provides comprehensive masking for logs, API responses, and debug output.
"""

import json
import logging
import re
from datetime import date, datetime
from typing import Any, Dict, List, Set, Union

logger = logging.getLogger(__name__)


class PIIMasker:
    """Comprehensive PII masking service for protecting sensitive data in logs and outputs"""

    def __init__(self):
        # Regex patterns for different types of PII
        self.patterns = {
            "email": (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", self._mask_email),
            "phone": (r"(\+?[\d\s\-\(\)]{10,}|\b\d{3}[-.]?\d{3}[-.]?\d{4}\b)", self._mask_phone),
            "ssn": (r"\b\d{3}-?\d{2}-?\d{4}\b", self._mask_ssn),
            "credit_card": (
                r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b",
                self._mask_credit_card,
            ),
            "date_of_birth": (
                r"\b\d{4}-\d{2}-\d{2}\b|\b\d{2}/\d{2}/\d{4}\b|\b\d{2}-\d{2}-\d{4}\b",
                self._mask_date_of_birth,
            ),
            "passport": (r"\b[A-Z]{1,2}\d{6,9}\b", self._mask_passport),
            "national_id": (r"\b\d{10,15}\b", self._mask_national_id),
            "bank_account": (r"\b\d{8,17}\b", self._mask_bank_account),
            "ip_address": (r"\b(?:\d{1,3}\.){3}\d{1,3}\b", self._mask_ip_address),
        }

        # Field names that contain PII (case-insensitive matching)
        self.pii_field_patterns = {
            # Password fields
            "password",
            "passwd",
            "pwd",
            "secret",
            "token",
            "key",
            "password_hash",
            "password_reset_token",
            "auth_token",
            "access_token",
            "refresh_token",
            "api_key",
            "private_key",
            # Personal identifiers
            "ssn",
            "social_security_number",
            "social_security",
            "national_id",
            "passport_number",
            "passport",
            "driver_license",
            "license_number",
            "id_number",
            "government_id",
            # Personal information
            "date_of_birth",
            "dob",
            "birth_date",
            "birthdate",
            "personal_email",
            "home_email",
            "private_email",
            "phone",
            "mobile",
            "cell_phone",
            "telephone",
            "phone_number",
            "home_phone",
            "work_phone",
            "personal_phone",
            # Contact information
            "emergency_contact_name",
            "emergency_contact_phone",
            "emergency_contact_relation",
            "next_of_kin",
            # Financial information
            "bank_account_number",
            "account_number",
            "routing_number",
            "bank_routing_number",
            "credit_card",
            "card_number",
            "bank_name",
            "financial_info",
            # Address information
            "home_address",
            "personal_address",
            "address_line1",
            "address_line2",
            "home_address_line1",
            "home_address_line2",
            "street_address",
            "home_city",
            "home_state",
            "home_postal_code",
            "zip_code",
            "postal_code",
            "home_country",
            # Other sensitive data
            "medical_info",
            "health_data",
            "biometric",
            "fingerprint",
            "salary",
            "wage",
            "compensation",
            "tax_id",
            "ein",
        }

        # Compiled regex patterns for performance
        self._compiled_patterns = {
            name: re.compile(pattern, re.IGNORECASE) for name, (pattern, _) in self.patterns.items()
        }

    def _mask_email(self, match: re.Match) -> str:
        """Mask email address preserving domain"""
        email = match.group()
        if "@" not in email:
            return "***@***.***"

        local, domain = email.split("@", 1)
        if len(local) <= 2:
            masked_local = "*" * len(local)
        else:
            masked_local = local[0] + "*" * (len(local) - 2) + local[-1]

        return f"{masked_local}@{domain}"

    def _mask_phone(self, match: re.Match) -> str:
        """Mask phone number showing only last 4 digits"""
        phone = match.group()
        # Extract digits only
        digits = re.sub(r"\D", "", phone)
        if len(digits) >= 10:
            return f"***-***-{digits[-4:]}"
        return "***-****"

    def _mask_ssn(self, match: re.Match) -> str:
        """Mask SSN showing only last 4 digits"""
        ssn = match.group()
        digits = re.sub(r"\D", "", ssn)
        if len(digits) >= 9:
            return f"***-**-{digits[-4:]}"
        return "***-**-****"

    def _mask_credit_card(self, match: re.Match) -> str:
        """Mask credit card showing only last 4 digits"""
        card = match.group()
        digits = re.sub(r"\D", "", card)
        if len(digits) >= 16:
            return f"****-****-****-{digits[-4:]}"
        return "****-****-****-****"

    def _mask_date_of_birth(self, match: re.Match) -> str:
        """Mask date of birth keeping only year for age verification"""
        dob = match.group()
        # Try to extract year
        year_match = re.search(r"\b(19|20)\d{2}\b", dob)
        if year_match:
            year = year_match.group()
            return f"{year}-XX-XX"
        return "XXXX-XX-XX"

    def _mask_passport(self, match: re.Match) -> str:
        """Mask passport number"""
        return "***PASSPORT***"

    def _mask_national_id(self, match: re.Match) -> str:
        """Mask national ID number"""
        return "***ID***"

    def _mask_bank_account(self, match: re.Match) -> str:
        """Mask bank account number"""
        account = match.group()
        if len(account) >= 8:
            return f"****{account[-4:]}"
        return "****XXXX"

    def _mask_ip_address(self, match: re.Match) -> str:
        """Mask IP address for privacy"""
        return "XXX.XXX.XXX.XXX"

    def _is_pii_field(self, field_name: str) -> bool:
        """Check if field name indicates PII content"""
        field_lower = field_name.lower()
        return any(pii_pattern in field_lower for pii_pattern in self.pii_field_patterns)

    def mask_string(self, text: str) -> str:
        """Mask PII patterns in a string"""
        if not isinstance(text, str) or not text:
            return text

        masked = text
        for pattern_name, pattern_regex in self._compiled_patterns.items():
            _, mask_func = self.patterns[pattern_name]
            masked = pattern_regex.sub(mask_func, masked)

        return masked

    def mask_dict(self, data: Dict[str, Any], max_depth: int = 10) -> Dict[str, Any]:
        """Recursively mask PII in dictionary structures"""
        if max_depth <= 0 or not isinstance(data, dict):
            return data

        masked = {}
        for key, value in data.items():
            # Check if key indicates PII
            if self._is_pii_field(key):
                if value is not None:
                    masked[key] = "***REDACTED***"
                else:
                    masked[key] = value
            elif isinstance(value, dict):
                masked[key] = self.mask_dict(value, max_depth - 1)
            elif isinstance(value, list):
                masked[key] = self.mask_list(value, max_depth - 1)
            elif isinstance(value, str):
                masked[key] = self.mask_string(value)
            else:
                masked[key] = value

        return masked

    def mask_list(self, data: List[Any], max_depth: int = 10) -> List[Any]:
        """Mask PII in list structures"""
        if max_depth <= 0 or not isinstance(data, list):
            return data

        masked = []
        for item in data:
            if isinstance(item, dict):
                masked.append(self.mask_dict(item, max_depth - 1))
            elif isinstance(item, list):
                masked.append(self.mask_list(item, max_depth - 1))
            elif isinstance(item, str):
                masked.append(self.mask_string(item))
            else:
                masked.append(item)

        return masked

    def mask_log_message(self, message: str) -> str:
        """Mask PII in log messages with JSON detection"""
        if not isinstance(message, str) or not message:
            return message

        # Try to parse as JSON first
        try:
            data = json.loads(message)
            masked_data = self.mask_dict(data) if isinstance(data, dict) else self.mask_list(data)
            return json.dumps(masked_data, default=str, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            # Fall back to string pattern masking
            return self.mask_string(message)

    def mask_query_params(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Mask PII in query parameters"""
        return self.mask_dict(params)

    def mask_form_data(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """Mask PII in form data"""
        return self.mask_dict(form_data)

    def mask_headers(self, headers: Dict[str, str]) -> Dict[str, str]:
        """Mask sensitive headers (authorization, etc.)"""
        masked = {}
        sensitive_headers = {"authorization", "cookie", "x-api-key", "x-auth-token"}

        for key, value in headers.items():
            if key.lower() in sensitive_headers:
                masked[key] = "***MASKED***"
            else:
                masked[key] = value

        return masked

    def is_safe_for_logging(self, data: Any) -> bool:
        """Check if data is safe for logging (contains no obvious PII)"""
        if isinstance(data, str):
            # Quick check for obvious PII patterns
            for pattern_regex in self._compiled_patterns.values():
                if pattern_regex.search(data):
                    return False
            return True
        elif isinstance(data, dict):
            # Check for PII field names
            for key in data.keys():
                if self._is_pii_field(key):
                    return False
            return True

        return True


# Global PII masker instance
_pii_masker = None


def get_pii_masker() -> PIIMasker:
    """Get global PII masker instance"""
    global _pii_masker
    if _pii_masker is None:
        _pii_masker = PIIMasker()
    return _pii_masker


# Convenience functions
def mask_pii_in_string(text: str) -> str:
    """Convenience function to mask PII in string"""
    return get_pii_masker().mask_string(text)


def mask_pii_in_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function to mask PII in dictionary"""
    return get_pii_masker().mask_dict(data)


def mask_pii_in_log(message: str) -> str:
    """Convenience function to mask PII in log message"""
    return get_pii_masker().mask_log_message(message)


def is_safe_for_logging(data: Any) -> bool:
    """Convenience function to check if data is safe for logging"""
    return get_pii_masker().is_safe_for_logging(data)


# Legacy alias for backwards compatibility
pii_masker = get_pii_masker()
