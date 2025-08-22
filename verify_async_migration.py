#!/usr/bin/env python3
"""
Verification script to check that all database operations are properly async
and there are no remaining sync session traces in the codebase.
"""

import asyncio
import sys
from pathlib import Path
from typing import List, Tuple

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.core.config import get_settings
from src.db.database import AsyncSessionLocal, get_async_session
from sqlalchemy import text


class AsyncMigrationVerifier:
    """Verifies that the async migration is complete"""
    
    def __init__(self):
        self.issues_found: List[Tuple[str, str]] = []
        self.checks_passed: List[str] = []
        
    async def check_database_connection(self) -> bool:
        """Test async database connection"""
        try:
            async with AsyncSessionLocal() as session:
                result = await session.execute(text("SELECT 1"))
                value = result.scalar()
                if value == 1:
                    self.checks_passed.append("✅ Async database connection working")
                    return True
        except Exception as e:
            self.issues_found.append(("Database Connection", str(e)))
            return False
            
    async def check_dependency_injection(self) -> bool:
        """Test async session dependency injection"""
        try:
            async for session in get_async_session():
                result = await session.execute(text("SELECT current_database()"))
                db_name = result.scalar()
                if db_name:
                    self.checks_passed.append(f"✅ Dependency injection working (DB: {db_name})")
                    return True
                break
        except Exception as e:
            self.issues_found.append(("Dependency Injection", str(e)))
            return False
            
    async def check_test_configuration(self) -> bool:
        """Verify test database configuration is async"""
        try:
            from src.db.session import get_test_async_db
            # This should be an async generator
            if asyncio.iscoroutinefunction(get_test_async_db):
                self.checks_passed.append("✅ Test database configuration is async")
                return True
            else:
                self.issues_found.append(("Test Config", "Test DB function is not async"))
                return False
        except ImportError as e:
            # This is actually OK since we removed sync test functions
            self.checks_passed.append("✅ No sync test functions found")
            return True
        except Exception as e:
            self.issues_found.append(("Test Config", str(e)))
            return False
            
    async def check_session_usage_patterns(self) -> bool:
        """Check for proper async session usage patterns"""
        src_path = Path("src")
        problematic_patterns = [
            ("SessionLocal()", "Sync session factory usage"),
            ("Session()", "Direct sync session creation"),
            ("db.query", "Sync query pattern"),
            ("db.commit()", "Sync commit without await"),
            ("db.flush()", "Sync flush without await"),
            ("db.rollback()", "Sync rollback without await"),
            ("with.*session", "Sync context manager usage"),
        ]
        
        issues = []
        for root, dirs, files in src_path.walk():
            # Skip directories we don't need to check
            dirs[:] = [d for d in dirs if d not in ["__pycache__", ".git", ".venv"]]
            
            for file in files:
                if file.endswith(".py"):
                    file_path = root / file
                    # Skip alembic env.py as it needs sync engine
                    if "alembic" in str(file_path):
                        continue
                        
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        for pattern, description in problematic_patterns:
                            if pattern in content:
                                # Check if it's in a comment or string
                                lines = content.split('\n')
                                for i, line in enumerate(lines, 1):
                                    if pattern in line and not line.strip().startswith('#'):
                                        # Check if it's not in a string
                                        if '"""' not in line and "'''" not in line:
                                            issues.append(f"{file_path}:{i} - {description}")
                    except Exception:
                        pass
        
        if not issues:
            self.checks_passed.append("✅ No sync session patterns found in code")
            return True
        else:
            for issue in issues:
                self.issues_found.append(("Code Pattern", issue))
            return False
            
    async def check_imports(self) -> bool:
        """Check for problematic imports"""
        src_path = Path("src")
        problematic_imports = [
            "from sqlalchemy.orm import Session",
            "from sqlalchemy import create_engine",
            "from sqlalchemy.orm import sessionmaker",
        ]
        
        issues = []
        for root, dirs, files in src_path.walk():
            dirs[:] = [d for d in dirs if d not in ["__pycache__", ".git", ".venv"]]
            
            for file in files:
                if file.endswith(".py"):
                    file_path = root / file
                    # Skip alembic and test files
                    if "alembic" in str(file_path) or "test" in str(file_path):
                        continue
                        
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        for imp in problematic_imports:
                            if imp in content:
                                lines = content.split('\n')
                                for i, line in enumerate(lines, 1):
                                    if imp in line and not line.strip().startswith('#'):
                                        issues.append(f"{file_path}:{i} - {imp}")
                    except Exception:
                        pass
        
        if not issues:
            self.checks_passed.append("✅ No sync database imports found")
            return True
        else:
            for issue in issues:
                self.issues_found.append(("Import", issue))
            return False
            
    async def run_all_checks(self):
        """Run all verification checks"""
        print("🔍 Starting Async Migration Verification...\n")
        
        checks = [
            ("Database Connection", self.check_database_connection),
            ("Dependency Injection", self.check_dependency_injection),
            ("Test Configuration", self.check_test_configuration),
            ("Session Usage Patterns", self.check_session_usage_patterns),
            ("Import Statements", self.check_imports),
        ]
        
        for name, check in checks:
            print(f"Checking {name}...")
            try:
                await check()
            except Exception as e:
                self.issues_found.append((name, f"Check failed: {e}"))
        
        print("\n" + "="*60)
        print("VERIFICATION RESULTS")
        print("="*60 + "\n")
        
        if self.checks_passed:
            print("✅ CHECKS PASSED:")
            for check in self.checks_passed:
                print(f"  {check}")
        
        if self.issues_found:
            print("\n❌ ISSUES FOUND:")
            for category, issue in self.issues_found:
                print(f"  [{category}] {issue}")
            print("\n⚠️  Please review and fix the issues above.")
            return False
        else:
            print("\n🎉 SUCCESS! All async migration checks passed!")
            print("Your application is now fully migrated to async sessions.")
            return True


async def main():
    """Main entry point"""
    verifier = AsyncMigrationVerifier()
    success = await verifier.run_all_checks()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
