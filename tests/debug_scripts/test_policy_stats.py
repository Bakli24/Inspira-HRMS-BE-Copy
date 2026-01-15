"""Debug script for testing policy statistics aggregation logic"""

import asyncio
import os
import sys
from datetime import datetime, timedelta

# Add the project root to the python path
sys.path.append(os.getcwd())

from src.db.db import get_db
from src.admin.services.stats_service import get_dashboard_stats

async def test_stats():
    async for db in get_db():
        print("Testing dashboard stats...")
        try:
            stats = await get_dashboard_stats(db)
            print("\nDashboard Stats:")
            for key, value in stats.items():
                if key in ["mediclaim_coverage", "insurance_coverage"]:
                    print(f"\n{key}:")
                    for item in value:
                        if item['employee_count'] > 0 or item['dependent_count'] > 0:
                            print(f"  - {item['grade']}: Emp: {item['employee_count']}, Dep: {item['dependent_count']}")
                else:
                    print(f"{key}: {value}")
            
            assert "mediclaim_coverage" in stats
            assert "insurance_coverage" in stats
            print("\n✅ Stats verification successful!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
            break

if __name__ == "__main__":
    asyncio.run(test_stats())
