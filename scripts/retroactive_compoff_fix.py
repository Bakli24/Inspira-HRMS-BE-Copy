import asyncio
import sys
import os
from datetime import date

# Add the project root to sys.path to allow imports from src
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select, extract
from src.db.database import AsyncSessionLocal
from src.models.leave import Holiday
from src.services.compoff_service import CompOffService

async def run_fix(target_year: int = None, target_date: date = None):
    msg = "Retroactive Comp-off Credit Fix Script"
    if target_date:
        msg += f" (Date: {target_date})"
    elif target_year:
        msg += f" (Year: {target_year})"
    else:
        msg += " (All Years/Dates)"
        
    print(f"🚀 Starting {msg}")
    
    async with AsyncSessionLocal() as session:
        compoff_service = CompOffService(session)
        
        # 1. Fetch active holidays
        query = select(Holiday).where(Holiday.is_active == True)
        if target_date:
            query = query.where(Holiday.holiday_date == target_date)
        elif target_year:
            query = query.where(extract('year', Holiday.holiday_date) == target_year)
            
        result = await session.execute(query)
        holidays = result.scalars().all()
        
        print(f"📅 Found {len(holidays)} active holidays to process")
        
        total_generated = 0
        for holiday in holidays:
            print(f"🔄 Processing holiday: {holiday.name} ({holiday.holiday_date})")
            # Trigger retroactive credits
            # process_retroactive_holiday_credits handles grade checks and existing request checks
            generated = await compoff_service.process_retroactive_holiday_credits(
                holiday.holiday_date, holiday.state
            )
            total_generated += generated
            
        print(f"\n SUMMARY")
        print(f"-----------------------------------")
        print(f"Total Holidays Processed: {len(holidays)}")
        print(f"Total Credit Requests Generated: {total_generated}")
        print(f"-----------------------------------")
        print("✅ Retroactive fix completed!")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Retroactive Comp-off Fix Script")
    parser.add_argument("--year", type=int, help="Target year (e.g. 2025). If omitted, processes current year.")
    parser.add_argument("--date", type=str, help="Target date (YYYY-MM-DD). If provided, overrides --year.")
    parser.add_argument("--all", action="store_true", help="Process all years")
    
    args = parser.parse_args()
    
    try:
        t_year = args.year
        t_date = None
        
        if args.date:
            from datetime import datetime
            t_date = datetime.strptime(args.date, "%Y-%m-%d").date()
            t_year = None # Date overrides year
        elif args.all:
            t_year = None
        elif not t_year:
            t_year = date.today().year
            
        asyncio.run(run_fix(t_year, t_date))
    except Exception as e:
        print(f"❌ Error running fix script: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
