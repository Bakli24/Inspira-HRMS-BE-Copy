"""
Examples demonstrating proper read replica usage in services and API endpoints
"""
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import APIRouter, Depends

from src.db.database import get_async_session, get_async_read_session
from src.db.database_config import db_manager
from src.models.employee import Employee
from src.models.punch import PunchRecord
from src.services.employee_service import EmployeeService


# Example 1: Service with read replica support
class ReportService:
    """Example service demonstrating read replica usage"""
    
    def __init__(self, write_db: AsyncSession, read_db: Optional[AsyncSession] = None):
        self.write_db = write_db
        self.read_db = read_db or write_db  # Fallback to write DB if no read replica
    
    async def get_employee_report(self, employee_id: UUID) -> dict:
        """Generate employee report using read replica"""
        # Use read replica for data fetching
        result = await self.read_db.execute(
            select(Employee).where(Employee.id == employee_id)
        )
        employee = result.scalar_one_or_none()
        
        if not employee:
            return {"error": "Employee not found"}
        
        # Complex report generation using read replica
        punch_result = await self.read_db.execute(
            select(PunchRecord)
            .where(PunchRecord.employee_id == employee_id)
            .order_by(PunchRecord.date.desc())
            .limit(30)
        )
        recent_punches = punch_result.scalars().all()
        
        return {
            "employee": {
                "id": str(employee.id),
                "name": f"{employee.first_name} {employee.last_name}",
                "email": employee.email
            },
            "recent_attendance": len(recent_punches),
            "data_source": "read_replica" if self.read_db != self.write_db else "primary"
        }
    
    async def update_employee_status(self, employee_id: UUID, status: str) -> bool:
        """Update employee status using write database"""
        # Write operations MUST use write database
        result = await self.write_db.execute(
            select(Employee).where(Employee.id == employee_id)
        )
        employee = result.scalar_one_or_none()
        
        if employee:
            employee.status = status
            await self.write_db.commit()
            return True
        return False


# Example 2: API endpoints with read replica usage
router = APIRouter(prefix="/examples", tags=["Read Replica Examples"])


@router.get("/employees/{employee_id}/report")
async def get_employee_report_endpoint(
    employee_id: UUID,
    # Use read replica for read-heavy operations like reports
    read_session: AsyncSession = Depends(get_async_read_session),
    # Also get write session for potential updates
    write_session: AsyncSession = Depends(get_async_session)
):
    """Example endpoint using both read and write sessions"""
    service = ReportService(write_session, read_session)
    return await service.get_employee_report(employee_id)


@router.get("/employees")
async def list_employees_optimized(
    skip: int = 0,
    limit: int = 100,
    # Read-only operation, use read replica
    session: AsyncSession = Depends(get_async_read_session)
):
    """Optimized employee listing using read replica"""
    result = await session.execute(
        select(Employee)
        .where(Employee.is_active == True)
        .offset(skip)
        .limit(limit)
    )
    employees = result.scalars().all()
    
    return [
        {
            "id": str(emp.id),
            "name": f"{emp.first_name} {emp.last_name}",
            "email": emp.email
        }
        for emp in employees
    ]


@router.post("/employees/{employee_id}/status")
async def update_employee_status_endpoint(
    employee_id: UUID,
    status: str,
    # Write operation, use primary database
    session: AsyncSession = Depends(get_async_session)
):
    """Update employee status using write database"""
    service = ReportService(session)  # Only write session for updates
    success = await service.update_employee_status(employee_id, status)
    
    if success:
        return {"message": "Status updated successfully"}
    else:
        return {"error": "Employee not found"}, 404


# Example 3: Service factory with automatic read replica detection
class ServiceFactory:
    """Factory for creating services with proper read replica configuration"""
    
    @staticmethod
    async def create_employee_service(
        write_session: AsyncSession,
        read_session: Optional[AsyncSession] = None
    ) -> EmployeeService:
        """Create employee service with read replica support"""
        return EmployeeService(write_session, read_session)
    
    @staticmethod
    async def create_report_service(
        write_session: AsyncSession,
        read_session: Optional[AsyncSession] = None
    ) -> ReportService:
        """Create report service with read replica support"""
        return ReportService(write_session, read_session)


# Example 4: Using database manager for advanced scenarios
@router.get("/database/health")
async def check_database_health():
    """Check health of both primary and read replica databases"""
    health = await db_manager.health_check()
    pool_status = await db_manager.get_pool_status()
    
    return {
        "health": health,
        "pool_status": pool_status,
        "read_replica_configured": db_manager.read_engine is not None
    }


@router.get("/employees/search")
async def search_employees_advanced(
    query: str,
    limit: int = 50
):
    """Advanced search using read replica with session management"""
    async with db_manager.session_scope(read_only=True) as session:
        result = await session.execute(
            select(Employee)
            .where(
                Employee.first_name.ilike(f"%{query}%") |
                Employee.last_name.ilike(f"%{query}%") |
                Employee.email.ilike(f"%{query}%")
            )
            .limit(limit)
        )
        employees = result.scalars().all()
        
        return [
            {
                "id": str(emp.id),
                "name": f"{emp.first_name} {emp.last_name}",
                "email": emp.email
            }
            for emp in employees
        ]


# Example 5: Best practices for service integration
async def example_service_usage():
    """Demonstrate proper service usage with read replicas"""
    
    # Get sessions from database manager
    async with db_manager.session_scope(read_only=False) as write_session:
        async with db_manager.session_scope(read_only=True) as read_session:
            
            # Create services with both sessions
            employee_service = await ServiceFactory.create_employee_service(
                write_session, read_session
            )
            report_service = await ServiceFactory.create_report_service(
                write_session, read_session
            )
            
            # Use services for read operations (will use read replica)
            employee = await employee_service.get_employee_by_id(
                UUID("123e4567-e89b-12d3-a456-426614174000")
            )
            
            # Use services for reports (will use read replica)
            if employee:
                report = await report_service.get_employee_report(employee.id)
                print(f"Generated report using: {report.get('data_source', 'unknown')}")