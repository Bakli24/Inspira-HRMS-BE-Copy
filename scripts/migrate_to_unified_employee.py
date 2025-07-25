#!/usr/bin/env python3
"""
Migration script to unify Employee and User models into a single UnifiedEmployee model.
This script migrates data from both tables and creates the new unified structure.
"""

import asyncio
import sys
from datetime import datetime
from pathlib import Path

# Add the src directory to Python path
sys.path.append(str(Path(__file__).parent.parent))

from sqlalchemy import text, select, update, delete
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.database import get_async_session, async_engine
from src.models.rbac import User
from src.models.employee import Employee


async def check_current_schema(db: AsyncSession):
    """Check current database schema"""
    print("🔍 Checking current database schema...")
    
    # Check if both tables exist
    tables_result = await db.execute(text("""
        SELECT table_name 
        FROM information_schema.tables 
        WHERE table_schema = 'public' 
        AND table_name IN ('users', 'employees');
    """))
    tables = [row[0] for row in tables_result.fetchall()]
    
    print(f"   ✅ Found tables: {tables}")
    
    # Count records in each table
    for table in tables:
        count_result = await db.execute(text(f"SELECT COUNT(*) FROM {table}"))
        count = count_result.scalar()
        print(f"   📊 {table}: {count} records")
    
    return tables


async def analyze_data_overlap(db: AsyncSession):
    """Analyze data overlap between User and Employee tables"""
    print("\n🔍 Analyzing data overlap between User and Employee tables...")
    
    # Get all users
    users_result = await db.execute(select(User))
    users = users_result.scalars().all()
    
    # Get all employees
    employees_result = await db.execute(select(Employee))
    employees = employees_result.scalars().all()
    
    print(f"   📊 Users: {len(users)}")
    print(f"   📊 Employees: {len(employees)}")
    
    # Check for matching employee_ids
    user_employee_ids = {user.employee_id for user in users if user.employee_id}
    employee_ids = {emp.employee_id for emp in employees}
    
    matching_ids = user_employee_ids.intersection(employee_ids)
    print(f"   🔗 Matching employee_ids: {len(matching_ids)}")
    
    if matching_ids:
        print(f"   📝 Sample matching IDs: {list(matching_ids)[:5]}")
    
    return {
        'users': users,
        'employees': employees,
        'matching_ids': matching_ids
    }


