import sys
import json
import importlib.util
from pathlib import Path

addon_dir = Path("addons/addon-ai-assistant").resolve()
sys.path.insert(0, str(addon_dir.parent.parent))

spec = importlib.util.spec_from_file_location("ai_assistant", addon_dir / "__init__.py")
ai_mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ai_mod)

print("Before:", ai_mod.get_config()["providers"]["custom"]["api_key"])

res = ai_mod.update_config({
    "providers": {
        "custom": {
            "api_key": "sk-TEST-FROM-PYTHON"
        }
    }
})

print("After update returned:", res["providers"]["custom"]["api_key"])
print("After get_config():", ai_mod.get_config()["providers"]["custom"]["api_key"])

