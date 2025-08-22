"""
Comprehensive security tests for HRMS application.
Tests encryption, PII masking, data retention, and security validation.
"""

import pytest
import asyncio
import tempfile
import os
from pathlib import Path
from datetime import datetime, timedelta, date
from unittest.mock import patch, MagicMock

# Test imports
from src.services.encryption_service import EncryptionService, EncryptedType
from src.utils.pii_masker import PIIMasker, get_pii_masker
from src.services.data_retention_service import DataRetentionService
from src.utils.security_validator import SecurityValidator
from src.models.employee import Employee
from src.core.enums import EmployeeStatusEnum


class TestEncryptionService:
    """Test encryption service functionality"""
    
    @pytest.fixture
    def encryption_service(self):
        """Create encryption service for testing"""
        return EncryptionService()
    
    def test_encrypt_decrypt_basic(self, encryption_service):
        """Test basic encryption and decryption"""
        test_data = "sensitive_information_12345"
        
        encrypted = encryption_service.encrypt(test_data)
        assert encrypted is not None
        assert encrypted != test_data
        
        decrypted = encryption_service.decrypt(encrypted)
        assert decrypted == test_data
    
    def test_encrypt_none_values(self, encryption_service):
        """Test encryption of None/empty values"""
        assert encryption_service.encrypt(None) is None
        assert encryption_service.encrypt("") is None
        assert encryption_service.decrypt(None) is None
        assert encryption_service.decrypt("") is None
    
    def test_encrypt_decrypt_pii_data(self, encryption_service):
        """Test encryption of various PII data types"""
        pii_data = {
            'ssn': '123-45-6789',
            'phone': '+1-555-123-4567',
            'email': 'john.doe@example.com',
            'address': '123 Main St, Anytown, NY 12345',
            'bank_account': '1234567890123456'
        }
        
        encrypted_data = {}
        for key, value in pii_data.items():
            encrypted = encryption_service.encrypt(value)
            assert encrypted != value
            encrypted_data[key] = encrypted
        
        # Verify decryption
        for key, original_value in pii_data.items():
            decrypted = encryption_service.decrypt(encrypted_data[key])
            assert decrypted == original_value
    
    def test_encrypted_type_sqlalchemy(self):
        """Test SQLAlchemy EncryptedType"""
        encrypted_type = EncryptedType(length=255)
        
        # Test bind parameter (encryption)
        original_value = "sensitive_data"
        encrypted_value = encrypted_type.process_bind_param(original_value, None)
        assert encrypted_value != original_value
        assert encrypted_value is not None
        
        # Test result value (decryption)
        decrypted_value = encrypted_type.process_result_value(encrypted_value, None)
        assert decrypted_value == original_value
    
    def test_encryption_performance(self, encryption_service):
        """Test encryption performance with larger datasets"""
        import time
        
        # Test with various data sizes
        test_sizes = [100, 1000, 10000]
        
        for size in test_sizes:
            data = "x" * size
            
            start_time = time.time()
            encrypted = encryption_service.encrypt(data)
            encrypt_time = time.time() - start_time
            
            start_time = time.time()
            decrypted = encryption_service.decrypt(encrypted)
            decrypt_time = time.time() - start_time
            
            assert decrypted == data
            assert encrypt_time < 0.1  # Should be fast
            assert decrypt_time < 0.1


