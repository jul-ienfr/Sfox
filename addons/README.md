# Add-ons

Les fonctionnalit├®s optionnelles du checkout sont fournies sous forme d'add-ons.

## Add-ons disponibles

| Add-on | Description |
|--------|-------------|
| addon-captcha | reCAPTCHA v2/v3 via 2Captcha, Anti-Captcha ou CapMonster Cloud (captcha_provider: 2captcha | anticaptcha | capmonster) |
| addon-monitoring | M├®triques et surveillance dispo produit ; voir [addon-monitoring/README.md](addon-monitoring/README.md) |
| addon-notifications | Webhooks, Discord, alertes succ├¿s/├®chec |
| addon-scheduler | Planification globale (data/schedule.json) |
| addon-queue | File d'URLs (data/addon_queue.json) ; push/pop, Launcher [12] ; voir [addon-queue/README.md](addon-queue/README.md) |
| addon-test-selectors | Validation config vs site (validate_config ; mode live : `--live [URL]` dans scripts/validate_selectors.py) |
| addon-diff | Diff et merge entre deux site_config (diff_config, merge_config) ; voir [addon-diff/README.md](addon-diff/README.md) |
| addon-lint | Lint config, code mort, doublons (lint_config) |
| addon-api | API REST GET /health, GET /status ; rate limiting (60 req/min par client, 429 si d├®passement) ; CORS ; run_api_server / stop_api_server ; voir [addon-api/README.md](addon-api/README.md) |
| addon-dashboard | Page web (r├®sum├®, graphique 7 jours, historique) + filtres profil/statut/p├®riode (7 ou 30 j)/site-URL + pr├®-filtres par URL (?profile=ÔÇª&status=ÔÇª&period=7|30&url=ÔÇª) + Rafra├«chir + auto 30 s + i18n (?locale=en) + /api/health + /api/status + /api/export/csv + /api/export/json + CORS (OPTIONS preflight) ; voir [addon-dashboard/README.md](addon-dashboard/README.md) |
| addon-proxy | Rotation proxy (data/addon_proxy_list.json) |
| addon-video | Enregistrement vid├®o Playwright (data/addon_video_config.json, _record_video_dir) |
| addon-audit | Audit trail (data/addon_audit.json) |
| addon-telemetry | T├®l├®m├®trie anonyme opt-in (data/addon_telemetry_config.json, endpoint_url) |
| addon-i18n | Messages fr/en (locales/fr.json, en.json) ; get_message(key, locale) ; addons_loader.get_i18n_message ; utilis├® dans checkout_runner, profile_manager [1], core (tableau profils), print_launcher_menu.py, site_recorder (g├®n├®ration config) [4], install_dependencies [6], migrate_fingerprints [8], session_to_auto, auto_to_playwright, auto_to_site_config [9], run_config_tools [10], run_dashboard [11], run_checkout_from_queue [12], run_migrate_configs [13], run_api [14] ; variable dÔÇÖenvironnement **LOCALE** = fr (d├®faut) ou en |
| addon-packaging | Scripts PyInstaller (build_pyinstaller.py) + Dockerfile, requirements.txt, .dockerignore |
| addon-cookie-consent | Bannières cookies / consentement GDPR : step accept_cookies en phase 1 (détection dans auto_to_site_config, skip_if_not_found) ; voir [addon-cookie-consent/README.md](addon-cookie-consent/README.md) |
| addon-autocomplete | Champs autocomplete (section 38) : attente après fill pour dropdown navigateur (adresse, ville, email, etc.) ; voir [addon-autocomplete/README.md](addon-autocomplete/README.md) |
| addon-mobile | Mode mobile (section 39) : sélecteurs alternatifs (selector_mobile, selector_alt_mobile) lorsque le profil est mobile ; voir [addon-mobile/README.md](addon-mobile/README.md) |
| addon-promo-coupon | Codes promo / coupon (section 40) : step apply_promo_code, promo_code_input / promo_code_apply_button, identity.promo_code ; voir [addon-promo-coupon/README.md](addon-promo-coupon/README.md) |

## Activation

├ëditer `addons/addons.json` et ajouter le nom du dossier de l'add-on dans `addons_enabled` :

```json
{
  "addons_enabled": ["addon-monitoring", "addon-notifications"]
}
```

## Structure d'un add-on

- `addons/<nom>/manifest.json` : nom, version, `min_core_version`
- `addons/<nom>/__init__.py` : doit exposer une fonction `register(register_hook)` qui enregistre les callbacks sur les hooks souhait├®s

## Hooks fournis par le core

- `before_run` : avant le d├®marrage d'un run checkout
- `after_run` : apr├¿s la fin d'un run
- `before_phase` : avant l'ex├®cution d'une phase
- `after_phase` : apr├¿s une phase
- `on_step_failure` : quand une ├®tape ├®choue
- `on_checkout_success` : commande valid├®e
- `on_checkout_failure` : ├®chec du checkout
- `config_loaded` : config site charg├®e

Voir `docs/guide.md` section Add-ons pour plus de d├®tails.

## Scripts CLI (depuis la racine du projet)

**CLI unifié** : `python scripts/cli.py backup|diff|merge|lint|validate|verify-env` (point d'entrée unique ; ex. `cli.py verify-env --site-configs`, `cli.py lint site_configs/norev.json`). Voir [scripts/README.md](../scripts/README.md).

- **Diff de configs** : `python scripts/diff_config.py site_configs/norev.json site_configs/norev_new.json` ou `--json` pour sortie JSON (ou `cli.py diff ...`).
- **Merge de configs** : `python scripts/merge_config.py site_configs/base.json site_configs/override.json` ou `--out result.json` (ou `cli.py merge ...`).
- **Lint d'une config** : `python scripts/lint_config.py site_configs/norev.json` (ou `cli.py lint ...`).
- **Validation des sélecteurs** : `python scripts/validate_selectors.py site_configs/norev.json` ou `--json` ; mode live (navigateur) : `--live [URL]` ou `--live` (utilise le premier domaine de la config), option `--no-headless` pour afficher le navigateur (ou `cli.py validate ...`).

## File dÔÇÖURLs (addon-queue)

Fichiers exemple dans `data/` : voir `data/README.md`. Exemples : `addon_queue.json.example`, `addon_notifications_config.json.example`, `addon_proxy_list.json.example`, `schedule.json.example`. Launcher **[14] API** : `scripts/run_api.py` (port 8765).

Format de `data/addon_queue.json` : `{ "items": [ { "profile": "MonProfil", "urls": ["https://..."] } ], "results": [] }`. Le Launcher **[12] Checkout depuis la file** consomme le premier ├®l├®ment et lance le checkout. Les r├®sultats sont enregistr├®s dans `results` Détails : [addon-queue/README.md](addon-queue/README.md).

---

## Voir aussi

- [docs/README.md](../docs/README.md) : index de la documentation (guide, plan_suite, optimisations)
- [docs/guide.md](../docs/guide.md) : sections **Add-on API (REST)** et **Add-on CAPTCHA**, scripts, d├®pannage
- [src/README.md](../src/README.md) : modules principaux (addons_loader, checkout_runner, etc.)
- [docs/plan_suite.md](../docs/plan_suite.md) : plan de livraison, **├®volutions r├®centes** (changelog), section 6 R├®f├®rence rapide (hooks, pr├®requis Python, publication)
- [data/README.md](../data/README.md) : fichiers de config des add-ons
- [tests/README.md](../tests/README.md) : lancer les tests (addons couverts : diff, lint, validate_selectors, dashboard, api, i18n, captcha)
