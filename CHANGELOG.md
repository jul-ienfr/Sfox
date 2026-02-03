# Changelog

Toutes les modifications notables du projet sont consignées ici.

---

## [Non publié]

- **addon-dashboard** : filtre par période (7 / 30 derniers jours) ; filtre par site/URL ; export JSON `/api/export/json` ; paramètres d’URL pour pré-appliquer les filtres (`?profile=…&status=…&period=7|30&url=…`) ; aria-label pour le filtre période et site/URL.
- **Documentation** : section « Add-on Dashboard » dans guide.md (filtres, exports CSV/JSON, pré-filtres par URL) ; mise à jour plan_suite.md et addons/README.md (dashboard, tests).
- **Tests** : addon-monitoring (register, hooks, _before_run avec fichier temporaire) ; addon-queue ; addon-scheduler ; test dashboard index (filter-period, filter-url, applyParamsToFilters) ; test export JSON. Suite totale : 50 tests (addon-audit : register, hooks, _append avec fichier temporaire).
- **addon-monitoring, addon-queue, addon-audit** : remplacement de `datetime.utcnow()` par `datetime.now(timezone.utc)` (dépréciation Python 3.12+).
- **Git** : dépôt initialisé (commit initial, tag v1.0.0) ; commits doc (plan_suite, README, scripts/README, guide).

---

## [1.0.0] - 2025-02-03

### Ajouté

- **addon-captcha** : support Anti-Captcha (reCAPTCHA v2/v3) et CapMonster Cloud ; paramètres `anticaptcha_min_score`, `capmonster_min_score`.
- **addon-dashboard** : filtres par profil et par statut ; bouton Rafraîchir ; rafraîchissement automatique (30 s) ; i18n fr/en (`?locale=en`) ; export CSV `/api/export/csv` ; indicateur « Dernière mise à jour ».
- **addon-api** : tests (endpoints /health, /status, 404).
- **Tests** : suites addon-dashboard (api/status, api/export/csv, index HTML, 404), addon-api ; tests i18n (clés fr/en) ; fermeture propre du serveur HTTP dans les tests dashboard (plus de ResourceWarning).
- **i18n** : locales fr/en (addon-i18n) utilisées dans le core, profile_manager, checkout_runner, site_recorder, install_dependencies, migrate_fingerprints, session_to_auto, auto_to_playwright, auto_to_site_config, run_config_tools, run_checkout_from_queue, run_migrate_configs, print_launcher_menu ; variable d'environnement `LOCALE=fr|en`.
- **Documentation** : section « Add-on CAPTCHA » et Dépannage dans guide.md ; section « Évolutions récentes » dans plan_suite.md ; README racine ; Launcher [16] menu en locale ; indication option `-v` pour les tests (README, guide, Launcher [15]).
- **Packaging** : PyInstaller (build_pyinstaller.py), Docker (Dockerfile, requirements.txt, .dockerignore).
- **addon-test-selectors** : mode live pour vérifier les sélecteurs (`validate_config_live()`, CLI `--live [URL]`).

### Modifié

- Rien pour l’instant.

### Corrigé

- ResourceWarning (socket non fermé) dans le test `test_dashboard_index_returns_html`.
