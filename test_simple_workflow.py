"""
Simple workflow test
"""
import asyncio
from datetime import datetime
from src.db.database import get_async_session
from src.models.workflow_system import WorkflowDefinition, WorkflowType
from sqlalchemy import select

async def test_simple():
    async for session in get_async_session():
        try:
            # Just create a simple workflow definition first
            definition = WorkflowDefinition(
                name="Test Workflow",
                workflow_type=WorkflowType.COMP_OFF_REDEMPTION,
                description="Test workflow",
                is_active=True
            )
            
            session.add(definition)
            await session.commit()
            print("✅ Simple workflow definition created!")
            
        except Exception as e:
            await session.rollback()
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            break

if __name__ == "__main__":
    asyncio.run(test_simple())