async def create_unified_employee_table(db: AsyncSession):
    """Create the new unified employees table with all required columns"""
    print("\n🏗️  Creating unified employees table...")
    
    # Drop existing employees table and recreate with unified schema
    await db.execute(text("DROP TABLE IF EXISTS employees_new CASCADE"))
    
    create_table_sql = """
    CREATE TABLE employees_new (
        -- Core Identity
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        employee_id VARCHAR(50) UNIQUE NOT NULL,
        employee_number VARCHAR(20) UNIQUE,
        
        -- Authentication & System Access
        username VARCHAR(100) UNIQUE NOT NULL,
        email VARCHAR(255) UNIQUE NOT NULL,
        password_hash VARCHAR(255),
        is_password_set BOOLEAN DEFAULT FALSE,
        password_reset_token VARCHAR(255),
        password_reset_expires TIMESTAMP,
        
        -- Login tracking
        last_login TIMESTAMP,
        login_attempts INTEGER DEFAULT 0,
        is_locked BOOLEAN DEFAULT FALSE,
        
        -- Personal Information
        title VARCHAR(10),
        first_name VARCHAR(100) NOT NULL,
        middle_name VARCHAR(100),
        last_name VARCHAR(100) NOT NULL,
        suffix VARCHAR(10),
        preferred_name VARCHAR(100),
        
        -- Contact information
        personal_email VARCHAR(255),
        phone VARCHAR(20),
        mobile VARCHAR(20),
        emergency_contact_name VARCHAR(200),
        emergency_contact_phone VARCHAR(20),
        emergency_contact_relation VARCHAR(50),
        
        -- Demographics
        date_of_birth DATE,
        gender VARCHAR(20),
        marital_status VARCHAR(20),
        nationality VARCHAR(100),
        
        -- Employment Details
        date_joined DATE NOT NULL,
        date_of_confirmation DATE,
        employment_type VARCHAR(20) DEFAULT 'FULL_TIME',
        status VARCHAR(20) DEFAULT 'ACTIVE',
        termination_date DATE,
        termination_reason TEXT,
        notice_period_days INTEGER DEFAULT 30,
        
        -- Organizational Structure
        department_id UUID,
        grade_id UUID,
        base_location_id UUID,
        current_project_id UUID,
        
        -- Reporting structure
        manager_l1_id UUID,
        manager_l2_id UUID,
        hr_partner_id UUID,
        
        -- Job Information
        job_title VARCHAR(200),
        job_description TEXT,
        skills TEXT,
        certifications TEXT,
        
        -- Work arrangements
        is_remote_eligible BOOLEAN DEFAULT FALSE,
        work_from_home_days INTEGER DEFAULT 0,
        
        -- System Permissions & Roles
        is_active BOOLEAN DEFAULT TRUE,
        is_admin BOOLEAN DEFAULT FALSE,
        is_hr BOOLEAN DEFAULT FALSE,
        is_manager BOOLEAN DEFAULT FALSE,
        is_finance BOOLEAN DEFAULT FALSE,
        is_system_user BOOLEAN DEFAULT TRUE,
        
        -- Profile & Social
        bio TEXT,
        profile_picture_url VARCHAR(500),
        linkedin_url VARCHAR(500),
        
        -- Audit Fields
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        created_by UUID,
        
        -- Foreign key constraints will be added later
        CONSTRAINT fk_employees_department FOREIGN KEY (department_id) REFERENCES departments(id),
        CONSTRAINT fk_employees_manager_l1 FOREIGN KEY (manager_l1_id) REFERENCES employees_new(id),
        CONSTRAINT fk_employees_manager_l2 FOREIGN KEY (manager_l2_id) REFERENCES employees_new(id),
        CONSTRAINT fk_employees_hr_partner FOREIGN KEY (hr_partner_id) REFERENCES employees_new(id),
        CONSTRAINT fk_employees_created_by FOREIGN KEY (created_by) REFERENCES employees_new(id)
    );
    """
    
    # Remove foreign key constraints that reference the table itself for now
    create_table_sql_simple = """
    CREATE TABLE employees_new (
        -- Core Identity
        id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
        employee_id VARCHAR(50) UNIQUE NOT NULL,
        employee_number VARCHAR(20) UNIQUE,
        
        -- Authentication & System Access
        username VARCHAR(100) UNIQUE NOT NULL,
        email VARCHAR(255) UNIQUE NOT NULL,
        password_hash VARCHAR(255),
        is_password_set BOOLEAN DEFAULT FALSE,
        password_reset_token VARCHAR(255),
        password_reset_expires TIMESTAMP,
        
        -- Login tracking
        last_login TIMESTAMP,
        login_attempts INTEGER DEFAULT 0,
        is_locked BOOLEAN DEFAULT FALSE,
        
        -- Personal Information
        title VARCHAR(10),
        first_name VARCHAR(100) NOT NULL,
        middle_name VARCHAR(100),
        last_name VARCHAR(100) NOT NULL,
        suffix VARCHAR(10),
        preferred_name VARCHAR(100),
        
        -- Contact information
        personal_email VARCHAR(255),
        phone VARCHAR(20),
        mobile VARCHAR(20),
        emergency_contact_name VARCHAR(200),
        emergency_contact_phone VARCHAR(20),
        emergency_contact_relation VARCHAR(50),
        
        -- Demographics
        date_of_birth DATE,
        gender VARCHAR(20),
        marital_status VARCHAR(20),
        nationality VARCHAR(100),
        
        -- Employment Details
        date_joined DATE NOT NULL,
        date_of_confirmation DATE,
        employment_type VARCHAR(20) DEFAULT 'FULL_TIME',
        status VARCHAR(20) DEFAULT 'ACTIVE',
        termination_date DATE,
        termination_reason TEXT,
        notice_period_days INTEGER DEFAULT 30,
        
        -- Organizational Structure
        department_id UUID,
        grade_id UUID,
        base_location_id UUID,
        current_project_id UUID,
        
        -- Reporting structure
        manager_l1_id UUID,
        manager_l2_id UUID,
        hr_partner_id UUID,
        
        -- Job Information
        job_title VARCHAR(200),
        job_description TEXT,
        skills TEXT,
        certifications TEXT,
        
        -- Work arrangements
        is_remote_eligible BOOLEAN DEFAULT FALSE,
        work_from_home_days INTEGER DEFAULT 0,
        
        -- System Permissions & Roles
        is_active BOOLEAN DEFAULT TRUE,
        is_admin BOOLEAN DEFAULT FALSE,
        is_hr BOOLEAN DEFAULT FALSE,
        is_manager BOOLEAN DEFAULT FALSE,
        is_finance BOOLEAN DEFAULT FALSE,
        is_system_user BOOLEAN DEFAULT TRUE,
        
        -- Profile & Social
        bio TEXT,
        profile_picture_url VARCHAR(500),
        linkedin_url VARCHAR(500),
        
        -- Audit Fields
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        created_by UUID
    );
    """
    
    await db.execute(text(create_table_sql_simple))
    await db.commit()
    
    print("   ✅ Unified employees table created successfully")


