"""make mobile_no and email_id nullable in group_term_insurance

Revision ID: d1e2f3a4b5c6
Revises: c58c0e7e858f
Create Date: 2025-11-26 15:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "d1e2f3a4b5c6"
down_revision: Union[str, None] = "c58c0e7e858f"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Make mobile_no and email_id nullable
    op.alter_column('group_term_insurance', 'mobile_no',
               existing_type=sa.VARCHAR(length=20),
               nullable=True)
    op.alter_column('group_term_insurance', 'email_id',
               existing_type=sa.VARCHAR(length=255),
               nullable=True)


def downgrade() -> None:
    # Revert to non-nullable (this might fail if there are NULL values)
    op.alter_column('group_term_insurance', 'email_id',
               existing_type=sa.VARCHAR(length=255),
               nullable=False)
    op.alter_column('group_term_insurance', 'mobile_no',
               existing_type=sa.VARCHAR(length=20),
               nullable=False)
