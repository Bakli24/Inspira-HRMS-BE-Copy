from typing import TypeVar, Generic, Optional, List, Type, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func, update, delete
from sqlalchemy.orm import selectinload
from datetime import datetime, timezone

T = TypeVar('T')

class BaseService(Generic[T]):
    """Base service class with common CRUD operations"""
    
    def __init__(self, db: AsyncSession, model_class: Type[T]):
        self.db = db
        self.model_class = model_class
    
    async def get_by_id(self, entity_id: UUID, relationships: List[str] = None) -> Optional[T]:
        """Get entity by ID with optional relationship loading"""
        query = select(self.model_class)
        
        if relationships:
            for rel in relationships:
                if hasattr(self.model_class, rel):
                    query = query.options(selectinload(getattr(self.model_class, rel)))
        
        query = query.where(self.model_class.id == entity_id)
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_all(self, filters: dict = None, skip: int = 0, limit: int = 100, order_by: str = None) -> tuple[List[T], int]:
        """Get all entities with filtering and pagination"""
        query = select(self.model_class)
        count_query = select(func.count(self.model_class.id))
        
        # Apply filters
        if filters:
            conditions = []
            for field, value in filters.items():
                if hasattr(self.model_class, field):
                    if isinstance(value, list):
                        conditions.append(getattr(self.model_class, field).in_(value))
                    elif isinstance(value, dict) and 'operator' in value:
                        # Support for complex filters like {'operator': 'like', 'value': '%text%'}
                        field_attr = getattr(self.model_class, field)
                        if value['operator'] == 'like':
                            conditions.append(field_attr.like(value['value']))
                        elif value['operator'] == 'gte':
                            conditions.append(field_attr >= value['value'])
                        elif value['operator'] == 'lte':
                            conditions.append(field_attr <= value['value'])
                        elif value['operator'] == 'ne':
                            conditions.append(field_attr != value['value'])
                    else:
                        conditions.append(getattr(self.model_class, field) == value)
            
            if conditions:
                query = query.where(and_(*conditions))
                count_query = count_query.where(and_(*conditions))
        
        # Apply ordering
        if order_by:
            if order_by.startswith('-'):
                # Descending order
                field_name = order_by[1:]
                if hasattr(self.model_class, field_name):
                    query = query.order_by(getattr(self.model_class, field_name).desc())
            else:
                # Ascending order
                if hasattr(self.model_class, order_by):
                    query = query.order_by(getattr(self.model_class, order_by))
        
        # Get total count
        total_result = await self.db.execute(count_query)
        total = total_result.scalar()
        
        # Get paginated results
        query = query.offset(skip).limit(limit)
        result = await self.db.execute(query)
        entities = result.scalars().all()
        
        return list(entities), total
    
    async def create(self, entity_data: Dict[str, Any]) -> T:
        """Create new entity"""
        # Filter out None values and invalid fields
        filtered_data = {
            key: value for key, value in entity_data.items() 
            if value is not None and hasattr(self.model_class, key)
        }
        
        # Add timestamps if the model supports them
        if hasattr(self.model_class, 'created_at'):
            filtered_data['created_at'] = datetime.now(timezone.utc)
        if hasattr(self.model_class, 'updated_at'):
            filtered_data['updated_at'] = datetime.now(timezone.utc)
        
        entity = self.model_class(**filtered_data)
        self.db.add(entity)
        await self.db.flush()  # Flush to get the ID without committing
        await self.db.refresh(entity)
        return entity
    
    async def update(self, entity_id: UUID, update_data: Dict[str, Any]) -> Optional[T]:
        """Update entity by ID"""
        entity = await self.get_by_id(entity_id)
        if not entity:
            return None
        
        # Filter out None values and invalid fields
        filtered_data = {
            key: value for key, value in update_data.items() 
            if value is not None and hasattr(entity, key)
        }
        
        # Update fields
        for field, value in filtered_data.items():
            setattr(entity, field, value)
        
        # Update timestamp
        if hasattr(entity, 'updated_at'):
            entity.updated_at = datetime.now(timezone.utc)
        
        await self.db.flush()
        await self.db.refresh(entity)
        return entity
    
    async def bulk_update(self, filters: Dict[str, Any], update_data: Dict[str, Any]) -> int:
        """Bulk update entities matching filters"""
        conditions = []
        for field, value in filters.items():
            if hasattr(self.model_class, field):
                conditions.append(getattr(self.model_class, field) == value)
        
        if not conditions:
            return 0
        
        # Add updated_at timestamp
        if hasattr(self.model_class, 'updated_at'):
            update_data['updated_at'] = datetime.now(timezone.utc)
        
        result = await self.db.execute(
            update(self.model_class)
            .where(and_(*conditions))
            .values(**update_data)
        )
        
        return result.rowcount
    
    async def soft_delete(self, entity_id: UUID) -> bool:
        """Soft delete entity by setting is_active to False"""
        entity = await self.get_by_id(entity_id)
        if not entity:
            return False
        
        if hasattr(entity, 'is_active'):
            entity.is_active = False
            if hasattr(entity, 'updated_at'):
                entity.updated_at = datetime.now(timezone.utc)
            await self.db.flush()
            return True
        return False
    
    async def hard_delete(self, entity_id: UUID) -> bool:
        """Hard delete entity from database"""
        entity = await self.get_by_id(entity_id)
        if not entity:
            return False
        
        await self.db.delete(entity)
        await self.db.flush()
        return True
    
    async def exists(self, entity_id: UUID) -> bool:
        """Check if entity exists"""
        result = await self.db.execute(
            select(func.count(self.model_class.id))
            .where(self.model_class.id == entity_id)
        )
        count = result.scalar()
        return count > 0
    
    async def get_by_field(self, field_name: str, value: Any) -> Optional[T]:
        """Get entity by specific field value"""
        if not hasattr(self.model_class, field_name):
            return None
        
        query = select(self.model_class).where(
            getattr(self.model_class, field_name) == value
        )
        result = await self.db.execute(query)
        return result.scalar_one_or_none()
    
    async def get_many_by_field(self, field_name: str, values: List[Any]) -> List[T]:
        """Get entities by field values (IN query)"""
        if not hasattr(self.model_class, field_name) or not values:
            return []
        
        query = select(self.model_class).where(
            getattr(self.model_class, field_name).in_(values)
        )
        result = await self.db.execute(query)
        return list(result.scalars().all())
    
    async def count(self, filters: dict = None) -> int:
        """Count entities with optional filters"""
        query = select(func.count(self.model_class.id))
        
        if filters:
            conditions = []
            for field, value in filters.items():
                if hasattr(self.model_class, field):
                    conditions.append(getattr(self.model_class, field) == value)
            if conditions:
                query = query.where(and_(*conditions))
        
        result = await self.db.execute(query)
        return result.scalar()
    
    async def get_active(self, skip: int = 0, limit: int = 100) -> tuple[List[T], int]:
        """Get only active entities (is_active = True)"""
        filters = {}
        if hasattr(self.model_class, 'is_active'):
            filters['is_active'] = True
        
        return await self.get_all(filters=filters, skip=skip, limit=limit)
    
    async def archive(self, entity_id: UUID) -> bool:
        """Archive entity (set is_active = False and add archived_at timestamp)"""
        entity = await self.get_by_id(entity_id)
        if not entity:
            return False
        
        if hasattr(entity, 'is_active'):
            entity.is_active = False
        if hasattr(entity, 'archived_at'):
            entity.archived_at = datetime.now(timezone.utc)
        if hasattr(entity, 'updated_at'):
            entity.updated_at = datetime.now(timezone.utc)
        
        await self.db.flush()
        return True