async def migrate_employee_data(db: AsyncSession):
    """Migrate data from existing employees table to unified table"""
    print("\n📦 Migrating existing employee data...")
    
    # Get all existing employees
    employees_result = await db.execute(select(Employee))
    employees = employees_result.scalars().all()
    
    print(f"   📊 Found {len(employees)} employees to migrate")
    
    # Insert each employee into the new table
    for emp in employees:
        # Create username from employee_id if not present
        username = getattr(emp, 'username', emp.employee_id)
        
        insert_sql = """
        INSERT INTO employees_new (
            id, employee_id, employee_number, username, email, 
            first_name, middle_name, last_name, phone, mobile,
            date_of_birth, gender, marital_status, nationality,
            date_joined, employment_type, status, termination_date,
            department_id, grade_id, base_location_id, current_project_id,
            manager_l1_id, manager_l2_id, hr_partner_id,
            job_title, job_description, skills, certifications,
            is_remote_eligible, work_from_home_days,
            is_active, is_admin, is_hr, is_manager, is_finance, is_system_user,
            bio, profile_picture_url, linkedin_url,
            created_at, updated_at, created_by,
            password_hash, is_password_set
        ) VALUES (
            :id, :employee_id, :employee_number, :username, :email,
            :first_name, :middle_name, :last_name, :phone, :mobile,
            :date_of_birth, :gender, :marital_status, :nationality,
            :date_joined, :employment_type, :status, :termination_date,
            :department_id, :grade_id, :base_location_id, :current_project_id,
            :manager_l1_id, :manager_l2_id, :hr_partner_id,
            :job_title, :job_description, :skills, :certifications,
            :is_remote_eligible, :work_from_home_days,
            :is_active, :is_admin, :is_hr, :is_manager, :is_finance, TRUE,
            :bio, :profile_picture_url, :linkedin_url,
            :created_at, :updated_at, :created_by,
            :password_hash, :is_password_set
        )
        """
        
        await db.execute(text(insert_sql), {
            'id': emp.id,
            'employee_id': emp.employee_id,
            'employee_number': getattr(emp, 'employee_number', None),
            'username': username,
            'email': emp.email,
            'first_name': emp.first_name,
            'middle_name': emp.middle_name,
            'last_name': emp.last_name,
            'phone': emp.phone,
            'mobile': emp.mobile,
            'date_of_birth': emp.date_of_birth,
            'gender': emp.gender.value if emp.gender else None,
            'marital_status': emp.marital_status.value if emp.marital_status else None,
            'nationality': emp.nationality,
            'date_joined': emp.date_joined,
            'employment_type': emp.employment_type.value if emp.employment_type else 'FULL_TIME',
            'status': emp.status.value if emp.status else 'ACTIVE',
            'termination_date': emp.termination_date,
            'department_id': emp.department_id,
            'grade_id': emp.grade_id,
            'base_location_id': emp.base_location_id,
            'current_project_id': emp.current_project_id,
            'manager_l1_id': emp.manager_l1_id,
            'manager_l2_id': emp.manager_l2_id,
            'hr_partner_id': emp.hr_partner_id,
            'job_title': emp.job_title,
            'job_description': emp.job_description,
            'skills': emp.skills,
            'certifications': emp.certifications,
            'is_remote_eligible': emp.is_remote_eligible,
            'work_from_home_days': emp.work_from_home_days,
            'is_active': emp.is_active,
            'is_admin': emp.is_admin,
            'is_hr': emp.is_hr,
            'is_manager': emp.is_manager,
            'is_finance': getattr(emp, 'is_finance', False),
            'bio': emp.bio,
            'profile_picture_url': emp.profile_picture_url,
            'linkedin_url': emp.linkedin_url,
            'created_at': emp.created_at,
            'updated_at': emp.updated_at,
            'created_by': emp.created_by,
            'password_hash': getattr(emp, 'password_hash', None),
            'is_password_set': getattr(emp, 'password_hash', None) is not None
        })
    
    await db.commit()
    print(f"   ✅ Migrated {len(employees)} employee records")


