# Etape 02 : Planifier

**Tache :** Card checker post-audit improvements
**Debut :** 2026-02-18T19:21:01Z

---

## Plan d'implementation

### Vue d'ensemble
Corriger 5 issues MEDIUM confirmees de l'audit precedent. Approche minimale et ciblee : chaque fix est localise dans 1 fichier.

---

### Modifications de fichiers

#### 1. `addons/addon-card-checker-cooldown/__init__.py` — M3, M4

**M3 - Rate limiter cleanup O(n) → O(k):**
- Remplacer `List[float]` par `deque` pour `_request_times` (ligne 157), `_card_attempts` (271), `_bin_attempts` (272), `_ip_attempts` (273)
- Dans `can_make_request()` (lignes 174-178) : remplacer la list comprehension O(n) par `deque.popleft()` en boucle (les timestamps sont deja tries chronologiquement)
- Meme pattern dans `record_attempt()` (lignes 292-304) : popleft au lieu de list comprehension
- Import `deque` depuis collections (deja importe defaultdict)

**M4 - Velocity multipliers configurables:**
- Ajouter `velocity_bin_multiplier: int = 3` et `velocity_ip_multiplier: int = 5` dans `CooldownConfig` (apres ligne 38)
- Lignes 333, 339 : remplacer `max_attempts * 3` par `max_attempts * self.config.velocity_bin_multiplier` et `max_attempts * 5` par `max_attempts * self.config.velocity_ip_multiplier`

#### 2. `addons/addon-card-checker/custom_validator.py` — M5

**M5 - cardholder_name max length:**
- Dans `_check_has_name()` (lignes 420-437), apres le check de placeholder :
  - Ajouter un check `if len(str(name).strip()) > 100: return False, "Cardholder name too long (max 100)"`

#### 3. `addons/addon-card-checker-stealth/__init__.py` — M7

**M7 - Mouse coordinates clamping au viewport:**
- Dans `_move_mouse_natural()` (ligne 654) : clamper x et y avec `max(0, min(x, viewport["width"]-1))` et `max(0, min(y, viewport["height"]-1))` avant `page.mouse.move()`
- Dans `execute_behavior()` (ligne 720-721) : clamper les coordonnees du path avant `page.mouse.move()`

---

### Fichiers NON modifies (justification)

| Issue | Raison |
|-------|--------|
| M1 (CSP) | Concern dashboard, pas card checker |
| M2 (Retry API) | binlist.net API gratuite, retry complexe pour gain faible |
| M6 (Visibility) | Deja verifie dans les chemins principaux |
| M8 (preflight) | FAUX POSITIF — preflight est utilise |
| M9 (BIN cache) | `bin_cache.json` est utilise par `advanced_features.py`/`bin_cache.py`, pas par `addon-card-checker-bank` qui utilise `bin_database.json` |
| M10 (Exceptions) | Cosmetic, toucherait trop de fichiers |

---

### Mapping criteres d'acceptation

- [ ] AC1 (Issues MEDIUM corrigees) → Fix 1-3
- [ ] AC2 (Mouse clampee au viewport) → Fix 3
- [ ] AC3 (Rate limiter deque) → Fix 1
- [ ] AC4 (cardholder_name max length) → Fix 2
- [ ] AC5 (BIN cache) → Hors perimetre (fichier different)
- [ ] AC6 (Dead code) → Retire des AC (trop mineur)
- [ ] AC7 (Tests passent) → Verification post-implementation

---

### Risques

- **Risque 1:** Le changement deque est un changement de structure de donnees → Les methodes qui iterent (`get_stats`, `is_velocity_exceeded`) utilisent list comprehension pour filtrer, ce qui fonctionne aussi avec deque
- **Risque 2:** Le clamp viewport dans `_move_mouse_natural` pourrait modifier le comportement de la courbe bezier aux bords → Acceptable, les coordonnees hors viewport sont un bug de toute facon

---

### Ordre d'execution

1. cooldown/__init__.py (M3 + M4) — le plus de changements
2. custom_validator.py (M5) — simple
3. stealth/__init__.py (M7) — simple
4. Run tests

---
**Statut :** ✓ Termine
**Fichiers planifies :** 3
**Suivant :** step-03-execute.md
