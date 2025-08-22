"""Tests for cache service with fallback mechanism"""

import pytest
import pytest_asyncio
from unittest.mock import AsyncMock, Mock, patch
from datetime import timedelta

from src.services.cache_service import CacheService, get_cache_service, cache_result
from redis.exceptions import RedisError, ConnectionError

# Configure pytest-asyncio
pytestmark = pytest_asyncio.pytest.mark.asyncio


class TestCacheService:
    """Test cache service initialization and fallback behavior"""

    def test_init_without_redis_url(self):
        """Test initialization when Redis URL is not provided"""
        cache_service = CacheService(redis_url=None)
        
        assert cache_service.redis_url is None
        assert cache_service._redis_client is None
        assert cache_service._redis_available is False
        assert cache_service._initialized is False

    def test_init_with_invalid_redis_url(self):
        """Test initialization with invalid Redis URL"""
        with patch('redis.asyncio.from_url') as mock_redis:
            mock_redis.side_effect = ConnectionError("Connection failed")
            
            cache_service = CacheService(redis_url="redis://invalid:6379")
            
            assert cache_service._redis_client is None
            assert cache_service._redis_available is False

    def test_init_with_valid_redis_url(self):
        """Test initialization with valid Redis URL"""
        with patch('redis.asyncio.from_url') as mock_redis:
            mock_client = Mock()
            mock_redis.return_value = mock_client
            
            cache_service = CacheService(redis_url="redis://localhost:6379")
            
            assert cache_service._redis_client == mock_client
            assert cache_service._redis_available is False  # Not tested yet
            assert cache_service._initialized is False

    @pytest_asyncio.fixture
    async def cache_service_with_mock_redis(self):
        """Create cache service with mocked Redis client"""
        with patch('redis.asyncio.from_url') as mock_redis:
            mock_client = AsyncMock()
            mock_redis.return_value = mock_client
            
            cache_service = CacheService(redis_url="redis://localhost:6379")
            cache_service._redis_client = mock_client
            
            yield cache_service, mock_client

    @pytest_asyncio.fixture
    async def cache_service_no_redis(self):
        """Create cache service without Redis"""
        cache_service = CacheService(redis_url=None)
        yield cache_service

    @pytest_asyncio.pytest.mark.asyncio
    async def test_ensure_connection_success(self, cache_service_with_mock_redis):
        """Test successful connection establishment"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        
        result = await cache_service._ensure_connection()
        
        assert result is True
        assert cache_service._redis_available is True
        assert cache_service._initialized is True
        mock_client.ping.assert_called_once()

    async def test_ensure_connection_failure(self, cache_service_with_mock_redis):
        """Test connection failure"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.side_effect = ConnectionError("Connection failed")
        
        result = await cache_service._ensure_connection()
        
        assert result is False
        assert cache_service._redis_available is False
        assert cache_service._initialized is True  # Marked as initialized to avoid retries

    async def test_get_with_no_redis(self, cache_service_no_redis):
        """Test get operation when Redis is not available"""
        cache_service = cache_service_no_redis
        
        result = await cache_service.get("test_key")
        
        assert result is None

    async def test_get_with_redis_success(self, cache_service_with_mock_redis):
        """Test successful get operation with Redis"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        mock_client.get.return_value = '{"data": "test_value"}'
        
        result = await cache_service.get("test_key")
        
        assert result == {"data": "test_value"}
        mock_client.get.assert_called_once_with("test_key")

    async def test_get_with_redis_failure(self, cache_service_with_mock_redis):
        """Test get operation when Redis fails"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        mock_client.get.side_effect = RedisError("Redis error")
        
        result = await cache_service.get("test_key")
        
        assert result is None
        assert cache_service._redis_available is False  # Should be marked as unavailable

    async def test_set_with_no_redis(self, cache_service_no_redis):
        """Test set operation when Redis is not available"""
        cache_service = cache_service_no_redis
        
        result = await cache_service.set("test_key", {"data": "test_value"})
        
        assert result is False

    async def test_set_with_redis_success(self, cache_service_with_mock_redis):
        """Test successful set operation with Redis"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        mock_client.set.return_value = True
        
        result = await cache_service.set("test_key", {"data": "test_value"})
        
        assert result is True
        mock_client.set.assert_called_once()

    async def test_set_with_expiration(self, cache_service_with_mock_redis):
        """Test set operation with expiration"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        mock_client.setex.return_value = True
        
        expire = timedelta(minutes=5)
        result = await cache_service.set("test_key", {"data": "test_value"}, expire)
        
        assert result is True
        mock_client.setex.assert_called_once_with("test_key", 300, '{"data": "test_value"}')

    async def test_delete_with_redis_success(self, cache_service_with_mock_redis):
        """Test successful delete operation"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        mock_client.delete.return_value = 1
        
        result = await cache_service.delete("test_key")
        
        assert result is True
        mock_client.delete.assert_called_once_with("test_key")

    async def test_delete_pattern_with_redis_success(self, cache_service_with_mock_redis):
        """Test successful delete pattern operation"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        mock_client.keys.return_value = ["key1", "key2", "key3"]
        mock_client.delete.return_value = 3
        
        result = await cache_service.delete_pattern("test_*")
        
        assert result is True
        mock_client.keys.assert_called_once_with("test_*")
        mock_client.delete.assert_called_once_with("key1", "key2", "key3")

    async def test_health_check_success(self, cache_service_with_mock_redis):
        """Test successful health check"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.return_value = "PONG"
        
        result = await cache_service.health_check()
        
        assert result is True

    async def test_health_check_failure(self, cache_service_with_mock_redis):
        """Test health check failure"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.side_effect = ConnectionError("Connection failed")
        
        result = await cache_service.health_check()
        
        assert result is False

    async def test_connection_retry_behavior(self, cache_service_with_mock_redis):
        """Test that connection is not retested after initial failure"""
        cache_service, mock_client = cache_service_with_mock_redis
        mock_client.ping.side_effect = ConnectionError("Connection failed")
        
        # First call should test connection
        result1 = await cache_service._ensure_connection()
        assert result1 is False
        assert cache_service._initialized is True
        
        # Second call should not retry (short circuit)
        result2 = await cache_service._ensure_connection()
        assert result2 is False
        
        # ping should only be called once (no retry)
        assert mock_client.ping.call_count == 1


