# Addon Browser Stealth

Advanced browser anti-detection and session management for Swiftfox.

## Overview

This addon provides two main components for browser automation stealth:

1. **Fingerprint Randomization**: Randomize browser fingerprints to avoid detection
2. **Session Pool Management**: Manage a pool of pre-warmed browser sessions

## Features

### Fingerprint Randomization

- **Canvas Fingerprinting**: Add noise to canvas rendering
- **WebGL Fingerprinting**: Randomize WebGL vendor and renderer
- **Audio Fingerprinting**: Modify audio context fingerprints
- **Screen Properties**: Randomize resolution, color depth, pixel ratio
- **User-Agent**: Rotate between realistic user-agent strings
- **Timezone/Locale**: Randomize timezone and language settings
- **Hardware**: Modify CPU cores, memory, touch points
- **Fonts**: Control which fonts appear available

### Session Pool Management

- **Pre-warmed Sessions**: Pool of ready-to-use browser sessions
- **Cookie Persistence**: Save and restore cookies between sessions
- **Session Rotation**: Automatic rotation to prevent fingerprinting
- **Warmup URLs**: Pre-navigate sessions to target sites
- **Health Monitoring**: Track session age, usage, and health
- **Auto-scaling**: Adjust pool size based on demand
- **Concurrent Management**: Handle multiple sessions simultaneously

## Installation

### Required Dependencies

```bash
# For fingerprint randomization (no dependencies)
# Completely standalone

# For session pool management
pip install camoufox  # Preferred
# OR
pip install playwright
```

## Quick Start

### Fingerprint Randomization

```python
from addons.addon_browser_stealth import FingerprintRandomizer

# Create randomizer
randomizer = FingerprintRandomizer()

# Generate a unique fingerprint profile
profile = randomizer.generate_profile()

# Apply to Playwright/Camoufox page
await randomizer.apply_to_page(page, profile)

# Your page now has randomized fingerprints!
await page.goto("https://example.com")
```

### Session Pool Management

```python
from addons.addon_browser_stealth import SessionPoolManager, SessionConfig
from pathlib import Path

# Configure pool
config = SessionConfig(
    pool_size=3,
    warmup_url="https://example.com",
    max_age=3600,
    max_uses=10,
    cookie_persistence=True
)

# Create pool
pool = SessionPoolManager(config, Path("./data"))
await pool.initialize()

# Get a session
session = await pool.get_session()
page = session.page

# Use the session
await page.goto("https://target-site.com")

# Release when done
await pool.release_session(session)

# Shutdown
await pool.shutdown()
```

### Combined Usage

```python
from addons.addon_browser_stealth import (
    FingerprintRandomizer,
    SessionPoolManager,
    SessionConfig,
    SessionContext
)

# Setup
randomizer = FingerprintRandomizer()
pool = SessionPoolManager(SessionConfig(), Path("./data"))
await pool.initialize()

# Use with context manager
async with SessionContext(pool) as session:
    # Apply fingerprint randomization
    profile = randomizer.generate_profile()
    await randomizer.apply_to_page(session.page, profile)

    # Use the stealth session
    await session.page.goto("https://protected-site.com")

    # Session is automatically released on exit
```

## Configuration

### FingerprintConfig

Customize fingerprint randomization:

```python
from addons.addon_browser_stealth import FingerprintConfig, FingerprintRandomizer

config = FingerprintConfig(
    enable_canvas=True,
    canvas_noise_level=0.01,
    enable_webgl=True,
    enable_audio=True,
    enable_timezone=True,
    enable_screen=True,
    enable_user_agent=True,
    enable_fonts=True,
    enable_hardware=True,
    screen_resolutions=[
        (1920, 1080),
        (1366, 768),
        (2560, 1440)
    ]
)

randomizer = FingerprintRandomizer(config)
```

### SessionConfig

Customize session pool:

```python
from addons.addon_browser_stealth import SessionConfig

config = SessionConfig(
    pool_size=5,                # Number of sessions to maintain
    warmup_url="https://example.com",
    max_age=3600,              # Max session age (seconds)
    max_uses=10,               # Max uses before recycling
    warmup_enabled=True,
    cookie_persistence=True,
    rotation_interval=300,     # Session rotation interval
    cleanup_interval=60,       # Cleanup task interval
    max_concurrent=5           # Max concurrent sessions
)
```

## API Reference

### FingerprintRandomizer

#### Methods

- `generate_profile() -> FingerprintProfile`: Generate random fingerprint profile
- `await apply_to_page(page, profile)`: Apply profile to browser page
- `randomize_canvas(profile) -> str`: Get canvas randomization script
- `randomize_webgl(profile) -> str`: Get WebGL randomization script
- `get_random_user_agent() -> str`: Get random user-agent

