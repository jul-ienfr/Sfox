# Tests

Tests unitaires du projet. À lancer **depuis la racine du projet**.

## Lancer les tests

```bash
# Depuis la racine du projet
python -m unittest discover -s tests -p test_*.py
```

Avec mode verbeux : ajouter `-v`.

Ou via le Launcher : **[15] Lancer les tests**.

## Fichiers de test

| Fichier | Contenu |
|---------|---------|
| `test_addons.py` | Add-ons : diff, lint, validate_selectors, **dashboard** (api/status, api/export/csv, api/export/json, index HTML, 404), **api** (/health, /status, 404), **addon-monitoring** (register, hooks ; _before_run avec fichier temporaire), **addon-audit** (register, hooks, _append avec fichier temporaire), **addon-queue** (push, pop_next, register ; push/pop avec fichier temporaire), **addon-scheduler** (register, _load_schedule sans fichier), i18n (get_message fr/en), captcha (get_solver, _get_sitekey_and_action). |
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
- [docs/plan_suite.md](../docs/plan_suite.md) — Backlog P2 Tests, évolutions récentes
