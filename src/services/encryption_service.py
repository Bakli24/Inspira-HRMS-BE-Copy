"""
Field-level encryption service for protecting sensitive PII data.
Implements AES encryption with Fernet for secure data storage.
"""

import os
import base64
from typing import Optional
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from sqlalchemy.types import TypeDecorator, String
import logging
from src.utils.validators import CommonValidators as validate

logger = logging.getLogger(__name__)


class EncryptionService:
    """Service for encrypting and decrypting sensitive data"""
    
    def __init__(self):
        self.key = self._get_or_create_key()
        self.cipher = Fernet(self.key)
    
    def _get_or_create_key(self) -> bytes:
        """Get encryption key from secure storage or create new one"""
        # Try to get from environment variable first (production)
        env_key = os.environ.get('ENCRYPTION_KEY')
        if env_key:
            try:
                return base64.b64decode(env_key.encode())
            except Exception as e:
                logger.error(f"Failed to decode encryption key from environment: {e}")
                raise ValueError("Invalid encryption key in environment")
        
        # Fallback to file-based key for development
        key_file = os.environ.get('ENCRYPTION_KEY_FILE', '.keys/master.key')
        
        if os.path.exists(key_file):
            try:
                with open(key_file, 'rb') as f:
                    return f.read()
            except Exception as e:
                logger.error(f"Failed to read encryption key from file: {e}")
                raise
        else:
            # Generate new key for first-time setup
            logger.warning("No encryption key found. Generating new key.")
            return self._generate_and_save_key(key_file)
    
    def _generate_and_save_key(self, key_file: str) -> bytes:
        """Generate and save new encryption key"""
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(key_file), exist_ok=True)
        
        # Generate key
        key = Fernet.generate_key()
        
        # Save key with restricted permissions
        with open(key_file, 'wb') as f:
            f.write(key)
        
        # Set file permissions (read-only for owner)
        os.chmod(key_file, 0o600)
        
        logger.info(f"Generated new encryption key and saved to {key_file}")
        logger.warning("IMPORTANT: Back up this key securely. Data cannot be recovered without it.")
        
        return key
    
    def encrypt(self, plaintext: str) -> Optional[str]:
        """Encrypt a string value"""
        # Validate inputs
        if plaintext is not None:
            validate.validate_string_length(plaintext, max_length=10000, field_name="Plaintext")
        if not plaintext:
            return None
        
        try:
            encrypted_bytes = self.cipher.encrypt(plaintext.encode('utf-8'))
            return base64.b64encode(encrypted_bytes).decode('utf-8')
        except Exception as e:
            logger.error(f"Encryption failed: {e}")
            raise
    
    def decrypt(self, ciphertext: str) -> Optional[str]:
        """Decrypt a string value"""
        # Validate inputs
        if ciphertext is not None:
            validate.validate_string_length(ciphertext, max_length=20000, field_name="Ciphertext")
        if not ciphertext:
            return None
        
        try:
            encrypted_bytes = base64.b64decode(ciphertext.encode('utf-8'))
            decrypted_bytes = self.cipher.decrypt(encrypted_bytes)
            return decrypted_bytes.decode('utf-8')
        except Exception as e:
            logger.error(f"Decryption failed: {e}")
            # Return None rather than raising to handle corrupted data gracefully
            return None


# Global encryption service instance
_encryption_service = None

def get_encryption_service() -> EncryptionService:
    """Get global encryption service instance"""
    global _encryption_service
    if _encryption_service is None:
        _encryption_service = EncryptionService()
    return _encryption_service


class EncryptedType(TypeDecorator):
    """SQLAlchemy custom type for encrypted string fields"""
    
    impl = String
    cache_ok = True
    
    def __init__(self, length=None, **kwargs):
        """Initialize with optional length"""
        # Validate inputs
        if length is not None:
            validate.validate_positive_number(length, "Length")
        # Encrypted data is base64 encoded, so we need more space
        # Base64 encoding increases size by ~33%, plus encryption overhead
        if length:
            # Account for base64 encoding + encryption overhead
            length = int(length * 1.5) + 100
        
        super().__init__(length, **kwargs)
        self.encryption_service = get_encryption_service()
    
    def process_bind_param(self, value, dialect):
        """Encrypt value before storing in database"""
        if value is not None:
            return self.encryption_service.encrypt(value)
        return value
    
    def process_result_value(self, value, dialect):
        """Decrypt value when reading from database"""
        if value is not None:
            return self.encryption_service.decrypt(value)
        return value


class MaskedString(str):
    """String subclass that masks itself in string representation"""
    
    def __repr__(self):
        return "'***MASKED***'"
    
    def __str__(self):
        return "***MASKED***"


def create_encrypted_field(length: int = 255) -> EncryptedType:
    """Helper function to create encrypted field with specified length"""
    # Validate inputs
    validate.validate_positive_number(length, "Length")
    return EncryptedType(length=length)


# Utility functions for key management
def rotate_encryption_key():
    """Rotate encryption key (for administrative use)"""
    # This would be used in a key rotation process
    # Implementation would involve:
    # 1. Generate new key
    # 2. Decrypt all data with old key
    # 3. Re-encrypt with new key
    # 4. Update key storage
    # This is a complex operation that should be done carefully
    raise NotImplementedError("Key rotation not yet implemented")


def backup_encryption_key():
    """Create secure backup of encryption key"""
    # Implementation would involve creating encrypted backup
    # of the master key for disaster recovery
    raise NotImplementedError("Key backup not yet implemented")