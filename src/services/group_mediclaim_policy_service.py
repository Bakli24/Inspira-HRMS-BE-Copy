"""
Service layer for Group Mediclaim Policy nominee management
"""

from datetime import date, datetime
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.group_mediclaim_policy import GroupMediclaimPolicy
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class GroupMediclaimPolicyService(BaseService[GroupMediclaimPolicy]):
    """Service for managing Group Mediclaim Policy nominees"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, GroupMediclaimPolicy)

    async def get_active_nominees(
        self, employee_id: UUID, active_only: bool = True
    ) -> List[GroupMediclaimPolicy]:
        """Fetch nominees for an employee"""
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        conditions = [GroupMediclaimPolicy.emp_id == employee_id]
        if active_only:
            conditions.append(GroupMediclaimPolicy.active == True)

        result = await self.db.execute(
            select(GroupMediclaimPolicy)
            .where(and_(*conditions))
            .order_by(GroupMediclaimPolicy.created_at.asc())
        )
        return list(result.scalars().all())

    async def validate_nominees_data(
        self, nominees_data: List[dict]
    ) -> Tuple[bool, List[str]]:
        """Validate nominees data"""
        errors = []

        if not nominees_data:
            errors.append("At least one dependent must be added.")
            return False, errors

        # Total Count and Child Count Constraints
        if len(nominees_data) > 5:
            errors.append("Maximum 5 dependents allowed.")
        
        child_count = sum(1 for n in nominees_data if n.get("relation", "").strip().lower() == "child")
        if child_count > 2:
            errors.append("Maximum 2 Children allowed.")

        # Child Age Constraint
        for idx, nominee in enumerate(nominees_data, 1):
            relation = nominee.get("relation", "").strip().lower()
            if relation == "child":
                dob = nominee.get("date_of_birth")
                if dob:
                    age = self.calculate_age(dob)
                    if age > 25:
                        errors.append(f"Nominee {idx}: Child must be 25 years or below.")

        # Basic duplicate check
        seen_dependents = set()
        
        for idx, nominee in enumerate(nominees_data, 1):
            # Basic Field Validation
            required_fields = ["dependant_name", "relation", "date_of_birth", "gender"]
            missing_fields = [field for field in required_fields if not nominee.get(field)]
            
            if missing_fields:
                errors.append(f"Nominee {idx}: Missing required fields: {', '.join(missing_fields)}")
                continue

            # Date Validation
            dob = nominee.get("date_of_birth")
            if dob:
                if dob >= date.today():
                    errors.append(f"Nominee {idx}: Date of birth cannot be in the future.")
                age = self.calculate_age(dob)
                if age >= 150:
                    errors.append(f"Nominee {idx}: Age cannot exceed 150 years.")

            # Duplicate Prevention
            dep_key = (
                nominee.get("dependant_name", "").lower().strip(),
                nominee.get("relation", "").lower().strip(),
                str(nominee.get("date_of_birth"))
            )
            if dep_key in seen_dependents:
                errors.append(f"Nominee {idx}: No duplicate dependents allowed.")
            seen_dependents.add(dep_key)

        return len(errors) == 0, errors

    def calculate_age(self, date_of_birth: date) -> int:
        """Calculate age from date of birth"""
        today = date.today()
        age = today.year - date_of_birth.year
        if (today.month, today.day) < (date_of_birth.month, date_of_birth.day):
            age -= 1
        return age

    async def create_nominees(
        self, employee_id: UUID, nominees_data: List[dict]
    ) -> List[GroupMediclaimPolicy]:
        """Create new nominees for an employee (deactivates old ones first)"""
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        # Validate nominees data
        is_valid, errors = await self.validate_nominees_data(nominees_data)
        if not is_valid:
            raise ValueError(f"Validation failed: {'; '.join(errors)}")

        # Verify employee exists
        employee_result = await self.db.execute(
            select(Employee).where(Employee.id == employee_id)
        )
        employee = employee_result.scalar_one_or_none()
        if not employee:
            raise ValueError(f"Employee with ID {employee_id} not found")

        # Step 1: Deactivate all existing active nominees
        existing_nominees = await self.get_active_nominees(employee_id, active_only=True)
        for nominee in existing_nominees:
            nominee.active = False
            nominee.updated_at = datetime.utcnow()

        # Step 2: Create new nominees
        new_nominees = []
        for nominee_data in nominees_data:
            age = self.calculate_age(nominee_data["date_of_birth"])

            nominee = GroupMediclaimPolicy(
                emp_id=employee_id,
                dependant_name=nominee_data["dependant_name"],
                relation=nominee_data["relation"],
                date_of_birth=nominee_data["date_of_birth"],
                age=age,
                gender=nominee_data["gender"],
                mobile_no=nominee_data.get("mobile_no"),
                email_id=nominee_data.get("email_id"),
                active=True,
                created_at=datetime.utcnow(),
            )
            self.db.add(nominee)
            new_nominees.append(nominee)

        # Commit transaction
        await self.db.flush()
        for nominee in new_nominees:
            await self.db.refresh(nominee)

        return new_nominees

    async def update_nominees(
        self, employee_id: UUID, nominees_data: List[dict]
    ) -> List[GroupMediclaimPolicy]:
        """Update nominees"""
        return await self.create_nominees(employee_id, nominees_data)

    async def get_nominee_history(self, employee_id: UUID) -> List[GroupMediclaimPolicy]:
        """Get all nominees including inactive"""
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        result = await self.db.execute(
            select(GroupMediclaimPolicy)
            .where(GroupMediclaimPolicy.emp_id == employee_id)
            .order_by(desc(GroupMediclaimPolicy.created_at))
        )
        return list(result.scalars().all())

    async def deactivate_nominees(self, employee_id: UUID) -> int:
        """Soft delete - set all active nominees to inactive"""
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        active_nominees = await self.get_active_nominees(employee_id, active_only=True)
        count = 0
        for nominee in active_nominees:
            nominee.active = False
            nominee.updated_at = datetime.utcnow()
            count += 1
            
        await self.db.flush()
        return count

    async def update_nominee(self, nominee_id: UUID, nominee_data: dict) -> GroupMediclaimPolicy:
        """Update a single nominee's details"""
        nominee_id = validate.validate_uuid(nominee_id, "Nominee ID")
        
        # Fetch nominee
        result = await self.db.execute(
            select(GroupMediclaimPolicy).where(GroupMediclaimPolicy.id == nominee_id)
        )
        nominee = result.scalar_one_or_none()
        if not nominee:
            raise ValueError(f"Nominee with ID {nominee_id} not found")

        # Fetch all active nominees for this employee to validate state
        active_nominees = await self.get_active_nominees(nominee.emp_id, active_only=True)
        
        # Prepare data for validation
        nominees_list_data = []
        for n in active_nominees:
            if n.id == nominee_id:
                # Merge existing data with updates for validation
                n_data = {
                    "dependant_name": nominee_data.get("dependant_name", n.dependant_name),
                    "relation": nominee_data.get("relation", n.relation),
                    "date_of_birth": nominee_data.get("date_of_birth", n.date_of_birth),
                    "gender": nominee_data.get("gender", n.gender),
                }
            else:
                n_data = {
                    "dependant_name": n.dependant_name,
                    "relation": n.relation,
                    "date_of_birth": n.date_of_birth,
                    "gender": n.gender,
                }
            nominees_list_data.append(n_data)

        # Validate
        is_valid, errors = await self.validate_nominees_data(nominees_list_data)
        if not is_valid:
            raise ValueError(f"Validation failed: {'; '.join(errors)}")

        # Apply updates
        if "dependant_name" in nominee_data:
            nominee.dependant_name = nominee_data["dependant_name"]
        if "relation" in nominee_data:
            nominee.relation = nominee_data["relation"]
        if "date_of_birth" in nominee_data:
            nominee.date_of_birth = nominee_data["date_of_birth"]
            nominee.age = self.calculate_age(nominee.date_of_birth)
        if "gender" in nominee_data:
            nominee.gender = nominee_data["gender"]
        if "mobile_no" in nominee_data:
            nominee.mobile_no = nominee_data["mobile_no"]
        if "email_id" in nominee_data:
            nominee.email_id = nominee_data["email_id"]
        
        nominee.updated_at = datetime.utcnow()
        await self.db.flush()
        await self.db.refresh(nominee)
        return nominee

    async def delete_nominee(self, nominee_id: UUID) -> bool:
        """Soft delete a single nominee"""
        nominee_id = validate.validate_uuid(nominee_id, "Nominee ID")
        
        result = await self.db.execute(
            select(GroupMediclaimPolicy).where(GroupMediclaimPolicy.id == nominee_id)
        )
        nominee = result.scalar_one_or_none()
        if not nominee:
            raise ValueError(f"Nominee with ID {nominee_id} not found")

        nominee.active = False
        nominee.updated_at = datetime.utcnow()
        await self.db.flush()
        return True
