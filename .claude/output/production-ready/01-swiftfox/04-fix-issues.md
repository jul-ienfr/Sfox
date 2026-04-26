# 04 - Corrections Appliquées : Swiftfox

**Date** : 2026-02-19

---

## Fix F-01 : Import collision test_log_masking.py (P1 — HAUTE)

**Fichier** : `tests/test_log_masking.py:8-22`
**Problème** : `from log_masking import SensitiveDataMasker` résolvait vers `src/log_masking.py` (qui expose `SensitiveDataFilter`) au lieu de `addons/addon-card-checker/log_masking.py` quand la suite complète tournait.
**Action** : Remplacé `sys.path.insert` + `from log_masking import` par `importlib.util.spec_from_file_location` avec chemin explicite vers le module addon.
**Résultat** : Suite complète passe (790 passed, 0 errors, 0 failures).
**Risque** : Aucun.

## Fix F-02 : Routes frontend orphelines (P2 — HAUTE) → DOCUMENTÉ

**Problème** : 58 appels frontend vers des routes API inexistantes dans le backend.
**Action** : **Non corrigé** — Créer 58 stubs backend dépasse le scope de l'audit. Il s'agit de fonctionnalités UI planifiées mais pas encore implémentées.
**Recommandation** : Implémenter les routes manquantes progressivement, ou désactiver les sections UI correspondantes. Considérer l'ajout d'un middleware qui retourne 501 Not Implemented pour les préfixes `/api/improvements/*`, `/api/system/*`, `/api/json-editor/*`.
**Risque** : Sections UI affichent des erreurs 404 en console — impact utilisateur faible (sections non critiques).

## Fix F-03 : Création .env.example (P3 — MOYENNE)

**Fichier** : `.env.example` (nouveau)
**Problème** : 18 variables d'environnement utilisées sans documentation.
**Action** : Créé `.env.example` documentant toutes les variables avec descriptions, valeurs par défaut et indications REQUIRED.
**Variables documentées** : JWT_SECRET, SWIFTFOX_ENCRYPTION_KEY, SWIFTFOX_ENCRYPTION_SALT, CARD_CHECKER_ADMIN_USER, CARD_CHECKER_ADMIN_PASS, CARD_CHECKER_API, CARD_CHECKER_PRESET, CAPTCHA_API_KEY, CAPTCHA_PROVIDER, RECAPTCHA_VERSION, TELEMETRY_OPT_IN, TELEMETRY_ENDPOINT_URL, ADDON_VIDEO_ENABLED, LOCALE.
**Risque** : Aucun.

## Fix F-04 : Dépréciation flask.__version__ (P4 — BASSE)

**Fichiers** :
- `addons/addon-dashboard/__init__.py:16971`
- `addons/addon-api/__init__.py:190`
**Problème** : `flask.__version__` déprécié dans Flask 3.2.
**Action** : Remplacé par `importlib.metadata.version("flask")`.
**Résultat** : 2 warnings deprecation éliminés (4 → 2 warnings restants).
**Risque** : Aucun.

---

## Résumé

| ID | Sévérité | Action | Statut |
|----|----------|--------|--------|
| F-01 | HAUTE | Fix import collision | ✅ Corrigé |
| F-02 | HAUTE | Routes orphelines | ⚠️ Documenté (hors scope) |
| F-03 | MOYENNE | .env.example | ✅ Créé |
| F-04 | BASSE | Flask deprecation | ✅ Corrigé |

## Validation post-correction

```
pytest: 790 passed, 4 skipped, 0 failures, 2 warnings
Warnings restants: 2x PytestCollectionWarning (TestExecutionResult, TestRunner — classes addon avec __init__)
```
