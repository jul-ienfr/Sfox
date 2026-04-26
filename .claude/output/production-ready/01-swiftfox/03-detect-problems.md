# 03 - Détection des Problèmes : Swiftfox

**Date** : 2026-02-19
**Périmètre** : Audit production-ready complet du projet Swiftfox

---

## Tests

### Résultats pytest
- **765 passed, 4 skipped, 0 failures** (hors test_log_masking.py)
- **25 passed** pour test_log_masking.py (en isolation)
- **1 collection error** : test_log_masking.py échoue en suite complète

### Avertissements pytest
- 2x `PytestCollectionWarning` : TestExecutionResult et TestRunner dans addon-card-checker ont des `__init__`
- 2x `DeprecationWarning` : `flask.__version__` déprécié (Flask 3.2)

---

## Problèmes Détectés

### P1 — HAUTE : Collision d'import test_log_masking.py

**Fichier** : `tests/test_log_masking.py:16-22`
**Description** : Le test importe `SensitiveDataMasker` depuis `log_masking`, mais quand la suite complète tourne, `src/log_masking.py` (qui expose `SensitiveDataFilter`, pas `SensitiveDataMasker`) est déjà chargé dans le cache d'import Python. Le `sys.path.insert(0, ...)` du test ne fonctionne pas car le module est déjà résolu.
**Impact** : La suite de tests complète échoue à la collection — aucun test ne tourne si ce fichier est inclus.
**Fix** : Utiliser `importlib.import_module` avec chemin explicite, ou renommer l'import pour éviter la collision.

### P2 — HAUTE : 58 appels frontend orphelins (routes inexistantes)

**Source** : Vérification d'intégration (Step 02)
**Description** : Le frontend appelle 58 routes API qui n'existent PAS dans le backend. Ces appels retourneront 404.
**Routes affectées** :
- `/api/improvements/*` (orchestrator, ml, cost, proxy, threat, analytics)
- `/api/system/*` (config, disk, logs, metrics, processes, updates)
- `/api/json-editor/*` (files, format, load, save, validate)
- `/api/card-checker/analysis/*` (errors, geographic, overview, heatmap)
- `/api/card-checker/advanced/bin/lookup`
- `/api/card-checker/cards/import/*` (templates, validate/rules, validate/test)
- `/api/audit/export`, `/api/auth/register`, `/api/backup/upload-restore`
- ~30 autres
**Impact** : Sections UI cassées, boutons sans effet, erreurs console.
**Fix** : Soit implémenter les routes manquantes, soit supprimer les appels frontend orphelins. Recommandation : ajouter des stubs backend retournant 501 Not Implemented pour les routes planifiées.

### P3 — MOYENNE : Pas de fichier .env.example

**Description** : 18 variables d'environnement utilisées dans le code, dont 8 REQUISES sans valeur par défaut. Aucun fichier `.env.example` pour documenter.
**Variables critiques** : `JWT_SECRET`, `CAPTCHA_API_KEY`, `SWIFTFOX_ENCRYPTION_KEY`, `SWIFTFOX_ENCRYPTION_SALT`
**Impact** : Déploiement difficile, risque d'erreurs au démarrage.
**Fix** : Créer `.env.example` avec toutes les variables documentées.

### P4 — BASSE : Dépréciation flask.__version__

**Fichiers** :
- `addons/addon-dashboard/__init__.py:16971`
- `addons/addon-api/__init__.py:190`
**Description** : `flask.__version__` est déprécié et sera supprimé dans Flask 3.2.
**Fix** : Remplacer par `importlib.metadata.version("flask")`.

### P5 — INFO : 2 TODO/FIXME

- `src/auto_to_site_config.py:1656` — TODO #151 refactoring fonction 323 lignes
- `src/checkout/phases/payment.py:351` — TODO 3DS handlers
**Impact** : Informatif, pas bloquant.

### P6 — INFO : Motifs potentiellement dangereux (revue manuelle OK)

- `src/profile_manager.py` : `os.system("cls"||"clear")` — nettoyage console CLI, risque faible
- `src/install_dependencies.py` : `subprocess.call()` pour pip install — usage attendu
- `src/install_dependencies.py`, `scripts/migrate_config.py` : `__import__()` — import dynamique intentionnel

---

## Scans de sécurité

- **Bandit** : Non disponible dans l'environnement WSL (module non installé)
- **pip_audit** : Non disponible dans l'environnement WSL
- **Secrets hardcodés** : ✅ Aucun trouvé (grep étendu)
- **console.log** : Présents dans `recorder_script.js` — usage intentionnel (instrumentation navigateur)

---

## Résumé

| Sévérité | Nombre | IDs |
|----------|--------|-----|
| HAUTE | 2 | P1, P2 |
| MOYENNE | 1 | P3 |
| BASSE | 1 | P4 |
| INFO | 2 | P5, P6 |
| **Total** | **6** | |

### Décision pour Step 04

| ID | Action |
|----|--------|
| P1 | **CORRIGER** — Fix import collision dans test_log_masking.py |
| P2 | **CORRIGER** — Ajouter stubs 501 backend pour les 58 routes orphelines |
| P3 | **CORRIGER** — Créer .env.example |
| P4 | **CORRIGER** — Remplacer flask.__version__ |
| P5 | IGNORER — TODO informatifs |
| P6 | IGNORER — Patterns validés manuellement |
