"""
Format Plugin Loader - Dynamic loading of format import strategies.
Allows adding custom import formats without modifying core code.
"""

import os
import json
import logging
import importlib.util
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from dataclasses import dataclass
from abc import ABC, abstractmethod

logger = logging.getLogger("addon-card-checker.format_plugin_loader")


@dataclass
class FormatStrategy:
    """A format import strategy."""
    name: str
    description: str
    extensions: List[str]
    priority: int  # Higher priority = tried first
    detector: Optional[Callable[[str], bool]] = None
    importer: Optional[Callable] = None
    config: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.config is None:
            self.config = {}


class BaseFormatStrategy(ABC):
    """Base class for custom format strategies."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Strategy name."""
        pass
    
    @property
    @abstractmethod
    def description(self) -> str:
        """Strategy description."""
        pass
    
    @property
    @abstractmethod
    def extensions(self) -> List[str]:
        """Supported file extensions."""
        pass
    
    @property
    def priority(self) -> int:
        """Detection priority (higher = tried first)."""
        return 50
    
    @abstractmethod
    def can_handle(self, file_path: str, sample_content: str) -> bool:
        """Check if this strategy can handle the file."""
        pass
    
    @abstractmethod
    def import_cards(self, file_path: str, **options) -> Dict[str, Any]:
        """Import cards from file.
        
        Returns:
            Dict with keys: imported, skipped, errors, warnings, cards
        """
        pass


class FormatPluginLoader:
    """
    Loader for format import plugins.
    
    Plugins are Python files in data/import_plugins/ that define
    a strategy class inheriting from BaseFormatStrategy.
    """
    
    DEFAULT_PLUGINS_DIR = "data/import_plugins"
    PLUGINS_CONFIG_FILE = "data/import_plugins/config.json"
    
    def __init__(self, plugins_dir: Optional[str] = None):
        """
        Initialize FormatPluginLoader.
        
        Args:
            plugins_dir: Directory containing plugin files
        """
        self.plugins_dir = Path(plugins_dir or self.DEFAULT_PLUGINS_DIR)
        self.config_file = Path(self.PLUGINS_CONFIG_FILE)
        self._strategies: List[FormatStrategy] = []
        self._loaded_plugins: Dict[str, Any] = {}
        
        # Ensure directory exists
        self.plugins_dir.mkdir(parents=True, exist_ok=True)
        
        # Load configuration
        self._load_config()
    
    def load_plugins(self) -> List[FormatStrategy]:
        """
        Load all available plugins.
        
        Returns:
            List of loaded FormatStrategy objects
        """
        self._strategies.clear()
        self._loaded_plugins.clear()
        
        # Load built-in strategies first
        self._load_builtin_strategies()
        
        # Load custom plugins from directory
        if self.plugins_dir.exists():
            for plugin_file in self.plugins_dir.glob("*.py"):
                if plugin_file.name.startswith("_"):
                    continue
                
                strategy = self._load_plugin_file(plugin_file)
                if strategy:
                    self._strategies.append(strategy)
        
        # Sort by priority
        self._strategies.sort(key=lambda s: s.priority, reverse=True)
        
        logger.info(f"Loaded {len(self._strategies)} format strategies")
        return self._strategies
    
    def get_strategies(self) -> List[FormatStrategy]:
        """
        Get loaded strategies.
        
        Returns:
            List of FormatStrategy objects sorted by priority
        """
        if not self._strategies:
            self.load_plugins()
        return self._strategies
    
    def get_strategy_for_file(self, file_path: str) -> Optional[FormatStrategy]:
        """
        Find the best strategy for a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            FormatStrategy if found, None otherwise
        """
        strategies = self.get_strategies()
        path = Path(file_path)
        
        for strategy in strategies:
            # Check extension match
            if path.suffix.lower() in strategy.extensions:
                # If strategy has a detector, use it
                if strategy.detector:
                    try:
                        if strategy.detector(file_path):
                            return strategy
                    except Exception as e:
                        logger.warning(f"Strategy {strategy.name} detector failed: {e}")
                else:
                    # No detector, assume extension match is enough
                    return strategy
        
        return None
    
    def register_strategy(
        self,
        name: str,
        description: str,
        extensions: List[str],
        priority: int,
        detector: Optional[Callable[[str], bool]] = None,
        importer: Optional[Callable] = None
    ) -> FormatStrategy:
        """
        Register a custom format strategy.
        
        Args:
            name: Strategy name
            description: Strategy description
            extensions: Supported file extensions (e.g., ['.custom'])
            priority: Detection priority (higher = tried first)
            detector: Function that checks if file matches this format
            importer: Function that imports cards from file
            
        Returns:
            Created FormatStrategy
        """
        strategy = FormatStrategy(
            name=name,
            description=description,
            extensions=extensions,
            priority=priority,
            detector=detector,
            importer=importer
        )
        self._strategies.append(strategy)
        self._strategies.sort(key=lambda s: s.priority, reverse=True)
        
        # Save to config
        self._save_strategy_to_config(strategy)
        
        return strategy
    
    def _load_builtin_strategies(self):
        """Load built-in format strategies."""
        # These are wrappers around existing CardManager methods
        
        # CSV with pipe separator
        self._strategies.append(FormatStrategy(
            name="csv_pipe",
            description="Pipe-separated CSV format",
            extensions=[".txt", ".pipe", ".psv"],
            priority=80,
            config={"separator": "|"}
        ))
        
        # CSV with comma separator
        self._strategies.append(FormatStrategy(
            name="csv_comma",
            description="Comma-separated CSV format",
            extensions=[".csv"],
            priority=80,
            config={"separator": ","}
        ))
        
        # Emoji KV format
        self._strategies.append(FormatStrategy(
            name="emoji_kv",
            description="Emoji-based key-value format",
            extensions=[".txt", ".emoji"],
            priority=90,
            config={"emoji_based": True}
        ))
        
        # Excel format
        self._strategies.append(FormatStrategy(
            name="excel",
            description="Excel spreadsheet format",
            extensions=[".xlsx", ".xls"],
            priority=85
        ))
        
        # JSON format
        self._strategies.append(FormatStrategy(
            name="json",
            description="JSON format",
            extensions=[".json"],
            priority=75
        ))
        
        # JSON Lines format
        self._strategies.append(FormatStrategy(
            name="json_lines",
            description="JSON Lines (NDJSON) format",
            extensions=[".jsonl", ".ndjson"],
            priority=75
        ))
    
    def _load_plugin_file(self, plugin_file: Path) -> Optional[FormatStrategy]:
        """Load a plugin from a Python file."""
        try:
            # Load module
            spec = importlib.util.spec_from_file_location(
                plugin_file.stem,
                plugin_file
            )
            if spec is None or spec.loader is None:
                logger.error(f"Could not load spec for {plugin_file}")
                return None
            
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            
            # Find strategy class
            strategy_class = None
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (
                    isinstance(attr, type) and
                    issubclass(attr, BaseFormatStrategy) and
                    attr is not BaseFormatStrategy
                ):
                    strategy_class = attr
                    break
            
            if strategy_class is None:
                logger.warning(f"No strategy class found in {plugin_file}")
                return None
            
            # Instantiate strategy
            strategy_instance = strategy_class()
            
            # Create wrapper
            def detector(file_path: str) -> bool:
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        sample = f.read(4096)
                    return strategy_instance.can_handle(file_path, sample)
                except Exception:
                    return False
            
            def importer(file_path: str, **options):
                try:
                    return strategy_instance.import_cards(file_path, **options)
                except Exception as e:
                    return {
                        "imported": 0,
                        "skipped": 0,
                        "errors": [str(e)],
                        "warnings": [],
                        "cards": []
                    }
            
            strategy = FormatStrategy(
                name=strategy_instance.name,
                description=strategy_instance.description,
                extensions=strategy_instance.extensions,
                priority=strategy_instance.priority,
                detector=detector,
                importer=importer,
                config={"plugin_file": str(plugin_file)}
            )
            
            self._loaded_plugins[strategy_instance.name] = module
            logger.info(f"Loaded plugin: {strategy_instance.name} from {plugin_file}")
            
            return strategy
            
        except Exception as e:
            logger.error(f"Error loading plugin {plugin_file}: {e}")
            return None
    
    def _load_config(self):
        """Load plugins configuration."""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)

                # Load disabled plugins list
                self._disabled_plugins = set(config.get("disabled", []))
                
            except Exception as e:
                logger.warning(f"Error loading config: {e}")
                self._disabled_plugins = set()
        else:
            self._disabled_plugins = set()
    
    def _save_strategy_to_config(self, strategy: FormatStrategy):
        """Save a custom strategy to configuration."""
        config = {}
        
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    config = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        if "custom_strategies" not in config:
            config["custom_strategies"] = []
        
        config["custom_strategies"].append({
            "name": strategy.name,
            "description": strategy.description,
            "extensions": strategy.extensions,
            "priority": strategy.priority
        })
        
        try:
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving config: {e}")


