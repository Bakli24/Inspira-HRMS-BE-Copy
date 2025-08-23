"""Add leave management tables (Holiday, LeaveBalance, LeaveApplication) - Manual

Revision ID: leave_module_manual
Revises: bcc6b0983d49
Create Date: 2025-07-24 23:50:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "leave_module_manual"
down_revision: Union[str, None] = "bcc6b0983d49"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE holidaytype AS ENUM ('ALL', 'OPTIONAL')")
    op.execute(
        "CREATE TYPE leavetype AS ENUM ('ANNUAL', 'SICK', 'MATERNITY', 'PATERNITY', 'EMERGENCY', 'UNPAID', 'COMP_OFF', 'OTHER')"
    )
    op.execute(
        "CREATE TYPE leavestatus AS ENUM ('PENDING', 'APPROVED', 'REJECTED', 'CANCELLED', 'WITHDRAWN')"
    )

    # Create holidays table
    op.create_table(
        "holidays",
        sa.Column("holiday_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("holiday_date", sa.Date(), nullable=False),
        sa.Column("type", postgresql.ENUM("ALL", "OPTIONAL", name="holidaytype"), nullable=False),
        sa.Column("location_id", sa.UUID(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("is_recurring", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.Column("created_by_id", sa.UUID(), nullable=True),
        sa.Column("updated_by_id", sa.UUID(), nullable=True),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"]),
        sa.ForeignKeyConstraint(["created_by_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["updated_by_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("holiday_id"),
    )

    # Create indexes for holidays
    op.create_index("ix_holidays_name", "holidays", ["name"])
    op.create_index("ix_holidays_holiday_date", "holidays", ["holiday_date"])
    op.create_index("ix_holidays_type", "holidays", ["type"])
    op.create_index("ix_holidays_location_id", "holidays", ["location_id"])
    op.create_index("ix_holidays_is_active", "holidays", ["is_active"])
    op.create_index("ix_holidays_date_location", "holidays", ["holiday_date", "location_id"])
    op.create_index("ix_holidays_type_active", "holidays", ["type", "is_active"])
    op.create_index("ix_holidays_date_active", "holidays", ["holiday_date", "is_active"])

    # Create leave_balances table
    op.create_table(
        "leave_balances",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column(
            "leave_type",
            postgresql.ENUM(
                "ANNUAL",
                "SICK",
                "MATERNITY",
                "PATERNITY",
                "EMERGENCY",
                "UNPAID",
                "COMP_OFF",
                "OTHER",
                name="leavetype",
            ),
            nullable=False,
        ),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("total_entitled", sa.Float(), nullable=True),
        sa.Column("used", sa.Float(), nullable=True),
        sa.Column("available", sa.Float(), nullable=True),
        sa.Column("carried_forward", sa.Float(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes for leave_balances
    op.create_index("ix_leave_balances_employee_id", "leave_balances", ["employee_id"])
    op.create_index("ix_leave_balances_leave_type", "leave_balances", ["leave_type"])
    op.create_index("ix_leave_balances_year", "leave_balances", ["year"])
    op.create_index("ix_leave_balances_is_active", "leave_balances", ["is_active"])
    op.create_index("ix_leave_balances_employee_year", "leave_balances", ["employee_id", "year"])
    op.create_index("ix_leave_balances_type_year", "leave_balances", ["leave_type", "year"])
    op.create_index(
        "ix_leave_balances_unique",
        "leave_balances",
        ["employee_id", "leave_type", "year"],
        unique=True,
    )

    # Create leave_applications table
    op.create_table(
        "leave_applications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("employee_id", sa.UUID(), nullable=False),
        sa.Column(
            "leave_type",
            postgresql.ENUM(
                "ANNUAL",
                "SICK",
                "MATERNITY",
                "PATERNITY",
                "EMERGENCY",
                "UNPAID",
                "COMP_OFF",
                "OTHER",
                name="leavetype",
            ),
            nullable=False,
        ),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("total_days", sa.Float(), nullable=False),
        sa.Column("working_days", sa.Float(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("emergency_contact", sa.String(length=255), nullable=True),
        sa.Column("supporting_documents", sa.Text(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM(
                "PENDING", "APPROVED", "REJECTED", "CANCELLED", "WITHDRAWN", name="leavestatus"
            ),
            nullable=False,
        ),
        sa.Column("applied_on", sa.DateTime(), nullable=False),
        sa.Column("reviewed_by_id", sa.UUID(), nullable=True),
        sa.Column("reviewed_on", sa.DateTime(), nullable=True),
        sa.Column("reviewer_comments", sa.Text(), nullable=True),
        sa.Column("hr_approved_by_id", sa.UUID(), nullable=True),
        sa.Column("hr_approved_on", sa.DateTime(), nullable=True),
        sa.Column("hr_comments", sa.Text(), nullable=True),
        sa.Column("is_half_day", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["reviewed_by_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["hr_approved_by_id"], ["employees.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    # Create indexes for leave_applications
    op.create_index("ix_leave_applications_employee_id", "leave_applications", ["employee_id"])
    op.create_index("ix_leave_applications_leave_type", "leave_applications", ["leave_type"])
    op.create_index("ix_leave_applications_start_date", "leave_applications", ["start_date"])
    op.create_index("ix_leave_applications_end_date", "leave_applications", ["end_date"])
    op.create_index("ix_leave_applications_status", "leave_applications", ["status"])
    op.create_index("ix_leave_applications_is_active", "leave_applications", ["is_active"])
    op.create_index(
        "ix_leave_applications_employee_dates",
        "leave_applications",
        ["employee_id", "start_date", "end_date"],
    )
    op.create_index(
        "ix_leave_applications_status_date", "leave_applications", ["status", "applied_on"]
    )
    op.create_index(
        "ix_leave_applications_type_status", "leave_applications", ["leave_type", "status"]
    )
    op.create_index(
        "ix_leave_applications_date_range", "leave_applications", ["start_date", "end_date"]
    )


def downgrade() -> None:
    # Drop leave_applications table and indexes
    op.drop_index("ix_leave_applications_date_range", "leave_applications")
    op.drop_index("ix_leave_applications_type_status", "leave_applications")
    op.drop_index("ix_leave_applications_status_date", "leave_applications")
    op.drop_index("ix_leave_applications_employee_dates", "leave_applications")
    op.drop_index("ix_leave_applications_is_active", "leave_applications")
    op.drop_index("ix_leave_applications_status", "leave_applications")
    op.drop_index("ix_leave_applications_end_date", "leave_applications")
    op.drop_index("ix_leave_applications_start_date", "leave_applications")
    op.drop_index("ix_leave_applications_leave_type", "leave_applications")
    op.drop_index("ix_leave_applications_employee_id", "leave_applications")
    op.drop_table("leave_applications")

    # Drop leave_balances table and indexes
    op.drop_index("ix_leave_balances_unique", "leave_balances")
    op.drop_index("ix_leave_balances_type_year", "leave_balances")
    op.drop_index("ix_leave_balances_employee_year", "leave_balances")
    op.drop_index("ix_leave_balances_is_active", "leave_balances")
    op.drop_index("ix_leave_balances_year", "leave_balances")
    op.drop_index("ix_leave_balances_leave_type", "leave_balances")
    op.drop_index("ix_leave_balances_employee_id", "leave_balances")
    op.drop_table("leave_balances")

    # Drop holidays table and indexes
    op.drop_index("ix_holidays_date_active", "holidays")
    op.drop_index("ix_holidays_type_active", "holidays")
    op.drop_index("ix_holidays_date_location", "holidays")
    op.drop_index("ix_holidays_is_active", "holidays")
    op.drop_index("ix_holidays_location_id", "holidays")
    op.drop_index("ix_holidays_type", "holidays")
    op.drop_index("ix_holidays_holiday_date", "holidays")
    op.drop_index("ix_holidays_name", "holidays")
    op.drop_table("holidays")

    # Drop enum types
    op.execute("DROP TYPE leavestatus")
    op.execute("DROP TYPE leavetype")
    op.execute("DROP TYPE holidaytype")
