#!/usr/bin/env python3
"""
Development Environment Checker
Checks the development environment without making changes
"""

import os
import sys
import subprocess
from urllib.parse import urlparse

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

def check_prerequisites():
    """Check if all prerequisites are installed"""
    print("🔍 Checking Prerequisites...")
    
    prerequisites = [
        ('python3', 'Python 3.11+'),
        ('uv', 'UV Package Manager'),
        ('psql', 'PostgreSQL Client'),
        ('pg_dump', 'PostgreSQL Dump Tool'),
    ]
    
    all_good = True
    for cmd, name in prerequisites:
        try:
            result = subprocess.run([cmd, '--version'], 
                                  capture_output=True, 
                                  text=True, 
                                  timeout=10)
            if result.returncode == 0:
                print(f"✅ {name}: Available")
            else:
                print(f"❌ {name}: Not found")
                all_good = False
        except (subprocess.TimeoutExpired, FileNotFoundError):
            print(f"❌ {name}: Not found")
            all_good = False
    
    return all_good

def check_env_file():
    """Check if .env file exists"""
    print("\n🔍 Checking Environment Configuration...")
    
    if not os.path.exists('.env'):
        print("❌ .env file not found")
        print("💡 Copy config/examples/.env.example to .env and configure it")
        return False
    
    print("✅ .env file exists")
    
    try:
        from src.core.config import get_settings
        settings = get_settings()
        
        # Check critical variables
        if not settings.database_url or 'change-me' in settings.database_url:
            print("❌ DATABASE_URL not configured properly")
            return False
        else:
            print("✅ DATABASE_URL configured")
        
        if not settings.secret_key or settings.secret_key == 'change-me':
            print("❌ SECRET_KEY not configured properly")
            return False
        else:
            print("✅ SECRET_KEY configured")
        
        return True
        
    except Exception as e:
        print(f"❌ Error loading environment: {str(e)}")
        return False

def main():
    """Main check function"""
    print("🔍 HRMS Development Environment Check")
    print("=" * 40)
    
    all_checks_passed = True
    
    # Check prerequisites
    if not check_prerequisites():
        all_checks_passed = False
    
    # Check environment
    if not check_env_file():
        all_checks_passed = False
    
    print("\n" + "=" * 40)
    if all_checks_passed:
        print("✅ Environment check passed!")
        print("💡 You can run the full setup with: ./setup_dev.sh")
    else:
        print("❌ Environment check failed!")
        print("💡 Please fix the issues above before running setup")
    
    return all_checks_passed

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)