### SessionPoolManager

#### Methods

- `await initialize()`: Initialize the session pool
- `await shutdown()`: Shutdown and cleanup all sessions
- `await get_session(timeout=30.0) -> BrowserSession`: Get available session
- `await release_session(session)`: Release session back to pool
- `await warmup_session(session)`: Warmup a session
- `await rotate_sessions()`: Rotate oldest session
- `await cleanup_old_sessions()`: Clean up expired sessions
- `await scale_pool(new_size)`: Scale pool to new size
- `get_pool_stats() -> Dict`: Get pool statistics

## Fingerprint Profile Structure

A generated profile contains:

```python
profile = {
    "canvas": {
        "noise": 0.008,
        "seed": "abc123..."
    },
    "webgl": {
        "vendor": "Google Inc.",
        "renderer": "ANGLE (NVIDIA GeForce...)",
        "unmasked_vendor": "NVIDIA Corporation",
        "unmasked_renderer": "GeForce GTX 1660 Ti..."
    },
    "audio": {
        "noise": 0.005,
        "seed": "def456..."
    },
    "timezone": "America/New_York",
    "locale": "en-US",
    "languages": ["en-US", "en"],
    "screen": {
        "width": 1920,
        "height": 1080,
        "color_depth": 24,
        "pixel_ratio": 1.0
    },
    "user_agent": "Mozilla/5.0...",
    "platform": "Win32",
    "vendor": "Google Inc.",
    "hardware": {
        "concurrency": 8,
        "memory": 16,
        "touch_points": 0
    },
    "fonts": ["Arial", "Verdana", ...],
    "profile_id": "abc123...",
    "created_at": "2026-02-11T..."
}
```

## Use Cases

### Web Scraping

```python
# Rotate fingerprints for each request
for url in urls:
    profile = randomizer.generate_profile()
    async with SessionContext(pool) as session:
        await randomizer.apply_to_page(session.page, profile)
        await session.page.goto(url)
        # Scrape data...
```

### Multi-Account Management

```python
# Different fingerprint per account
accounts = ["user1", "user2", "user3"]
for account in accounts:
    profile = randomizer.generate_profile()
    async with SessionContext(pool) as session:
        await randomizer.apply_to_page(session.page, profile)
        # Login as account...
```

### A/B Testing

```python
# Test site with different browser profiles
configs = [
    {"platform": "Windows", "screen": (1920, 1080)},
    {"platform": "Mac", "screen": (2560, 1440)},
]

for config in configs:
    profile = randomizer.generate_profile()
    # Apply config-specific modifications...
```

## Session Pool Statistics

Monitor your session pool:

```python
stats = pool.get_pool_stats()

print(f"Total sessions: {stats['total_sessions']}")
print(f"Active sessions: {stats['active_sessions']}")
print(f"Ready sessions: {stats['ready_sessions']}")
print(f"Total created: {stats['total_created']}")
print(f"Total recycled: {stats['total_recycled']}")

# Per-session details
for session_info in stats['sessions']:
    print(f"Session {session_info['session_id']}:")
    print(f"  State: {session_info['state']}")
    print(f"  Age: {session_info['age']}s")
    print(f"  Uses: {session_info['use_count']}")
```

## Best Practices

1. **Fingerprint Consistency**: Use the same profile for a session's lifetime
2. **Session Warmup**: Enable warmup for more realistic behavior
3. **Cookie Persistence**: Maintain cookies for authenticated sessions
4. **Pool Sizing**: Size pool based on concurrent needs (typically 3-5)
5. **Rotation**: Regular rotation prevents long-term fingerprinting
6. **Monitoring**: Track pool stats to detect issues

## Architecture

Both components are autonomous with zero dependencies on other Swiftfox addons.

### Fingerprint Randomizer
- Pure JavaScript injection
- No external dependencies
- Compatible with any Playwright/Camoufox setup

### Session Pool Manager
- Async/await throughout
- Background task management
- Graceful degradation (Camoufox → Playwright)

## Browser Compatibility

- **Camoufox**: Full support (recommended)
- **Playwright Chromium**: Full support
- **Playwright Firefox**: Partial support (some fingerprints may not work)
- **Playwright WebKit**: Partial support

## Examples

See the `examples/` directory for complete examples:

- `example_fingerprint.py`: Fingerprint randomization examples
- `example_session_pool.py`: Session pool management
- `example_combined.py`: Combined stealth automation

## Version History

### 1.0.0 (2026-02-11)
- Initial release
- Extracted from addon-card-checker
- Fingerprint randomization (canvas, WebGL, audio, etc.)
- Session pool management with warmup
- Cookie persistence
- Auto-rotation and cleanup

## License

Part of the Swiftfox project.

## Author

Swiftfox Team