class TestPIIMasking:
    """Test PII masking functionality"""
    
    @pytest.fixture
    def pii_masker(self):
        """Create PII masker for testing"""
        return PIIMasker()
    
    def test_email_masking(self, pii_masker):
        """Test email address masking"""
        test_cases = [
            ("john.doe@example.com", "j******e@example.com"),
            ("a@b.com", "*@b.com"),
            ("admin@company.org", "a***n@company.org")
        ]
        
        for original, expected_pattern in test_cases:
            masked = pii_masker.mask_string(original)
            assert "@" in masked
            assert original != masked
            assert "example.com" in masked or "b.com" in masked or "company.org" in masked
    
    def test_phone_masking(self, pii_masker):
        """Test phone number masking"""
        test_cases = [
            "+1-555-123-4567",
            "(555) 123-4567",
            "555.123.4567",
            "15551234567"
        ]
        
        for phone in test_cases:
            masked = pii_masker.mask_string(phone)
            assert masked != phone
            assert "***" in masked
            # Should preserve last 4 digits
            assert phone[-4:] in masked
    
    def test_ssn_masking(self, pii_masker):
        """Test SSN masking"""
        test_cases = [
            "123-45-6789",
            "123456789"
        ]
        
        for ssn in test_cases:
            masked = pii_masker.mask_string(ssn)
            assert masked != ssn
            assert "***" in masked
            assert ssn[-4:] in masked
    
    def test_dict_masking(self, pii_masker):
        """Test dictionary PII masking"""
        test_data = {
            "name": "John Doe",
            "email": "john.doe@example.com",
            "phone": "555-123-4567",
            "password": "secret123",
            "ssn": "123-45-6789",
            "safe_field": "public_data"
        }
        
        masked = pii_masker.mask_dict(test_data)
        
        # PII fields should be redacted
        assert masked["email"] == "***REDACTED***"
        assert masked["phone"] == "***REDACTED***"
        assert masked["password"] == "***REDACTED***"
        assert masked["ssn"] == "***REDACTED***"
        
        # Safe fields should remain
        assert masked["safe_field"] == "public_data"
    
    def test_nested_dict_masking(self, pii_masker):
        """Test nested dictionary masking"""
        test_data = {
            "user": {
                "profile": {
                    "email": "user@example.com",
                    "phone": "555-123-4567"
                },
                "settings": {
                    "theme": "dark",
                    "password": "secret"
                }
            },
            "metadata": {
                "created": "2023-01-01",
                "safe_data": "public"
            }
        }
        
        masked = pii_masker.mask_dict(test_data)
        
        assert masked["user"]["profile"]["email"] == "***REDACTED***"
        assert masked["user"]["profile"]["phone"] == "***REDACTED***"
        assert masked["user"]["settings"]["password"] == "***REDACTED***"
        assert masked["user"]["settings"]["theme"] == "dark"
        assert masked["metadata"]["safe_data"] == "public"
    
    def test_log_message_masking(self, pii_masker):
        """Test log message masking"""
        log_messages = [
            "User john.doe@example.com logged in",
            "Failed login attempt for phone: 555-123-4567",
            '{"email": "user@test.com", "action": "login"}',
            "Processing SSN: 123-45-6789 for user verification"
        ]
        
        for message in log_messages:
            masked = pii_masker.mask_log_message(message)
            assert message != masked
            # Should not contain original PII
            assert "john.doe@example.com" not in masked
            assert "555-123-4567" not in masked
            assert "user@test.com" not in masked
            assert "123-45-6789" not in masked
    
    def test_is_safe_for_logging(self, pii_masker):
        """Test safety check for logging"""
        safe_data = [
            "User logged in successfully",
            "System startup completed",
            {"status": "ok", "count": 42}
        ]
        
        unsafe_data = [
            "john.doe@example.com",
            {"email": "user@test.com"},
            "SSN: 123-45-6789"
        ]
        
        for data in safe_data:
            assert pii_masker.is_safe_for_logging(data)
        
        for data in unsafe_data:
            assert not pii_masker.is_safe_for_logging(data)


