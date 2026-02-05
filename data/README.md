# Données et configuration

Ce dossier contient les fichiers de configuration du projet et des add-ons.

## Fichiers principaux

- `settings.json` : paramètres globaux (launcher, timeouts, etc.)
- `engine_defaults.json`, `identity_defaults.json` : valeurs par défaut moteur / identité
- `countries.json`, `platform_templates.json` : références
- `urls.txt`, `last_run.json` : derniers run / URLs
- `test_cards.json`, `cards.txt` : cartes de test

## Add-ons : fichiers d’exemple

Copier le fichier `.example` vers le nom sans `.example` pour activer la config.

| Fichier exemple | Add-on | Usage |
|-----------------|--------|--------|
| `addon_queue.json.example` | addon-queue | File d’URLs, Launcher [12] |
| `addon_notifications_config.json.example` | addon-notifications | Webhooks, Discord |
| `addon_proxy_list.json.example` | addon-proxy | Liste de proxies en rotation |
| `schedule.json.example` | addon-scheduler | Heure de démarrage globale (UTC) |
| `addon_captcha_config.json.example` | addon-captcha | Clé API ; `captcha_provider`: `2captcha`, `anticaptcha` ou `capmonster` ; `recaptcha_version`: `v2`/`v3`/`auto` ; `anticaptcha_min_score` / `capmonster_min_score` (v3) |
| `addon_telemetry_config.json.example` | addon-telemetry | Télémétrie anonyme opt-in (endpoint_url) |
| `addon_video_config.json.example` | addon-video | Enregistrement vidéo de session (dir) |

Fichiers créés automatiquement à l’usage : `addon_monitoring_metrics.json`, `addon_audit.json`.

**Dashboard (addon-dashboard)** : les métriques (`addon_monitoring_metrics.json`) sont affichées sur http://127.0.0.1:8766/ (Launcher [11]). Export CSV : http://127.0.0.1:8766/api/export/csv lorsque le dashboard est lancé.

**Vérification** : après modification de `data/`, `site_configs/` ou `profiles/`, exécuter `python scripts/cli.py verify-env --site-configs` (depuis la racine) pour vérifier l'intégrité des fichiers. Voir [CONTRIBUTING.md](../CONTRIBUTING.md) et [scripts/README.md](../scripts/README.md).

---

## Voir aussi

- [docs/README.md](../docs/README.md) : index de la documentation (guide, plan_suite)
- [docs/guide.md](../docs/guide.md) : configuration JSON, add-ons (API, CAPTCHA), scripts, dépannage
- [src/README.md](../src/README.md) : modules principaux (config_loader, addons_loader, etc.)
- [addons/README.md](../addons/README.md) : liste des add-ons et fichiers de config associés
- [tests/README.md](../tests/README.md) : lancer les tests (Launcher [15])
- [docs/plan_suite.md](../docs/plan_suite.md) : plan de livraison, évolutions récentes (changelog)
