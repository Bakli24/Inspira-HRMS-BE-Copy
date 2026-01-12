"""add_group_term_insurance_table

Revision ID: 02331c1a9ebd
Revises: c3ab61e6c4c1
Create Date: 2025-11-24 15:55:16.162024

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "02331c1a9ebd"
down_revision: Union[str, None] = "ba5b6973422c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "group_term_insurance",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("emp_id", sa.String(length=50), nullable=False),
        sa.Column("dependant_name", sa.String(length=255), nullable=False),
        sa.Column("relation", sa.String(length=50), nullable=False),
        sa.Column("nominee_percentage", sa.Integer(), nullable=True, default=0),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(length=10), nullable=False),
        sa.Column("mobile_no", sa.String(length=20), nullable=True),
        sa.Column("email_id", sa.String(length=255), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=True, default=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("group_term_insurance")
