#!/usr/bin/env python3

import asyncio
import sys
import os

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../../')))

from scripts.oracle_dumps.validation_functions import run_pre_execution_validation

async def test_validation():
    """Test the validation functions"""
    try:
        print("🔍 Testing validation functions...")
        validation_results, backup_file = await run_pre_execution_validation()

        print("✅ Validation completed successfully!")
        print(f"📁 Backup file: {backup_file}")
        print(f"📊 Validation results: {len(validation_results.get('warnings', []))} warnings")

        return True

    except Exception as e:
        print(f"❌ Validation failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_validation())
    sys.exit(0 if success else 1)