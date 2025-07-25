import pytest
from datetime import timedelta

from src.core.security import create_access_token, verify_password, get_password_hash


def test_create_access_token():
    token = create_access_token(subject="test@example.com")
    assert token is not None
    assert isinstance(token, str)
    assert len(token) > 0


def test_create_access_token_with_expires_delta():
    token = create_access_token(
        subject="test@example.com", 
        expires_delta=timedelta(minutes=15)
    )
    assert token is not None
    assert isinstance(token, str)


def test_password_hashing():
    password = "testpassword123"
    hashed = get_password_hash(password)
    
    assert hashed != password
    assert verify_password(password, hashed) is True
    assert verify_password("wrongpassword", hashed) is False