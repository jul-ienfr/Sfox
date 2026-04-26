"""
Example usage of addon-browser-stealth

This example demonstrates:
- Fingerprint randomization
- Session pool management
- Combined usage for stealth automation
"""

import asyncio
import sys
from pathlib import Path
import json

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from addons.addon_browser_stealth import (
    FingerprintRandomizer,
    FingerprintConfig,
    SessionPoolManager,
    SessionConfig,
    SessionContext
)


async def example_fingerprint_basic():
    """Basic fingerprint randomization"""
    print("=== Basic Fingerprint Randomization ===\n")

    randomizer = FingerprintRandomizer()

    # Generate 3 different profiles
    print("Generating 3 unique fingerprint profiles:\n")
    for i in range(3):
        profile = randomizer.generate_profile()

        print(f"Profile {i+1}:")
        print(f"  Profile ID: {profile.profile_id}")
        print(f"  User-Agent: {profile.user_agent}")
        print(f"  Platform: {profile.platform}")
        print(f"  Screen: {profile.screen_width}x{profile.screen_height}")
        print(f"  WebGL Vendor: {profile.webgl_vendor}")
        print(f"  Timezone: {profile.timezone}")
        print(f"  Locale: {profile.locale}")
        print(f"  Hardware Cores: {profile.hardware_concurrency}")
        print(f"  Device Memory: {profile.device_memory}GB")
        print()


async def example_fingerprint_custom():
    """Custom fingerprint configuration"""
    print("\n=== Custom Fingerprint Configuration ===\n")

    # Create custom config
    config = FingerprintConfig(
        enable_canvas=True,
        canvas_noise_level=0.05,  # Higher noise
        enable_webgl=True,
        enable_audio=False,  # Disable audio randomization
        enable_screen=True,
        screen_resolutions=[
            (1920, 1080),  # Only allow Full HD
            (2560, 1440)   # Or 2K
        ]
    )

    randomizer = FingerprintRandomizer(config)
    profile = randomizer.generate_profile()

    print("Custom profile generated:")
    print(f"  Screen resolution: {profile.screen_width}x{profile.screen_height}")
    print(f"  Canvas noise level: {profile.canvas_noise:.4f}")
    print(f"  Audio randomization: {config.enable_audio}")


async def example_fingerprint_scripts():
    """Generate randomization scripts"""
    print("\n=== Fingerprint Randomization Scripts ===\n")

    randomizer = FingerprintRandomizer()
    profile = randomizer.generate_profile()

    # Generate scripts
    canvas_script = randomizer.randomize_canvas(profile)
    webgl_script = randomizer.randomize_webgl(profile)

    print("Canvas randomization script generated:")
    print(f"  Length: {len(canvas_script)} characters")
    print(f"  Noise seed: {profile.canvas_seed[:16]}...")

    print("\nWebGL randomization script generated:")
    print(f"  Length: {len(webgl_script)} characters")
    print(f"  Vendor: {profile.webgl_vendor}")
    print(f"  Renderer: {profile.webgl_renderer[:50]}...")


async def example_session_pool_basic():
    """Basic session pool management"""
    print("\n\n=== Basic Session Pool Management ===\n")

    # Configure pool
    config = SessionConfig(
        pool_size=2,
        warmup_enabled=False,  # Disabled for demo
        cookie_persistence=False
    )

    # Create pool
    data_dir = Path("./temp_session_data")
    data_dir.mkdir(exist_ok=True)

    pool = SessionPoolManager(config, data_dir)

    # Note: This example doesn't actually initialize the pool
    # as it requires browser installation
    print("Session pool configuration:")
    print(f"  Pool size: {config.pool_size}")
    print(f"  Max age: {config.max_age}s")
    print(f"  Max uses per session: {config.max_uses}")
    print(f"  Warmup enabled: {config.warmup_enabled}")
    print(f"  Cookie persistence: {config.cookie_persistence}")

    # Clean up
    import shutil
    if data_dir.exists():
        shutil.rmtree(data_dir)