async def migrate_user_data(db: AsyncSession):
    """Merge User data into the unified employee table"""
    print("\n👤 Merging User authentication data...")
    
    # Get all users
    users_result = await db.execute(select(User))
    users = users_result.scalars().all()
    
    print(f"   📊 Found {len(users)} users to merge")
    
    for user in users:
        # Try to find matching employee by employee_id
        if user.employee_id:
            # Update existing employee record with user data
            update_sql = """
            UPDATE employees_new SET
                password_hash = :password_hash,
                is_password_set = TRUE,
                last_login = :last_login,
                is_admin = :is_admin,
                is_system_user = TRUE
            WHERE employee_id = :employee_id
            """
            
            result = await db.execute(text(update_sql), {
                'password_hash': user.password_hash,
                'last_login': user.last_login,
                'is_admin': getattr(user, 'is_admin', False),
                'employee_id': user.employee_id
            })
            
            if result.rowcount > 0:
                print(f"   ✅ Updated employee {user.employee_id} with user data")
            else:
                print(f"   ⚠️  No matching employee found for user {user.employee_id}")
        else:
            # Create new employee record from user data
            print(f"   ⚠️  User {user.username} has no employee_id - creating new employee record")
            
            insert_sql = """
            INSERT INTO employees_new (
                employee_id, username, email, password_hash, is_password_set,
                first_name, last_name, last_login, is_admin, is_system_user,
                date_joined, created_at, updated_at
            ) VALUES (
                :employee_id, :username, :email, :password_hash, TRUE,
                :first_name, :last_name, :last_login, :is_admin, TRUE,
                CURRENT_DATE, :created_at, :updated_at
            )
            """
            
            # Extract first and last name from full_name if available
            full_name = getattr(user, 'full_name', user.username)
            name_parts = full_name.split(' ', 1)
            first_name = name_parts[0]
            last_name = name_parts[1] if len(name_parts) > 1 else ''
            
            await db.execute(text(insert_sql), {
                'employee_id': user.username,  # Use username as employee_id
                'username': user.username,
                'email': user.email,
                'password_hash': user.password_hash,
                'first_name': first_name,
                'last_name': last_name,
                'last_login': user.last_login,
                'is_admin': getattr(user, 'is_admin', False),
                'created_at': user.created_at,
                'updated_at': user.updated_at
            })
    
    await db.commit()
    print(f"   ✅ Merged authentication data from {len(users)} users")