class TestCacheDecorator:
    """Test cache decorator functionality"""

    @pytest_asyncio.fixture
    async def mock_cache_service(self):
        """Create mock cache service"""
        mock_service = AsyncMock()
        with patch('src.services.cache_service.get_cache_service', return_value=mock_service):
            yield mock_service

    async def test_cache_decorator_cache_hit(self, mock_cache_service):
        """Test cache decorator when cache has the value"""
        mock_cache_service.get.return_value = "cached_result"
        
        @cache_result(expire=timedelta(minutes=5))
        async def test_function(arg1, arg2):
            return f"computed_{arg1}_{arg2}"
        
        result = await test_function("test", "args")
        
        assert result == "cached_result"
        mock_cache_service.get.assert_called_once()
        mock_cache_service.set.assert_not_called()

    async def test_cache_decorator_cache_miss(self, mock_cache_service):
        """Test cache decorator when cache misses"""
        mock_cache_service.get.return_value = None
        mock_cache_service.set.return_value = True
        
        @cache_result(expire=timedelta(minutes=5))
        async def test_function(arg1, arg2):
            return f"computed_{arg1}_{arg2}"
        
        result = await test_function("test", "args")
        
        assert result == "computed_test_args"
        mock_cache_service.get.assert_called_once()
        mock_cache_service.set.assert_called_once()

    async def test_cache_decorator_cache_failure(self, mock_cache_service):
        """Test cache decorator when cache operations fail"""
        mock_cache_service.get.side_effect = Exception("Cache error")
        mock_cache_service.set.side_effect = Exception("Cache error")
        
        @cache_result(expire=timedelta(minutes=5))
        async def test_function(arg1, arg2):
            return f"computed_{arg1}_{arg2}"
        
        # Should still return computed result even if cache fails
        result = await test_function("test", "args")
        
        assert result == "computed_test_args"


class TestCacheServiceIntegration:
    """Integration tests for cache service"""

    async def test_real_redis_fallback_simulation(self):
        """Test cache service behavior when Redis is truly unavailable"""
        # Create cache service with invalid Redis URL
        cache_service = CacheService(redis_url="redis://nonexistent:6379")
        
        # All operations should return fallback values without crashing
        get_result = await cache_service.get("test_key")
        assert get_result is None
        
        set_result = await cache_service.set("test_key", "test_value")
        assert set_result is False
        
        delete_result = await cache_service.delete("test_key")
        assert delete_result is False
        
        health_result = await cache_service.health_check()
        assert health_result is False

    async def test_cache_service_singleton(self):
        """Test that get_cache_service returns singleton"""
        with patch('src.services.cache_service.get_settings') as mock_settings:
            mock_settings.return_value.redis_url = "redis://localhost:6379"
            
            service1 = get_cache_service()
            service2 = get_cache_service()
            
            assert service1 is service2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])