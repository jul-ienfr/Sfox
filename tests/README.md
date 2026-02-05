# Tests

Tests unitaires du projet. À lancer **depuis la racine du projet**. Suite : **70 tests** (addons, migration, i18n, captcha).

## Lancer les tests

```bash
# Depuis la racine du projet
python -m unittest discover -s tests -p test_*.py
```

Avec mode verbeux : ajouter `-v`.

Ou via le Launcher : **[15] Lancer les tests**. Sous Windows : double-cliquer sur **run_tests.bat** (tests seuls) ou **run_tests_with_coverage.bat** (tests + rapport de couverture) à la racine du projet. **Couverture** : `pip install -r requirements-dev.txt` (ou `pip install coverage`), puis `coverage run -m unittest discover -s tests -p test_*.py` et `coverage report -m`. Le fichier `.coveragerc` à la racine limite le rapport à `src/`, `addons/` et `scripts/`. **CI** : les tests (avec rapport de couverture) sont exécutés automatiquement sur GitHub Actions à chaque push et pull request (voir `.github/workflows/tests.yml`) avec Python 3.10, 3.11, 3.12 et 3.13. Un second workflow **config-check** (`.github/workflows/config-check.yml`) exécute `python scripts/cli.py verify-env --site-configs` et le lint des `site_configs/*.json` ; voir [scripts/README.md](../scripts/README.md) section CI.

## Fichiers de test

| Fichier | Contenu |
|---------|---------|
| `test_addons.py` | Add-ons : diff, lint, validate_selectors, **dashboard** (api/health, api/status, api/export/csv, api/export/json, index HTML, 404, OPTIONS CORS, query params filter status/export csv/export json, stop_dashboard_server), **api** (/health, /status, 404), **addon-monitoring** (register, hooks ; _before_run avec fichier temporaire), **addon-audit** (register, hooks, _append avec fichier temporaire), **addon-notifications** (register, hooks, _load_config sans fichier), **addon-proxy** (register, get_next_proxy, _load_proxies sans fichier), **addon-queue** (push, pop_next, register ; push/pop avec fichier temporaire), **addon-packaging** (register), **addon-telemetry** (register, _load_config sans fichier), **addon-video** (register, _load_config, _on_config_loaded sans fichier), **addon-scheduler** (register, _load_schedule sans fichier), i18n (get_message fr/en), captcha (get_solver, _get_sitekey_and_action). |
| `test_migration.py` | **auto_to_site_config** : validation (validate_site_config, config minimale, config existante, champs requis), migration (migrate_site_config_to_defaults, clés manquantes, pas d’écrasement). |

## Prérequis

- Les fichiers `site_configs/kofi.json` et `site_configs/norev.json` doivent exister pour certains tests addons (diff, lint, validate_selectors).

## Voir aussi

- [docs/README.md](../docs/README.md) — Index de la documentation (guide, plan_suite)
- [docs/guide.md](../docs/guide.md) — Section Dépannage (tests échouent)
- [src/README.md](../src/README.md) — Modules testés (auto_to_site_config pour test_migration ; addons pour test_addons)
- [scripts/README.md](../scripts/README.md) — Launcher [15] pour lancer les tests
- [site_configs/README.md](../site_configs/README.md) — Configs par site (kofi.json, norev.json requis pour certains tests)
- [README racine](../README.md) — Section Tests, Structure du projet
- [docs/plan_suite.md](../docs/plan_suite.md) — Backlog P2 Tests, évolutions récentes ; section 6 Référence rapide (hooks, prérequis Python, publication)
