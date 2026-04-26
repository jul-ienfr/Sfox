"""
Pagination utilities for API responses.
"""

from typing import List, Dict, Any, Tuple, Optional
from flask import request
from math import ceil


class PaginationParams:
    """Extract and validate pagination parameters from request."""

    DEFAULT_PAGE = 1
    DEFAULT_PER_PAGE = 100
    MAX_PER_PAGE = 1000  # Protection contre abus

    def __init__(self, page: Optional[int] = None, per_page: Optional[int] = None):
        # Get from request if not provided
        if page is None:
            page = request.args.get('page', self.DEFAULT_PAGE, type=int)
        if per_page is None:
            per_page = request.args.get('per_page', self.DEFAULT_PER_PAGE, type=int)

        # Validate
        self.page = max(1, page)
        self.per_page = min(max(1, per_page), self.MAX_PER_PAGE)

        # Calculate offset
        self.offset = (self.page - 1) * self.per_page
        self.limit = self.per_page

    def to_dict(self) -> Dict[str, int]:
        """Get as dict."""
        return {
            'page': self.page,
            'per_page': self.per_page,
            'offset': self.offset,
            'limit': self.limit
        }


def paginate(
    items: List[Any],
    page: Optional[int] = None,
    per_page: Optional[int] = None
) -> Tuple[List[Any], Dict[str, Any]]:
    """
    Paginate a list of items.

    Args:
        items: List of items to paginate
        page: Page number (1-indexed), or None to read from request
        per_page: Items per page, or None to read from request

    Returns:
        (paginated_items, pagination_metadata)
    """
    params = PaginationParams(page, per_page)

    total = len(items)
    total_pages = ceil(total / params.per_page) if total > 0 else 1

    # Slice items
    start = params.offset
    end = start + params.limit
    paginated_items = items[start:end]

    # Build metadata
    metadata = {
        'page': params.page,
        'per_page': params.per_page,
        'total': total,
        'total_pages': total_pages,
        'has_next': params.page < total_pages,
        'has_prev': params.page > 1,
        'next_page': params.page + 1 if params.page < total_pages else None,
        'prev_page': params.page - 1 if params.page > 1 else None,
    }

    return paginated_items, metadata


def paginate_response(items: List[Any], **kwargs) -> Dict[str, Any]:
    """
    Create a paginated API response.

    Args:
        items: List of items to paginate
        **kwargs: Additional arguments to pass to paginate()

    Returns:
        {
            'data': [...],
            'pagination': {...}
        }
    """
    paginated_items, metadata = paginate(items, **kwargs)

    return {
        'data': paginated_items,
        'pagination': metadata
    }


# Whitelist of allowed sort fields to prevent injection
ALLOWED_SORT_FIELDS = {
    'created_at', 'updated_at', 'number', 'type', 'status',
    'expiry_month', 'expiry_year', 'cardholder_name', 'bin',
    'last_tested', 'success_rate', 'test_count', 'id', 'name',
    'site_name', 'card_id', 'timestamp', 'score', 'category',
}

ALLOWED_SORT_ORDERS = {'asc', 'desc'}


def get_sort_params():
    """
    Extract and validate sort parameters from request.

    Returns:
        (sort_by, sort_order) tuple with validated values
    """
    sort_by = request.args.get('sort_by', 'created_at')
    sort_order = request.args.get('sort_order', 'desc')

    # Validate against whitelist
    if sort_by not in ALLOWED_SORT_FIELDS:
        sort_by = 'created_at'
    if sort_order not in ALLOWED_SORT_ORDERS:
        sort_order = 'desc'

    return sort_by, sort_order


def sort_and_paginate(items: List[Dict], default_sort_by: str = 'created_at') -> Dict[str, Any]:
    """
    Sort and paginate a list of items in one call.

    Args:
        items: List of dict items to sort and paginate
        default_sort_by: Default field to sort by if not specified in request

    Returns:
        Paginated response with sorted data
    """
    # Get and validate sort params
    sort_by = request.args.get('sort_by', default_sort_by)
    sort_order = request.args.get('sort_order', 'desc')

    # Validate against whitelist
    if sort_by not in ALLOWED_SORT_FIELDS:
        sort_by = default_sort_by
    if sort_order not in ALLOWED_SORT_ORDERS:
        sort_order = 'desc'

    reverse = (sort_order == 'desc')

    # Sort items
    try:
        items.sort(key=lambda x: x.get(sort_by, ''), reverse=reverse)
    except Exception:
        # Fallback if sorting fails (e.g., incompatible types)
        pass

    # Paginate
    return paginate_response(items)