class TestDataRetentionService:
    """Test data retention service"""
    
    @pytest.fixture
    def retention_service(self):
        """Create data retention service for testing"""
        return DataRetentionService()
    
    @pytest.fixture
    def mock_session(self):
        """Create mock database session"""
        session = MagicMock()
        session.commit = MagicMock()
        session.rollback = MagicMock()
        session.get = MagicMock()
        session.execute = MagicMock()
        session.scalar = MagicMock()
        return session
    
    def test_retention_policies(self, retention_service):
        """Test retention policy definitions"""
        policies = retention_service.RETENTION_POLICIES
        
        assert 'terminated_employee_pii' in policies
        assert 'terminated_employee_core' in policies
        assert policies['terminated_employee_pii'] == 90
        assert policies['terminated_employee_core'] == 2555
    
    def test_anonymizable_vs_required_fields(self, retention_service):
        """Test field categorization for anonymization"""
        anonymizable = retention_service.ANONYMIZABLE_FIELDS
        required = retention_service.LEGALLY_REQUIRED_FIELDS
        
        # Should have no overlap
        overlap = anonymizable.intersection(required)
        assert len(overlap) == 0, f"Fields in both anonymizable and required: {overlap}"
        
        # Should include expected PII fields in anonymizable
        expected_pii = {'first_name', 'last_name', 'personal_email', 'phone', 'ssn'}
        assert expected_pii.issubset(anonymizable)
        
        # Should include expected business fields in required
        expected_required = {'employee_id', 'email', 'date_joined', 'status'}
        assert expected_required.issubset(required)
    
    @pytest.mark.asyncio
    async def test_anonymize_employee_pii(self, retention_service, mock_session):
        """Test employee PII anonymization"""
        # Create mock employee
        mock_employee = MagicMock()
        mock_employee.id = "test-id"
        mock_employee.is_anonymized = False
        mock_employee.has_legal_hold = False
        mock_employee.first_name = "John"
        mock_employee.last_name = "Doe"
        mock_employee.personal_email = "john@personal.com"
        mock_employee.phone = "555-123-4567"
        
        mock_session.get.return_value = mock_employee
        
        result = await retention_service.anonymize_employee_pii(
            mock_session, "test-id", "Test anonymization"
        )
        
        assert result is True
        assert mock_employee.is_anonymized is True
        assert mock_employee.first_name == "Anonymous"
        assert mock_employee.last_name == "User"
        assert mock_employee.personal_email is None
        assert mock_employee.phone is None
        mock_session.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_anonymize_employee_with_legal_hold(self, retention_service, mock_session):
        """Test that employees under legal hold cannot be anonymized"""
        mock_employee = MagicMock()
        mock_employee.id = "test-id"
        mock_employee.has_legal_hold = True
        
        mock_session.get.return_value = mock_employee
        
        result = await retention_service.anonymize_employee_pii(
            mock_session, "test-id", "Test anonymization"
        )
        
        assert result is False
        mock_session.commit.assert_not_called()
    
    @pytest.mark.asyncio
    async def test_gdpr_deletion_request(self, retention_service, mock_session):
        """Test GDPR deletion request handling"""
        mock_employee = MagicMock()
        mock_employee.id = "test-id"
        mock_employee.status = EmployeeStatusEnum.TERMINATED
        mock_employee.has_legal_hold = False
        mock_employee.is_anonymized = False
        
        mock_session.get.return_value = mock_employee
        
        # Mock the anonymize method to return success
        with patch.object(retention_service, 'anonymize_employee_pii', return_value=True):
            result = await retention_service.handle_gdpr_deletion_request(
                mock_session, "test-id", "admin", "User requested deletion"
            )
        
        assert result['success'] is True
        assert result['employee_id'] == "test-id"
        assert result['requestor'] == "admin"


class TestSecurityValidator:
    """Test security validation functionality"""
    
    @pytest.fixture
    def security_validator(self):
        """Create security validator for testing"""
        return SecurityValidator()
    
    def test_password_validation_strong(self, security_validator):
        """Test strong password validation"""
        strong_passwords = [
            "StrongP@ssw0rd123!",
            "C0mplex&Secure$Pass9",
            "MyVeryLong&ComplexP@ssw0rd2024!"
        ]
        
        for password in strong_passwords:
            result = security_validator.validate_password_policy(password)
            assert result['is_valid'] is True
            assert result['strength_score'] >= 6
            assert result['checks']['length'] is True
            assert result['checks']['uppercase'] is True
            assert result['checks']['lowercase'] is True
            assert result['checks']['digits'] is True
            assert result['checks']['special_chars'] is True
    
    def test_password_validation_weak(self, security_validator):
        """Test weak password validation"""
        weak_passwords = [
            "password",
            "123456",
            "abc123",
            "Password1",  # Missing special chars
            "password!"   # Too short, common pattern
        ]
        
        for password in weak_passwords:
            result = security_validator.validate_password_policy(password)
            assert result['is_valid'] is False
            assert result['strength_score'] < 6
            assert len(result['recommendations']) > 0
    
    def test_generate_secure_password(self, security_validator):
        """Test secure password generation"""
        password = security_validator.generate_secure_password(16)
        
        assert len(password) == 16
        
        # Validate the generated password meets our policy
        validation = security_validator.validate_password_policy(password)
        assert validation['is_valid'] is True
        assert validation['strength_score'] >= 6
    
    def test_scan_file_for_secrets(self, security_validator):
        """Test file scanning for secrets"""
        # Create temporary file with secrets
        with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
            f.write("""
# This file contains security issues for testing
DATABASE_URL = "postgresql://user:password123@localhost/db"
SECRET_KEY = "super-secret-key-12345"
API_KEY = "sk-1234567890abcdef1234567890abcdef"
password = "hardcoded_password"

def safe_function():
    return "This is safe"
            """)
            temp_file = Path(f.name)
        
        try:
            result = security_validator.scan_file_for_secrets(temp_file)
            
            assert result['is_safe'] is False
            assert len(result['issues']) > 0
            
            # Should detect various issue types
            issue_categories = {issue['category'] for issue in result['issues']}
            assert 'connection_string' in issue_categories
            assert 'hardcoded_password' in issue_categories
            
        finally:
            temp_file.unlink()  # Clean up
    
    def test_encryption_validation(self, security_validator):
        """Test encryption setup validation"""
        result = security_validator.validate_encryption_setup()
        
        # Should have basic structure
        assert 'encryption_available' in result
        assert 'test_encryption' in result
        assert 'key_management' in result
        assert 'recommendations' in result
        
        # Encryption should be available in test environment
        assert result['encryption_available'] is True


