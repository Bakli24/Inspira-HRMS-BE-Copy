"""Check existing enum types in database"""

import asyncio

from sqlalchemy import text

from src.db.database import get_async_session


async def check_enums():
    async for session in get_async_session():
        try:
            # Check existing enum types
            result = await session.execute(
                text(
                    """
                SELECT t.typname as enum_name,
                       string_agg(e.enumlabel, ', ' ORDER BY e.enumsortorder) as enum_values
                FROM pg_type t
                JOIN pg_enum e ON t.oid = e.enumtypid
                WHERE t.typname LIKE '%approval%' OR t.typname LIKE '%workflow%' OR t.typname LIKE '%status%'
                GROUP BY t.typname
                ORDER BY t.typname;
            """
                )
            )
            enums = result.fetchall()
            print("Existing enum types:")
            for enum_name, enum_values in enums:
                print(f"  - {enum_name}: {enum_values}")

        finally:
            break


if __name__ == "__main__":
    asyncio.run(check_enums())
