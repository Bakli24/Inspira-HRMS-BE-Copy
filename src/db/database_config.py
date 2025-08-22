"""
Enhanced database configuration with connection pooling, read replicas, and monitoring
"""
import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession, AsyncEngine, async_sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy import text, event
# from sqlalchemy.engine.events import PoolEvents  # Not needed for basic functionality
from sqlalchemy.pool.base import Pool
from time import time

from src.core.config import get_settings
from src.core.logging_config import get_logger
from src.db.database import async_engine, read_engine, AsyncSessionLocal, ReadAsyncSessionLocal

logger = get_logger(__name__)
settings = get_settings()


class DatabaseMetrics:
    """Simple metrics collection for database connections"""
    
    def __init__(self):
        self.connection_count = 0
        self.query_count = 0
        self.slow_query_count = 0
        self.connection_errors = 0
        self.pool_overflow_count = 0
        
    def reset(self):
        """Reset all metrics"""
        self.connection_count = 0
        self.query_count = 0
        self.slow_query_count = 0
        self.connection_errors = 0
        self.pool_overflow_count = 0


# Global metrics instance
db_metrics = DatabaseMetrics()


@event.listens_for(Pool, "connect")
def receive_connect(dbapi_connection, connection_record):
    """Track new database connections"""
    db_metrics.connection_count += 1
    logger.debug(f"New database connection established. Total: {db_metrics.connection_count}")


@event.listens_for(Pool, "checkout")
def receive_checkout(dbapi_connection, connection_record, connection_proxy):
    """Track connection checkouts from pool"""
    logger.debug("Database connection checked out from pool")


@event.listens_for(Pool, "checkin")
def receive_checkin(dbapi_connection, connection_record):
    """Track connection returns to pool"""
    logger.debug("Database connection returned to pool")


@event.listens_for(Pool, "invalidate")
def receive_invalidate(dbapi_connection, connection_record, exception):
    """Track connection invalidations"""
    db_metrics.connection_errors += 1
    logger.warning(f"Database connection invalidated: {exception}")


class DatabaseManager:
    """Enhanced database manager with connection pooling and read replica support"""
    
    def __init__(self):
        self.write_engine: AsyncEngine = async_engine
        self.read_engine: Optional[AsyncEngine] = read_engine
        self.write_session_factory = AsyncSessionLocal
        self.read_session_factory = ReadAsyncSessionLocal
        
    async def get_write_session(self) -> AsyncSession:
        """Get a database session for write operations"""
        return self.write_session_factory()
    
    async def get_read_session(self) -> AsyncSession:
        """Get a database session for read operations (uses read replica if available)"""
        if self.read_session_factory:
            return self.read_session_factory()
        return self.write_session_factory()
    
    @asynccontextmanager
    async def session_scope(self, read_only: bool = False) -> AsyncGenerator[AsyncSession, None]:
        """
        Provide a transactional scope around a series of operations
        
        Args:
            read_only: If True, use read replica when available
        """
        if read_only and self.read_session_factory:
            session = self.read_session_factory()
        else:
            session = self.write_session_factory()
        
        try:
            yield session
            if not read_only:
                await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
    
    async def execute_query(
        self,
        query: str,
        parameters: Optional[Dict[str, Any]] = None,
        read_only: bool = False,
        timeout: int = 30
    ) -> Any:
        """
        Execute a raw SQL query with proper session management
        
        Args:
            query: SQL query string
            parameters: Query parameters
            read_only: Use read replica if available
            timeout: Query timeout in seconds
        """
        start_time = time()
        
        try:
            async with self.session_scope(read_only=read_only) as session:
                if timeout:
                    # Set statement timeout for this session
                    await session.execute(text(f"SET statement_timeout = {timeout * 1000}"))
                
                result = await session.execute(text(query), parameters or {})
                
                query_time = time() - start_time
                db_metrics.query_count += 1
                
                if query_time > 1.0:  # Log slow queries (>1 second)
                    db_metrics.slow_query_count += 1
                    logger.warning(f"Slow query detected: {query_time:.2f}s - {query[:100]}...")
                
                return result
                
        except Exception as e:
            query_time = time() - start_time
            logger.error(f"Query failed after {query_time:.2f}s: {e}")
            raise
    
    async def health_check(self) -> Dict[str, Any]:
        """
        Perform database health check
        
        Returns:
            Dictionary with health status and metrics
        """
        health_status = {
            "write_db": False,
            "read_db": False,
            "metrics": {
                "connections": db_metrics.connection_count,
                "queries": db_metrics.query_count,
                "slow_queries": db_metrics.slow_query_count,
                "errors": db_metrics.connection_errors,
            }
        }
        
        # Test write database
        try:
            async with self.session_scope(read_only=False) as session:
                await session.execute(text("SELECT 1"))
                health_status["write_db"] = True
        except Exception as e:
            logger.error(f"Write database health check failed: {e}")
        
        # Test read database (if configured)
        if self.read_engine:
            try:
                async with self.session_scope(read_only=True) as session:
                    await session.execute(text("SELECT 1"))
                    health_status["read_db"] = True
            except Exception as e:
                logger.error(f"Read database health check failed: {e}")
        else:
            health_status["read_db"] = health_status["write_db"]  # Same as write DB
        
        return health_status
    
    async def get_pool_status(self) -> Dict[str, Any]:
        """Get connection pool status information"""
        write_pool = self.write_engine.pool
        
        pool_status = {
            "write_pool": {
                "size": write_pool.size(),
                "checked_in": write_pool.checkedin(),
                "checked_out": write_pool.checkedout(),
                "overflow": write_pool.overflow(),
                "invalidated": write_pool.invalidated(),
            }
        }
        
        if self.read_engine:
            read_pool = self.read_engine.pool
            pool_status["read_pool"] = {
                "size": read_pool.size(),
                "checked_in": read_pool.checkedin(),
                "checked_out": read_pool.checkedout(),
                "overflow": read_pool.overflow(),
                "invalidated": read_pool.invalidated(),
            }
        
        return pool_status
    
    async def close_all_connections(self):
        """Close all database connections"""
        logger.info("Closing all database connections...")
        
        try:
            await self.write_engine.dispose()
            if self.read_engine:
                await self.read_engine.dispose()
            logger.info("All database connections closed successfully")
        except Exception as e:
            logger.error(f"Error closing database connections: {e}")


