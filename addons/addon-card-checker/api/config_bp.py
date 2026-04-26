"""
Config Blueprint - Configuration management and dashboard.

Provides all config endpoints needed by the dashboard:
- GET  /config       - Get current config
- GET  /config/all   - Get config + categories + preset (for Config Center UI)
- POST/PUT/PATCH /config - Update config (partial merge)
- POST /config/<section> - Update a specific config section
- POST /config/reset - Reset to defaults
- POST /config/preset - Apply a named preset
- POST /config/import - Import full config from JSON
- GET  /config/export - Export full config as JSON
"""

import logging
from pathlib import Path
from flask import Blueprint, request, jsonify, current_app

from .utils import get_managers, get_extension, error_response, require_admin
from .pagination import paginate_response
from ..constants import VALID_EXECUTION_MODES

logger = logging.getLogger("addon-card-checker.api.config")


def _propagate_config_to_memory(data: dict):
    """
    Propagate config changes to the in-memory dict shared by all managers.

    The config dict in app.extensions['card_checker']['config'] is the SAME
    object referenced by test_runner.config, profile_generator, etc.
    Mutating it in place ensures all components see the update immediately.
    """
    ext = get_extension()
    live_config = ext.get('config')
    if live_config is not None:
        live_config.update(data)

    # Also refresh the ConfigCenter module if loaded
    config_center = ext.get('config_center')
    if config_center is not None and hasattr(config_center, 'reload'):
        try:
            config_center.reload()
        except Exception as e:
            logger.warning(f"Failed to reload ConfigCenter: {e}")


