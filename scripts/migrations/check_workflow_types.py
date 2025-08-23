"""Check existing workflow types"""

import asyncio

from sqlalchemy import text

from src.db.database import get_async_session


async def check_types():
    async for session in get_async_session():
        try:
            # Check existing types
            result = await session.execute(
                text(
                    """
                SELECT typname FROM pg_type WHERE typname LIKE '%workflow%' OR typname LIKE '%approval%';
            """
                )
            )
            types = result.fetchall()
            print("Existing types:")
            for t in types:
                print(f"  - {t[0]}")

            # Check tables
            result = await session.execute(
                text(
                    """
                SELECT tablename FROM pg_tables WHERE tablename LIKE '%workflow%' OR tablename LIKE '%approval%';
            """
                )
            )
            tables = result.fetchall()
            print("\nExisting tables:")
            for t in tables:
                print(f"  - {t[0]}")

        finally:
            break


if __name__ == "__main__":
    asyncio.run(check_types())