# Convenience functions
def load_strategies() -> List[FormatStrategy]:
    """Load all available format strategies."""
    loader = FormatPluginLoader()
    return loader.load_plugins()


def find_strategy(file_path: str) -> Optional[FormatStrategy]:
    """Find the best strategy for a file."""
    loader = FormatPluginLoader()
    return loader.get_strategy_for_file(file_path)


# Example plugin template (to be saved in data/import_plugins/example.py)
EXAMPLE_PLUGIN_TEMPLATE = '''
"""Example custom format plugin."""

from addon_card_checker.format_plugin_loader import BaseFormatStrategy
from typing import List, Dict, Any
from dataclasses import dataclass


class ExampleFormatStrategy(BaseFormatStrategy):
    """Example custom format strategy."""
    
    @property
    def name(self) -> str:
        return "example_format"
    
    @property
    def description(self) -> str:
        return "Example custom format for demonstration"
    
    @property
    def extensions(self) -> List[str]:
        return [".example", ".ex"]
    
    @property
    def priority(self) -> int:
        return 60
    
    def can_handle(self, file_path: str, sample_content: str) -> bool:
        """Check if file matches this format."""
        # Example: check for specific marker
        return "EXAMPLE_FORMAT" in sample_content
    
    def import_cards(self, file_path: str, **options) -> Dict[str, Any]:
        """Import cards from file."""
        imported = 0
        skipped = 0
        errors = []
        warnings = []
        cards = []
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                # Parse your custom format here
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    
                    # Example: parse "number|exp|cvv|name"
                    parts = line.split("|")
                    if len(parts) >= 4:
                        cards.append({
                            "number": parts[0],
                            "expiry_month": parts[1].split("/")[0],
                            "expiry_year": parts[1].split("/")[1],
                            "cvv": parts[2],
                            "cardholder_name": parts[3]
                        })
                        imported += 1
                    else:
                        skipped += 1
                        warnings.append(f"Invalid line: {line[:50]}...")
        
        except Exception as e:
            errors.append(str(e))
        
        return {
            "imported": imported,
            "skipped": skipped,
            "errors": errors,
            "warnings": warnings,
            "cards": cards
        }
'''
