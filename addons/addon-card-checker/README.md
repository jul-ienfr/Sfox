# addon-card-checker

Payment card testing and validation system for Camoufox Optimizer.

## Overview

This addon provides a complete ecosystem for testing payment cards across multiple e-commerce sites. It's designed with a modular architecture where the core module is mandatory and additional modules can be enabled based on your needs.

## Table of Contents

- [Features](#features)
- [Security](#security)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [API Reference](#api-reference)
- [Card Formats](#card-formats)
- [Error Codes](#error-codes)
- [Optional Modules](#optional-modules)
- [Examples](#examples)
- [FAQ](#faq)

## Features

### Core Features
- **Card Import**: CSV, JSON, TXT formats with automatic validation
- **Luhn Validation**: Automatic card number validation
- **Type Detection**: Visa, Mastercard, Amex, Discover, JCB, Diners, Maestro, UnionPay
- **Profile Generation**: Automatic profile creation using Faker (FR, US, UK, DE, ES, IT)
- **Test Runner**: Sequential and parallel testing modes with pause/resume/cancel
- **Error Detection**: 50+ error codes with categorization
- **Screenshots**: Automatic capture on error/success
- **Structured Logs**: JSON logs with gzip compression
- **Dashboard UI**: Full web interface with real-time updates
- **REST API**: 100+ endpoints for complete control
- **Security**: Automatic masking of sensitive data in all logs (PCI DSS compliant)

## Security

### Automatic Log Masking (P0-CRITICAL)

**All sensitive data is automatically masked in logs** to prevent accidental exposure of payment card information.

#### Protected Data Types

The following data is automatically masked:

1. **Card Numbers (PAN)**: `4111111111111111` → `4111****1111`
2. **CVV/CVC Codes**: `cvv: 123` → `cvv=***`
3. **Email Addresses**: `user@example.com` → `us***@example.com`
4. **API Keys/Tokens**: `api_key: sk_live_123` → `api_key=***REDACTED***`
5. **Passwords/Secrets**: `password: secret` → `password=***REDACTED***`

#### How It Works

Log masking is activated automatically when the addon loads:

```python
# Automatically activated in __init__.py
from .log_masking import setup_all_card_checker_loggers

setup_all_card_checker_loggers()
# All loggers now have automatic masking enabled
```

#### Usage

**No action required** - masking is automatic for all logs:

```python
import logging
logger = logging.getLogger('addon-card-checker')

# These will be automatically masked
logger.info(f"Processing card 4111111111111111")
# Output: "Processing card 4111****1111"

logger.debug(f"CVV check: {cvv}")
# Output: "CVV check: ***"

logger.error(f"Failed: {card_data}")
# Output: "Failed: {'number': '4111****1111', 'cvv': '***'}"
```

#### Manual Masking

For explicit masking of data before logging:

```python
from addons.addon_card_checker.log_masking import mask_data

sensitive_data = {
    "card_number": "4111111111111111",
    "cvv": "123",
    "customer_email": "test@example.com"
}

# Manually mask before logging
masked = mask_data(sensitive_data)
logger.info(f"Data: {masked}")
# Output: Data: {'card_number': '4111****1111', 'cvv': '***', 'customer_email': 'te***@example.com'}
```

#### Compliance

This implementation helps meet:
- **PCI DSS Requirement 3.4**: Render PAN unreadable anywhere it is stored
- **PCI DSS Requirement 10.3**: Log entries must not contain sensitive authentication data
- **GDPR Article 32**: Security of processing (pseudonymization)

#### Testing

Comprehensive tests ensure masking works correctly:

```bash
# Run log masking tests
pytest tests/test_log_masking.py -v
```

#### Advanced Configuration

The masking filter uses intelligent patterns:

- **Card Numbers**: Matches 13-19 digit numbers with various formats (spaces, dashes)
- **CVV Codes**: Matches after keywords (cvv, cvc, security_code, etc.)
- **Preserves Context**: Keeps first 4 and last 4 digits of cards for debugging
- **Recursive**: Works on nested dictionaries and lists
- **Performance**: Minimal overhead (~1-2ms per log entry)

For more details, see `addons/addon-card-checker/log_masking.py`

### Import Rate Limiting (P0-CRITIQUE)

**Automatic protection against DoS attacks and memory saturation** through massive card imports.

#### Overview

The rate limiter prevents:
- **DoS attacks**: Importing 1M cards at once would crash the system
- **Memory saturation**: Large imports consuming all available RAM
- **System instability**: Concurrent massive imports blocking operations
- **Abuse**: Malicious or accidental system overload

#### Default Limits

The rate limiter enforces the following limits by default:

| Limit Type | Default Value | Description |
|------------|---------------|-------------|
| **Per Import** | 10,000 cards | Maximum cards in a single import operation |
| **Per Hour** | 50,000 cards | Maximum cards imported in a rolling 1-hour window |
| **Per Day** | 200,000 cards | Maximum cards imported in a rolling 24-hour window |
| **Operations/Min** | 5 imports | Maximum import operations per minute |

#### How It Works

Rate limiting is automatically enabled when CardManager initializes:

```python
# Automatically enabled in CardManager.__init__
from .import_rate_limiter import ImportRateLimiter

self.rate_limiter = ImportRateLimiter()
```

All import methods automatically check and enforce rate limits:

```python
# Before any import
allowed, reason = self.rate_limiter.check_import_allowed(card_count)
if not allowed:
    raise ValueError(f"Import rate limit exceeded: {reason}")

# After successful import
self.rate_limiter.record_import(imported_count)
```

#### Usage Examples

**Check rate limit status:**

```bash
curl http://localhost:5000/api/card-checker/import/rate-limit/stats
```

Response:
```json
{
  "enabled": true,
  "quota": {
    "max_per_import": 10000,
    "max_per_hour": 50000,
    "max_per_day": 200000,
    "max_imports_per_minute": 5
  },
  "current": {
    "cards_this_hour": 1500,
    "cards_today": 3200,
    "imports_this_minute": 2
  },
  "remaining": {
    "cards_this_hour": 48500,
    "cards_today": 196800,
    "imports_this_minute": 3
  },
  "windows": {
    "minute_expires_in": 45,
    "hour_expires_in": 2134,
    "day_expires_in": 78234
  }
}
```

**Customize limits (admin only):**

```bash
curl -X PUT http://localhost:5000/api/card-checker/import/rate-limit/config \
  -H "Content-Type: application/json" \
  -d '{
    "max_cards_per_import": 5000,
    "max_cards_per_hour": 25000
  }'
```

**Reset rate limits (admin only):**

```bash
curl -X POST http://localhost:5000/api/card-checker/import/rate-limit/reset
```

**Disable rate limiting (NOT recommended):**

```bash
# WARNING: Only use in controlled environments
curl -X POST http://localhost:5000/api/card-checker/import/rate-limit/disable
```

#### Error Handling

When a rate limit is exceeded, the import will fail with a descriptive error:

```python
# Example error messages:
"RATE LIMIT: Import size limit exceeded: 15000 cards requested, max 10000 per import"
"RATE LIMIT: Hourly quota exceeded: 48000/50000 cards used, only 2000 remaining"
"RATE LIMIT: Too many imports: 5 in last minute, max 5. Wait 23s"
"RATE LIMIT: Daily quota exceeded: 195000/200000 cards used, only 5000 remaining"
```

#### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/card-checker/import/rate-limit/stats` | GET | Get current rate limiter statistics |
| `/api/card-checker/import/rate-limit/config` | GET | Get rate limit configuration |
| `/api/card-checker/import/rate-limit/config` | PUT | Update rate limit configuration (admin) |
| `/api/card-checker/import/rate-limit/reset` | POST | Reset all rate limit counters (admin) |
| `/api/card-checker/import/rate-limit/enable` | POST | Enable rate limiting |
| `/api/card-checker/import/rate-limit/disable` | POST | Disable rate limiting (dangerous) |

#### Configuration

Customize limits programmatically:

```python
from import_rate_limiter import ImportQuota

# Create custom quota
custom_quota = ImportQuota(
    max_cards_per_import=5000,
    max_cards_per_hour=25000,
    max_cards_per_day=100000,
    max_imports_per_minute=10
)

# Apply to rate limiter
card_manager.rate_limiter = ImportRateLimiter(custom_quota)
```

Or update existing limits:

```python
# Update specific limits
card_manager.rate_limiter.update_quota(
    max_cards_per_import=8000,
    max_cards_per_hour=40000
)
```

#### Monitoring

Monitor rate limits in real-time through the Dashboard or API:

```python
# Get statistics
stats = card_manager.rate_limiter.get_stats()

print(f"Cards imported this hour: {stats['current']['cards_this_hour']}")
print(f"Remaining capacity: {stats['remaining']['cards_this_hour']}")
print(f"Time until reset: {stats['windows']['hour_expires_in']}s")
```

#### Thread Safety

The rate limiter is thread-safe and can handle concurrent imports safely using `threading.RLock`.

#### Testing

Comprehensive tests ensure rate limiting works correctly:

```bash
# Run rate limiter tests
pytest tests/test_import_rate_limiter.py -v
```

#### Best Practices

1. **Keep Enabled**: Always keep rate limiting enabled in production
2. **Monitor Usage**: Regularly check rate limit statistics
3. **Plan Imports**: For large imports, break them into smaller batches
4. **Set Alerts**: Monitor for rate limit exceeded errors
5. **Adjust Limits**: Configure limits based on your system's capacity

#### Performance Impact

Rate limiting adds minimal overhead:
- Check: ~0.1ms per import
- Record: ~0.1ms per import
- Thread-safe locking: ~0.05ms

For more details, see `addons/addon-card-checker/import_rate_limiter.py`

### BIN Lookup Cache (P1-MAJEUR)

**Automatic caching of BIN lookups to avoid redundant API calls** for large card batches.

#### Problem

Without caching, the system makes a network API call for EVERY card tested:
- **10K cards = 10K API calls** (~60-120s + rate limits)
- **API rate limits** prevent processing large batches
- **Network latency** significantly slows down imports
- **Unnecessary costs** for paid BIN APIs

#### Solution

The BIN cache stores lookup results with TTL-based expiration:
- **TTL-based expiration**: Default 24h, configurable
- **Persistent storage**: Survives restarts
- **Thread-safe**: Safe for concurrent access
- **Auto-cleanup**: Removes expired entries automatically

#### Performance Impact

| Scenario | Without Cache | With Cache | Improvement |
|----------|--------------|------------|-------------|
| 10K cards (100 unique BINs) | 10K calls (~60-120s) | 100 calls (~6-12s) | **10-20x faster** |
| 50K cards (500 unique BINs) | 50K calls (~300-600s) | 500 calls (~30-60s) | **10-20x faster** |
| Cache hit rate | 0% | 90-95% | - |

#### How It Works

The cache is automatically used when BINChecker is initialized:

```python
# Automatically enabled in BINChecker.__init__
from .bin_cache import BINCache

self.cache = BINCache(data_dir, default_ttl=86400)
```

All BIN lookups automatically check the cache first:

```python
# 1. Try cache first
cached = self.cache.get(bin_number)
if cached:
    return cached  # Cache hit - no API call

# 2. Cache miss - do API call
info = api_lookup(bin_number)

# 3. Cache the result
self.cache.set(bin_number, info)
```

#### Usage Examples

**Check cache statistics:**

```bash
curl http://localhost:5000/api/card-checker/advanced/bin/cache/stats
```

Response:
```json
{
  "total_entries": 1500,
  "active_entries": 1450,
  "expired_entries": 50,
  "hits": 45000,
  "misses": 2500,
  "hit_rate": 94.74,
  "cleanups": 12,
  "cache_file": "/path/to/data/bin_cache.json",
  "default_ttl": 86400
}
```

**Clear cache (force fresh lookups):**

```bash
curl -X POST http://localhost:5000/api/card-checker/advanced/bin/cache/clear
```

**Update cache TTL:**

```bash
curl -X PUT http://localhost:5000/api/card-checker/advanced/bin/cache/ttl \
  -H "Content-Type: application/json" \
  -d '{"ttl": 43200}'
```

**Refresh a specific BIN:**

```bash
# Reset TTL for a specific BIN (6 digits)
curl -X POST http://localhost:5000/api/card-checker/advanced/bin/cache/refresh/411111
```

#### Configuration

Configure cache TTL in config:

```json
{
  "advanced_features_config": {
    "bin_cache_ttl": 86400,
    "bin_api_enabled": true
  }
}
```

Or programmatically:

```python
# Change default TTL for new entries
bin_checker.set_cache_ttl(43200)  # 12 hours

# Clear all cache
bin_checker.clear_cache()

# Refresh specific entry
bin_checker.refresh_cache_entry("411111")
```

#### Cache Entry Structure

Each cache entry contains:

```json
{
  "bin": "411111",
  "brand": "visa",
  "type": "credit",
  "bank": "Chase",
  "country": "United States",
  "country_code": "US",
  "cached_at": 1709876543.123,
  "ttl": 86400
}
```

#### API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/advanced/bin/cache/stats` | GET | Get cache statistics |
| `/advanced/bin/cache/clear` | POST | Clear all cache entries |
| `/advanced/bin/cache/ttl` | PUT | Update default TTL |
| `/advanced/bin/cache/refresh/{bin}` | POST | Refresh specific entry |

#### Monitoring

Monitor cache performance through the API:

```python
# Get statistics
stats = bin_checker.get_cache_stats()

print(f"Hit rate: {stats['hit_rate']}%")
print(f"Active entries: {stats['active_entries']}")
print(f"Total hits: {stats['hits']}")
```

#### Thread Safety

The cache is fully thread-safe:
- Uses `threading.RLock` for all operations
- Safe for concurrent access from multiple threads
- No race conditions on save/load

#### Auto-Cleanup

Expired entries are automatically cleaned up:
- Runs every 100 cache gets (minimal overhead)
- Removes all expired entries
- Updates cache file

#### Best Practices

1. **Set Appropriate TTL**:
   - 24h for stable BIN databases
   - 1h for frequently changing data

2. **Monitor Hit Rate**:
   - Target 90%+ hit rate for large batches
   - Low hit rate indicates diverse BINs

3. **Clear When Needed**:
   - After BIN database updates
   - When cache is corrupted

4. **Regular Monitoring**:
   - Check cache stats periodically
   - Monitor for excessive misses

#### Performance Overhead

Cache operations add minimal overhead:
- Get: ~0.01ms per lookup
- Set: ~0.1ms per save (includes disk write)
- Cleanup: ~1ms per 100 entries (runs every 100 gets)

For more details, see `addons/addon-card-checker/bin_cache.py`

## Installation

The addon is automatically loaded when placed in the `addons/` directory.

```json
// In addons.json, add:
"addon-card-checker"
```

### Dependencies

- Python 3.8+
- Flask (for API)
- Faker (for profile generation)

## Quick Start

### 1. Import Cards

```python
from addons.addon_card_checker.card_manager import CardManager
from pathlib import Path

data_dir = Path("data")
manager = CardManager(data_dir)

# Import from CSV
imported, skipped, errors = manager.import_csv("path/to/cards.csv")
print(f"Imported: {imported}, Skipped: {skipped}")

# Or import from JSON
imported, skipped, errors = manager.import_json("path/to/cards.json")

# Or auto-detect format
imported, skipped, errors = manager.import_auto("path/to/cards.txt")
```

### 2. Generate Profiles

```python
from addons.addon_card_checker.profile_generator import ProfileGenerator

config = {"profile_strategy": "realistic"}
generator = ProfileGenerator(data_dir, config)

# Get pending cards
cards = manager.get_pending()

# Generate profiles for all cards
for card in cards:
    profile = generator.generate(card.to_dict(), strategy="realistic")
    print(f"Generated profile: {profile.name}")
```

### 3. Run Tests

```python
from addons.addon_card_checker.test_runner import TestRunner
from addons.addon_card_checker.result_tracker import ResultTracker
from addons.addon_card_checker.error_detector import ErrorDetector
from addons.addon_card_checker.screenshot_manager import ScreenshotManager
from addons.addon_card_checker.log_manager import LogManager

# Initialize managers
result_tracker = ResultTracker(data_dir)
error_detector = ErrorDetector()
screenshot_manager = ScreenshotManager(data_dir / "screenshots")
log_manager = LogManager(data_dir / "logs")

runner = TestRunner(
    card_manager=manager,
    profile_generator=generator,
    result_tracker=result_tracker,
    error_detector=error_detector,
    screenshot_manager=screenshot_manager,
    log_manager=log_manager,
    config={"parallel_enabled": True, "max_workers": 3}
)

# Create and start session
session = runner.create_session(
    card_ids=["card_123", "card_456"],
    site_configs=["amazon.json", "ebay.json"],
    mode="parallel",
    parallel_workers=3
)
runner.start_session(session)

# Monitor progress
while not session.is_complete:
    status = runner.get_current_session()
    print(f"Progress: {status['progress']}%")
    time.sleep(5)
```

### 4. Check Results

```python
# Get statistics
stats = result_tracker.get_statistics()
print(f"Success rate: {stats['success_rate']}%")
print(f"Total tests: {stats['total']}")

# Get best cards
best = result_tracker.get_best_cards(10)
for card in best:
    print(f"{card['card_id']}: {card['success_count']} successes")

# Get card/site matrix
matrix = result_tracker.get_card_site_matrix()
```

## Configuration

Configuration is stored in `data/addon_card_checker_config.json`:

```json
{
  "parallel_enabled": true,
  "max_workers": 3,
  "auto_generate_profiles": true,
  "profile_strategy": "realistic",
  "screenshot_on_error": true,
  "screenshot_on_success": false,
  "screenshot_dir": "screenshots/card_checker",
  "log_level": "INFO",
  "cooldown_between_tests_ms": 1000,
  "timeout_per_test_ms": 60000,
  "retry_on_error": true,
  "max_retries": 2,
  "save_results_realtime": true,
  "modules": {
    "integrations": false,
    "security": false,
    "bin_checker": false,
    "threeds_handler": false,
    "smart_tester": false,
    "categorizer": false,
    "bulk_operations": false,
    "extended_features": false,
    "auth_mode": false,
    "threeds_advanced": false
  }
}
```

### Configuration Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `parallel_enabled` | bool | true | Enable parallel testing |
| `max_workers` | int | 3 | Maximum parallel workers |
| `auto_generate_profiles` | bool | true | Auto-generate profiles for cards |
| `profile_strategy` | string | "realistic" | Profile generation strategy |
| `screenshot_on_error` | bool | true | Take screenshot on error |
| `screenshot_on_success` | bool | false | Take screenshot on success |
| `cooldown_between_tests_ms` | int | 1000 | Delay between tests (ms) |
| `timeout_per_test_ms` | int | 60000 | Timeout per test (ms) |
| `retry_on_error` | bool | true | Retry on error |
| `max_retries` | int | 2 | Maximum retry attempts |

### BIN Cache Configuration

The BIN cache dramatically reduces API calls for large card batches:

```json
{
  "advanced_features_config": {
    "bin_api_enabled": true,
    "bin_cache_ttl": 86400
  }
}
```

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `bin_cache_ttl` | int | 86400 | Cache TTL in seconds (24h) |
| `bin_api_enabled` | bool | true | Enable external BIN API lookups |

**Performance Impact:**
- **Without cache**: 10K cards = 10K API calls (~60-120s + rate limits)
- **With cache**: 10K cards = ~100 unique BINs = 100 API calls (~6-12s)
- **Cache hit rate**: Typically 90-95% on large batches

## API Reference

All endpoints are prefixed with `/api/card-checker`.

### Cards

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/cards` | List all cards (supports filters: status, type, bin) |
| POST | `/cards` | Create a card |
| POST | `/cards/import` | Import cards from file |
| GET | `/cards/{id}` | Get card details |
| GET | `/cards/{id}/detail` | Get detailed card view with history |
| PUT | `/cards/{id}` | Update a card |
| DELETE | `/cards/{id}` | Delete a card |
| DELETE | `/cards` | Delete all cards (?confirm=true) |
| GET | `/cards/statistics` | Get card statistics |

### Profiles

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/profiles` | List all profiles |
| POST | `/profiles/{card_id}/generate` | Generate profile for card |
| POST | `/profiles/{card_id}/variants` | Generate multiple profile variants |
| GET | `/profiles/{card_id}/variants` | Get profile variants |

### Tests

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/tests/start` | Start test session |
| GET | `/tests/status` | Get current session status |
| POST | `/tests/pause` | Pause current session |
| POST | `/tests/resume` | Resume paused session |
| POST | `/tests/cancel` | Cancel current session |
| POST | `/tests/quick` | Run single quick test |

### Sessions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/sessions` | List test sessions |
| GET | `/sessions/{id}` | Get session details |
| POST | `/sessions/{id}/resume` | Resume from checkpoint |
| DELETE | `/sessions/{id}` | Delete session |

### Results

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/results` | List results (filters: card_id, site_config, status, limit, offset) |
| GET | `/results/{id}` | Get single result |
| GET | `/results/statistics` | Get result statistics |
| GET | `/results/matrix` | Get card/site matrix |
| GET | `/results/timeline` | Get timeline data |
| GET | `/results/errors` | Get error distribution |
| GET | `/results/best-cards` | Get best performing cards |
| GET | `/results/best-sites` | Get best performing sites |
| GET | `/results/site/{name}` | Get results for site |
| DELETE | `/results` | Delete all results (?confirm=true) |

### Export

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/export/csv` | Export as CSV |
| GET | `/export/json` | Export as JSON |
| GET | `/export/report` | Export full report |
| GET | `/export/matrix` | Export matrix as CSV |
| POST | `/export/encrypted` | Export encrypted (requires security module) |

### Error Codes

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/error-codes` | List all error codes |
| GET | `/error-codes/statistics` | Get error statistics |

### Screenshots & Logs

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/screenshots` | List screenshots |
| GET | `/screenshots/statistics` | Screenshot statistics |
| GET | `/logs` | Get recent logs |
| GET | `/logs/live` | Get live logs (current session) |
| GET | `/logs/statistics` | Log statistics |

### Configuration

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/config` | Get configuration |
| PUT | `/config` | Update configuration |
| GET | `/modules` | List loaded modules |
| GET | `/health` | Health check |
| GET | `/dashboard` | Get all dashboard data |

### Advanced Features (require modules)

| Method | Endpoint | Module | Description |
|--------|----------|--------|-------------|
| POST | `/advanced/bin/lookup` | bin_checker | BIN lookup |
| GET | `/advanced/bin/statistics` | bin_checker | BIN statistics |
| GET | `/advanced/bin/cache/stats` | bin_checker | BIN cache statistics |
| POST | `/advanced/bin/cache/clear` | bin_checker | Clear BIN cache |
| PUT | `/advanced/bin/cache/ttl` | bin_checker | Update cache TTL |
| POST | `/advanced/bin/cache/refresh/{bin}` | bin_checker | Refresh cache entry |
| POST | `/advanced/3ds/detect` | threeds_handler | Detect 3DS |
| POST | `/advanced/smart/prioritize` | smart_tester | Prioritize cards |
| GET | `/advanced/categorize` | categorizer | Categorize cards |
| POST | `/advanced/bulk/import` | bulk_operations | Bulk import |

### Auth Mode (Phase 16)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/auth/mode` | Get auth mode status |
| POST | `/auth/mode` | Enable/disable auth-only mode |
| GET | `/auth/sites` | List auth sites |
| GET | `/auth/statistics` | Auth statistics |

### 3DS Advanced (Phase 17)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/3ds/detect` | Advanced 3DS detection |
| POST | `/3ds/predict` | Predict 3DS likelihood |
| GET | `/3ds/bin/{bin6}` | Get BIN 3DS profile |
| GET | `/3ds/cards/3ds-free` | Get cards without 3DS |

## Card Formats

### CSV

```csv
number,expiry_month,expiry_year,cvv,cardholder_name
4111111111111111,12,2027,123,JOHN DOE
5500000000000004,06,2026,456,JANE SMITH
```

### JSON

```json
{
  "cards": [
    {
      "number": "4111111111111111",
      "expiry_month": "12",
      "expiry_year": "2027",
      "cvv": "123",
      "cardholder_name": "JOHN DOE"
    }
  ]
}
```

### TXT (pipe-separated)

```
4111111111111111|12|2027|123|JOHN DOE
5500000000000004|06|2026|456|JANE SMITH
```

## Error Codes

The system detects 50+ error codes categorized as:

### Success (2 codes)
- `approved` - Transaction approved
- `partial_approval` - Partial amount approved

### Card Declined (8 codes)
- `declined` - Generic decline
- `do_not_honor` - Do not honor
- `insufficient_funds` - Insufficient funds
- `over_limit` - Over credit limit
- `restricted_card` - Restricted card
- `pickup_card` - Pick up card
- `lost_card` - Lost card
- `stolen_card` - Stolen card

### Invalid Card (6 codes)
- `invalid_card` - Invalid card number
- `expired_card` - Card expired
- `cvv_invalid` - CVV mismatch
- `invalid_expiry` - Invalid expiry date
- `card_not_supported` - Card type not supported
- `test_card` - Test card detected

### Fraud (5 codes)
- `fraud_suspected` - Fraud suspected
- `blocked_card` - Card blocked
- `high_risk` - High risk transaction
- `velocity_exceeded` - Too many attempts
- `address_mismatch` - AVS mismatch

### 3D Secure (5 codes)
- `3ds_required` - 3DS required
- `3ds_failed` - 3DS verification failed
- `3ds_timeout` - 3DS timeout
- `3ds_cancelled` - 3DS cancelled by user
- `3ds_challenge` - 3DS challenge required

### Network/Gateway (6 codes)
- `network_error` - Network error
- `gateway_error` - Gateway error
- `timeout` - Request timeout
- `processor_error` - Processor error
- `connection_failed` - Connection failed
- `ssl_error` - SSL/TLS error

### Site Errors (8 codes)
- `site_error` - Site error (5xx)
- `captcha_required` - CAPTCHA required
- `captcha_failed` - CAPTCHA failed
- `bot_detected` - Bot detected
- `geo_blocked` - Geographic restriction
- `session_expired` - Session expired
- `cart_empty` - Cart empty
- `out_of_stock` - Product out of stock

### Anti-Fraud Systems (10+ codes)
- `riskified_declined` - Riskified declined
- `signifyd_declined` - Signifyd declined
- `sift_blocked` - Sift blocked
- `kount_declined` - Kount declined
- `forter_blocked` - Forter blocked
- And more...

## Optional Modules

Enable additional features by setting `modules.{name}: true` in config:

| Module | RAM | Description |
|--------|-----|-------------|
| `addon-card-checker-3ds` | ~2MB | 3D Secure handling |
| `addon-card-checker-stealth` | ~5MB | Anti-detection |
| `addon-card-checker-cooldown` | ~2MB | Rate limiting |
| `addon-card-checker-balance` | ~3MB | Balance discovery |
| `addon-card-checker-bank` | ~5MB | BIN database |

### Internal Modules

| Module | Description |
|--------|-------------|
| `integrations` | Queue, Orchestration, Proxy, Notifications |
| `security` | Encryption, Masking, Audit |
| `bin_checker` | BIN lookup, country detection |
| `threeds_handler` | 3DS detection and handling |
| `smart_tester` | Smart prioritization |
| `categorizer` | Auto-categorization (live/dead) |
| `bulk_operations` | Bulk import/export |
| `extended_features` | BIN DB, site analysis, webhooks |
| `auth_mode` | Auth-only mode ($0/$1 auth) |
| `threeds_advanced` | Advanced 3DS prediction |

## Examples

### Example: Filter and Test Cards

```python
# Get only Visa cards
visa_cards = manager.get_all({"type": "visa"})

# Get pending cards
pending = manager.get_pending()

# Test a single card quickly
result = runner.quick_test("card_123", "amazon.json")
print(f"Result: {result['status']}")
```

### Example: Export Results

```python
# Export to CSV
with open("results.csv", "w") as f:
    f.write(result_tracker.export_csv())

# Export full report
report = result_tracker.export_json()
```

### Example: Use with Dashboard API

```bash
# Start a test session
curl -X POST http://localhost:8766/api/card-checker/tests/start \
  -H "Content-Type: application/json" \
  -d '{"card_ids": ["card_123"], "site_configs": ["amazon.json"]}'

# Check status
curl http://localhost:8766/api/card-checker/tests/status

# Get results
curl http://localhost:8766/api/card-checker/results?limit=10
```

## FAQ

### How do I import cards from a custom format?

Use the `import_txt` method with a custom separator:
```python
manager.import_txt("cards.txt", separator=",")
```

### How do I test cards in parallel?

Set `parallel_enabled: true` in config and specify workers:
```python
session = runner.create_session(
    card_ids=card_ids,
    site_configs=sites,
    mode="parallel",
    parallel_workers=5
)
```

### How do I get notified of results?

Enable the `integrations` module and configure notifications:
```json
{
  "modules": {"integrations": true},
  "integrations_config": {
    "notifications": {
      "on_success": true,
      "on_failure": true
    }
  }
}
```

### How do I filter cards by country?

Enable the `bin_checker` module:
```python
# Via API
POST /api/card-checker/advanced/bin/filter
{"country_code": "FR"}
```

### What's the difference between sequential and parallel mode?

- **Sequential**: Tests one card at a time, safer but slower
- **Parallel**: Tests multiple cards simultaneously, faster but may trigger anti-fraud

### How do I resume a failed session?

Sessions automatically save checkpoints. Resume with:
```python
session = runner.resume_from_checkpoint(session_id)
runner.start_session(session)
```

Or via API:
```bash
curl -X POST http://localhost:8766/api/card-checker/sessions/{id}/resume
```

## License

Part of Camoufox Optimizer. For authorized use only.
