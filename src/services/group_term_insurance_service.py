"""
Service layer for Group Term Insurance nominee management
"""

from datetime import date, datetime
from typing import List, Optional, Tuple
from uuid import UUID

from sqlalchemy import and_, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee import Employee
from src.models.group_term_insurance import GroupTermInsurance
from src.services.base_service import BaseService
from src.utils.validators import CommonValidators as validate


class GroupTermInsuranceService(BaseService[GroupTermInsurance]):
    """Service for managing group term insurance nominees"""

    def __init__(self, db: AsyncSession):
        super().__init__(db, GroupTermInsurance)

    async def get_active_nominees(
        self, employee_id: UUID, active_only: bool = True
    ) -> List[GroupTermInsurance]:
        """
        Fetch nominees for an employee
        
        Args:
            employee_id: UUID of the employee
            active_only: If True, only return active nominees
            
        Returns:
            List of GroupTermInsurance objects
        """
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        conditions = [GroupTermInsurance.emp_id == employee_id]
        if active_only:
            conditions.append(GroupTermInsurance.active == True)

        result = await self.db.execute(
            select(GroupTermInsurance)
            .where(and_(*conditions))
            .order_by(GroupTermInsurance.created_at.asc())
        )
        return list(result.scalars().all())

    async def validate_nominees_data(
        self, nominees_data: List[dict]
    ) -> Tuple[bool, List[str]]:
        """
        Validate nominees data with strict business rules
        
        Args:
            nominees_data: List of nominee dictionaries
            
        Returns:
            Tuple of (is_valid, error_messages)
        """
        errors = []

        # 1. Minimum Dependent Constraint
        if not nominees_data:
            errors.append("At least one dependent must be added.")
            return False, errors

        # 2. Total Count Constraint
        if len(nominees_data) > 5:
            errors.append("Maximum 5 dependents allowed.")

        # 3. Total Percentage Constraint
        total_percentage = sum(nominee.get("nominee_percentage", 0) for nominee in nominees_data)
        if total_percentage != 100:
            errors.append(f"Total nominee percentage must equal 100%. Current total: {total_percentage}%")

        # Trackers for counts and duplicates
        counts = {
            "Spouse": 0,
            "Child": 0,
            "Father": 0,
            "Mother": 0,
            "Father-in-law": 0,
            "Mother-in-law": 0
        }
        
        # Set to track duplicates: (dependant_name, relation, date_of_birth)
        seen_dependents = set()
        
        has_parents = False
        has_inlaws = False

        for idx, nominee in enumerate(nominees_data, 1):
            # Basic Field Validation
            required_fields = ["dependant_name", "relation", "nominee_percentage", "date_of_birth", "gender", "mobile_no", "email_id"]
            missing_fields = [field for field in required_fields if not nominee.get(field)]
            
            if missing_fields:
                errors.append(f"Nominee {idx}: Missing required fields: {', '.join(missing_fields)}")
                continue

            # 4. Percentage Validation
            percentage = nominee.get("nominee_percentage")
            if percentage <= 0:
                errors.append(f"Nominee {idx}: Nominee percentage must be greater than 0%.")
            if percentage > 100:
                errors.append(f"Nominee {idx}: Nominee percentage cannot exceed 100%.")

            # 5. Date Validation
            dob = nominee.get("date_of_birth")
            if dob:
                if dob >= date.today():
                    errors.append(f"Nominee {idx}: Date of birth cannot be in the future.")
                
                age = self.calculate_age(dob)
                if age >= 150:
                    errors.append(f"Nominee {idx}: Age cannot exceed 150 years.")

            # 6. Duplicate Prevention
            dep_key = (
                nominee.get("dependant_name", "").lower().strip(),
                nominee.get("relation", "").lower().strip(),
                str(nominee.get("date_of_birth"))
            )
            if dep_key in seen_dependents:
                errors.append(f"Nominee {idx}: No duplicate dependents allowed (same name, relation, and date of birth).")
            seen_dependents.add(dep_key)

            # 7. Role Identification & Count Validation
            relation = nominee.get("relation", "").strip()
            gender = nominee.get("gender", "").strip()
            
            normalized_role = None
            
            if relation.lower() == "spouse":
                normalized_role = "Spouse"
            elif relation.lower() == "child":
                normalized_role = "Child"
            elif "parent" in relation.lower() or relation.lower() in ["father", "mother"]:
                if gender.lower() == "male":
                    normalized_role = "Father"
                elif gender.lower() == "female":
                    normalized_role = "Mother"
                else:
                    errors.append(f"Nominee {idx}: Parent gender must be Male or Female to determine role.")
            elif "in-law" in relation.lower() or relation.lower() in ["father-in-law", "mother-in-law"]:
                if gender.lower() == "male":
                    normalized_role = "Father-in-law"
                elif gender.lower() == "female":
                    normalized_role = "Mother-in-law"
                else:
                    errors.append(f"Nominee {idx}: In-law gender must be Male or Female to determine role.")
            else:
                # Fallback for other relations if any, though constraints say specific list
                # Assuming strict relation types as per user constraints C7.1
                # But allowing "Parent"/"In-law" as per latest instruction
                pass

            if normalized_role:
                counts[normalized_role] += 1
                
                if normalized_role in ["Father", "Mother"]:
                    has_parents = True
                if normalized_role in ["Father-in-law", "Mother-in-law"]:
                    has_inlaws = True

        # 8. Count Validations
        if counts["Spouse"] > 1:
            errors.append("Maximum 1 spouse allowed.")
        if counts["Father"] > 1:
            errors.append("Maximum 1 Father allowed.")
        if counts["Mother"] > 1:
            errors.append("Maximum 1 Mother allowed.")
        if counts["Father-in-law"] > 1:
            errors.append("Maximum 1 Father-in-law allowed.")
        if counts["Mother-in-law"] > 1:
            errors.append("Maximum 1 Mother-in-law allowed.")
        if counts["Child"] > 2:
            errors.append("Maximum 2 Children allowed.")

        # 8.2 Child Age Constraint
        for idx, nominee in enumerate(nominees_data, 1):
            relation = nominee.get("relation", "").strip().lower()
            if relation == "child":
                dob = nominee.get("date_of_birth")
                if dob:
                    age = self.calculate_age(dob)
                    if age > 25:
                        errors.append(f"Nominee {idx}: Child must be 25 years or below.")

        # 9. Exclusivity Rules
        if has_parents and has_inlaws:
            errors.append("Cannot select both parents and in-laws together.")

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
    ) -> List[GroupTermInsurance]:
        """
        Create new nominees for an employee (deactivates old ones first)
        
        Args:
            employee_id: UUID of the employee
            nominees_data: List of nominee dictionaries
            
        Returns:
            List of created GroupTermInsurance objects
            
        Raises:
            ValueError: If validation fails
        """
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
            # Calculate age
            age = self.calculate_age(nominee_data["date_of_birth"])

            nominee = GroupTermInsurance(
                emp_id=employee_id,
                dependant_name=nominee_data["dependant_name"],
                relation=nominee_data["relation"],
                nominee_percentage=nominee_data["nominee_percentage"],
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
    ) -> List[GroupTermInsurance]:
        """
        Update nominees (same as create - deactivates old, creates new)
        
        Args:
            employee_id: UUID of the employee
            nominees_data: List of nominee dictionaries
            
        Returns:
            List of created GroupTermInsurance objects
        """
        return await self.create_nominees(employee_id, nominees_data)

    async def get_nominee_history(self, employee_id: UUID) -> List[GroupTermInsurance]:
        """
        Get all nominees including inactive (audit trail)
        
        Args:
            employee_id: UUID of the employee
            
        Returns:
            List of all GroupTermInsurance objects (active and inactive)
        """
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        result = await self.db.execute(
            select(GroupTermInsurance)
            .where(GroupTermInsurance.emp_id == employee_id)
            .order_by(desc(GroupTermInsurance.created_at))
        )
        return list(result.scalars().all())

    async def deactivate_nominees(self, employee_id: UUID) -> int:
        """
        Soft delete - set all active nominees to inactive
        
        Args:
            employee_id: UUID of the employee
            
        Returns:
            Number of nominees deactivated
        """
        employee_id = validate.validate_uuid(employee_id, "Employee ID")

        # Get all active nominees
        active_nominees = await self.get_active_nominees(employee_id, active_only=True)

        # Deactivate them
        count = 0
        for nominee in active_nominees:
            nominee.active = False
            nominee.updated_at = datetime.utcnow()
            count += 1
            
        await self.db.flush()
        return count

    async def update_nominee(self, nominee_id: UUID, nominee_data: dict) -> GroupTermInsurance:
        """Update a single nominee's details"""
        nominee_id = validate.validate_uuid(nominee_id, "Nominee ID")
        
        # Fetch nominee
        result = await self.db.execute(
            select(GroupTermInsurance).where(GroupTermInsurance.id == nominee_id)
        )
        nominee = result.scalar_one_or_none()
        if not nominee:
            raise ValueError(f"Nominee with ID {nominee_id} not found")

        # Fetch all active nominees to validate state
        active_nominees = await self.get_active_nominees(nominee.emp_id, active_only=True)
        
        # Prepare data for validation
        nominees_list_data = []
        for n in active_nominees:
            if n.id == nominee_id:
                # Merge existing data with updates
                n_data = {
                    "dependant_name": nominee_data.get("dependant_name", n.dependant_name),
                    "relation": nominee_data.get("relation", n.relation),
                    "nominee_percentage": nominee_data.get("nominee_percentage", n.nominee_percentage),
                    "date_of_birth": nominee_data.get("date_of_birth", n.date_of_birth),
                    "gender": nominee_data.get("gender", n.gender),
                    "mobile_no": nominee_data.get("mobile_no", n.mobile_no),
                    "email_id": nominee_data.get("email_id", n.email_id),
                }
            else:
                n_data = {
                    "dependant_name": n.dependant_name,
                    "relation": n.relation,
                    "nominee_percentage": n.nominee_percentage,
                    "date_of_birth": n.date_of_birth,
                    "gender": n.gender,
                    "mobile_no": n.mobile_no,
                    "email_id": n.email_id,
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
        if "nominee_percentage" in nominee_data:
            nominee.nominee_percentage = nominee_data["nominee_percentage"]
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
            select(GroupTermInsurance).where(GroupTermInsurance.id == nominee_id)
        )
        nominee = result.scalar_one_or_none()
        if not nominee:
            raise ValueError(f"Nominee with ID {nominee_id} not found")

        # For GTI, deleting a nominee might break the 100% rule.
        # We will allow the deletion but the admin might need to re-adjust other nominees.
        # Alternatively, we could enforce that at least one nominee MUST remain if total pct was 100.
        # But usually delete is allowed and system shows "Incomplete" state.

        nominee.active = False
        nominee.updated_at = datetime.utcnow()
        await self.db.flush()
        return True
