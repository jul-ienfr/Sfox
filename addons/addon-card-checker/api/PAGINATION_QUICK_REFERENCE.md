# Pagination Quick Reference

## For API Consumers (Frontend Developers)

### Standard Query Parameters

```
?page=1&per_page=100&sort_by=created_at&sort_order=desc
```

| Parameter | Type | Default | Max | Example |
|-----------|------|---------|-----|---------|
| page | int | 1 | - | `?page=5` |
| per_page | int | 100 | 1000 | `?per_page=50` |
| sort_by | string | varies | - | `?sort_by=status` |
| sort_order | string | desc | - | `?sort_order=asc` |

### Response Format

All paginated endpoints return:

```json
{
  "data": [...],           // Your items
  "pagination": {
    "page": 1,            // Current page
    "per_page": 100,      // Items per page
    "total": 5000,        // Total items
    "total_pages": 50,    // Total pages
    "has_next": true,     // Has next page?
    "has_prev": false,    // Has previous page?
    "next_page": 2,       // Next page number (or null)
    "prev_page": null     // Previous page number (or null)
  }
}
```

### Common Patterns

#### Load First Page
```bash
GET /api/card-checker/cards
```

#### Load Specific Page
```bash
GET /api/card-checker/cards?page=5&per_page=50
```

#### Sort Results
```bash
GET /api/card-checker/results?sort_by=timestamp&sort_order=desc
```

#### Filter and Paginate
```bash
GET /api/card-checker/cards?status=valid&page=1&per_page=100
```

### JavaScript Example

```javascript
async function loadCards(page = 1, perPage = 100) {
  const response = await fetch(
    `/api/card-checker/cards?page=${page}&per_page=${perPage}`
  );
  const json = await response.json();

  return {
    cards: json.data,
    pagination: json.pagination
  };
}

// Usage
const { cards, pagination } = await loadCards(1, 50);
console.log(`Showing ${cards.length} of ${pagination.total} cards`);
console.log(`Page ${pagination.page} of ${pagination.total_pages}`);
```

### React Hook Example

```javascript
import { useState, useEffect } from 'react';

function useCards(page = 1, perPage = 100) {
  const [data, setData] = useState([]);
  const [pagination, setPagination] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchCards() {
      setLoading(true);
      const response = await fetch(
        `/api/card-checker/cards?page=${page}&per_page=${perPage}`
      );
      const json = await response.json();
      setData(json.data);
      setPagination(json.pagination);
      setLoading(false);
    }
    fetchCards();
  }, [page, perPage]);

  return { data, pagination, loading };
}

// Usage in component
function CardsList() {
  const [page, setPage] = useState(1);
  const { data: cards, pagination, loading } = useCards(page, 50);

  return (
    <div>
      {loading ? <Spinner /> : <CardsTable cards={cards} />}
      <Pagination
        current={pagination?.page}
        total={pagination?.total_pages}
        onPageChange={setPage}
      />
    </div>
  );
}
```

## For Backend Developers

### Adding Pagination to a New Endpoint

```python
from .pagination import sort_and_paginate

@bp.route('/my-items', methods=['GET'])
def get_my_items():
    """Get items. Supports pagination and sorting."""
    items = my_manager.get_all()

    # Sort and paginate in one call
    return jsonify(sort_and_paginate(items, default_sort_by='created_at'))
```

### With Filters

```python
@bp.route('/my-items', methods=['GET'])
def get_my_items():
    """Get items with filters. Supports pagination and sorting."""
    # Extract filters
    status = request.args.get('status')
    type_filter = request.args.get('type')

    # Get filtered items
    items = my_manager.get_all(status=status, type=type_filter)

    # Sort and paginate
    response = sort_and_paginate(items, default_sort_by='created_at')

    # Add filter info to response
    response['filters'] = {'status': status, 'type': type_filter}

    return jsonify(response)
```

### Manual Control

```python
from .pagination import paginate_response, get_sort_params

@bp.route('/my-items', methods=['GET'])
def get_my_items():
    """Get items with manual sorting."""
    items = my_manager.get_all()

    # Manual sort
    sort_by, sort_order = get_sort_params()
    reverse = (sort_order == 'desc')
    items.sort(key=lambda x: x.get(sort_by, ''), reverse=reverse)

    # Paginate
    return jsonify(paginate_response(items))
```

## Paginated Endpoints Reference

### Cards
- `GET /api/card-checker/cards` - List cards
  - Filters: `status`, `type`, `bin`
  - Default sort: `created_at`

### Results
- `GET /api/card-checker/results` - List results
  - Filters: `card_id`, `site_config`, `status`
  - Default sort: `timestamp`
- `GET /api/card-checker/results/best-cards` - Best cards
  - Default sort: `success_rate`
- `GET /api/card-checker/results/best-sites` - Best sites
  - Default sort: `success_rate`
- `GET /api/card-checker/results/site/<site_name>` - Results by site
  - Default sort: `timestamp`

### Profiles
- `GET /api/card-checker/profiles` - List profiles
  - Default sort: `created_at`
- `GET /api/card-checker/profiles/<card_id>/variants` - Profile variants
  - Default sort: `created_at`

### Sessions
- `GET /api/card-checker/sessions` - List sessions
  - Default sort: `created_at`

### Monitoring
- `GET /api/card-checker/error-codes` - List error codes
  - Filters: `category`
  - Default sort: `code`
- `GET /api/card-checker/screenshots` - List screenshots
  - Filters: `card_id`, `test_id`
  - Default sort: `timestamp`
- `GET /api/card-checker/logs` - List logs
  - Default sort: `timestamp`

### Security
- `GET /api/card-checker/security/audit` - Audit log
  - Filters: `action`
  - Default sort: `timestamp`

## Tips

### Performance
- Use smaller `per_page` for UI dropdowns (10-20 items)
- Use larger `per_page` for tables (50-100 items)
- Max 1000 items per request (hard limit)

### Sorting
- Always specify `sort_by` for predictable results
- Use indexed fields (`id`, `created_at`) for best performance
- Combine with filters to reduce dataset size

### Navigation
- Use `has_next` and `has_prev` to show/hide navigation buttons
- Use `total_pages` to show page count
- Use `total` to show "Showing X of Y items"

### Error Handling
- Invalid params are auto-corrected (no errors thrown)
- `page < 1` → defaults to 1
- `per_page > 1000` → capped at 1000

## Migration Checklist

When updating frontend code:

- [ ] Update API calls to use new response format
- [ ] Change `response.items` to `response.data`
- [ ] Add pagination UI (page numbers, next/prev buttons)
- [ ] Add per-page selector (10, 25, 50, 100)
- [ ] Add sorting controls (if needed)
- [ ] Test with large datasets (1000+ items)
- [ ] Test edge cases (empty list, last page)

## Support

For questions or issues:
1. Check `PAGINATION_README.md` for detailed documentation
2. Review `test_pagination_simple.py` for examples
3. See `pagination.py` for implementation details
