"""
Create workflow system tables manually
"""

import asyncio

from sqlalchemy import text

from src.db.database import get_async_session


async def create_workflow_tables():
    """Create the workflow system tables"""

    async for session in get_async_session():
        try:
            # Create workflow type enum (ignore if exists)
            try:
                await session.execute(
                    text(
                        """
                    CREATE TYPE workflowtype AS ENUM (
                        'LEAVE_REQUEST', 'COMP_OFF_REDEMPTION', 'OVERTIME_REQUEST',
                        'EXPENSE_CLAIM', 'TRAVEL_REQUEST', 'REGULARIZATION', 'CUSTOM'
                    );
                """
                    )
                )
            except:
                pass

            # Create workflow status enum (ignore if exists)
            try:
                await session.execute(
                    text(
                        """
                    CREATE TYPE workflowstatus AS ENUM (
                        'DRAFT', 'SUBMITTED', 'IN_PROGRESS', 'APPROVED',
                        'REJECTED', 'CANCELLED', 'EXPIRED'
                    );
                """
                    )
                )
            except:
                pass

            # Create approval step status enum (ignore if exists)
            try:
                await session.execute(
                    text(
                        """
                    CREATE TYPE approvalstepstatus AS ENUM (
                        'PENDING', 'APPROVED', 'REJECTED', 'SKIPPED', 'CANCELLED'
                    );
                """
                    )
                )
            except:
                pass

            # Create workflow_definitions table
            await session.execute(
                text(
                    """
                CREATE TABLE workflow_definitions (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    name VARCHAR(200) NOT NULL,
                    workflow_type workflowtype NOT NULL,
                    description TEXT,
                    version VARCHAR(20) DEFAULT '1.0',
                    max_approval_days INTEGER DEFAULT 30,
                    requires_hr_approval BOOLEAN DEFAULT false,
                    allow_self_approval BOOLEAN DEFAULT false,
                    approval_chain JSONB,
                    is_active BOOLEAN DEFAULT true,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """
                )
            )

            # Create indexes
            await session.execute(
                text(
                    """
                CREATE INDEX ix_workflow_definitions_id ON workflow_definitions (id);
                CREATE INDEX ix_workflow_definitions_workflow_type ON workflow_definitions (workflow_type);
            """
                )
            )

            # Create workflow_instances table
            await session.execute(
                text(
                    """
                CREATE TABLE workflow_instances (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    workflow_definition_id UUID NOT NULL REFERENCES workflow_definitions(id),
                    requester_id UUID NOT NULL REFERENCES employees(id),
                    title VARCHAR(300) NOT NULL,
                    status workflowstatus DEFAULT 'DRAFT',
                    priority VARCHAR(20) DEFAULT 'NORMAL',
                    is_urgent BOOLEAN DEFAULT false,
                    current_level INTEGER DEFAULT 1,
                    data JSONB,
                    reference_type VARCHAR(50),
                    reference_id UUID,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    submitted_at TIMESTAMP,
                    completed_at TIMESTAMP,
                    expires_at TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """
                )
            )

            # Create indexes
            await session.execute(
                text(
                    """
                CREATE INDEX ix_workflow_instances_id ON workflow_instances (id);
                CREATE INDEX ix_workflow_instances_status ON workflow_instances (status);
            """
                )
            )

            # Create approval_steps table
            await session.execute(
                text(
                    """
                CREATE TABLE approval_steps (
                    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                    workflow_instance_id UUID NOT NULL REFERENCES workflow_instances(id),
                    step_level INTEGER NOT NULL,
                    step_name VARCHAR(200) NOT NULL,
                    approver_type VARCHAR(50) NOT NULL,
                    assigned_to_id UUID REFERENCES employees(id),
                    status approvalstepstatus DEFAULT 'PENDING',
                    comments TEXT,
                    is_required BOOLEAN DEFAULT true,
                    can_delegate BOOLEAN DEFAULT true,
                    due_days INTEGER DEFAULT 7,
                    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    due_date TIMESTAMP,
                    responded_at TIMESTAMP,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """
                )
            )

            # Create indexes
            await session.execute(
                text(
                    """
                CREATE INDEX ix_approval_steps_id ON approval_steps (id);
            """
                )
            )

            await session.commit()
            print("✅ Workflow tables created successfully!")

        except Exception as e:
            await session.rollback()
            if "already exists" in str(e).lower():
                print("⚠️  Tables already exist, skipping creation")
            else:
                print(f"❌ Error creating tables: {e}")
        finally:
            break


if __name__ == "__main__":
    asyncio.run(create_workflow_tables())
