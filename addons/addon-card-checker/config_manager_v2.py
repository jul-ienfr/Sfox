"""
Config Manager V2 - Simplified configuration with presets.

Replaces the complex 380+ line DEFAULT_CONFIG with 3 simple profiles:
- development: For dev/testing with debug logging
- production: For production with all security features
- testing: For automated tests and CI/CD

Key improvements:
- 3 preset profiles instead of massive config
- Easy switching between environments
- Automatic validation
- Hot reload support
- Backward compatible with old configs
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, asdict, field
from enum import Enum

logger = logging.getLogger("addon-card-checker.config_v2")


class ConfigPreset(Enum):
    """Available configuration presets."""
    DEVELOPMENT = "development"
    PRODUCTION = "production"
    TESTING = "testing"


@dataclass
class ConfigProfile:
    """Configuration profile metadata."""
    name: str
    description: str
    preset: ConfigPreset
    config: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "preset": self.preset.value,
            "config": self.config
        }


class ConfigManagerV2:
    """Simplified configuration manager with preset profiles."""

    # Directory containing preset files
    PRESETS_DIR = Path("data") / "config_presets"

    # User config file (overrides preset)
    USER_CONFIG_FILE = Path("data") / "addon_card_checker_config.json"

    # Minimal defaults (fallback if presets not found)
    MINIMAL_DEFAULTS = {
        "parallel_enabled": True,
        "max_workers": 3,
        "log_level": "INFO",
        "screenshot_on_error": True,
        "cooldown_between_tests_ms": 1000,
        "modules": {
            "security": True,
            "cooldown": True,
            "balance": True,
            "data_quality": True
        }
    }

    def __init__(
        self,
        preset: str = "production",
        base_dir: Optional[Path] = None,
        custom_overrides: Optional[Dict[str, Any]] = None
    ):
        """
        Initialize config manager.

        Args:
            preset: Preset name (development, production, testing)
            base_dir: Base directory (defaults to project root)
            custom_overrides: Custom config overrides
        """
        self.base_dir = base_dir or Path(__file__).parent.parent.parent
        self.presets_dir = self.base_dir / "data" / "config_presets"
        self.user_config_file = self.base_dir / "data" / "addon_card_checker_config.json"

        self.current_preset = preset
        self.config: Dict[str, Any] = {}
        self.custom_overrides = custom_overrides or {}

        # Load configuration
        self._load_config()

    def _load_preset(self, preset_name: str) -> Dict[str, Any]:
        """Load a preset configuration file."""
        preset_path = self.presets_dir / f"{preset_name}.json"

        if not preset_path.exists():
            logger.warning(f"Preset file not found: {preset_path}")
            logger.info("Using minimal defaults")
            return self.MINIMAL_DEFAULTS.copy()

        try:
            with open(preset_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info(f"Loaded preset '{preset_name}': {config.get('description', 'N/A')}")
            return config
        except Exception as e:
            logger.error(f"Failed to load preset {preset_name}: {e}")
            return self.MINIMAL_DEFAULTS.copy()

    def _load_user_config(self) -> Dict[str, Any]:
        """Load user configuration (overrides)."""
        if not self.user_config_file.exists():
            return {}

        try:
            with open(self.user_config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info("Loaded user config overrides")
            return config
        except Exception as e:
            logger.error(f"Failed to load user config: {e}")
            return {}

    def _load_config(self):
        """Load configuration from preset + user overrides."""
        # 1. Load preset
        preset_config = self._load_preset(self.current_preset)

        # 2. Load user config (optional overrides)
        user_config = self._load_user_config()

        # 3. Merge: preset < user < custom_overrides
        self.config = self._deep_merge(
            preset_config,
            user_config,
            self.custom_overrides
        )

        logger.debug(f"Final config loaded (preset={self.current_preset})")

    def _deep_merge(self, *dicts: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge multiple dictionaries."""
        result = {}
        for d in dicts:
            for key, value in d.items():
                if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                    result[key] = self._deep_merge(result[key], value)
                else:
                    result[key] = value
        return result

    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value."""
        return self.config.get(key, default)

    def get_nested(self, path: str, default: Any = None) -> Any:
        """
        Get nested configuration value using dot notation.

        Example: get_nested("modules.security") -> config["modules"]["security"]
        """
        keys = path.split(".")
        value = self.config
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
            else:
                return default
            if value is None:
                return default
        return value

    def set(self, key: str, value: Any, save: bool = False):
        """
        Set configuration value.

        Args:
            key: Config key
            value: New value
            save: If True, save to user config file
        """
        self.config[key] = value

        if save:
            self.save_user_config()

    def set_nested(self, path: str, value: Any, save: bool = False):
        """
        Set nested configuration value using dot notation.

        Example: set_nested("modules.security", True)
        """
        keys = path.split(".")
        config = self.config

        for key in keys[:-1]:
            if key not in config or not isinstance(config[key], dict):
                config[key] = {}
            config = config[key]

        config[keys[-1]] = value

        if save:
            self.save_user_config()

    def switch_preset(self, preset_name: str):
        """
        Switch to a different preset.

        Args:
            preset_name: Preset to switch to (development, production, testing)
        """
        if preset_name not in [p.value for p in ConfigPreset]:
            logger.error(f"Invalid preset: {preset_name}")
            return False

        self.current_preset = preset_name
        self._load_config()
        logger.info(f"Switched to preset: {preset_name}")
        return True

    def save_user_config(self):
        """Save current config as user overrides."""
        try:
            self.user_config_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.user_config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            logger.info("Saved user config")
            return True
        except Exception as e:
            logger.error(f"Failed to save user config: {e}")
            return False

    def reload(self):
        """Reload configuration from files."""
        self._load_config()
        logger.info("Configuration reloaded")

    def list_presets(self) -> List[str]:
        """List available presets."""
        if not self.presets_dir.exists():
            return []

        presets = []
        for file in self.presets_dir.glob("*.json"):
            presets.append(file.stem)
        return presets

    def get_preset_info(self, preset_name: str) -> Optional[ConfigProfile]:
        """Get information about a preset."""
        config = self._load_preset(preset_name)
        if not config:
            return None

        return ConfigProfile(
            name=config.get("name", preset_name),
            description=config.get("description", ""),
            preset=ConfigPreset(preset_name),
            config=config
        )

    def validate(self) -> Tuple[bool, List[str]]:
        """
        Validate current configuration.

        Returns:
            Tuple of (is_valid, errors)
        """
        errors = []

        # Check required fields
        required_fields = ["parallel_enabled", "max_workers", "log_level"]
        for field in required_fields:
            if field not in self.config:
                errors.append(f"Missing required field: {field}")

        # Validate values
        if self.config.get("max_workers", 0) < 1:
            errors.append("max_workers must be >= 1")

        if self.config.get("log_level") not in ["DEBUG", "INFO", "WARNING", "ERROR"]:
            errors.append("Invalid log_level")

        # Validate modules config
        if "modules" not in self.config:
            errors.append("Missing 'modules' section")

        return len(errors) == 0, errors

    def export_preset(self, output_path: Path) -> bool:
        """
        Export current config as a new preset.

        Args:
            output_path: Path to save preset file
        """
        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
            logger.info(f"Exported preset to {output_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to export preset: {e}")
            return False

    def compare_presets(self, preset1: str, preset2: str) -> Dict[str, Any]:
        """
        Compare two presets.

        Returns:
            Dict with differences
        """
        config1 = self._load_preset(preset1)
        config2 = self._load_preset(preset2)

        differences = {}
        all_keys = set(config1.keys()) | set(config2.keys())

        for key in all_keys:
            val1 = config1.get(key)
            val2 = config2.get(key)

            if val1 != val2:
                differences[key] = {
                    preset1: val1,
                    preset2: val2
                }

        return differences

    def get_all_config(self) -> Dict[str, Any]:
        """Get full configuration dictionary."""
        return self.config.copy()

    def __repr__(self) -> str:
        return f"ConfigManagerV2(preset='{self.current_preset}', modules={len(self.config.get('modules', {}))})"


# Backward compatibility function
def get_config(preset: str = "production") -> Dict[str, Any]:
    """
    Get configuration (backward compatible with old API).

    Args:
        preset: Preset name

    Returns:
        Configuration dictionary
    """
    manager = ConfigManagerV2(preset=preset)
    return manager.get_all_config()


def save_config(config: Dict[str, Any]) -> bool:
    """
    Save configuration (backward compatible with old API).

    Args:
        config: Configuration to save

    Returns:
        True if successful
    """
    try:
        config_file = Path("data") / "addon_card_checker_config.json"
        config_file.parent.mkdir(parents=True, exist_ok=True)
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Failed to save config: {e}")
        return False


# Export
__all__ = [
    'ConfigManagerV2',
    'ConfigPreset',
    'ConfigProfile',
    'get_config',
    'save_config'
]
