# Plan de suite – Camoufox Optimizer

**Version** : 1.0 (finalisé)  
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
| addon-queue | data/addon_queue.json ; push/pop, Launcher [12] |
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
| P2 | Tests | Tests unitaires ou d'intégration. **Fait** : tests/test_migration.py, tests/test_addons.py (diff, lint, validate_selectors, dashboard, api, addon-monitoring, addon-audit, addon-queue, addon-scheduler, i18n, captcha). |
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

---

## 7. État final

Le plan est **finalisé**. Tous les livrables prévus (Phase 1, add-ons, Launcher, scripts, fichiers exemple) sont **implémentés**. La section 5 constitue un **backlog optionnel**. Les évolutions post-plan sont listées en section 8.

---

## 8. Évolutions récentes

Liste des améliorations ajoutées après la livraison du plan initial.

| Domaine | Évolution |
|---------|-----------|
| **addon-captcha** | Support Anti-Captcha (reCAPTCHA v2/v3) ; support CapMonster Cloud (reCAPTCHA v2/v3) ; paramètres `anticaptcha_min_score`, `capmonster_min_score`. |
| **addon-dashboard** | Filtres par profil et par statut ; bouton Rafraîchir ; rafraîchissement automatique (30 s) ; i18n fr/en (`?locale=en`) ; export CSV `/api/export/csv` et JSON `/api/export/json` ; indicateur « Dernière mise à jour » (heure du dernier chargement des données). |
| **Tests** | Suite de tests addon-dashboard (api/status, api/export/csv, api/export/json, index HTML, 404) ; addon-api (/health, /status, 404) ; addon-monitoring (register, hooks, _before_run avec fichier temporaire) ; addon-audit (register, hooks, _append avec fichier temporaire) ; addon-queue (push, pop_next, register, push/pop avec fichier temporaire) ; addon-scheduler (register, _load_schedule sans fichier). |
| **Documentation** | Add-on API, Add-on Dashboard et Add-on CAPTCHA dans guide.md ; Sommaire et section Voir aussi dans guide.md ; README **docs/**, **src/**, **site_configs/**, **scripts/**, **tests/** et **profiles/** ; section Voir aussi dans README racine ; addons/README, data/README, guide.md, site_configs/README ; Structure du projet et évolutions récentes (changelog) dans README ; Dépannage, Launcher [16], CHANGELOG.md, VERSION, Publication (tag). |
| **addon-dashboard** (suite) | Indicateur « Total : N run(s) » ; aria-label (accessibilité) pour bouton et filtres ; filtre par période (7 / 30 derniers jours) ; filtre par site/URL ; paramètres d’URL pour pré-appliquer les filtres (?profile=…&status=…&period=7|30&url=…). |
| **Divers** | README racine ; .gitignore ; section Scripts et Dépannage dans guide.md. |