# Global database manager instance
db_manager = DatabaseManager()


# Convenience functions for dependency injection
async def get_db_write() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for write database sessions"""
    async with db_manager.session_scope(read_only=False) as session:
        yield session


async def get_db_read() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for read database sessions"""
    async with db_manager.session_scope(read_only=True) as session:
        yield session


async def get_db_auto(read_only: bool = False) -> AsyncGenerator[AsyncSession, None]:
    """Dependency that automatically chooses read/write session"""
    async with db_manager.session_scope(read_only=read_only) as session:
        yield session


# Startup and shutdown handlers
async def startup_database():
    """Initialize database connections on application startup"""
    logger.info("Initializing database connections...")
    
    # Test database connectivity
    health = await db_manager.health_check()
    
    if not health["write_db"]:
        raise Exception("Failed to connect to write database")
    
    if settings.read_database_url and not health["read_db"]:
        logger.warning("Failed to connect to read database, falling back to write database")
    
    logger.info(f"Database initialization complete. Health status: {health}")


async def shutdown_database():
    """Clean up database connections on application shutdown"""
    logger.info("Shutting down database connections...")
    await db_manager.close_all_connections()
    db_metrics.reset()
    logger.info("Database shutdown complete")


# Database monitoring utilities
def log_database_metrics():
    """Log current database metrics"""
    logger.info(
        f"Database metrics - "
        f"Connections: {db_metrics.connection_count}, "
        f"Queries: {db_metrics.query_count}, "
        f"Slow queries: {db_metrics.slow_query_count}, "
        f"Errors: {db_metrics.connection_errors}"
    )


async def database_maintenance():
    """Perform routine database maintenance tasks"""
    logger.info("Starting database maintenance...")
    
    try:
        # Example maintenance tasks
        async with db_manager.session_scope(read_only=False) as session:
            # Analyze tables for better query planning
            await session.execute(text("ANALYZE"))
            
            # Clean up old audit logs (older than 1 year)
            result = await session.execute(text("""
                DELETE FROM audit_logs 
                WHERE timestamp < NOW() - INTERVAL '1 year'
            """))
            
            logger.info(f"Database maintenance complete. Cleaned up {result.rowcount} old audit logs")
            
    except Exception as e:
        logger.error(f"Database maintenance failed: {e}")
        raise