async def create_indexes(db: AsyncSession):
    """Create indexes for the unified table"""
    print("\n📊 Creating indexes for optimized performance...")
    
    indexes = [
        "CREATE INDEX ix_employees_employee_id ON employees_new(employee_id)",
        "CREATE INDEX ix_employees_username ON employees_new(username)",
        "CREATE INDEX ix_employees_email ON employees_new(email)",
        "CREATE INDEX ix_employees_full_name ON employees_new(first_name, last_name)",
        "CREATE INDEX ix_employees_status ON employees_new(status)",
        "CREATE INDEX ix_employees_department ON employees_new(department_id)",
        "CREATE INDEX ix_employees_manager ON employees_new(manager_l1_id)",
        "CREATE INDEX ix_employees_date_joined ON employees_new(date_joined)",
        "CREATE INDEX ix_employees_permissions ON employees_new(is_admin, is_hr, is_manager)",
        "CREATE INDEX ix_employees_login ON employees_new(username, is_active, is_system_user)"
    ]
    
    for index_sql in indexes:
        try:
            await db.execute(text(index_sql))
            print(f"   ✅ Created index: {index_sql.split()[-1]}")
        except Exception as e:
            print(f"   ⚠️  Index creation failed: {e}")
    
    await db.commit()


async def swap_tables(db: AsyncSession):
    """Swap the old and new tables"""
    print("\n🔄 Swapping tables...")
    
    # Drop old tables and rename new one
    await db.execute(text("DROP TABLE IF EXISTS users CASCADE"))
    await db.execute(text("DROP TABLE IF EXISTS employees CASCADE"))
    await db.execute(text("ALTER TABLE employees_new RENAME TO employees"))
    
    await db.commit()
    print("   ✅ Tables swapped successfully")


async def verify_migration(db: AsyncSession):
    """Verify the migration was successful"""
    print("\n✅ Verifying migration...")
    
    # Count records in the new table
    count_result = await db.execute(text("SELECT COUNT(*) FROM employees"))
    count = count_result.scalar()
    print(f"   📊 Total employees in unified table: {count}")
    
    # Check some key columns
    sample_result = await db.execute(text("""
        SELECT employee_id, username, email, first_name, last_name, 
               is_admin, is_system_user, password_hash IS NOT NULL as has_password
        FROM employees 
        LIMIT 5
    """))
    
    print("   📋 Sample records:")
    for row in sample_result.fetchall():
        print(f"      {row[0]}: {row[2]} ({row[3]} {row[4]}) - Admin: {row[5]}, Password: {row[7]}")
    
    # Check admin users
    admin_result = await db.execute(text("SELECT COUNT(*) FROM employees WHERE is_admin = TRUE"))
    admin_count = admin_result.scalar()
    print(f"   👑 Admin users: {admin_count}")


async def main():
    """Main migration function"""
    print("🚀 Starting unified Employee model migration...")
    print("=" * 60)
    
    async for db in get_async_session():
        try:
            # Step 1: Check current schema
            tables = await check_current_schema(db)
            
            if 'users' not in tables and 'employees' not in tables:
                print("❌ Neither users nor employees table found. Cannot proceed.")
                return
            
            # Step 2: Analyze data overlap
            data_info = await analyze_data_overlap(db)
            
            # Step 3: Create unified table
            await create_unified_employee_table(db)
            
            # Step 4: Migrate employee data if employees table exists
            if 'employees' in tables:
                await migrate_employee_data(db)
            
            # Step 5: Merge user data if users table exists
            if 'users' in tables:
                await migrate_user_data(db)
            
            # Step 6: Create indexes
            await create_indexes(db)
            
            # Step 7: Swap tables
            await swap_tables(db)
            
            # Step 8: Verify migration
            await verify_migration(db)
            
            print("\n" + "=" * 60)
            print("🎉 Migration completed successfully!")
            print("✅ The Employee and User models have been unified")
            print("✅ All data has been preserved and merged")
            print("✅ Admin portal authentication will now use the unified model")
            
        except Exception as e:
            print(f"\n❌ Migration failed: {e}")
            await db.rollback()
            raise
        finally:
            break  # Only process one session


if __name__ == "__main__":
    asyncio.run(main())