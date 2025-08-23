"""Check approval_steps table columns"""

import asyncio

from sqlalchemy import text

from src.db.database import get_async_session


async def check_columns():
    async for session in get_async_session():
        try:
            # Check columns in approval_steps table
            result = await session.execute(
                text(
                    """
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_name = 'approval_steps'
                ORDER BY ordinal_position;
            """
                )
            )
            columns = result.fetchall()
            print("approval_steps table columns:")
            for col, dtype in columns:
                print(f"  - {col}: {dtype}")

        finally:
            break


if __name__ == "__main__":
    asyncio.run(check_columns())
