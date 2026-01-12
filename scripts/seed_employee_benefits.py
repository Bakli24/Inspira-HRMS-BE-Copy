import asyncio
import logging
from datetime import date
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.database import AsyncSessionLocal
from src.models.employee_benefit import EmployeeBenefit

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def seed_employee_benefits():
    """
    Seed initial Employee Benefit values for Group Term Insurance.
    """
    async with AsyncSessionLocal() as session:
        # Check if data already exists
        # Remove initial check to allow adding new benefits
        # if existing:
        #     logger.info("Employee benefits already seeded. Skipping.")
        #     return

        logger.info("Seeding employee benefits...")
        
        benefits_data = [
            # M0 to M2 -> 12,50,000
            {"min": "M0", "max": "M2", "amount": 1250000, "type": "GTL"},
            # M3 to M4 -> 17,50,000
            {"min": "M3", "max": "M4", "amount": 1750000, "type": "GTL"},
            # M5 to M6 -> 25,00,000
            {"min": "M5", "max": "M6", "amount": 2500000, "type": "GTL"},
            # M7 to M8 -> 35,00,000
            {"min": "M7", "max": "M8", "amount": 3500000, "type": "GTL"},
            # C1 to C7 -> 50,00,000
            {"min": "C1", "max": "C7", "amount": 5000000, "type": "GTL"},
            # C8 -> 75,00,000
            {"min": "C8", "max": "C8", "amount": 7500000, "type": "GTL"},

            # --- Group Mediclaim Policy (GMC) ---
            # M0 to M2 -> 2,00,000
            {"min": "M0", "max": "M2", "amount": 200000, "type": "GMC"},
            # M3 to M5 -> 3,00,000
            {"min": "M3", "max": "M5", "amount": 300000, "type": "GMC"},
            # M6 to M8 -> 5,00,000
            {"min": "M6", "max": "M8", "amount": 500000, "type": "GMC"},
            # C1 to C8 -> 15,00,000
            {"min": "C1", "max": "C8", "amount": 1500000, "type": "GMC"},
        ]

        for data in benefits_data:
            # Check if this specific benefit already exists to avoid duplicates
            stmt = select(EmployeeBenefit).where(
                EmployeeBenefit.policy_type == data["type"],
                EmployeeBenefit.min_grade_code == data["min"],
                EmployeeBenefit.max_grade_code == data["max"]
            )
            result = await session.execute(stmt)
            existing_benefit = result.scalars().first()
            
            if existing_benefit:
                continue

            benefit = EmployeeBenefit(
                policy_type=data["type"],
                min_grade_code=data["min"],
                max_grade_code=data["max"],
                amount=data["amount"],
                valid_from=date.today(),
                is_active=True
            )
            session.add(benefit)
        
        await session.commit()
        logger.info("Successfully seeded employee benefits.")

if __name__ == "__main__":
    asyncio.run(seed_employee_benefits())
