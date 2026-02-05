# Changelog

Toutes les modifications notables du projet sont consignées ici.

---

## [Non publié]

- **addon-api** : README addon-api (API /health, /status, rate limiting, CORS, run_api_server, stop_api_server). addons/README : lien addon-api/README.md.
- **addon-monitoring** : README addon-monitoring (données, hooks, activation, consommateurs dashboard/api). addons/README : lien addon-monitoring/README.md. docs/guide.md : liens addon-monitoring/README (section Dashboard, Dépannage).
- **addon-queue** : correction import `timezone` dans `__init__.py` ; README addon-queue (données, push/pop, hooks, Launcher [12]). addons/README : lien addon-queue/README.md.
- **tests** : correction test_addons.py — `test_scheduler_load_schedules_missing_returns_empty` (renommé depuis `test_scheduler_load_schedule_missing_returns_none`, fonction `_load_schedules` au pluriel). 78 tests passent.
- Prochaines évolutions à définir.
- **Publication** : pour taguer la version 1.2.49 : `git tag v1.2.49` puis `git push origin v1.2.49` (voir README, section Publication). *Version actuelle en développement : 1.2.49.*

---

## [1.2.49] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « requirements » (requirements.txt, requirements-dev.txt) ; entrée « .gitignore » (.gitignore).

---

## [1.2.48] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « .gitignore » (lien .gitignore, Python, env, IDE, recordings/, couverture). **Tests** : 70 tests OK (vérification).

---

## [1.2.47] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « docs (index) » (lien docs/README, index de la documentation).

---

## [1.2.46] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Guide » (lien docs/guide.md, phases, flux paiement, scripts, add-ons, dépannage).

---

## [1.2.45] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « i18n » (addon-i18n, locales fr/en, LOCALE, get_message, Launcher [16]).

---

## [1.2.44] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « docs (index) » (lien docs/README, index documentation) ; entrée « Coverage » (.coveragerc, run_tests_with_coverage.bat, requirements-dev.txt).

---

## [1.2.43] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Packaging » (lien addon-packaging/README, PyInstaller, Docker) ; entrée « Coverage » (.coveragerc, run_tests_with_coverage.bat, requirements-dev.txt).

---

## [1.2.42] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Coverage » (lien .coveragerc, run_tests_with_coverage.bat, requirements-dev.txt) ; entrée « Editorconfig » (.editorconfig, style commun).

---

## [1.2.41] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Editorconfig » (lien .editorconfig, style commun indent/UTF-8/LF).

---

## [1.2.40] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Dependabot » (lien .github/dependabot.yml, mises à jour pip et github-actions mensuelles).

---

## [1.2.39] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Guide » (lien docs/guide.md, phases, flux paiement, scripts, add-ons, dépannage) ; entrée « Issues / PR » (ISSUE_TEMPLATE, PULL_REQUEST_TEMPLATE).

---

## [1.2.38] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « CI » (lien .github/workflows/tests.yml, tests push/PR, Python 3.10-3.13, couverture) ; entrée « Issues / PR » (ISSUE_TEMPLATE, PULL_REQUEST_TEMPLATE).

---

## [1.2.37] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « CI » (lien .github/workflows/tests.yml, tests sur push/PR, Python 3.10-3.13, couverture).

---

## [1.2.36] - 2025-02-03

### Ajouté

- **addon-dashboard** : GET `/api/health` (health check, réponse `{"status": "ok", "service": "addon-dashboard"}`). README et guide : entrée API. addons/README : mention /api/health. Test test_dashboard_api_health_returns_ok. docs/plan_suite : entrée addon-dashboard /api/health. Suite à **70 tests**.

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Profils » (lien profiles/README, profils checkout, Launcher [1] [2]).

---

## [1.2.35] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « src (Core) » (lien src/README, checkout_runner, injection_engine, auto_to_site_config, site_recorder, etc.) ; entrées « Sécurité », « Contrib » et « Launcher » (SECURITY.md, CONTRIBUTING.md, section 3, touches [1]-[16], Launcher.bat).

---

## [1.2.34] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Sécurité » (lien SECURITY.md, politique de sécurité) ; entrées « Contrib » et « Launcher » (CONTRIBUTING.md, section 3, touches [1]-[16], Launcher.bat).

---

## [1.2.33] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Add-ons » (lien addons/README, addons.json, hooks ; Launcher [11] [12] [14] [15]) ; entrées « Contrib » et « Launcher » (CONTRIBUTING.md, section 3, touches [1]-[16], Launcher.bat).

