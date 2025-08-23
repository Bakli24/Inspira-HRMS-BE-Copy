"""Drop legacy users table - using unified Employee model

Revision ID: ff0340ea493c
Revises: f86bb56004e1
Create Date: 2025-07-23 10:43:18.767986

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "ff0340ea493c"
down_revision: Union[str, None] = "f86bb56004e1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Drop legacy user_roles table as it's replaced by employee_roles
    # (users table was already dropped during the unified migration)

    # Check if table exists before dropping
    connection = op.get_bind()
    result = connection.execute(
        sa.text(
            """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_schema = 'public'
            AND table_name = 'user_roles'
        );
    """
        )
    )
    table_exists = result.scalar()

    if table_exists:
        op.drop_table("user_roles")


def downgrade() -> None:
    # Note: This downgrade would require recreating the User model and splitting data
    # which is complex and not recommended. The unified model is the way forward.
    pass
