"""Run SQL file"""
import asyncio
from sqlalchemy import text
from src.db.database import get_async_session

async def run_sql():
    async for session in get_async_session():
        try:
            with open('insert_sample_data.sql', 'r') as f:
                sql = f.read()
            
            # Execute the SQL
            await session.execute(text(sql))
            await session.commit()
            print("✅ Sample data inserted successfully!")
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error: {e}")
        finally:
            break

if __name__ == "__main__":
    asyncio.run(run_sql())