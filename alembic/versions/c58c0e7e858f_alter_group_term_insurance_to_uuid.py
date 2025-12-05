"""alter_group_term_insurance_to_uuid

Revision ID: c58c0e7e858f
Revises: 02331c1a9ebd
Create Date: 2025-11-24 16:18:02.860932

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "c58c0e7e858f"
down_revision: Union[str, None] = "02331c1a9ebd"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Alter id column from INTEGER to UUID
    # First drop the default value (sequence) which causes the cast error
    op.alter_column("group_term_insurance", "id", server_default=None)
    
    op.alter_column(
        "group_term_insurance",
        "id",
        existing_type=sa.INTEGER(),
        type_=sa.UUID(),
        existing_nullable=False,
        postgresql_using="gen_random_uuid()",
        server_default=sa.text("gen_random_uuid()"),
    )
    
    # Drop old indexes first
    op.drop_index(op.f("idx_active"), table_name="group_term_insurance")
    op.drop_index(op.f("idx_emp_id"), table_name="group_term_insurance")
    
    # Handle emp_id migration with data mapping
    # 1. Add temporary UUID column
    op.add_column("group_term_insurance", sa.Column("emp_uuid", sa.UUID(), nullable=True))
    
    # 2. Populate temporary column using join with employees table
    op.execute("""
        UPDATE group_term_insurance gti
        SET emp_uuid = e.id
        FROM employees e
        WHERE gti.emp_id = e.employee_id
    """)
    
    # 3. Drop the old string column
    op.drop_column("group_term_insurance", "emp_id")
    
    # 4. Rename temporary column to emp_id and make it non-nullable
    op.alter_column("group_term_insurance", "emp_uuid", new_column_name="emp_id", nullable=False)
    
    # Create foreign key constraint to employees table
    op.create_foreign_key(
        "fk_group_term_insurance_emp_id",
        "group_term_insurance",
        "employees",
        ["emp_id"],
        ["id"]
    )


def downgrade() -> None:
    # Drop foreign key constraint
    op.drop_constraint(
        "fk_group_term_insurance_emp_id",
        "group_term_insurance",
        type_="foreignkey"
    )
    
    # Revert emp_id column from UUID to VARCHAR
    # 1. Add temporary VARCHAR column
    op.add_column("group_term_insurance", sa.Column("emp_str", sa.VARCHAR(length=50), nullable=True))
    
    # 2. Populate temporary column
    op.execute("""
        UPDATE group_term_insurance gti
        SET emp_str = e.employee_id
        FROM employees e
        WHERE gti.emp_id = e.id
    """)
    
    # 3. Drop the UUID column
    op.drop_column("group_term_insurance", "emp_id")
    
    # 4. Rename temporary column
    op.alter_column("group_term_insurance", "emp_str", new_column_name="emp_id", nullable=False)
    
    # Recreate old indexes
    op.create_index(
        op.f("idx_emp_id"), "group_term_insurance", ["emp_id"], unique=False
    )
    op.create_index(
        op.f("idx_active"), "group_term_insurance", ["active"], unique=False
    )
    
    # Revert id column from UUID to INTEGER
    # Note: This is destructive if IDs are not integers anymore
    op.alter_column(
        "group_term_insurance",
        "id",
        existing_type=sa.UUID(),
        type_=sa.INTEGER(),
        existing_nullable=False,
        postgresql_using="NULL", # Cannot convert random UUID to Integer safely
    )
    # Restore sequence default (best effort)
    op.execute("CREATE SEQUENCE IF NOT EXISTS group_term_insurance_id_seq")
    op.alter_column("group_term_insurance", "id", server_default=sa.text("nextval('group_term_insurance_id_seq')"))