class TestIntegrationSecurity:
    """Integration tests for security features"""
    
    def test_end_to_end_pii_protection(self):
        """Test end-to-end PII protection workflow"""
        # 1. Encrypt sensitive data
        encryption_service = EncryptionService()
        pii_data = "john.doe@personal.com"
        encrypted_data = encryption_service.encrypt(pii_data)
        
        # 2. Mask for logging
        pii_masker = get_pii_masker()
        log_data = {"email": pii_data, "action": "login"}
        masked_log = pii_masker.mask_dict(log_data)
        
        # 3. Validate security
        security_validator = SecurityValidator()
        password_validation = security_validator.validate_password_policy("TempP@ssw0rd123!")
        
        # Assertions
        assert encrypted_data != pii_data
        assert masked_log["email"] == "***REDACTED***"
        assert password_validation['is_valid'] is True
        
        # Verify decryption works
        decrypted = encryption_service.decrypt(encrypted_data)
        assert decrypted == pii_data
    
    def test_security_compliance_check(self):
        """Test overall security compliance"""
        # Check encryption
        validator = SecurityValidator()
        encryption_check = validator.validate_encryption_setup()
        
        # Check PII masking
        masker = get_pii_masker()
        test_pii = "sensitive.data@company.com"
        masked = masker.mask_string(test_pii)
        
        # Check password policy
        password_check = validator.validate_password_policy("SecureP@ss123!")
        
        # All security components should be working
        assert encryption_check['encryption_available'] is True
        assert masked != test_pii
        assert password_check['is_valid'] is True
    
    @pytest.mark.asyncio
    async def test_data_lifecycle_security(self):
        """Test data lifecycle with security controls"""
        # This would test the full lifecycle:
        # 1. Data creation with encryption
        # 2. Access logging with PII masking
        # 3. Data retention and anonymization
        # 4. Secure deletion
        
        retention_service = DataRetentionService()
        
        # Test retention policy application (dry run)
        mock_session = MagicMock()
        mock_session.execute.return_value.scalars.return_value.all.return_value = []
        
        result = await retention_service.apply_retention_policy(mock_session, dry_run=True)
        
        assert 'pii_anonymized' in result
        assert 'dry_run' in result
        assert result['dry_run'] is True


# Performance and stress tests
class TestSecurityPerformance:
    """Test security feature performance"""
    
    def test_encryption_performance(self):
        """Test encryption performance with large datasets"""
        encryption_service = EncryptionService()
        
        # Test with various data sizes
        test_sizes = [1000, 10000, 100000]
        
        for size in test_sizes:
            data = "x" * size
            
            import time
            start = time.time()
            encrypted = encryption_service.encrypt(data)
            encrypt_time = time.time() - start
            
            start = time.time()
            decrypted = encryption_service.decrypt(encrypted)
            decrypt_time = time.time() - start
            
            assert decrypted == data
            # Performance should be reasonable
            assert encrypt_time < 1.0  # 1 second max
            assert decrypt_time < 1.0  # 1 second max
    
    def test_pii_masking_performance(self):
        """Test PII masking performance"""
        masker = get_pii_masker()
        
        # Large dictionary with mixed PII and safe data
        large_dict = {}
        for i in range(1000):
            large_dict[f"email_{i}"] = f"user{i}@example.com"
            large_dict[f"safe_field_{i}"] = f"safe_data_{i}"
            large_dict[f"phone_{i}"] = f"555-{i:03d}-{i:04d}"
        
        import time
        start = time.time()
        masked = masker.mask_dict(large_dict)
        mask_time = time.time() - start
        
        assert mask_time < 5.0  # Should complete in reasonable time
        assert len(masked) == len(large_dict)
        
        # Verify masking worked
        for key, value in masked.items():
            if "email" in key or "phone" in key:
                assert value == "***REDACTED***"
            else:
                assert "safe_data" in value


if __name__ == "__main__":
    # Run tests
    pytest.main([__file__, "-v"])