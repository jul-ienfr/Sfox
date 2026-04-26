import sys
from pathlib import Path
sys.path.insert(0, ".")
from addons.addon_ai_assistant import update_config, get_config

print("Before:", get_config()["providers"]["custom"]["api_key"])
res = update_config({
    "providers": {
        "custom": {
            "api_key": "TEST-123"
        }
    }
})
print("After:", res["providers"]["custom"]["api_key"])
