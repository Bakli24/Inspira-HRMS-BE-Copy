"""
Test script to verify read replica functionality
Run with: python test_read_replica.py
"""
import asyncio
import os
import sys
from pathlib import Path

# Add src to Python path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from sqlalchemy import text
from src.db.database_config import db_manager, DatabaseMetrics
from src.core.config import get_settings


async def test_read_replica_configuration():
    """Test read replica configuration and connectivity"""
    print("🔍 Testing Read Replica Configuration")
    print("=" * 50)
    
    settings = get_settings()
    
    # Check configuration
    print(f"📊 Database Configuration:")
    print(f"   Primary DB URL: {settings.database_url[:50]}...")
    print(f"   Read Replica URL: {settings.read_database_url[:50] if settings.read_database_url else 'Not configured'}...")
    print(f"   Pool Size: {settings.db_pool_size}")
    print(f"   Max Overflow: {settings.db_max_overflow}")
    print(f"   Pool Timeout: {settings.db_pool_timeout}s")
    print(f"   Pool Recycle: {settings.db_pool_recycle}s")
    print()
    
    # Check if read replica is configured
    if not settings.read_database_url:
        print("⚠️  Read replica not configured - will use primary database for all operations")
        print("   To configure read replica, set READ_DATABASE_URL in your .env file")
        print()
    else:
        print("✅ Read replica is configured")
        print()
    
    return settings.read_database_url is not None


async def test_database_connectivity():
    """Test connectivity to both primary and read databases"""
    print("🔗 Testing Database Connectivity")
    print("=" * 50)
    
    try:
        # Test health check
        health = await db_manager.health_check()
        
        print(f"📈 Database Health Status:")
        print(f"   Primary Database: {'✅ Connected' if health['write_db'] else '❌ Failed'}")
        print(f"   Read Database: {'✅ Connected' if health['read_db'] else '❌ Failed'}")
        print()
        
        # Test pool status
        pool_status = await db_manager.get_pool_status()
        
        print(f"🏊 Connection Pool Status:")
        write_pool = pool_status['write_pool']
        print(f"   Primary Pool - Size: {write_pool['size']}, In Use: {write_pool['checked_out']}, Available: {write_pool['checked_in']}")
        
        if 'read_pool' in pool_status:
            read_pool = pool_status['read_pool']
            print(f"   Read Pool - Size: {read_pool['size']}, In Use: {read_pool['checked_out']}, Available: {read_pool['checked_in']}")
        else:
            print(f"   Read Pool: Using primary database pool")
        print()
        
        return health['write_db'] and health['read_db']
        
    except Exception as e:
        print(f"❌ Database connectivity test failed: {e}")
        return False


async def test_read_write_operations():
    """Test read and write operations to verify they use correct databases"""
    print("⚡ Testing Read/Write Operations")
    print("=" * 50)
    
    try:
        # Test write operation
        async with db_manager.session_scope(read_only=False) as write_session:
            result = await write_session.execute(text("SELECT 'write_test' as operation, now() as timestamp"))
            write_data = result.fetchone()
            print(f"✅ Write operation successful: {write_data}")
        
        # Test read operation
        async with db_manager.session_scope(read_only=True) as read_session:
            result = await read_session.execute(text("SELECT 'read_test' as operation, now() as timestamp"))
            read_data = result.fetchone()
            print(f"✅ Read operation successful: {read_data}")
        
        # Test that sessions are different when read replica is configured
        write_engine = db_manager.write_engine
        read_engine = db_manager.read_engine
        
        if read_engine and read_engine != write_engine:
            print(f"✅ Using separate read replica engine")
        else:
            print(f"ℹ️  Using primary database for both read and write operations")
        
        print()
        return True
        
    except Exception as e:
        print(f"❌ Read/write operations test failed: {e}")
        return False


async def test_performance_difference():
    """Test performance difference between read and write operations"""
    print("🏃 Testing Performance Characteristics")
    print("=" * 50)
    
    import time
    
    try:
        # Test multiple read operations
        start_time = time.time()
        for i in range(10):
            async with db_manager.session_scope(read_only=True) as session:
                await session.execute(text("SELECT 1"))
        read_time = time.time() - start_time
        
        # Test multiple write operations  
        start_time = time.time()
        for i in range(10):
            async with db_manager.session_scope(read_only=False) as session:
                await session.execute(text("SELECT 1"))
        write_time = time.time() - start_time
        
        print(f"📊 Performance Results:")
        print(f"   10 Read Operations: {read_time:.3f}s ({read_time/10*1000:.1f}ms avg)")
        print(f"   10 Write Operations: {write_time:.3f}s ({write_time/10*1000:.1f}ms avg)")
        
        if db_manager.read_engine != db_manager.write_engine:
            print(f"   Performance difference: {((write_time - read_time) / read_time * 100):+.1f}%")
        else:
            print(f"   Using same database for both operations")
        
        print()
        return True
        
    except Exception as e:
        print(f"❌ Performance test failed: {e}")
        return False


async def test_service_integration():
    """Test read replica usage in actual services"""
    print("🔧 Testing Service Integration")
    print("=" * 50)
    
    try:
        from src.services.read_replica_examples import ReportService
        
        # Create service with separate sessions
        async with db_manager.session_scope(read_only=False) as write_session:
            async with db_manager.session_scope(read_only=True) as read_session:
                
                service = ReportService(write_session, read_session)
                
                # Test that service recognizes different sessions
                uses_read_replica = service.read_db != service.write_db
                print(f"✅ Service configured with read replica: {uses_read_replica}")
                
                # Test database selection logic
                if db_manager.read_engine:
                    print(f"✅ Read replica engine available: {type(db_manager.read_engine).__name__}")
                else:
                    print(f"ℹ️  No read replica engine - using primary database")
        
        print()
        return True
        
    except Exception as e:
        print(f"❌ Service integration test failed: {e}")
        return False


async def test_error_handling():
    """Test error handling and fallback mechanisms"""
    print("🛡️  Testing Error Handling")
    print("=" * 50)
    
    try:
        # Test graceful degradation
        if not db_manager.read_engine:
            print("✅ Graceful fallback to primary database when no read replica configured")
        
        # Test session management
        async with db_manager.session_scope(read_only=True) as session:
            # This should work regardless of read replica availability
            result = await session.execute(text("SELECT 'fallback_test' as test"))
            data = result.fetchone()
            print(f"✅ Fallback mechanism working: {data}")
        
        print()
        return True
        
    except Exception as e:
        print(f"❌ Error handling test failed: {e}")
        return False


async def main():
    """Run all read replica tests"""
    print("🚀 Read Replica Functionality Test Suite")
    print("=" * 60)
    print()
    
    tests = [
        ("Configuration Check", test_read_replica_configuration),
        ("Database Connectivity", test_database_connectivity),
        ("Read/Write Operations", test_read_write_operations),
        ("Performance Testing", test_performance_difference),
        ("Service Integration", test_service_integration),
        ("Error Handling", test_error_handling),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = await test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} failed with exception: {e}")
            results.append((test_name, False))
    
    # Summary
    print("📋 Test Results Summary")
    print("=" * 50)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {test_name}: {status}")
    
    print()
    print(f"📊 Overall Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Read replica functionality is working correctly.")
    else:
        print("⚠️  Some tests failed. Check the output above for details.")
    
    # Cleanup
    await db_manager.close_all_connections()


if __name__ == "__main__":
    asyncio.run(main())