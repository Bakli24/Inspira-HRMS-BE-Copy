import pytest
from tests.templates.test_service_template import TestServiceTemplate
from src.services.encryption_service import EncryptionService
from uuid import uuid4

class TestEncryptionService(TestServiceTemplate):
    
    @pytest.fixture
    def service(self, mock_db):
        # Note: EncryptionService might not inherit from BaseService
        # as it's a utility service, but we'll test it anyway
        return EncryptionService()
    
    def test_encrypt_data_success(self, service):
        # Arrange
        sensitive_data = "sensitive-information@company.com"
        
        # Act
        encrypted_data = service.encrypt_data(sensitive_data)
        
        # Assert
        assert encrypted_data is not None
        assert encrypted_data != sensitive_data
        assert len(encrypted_data) > 0

    def test_decrypt_data_success(self, service):
        # Arrange
        original_data = "sensitive-information@company.com"
        encrypted_data = service.encrypt_data(original_data)
        
        # Act
        decrypted_data = service.decrypt_data(encrypted_data)
        
        # Assert
        assert decrypted_data == original_data

    def test_encrypt_decrypt_round_trip(self, service):
        # Test that encryption and decryption work together
        test_data = [
            "email@domain.com",
            "1234567890",
            "Personal Information",
            "Special chars: !@#$%^&*()",
            "Unicode: 你好世界"
        ]
        
        for original in test_data:
            encrypted = service.encrypt_data(original)
            decrypted = service.decrypt_data(encrypted)
            assert decrypted == original

    def test_encrypt_empty_string(self, service):
        # Test edge case: empty string
        empty_string = ""
        
        encrypted = service.encrypt_data(empty_string)
        decrypted = service.decrypt_data(encrypted)
        
        assert decrypted == empty_string

    def test_encrypt_none_value(self, service):
        # Test edge case: None value
        with pytest.raises(ValueError, match="Cannot encrypt None value"):
            service.encrypt_data(None)

    def test_hash_data_success(self, service):
        # Test data hashing functionality
        data = "password123"
        
        hashed_data = service.hash_data(data)
        
        assert hashed_data is not None
        assert hashed_data != data
        assert len(hashed_data) > 0

    def test_verify_hash_success(self, service):
        # Test hash verification
        original_data = "password123"
        hashed_data = service.hash_data(original_data)
        
        is_valid = service.verify_hash(original_data, hashed_data)
        
        assert is_valid is True

    def test_verify_hash_failure(self, service):
        # Test hash verification with wrong data
        original_data = "password123"
        wrong_data = "wrongpassword"
        hashed_data = service.hash_data(original_data)
        
        is_valid = service.verify_hash(wrong_data, hashed_data)
        
        assert is_valid is False

    def test_generate_encryption_key(self, service):
        # Test encryption key generation
        key = service.generate_encryption_key()
        
        assert key is not None
        assert len(key) > 0
        assert isinstance(key, (str, bytes))

    def test_encrypt_with_custom_key(self, service):
        # Test encryption with custom key
        data = "test data"
        custom_key = service.generate_encryption_key()
        
        encrypted = service.encrypt_data_with_key(data, custom_key)
        decrypted = service.decrypt_data_with_key(encrypted, custom_key)
        
        assert decrypted == data

    def test_encrypt_pii_data(self, service):
        # Test PII-specific encryption
        pii_data = {
            "ssn": "123-45-6789",
            "email": "user@company.com",
            "phone": "555-1234"
        }
        
        encrypted_pii = service.encrypt_pii_data(pii_data)
        
        assert encrypted_pii is not None
        assert "ssn" in encrypted_pii
        assert encrypted_pii["ssn"] != pii_data["ssn"]

    def test_decrypt_pii_data(self, service):
        # Test PII-specific decryption
        pii_data = {
            "ssn": "123-45-6789",
            "email": "user@company.com",
            "phone": "555-1234"
        }
        
        encrypted_pii = service.encrypt_pii_data(pii_data)
        decrypted_pii = service.decrypt_pii_data(encrypted_pii)
        
        assert decrypted_pii == pii_data

    def test_mask_sensitive_data(self, service):
        # Test data masking functionality
        sensitive_data = "1234567890"
        
        masked_data = service.mask_sensitive_data(sensitive_data, mask_char="*", visible_chars=4)
        
        assert masked_data == "******7890"
        assert len(masked_data) == len(sensitive_data)