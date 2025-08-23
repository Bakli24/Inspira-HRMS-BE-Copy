"""Create RBAC tables (simple approach)

Revision ID: 001_simple
Revises:
Create Date: 2025-07-22 16:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create all enum types using raw SQL
    op.execute(
        """
        CREATE TYPE userstatusenum AS ENUM ('ACTIVE', 'INACTIVE', 'SUSPENDED', 'PENDING');
        CREATE TYPE roletypeenum AS ENUM ('EMPLOYEE', 'TEAM_LEAD', 'MANAGER', 'DEPARTMENT_HEAD', 'HR', 'HR_MANAGER', 'ADMIN', 'SUPER_ADMIN');
        CREATE TYPE moduleenum AS ENUM ('LEAVES', 'PUNCH', 'SHIFT', 'EMPLOYEE', 'DEPARTMENT', 'PROJECT', 'REGULARIZATION', 'COMP_OFF', 'REPORTS', 'SETTINGS');
        CREATE TYPE permissionlevelenum AS ENUM ('READ', 'READ_WRITE', 'DELETE', 'APPROVE', 'ADMIN');
        CREATE TYPE permissionscopeenum AS ENUM ('SELF', 'TEAM', 'DEPARTMENT', 'ORGANIZATION', 'ALL');
        CREATE TYPE auditactionenum AS ENUM ('CREATE', 'READ', 'UPDATE', 'DELETE', 'LOGIN', 'LOGOUT', 'PERMISSION_CHECK', 'ROLE_ASSIGNED', 'ROLE_REVOKED');
        CREATE TYPE contexttypeenum AS ENUM ('DEPARTMENT', 'PROJECT', 'LOCATION', 'TIME_PERIOD');
    """
    )

    # Create departments table
    op.execute(
        """
        CREATE TABLE departments (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(200) NOT NULL,
            code VARCHAR(20) UNIQUE NOT NULL,
            description TEXT,
            parent_department_id UUID,
            department_head_id UUID,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID
        );
        CREATE INDEX ix_departments_name ON departments(name);
    """
    )

    # Create users table
    op.execute(
        """
        CREATE TABLE users (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            employee_id VARCHAR(50) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            username VARCHAR(100) UNIQUE NOT NULL,
            full_name VARCHAR(200) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            status userstatusenum DEFAULT 'ACTIVE' NOT NULL,
            department_id UUID,
            manager_id UUID,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            last_login TIMESTAMP,
            created_by UUID
        );
        CREATE INDEX ix_users_email ON users(email);
        CREATE INDEX ix_users_employee_id ON users(employee_id);
        CREATE INDEX ix_users_username ON users(username);
    """
    )

    # Add foreign key constraints
    op.execute(
        """
        ALTER TABLE users ADD CONSTRAINT fk_users_department_id FOREIGN KEY (department_id) REFERENCES departments(id);
        ALTER TABLE users ADD CONSTRAINT fk_users_manager_id FOREIGN KEY (manager_id) REFERENCES users(id);
        ALTER TABLE users ADD CONSTRAINT fk_users_created_by FOREIGN KEY (created_by) REFERENCES users(id);
        ALTER TABLE departments ADD CONSTRAINT fk_departments_department_head_id FOREIGN KEY (department_head_id) REFERENCES users(id);
        ALTER TABLE departments ADD CONSTRAINT fk_departments_created_by FOREIGN KEY (created_by) REFERENCES users(id);
        ALTER TABLE departments ADD CONSTRAINT fk_departments_parent_department_id FOREIGN KEY (parent_department_id) REFERENCES departments(id);
    """
    )

    # Create remaining RBAC tables
    op.execute(
        """
        CREATE TABLE roles (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(100) UNIQUE NOT NULL,
            display_name VARCHAR(200) NOT NULL,
            description TEXT,
            role_type roletypeenum NOT NULL,
            parent_role_id UUID,
            is_system_role BOOLEAN DEFAULT FALSE NOT NULL,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            FOREIGN KEY (parent_role_id) REFERENCES roles(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        );
        CREATE INDEX ix_roles_name ON roles(name);
    """
    )

    op.execute(
        """
        CREATE TABLE permissions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            name VARCHAR(100) UNIQUE NOT NULL,
            display_name VARCHAR(200) NOT NULL,
            description TEXT,
            module moduleenum NOT NULL,
            action permissionlevelenum NOT NULL,
            scope permissionscopeenum NOT NULL,
            resource_type VARCHAR(50),
            resource_id VARCHAR(100),
            is_system_permission BOOLEAN DEFAULT FALSE NOT NULL,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            CONSTRAINT _permission_unique UNIQUE (module, action, scope, resource_type, resource_id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        );
        CREATE INDEX ix_permissions_name ON permissions(name);
        CREATE INDEX ix_permissions_module ON permissions(module);
        CREATE INDEX ix_permission_module_action ON permissions(module, action);
        CREATE INDEX ix_permission_scope ON permissions(scope);
    """
    )

    op.execute(
        """
        CREATE TABLE user_roles (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL,
            role_id UUID NOT NULL,
            context_type contexttypeenum,
            context_id VARCHAR(100),
            effective_from TIMESTAMP,
            effective_to TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            is_primary BOOLEAN DEFAULT FALSE NOT NULL,
            assigned_at TIMESTAMP DEFAULT NOW() NOT NULL,
            assigned_by UUID,
            revoked_at TIMESTAMP,
            revoked_by UUID,
            CONSTRAINT _user_role_context_unique UNIQUE (user_id, role_id, context_type, context_id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (role_id) REFERENCES roles(id),
            FOREIGN KEY (assigned_by) REFERENCES users(id),
            FOREIGN KEY (revoked_by) REFERENCES users(id)
        );
        CREATE INDEX ix_user_role_active ON user_roles(user_id, is_active);
        CREATE INDEX ix_user_role_context ON user_roles(context_type, context_id);
    """
    )

    op.execute(
        """
        CREATE TABLE role_permissions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            role_id UUID NOT NULL,
            permission_id UUID NOT NULL,
            is_granted BOOLEAN DEFAULT TRUE NOT NULL,
            is_inherited BOOLEAN DEFAULT FALSE NOT NULL,
            context_restrictions TEXT,
            effective_from TIMESTAMP,
            effective_to TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            CONSTRAINT _role_permission_unique UNIQUE (role_id, permission_id),
            FOREIGN KEY (role_id) REFERENCES roles(id),
            FOREIGN KEY (permission_id) REFERENCES permissions(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        );
        CREATE INDEX ix_role_permission_active ON role_permissions(role_id, is_active);
        CREATE INDEX ix_role_permission_granted ON role_permissions(is_granted);
    """
    )

    op.execute(
        """
        CREATE TABLE resource_permissions (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID NOT NULL,
            permission_id UUID NOT NULL,
            resource_type VARCHAR(50) NOT NULL,
            resource_id VARCHAR(100) NOT NULL,
            is_granted BOOLEAN DEFAULT TRUE NOT NULL,
            conditions TEXT,
            effective_from TIMESTAMP,
            effective_to TIMESTAMP,
            is_active BOOLEAN DEFAULT TRUE NOT NULL,
            created_at TIMESTAMP DEFAULT NOW() NOT NULL,
            updated_at TIMESTAMP DEFAULT NOW() NOT NULL,
            created_by UUID,
            CONSTRAINT _resource_permission_unique UNIQUE (user_id, permission_id, resource_type, resource_id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (permission_id) REFERENCES permissions(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        );
        CREATE INDEX ix_resource_permission_type ON resource_permissions(resource_type, resource_id);
        CREATE INDEX ix_resource_permission_user ON resource_permissions(user_id, is_active);
    """
    )

    op.execute(
        """
        CREATE TABLE audit_logs (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            user_id UUID,
            action auditactionenum NOT NULL,
            resource_type VARCHAR(50),
            resource_id VARCHAR(100),
            module moduleenum,
            permission_checked VARCHAR(200),
            result VARCHAR(20),
            details TEXT,
            ip_address VARCHAR(45),
            user_agent VARCHAR(500),
            timestamp TIMESTAMP DEFAULT NOW() NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE INDEX ix_audit_logs_action ON audit_logs(action);
        CREATE INDEX ix_audit_logs_timestamp ON audit_logs(timestamp);
        CREATE INDEX ix_audit_log_user_action ON audit_logs(user_id, action);
        CREATE INDEX ix_audit_log_resource ON audit_logs(resource_type, resource_id);
    """
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.execute("DROP TABLE IF EXISTS audit_logs CASCADE;")
    op.execute("DROP TABLE IF EXISTS resource_permissions CASCADE;")
    op.execute("DROP TABLE IF EXISTS role_permissions CASCADE;")
    op.execute("DROP TABLE IF EXISTS user_roles CASCADE;")
    op.execute("DROP TABLE IF EXISTS permissions CASCADE;")
    op.execute("DROP TABLE IF EXISTS roles CASCADE;")
    op.execute("DROP TABLE IF EXISTS users CASCADE;")
    op.execute("DROP TABLE IF EXISTS departments CASCADE;")

    # Drop enum types
    op.execute(
        """
        DROP TYPE IF EXISTS contexttypeenum;
        DROP TYPE IF EXISTS auditactionenum;
        DROP TYPE IF EXISTS permissionscopeenum;
        DROP TYPE IF EXISTS permissionlevelenum;
        DROP TYPE IF EXISTS moduleenum;
        DROP TYPE IF EXISTS roletypeenum;
        DROP TYPE IF EXISTS userstatusenum;
    """
    )
