"""Pagination utilities for consistent API responses"""

from typing import Any, Dict, List, Optional
from math import ceil
from pydantic import BaseModel, Field
from fastapi import Query


class PaginationParams(BaseModel):
    """Standard pagination parameters for API endpoints"""
    page: int = Field(1, ge=1, description="Page number (1-based)")
    page_size: int = Field(20, ge=1, le=100, description="Items per page (max 100)")


class PaginationResponse(BaseModel):
    """Standard pagination response metadata"""
    page: int
    page_size: int
    total: int
    total_pages: int
    has_next: bool
    has_prev: bool


class PaginatedResponse(BaseModel):
    """Standard paginated response wrapper"""
    data: List[Any]
    pagination: PaginationResponse


def create_pagination_params(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (max 100)")
) -> PaginationParams:
    """Create pagination parameters with validation"""
    return PaginationParams(page=page, page_size=page_size)


def calculate_pagination_metadata(
    page: int,
    page_size: int,
    total_count: int
) -> PaginationResponse:
    """Calculate pagination metadata"""
    total_pages = ceil(total_count / page_size) if page_size > 0 else 0
    has_next = page < total_pages
    has_prev = page > 1
    
    return PaginationResponse(
        page=page,
        page_size=page_size,
        total=total_count,
        total_pages=total_pages,
        has_next=has_next,
        has_prev=has_prev
    )


def create_paginated_response(
    data: List[Any],
    page: int,
    page_size: int,
    total_count: int
) -> Dict[str, Any]:
    """Create a standardized paginated response"""
    pagination = calculate_pagination_metadata(page, page_size, total_count)
    
    return {
        "data": data,
        "pagination": {
            "page": pagination.page,
            "page_size": pagination.page_size,
            "total": pagination.total,
            "total_pages": pagination.total_pages,
            "has_next": pagination.has_next,
            "has_prev": pagination.has_prev
        }
    }


def get_offset_limit(page: int, page_size: int) -> tuple[int, int]:
    """Convert page and page_size to offset and limit"""
    offset = (page - 1) * page_size
    return offset, page_size