---

## [1.2.32] - 2025-02-03

### Ajouté

- **addon-dashboard** : en-têtes CORS sur les routes API (status, export/csv, export/json) ; OPTIONS preflight ; README (CORS, section Tests). Tests : test_dashboard_options_api_status_returns_cors (OPTIONS CORS) ; test_dashboard_api_export_csv/json avec paramètres. manifest : description CORS. addons/README : mention CORS. docs/guide.md : CORS et OPTIONS preflight. docs/plan_suite : entrée addon-dashboard CORS.

### Modifié

- **Tests** : suite à **69 tests**.
- **docs/plan_suite.md** : section 6 Référence rapide — entrées « Contrib » et « Launcher » (CONTRIBUTING.md, section 3, touches [1]-[16], Launcher.bat).

---

## [1.2.31] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Site configs » (lien site_configs/README, Launcher [5], diff/lint/validate [10]) ; entrée « Launcher » (lien section 3, touches [1]-[16], Launcher.bat).

---

## [1.2.30] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Data » (lien data/README, fichiers exemple, Launcher [5D]) ; entrée « Launcher » (lien section 3, touches [1]-[16], Launcher.bat).

---

## [1.2.29] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Data » (lien data/README, fichiers exemple, Launcher [5D]).

---

## [1.2.28] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Add-ons » (lien addons/README, addons.json, hooks ; Launcher [11] [12] [14] [15]).

---

## [1.2.27] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Scripts » (lien scripts/README, run_dashboard, run_api, run_config_tools, run_migrate_configs, run_checkout_from_queue, merge_config, diff_config, lint_config, validate_selectors ; Launcher [10]-[14]).

---

## [1.2.26] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Tests » (lien tests/README, 68 tests, Launcher [15], run_tests.bat, run_tests_with_coverage.bat, commande unittest).

---

## [1.2.25] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Dashboard / API » (scripts run_dashboard.py, run_api.py ; run_dashboard_server, stop_dashboard_server ; lien addon-dashboard/README).

---

## [1.2.24] - 2025-02-03

### Ajouté

- **addon-dashboard** : filtres (profil, statut, période 7/30 j, URL) avec paramètres d’URL (?profile=, ?status=, ?period=, ?url=) ; /api/status et exports CSV/JSON acceptent les mêmes paramètres de requête ; liens « Télécharger CSV » / « Télécharger JSON » mis à jour dynamiquement selon les filtres ; stop_dashboard_server() pour arrêt propre ; README addon-dashboard (API, paramètres, run/stop). Tests : test_dashboard_api_status_with_query_params_filters, vérification stop_dashboard_server. docs/guide.md et addons/README : lien addon-dashboard/README.

### Modifié

- **Tests** : suite à **68 tests**. Documentation mise à jour (README, guide, tests/README, scripts/README, CONTRIBUTING, run_tests.bat, run_tests_with_coverage.bat, .github/workflows/tests.yml).

---

## [1.2.22] - 2025-02-03

### Ajouté

- **scripts/merge_config.py** : CLI pour addon-diff merge_config (base + override ; option `--out result.json`). scripts/README, addons/README, addon-diff/README mis à jour.

---

## [1.2.21] - 2025-02-03

### Ajouté

- **addon-diff** : merge_config (merge profond de deux site_config) ; README addon-diff (API diff_config/merge_config, script CLI). addons/README : lien addon-diff/README, mention merge_config.

### Modifié

- **addon-diff** : gestion des erreurs JSON/OSError dans diff_config. 6 tests ajoutés (diff JSON invalide, merge_config). manifest : description « Diff et merge entre deux site_config ».

---

## [1.2.20] - 2025-02-03

### Modifié

- **tests/README.md** : Voir aussi — précision sur plan_suite (section 6 Référence rapide : hooks, prérequis Python, publication).

---

## [1.2.19] - 2025-02-03

### Modifié

- **addons/README.md** : Voir aussi — précision sur plan_suite (section 6 Référence rapide : hooks, prérequis Python, publication).

---

## [1.2.18] - 2025-02-03

### Modifié

- **CONTRIBUTING.md** : section Documentation — lien vers docs/plan_suite.md section 6 (Référence rapide : hooks, prérequis Python, publication).

---

## [1.2.17] - 2025-02-03

