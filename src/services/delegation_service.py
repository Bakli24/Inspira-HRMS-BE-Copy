import logging
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.delegation import Delegation
from src.models.employee import Employee
from src.services.base_service import BaseService
from src.schemas.delegation import DelegationCreate, DelegationUpdate

logger = logging.getLogger(__name__)

class DelegationService(BaseService[Delegation]):
    def __init__(self, db: AsyncSession):
        super().__init__(db, Delegation)

    async def create_delegation(self, delegator_id: UUID, obj_in: DelegationCreate, created_by: UUID) -> Delegation:
        """Create a new delegation"""
        db_obj = Delegation(
            delegator_id=delegator_id,
            delegate_id=obj_in.delegate_id,
            module=obj_in.module,
            start_date=obj_in.start_date,
            end_date=obj_in.end_date,
            notes=obj_in.notes,
            created_by=created_by,
            is_active=True
        )
        self.db.add(db_obj)
        await self.db.flush()  # Use flush instead of commit when handled by decorator
        await self.db.refresh(db_obj)
        return db_obj

    async def get_active_delegations_for_delegate(self, delegate_id: UUID, module: Optional[str] = None) -> List[Delegation]:
        """Get all active delegations for a delegate"""
        current_time = datetime.utcnow()
        query = select(Delegation).where(
            and_(
                Delegation.delegate_id == delegate_id,
                Delegation.is_active == True,
                Delegation.start_date <= current_time,
                or_(
                    Delegation.end_date.is_(None),
                    Delegation.end_date >= current_time
                )
            )
        )
        if module:
            query = query.where(Delegation.module == module)
        
        result = await self.db.execute(query)
        return result.scalars().all()

    async def get_delegations_by_delegator(self, delegator_id: UUID) -> List[Delegation]:
        """Get all delegations created by a delegator"""
        query = select(Delegation).where(Delegation.delegator_id == delegator_id)
        result = await self.db.execute(query)
        return result.scalars().all()

    async def revoke_delegation(self, delegation_id: UUID, actor_id: UUID) -> Optional[Delegation]:
        """Revoke an active delegation"""
        delegation = await self.get_by_id(delegation_id)
        if delegation:
            delegation.is_active = False
            delegation.updated_at = datetime.utcnow()
            await self.db.flush()
            await self.db.refresh(delegation)
        return delegation

    @staticmethod
    def get_delegator_ids_query(delegate_id: UUID, module: str):
        """Returns a query for delegator IDs for a given delegate and module"""
        current_time = datetime.utcnow()
        return select(Delegation.delegator_id).where(
            and_(
                Delegation.delegate_id == delegate_id,
                Delegation.module == module,
                Delegation.is_active == True,
                Delegation.start_date <= current_time,
                or_(
                    Delegation.end_date.is_(None),
                    Delegation.end_date >= current_time
                )
            )
        )

    async def check_delegation(self, delegator_id: UUID, delegate_id: UUID, module: str) -> bool:
        """Check if a specific delegation exists and is currently active"""
        current_time = datetime.utcnow()
        query = select(Delegation).where(
            and_(
                Delegation.delegator_id == delegator_id,
                Delegation.delegate_id == delegate_id,
                Delegation.module == module,
                Delegation.is_active == True,
                Delegation.start_date <= current_time,
                or_(
                    Delegation.end_date.is_(None),
                    Delegation.end_date >= current_time
                )
            )
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none() is not None
