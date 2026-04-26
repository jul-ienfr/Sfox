# Etape 03 : Executer

**Tache :** Card checker post-audit improvements
**Debut :** 2026-02-18T19:21:01Z

---

## Journal d'implementation

### Fix 1 — addon-card-checker-cooldown/__init__.py (M3 + M4) ✓
- **M3:** Remplace `List[float]` par `deque` pour `_request_times`, `_card_attempts`, `_bin_attempts`, `_ip_attempts`
- **M3:** Cleanup via `popleft()` en boucle au lieu de list comprehension O(n)
- **M4:** Ajoute `velocity_bin_multiplier: int = 3` et `velocity_ip_multiplier: int = 5` dans CooldownConfig
- **M4:** Remplace multiplieurs hardcodes `* 3` et `* 5` par `self.config.velocity_bin_multiplier/velocity_ip_multiplier`

### Fix 2 — custom_validator.py (M5) ✓
- Ajoute validation `len(name_str) > 100` dans `_check_has_name()`
- Retourne `"Cardholder name too long (max 100)"` si depasse

### Fix 3 — addon-card-checker-stealth/__init__.py (M7) ✓
- `_move_mouse_natural()` : clamp x,y avec `max(0, min(x, viewport-1))` avant `page.mouse.move()`
- `execute_behavior()` click path : clamp chaque point du path au viewport

### Tests : 157 passed, 1 skipped, 0 failures (5.85s) ✓

---
**Statut :** ✓ 3/3 fixes implementees
**Fichiers modifies :** 3
**Todos termines :** 4/4
