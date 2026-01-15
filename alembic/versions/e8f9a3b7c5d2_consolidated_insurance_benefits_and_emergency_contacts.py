"""consolidated_insurance_benefits_and_emergency_contacts

Revision ID: e8f9a3b7c5d2
Revises: ba5b6973422c
Create Date: 2026-01-12 13:54:00.000000

"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import src.services.encryption_service
import uuid
from datetime import datetime

# revision identifiers, used by Alembic.
revision: str = "e8f9a3b7c5d2"
down_revision: Union[str, None] = "ba5b6973422c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Consolidated migration that combines:
    - 02331c1a9ebd: Add group_term_insurance table
    - c58c0e7e858f: Alter GTI to UUID
    - d1e2f3a4b5c6: Make mobile/email nullable in GTI
    - 5e1eddf7eaaa: Create employee_benefits table
    - 515b5263a37c: Add group_mediclaim_policy table
    - c44a5f5dd66b: Add emergency_contacts table and duration field
    """
    
    # Create group_term_insurance table with UUID from the start
    op.create_table(
        "group_term_insurance",
        sa.Column("id", sa.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("emp_id", sa.UUID(), nullable=False),
        sa.Column("dependant_name", sa.String(length=255), nullable=False),
        sa.Column("relation", sa.String(length=50), nullable=False),
        sa.Column("nominee_percentage", sa.Integer(), nullable=True, default=0),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(length=10), nullable=False),
        sa.Column("mobile_no", sa.String(length=20), nullable=True),  # Already nullable
        sa.Column("email_id", sa.String(length=255), nullable=True),  # Already nullable
        sa.Column("active", sa.Boolean(), nullable=True, default=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create foreign key constraint for group_term_insurance
    op.create_foreign_key(
        "fk_group_term_insurance_emp_id",
        "group_term_insurance",
        "employees",
        ["emp_id"],
        ["id"]
    )
    
    # Create employee_benefits table
    op.create_table(
        "employee_benefits",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("policy_type", sa.String(length=50), nullable=False),
        sa.Column("min_grade_code", sa.String(length=20), nullable=True),
        sa.Column("max_grade_code", sa.String(length=20), nullable=True),
        sa.Column("grade", sa.String(length=20), nullable=True),
        sa.Column("amount", sa.Numeric(precision=15, scale=2), nullable=False),
        sa.Column("valid_from", sa.Date(), nullable=False),
        sa.Column("valid_to", sa.Date(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create group_mediclaim_policy table
    op.create_table(
        "group_mediclaim_policy",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("emp_id", sa.UUID(), nullable=False),
        sa.Column("dependant_name", sa.String(length=255), nullable=False),
        sa.Column("relation", sa.String(length=50), nullable=False),
        sa.Column("date_of_birth", sa.Date(), nullable=False),
        sa.Column("age", sa.Integer(), nullable=False),
        sa.Column("gender", sa.String(length=10), nullable=False),
        sa.Column("mobile_no", sa.String(length=20), nullable=True),
        sa.Column("email_id", sa.String(length=255), nullable=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["emp_id"],
            ["employees.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    
    # Create emergency_contacts table
    op.create_table(
        "emergency_contacts",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("emp_id", sa.UUID(), nullable=False),
        sa.Column("contact_name", sa.String(length=200), nullable=True),
        sa.Column(
            "mobile_number",
            src.services.encryption_service.EncryptedType(length=130),
            nullable=True,
        ),
        sa.Column("relation", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["emp_id"],
            ["employees.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    # Data migration from employees table to emergency_contacts table
    bind = op.get_bind()
    # Select existing emergency contact data from employees
    # Note: We move the encrypted values as-is
    employees_data = bind.execute(
        sa.text(
            "SELECT id, emergency_contact_name, emergency_contact_phone, emergency_contact_relation "
            "FROM employees WHERE emergency_contact_name IS NOT NULL"
        )
    ).fetchall()

    for emp in employees_data:
        new_id = str(uuid.uuid4())
        bind.execute(
            sa.text(
                "INSERT INTO emergency_contacts (id, emp_id, contact_name, mobile_number, relation, is_active, created_at, updated_at) "
                "VALUES (:id, :emp_id, :contact_name, :mobile_number, :relation, :is_active, :created_at, :updated_at)"
            ),
            {
                "id": new_id,
                "emp_id": emp.id,
                "contact_name": emp.emergency_contact_name,
                "mobile_number": emp.emergency_contact_phone,
                "relation": emp.emergency_contact_relation,
                "is_active": True,
                "created_at": datetime.utcnow(),
                "updated_at": datetime.utcnow(),
            },
        )

    # Add duration column to leave_applications (if it doesn't already exist)
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = [col['name'] for col in inspector.get_columns('leave_applications')]
    
    if 'duration' not in columns:
        op.add_column("leave_applications", sa.Column("duration", sa.Float(), nullable=True))



def downgrade() -> None:
    """Rollback all changes made in upgrade()"""
    
    # Remove duration column from leave_applications
    op.drop_column("leave_applications", "duration")
    
    # Drop emergency_contacts table
    op.drop_table("emergency_contacts")
    
    # Drop group_mediclaim_policy table
    op.drop_table("group_mediclaim_policy")
    
    # Drop employee_benefits table
    op.drop_table("employee_benefits")
    
    # Drop foreign key constraint from group_term_insurance
    op.drop_constraint(
        "fk_group_term_insurance_emp_id",
        "group_term_insurance",
        type_="foreignkey"
    )
    
    # Drop group_term_insurance table
    op.drop_table("group_term_insurance")
