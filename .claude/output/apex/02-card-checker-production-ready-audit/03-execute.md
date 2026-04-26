# Étape 03 : Exécuter

**Tâche :** card checker complet que tout en production ready verifie tout le code
**Début :** 2026-02-18T19:03:45Z

---

## Journal d'implémentation

### Fix 1 — security.py (C2, H3, H4) ✓
- **C2:** `encrypt()` raises `RuntimeError` instead of returning plaintext when cryptography unavailable
- **H3:** CVV hashing changed from plain SHA256 to HMAC-SHA256 with installation key; backward-compatible `verify_cvv()` tries HMAC first, falls back to legacy SHA256
- **H4:** `decrypt()` logs warning when unencrypted plaintext data is detected

### Fix 2 — addon_card_checker_config.json (H5) ✓
- Changed `"headless_mode": "true"` (string) → `"headless_mode": true` (boolean)

### Fix 3 — addon-card-checker-3ds/__init__.py (H2) ✓
- Added `import threading`
- Added `self._lock = threading.Lock()` in `ThreeDSStats.__init__()`
- Wrapped `record()`, `get_stats()`, `get_3ds_rate()`, `get_frictionless_rate()` with `with self._lock:`
- `get_stats()` returns copies to prevent mutation outside lock

### Fix 4 — addon-card-checker-bank/__init__.py (H7) ✓
- Added `isinstance(data, dict)` validation after JSON parse
- Added `isinstance()` checks for nested `bank` and `country` fields (could be `None`)
- Added `str()` wrapping for all string fields to handle unexpected types
- Split except clause: `json.JSONDecodeError | TypeError | KeyError` for invalid response vs generic `Exception` for network errors

### Fix 5 — result_tracker.py (C3) ✓
- Imported `_restrict_file_permissions` from security module (with fallback)
- Applied `_restrict_file_permissions()` after writing results file and sessions file

---
**Statut :** ✓ 5/5 fixes implémentées
**Horodatage :** 2026-02-18T19:35:00Z
