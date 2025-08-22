"""Test script to verify admin routers are working"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_imports():
    """Test that all imports work correctly"""
    try:
        print("Testing imports...")
        
        # Test admin module import
        from src.admin import admin_router
        print("✓ Admin router import successful")
        
        # Test individual routers
        from src.admin.routers.auth import router as auth_router
        print("✓ Auth router import successful")
        
        from src.admin.routers.dashboard import router as dashboard_router
        print("✓ Dashboard router import successful")
        
        from src.admin.routers.employees import router as employees_router
        print("✓ Employees router import successful")
        
        from src.admin.routers.departments import router as departments_router
        print("✓ Departments router import successful")
        
        from src.admin.routers.roles import router as roles_router
        print("✓ Roles router import successful")
        
        # Test services
        from src.admin.services.pagination import PaginationParams, PaginationResult
        print("✓ Pagination service import successful")
        
        from src.admin.services.stats_service import get_dashboard_stats
        print("✓ Stats service import successful")
        
        # Test dependencies
        from src.admin.dependencies.auth import get_current_admin_user, require_admin
        print("✓ Auth dependencies import successful")
        
        print("\n✅ All imports successful! The modular structure is working correctly.")
        return True
        
    except ImportError as e:
        print(f"\n❌ Import error: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    success = test_imports()
    sys.exit(0 if success else 1)
