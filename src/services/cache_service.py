import json
import logging
from typing import Any, Optional
from datetime import timedelta
import redis.asyncio as redis
from redis.exceptions import RedisError
from functools import wraps

logger = logging.getLogger(__name__)


class CacheService:
    """Redis cache service with automatic database fallback"""
    
    def __init__(self, redis_url: str = None):
        self.redis_url = redis_url
        self._redis_client = None
        self._redis_available = False
        self._initialized = False
        self._initialize_redis()
    
    def _initialize_redis(self):
        """Initialize Redis connection (sync setup only - actual connection test is async)"""
        if not self.redis_url:
            logger.warning("Redis URL not configured, caching disabled")
            self._redis_available = False
            return
            
        try:
            self._redis_client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=5
            )
            # Don't set _redis_available = True here!
            # We need to test the connection first
            logger.debug("Redis client created, will test connection on first use")
        except (RedisError, Exception) as e:
            logger.warning(f"Redis client creation failed: {e}. Falling back to database-only mode")
            self._redis_available = False
            self._redis_client = None
    
    async def _ensure_connection(self) -> bool:
        """Ensure Redis connection is available and tested"""
        if self._redis_available and self._initialized:
            return True
            
        if not self._redis_client:
            return False
            
        try:
            # Actually test the connection
            await self._redis_client.ping()
            self._redis_available = True
            self._initialized = True
            logger.info("Redis connection verified successfully")
            return True
        except (RedisError, Exception) as e:
            logger.warning(f"Redis connection test failed: {e}. Using database fallback")
            self._redis_available = False
            self._initialized = True  # Don't keep retrying
            return False
    
    async def get(self, key: str) -> Optional[Any]:
        """Get value from cache with automatic fallback"""
        if not await self._ensure_connection():
            return None  # Fallback to database
            
        try:
            value = await self._redis_client.get(key)
            if value:
                return json.loads(value)
        except (RedisError, Exception) as e:
            logger.error(f"Redis get error: {e}")
            self._handle_redis_failure()
        return None
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire: Optional[timedelta] = None
    ) -> bool:
        """Set value in cache with automatic fallback"""
        if not await self._ensure_connection():
            return False  # Fallback to database
            
        try:
            serialized = json.dumps(value, default=str)  # Handle datetime serialization
            if expire:
                await self._redis_client.setex(key, int(expire.total_seconds()), serialized)
            else:
                await self._redis_client.set(key, serialized)
            return True
        except (RedisError, Exception) as e:
            logger.error(f"Redis set error: {e}")
            self._handle_redis_failure()
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from cache"""
        if not await self._ensure_connection():
            return False
            
        try:
            await self._redis_client.delete(key)
            return True
        except (RedisError, Exception) as e:
            logger.error(f"Redis delete error: {e}")
            self._handle_redis_failure()
            return False
    
    async def delete_pattern(self, pattern: str) -> bool:
        """Delete all keys matching pattern"""
        if not await self._ensure_connection():
            return False
            
        try:
            keys = await self._redis_client.keys(pattern)
            if keys:
                await self._redis_client.delete(*keys)
            return True
        except (RedisError, Exception) as e:
            logger.error(f"Redis delete pattern error: {e}")
            self._handle_redis_failure()
            return False
    
    def _handle_redis_failure(self):
        """Handle Redis failure by disabling cache temporarily"""
        self._redis_available = False
        logger.warning("Redis marked as unavailable, using database fallback")
    
    async def health_check(self) -> bool:
        """Check if Redis is available"""
        return await self._ensure_connection()
    
    async def close(self):
        """Close Redis connection"""
        if self._redis_client:
            await self._redis_client.close()


# Singleton instance
_cache_service = None


def get_cache_service() -> CacheService:
    """Get or create cache service singleton"""
    global _cache_service
    if _cache_service is None:
        from src.core.config import get_settings
        settings = get_settings()
        _cache_service = CacheService(settings.redis_url)
    return _cache_service


def cache_result(expire: timedelta = timedelta(minutes=5), key_prefix: str = ""):
    """Decorator to cache function results with Redis fallback"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache_service = get_cache_service()
            
            # Generate cache key
            cache_key = f"{key_prefix}{func.__module__}.{func.__name__}:{hash(str(args))}:{hash(str(kwargs))}"
            
            # Try to get from cache
            cached = await cache_service.get(cache_key)
            if cached is not None:
                logger.debug(f"Cache hit for {cache_key}")
                return cached
            
            # Execute function
            logger.debug(f"Cache miss for {cache_key}, executing function")
            result = await func(*args, **kwargs)
            
            # Store in cache (non-blocking)
            try:
                await cache_service.set(cache_key, result, expire)
                logger.debug(f"Cached result for {cache_key}")
            except Exception as e:
                logger.warning(f"Failed to cache result for {cache_key}: {e}")
            
            return result
        return wrapper
    return decorator


def cache_invalidate_pattern(pattern: str):
    """Helper function to invalidate cache patterns"""
    async def invalidate():
        cache_service = get_cache_service()
        await cache_service.delete_pattern(pattern)
    return invalidate


class CacheKeys:
    """Centralized cache key definitions"""
    
    # Employee cache keys
    EMPLOYEE_BY_ID = "employee:id:{employee_id}"
    EMPLOYEE_PROFILE = "employee:profile:{employee_id}"
    EMPLOYEE_PERMISSIONS = "employee:permissions:{employee_id}"
    
    # Department cache keys
    DEPARTMENT_LIST = "departments:list"
    DEPARTMENT_BY_ID = "department:id:{department_id}"
    
    # Location cache keys
    LOCATION_LIST = "locations:list"
    LOCATION_BY_ID = "location:id:{location_id}"
    
    # Shift configuration cache keys
    SHIFT_CONFIG = "shift:config:{shift_id}"
    SHIFT_TEMPLATES = "shift:templates"
    
    # Dashboard cache keys
    DASHBOARD_STATS = "dashboard:stats:{user_id}"
    ATTENDANCE_SUMMARY = "attendance:summary:{employee_id}:{date}"
    
    @staticmethod
    def format_key(template: str, **kwargs) -> str:
        """Format cache key template with parameters"""
        return template.format(**kwargs)


# Cache TTL constants
class CacheTTL:
    """Cache Time-To-Live constants"""
    
    EMPLOYEE_PROFILE = timedelta(minutes=10)
    DEPARTMENT_LIST = timedelta(hours=1)
    LOCATION_LIST = timedelta(hours=1)
    PERMISSION_CHECK = timedelta(minutes=5)
    SHIFT_CONFIG = timedelta(minutes=30)
    DASHBOARD_STATS = timedelta(minutes=2)
    ATTENDANCE_SUMMARY = timedelta(minutes=5)