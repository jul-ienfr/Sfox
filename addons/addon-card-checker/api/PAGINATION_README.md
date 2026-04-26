# API Pagination Documentation

## Overview

All API endpoints that return lists now support pagination and sorting to handle large datasets efficiently (100K+ cards/results).

## Query Parameters

### Pagination Parameters

| Parameter | Type | Default | Max | Description |
|-----------|------|---------|-----|-------------|
| `page` | int | 1 | - | Page number (1-indexed) |
| `per_page` | int | 100 | 1000 | Items per page |

### Sorting Parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `sort_by` | string | varies | Field to sort by |
| `sort_order` | string | desc | Sort order: `asc` or `desc` |

## Response Format

All paginated endpoints return data in this format:

```json
{
  "data": [...],
  "pagination": {
    "page": 1,
    "per_page": 100,
    "total": 5000,
    "total_pages": 50,
    "has_next": true,
    "has_prev": false,
    "next_page": 2,
    "prev_page": null
  }
}
```

## Endpoints with Pagination

### Cards

#### `GET /api/card-checker/cards`

Get all cards with pagination and sorting.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `created_at`), `sort_order`
- Filters: `status`, `type`, `bin`

**Examples:**
```bash
# Get first page (100 cards)
GET /api/card-checker/cards

# Get page 5 with 50 cards per page
GET /api/card-checker/cards?page=5&per_page=50

# Sort by status, ascending
GET /api/card-checker/cards?sort_by=status&sort_order=asc

# Filter and paginate
GET /api/card-checker/cards?status=valid&page=2&per_page=200
```

### Results

#### `GET /api/card-checker/results`

Get test results with pagination and sorting.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `timestamp`), `sort_order`
- Filters: `card_id`, `site_config`, `status`

**Examples:**
```bash
# Get recent results
GET /api/card-checker/results

# Get results for specific card
GET /api/card-checker/results?card_id=abc123&page=1&per_page=50

# Sort by status
GET /api/card-checker/results?sort_by=status&sort_order=desc
```

#### `GET /api/card-checker/results/best-cards`

Get best performing cards with pagination.

**Examples:**
```bash
# Get top 10 cards (default)
GET /api/card-checker/results/best-cards?per_page=10

# Get top 50 cards
GET /api/card-checker/results/best-cards?per_page=50
```

#### `GET /api/card-checker/results/best-sites`

Get best performing sites with pagination.

#### `GET /api/card-checker/results/site/<site_name>`

Get all results for a specific site with pagination.

**Examples:**
```bash
# Get results for otto-models site
GET /api/card-checker/results/site/otto-models?page=1&per_page=100
```

### Profiles

#### `GET /api/card-checker/profiles`

Get all profiles with pagination and sorting.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `created_at`), `sort_order`

**Examples:**
```bash
# Get all profiles, paginated
GET /api/card-checker/profiles?page=1&per_page=100
```

#### `GET /api/card-checker/profiles/<card_id>/variants`

Get profile variants for a card with pagination.

### Tests & Sessions

#### `GET /api/card-checker/sessions`

Get test sessions with pagination and sorting.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `created_at`), `sort_order`

**Examples:**
```bash
# Get recent sessions
GET /api/card-checker/sessions?page=1&per_page=50
```

### Monitoring

#### `GET /api/card-checker/error-codes`

Get error codes with pagination.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `code`), `sort_order`
- Filters: `category`

**Examples:**
```bash
# Get error codes for PAYMENT category
GET /api/card-checker/error-codes?category=PAYMENT&page=1
```

#### `GET /api/card-checker/screenshots`

Get screenshots with pagination.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `timestamp`), `sort_order`
- Filters: `card_id`, `test_id`

#### `GET /api/card-checker/logs`

Get logs with pagination.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `timestamp`), `sort_order`

### Security

#### `GET /api/card-checker/security/audit`

Get audit log entries with pagination.

**Query Parameters:**
- Standard pagination: `page`, `per_page`
- Sorting: `sort_by` (default: `timestamp`), `sort_order`
- Filters: `action`

## Performance Notes

### Rate Limiting

- Maximum `per_page` is capped at **1000** to prevent memory issues
- Minimum `per_page` is 1
- Invalid values are automatically corrected

### Best Practices

1. **Use appropriate page sizes**
   - Small UI lists: `per_page=10` or `per_page=20`
   - Tables: `per_page=50` or `per_page=100`
   - Bulk operations: `per_page=500` or `per_page=1000`

2. **Sort for performance**
   - Use indexed fields when available (`created_at`, `id`, etc.)
   - Avoid sorting by non-indexed fields on large datasets

3. **Filter before paginating**
   - Use endpoint-specific filters to reduce dataset size
   - Combine filters with pagination for best performance

4. **Monitor total counts**
   - Check `pagination.total` to show total results
   - Use `pagination.total_pages` for pagination UI

## Examples by Use Case

### Load Cards for Dropdown (Small List)
```bash
GET /api/card-checker/cards?per_page=20&sort_by=last_used&sort_order=desc
```

### View Recent Test Results
```bash
GET /api/card-checker/results?page=1&per_page=50&sort_by=timestamp&sort_order=desc
```

### Export Large Dataset (Iterate Pages)
```javascript
async function exportAllCards() {
  let page = 1;
  let allCards = [];

  while (true) {
    const response = await fetch(
      `/api/card-checker/cards?page=${page}&per_page=1000`
    );
    const data = await response.json();

    allCards.push(...data.data);

    if (!data.pagination.has_next) break;
    page++;
  }

  return allCards;
}
```

### Search and Filter
```bash
GET /api/card-checker/cards?status=valid&type=credit&page=1&per_page=100
```

### Audit Trail Review
```bash
GET /api/card-checker/security/audit?action=card_created&page=1&per_page=50&sort_by=timestamp&sort_order=desc
```

## Migration Notes

### Old vs New Response Format

**Old format:**
```json
{
  "cards": [...],
  "total": 5000
}
```

**New format:**
```json
{
  "data": [...],
  "pagination": {
    "total": 5000,
    "page": 1,
    "per_page": 100,
    "total_pages": 50
  }
}
```

### Frontend Migration

Update your code to use `data` instead of the old field names:

```javascript
// Old
const cards = response.cards;
const total = response.total;

// New
const cards = response.data;
const total = response.pagination.total;
```

## Error Handling

Invalid pagination parameters are automatically corrected:

- `page < 1` → defaults to 1
- `per_page < 1` → defaults to 1
- `per_page > 1000` → capped at 1000
- Invalid `sort_order` → defaults to 'desc'

No errors are thrown for invalid pagination params.
