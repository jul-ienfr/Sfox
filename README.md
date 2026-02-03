# Camoufox Optimizer

Bot de checkout automatisé (Camoufox/Playwright) avec profils, configs par site, add-ons (monitoring, CAPTCHA, notifications, etc.).

**Version** : 1.0.0 (fichier `VERSION` ; détails dans [CHANGELOG.md](CHANGELOG.md)).

## Démarrage rapide

1. **Lancer** : exécuter `Launcher.bat` à la racine du projet.
2. **Créer un profil** : option [1] – identité, carte de test, fingerprint.
3. **Config site** : un fichier dans `site_configs/` doit correspondre au domaine (ex. `norev.json`). Sinon utiliser [4] Site Recorder pour enregistrer un parcours.
4. **Checkout** : option [3] – choisir le profil, saisir l’URL du produit.

Voir **Démarrage rapide**, **Scripts** et **Dépannage** dans [docs/guide.md](docs/guide.md).

## Documentation

| Document | Contenu |
|----------|---------|
| [docs/guide.md](docs/guide.md) | Configuration JSON, phases, flux paiement, add-ons, scripts, dépannage |
| [src/README.md](src/README.md) | Modules principaux (checkout_runner, injection_engine, addons_loader, etc.) |
| [addons/README.md](addons/README.md) | Liste des add-ons, hooks, scripts CLI |
| [data/README.md](data/README.md) | Fichiers de config (add-ons, settings, exemples) |
| [docs/README.md](docs/README.md) | Index de la documentation (guide, plan_suite, optimisations, etc.) |
| [docs/plan_suite.md](docs/plan_suite.md) | Plan de livraison, backlog, **évolutions récentes** (changelog) |
| [site_configs/README.md](site_configs/README.md) | Configurations par site (création, migration, validation) |
| [scripts/README.md](scripts/README.md) | Liste des scripts CLI et touches Launcher |
| [tests/README.md](tests/README.md) | Comment lancer les tests, contenu de test_addons et test_migration |
| [profiles/README.md](profiles/README.md) | Profils (Launcher [1], structure metadata, profile_manager) |
| [CHANGELOG.md](CHANGELOG.md) | Historique des évolutions et corrections |

## Structure du projet

| Dossier / fichier | Rôle |
|-------------------|------|
| `src/` | Code principal (checkout_runner, injection_engine, site_recorder, addons_loader, etc.) ; voir [src/README.md](src/README.md) |
| `addons/` | Add-ons (captcha, dashboard, api, i18n, queue, etc.) ; voir [addons/README.md](addons/README.md) |
| `site_configs/` | Configurations JSON par domaine (sélecteurs, phases, paiement) ; voir [site_configs/README.md](site_configs/README.md) |
| `data/` | Configs add-ons, settings, identités, fingerprints ; voir [data/README.md](data/README.md) |
| `scripts/` | Scripts CLI (dashboard, API, validation, migration, etc.) ; voir [scripts/README.md](scripts/README.md) |
| `docs/` | Documentation (guide, plan_suite, optimisations) ; voir [docs/README.md](docs/README.md) |
| `tests/` | Tests unitaires (`test_addons.py`, `test_migration.py`) ; voir [tests/README.md](tests/README.md) |
| `profiles/` | Profils créés via Launcher [1] (identité, carte, fingerprint) ; voir [profiles/README.md](profiles/README.md) |
| `Launcher.bat` | Point d’entrée principal (menu interactif) |

## Prérequis

- Python 3.10+
- Camoufox / Playwright (`pip install camoufox playwright` puis `playwright install`)
- Launcher [6] pour installer ou réparer les dépendances
- **Locale** : variable d'environnement `LOCALE=fr` (défaut) ou `LOCALE=en` pour l'interface en anglais (addon-i18n)

## Tests

Depuis la racine : `python -m unittest discover -s tests -p test_*.py` (ajoutez `-v` pour le mode verbeux). Ou Launcher [15]. Suite : **50 tests** (addons, migration, i18n, captcha).

## Scripts utiles

- **Dashboard** : `python scripts/run_dashboard.py` → http://127.0.0.1:8766/
- **API** : `python scripts/run_api.py` → http://127.0.0.1:8765/
- **Validation sélecteurs (live)** : `python scripts/validate_selectors.py site_configs/norev.json --live`
- **Migration configs** : `python -B src/auto_to_site_config.py --migrate` (ou `--dry-run`)
- **Menu en locale** : `python scripts/print_launcher_menu.py` (variable `LOCALE=en` pour l’anglais)

## Packaging

- **Docker** : `docker build -t camoufox-optimizer .` (voir [Dockerfile](Dockerfile), [requirements.txt](requirements.txt))
- **PyInstaller** : `python addons/addon-packaging/build_pyinstaller.py` (voir [addons/addon-packaging/README.md](addons/addon-packaging/README.md))

## Publication (tag)

Pour publier une version (ex. v1.0.0) : vérifier que les tests passent, mettre à jour `VERSION` et [CHANGELOG.md](CHANGELOG.md) si besoin, puis :

```bash
git tag v1.0.0
git push origin v1.0.0
```

## Voir aussi

- [src/README.md](src/README.md) — Modules principaux (checkout_runner, injection_engine, addons_loader, etc.)
- [docs/README.md](docs/README.md) — Index de la documentation (guide, plan_suite, optimisations)
- [addons/README.md](addons/README.md) — Liste des add-ons et configuration
- [data/README.md](data/README.md) — Fichiers de config (add-ons, settings)
- [docs/guide.md](docs/guide.md) — Guide complet (config JSON, scripts, add-ons, dépannage)
- [docs/plan_suite.md](docs/plan_suite.md) — Plan de livraison et évolutions récentes
- [scripts/README.md](scripts/README.md) — Scripts CLI et touches Launcher
- [site_configs/README.md](site_configs/README.md) — Configurations par site
- [tests/README.md](tests/README.md) — Lancer les tests (Launcher [15])
- [profiles/README.md](profiles/README.md) — Profils (Launcher [1], structure)