async def example_session_pool_stats():
    """Session pool statistics"""
    print("\n=== Session Pool Statistics ===\n")

    config = SessionConfig(pool_size=3)
    pool = SessionPoolManager(config, Path("./temp_data"))

    # Simulate pool stats (without actual initialization)
    print("Example pool statistics:")
    print("""
    {
        "timestamp": "2026-02-11T10:30:00",
        "total_sessions": 3,
        "active_sessions": 1,
        "ready_sessions": 2,
        "total_created": 5,
        "total_recycled": 2,
        "total_expired": 0,
        "sessions": [
            {
                "session_id": "session_0_1234567890",
                "state": "in_use",
                "age": 1523.5,
                "idle_time": 10.2,
                "use_count": 3
            },
            {
                "session_id": "session_1_1234567891",
                "state": "ready",
                "age": 1200.0,
                "idle_time": 300.0,
                "use_count": 5
            },
            {
                "session_id": "session_2_1234567892",
                "state": "ready",
                "age": 800.5,
                "idle_time": 150.0,
                "use_count": 2
            }
        ]
    }
    """)


async def example_combined_concept():
    """Demonstrate combined usage concept"""
    print("\n=== Combined Usage Concept ===\n")

    print("""
Combining fingerprint randomization with session pool:

1. Initialize session pool
   pool = SessionPoolManager(config, data_dir)
   await pool.initialize()

2. Get a session from pool
   session = await pool.get_session()

3. Apply fingerprint randomization
   randomizer = FingerprintRandomizer()
   profile = randomizer.generate_profile()
   await randomizer.apply_to_page(session.page, profile)

4. Use the stealth session
   await session.page.goto("https://target-site.com")
   # Session has:
   # - Pre-warmed browser
   # - Randomized fingerprints
   # - Cookie persistence
   # - Realistic behavior

5. Release session
   await pool.release_session(session)

Benefits:
- Faster execution (pre-warmed sessions)
- Better anti-detection (randomized fingerprints)
- Session reuse (cookie persistence)
- Automatic rotation (prevent long-term tracking)
    """)


async def example_fingerprint_export():
    """Export fingerprint profile"""
    print("\n=== Fingerprint Profile Export ===\n")

    randomizer = FingerprintRandomizer()
    profile = randomizer.generate_profile()

    # Export to dictionary
    profile_dict = profile.to_dict()

    print("Exported profile to JSON:")
    print(json.dumps(profile_dict, indent=2)[:500])
    print("...")

    # Save to file
    output_file = Path("./fingerprint_profile.json")
    with open(output_file, 'w') as f:
        json.dump(profile_dict, f, indent=2)

    print(f"\nProfile saved to: {output_file}")

    # Clean up
    output_file.unlink()


async def example_user_agent_rotation():
    """User-Agent rotation"""
    print("\n=== User-Agent Rotation ===\n")

    randomizer = FingerprintRandomizer()

    print("Generating 5 different User-Agents:\n")
    for i in range(5):
        ua = randomizer.get_random_user_agent()
        print(f"{i+1}. {ua}")


async def example_session_config_variants():
    """Different session pool configurations"""
    print("\n\n=== Session Pool Configuration Variants ===\n")

    configs = {
        "Fast Rotation": SessionConfig(
            pool_size=5,
            max_age=1800,      # 30 minutes
            max_uses=5,        # Few uses per session
            rotation_interval=300  # Rotate every 5 minutes
        ),
        "Long-lived Sessions": SessionConfig(
            pool_size=2,
            max_age=7200,      # 2 hours
            max_uses=50,       # Many uses
            rotation_interval=1800  # Rotate every 30 minutes
        ),
        "High-Performance": SessionConfig(
            pool_size=10,
            max_concurrent=10,
            warmup_enabled=True,
            cookie_persistence=True
        )
    }

    for name, config in configs.items():
        print(f"{name}:")
        print(f"  Pool size: {config.pool_size}")
        print(f"  Max age: {config.max_age}s")
        print(f"  Max uses: {config.max_uses}")
        print(f"  Rotation interval: {config.rotation_interval}s")
        print()


async def main():
    """Run all examples"""
    print("=" * 60)
    print("Addon Browser Stealth - Examples")
    print("=" * 60)

    await example_fingerprint_basic()
    await example_fingerprint_custom()
    await example_fingerprint_scripts()
    await example_session_pool_basic()
    await example_session_pool_stats()
    await example_combined_concept()
    await example_fingerprint_export()
    await example_user_agent_rotation()
    await example_session_config_variants()

    print("\n" + "=" * 60)
    print("All examples completed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
