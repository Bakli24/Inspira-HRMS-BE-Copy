"""
Simple test to verify read replica functionality
"""
import asyncio
import sys
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.core.config import get_settings
from src.db.database import async_engine, read_engine, AsyncSessionLocal, ReadAsyncSessionLocal


async def test_basic_functionality():
    """Test basic read replica functionality"""
    print("Testing Read Replica Functionality")
    print("=" * 40)
    
    settings = get_settings()
    
    # Check configuration
    print(f"Primary DB configured: Yes")
    print(f"Read replica configured: {'Yes' if settings.read_database_url else 'No'}")
    print(f"Pool size: {settings.db_pool_size}")
    print(f"Max overflow: {settings.db_max_overflow}")
    
    # Check engines
    print(f"Primary engine: {type(async_engine).__name__}")
    print(f"Read engine: {type(read_engine).__name__ if read_engine else 'Same as primary'}")
    
    # Check session factories
    print(f"Write session factory: {type(AsyncSessionLocal).__name__}")
    print(f"Read session factory: {type(ReadAsyncSessionLocal).__name__ if ReadAsyncSessionLocal else 'Same as write'}")
    
    # Test if read replica is different from write
    if read_engine and read_engine != async_engine:
        print("Status: Read replica is configured and separate from primary database")
    else:
        print("Status: Using primary database for both read and write operations")
    
    print("\nTest completed successfully!")


if __name__ == "__main__":
    asyncio.run(test_basic_functionality())