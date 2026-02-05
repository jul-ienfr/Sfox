# Scripts

Scripts CLI du projet. À lancer depuis la **racine du projet** (ex. `python scripts/run_dashboard.py`).

## Liste des scripts

| Script | Description | Launcher |
|--------|-------------|----------|
| `run_dashboard.py` | Dashboard web (http://127.0.0.1:8766/) | [11] |
| `run_api.py` | API REST (http://127.0.0.1:8765/), endpoints /health, /status | [14] |
| `run_config_tools.py` | Menu interactif diff / lint / validate des configs site | [10] |
| `run_migrate_configs.py` | Migrer site_configs vers les paramètres par défaut | [13] |
| `run_checkout_from_queue.py` | Checkout depuis la file (addon-queue) | [12] |
| `verify_environment.py` | Vérif. environnement (data/, site_configs, profils, deps) ; `--site-configs` pour valider chaque config | [17] |
| `validate_selectors.py <config> [--live [URL]]` | Valider les sélecteurs d’une config ; `--live` = test navigateur | — |
| `diff_config.py` | Diff entre deux configs site (usage via [10] ou en CLI) | — |
| `merge_config.py` | Fusion base + override (addon-diff) ; `--out result.json` optionnel | — |
| `lint_config.py` | Lint d’une config site (usage via [10] ou en CLI) | — |
| `backup_configs.py` | Sauvegarde site_configs/ (et optionnellement data/, profiles/) vers backups/ | — |
| `backup_and_verify.py` | One-shot : backup puis `verify-env --site-configs` (options : `--data`, `--profiles`, `--out DEST`) | — |
| `cli.py` | **CLI unifié** : `backup`, `diff`, `merge`, `lint`, `validate`, `verify-env`, `export`, `record`, `generate`, `checkout` (point d'entrée unique) | — |
| `export_site_config.py` | Export site_config JSON <-> YAML (plan §55) ; `--format yaml|json`, `--out FICHIER` | — |
| `print_launcher_menu.py` | Afficher le menu Launcher dans la locale (env LOCALE) | [16] |
| *Tests* | `python -m unittest discover -s tests -p test_*.py` (suite 70 tests) ; ou `run_tests.bat` / `run_tests_with_coverage.bat` (Windows) | [15] |

## Exemples

```bash
# Depuis la racine du projet
python scripts/run_dashboard.py
python scripts/run_api.py
python scripts/validate_selectors.py site_configs/norev.json --live
python scripts/run_migrate_configs.py
python scripts/verify_environment.py --site-configs
python scripts/backup_configs.py --data
python scripts/cli.py backup --data
python scripts/cli.py verify-env --site-configs
python scripts/backup_and_verify.py --data
python scripts/cli.py lint site_configs/norev.json
python scripts/cli.py diff site_configs/a.json site_configs/b.json --json
python scripts/cli.py export site_configs/norev.json --format yaml --out norev.yaml
python -B src/auto_to_site_config.py --migrate --dry-run
python -m unittest discover -s tests -p test_*.py -v
```

## CI

La CI (GitHub Actions) exécute en plus des tests le **config-check** : `python scripts/cli.py verify-env --site-configs` et lint de chaque `site_configs/*.json`. Workflow : [.github/workflows/config-check.yml](../.github/workflows/config-check.yml). Voir [CONTRIBUTING.md](../CONTRIBUTING.md).

## Voir aussi

- [docs/README.md](../docs/README.md) — Index de la documentation (guide, plan_suite)
- [docs/guide.md](../docs/guide.md) — Section **Scripts**, add-ons, dépannage
- [src/README.md](../src/README.md) — Modules appelés par les scripts (checkout_runner, auto_to_site_config, etc.)
- [tests/README.md](../tests/README.md) — Lancer les tests (Launcher [15])
- [addons/README.md](../addons/README.md) — Add-ons (dashboard, api, queue, etc.)
- [site_configs/README.md](../site_configs/README.md) — Configurations par site
