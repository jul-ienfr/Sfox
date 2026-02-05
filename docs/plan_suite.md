# Plan de suite – Camoufox Optimizer

**Version du plan** : 1.0 (finalisé). **Version du projet** : 1.2.49 (fichier `VERSION` ; détail dans [CHANGELOG.md](../CHANGELOG.md)).  
**Document de référence** : livrable Phase 1 + add-ons + Launcher/scripts. Ce qui est livré est considéré comme terminé ; la section 5 liste un backlog optionnel.

---

## Sommaire

1. [Phase 1 (base minimum)](#1-phase-1-base-minimum--livré)
2. [Add-ons](#2-add-ons--tous-livrés)
3. [Launcher et scripts](#3-launcher-et-scripts--livrés)
4. [Fichiers exemple data/](#4-fichiers-exemple-data--livrés)
5. [Backlog / Évolutions futures](#5-backlog--évolutions-futures)
6. [Référence rapide](#6-référence-rapide)
7. [État final](#7-état-final)
8. [Évolutions récentes](#8-évolutions-récentes)

---

## 1. Phase 1 (base minimum) – LIVRÉ

- **Core** : chargement des phases (domcontentloaded, wait_for_phase_elements_ready), vérification des champs (verify_and_retry_phase), gestion des erreurs (on_step_failure émis depuis checkout_runner + injection_engine).
- **auto_to_site_config** : priorisation sélecteurs (data-testid, label, placeholder), paramètres par défaut (phase_element_wait_ms, error_handlers, etc.), blocs minimaux (settings, checkout_methods, shipping_methods, payment_methods, field_transforms), skip_if_not_found pour boutons cookie/banner, templates plateformes, validation (validate_site_config), migration (--migrate, --dry-run).
- **Recorder / session** : capture element_testid, element_placeholder, field_label ; conservation dans session_to_auto.
- **Documentation** : guide.md (phases, flux paiement, iframes, erreurs, schedule, pre_purchase_wait, migration, scripts/Launcher).
- **Add-ons (architecture)** : addons_loader (hooks), addons/addons.json, _proxy_override et _record_video_dir utilisés dans checkout_runner.

---

## 2. Add-ons – TOUS LIVRÉS

| Add-on | Config / usage |
|--------|----------------|
| addon-captcha | 2Captcha, Anti-Captcha ou CapMonster Cloud (reCAPTCHA v2/v3) ; data/addon_captcha_config.json |
| addon-monitoring | data/addon_monitoring_metrics.json ; after_run pour runs "running" |
| addon-notifications | data/addon_notifications_config.json ; webhook + Discord |
| addon-scheduler | data/schedule.json ; before_run attente start_at |
| addon-queue | data/addon_queue.json ; push/pop, Launcher [12] ; [addon-queue/README.md](../addons/addon-queue/README.md) |
| addon-test-selectors | validate_config ; scripts/validate_selectors.py |
| addon-diff | diff_config ; scripts/diff_config.py |
| addon-lint | lint_config ; scripts/lint_config.py |
| addon-api | run_api_server (8765) ; Launcher [14] |
| addon-dashboard | run_dashboard_server (8766) ; Launcher [11] |
| addon-proxy | data/addon_proxy_list.json ; _proxy_override |
| addon-video | data/addon_video_config.json ; _record_video_dir dans checkout_runner |
| addon-audit | data/addon_audit.json ; run_start, checkout_success/failure |
| addon-telemetry | data/addon_telemetry_config.json ; POST anonyme vers endpoint |
| addon-i18n | locales/fr.json, en.json ; get_message(key, locale) |
| addon-packaging | README PyInstaller / Docker |

Détails : `addons/README.md`.

---

## 3. Launcher et scripts – LIVRÉS

| Touche | Action |
|--------|--------|
| [1] | Créer / gérer des profils |
| [2] | Ouvrir dossier Profils |
| [3] | Lancer le checkout |
| [4] | Site Recorder |
| [4H] | Checkout hybride |
| [5] | Ouvrir Configs sites |
| [5D] | Ouvrir dossier Data |
| [6] | Installation / réparation dépendances |
| [7] | Tester fingerprint |
| [8] | Migrer fingerprints |
| [9] | Convertisseur session / config site |
| [10] | Outils config (diff / lint / validate) |
| [11] | Dashboard (addon) |
| [12] | Checkout depuis la file (addon-queue) |
| [13] | Migrer site_configs |
| [14] | API serveur (addon-api) |
| [15] | Lancer les tests (addons diff/lint/validate) |
| [16] | Afficher le menu (locale i18n : fr/en) |
| [0] | Quitter |

**Scripts** : `scripts/run_config_tools.py`, `run_migrate_configs.py`, `run_checkout_from_queue.py`, `run_dashboard.py`, `run_api.py`, `diff_config.py`, `lint_config.py`, `validate_selectors.py`.

---

## 4. Fichiers exemple data/ – LIVRÉS

- addon_queue.json.example  
- addon_notifications_config.json.example  
- addon_proxy_list.json.example  
- schedule.json.example  
- addon_captcha_config.json.example  
- addon_telemetry_config.json.example  
- addon_video_config.json.example  

Détails : `data/README.md`.

---

## 5. Backlog / Évolutions futures

Non bloquant ; à traiter selon besoin.

| Priorité | Item | Description |
|----------|------|-------------|
| P2 | Tests | Tests unitaires ou d'intégration. **Fait** : tests/test_migration.py, tests/test_addons.py (diff, lint, validate_selectors, dashboard, api, addon-monitoring, addon-audit, addon-notifications, addon-proxy, addon-queue, addon-packaging, addon-scheduler, addon-telemetry, addon-video, i18n, captcha). |
| P2 | addon-test-selectors (live) | Mode avec navigateur pour vérifier les sélecteurs. **Fait** : `validate_config_live()`, CLI `--live [URL]`. |
| P3 | addon-captcha | Support reCAPTCHA v3 ou Anti-Captcha. **Fait** : v3 via 2Captcha ; v2/v3 via Anti-Captcha (anticaptcha) ; v2/v3 via CapMonster Cloud (capmonster). |
| P3 | addon-dashboard | Page plus riche (graphiques, historique). **Fait** : cartes succès/échec/en cours, graphique 7 jours, tableau 30 derniers runs, filtre par profil. |
| P3 | addon-packaging | Scripts réels PyInstaller / Docker. **Fait** : build_pyinstaller.py, Dockerfile, requirements.txt, .dockerignore. |
| P3 | i18n | Étendre locales et les utiliser dans le core/Launcher. **Fait** : locales fr/en (addon-i18n), get_i18n_message ; core (tableau profils), profile_manager [1], checkout_runner [3], site_recorder (génération config) [4], install_dependencies [6], migrate_fingerprints [8], session_to_auto, auto_to_playwright, auto_to_site_config [9], run_config_tools [10], run_checkout_from_queue [12], run_migrate_configs [13], print_launcher_menu ; LOCALE=fr\|en. |
| P3 | Doc | Section Démarrage rapide. **Fait** : déjà dans guide.md. |

---

## 6. Référence rapide

- **Hooks core** : before_run, after_run, before_phase, after_phase, on_step_failure, on_checkout_success, on_checkout_failure, config_loaded.
- **Config spéciale core** : _proxy_override (addon-proxy), _record_video_dir (addon-video).
- **Challenge detection** : execution_settings.challenge_detection ; solvers : flaresolverr, recaptcha_audio, tesseract, 2captcha, addon_captcha.
- **Docs** : `README.md` (racine), `CHANGELOG.md`, `VERSION`, `docs/guide.md` (dont section Scripts), `addons/README.md`, `data/README.md`.
- **docs (index)** : [docs/README.md](../docs/README.md) — index de la documentation (guide, plan_suite, run_tests, CONTRIBUTING, modèles PR/issues).
- **Guide** : [docs/guide.md](../docs/guide.md) — guide complet (phases, flux paiement, scripts, add-ons API/Dashboard/CAPTCHA, section Tests, dépannage).
- **Add-ons** : [addons/README.md](../addons/README.md) — liste des add-ons, `addons/addons.json`, hooks ; Launcher [11] dashboard, [12] queue, [14] API, [15] tests.
- **i18n** : addon-i18n — locales fr/en (`addons/addon-i18n/locales/fr.json`, `en.json`) ; variable d'environnement **LOCALE**=fr|en ; `get_message(key, locale)` ; Launcher [16] menu.
- **Packaging** : [addons/addon-packaging/README.md](../addons/addon-packaging/README.md) — PyInstaller (`build_pyinstaller.py`), Docker (Dockerfile, requirements.txt).
- **Data** : [data/README.md](../data/README.md) — fichiers exemple (addon_queue.json.example, schedule.json, addon_proxy_list.json.example, etc.) ; Launcher [5D] ouvrir dossier Data.
- **Profils** : [profiles/README.md](../profiles/README.md) — profils checkout (identité, fingerprint) ; Launcher [1] créer/gérer profils, [2] ouvrir dossier Profils.
- **Site configs** : [site_configs/README.md](../site_configs/README.md) — configs par site (JSON) ; Launcher [5] Configs sites ; diff/lint/validate via [10].
- **Scripts** : [scripts/README.md](../scripts/README.md) — run_dashboard [11], run_api [14], run_config_tools [10], run_migrate_configs [13], run_checkout_from_queue [12], **cli.py** (CLI unifié : backup, diff, merge, lint, validate, verify-env), merge_config, diff_config, lint_config, validate_selectors.
- **src (Core)** : [src/README.md](../src/README.md) — checkout_runner, injection_engine, auto_to_site_config, site_recorder, session_to_auto, auto_to_playwright, migrate_fingerprints ; modules appelés par les scripts et le Launcher.
- **Dashboard / API** : `scripts/run_dashboard.py` (port 8766), `scripts/run_api.py` (8765) ; addon-dashboard : `run_dashboard_server()`, `stop_dashboard_server()`. Voir [addons/addon-dashboard/README.md](../addons/addon-dashboard/README.md).
- **Prérequis Python** : [README — Prérequis](../README.md#prérequis) (3.10+, testé en CI : 3.10, 3.11, 3.12, 3.13).
- **requirements** : [requirements.txt](../requirements.txt) (dépendances projet) ; [requirements-dev.txt](../requirements-dev.txt) (optionnel, couverture).
- **Tests** : [tests/README.md](../tests/README.md) — 70 tests ; Launcher [15] ; `run_tests.bat` / `run_tests_with_coverage.bat` (Windows) ; `python -m unittest discover -s tests -p test_*.py`.
- **Coverage** : [.coveragerc](../.coveragerc) — couverture de code (source src/addons/scripts) ; `run_tests_with_coverage.bat` (Windows) ; `requirements-dev.txt` (optionnel).
- **CI** : [.github/workflows/tests.yml](../.github/workflows/tests.yml) — tests sur push/PR (branches main/master) ; Python 3.10, 3.11, 3.12, 3.13 ; rapport de couverture. [.github/workflows/config-check.yml](../.github/workflows/config-check.yml) — vérification environnement et lint des site_configs (`python scripts/cli.py verify-env --site-configs` + lint).
- **Dependabot** : [.github/dependabot.yml](../.github/dependabot.yml) — mises à jour pip et github-actions (mensuel).
- **Publication** : [README — Publication](../README.md#publication-tag) (checklist avant tag : tests, VERSION, CHANGELOG, tag et push).
- **Sécurité** : [SECURITY.md](../SECURITY.md) — politique de sécurité (signalement des vulnérabilités).
- **Contrib** : [CONTRIBUTING.md](../CONTRIBUTING.md) — checklist contributeurs (tests, couverture, style, prérequis, liens README/guide/tests).
- **Editorconfig** : [.editorconfig](../.editorconfig) — style commun (indent 4 Python, 2 JSON/YAML/MD ; UTF-8, LF, trim trailing whitespace).
- **Issues / PR** : [.github/ISSUE_TEMPLATE/](../.github/ISSUE_TEMPLATE/) (modèles Bug, Évolution) ; [.github/PULL_REQUEST_TEMPLATE.md](../.github/PULL_REQUEST_TEMPLATE.md) (checklist PR).
- **Launcher** : [plan_suite section 3](#3-launcher-et-scripts--livrés) — touches [1]-[16] ; `Launcher.bat` à la racine.

---

## 7. État final

Le plan est **finalisé**. Tous les livrables prévus (Phase 1, add-ons, Launcher, scripts, fichiers exemple) sont **implémentés**. La section 5 constitue un **backlog optionnel**. Les évolutions post-plan sont listées en section 8.

---

## 8. Évolutions récentes

Liste des améliorations ajoutées après la livraison du plan initial.

| Domaine | Évolution |
|---------|-----------|
| **Version** | 1.1.0 (VERSION, CHANGELOG.md) — dashboard (filtres, export JSON, pré-filtres URL), 59 tests addons, dépréciation Python corrigée, section Tests dans guide. |
| **addon-captcha** | Support Anti-Captcha (reCAPTCHA v2/v3) ; support CapMonster Cloud (reCAPTCHA v2/v3) ; paramètres `anticaptcha_min_score`, `capmonster_min_score`. |
| **addon-dashboard** | Filtres par profil et par statut ; bouton Rafraîchir ; rafraîchissement automatique (30 s) ; i18n fr/en (`?locale=en`) ; export CSV `/api/export/csv` et JSON `/api/export/json` ; indicateur « Dernière mise à jour » (heure du dernier chargement des données). |
| **Tests** | Suite **59 tests** : addon-dashboard, addon-api, addon-monitoring, addon-audit, addon-notifications, addon-proxy, addon-queue, addon-packaging, addon-scheduler, addon-telemetry, addon-video, i18n, captcha, diff, lint, validate_selectors ; test_migration. Section Tests dans guide.md (Launcher [15], référence rapide). |
| **Documentation** | Add-on API, Add-on Dashboard et Add-on CAPTCHA dans guide.md ; Sommaire et section Voir aussi dans guide.md ; README **docs/**, **src/**, **site_configs/**, **scripts/**, **tests/** et **profiles/** ; section Voir aussi dans README racine ; addons/README, data/README, guide.md, site_configs/README ; Structure du projet et évolutions récentes (changelog) dans README ; Dépannage, Launcher [16], CHANGELOG.md, VERSION, Publication (tag). |
| **addon-dashboard** (suite) | Indicateur « Total : N run(s) » ; aria-label (accessibilité) pour bouton et filtres ; filtre par période (7 / 30 derniers jours) ; filtre par site/URL ; paramètres d’URL pour pré-appliquer les filtres (?profile=…&status=…&period=7|30&url=…). |
| **Divers** | README racine (Sommaire cliquable, Référence rapide [11]/[14]/[15], Développement, Publication v1.1.0, Structure avec run_tests.bat) ; **run_tests.bat** (lancer les tests sous Windows) ; .gitignore (`recordings/`) ; scripts/README, tests/README, guide.md (run_tests.bat) ; section Scripts et Dépannage dans guide.md. |
| **CI** | **GitHub Actions** : workflow `.github/workflows/tests.yml` exécutant les 59 tests sur push et pull request (branches `main` / `master`) avec Python 3.10, 3.11, 3.12 et 3.13 ; rapport de couverture (`coverage report -m`) dans les logs. Dépendances : `requirements.txt` + **requirements-dev.txt** (coverage). README, guide.md et tests/README.md (sections Tests, couverture) mis à jour. **.coveragerc** (source src/addons/scripts, omit tests). **run_tests_with_coverage.bat** (Windows) pour tests + couverture. |
| **Contrib** | **run_tests_with_coverage.bat** utilise `requirements-dev.txt`. **docs/README.md** : liens run_tests_with_coverage.bat et requirements-dev.txt. **README** : section « Avant de soumettre » (checklist tests / couverture). **.editorconfig** : style commun (indent 4 pour Python, 2 pour JSON/YAML/MD, UTF-8, LF, trim trailing whitespace). **CONTRIBUTING.md** : checklist contributeurs (tests, couverture, style, prérequis, liens README/guide/tests) ; docs/README et guide.md « Voir aussi » : lien vers CONTRIBUTING.md. |
| **Sécurité** | **SECURITY.md** : politique de sécurité (signalement des vulnérabilités). README (Documentation, Structure) et docs/README (Voir aussi) : lien vers SECURITY.md. |
| **Version** | 1.2.1 (VERSION, CHANGELOG.md) — CONTRIBUTING (Installation rapide, Sommaire, lien SECURITY), SECURITY.md, guide Style et Voir aussi SECURITY, README Documentation/Structure, docs/README et plan_suite (Contrib, Sécurité). |
| **PR** | **.github/PULL_REQUEST_TEMPLATE.md** : modèle de PR (description, checklist tests/doc/couverture, lien CONTRIBUTING). README Structure et CONTRIBUTING : mention du modèle. |
| **Version** | 1.2.2 (VERSION, CHANGELOG.md) — modèle PR, README Structure, plan_suite entrée PR, docs/README lien modèle PR. |
| **Version** | 1.2.3 (VERSION, CHANGELOG.md) — modèles d'issues (Bug, Évolution), CONTRIBUTING, README Structure, plan_suite entrée Issues, docs/README lien issues. |
| **Version** | 1.2.4 (VERSION, CHANGELOG.md) — README section Publication : checklist avant tag (Tests, VERSION/CHANGELOG, Tag et push). |
| **Version** | 1.2.5 (VERSION, CHANGELOG.md) — docs/guide.md Voir aussi : lien vers README Publication (checklist avant tag). |
| **Version** | 1.2.6 (VERSION, CHANGELOG.md) — CONTRIBUTING.md Documentation : lien vers README Publication (checklist avant tag). |
| **Version** | 1.2.7 (VERSION, CHANGELOG.md) — docs/README.md Voir aussi : lien vers README Publication (checklist avant tag). |
| **Version** | 1.2.8 (VERSION, CHANGELOG.md) — README section Voir aussi : lien vers Publication (checklist avant tag). |
| **Version** | 1.2.9 (VERSION, CHANGELOG.md) — docs/guide.md Sommaire : lien vers README Publication (checklist avant tag). |
| **Version** | 1.2.10 (VERSION, CHANGELOG.md) — docs/plan_suite.md section 6 Référence rapide : lien vers README Publication (checklist avant tag). |
| **Dependabot** | **.github/dependabot.yml** : mises à jour pip et github-actions (mensuel). README Structure : entrée dependabot.yml. |
| **Version** | 1.2.23 (VERSION, CHANGELOG.md) — scripts/merge_config.py CLI, doc (addons/README Merge de configs). |
| **addon-dashboard** (suite) | README addon-dashboard (API, paramètres, run/stop) ; /api/status et exports CSV/JSON avec paramètres de requête (profile, status, period, url) ; liens export dynamiques ; stop_dashboard_server() ; tests query params (status, export csv, export json). |
| **Tests** | Suite **70 tests**. Documentation (README, guide, tests/README, scripts/README, CONTRIBUTING, run_tests.bat, run_tests_with_coverage.bat, CI) mise à jour. |
| **Version** | 1.2.24 (VERSION, CHANGELOG.md) — addon-dashboard (filtres API, export dynamique, stop_dashboard_server, README), 70 tests, doc mise à jour. |
| **Version** | 1.2.25 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Dashboard / API » (run_dashboard, run_api, stop_dashboard_server, lien addon-dashboard/README). |
| **Version** | 1.2.26 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Tests » (tests/README, 70 tests, Launcher [15], run_tests.bat, run_tests_with_coverage.bat, unittest). |
| **Version** | 1.2.27 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Scripts » (scripts/README, run_dashboard, run_api, run_config_tools, run_migrate_configs, run_checkout_from_queue, merge_config, diff_config, lint_config, validate_selectors ; Launcher [10]-[14]). |
| **Version** | 1.2.28 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Add-ons » (addons/README, addons.json, hooks ; Launcher [11] [12] [14] [15]). |
| **Version** | 1.2.29 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Data » (data/README, fichiers exemple, Launcher [5D]). |
| **Version** | 1.2.30 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « Data » et « Launcher » (data/README, section 3, touches [1]-[16], Launcher.bat). |
| **Version** | 1.2.31 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Site configs » (site_configs/README, Launcher [5], [10]) ; entrée « Launcher » (section 3, touches [1]-[16], Launcher.bat). |
| **Version** | 1.2.32 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « Contrib » et « Launcher » (CONTRIBUTING.md, section 3, touches [1]-[16], Launcher.bat). |
| **Version** | 1.2.33 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Add-ons » (addons/README, addons.json, hooks ; Launcher [11]-[15]) ; entrées « Contrib » et « Launcher ». |
| **Version** | 1.2.34 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Sécurité » (SECURITY.md) ; entrées « Contrib » et « Launcher ». |
| **Version** | 1.2.35 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « src (Core) » (src/README, checkout_runner, injection_engine, etc.) ; entrées « Sécurité », « Contrib », « Launcher ». |
| **Version** | 1.2.36 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Profils » (profiles/README, profils checkout, Launcher [1] [2]). |
| **Version** | 1.2.37 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « CI » (.github/workflows/tests.yml, tests push/PR, Python 3.10-3.13, couverture). |
| **Version** | 1.2.38 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « CI » et « Issues / PR » (workflows/tests.yml, ISSUE_TEMPLATE, PULL_REQUEST_TEMPLATE). |
| **Version** | 1.2.39 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « Guide » et « Issues / PR » (docs/guide.md, ISSUE_TEMPLATE, PULL_REQUEST_TEMPLATE). |
| **Version** | 1.2.40 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Dependabot » (.github/dependabot.yml, mises à jour pip et github-actions mensuelles). |
| **Version** | 1.2.41 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Editorconfig » (.editorconfig, style commun). |
| **Version** | 1.2.42 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « Coverage » et « Editorconfig » (.coveragerc, run_tests_with_coverage.bat, requirements-dev.txt, .editorconfig). |
| **Version** | 1.2.43 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « Packaging » et « Coverage » (addon-packaging/README, PyInstaller, Docker ; .coveragerc, run_tests_with_coverage.bat, requirements-dev.txt). |
| **Version** | 1.2.44 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrées « docs (index) » et « Coverage » (docs/README, .coveragerc, run_tests_with_coverage.bat, requirements-dev.txt). |
| **Version** | 1.2.45 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « i18n » (addon-i18n, locales fr/en, LOCALE, get_message, Launcher [16]). |
| **Version** | 1.2.46 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « Guide » (docs/guide.md, phases, flux paiement, scripts, add-ons, dépannage). |
| **Version** | 1.2.47 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « docs (index) » (docs/README, index documentation). |
| **Version** | 1.2.48 (VERSION, CHANGELOG.md) — plan_suite section 6 Référence rapide : entrée « .gitignore » ; vérification 70 tests OK. |
| **addon-dashboard** (suite) | En-têtes CORS sur les routes API ; OPTIONS preflight ; README (CORS, section Tests). Test test_dashboard_options_api_status_returns_cors. Suite **70 tests**. |
| **Version** | 1.2.32 (VERSION, CHANGELOG.md) — addon-dashboard CORS (en-têtes, OPTIONS), README/manifest/addons/README, 70 tests. |
| **addon-dashboard** (suite) | GET `/api/health` (health check, comme addon-api). README et guide : entrée API. Test test_dashboard_api_health_returns_ok. Suite **70 tests**. |
| **addon-api** | README addon-api (API /health, /status, rate limiting, CORS, run_api_server, stop_api_server). addons/README : lien addon-api/README.md. docs/guide.md : Add-on API (rate limiting, CORS, lien addon-api/README). |
| **addon-monitoring** | README addon-monitoring (données, hooks, activation, consommateurs). addons/README : lien addon-monitoring/README.md. docs/guide.md : liens addon-monitoring/README (Dashboard, Dépannage). |
| **Issues** | **.github/ISSUE_TEMPLATE/** : modèles Bug (bug_report.md), Évolution (feature_request.md) ; config.yml (blank_issues_enabled). CONTRIBUTING et README Structure : mention des modèles d'issues. |
| **CI / Config** | Workflow **config-check.yml** : `python scripts/cli.py verify-env --site-configs` et lint de chaque `site_configs/*.json` sur push/PR. CONTRIBUTING : étape Config (verify-env, lint), mention des deux workflows CI. Référence rapide plan_suite : CI (tests + config-check), Scripts (cli.py). |
| **PR / Validation config** | **PULL_REQUEST_TEMPLATE** : case « vérification config » si modification data/site_configs. **docs/schemas/README** : validation en CLI (check-jsonschema). **guide.md** : tableau Scripts (ligne cli.py), sous-section « Validation des configs en local ». **site_configs/README** : paragraphe validation (verify-env, lint, schéma, lien guide). |
| **Dépannage / Scripts CI (section 50)** | **guide.md** Dépannage : entrées « Timeout pendant le checkout », « Élément introuvable / phase bloquée » (timeouts, sélecteurs, skip_if_not_found, validate --live). **scripts/README** : section CI (config-check, verify-env, lint, lien workflow et CONTRIBUTING). |
| **README / tests (section 52)** | **README racine** : section Tests et Structure (workflow config-check, liens tests.yml et config-check.yml) ; Scripts utiles (ligne CLI unifié : backup, diff, merge, lint, validate, verify-env). **tests/README** : CI (mention config-check, lien scripts/README section CI). |
| **data / profiles (section 54)** | **data/README** : paragraphe « Vérification » (verify-env après modification data/site_configs/profiles, lien CONTRIBUTING et scripts/README). **profiles/README** : ligne « Vérification » (verify-env pour profils, lien scripts/README et guide). |
| **docs index / src / ROADMAP (sections 55–56)** | **docs/README** : ligne guide (Validation des configs en local, dépannage), entrée « Validation des configs » (guide, scripts, CONTRIBUTING, site_configs, data, profiles), schemas (check-jsonschema). **src/README** : Voir aussi (guide Validation des configs, scripts CLI unifié). **ROADMAP** : section 56, récapitulatif Phase 2 (CLI, CI, où trouver la doc). |
| **Liens ROADMAP (section 58)** | **README racine** : Voir aussi (lien ROADMAP plan robustesse, récap CLI/CI/doc). **CONTRIBUTING** : Documentation — Plan et livrables (lien ROADMAP). **docs/README** : Voir aussi (lien ROADMAP Phase 1 et 2). **guide.md** : Voir aussi (lien ROADMAP). |
| **plan_suite 59 + guide + récap (section 59)** | **plan_suite** : évolution « Liens ROADMAP (section 58) ». **guide.md** : Voir aussi (lien ROADMAP). **ROADMAP** : récap titre « sections 44–58 », liste « Où trouver la doc » (+ ce fichier). |
| **plan_suite 60 + Structure README (section 60)** | **plan_suite** : évolution « plan_suite 59 + guide + récap (section 59) ». **README racine** : Structure du projet — ligne `ROADMAPplansiterecorder robustesse.md` (Plan site recorder Phase 1 et 2, récap Phase 2). |
| **plan_suite 61 + récap Phase 2 (section 61)** | **plan_suite** : évolution « plan_suite 60 + Structure README (section 60) ». **ROADMAP** : récap titre « sections 44–60 », note « Phase 2 livrée jusqu’à la section 60 ; sections 62–120 optionnelles ». |
| **Clôture Phase 2 (section 62)** | **ROADMAP** : section 62 (clôture Phase 2), plan_suite évolution 61, suivi clos jusqu’à 61 ; sections 63–120 optionnelles. |
| **Suivi changelog (section 63)** | **ROADMAP** : section 63 (suivi changelog), plan_suite évolution « Clôture Phase 2 (section 62) » ; changelog Phase 2 à jour jusqu’à 62. |
| **Badge config-check (section 66)** | **README racine** : badge « Config check » (workflow config-check.yml) à côté du badge Tests ; thème optionnel « CI avancée » (idées 65–120). |
| **FAQ dépannage (section 67)** | **guide.md** : sous-section « FAQ (dépannage) » (verify-env, checkout bloqué, doc scripts/CLI) ; thème documentation (idées 65–120). |
| **Wrapper backup + verify (section 68)** | **scripts/backup_and_verify.py** : one-shot backup puis verify-env --site-configs (options --data, --profiles, --out) ; **scripts/README** : table + exemple ; thème scripts (idées 65–120). |
| **Récap 66–68 (section 69)** | **ROADMAP** : section 69, ligne « Thèmes optionnels livrés (66–68) » (badge, FAQ, backup_and_verify). |
| **Glossaire (section 71)** | **guide.md** : section Glossaire (site_config, selector, phase, verify-env, lint, CLI unifié, config-check, speed_profile) ; Sommaire ; thème documentation (idées 65–120). |
| **plan_suite 71 (section 72)** | **ROADMAP** : section 72 ; changelog plan_suite à jour jusqu'à la section 71 (glossaire). |
| **plan_suite 72 (section 73)** | **ROADMAP** : section 73 ; changelog à jour jusqu'à la section 72. |
| **plan_suite 73 (section 74)** | **ROADMAP** : section 74 ; changelog à jour jusqu'à la section 73. |
| **plan_suite 74 (section 75)** | **ROADMAP** : section 75 ; changelog à jour jusqu'à la section 74. |
| **plan_suite 75 (section 76)** | **ROADMAP** : section 76 ; changelog à jour jusqu'à la section 75. |
| **plan_suite 76 (section 77)** | **ROADMAP** : section 77 ; changelog à jour jusqu'à la section 76. |
| **plan_suite 77 (section 78)** | **ROADMAP** : section 78 ; changelog à jour jusqu'à la section 77. |
| **plan_suite 78 (section 79)** | **ROADMAP** : section 79 ; changelog à jour jusqu'à la section 78. |
| **plan_suite 79 (section 80)** | **ROADMAP** : section 80 ; changelog à jour jusqu'à la section 79. |
| **plan_suite 80 (section 81)** | **ROADMAP** : section 81 (pas de suivi) ; changelog à jour jusqu'à la section 80. |
| **plan_suite 81 (section 82)** | **ROADMAP** : section 82 (pas de suivi) ; changelog à jour jusqu'à la section 81. |
| **plan_suite 82 (section 83)** | **ROADMAP** : section 83 (pas de suivi) ; changelog à jour jusqu'à la section 82. |
| **plan_suite 83 (section 84)** | **ROADMAP** : section 84 (pas de suivi) ; changelog à jour jusqu'à la section 83. |
| **plan_suite 84 (section 85)** | **ROADMAP** : section 85 (pas de suivi) ; changelog à jour jusqu'à la section 84. |
| **plan_suite 85 (section 86)** | **ROADMAP** : section 86 (pas de suivi) ; changelog à jour jusqu'à la section 85. |
| **plan_suite 86 (section 87)** | **ROADMAP** : section 87 (pas de suivi) ; changelog à jour jusqu'à la section 86. |
| **plan_suite 87 (section 88)** | **ROADMAP** : section 88 (pas de suivi) ; changelog à jour jusqu'à la section 87. |
| **plan_suite 88 (section 89)** | **ROADMAP** : section 89 (pas de suivi) ; changelog à jour jusqu'à la section 88. |
| **plan_suite 89 (section 90)** | **ROADMAP** : section 90 (pas de suivi) ; changelog à jour jusqu'à la section 89. |
| **plan_suite 90 (section 91)** | **ROADMAP** : section 91 (pas de suivi) ; changelog à jour jusqu'à la section 90. |
| **plan_suite 91 (section 92)** | **ROADMAP** : section 92 (pas de suivi) ; changelog à jour jusqu'à la section 91. |
| **plan_suite 92 (section 93)** | **ROADMAP** : section 93 (pas de suivi) ; changelog à jour jusqu'à la section 92. |
| **plan_suite 93 (section 94)** | **ROADMAP** : section 94 (pas de suivi) ; changelog à jour jusqu'à la section 93. |