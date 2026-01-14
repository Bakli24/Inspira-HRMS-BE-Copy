"""convert_fields_to_string

Revision ID: ea4e51cd8e6e
Revises: e8f9a3b7c5d2
Create Date: 2026-01-14 20:09:40.446306

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from src.services.encryption_service import get_encryption_service

# revision identifiers, used by Alembic.
revision: str = 'ea4e51cd8e6e'
down_revision: Union[str, None] = 'e8f9a3b7c5d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    encryption_service = get_encryption_service()
    conn = op.get_bind()
    
    # 1. Fetch data for decryption
    res = conn.execute(sa.text("SELECT id, mobile, emergency_contact_name, emergency_contact_phone, emergency_contact_relation FROM employees"))
    employees = res.fetchall()
    
    # 2. Decrypt data in memory
    decrypted_updates = []
    for emp in employees:
        decrypted_updates.append({
            "id": emp.id,
            "mobile": encryption_service.decrypt(emp.mobile) if emp.mobile else None,
            "emergency_contact_name": encryption_service.decrypt(emp.emergency_contact_name) if emp.emergency_contact_name else None,
            "emergency_contact_phone": encryption_service.decrypt(emp.emergency_contact_phone) if emp.emergency_contact_phone else None,
            "emergency_contact_relation": encryption_service.decrypt(emp.emergency_contact_relation) if emp.emergency_contact_relation else None,
        })
    
    # 3. Update data to plain text in the current large columns
    for data in decrypted_updates:
        conn.execute(
            sa.text(
                "UPDATE employees SET mobile=:mobile, emergency_contact_name=:emergency_contact_name, "
                "emergency_contact_phone=:emergency_contact_phone, emergency_contact_relation=:emergency_contact_relation "
                "WHERE id=:id"
            ),
            data
        )

    # 4. Alter columns to their final String lengths
    op.alter_column('employees', 'mobile', type_=sa.String(length=20), existing_type=sa.String(length=130))
    op.alter_column('employees', 'emergency_contact_name', type_=sa.String(length=200), existing_type=sa.String(length=400))
    op.alter_column('employees', 'emergency_contact_phone', type_=sa.String(length=20), existing_type=sa.String(length=130))
    op.alter_column('employees', 'emergency_contact_relation', type_=sa.String(length=50), existing_type=sa.String(length=175))

def downgrade() -> None:
    encryption_service = get_encryption_service()
    conn = op.get_bind()
    
    # 1. Fetch data for encryption
    res = conn.execute(sa.text("SELECT id, mobile, emergency_contact_name, emergency_contact_phone, emergency_contact_relation FROM employees"))
    employees = res.fetchall()
    
    # 2. Alter columns back to larger length for EncryptedType (before encrypting to avoid truncation)
    # The DB types are varchar(130), varchar(400), etc. for EncryptedType
    op.alter_column('employees', 'mobile', type_=sa.String(length=130), existing_type=sa.String(length=20))
    op.alter_column('employees', 'emergency_contact_name', type_=sa.String(length=400), existing_type=sa.String(length=200))
    op.alter_column('employees', 'emergency_contact_phone', type_=sa.String(length=130), existing_type=sa.String(length=20))
    op.alter_column('employees', 'emergency_contact_relation', type_=sa.String(length=175), existing_type=sa.String(length=50))
    
    # 3. Encrypt data in memory and update
    for emp in employees:
        conn.execute(
            sa.text(
                "UPDATE employees SET mobile=:mobile, emergency_contact_name=:emergency_contact_name, "
                "emergency_contact_phone=:emergency_contact_phone, emergency_contact_relation=:emergency_contact_relation "
                "WHERE id=:id"
            ),
            {
                "id": emp.id,
                "mobile": encryption_service.encrypt(emp.mobile) if emp.mobile else None,
                "emergency_contact_name": encryption_service.encrypt(emp.emergency_contact_name) if emp.emergency_contact_name else None,
                "emergency_contact_phone": encryption_service.encrypt(emp.emergency_contact_phone) if emp.emergency_contact_phone else None,
                "emergency_contact_relation": encryption_service.encrypt(emp.emergency_contact_relation) if emp.emergency_contact_relation else None,
            }
        )
