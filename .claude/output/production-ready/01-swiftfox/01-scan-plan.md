# 01 - Scan Plan : Swiftfox Production-Ready Audit

**Source** : `plans/production-ready-audit.md`
**Items extraits** : 39 (35 vérifiables dans le code, 4 hors scope)
**Date** : 2026-02-19

## Matrice de Vérification

| ID | Description | Type | Priorité | Fichiers cibles | Critère | Statut |
|----|-------------|------|----------|-----------------|---------|--------|
| A1 | Timeout navigation silencieux | RELIABILITY | CRITIQUE | src/checkout_runner.py | Plus de `pass` silencieux, log WARN | ⏸ |
| A2 | Fermeture navigateur masque perte cookies | RELIABILITY | CRITIQUE | src/checkout_runner.py | _cookies_saved trackée, log ERR | ⏸ |
| A3 | Timeouts hardcodés inconsistants | CONFIG | HAUTE | src/checkout_runner.py | Constantes _DEFAULT_DOM_TIMEOUT_MS | ⏸ |
| A4 | Cookies corrompus = échec silencieux | RELIABILITY | HAUTE | src/checkout_runner.py | JSONDecodeError séparé, log ERR | ⏸ |
| A5 | IP detection chaînes .get() fragiles | RELIABILITY | HAUTE | src/checkout_runner.py | Pattern (x.get() or {}).get() | ⏸ |
| A6 | Validation device_key manquante | SECURITY | HAUTE | src/checkout_runner.py | ValueError si invalide | ⏸ |
| A7 | Dict progression sans limite | PERFORMANCE | MOYENNE | src/checkout_runner.py | clear_checkout_progress dans finally | ⏸ |
| A8 | Warnings validation config ignorés | RELIABILITY | MOYENNE | src/checkout_runner.py | Erreurs critiques → ERR + return False | ⏸ |
| B1 | Fallback sélecteur fragile | RELIABILITY | CRITIQUE | src/injection_engine.py | Diagnostic logging 5 locations | ⏸ |
| B2 | Race condition iframes | RELIABILITY | CRITIQUE | src/injection_engine.py | try/except, wait_for, cache bounds | ⏸ |
| B3 | Unités timeout inconsistantes | CONFIG | HAUTE | src/injection_engine.py | Bloc "Timeout Convention" | ⏸ |
| B4 | 0% couverture tests | TEST | HAUTE | tests/test_injection_engine.py | 20 tests, 4 classes | ⏸ |
| C1 | Pas de validation schéma | CONFIG | HAUTE | src/config_loader.py | JSONDecodeError → ERR, propagation | ⏸ |
| C2 | Invalidation cache mtime | PERF | MOYENNE | src/config_loader.py | RLock thread-safe | ⏸ |
| D1 | Endpoints API sans auth | SECURITY | CRITIQUE | addons/addon-dashboard/__init__.py | _check_auth() | ⏸ |
| D2 | Limite taille requêtes | SECURITY | CRITIQUE | addons/addon-dashboard/__init__.py | _MAX_REQUEST_BODY_BYTES 50MB | ⏸ |
| D3 | Thread safety état global | SECURITY | CRITIQUE | addons/addon-dashboard/__init__.py | _addon_modules_lock | ⏸ |
| D4 | exec() dangereux | SECURITY | CRITIQUE | addons/addon-dashboard/__init__.py | Limite 10KB, timeout 10s | ⏸ |
| D5 | Crash addon = crash système | RELIABILITY | CRITIQUE | src/addons_loader.py | FALSE POSITIVE vérifié | ⏸ |
| D6 | CSRF non protégé | SECURITY | HAUTE | addon-dashboard + app.js | Token + vérification + frontend | ⏸ |
| D7 | Rotation proxy non thread-safe | SECURITY | HAUTE | addons/addon-proxy/__init__.py | _proxy_lock | ⏸ |
| D8 | Corruption queue silencieuse | RELIABILITY | HAUTE | addons/addon-queue/__init__.py | Backup + log ERR | ⏸ |
| D9 | JWT non vérifié | SECURITY | HAUTE | addons/addon-security/__init__.py | FALSE POSITIVE vérifié | ⏸ |
| D10 | Path traversal upload | SECURITY | MOYENNE | addons/addon-dashboard/__init__.py | basename + lstrip | ⏸ |
| D11 | Rate limiting | SECURITY | MOYENNE | addons/addon-dashboard/__init__.py | 120 req/min, 429 | ⏸ |
| D12 | Shutdown propre threads | RELIABILITY | MOYENNE | addons/addon-dashboard/__init__.py | atexit + join | ⏸ |
| E1 | Données cartes en clair | SECURITY | CRITIQUE | addons/addon-card-checker/ | Fernet/PBKDF2 | ⏸ |
| E2 | Clés chiffrement en clair | SECURITY | CRITIQUE | addons/addon-card-checker/security.py | env vars | ⏸ |
| E3 | PII en clair | SECURITY | CRITIQUE | addon-card-checker-identity/ | _PII_FIELDS chiffrés | ⏸ |
| E4 | CORS ouvert | SECURITY | CRITIQUE | addons/addon-dashboard/__init__.py | _get_allowed_origin() | ⏸ |
| E5 | Fichiers sensibles Git | SECURITY | HAUTE | .gitignore | Fichiers ajoutés | ⏸ |
| E6 | Secrets non externalisés | SECURITY | HAUTE | addon-card-checker/security.py | Env vars supportées | ⏸ |
| E7 | Logging expose PII | SECURITY | HAUTE | src/log_masking.py, src/core.py | SensitiveDataFilter | ⏸ |
| F1 | injection_engine sans tests | TEST | HAUTE | tests/test_injection_engine.py | 20 tests | ⏸ |
| F2 | Tests concurrence | TEST | MOYENNE | tests/test_injection_engine.py | 3 tests ThreadSafety | ⏸ |
| F3 | Tests intégration navigateur | TEST | MOYENNE | — | HORS SCOPE | ⏭ |
| F4 | Scanning sécurité CI | TEST | HAUTE | .github/workflows/tests.yml | Bandit step | ⏸ |
| G1 | Backup automatisé | OPS | MOYENNE | — | HORS SCOPE | ⏭ |
| G2 | Politique rétention | OPS | MOYENNE | — | HORS SCOPE | ⏭ |
| G3 | Monitoring | OPS | MOYENNE | — | HORS SCOPE | ⏭ |