### Modifié

- **docs/guide.md** : Voir aussi — précision sur plan_suite (section 6 Référence rapide : hooks, prérequis Python, publication).

---

## [1.2.16] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — entrée « Prérequis Python » (lien README Prérequis, versions 3.10–3.13).

---

## [1.2.15] - 2025-02-03

### Modifié

- **README** : section Publication — précision : numéro dans VERSION = version à taguer (même X.Y.Z que CHANGELOG).

---

## [1.2.14] - 2025-02-03

### Modifié

- **README, CONTRIBUTING, docs/guide.md** : Prérequis / Dépannage — précision « testé en CI : 3.10 à 3.13 » pour Python. docs/plan_suite.md : ligne Version 1.2.14 mise à jour.

---

## [1.2.13] - 2025-02-03

### Modifié

- **CI** : workflow tests — Python 3.13 ajouté à la matrice (3.10, 3.11, 3.12, 3.13). docs/plan_suite.md, docs/guide.md et tests/README.md : liste des versions Python de la CI (3.10–3.13) mise à jour.

---

## [1.2.12] - 2025-02-03

### Modifié

- **Version** : passage à 1.2.12 (VERSION, README, docs/README.md, docs/plan_suite.md). CHANGELOG : section 1.2.12 et rappel de publication pour la prochaine release.

---

## [1.2.11] - 2025-02-03

### Ajouté

- **Dependabot** : `.github/dependabot.yml` — mises à jour pip et github-actions (mensuel). README Structure : entrée dependabot.yml. docs/plan_suite.md : section 8, entrée « Dependabot ».

---

## [1.2.10] - 2025-02-03

### Modifié

- **docs/plan_suite.md** : section 6 Référence rapide — lien vers README Publication (checklist avant tag).

---

## [1.2.9] - 2025-02-03

### Modifié

- **docs/guide.md** : Sommaire — lien vers README Publication (checklist avant tag).

---

## [1.2.8] - 2025-02-03

### Modifié

- **README** : section Voir aussi — lien vers Publication (checklist avant tag).

---

## [1.2.7] - 2025-02-03

### Modifié

- **docs/README.md** : section Voir aussi — lien vers README Publication (checklist avant tag).

---

## [1.2.6] - 2025-02-03

### Modifié

- **CONTRIBUTING.md** : section Documentation — lien vers README Publication (checklist avant tag).

---

## [1.2.5] - 2025-02-03

### Modifié

- **docs/guide.md** : section Voir aussi — lien vers README Publication (checklist avant tag).

---

## [1.2.4] - 2025-02-03

### Modifié

- **README** : section Publication — checklist avant tag (1. Tests, 2. VERSION et CHANGELOG, 3. Tag et push).

---

## [1.2.3] - 2025-02-03

### Ajouté

- **Issues** : modèles d'issues GitHub (`.github/ISSUE_TEMPLATE/`) — Bug (bug_report.md), Évolution (feature_request.md) ; config.yml (blank_issues_enabled). CONTRIBUTING.md et README Structure : mention des modèles d'issues. docs/plan_suite.md : section 8, entrée « Issues ». docs/README.md : intro — lien vers modèles d'issues.

---

## [1.2.2] - 2025-02-03

### Ajouté

- **PR** : **.github/PULL_REQUEST_TEMPLATE.md** — modèle de PR (description, checklist tests/doc/couverture, lien CONTRIBUTING). CONTRIBUTING.md : mention du modèle PR. README : tableau Structure — entrée `.github/PULL_REQUEST_TEMPLATE.md`. docs/plan_suite.md : section 8, entrée « PR ». docs/README.md : intro — lien vers modèle de PR.

---

## [1.2.1] - 2025-02-03

### Ajouté

- **Documentation** : guide.md — section Tests : paragraphe « Style (contributeurs) » avec lien vers .editorconfig et editorconfig.org ; section Voir aussi — lien vers SECURITY.md. **CONTRIBUTING.md** : checklist contributeurs (tests, couverture, style, prérequis, liens vers README, guide, tests/README) ; section « Installation rapide (développeurs) » (pip install, optionnel requirements-dev, vérification des tests) ; **Sommaire** cliquable ; section Documentation — lien vers SECURITY.md. README Développement et Voir aussi : lien vers CONTRIBUTING.md ; tableau Documentation — entrée CONTRIBUTING.md et SECURITY.md ; tableau Structure — SECURITY.md. **SECURITY.md** : politique de sécurité (signalement des vulnérabilités). **docs/README.md** : intro « Pour contribuer : CONTRIBUTING.md », Voir aussi CONTRIBUTING.md et SECURITY.md ; plan_suite description « Version projet 1.2.0 » puis 1.2.1. **docs/plan_suite.md** : entrée Contrib (CONTRIBUTING.md, liens) ; entrée « Sécurité » (SECURITY.md, liens README et docs/README). Vérification : 59 tests OK.

