"""Add employee models (simple SQL approach)

Revision ID: 002_simple
Revises: 001
Create Date: 2025-07-22 16:15:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create employee-specific enum types using raw SQL
    op.execute(
        """
        CREATE TYPE employeestatusenum AS ENUM ('ACTIVE', 'INACTIVE', 'TERMINATED', 'ON_LEAVE', 'PROBATION');
        CREATE TYPE employmenttypeenum AS ENUM ('FULL_TIME', 'PART_TIME', 'CONTRACT', 'INTERN', 'CONSULTANT');
        CREATE TYPE genderenum AS ENUM ('MALE', 'FEMALE', 'OTHER', 'PREFER_NOT_TO_SAY');
        CREATE TYPE maritalstatusenum AS ENUM ('SINGLE', 'MARRIED', 'DIVORCED', 'WIDOWED', 'OTHER');
        CREATE TYPE projectstatusenum AS ENUM ('ACTIVE', 'COMPLETED', 'ON_HOLD', 'CANCELLED', 'PLANNING');
        CREATE TYPE gradelevelenum AS ENUM ('TRAINEE', 'JUNIOR', 'SENIOR', 'LEAD', 'PRINCIPAL', 'ARCHITECT', 'DIRECTOR', 'VP');
        CREATE TYPE locationtypeenum AS ENUM ('HEADQUARTERS', 'BRANCH_OFFICE', 'REMOTE_OFFICE', 'CLIENT_SITE', 'HOME_OFFICE');
    """
    )

    # Create countries table
    op.execute(
        """
        CREATE TABLE countries (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(100) NOT NULL,
            iso_code_2 VARCHAR(2) UNIQUE NOT NULL,
            iso_code_3 VARCHAR(3) UNIQUE NOT NULL,
            phone_code VARCHAR(10) NOT NULL,
            currency_code VARCHAR(3),
            currency_symbol VARCHAR(5),
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID
        );
        CREATE INDEX ix_countries_name ON countries(name);
    """
    )

    # Create locations table
    op.execute(
        """
        CREATE TABLE locations (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(200) NOT NULL,
            location_code VARCHAR(20) UNIQUE NOT NULL,
            location_type locationtypeenum NOT NULL,
            address_line1 VARCHAR(255) NOT NULL,
            address_line2 VARCHAR(255),
            city VARCHAR(100) NOT NULL,
            state VARCHAR(100) NOT NULL,
            postal_code VARCHAR(20) NOT NULL,
            country_id UUID NOT NULL,
            latitude NUMERIC(10,8),
            longitude NUMERIC(11,8),
            phone VARCHAR(20),
            email VARCHAR(255),
            timezone VARCHAR(50),
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            capacity INTEGER,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            FOREIGN KEY (country_id) REFERENCES countries(id)
        );
        CREATE INDEX ix_locations_name ON locations(name);
    """
    )

    # Create grades table
    op.execute(
        """
        CREATE TABLE grades (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(100) NOT NULL,
            code VARCHAR(20) UNIQUE NOT NULL,
            level gradelevelenum NOT NULL,
            description TEXT,
            min_salary NUMERIC(15,2),
            max_salary NUMERIC(15,2),
            currency VARCHAR(3) DEFAULT 'USD',
            parent_grade_id UUID,
            sort_order INTEGER DEFAULT 0 NOT NULL,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            FOREIGN KEY (parent_grade_id) REFERENCES grades(id)
        );
        CREATE INDEX ix_grades_name ON grades(name);
    """
    )

    # Create projects table
    op.execute(
        """
        CREATE TABLE projects (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(255) NOT NULL,
            project_code VARCHAR(50) UNIQUE NOT NULL,
            description TEXT,
            client_name VARCHAR(255) NOT NULL,
            client_contact_email VARCHAR(255),
            client_contact_phone VARCHAR(20),
            domain VARCHAR(100),
            start_date DATE NOT NULL,
            planned_end_date DATE,
            actual_end_date DATE,
            project_manager_id UUID,
            technical_lead_id UUID,
            presales_id UUID,
            sales_id UUID,
            delivery_head_id UUID,
            location_id UUID,
            status projectstatusenum DEFAULT 'PLANNING' NOT NULL,
            sow_document_url VARCHAR(500),
            contract_value NUMERIC(15,2),
            currency VARCHAR(3) DEFAULT 'USD' NOT NULL,
            planned_team_size INTEGER,
            current_team_size INTEGER DEFAULT 0 NOT NULL,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            is_billable BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            FOREIGN KEY (location_id) REFERENCES locations(id)
        );
        CREATE INDEX ix_projects_name ON projects(name);
    """
    )

    # Create employees table
    op.execute(
        """
        CREATE TABLE employees (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id VARCHAR(50) UNIQUE NOT NULL,
            employee_number VARCHAR(20) UNIQUE,
            title VARCHAR(10),
            first_name VARCHAR(100) NOT NULL,
            middle_name VARCHAR(100),
            last_name VARCHAR(100) NOT NULL,
            suffix VARCHAR(10),
            preferred_name VARCHAR(100),
            email VARCHAR(255) UNIQUE NOT NULL,
            personal_email VARCHAR(255),
            phone VARCHAR(20),
            mobile VARCHAR(20),
            emergency_contact_name VARCHAR(200),
            emergency_contact_phone VARCHAR(20),
            emergency_contact_relation VARCHAR(50),
            username VARCHAR(100) UNIQUE NOT NULL,
            password_hash VARCHAR(255),
            is_password_set BOOLEAN DEFAULT FALSE NOT NULL,
            password_reset_token VARCHAR(255),
            password_reset_expires TIMESTAMP,
            last_login TIMESTAMP,
            login_attempts INTEGER DEFAULT 0 NOT NULL,
            is_locked BOOLEAN DEFAULT FALSE NOT NULL,
            date_of_birth DATE,
            gender genderenum,
            marital_status maritalstatusenum,
            nationality VARCHAR(100),
            date_joined DATE NOT NULL,
            date_of_confirmation DATE,
            employment_type employmenttypeenum DEFAULT 'FULL_TIME' NOT NULL,
            status employeestatusenum DEFAULT 'ACTIVE' NOT NULL,
            termination_date DATE,
            termination_reason TEXT,
            notice_period_days INTEGER DEFAULT 30 NOT NULL,
            department_id UUID,
            grade_id UUID,
            base_location_id UUID,
            current_project_id UUID,
            manager_l1_id UUID,
            manager_l2_id UUID,
            hr_partner_id UUID,
            job_title VARCHAR(200),
            job_description TEXT,
            skills TEXT,
            certifications TEXT,
            is_remote_eligible BOOLEAN DEFAULT FALSE NOT NULL,
            work_from_home_days INTEGER DEFAULT 0 NOT NULL,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            is_admin BOOLEAN DEFAULT FALSE NOT NULL,
            is_hr BOOLEAN DEFAULT FALSE NOT NULL,
            is_manager BOOLEAN DEFAULT FALSE NOT NULL,
            bio TEXT,
            profile_picture_url VARCHAR(500),
            linkedin_url VARCHAR(500),
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            FOREIGN KEY (base_location_id) REFERENCES locations(id),
            FOREIGN KEY (current_project_id) REFERENCES projects(id),
            FOREIGN KEY (department_id) REFERENCES departments(id),
            FOREIGN KEY (grade_id) REFERENCES grades(id),
            FOREIGN KEY (hr_partner_id) REFERENCES employees(id),
            FOREIGN KEY (manager_l1_id) REFERENCES employees(id),
            FOREIGN KEY (manager_l2_id) REFERENCES employees(id),
            FOREIGN KEY (created_by) REFERENCES employees(id)
        );
        CREATE INDEX ix_employees_email ON employees(email);
        CREATE INDEX ix_employees_employee_id ON employees(employee_id);
        CREATE INDEX ix_employees_username ON employees(username);
        CREATE INDEX ix_employee_full_name ON employees(first_name, last_name);
        CREATE INDEX ix_employee_status ON employees(status);
        CREATE INDEX ix_employee_department ON employees(department_id);
        CREATE INDEX ix_employee_manager ON employees(manager_l1_id);
        CREATE INDEX ix_employee_date_joined ON employees(date_joined);
    """
    )

    # Add remaining foreign key constraints after all tables are created
    op.execute(
        """
        ALTER TABLE countries ADD CONSTRAINT fk_countries_created_by FOREIGN KEY (created_by) REFERENCES employees(id);
        ALTER TABLE locations ADD CONSTRAINT fk_locations_created_by FOREIGN KEY (created_by) REFERENCES employees(id);
        ALTER TABLE grades ADD CONSTRAINT fk_grades_created_by FOREIGN KEY (created_by) REFERENCES employees(id);
        ALTER TABLE projects ADD CONSTRAINT fk_projects_created_by FOREIGN KEY (created_by) REFERENCES employees(id);
        ALTER TABLE projects ADD CONSTRAINT fk_projects_project_manager FOREIGN KEY (project_manager_id) REFERENCES employees(id);
        ALTER TABLE projects ADD CONSTRAINT fk_projects_technical_lead FOREIGN KEY (technical_lead_id) REFERENCES employees(id);
        ALTER TABLE projects ADD CONSTRAINT fk_projects_presales FOREIGN KEY (presales_id) REFERENCES employees(id);
        ALTER TABLE projects ADD CONSTRAINT fk_projects_sales FOREIGN KEY (sales_id) REFERENCES employees(id);
        ALTER TABLE projects ADD CONSTRAINT fk_projects_delivery_head FOREIGN KEY (delivery_head_id) REFERENCES employees(id);
    """
    )


def downgrade() -> None:
    # Drop foreign key constraints first
    op.execute(
        """
        ALTER TABLE projects DROP CONSTRAINT IF EXISTS fk_projects_delivery_head;
        ALTER TABLE projects DROP CONSTRAINT IF EXISTS fk_projects_sales;
        ALTER TABLE projects DROP CONSTRAINT IF EXISTS fk_projects_presales;
        ALTER TABLE projects DROP CONSTRAINT IF EXISTS fk_projects_technical_lead;
        ALTER TABLE projects DROP CONSTRAINT IF EXISTS fk_projects_project_manager;
        ALTER TABLE projects DROP CONSTRAINT IF EXISTS fk_projects_created_by;
        ALTER TABLE grades DROP CONSTRAINT IF EXISTS fk_grades_created_by;
        ALTER TABLE locations DROP CONSTRAINT IF EXISTS fk_locations_created_by;
        ALTER TABLE countries DROP CONSTRAINT IF EXISTS fk_countries_created_by;
    """
    )

    # Drop tables in reverse order
    op.execute("DROP TABLE IF EXISTS employees CASCADE;")
    op.execute("DROP TABLE IF EXISTS projects CASCADE;")
    op.execute("DROP TABLE IF EXISTS grades CASCADE;")
    op.execute("DROP TABLE IF EXISTS locations CASCADE;")
    op.execute("DROP TABLE IF EXISTS countries CASCADE;")

    # Drop enum types
    op.execute(
        """
        DROP TYPE IF EXISTS locationtypeenum;
        DROP TYPE IF EXISTS gradelevelenum;
        DROP TYPE IF EXISTS projectstatusenum;
        DROP TYPE IF EXISTS maritalstatusenum;
        DROP TYPE IF EXISTS genderenum;
        DROP TYPE IF EXISTS employmenttypeenum;
        DROP TYPE IF EXISTS employeestatusenum;
    """
    )