def create_config_blueprint(ext=None):
    """
    Create and configure the config blueprint.

    Args:
        ext: Extension dictionary (optional, can use current_app.extensions)

    Returns:
        Configured Blueprint instance
    """
    bp = Blueprint('card_checker_config', __name__)

    # ==================== Read Config ====================

    @bp.route('/config', methods=['GET'])
    def get_config():
        """Get addon configuration."""
        managers = get_managers()
        return jsonify(managers['config'])

    @bp.route('/config/all', methods=['GET'])
    def get_config_all():
        """
        Get full config with categories and preset info.
        Used by the Configuration Center UI (loadConfig).
        """
        managers = get_managers()
        config = managers['config']

        # Try to get categories from ConfigCenter module
        categories = []
        preset = 'custom'

        super_groups = {}
        ext = get_extension()
        config_center = ext.get('config_center')
        if config_center is not None:
            try:
                categories = config_center.get_categories()
                preset = config_center.get_preset()
            except Exception as e:
                logger.warning(f"ConfigCenter categories/preset error: {e}")
            try:
                super_groups = config_center.get_super_groups()
            except Exception as e:
                logger.warning(f"ConfigCenter super_groups error: {e}")

        # Fallback: import directly if categories or super_groups missing
        if not categories or not super_groups:
            try:
                from ..config_center import CONFIG_DEFINITIONS, SUPER_GROUPS
                if not super_groups:
                    super_groups = SUPER_GROUPS
                if not categories:
                    for name, category in CONFIG_DEFINITIONS.items():
                        cat_dict = {
                            "id": name,
                            "name": category.name,
                            "description": category.description,
                            "icon": category.icon,
                            "enabled": category.enabled,
                            "group": category.group,
                            "settings": []
                        }
                        for setting in category.settings:
                            setting_dict = {**setting}
                            setting_dict["value"] = config.get(setting["key"], setting["default"])
                            cat_dict["settings"].append(setting_dict)
                        categories.append(cat_dict)
            except ImportError:
                logger.warning("config_center module not available for categories")

        return jsonify({
            "config": config,
            "categories": categories,
            "preset": preset,
            "super_groups": super_groups
        })

    # ==================== Update Config ====================

    @bp.route('/config', methods=['POST', 'PUT', 'PATCH'])
    @require_admin
    def update_config():
        """
        Update addon configuration (partial merge).

        Accepts any config key. Validates critical fields.
        Propagates changes to the in-memory config dict immediately.
        """
        from .. import save_config, get_config as get_addon_config

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        # Validate execution_mode
        if 'execution_mode' in data:
            if data['execution_mode'] not in VALID_EXECUTION_MODES:
                return error_response(
                    f"Invalid execution_mode: '{data['execution_mode']}'. "
                    f"Must be one of: {', '.join(sorted(VALID_EXECUTION_MODES))}"
                )

        # Validate simulation_mode
        if 'simulation_mode' in data:
            if not isinstance(data['simulation_mode'], bool):
                return error_response("simulation_mode must be a boolean")

        # Validate types for critical numeric fields
        if 'max_workers' in data:
            if not isinstance(data['max_workers'], int) or data['max_workers'] < 1:
                return error_response("max_workers must be a positive integer")
        if 'cooldown_between_tests_ms' in data:
            if not isinstance(data['cooldown_between_tests_ms'], (int, float)) or data['cooldown_between_tests_ms'] < 0:
                return error_response("cooldown_between_tests_ms must be a non-negative number")
        if 'timeout_per_test_ms' in data:
            if not isinstance(data['timeout_per_test_ms'], (int, float)) or data['timeout_per_test_ms'] < 1000:
                return error_response("timeout_per_test_ms must be at least 1000")

        # Merge with current config and save to disk
        current = get_addon_config()
        current.update(data)

        success = save_config(current)
        if not success:
            return error_response("Failed to save config", status_code=500)

        # Propagate to in-memory config (shared dict used by test_runner etc.)
        _propagate_config_to_memory(data)

        return jsonify(current)

    # ==================== Section Config ====================

    @bp.route('/config/<section>', methods=['GET'])
    def get_config_section(section):
        """Get config values for a specific category/section."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            try:
                section_data = config_center.get_category(section)
                if section_data:
                    return jsonify(section_data)
            except Exception as e:
                logger.warning(f"ConfigCenter get_category error: {e}")

        # Fallback: try to find the section in CONFIG_DEFINITIONS
        try:
            from ..config_center import CONFIG_DEFINITIONS
            category = CONFIG_DEFINITIONS.get(section)
            if category:
                managers = get_managers()
                config = managers['config']
                result = {}
                for setting in category.settings:
                    key = setting["key"]
                    result[key] = config.get(key, setting["default"])
                return jsonify(result)
        except ImportError:
            pass

        return error_response(f"Unknown config section: {section}", status_code=404)

    @bp.route('/config/<section>', methods=['POST', 'PUT', 'PATCH'])
    @require_admin
    def update_config_section(section):
        """Update config values for a specific category/section."""
        from .. import save_config, get_config as get_addon_config

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        # Merge and save
        current = get_addon_config()
        current.update(data)

        success = save_config(current)
        if not success:
            return error_response("Failed to save config", status_code=500)

        # Propagate to memory
        _propagate_config_to_memory(data)

        return jsonify({"success": True, "section": section, "updated": data})

    # ==================== Reset Config ====================

    @bp.route('/config/reset', methods=['POST'])
    @require_admin
    def reset_config():
        """Reset configuration to defaults."""
        from .. import save_config, DEFAULT_CONFIG

        success = save_config(DEFAULT_CONFIG.copy())
        if not success:
            return error_response("Failed to save defaults", status_code=500)

        # Propagate full defaults to memory
        _propagate_config_to_memory(DEFAULT_CONFIG)

        # Also reset ConfigCenter if loaded
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')
        if config_center is not None:
            try:
                config_center.reset_to_defaults()
            except Exception as e:
                logger.warning(f"ConfigCenter reset error: {e}")

        return jsonify({"success": True, "config": DEFAULT_CONFIG})

    # ==================== Presets ====================

    @bp.route('/config/preset', methods=['POST'])
    @require_admin
    def apply_preset():
        """Apply a configuration preset."""
        data = request.get_json()
        if not data or 'preset' not in data:
            return error_response("Missing 'preset' field")

        preset_name = data['preset']

        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            try:
                success = config_center.apply_preset(preset_name)
                if not success:
                    return error_response(f"Unknown preset: {preset_name}")

                new_config = config_center.get_all()
                _propagate_config_to_memory(new_config)

                return jsonify({
                    "success": True,
                    "preset": preset_name,
                    "config": new_config
                })
            except Exception as e:
                return error_response(f"Preset error: {e}", status_code=500)

        # Fallback: try to use PRESETS directly
        try:
            from ..config_center import PRESETS, ConfigPreset
            from .. import save_config, DEFAULT_CONFIG

            try:
                preset_enum = ConfigPreset(preset_name)
            except ValueError:
                return error_response(f"Unknown preset: {preset_name}")

            if preset_enum not in PRESETS:
                return error_response(f"No settings for preset: {preset_name}")

            # Start from defaults, apply preset overrides
            new_config = DEFAULT_CONFIG.copy()
            new_config.update(PRESETS[preset_enum])

            success = save_config(new_config)
            if not success:
                return error_response("Failed to save preset config", status_code=500)

            _propagate_config_to_memory(new_config)

            return jsonify({
                "success": True,
                "preset": preset_name,
                "config": new_config
            })
        except ImportError:
            return error_response("Config center module not available", status_code=500)

    # ==================== Import / Export ====================

    @bp.route('/config/import', methods=['POST'])
    @require_admin
    def import_config():
        """Import full configuration from JSON."""
        from .. import save_config

        data = request.get_json()
        if not data:
            return error_response("No data provided")

        # Accept either {config: {...}} or flat config
        config_data = data.get('config', data)

        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            try:
                success = config_center.import_config(data)
                if success:
                    new_config = config_center.get_all()
                    _propagate_config_to_memory(new_config)
                    return jsonify({"success": True, "config": new_config})
                return error_response("Invalid config format")
            except Exception as e:
                return error_response(f"Import error: {e}", status_code=500)

        # Fallback: direct save
        success = save_config(config_data)
        if not success:
            return error_response("Failed to save imported config", status_code=500)

        _propagate_config_to_memory(config_data)
        return jsonify({"success": True, "config": config_data})

    @bp.route('/config/export', methods=['GET'])
    def export_config():
        """Export full configuration as JSON."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            try:
                return jsonify(config_center.export_config())
            except Exception as e:
                logger.warning(f"ConfigCenter export error: {e}")

        # Fallback
        managers = get_managers()
        return jsonify({"config": managers['config']})

    # ==================== Config Center passthrough ====================

    @bp.route('/config-center/categories', methods=['GET'])
    def get_config_categories():
        """Get all config categories with their settings."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            return jsonify({"categories": config_center.get_categories()})

        # Fallback
        try:
            from ..config_center import CONFIG_DEFINITIONS
            managers = get_managers()
            config = managers['config']
            categories = []
            for name, category in CONFIG_DEFINITIONS.items():
                cat_dict = {
                    "id": name,
                    "name": category.name,
                    "description": category.description,
                    "icon": category.icon,
                    "enabled": category.enabled,
                    "settings": []
                }
                for setting in category.settings:
                    setting_dict = {**setting}
                    setting_dict["value"] = config.get(setting["key"], setting["default"])
                    cat_dict["settings"].append(setting_dict)
                categories.append(cat_dict)
            return jsonify({"categories": categories})
        except ImportError:
            return jsonify({"categories": []})

    @bp.route('/config-center/presets', methods=['GET'])
    def get_config_presets():
        """Get available configuration presets."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            return jsonify({
                "presets": config_center.list_presets(),
                "current": config_center.get_preset()
            })

        try:
            from ..config_center import ConfigPreset, PRESETS
            return jsonify({
                "presets": [
                    {"id": p.value, "name": p.value.title(), "settings_count": len(PRESETS.get(p, {}))}
                    for p in ConfigPreset
                ],
                "current": "custom"
            })
        except ImportError:
            return jsonify({"presets": [], "current": "custom"})

    @bp.route('/config-center/presets/<preset>', methods=['POST'])
    @require_admin
    def apply_config_center_preset(preset):
        """Apply a configuration preset (config-center route)."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            success = config_center.apply_preset(preset)
            if not success:
                return error_response(f"Unknown preset: {preset}")
            new_config = config_center.get_all()
            _propagate_config_to_memory(new_config)
            return jsonify({"success": True, "preset": preset, "config": new_config})

        return error_response("Config center not available", status_code=500)

    @bp.route('/config-center/validate', methods=['GET'])
    def validate_config():
        """Validate current configuration."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            return jsonify(config_center.validate())

        return jsonify({"valid": True, "issues": []})

    @bp.route('/config-center/export', methods=['GET'])
    def export_config_center():
        """Export configuration (config-center route)."""
        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            return jsonify(config_center.export_config())

        managers = get_managers()
        return jsonify({"config": managers['config']})

    @bp.route('/config-center/import', methods=['POST'])
    @require_admin
    def import_config_center():
        """Import configuration (config-center route)."""
        data = request.get_json()
        if not data:
            return error_response("Config data required")

        ext_dict = get_extension()
        config_center = ext_dict.get('config_center')

        if config_center is not None:
            success = config_center.import_config(data)
            if not success:
                return error_response("Invalid config format")
            new_config = config_center.get_all()
            _propagate_config_to_memory(new_config)
            return jsonify({"success": True})

        return error_response("Config center not available", status_code=500)

    # ==================== Dashboard ====================

    @bp.route('/dashboard', methods=['GET'])
    def get_dashboard_data():
        """Get all dashboard data in one request."""
        managers = get_managers()
        card_manager = managers['card_manager']
        result_tracker = managers['result_tracker']
        test_runner = managers['test_runner']

        return jsonify({
            "cards": {
                "statistics": card_manager.get_statistics(),
                "recent": card_manager.get_all()[:10]
            },
            "results": {
                "statistics": result_tracker.get_statistics(),
                "recent": result_tracker.get_results(limit=10),
                "timeline": result_tracker.get_timeline(7)
            },
            "session": test_runner.get_current_session(),
            "config": managers['config']
        })

    return bp
