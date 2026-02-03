# Add-ons

Les fonctionnalités optionnelles du checkout sont fournies sous forme d'add-ons.

## Add-ons disponibles

| Add-on | Description |
|--------|-------------|
| addon-captcha | reCAPTCHA v2/v3 via 2Captcha, Anti-Captcha ou CapMonster Cloud (captcha_provider: 2captcha | anticaptcha | capmonster) |
| addon-monitoring | Métriques et surveillance dispo produit ; voir [addon-monitoring/README.md](addon-monitoring/README.md) |
| addon-notifications | Webhooks, Discord, alertes succès/échec |
| addon-scheduler | Planification globale (data/schedule.json) |
| addon-queue | File d'URLs (data/addon_queue.json) |
| addon-test-selectors | Validation config vs site (validate_config ; mode live : `--live [URL]` dans scripts/validate_selectors.py) |
| addon-diff | Diff et merge entre deux site_config (diff_config, merge_config) ; voir [addon-diff/README.md](addon-diff/README.md) |
| addon-lint | Lint config, code mort, doublons (lint_config) |
| addon-api | API REST GET /health, GET /status ; rate limiting (60 req/min par client, 429 si dépassement) ; CORS ; run_api_server / stop_api_server ; voir [addon-api/README.md](addon-api/README.md) |
| addon-dashboard | Page web (résumé, graphique 7 jours, historique) + filtres profil/statut/période (7 ou 30 j)/site-URL + pré-filtres par URL (?profile=…&status=…&period=7|30&url=…) + Rafraîchir + auto 30 s + i18n (?locale=en) + /api/health + /api/status + /api/export/csv + /api/export/json + CORS (OPTIONS preflight) ; voir [addon-dashboard/README.md](addon-dashboard/README.md) |
| addon-proxy | Rotation proxy (data/addon_proxy_list.json) |
| addon-video | Enregistrement vidéo Playwright (data/addon_video_config.json, _record_video_dir) |
| addon-audit | Audit trail (data/addon_audit.json) |
| addon-telemetry | Télémétrie anonyme opt-in (data/addon_telemetry_config.json, endpoint_url) |
| addon-i18n | Messages fr/en (locales/fr.json, en.json) ; get_message(key, locale) ; addons_loader.get_i18n_message ; utilisé dans checkout_runner, profile_manager [1], core (tableau profils), print_launcher_menu.py, site_recorder (génération config) [4], install_dependencies [6], migrate_fingerprints [8], session_to_auto, auto_to_playwright, auto_to_site_config [9], run_config_tools [10], run_dashboard [11], run_checkout_from_queue [12], run_migrate_configs [13], run_api [14] ; variable d’environnement **LOCALE** = fr (défaut) ou en |
| addon-packaging | Scripts PyInstaller (build_pyinstaller.py) + Dockerfile, requirements.txt, .dockerignore |

## Activation

Éditer `addons/addons.json` et ajouter le nom du dossier de l'add-on dans `addons_enabled` :

```json
{
  "addons_enabled": ["addon-monitoring", "addon-notifications"]
}
```

## Structure d'un add-on

- `addons/<nom>/manifest.json` : nom, version, `min_core_version`
- `addons/<nom>/__init__.py` : doit exposer une fonction `register(register_hook)` qui enregistre les callbacks sur les hooks souhaités

## Hooks fournis par le core

- `before_run` : avant le démarrage d'un run checkout
- `after_run` : après la fin d'un run
- `before_phase` : avant l'exécution d'une phase
- `after_phase` : après une phase
- `on_step_failure` : quand une étape échoue
- `on_checkout_success` : commande validée
- `on_checkout_failure` : échec du checkout
- `config_loaded` : config site chargée

Voir `docs/guide.md` section Add-ons pour plus de détails.

## Scripts CLI (depuis la racine du projet)

- **Diff de configs** : `python scripts/diff_config.py site_configs/norev.json site_configs/norev_new.json` ou `--json` pour sortie JSON.
- **Merge de configs** : `python scripts/merge_config.py site_configs/base.json site_configs/override.json` ou `--out result.json` pour écrire dans un fichier.
- **Lint d’une config** : `python scripts/lint_config.py site_configs/norev.json`
- **Validation des sélecteurs** : `python scripts/validate_selectors.py site_configs/norev.json` ou `--json` ; mode live (navigateur) : `--live [URL]` ou `--live` (utilise le premier domaine de la config), option `--no-headless` pour afficher le navigateur

## File d’URLs (addon-queue)

Fichiers exemple dans `data/` : voir `data/README.md`. Exemples : `addon_queue.json.example`, `addon_notifications_config.json.example`, `addon_proxy_list.json.example`, `schedule.json.example`. Launcher **[14] API** : `scripts/run_api.py` (port 8765).

Format de `data/addon_queue.json` : `{ "items": [ { "profile": "MonProfil", "urls": ["https://..."] } ] }`. Le Launcher **[12] Checkout depuis la file** consomme le premier élément et lance le checkout. Les résultats sont enregistrés dans `results` par l’add-on.

---

## Voir aussi

- [docs/README.md](../docs/README.md) : index de la documentation (guide, plan_suite, optimisations)
- [docs/guide.md](../docs/guide.md) : sections **Add-on API (REST)** et **Add-on CAPTCHA**, scripts, dépannage
- [src/README.md](../src/README.md) : modules principaux (addons_loader, checkout_runner, etc.)
- [docs/plan_suite.md](../docs/plan_suite.md) : plan de livraison, **évolutions récentes** (changelog), section 6 Référence rapide (hooks, prérequis Python, publication)
- [data/README.md](../data/README.md) : fichiers de config des add-ons
- [tests/README.md](../tests/README.md) : lancer les tests (addons couverts : diff, lint, validate_selectors, dashboard, api, i18n, captcha)