---

## [1.2.0] - 2025-02-03

### Ajouté

- **CI** : workflow GitHub Actions (`.github/workflows/tests.yml`) exécutant les 59 tests sur push et pull request (branches `main` / `master`) avec Python 3.10, 3.11 et 3.12 ; rapport de couverture (`coverage report -m`) dans les logs. Badge CI dans README (remplacer OWNER/REPO par le dépôt).
- **Couverture** : documentation (README, guide.md, tests/README.md) pour lancer les tests avec couverture en local (`coverage run` / `coverage report -m`). Fichier **.coveragerc** (source : src, addons, scripts ; omit : tests). Script **run_tests_with_coverage.bat** (Windows) pour tests + rapport de couverture. Fichier **requirements-dev.txt** (coverage) ; CI et script Windows utilisent ces dépendances optionnelles. **run_tests_with_coverage.bat** utilise `pip install -r requirements-dev.txt`. **docs/README.md** : liens run_tests_with_coverage.bat et requirements-dev.txt. **README** : section « Avant de soumettre » (checklist tests / couverture). **.editorconfig** : style commun (indent 4 Python, 2 JSON/YAML/MD, UTF-8, LF, trim trailing whitespace). **docs/plan_suite.md** : entrée Contrib (script, docs/README, Avant de soumettre, .editorconfig).
- **Documentation** : README et guide.md mis à jour (sections Tests et Développement) pour mentionner la CI.

---

## [1.1.0] - 2025-02-03

### Ajouté

- **addon-dashboard** : filtre par période (7 / 30 derniers jours) ; filtre par site/URL ; export JSON `/api/export/json` ; paramètres d’URL pour pré-appliquer les filtres (`?profile=…&status=…&period=7|30&url=…`) ; aria-label pour les filtres période et site/URL.
- **Documentation** : section « Add-on Dashboard » dans guide.md (filtres, exports CSV/JSON, pré-filtres par URL) ; section « Tests » dans guide.md (59 tests, Launcher [15], référence rapide Dashboard/API/Tests) ; Dépannage « Dashboard vide » et « Les tests échouent » → lien section Tests ; plan_suite.md et addons/README.md mis à jour.
- **Tests** : suite étendue à **59 tests** — addon-monitoring, addon-audit, addon-queue, addon-scheduler, addon-notifications, addon-proxy, addon-telemetry, addon-video, addon-packaging ; dashboard (filter-period, filter-url, applyParamsToFilters, export JSON). tests/README.md : intro « 59 tests », tableau addons corrigé.
- **README** : section « Développement » (tests, add-ons, guide, prérequis pour contribuer) ; section « Référence rapide » (tableau Launcher [11]/[14]/[15], lien vers guide#tests) ; **Sommaire** cliquable (liens vers toutes les sections) ; **Structure du projet** avec run_tests.bat ; section **Pour aller plus loin** (Publication, plan_suite), ajoutée au Sommaire. **guide.md** section Tests : lien vers README#référence-rapide, mention run_tests.bat. **run_tests.bat** : script à la racine pour lancer les tests (59 tests, -v) sous Windows ; doc dans README, guide, scripts/README, tests/README, plan_suite. **scripts/README.md** : entrée Tests (Launcher [15], 59 tests), exemple unittest. **.gitignore** : `recordings/` (sessions, vidéos). **docs/README.md** : intro avec liens Launcher.bat, run_tests.bat à la racine.

### Modifié

- **addon-monitoring, addon-queue, addon-audit** : remplacement de `datetime.utcnow()` par `datetime.now(timezone.utc)` (dépréciation Python 3.12+).
- **README** : section Tests (59 tests), « Dernières évolutions » après la version.

### Corrigé

- **addon-notifications** : erreur de syntaxe (f-string imbriquée) dans le message Discord.
- **addon-audit** : import manquant `timezone` pour `datetime.now(timezone.utc)`.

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
