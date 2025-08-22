"""Pagination utilities for admin portal"""

from typing import Any, Dict, List, Optional
from dataclasses import dataclass


@dataclass
class PaginationParams:
    """Pagination parameters"""
    page: int = 1
    per_page: int = 25
    
    @property
    def offset(self) -> int:
        return (self.page - 1) * self.per_page
    
    @property
    def limit(self) -> int:
        return self.per_page


@dataclass
class PaginationResult:
    """Pagination result with metadata"""
    items: List[Any]
    total: int
    page: int
    per_page: int
    
    @property
    def total_pages(self) -> int:
        return (self.total + self.per_page - 1) // self.per_page
    
    @property
    def has_prev(self) -> bool:
        return self.page > 1
    
    @property
    def has_next(self) -> bool:
        return self.page < self.total_pages
    
    @property
    def prev_page(self) -> Optional[int]:
        return self.page - 1 if self.has_prev else None
    
    @property
    def next_page(self) -> Optional[int]:
        return self.page + 1 if self.has_next else None
    
    @property
    def page_range(self) -> range:
        """Generate page numbers for pagination display"""
        start_page = max(1, self.page - 2)
        end_page = min(self.total_pages, self.page + 2)
        return range(start_page, end_page + 1)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for template rendering"""
        return {
            "items": self.items,
            "total": self.total,
            "page": self.page,
            "per_page": self.per_page,
            "total_pages": self.total_pages,
            "has_prev": self.has_prev,
            "has_next": self.has_next,
            "prev_page": self.prev_page,
            "next_page": self.next_page,
            "page_range": list(self.page_range),
        }
