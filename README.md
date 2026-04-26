# Camoufox Optimizer

Bot de checkout automatisé (Camoufox/Playwright) avec profils, configs par site, add-ons (monitoring, CAPTCHA, notifications, etc.).

**Version** : 1.2.47 (fichier `VERSION` ; détails dans [CHANGELOG.md](CHANGELOG.md)).  
[![Tests](https://github.com/OWNER/REPO/actions/workflows/tests.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/tests.yml) [![Config check](https://github.com/OWNER/REPO/actions/workflows/config-check.yml/badge.svg)](https://github.com/OWNER/REPO/actions/workflows/config-check.yml) *(remplacer OWNER/REPO par votre dépôt GitHub)*

**Sommaire** : [Démarrage rapide](#démarrage-rapide) · [Documentation](#documentation) · [Structure](#structure-du-projet) · [Prérequis](#prérequis) · [Tests](#tests) · [Référence rapide](#référence-rapide) · [Scripts](#scripts-utiles) · [Packaging](#packaging) · [Publication](#publication-tag) · [Développement](#développement) · [Pour aller plus loin](#pour-aller-plus-loin) · [Voir aussi](#voir-aussi)

## Démarrage rapide

1. **Lancer** : exécuter `Launcher.bat` à la racine du projet.
2. **Créer un profil** : option [1] – identité, carte de test, fingerprint.
3. **Config site** : un fichier dans `site_configs/` doit correspondre au domaine (ex. `norev.json`). Sinon utiliser [4] Site Recorder pour enregistrer un parcours.
4. **Checkout** : option [3] – choisir le profil, saisir l’URL du produit.

Voir **Démarrage rapide**, **Scripts** et **Dépannage** dans [docs/guide.md](docs/guide.md).

## Documentation

| Document | Contenu |
|----------|---------|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Comment contribuer (installation, tests, couverture, style) |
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
| [SECURITY.md](SECURITY.md) | Politique de sécurité (signalement des vulnérabilités) |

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
| `requirements-dev.txt` | Dépendances optionnelles (couverture) ; `pip install -r requirements.txt -r requirements-dev.txt` |
| `.editorconfig` | Style commun (indent, charset, fin de ligne) pour contributeurs ; voir [editorconfig.org](https://editorconfig.org) |
| `CONTRIBUTING.md` | Comment contribuer (tests, couverture, style) ; voir section [Développement](#développement) |
| `SECURITY.md` | Politique de sécurité (signalement des vulnérabilités) |
| `run_tests.bat` | Lancer les tests (70 tests, mode verbeux) sous Windows |
| `run_tests_with_coverage.bat` | Lancer les tests avec rapport de couverture (Windows) ; utilise `.coveragerc` |
| `.github/workflows/` | CI GitHub Actions : tests ([tests.yml](.github/workflows/tests.yml)), vérification configs ([config-check.yml](.github/workflows/config-check.yml) ; voir [Tests](#tests)) |
| `.github/dependabot.yml` | Dependabot : mises à jour pip et github-actions (mensuel) |
| `.github/PULL_REQUEST_TEMPLATE.md` | Modèle de PR (description, checklist tests/doc/couverture) ; voir [CONTRIBUTING.md](CONTRIBUTING.md) |
| `.github/ISSUE_TEMPLATE/` | Modèles d'issues (Bug, Évolution) pour signaler un bug ou proposer une évolution |
| `ROADMAPplansiterecorder robustesse.md` | Plan site recorder robustesse (Phase 1 et 2 ; récap Phase 2 : CLI, CI, doc) ; voir [Voir aussi](#voir-aussi) |

## Prérequis

- Python 3.10+ (testé en CI : 3.10, 3.11, 3.12, 3.13)
- Camoufox / Playwright (`pip install camoufox playwright` puis `playwright install`)
- Launcher [6] pour installer ou réparer les dépendances
- **Locale** : variable d'environnement `LOCALE=fr` (défaut) ou `LOCALE=en` pour l'interface en anglais (addon-i18n)

### Browser Use (optionnel)

L'addon `addon-browser-use` ajoute le **self-healing de sélecteurs CSS** et l'**auto-exploration de sites** via un agent LLM. Il est inactif par défaut et nécessite des dépendances supplémentaires :

```bash
pip install browser-use langchain-anthropic   # avec Anthropic/Claude
# ou
pip install browser-use langchain-openai      # avec OpenAI
```

Puis configurer une clé API dans `data/addon_ai_assistant_config.json` (addon-ai-assistant).

Activation au lancement :
```bash
python scripts/run_checkout.py --browser-use
```
Ou dans le site config : `"browser_use_enabled": true`.

## Tests

Depuis la racine : `python -m unittest discover -s tests -p test_*.py` (ajoutez `-v` pour le mode verbeux). Ou Launcher [15]. Sous Windows : double-cliquer sur `run_tests.bat` ou `run_tests_with_coverage.bat` (tests + rapport de couverture). Suite : **70 tests** (addons, migration, i18n, captcha). **Couverture** : `pip install -r requirements-dev.txt` (ou `pip install coverage`) puis `coverage run -m unittest discover -s tests -p test_*.py` et `coverage report -m` (ou `run_tests_with_coverage.bat`). Le fichier `.coveragerc` limite le rapport à `src/`, `addons/` et `scripts/`. **CI** : les tests (avec rapport de couverture) sont exécutés automatiquement sur GitHub Actions à chaque push et pull request (branches `main` / `master`) ; voir `.github/workflows/tests.yml`. Un second workflow **config-check** (`.github/workflows/config-check.yml`) exécute `python scripts/cli.py verify-env --site-configs` et le lint des `site_configs/*.json`.

## Référence rapide

| Launcher | Service | URL / usage |
|----------|---------|-------------|
| [11] | Dashboard | http://127.0.0.1:8766/ |
| [14] | API | http://127.0.0.1:8765/ |
| [15] | Tests | 70 tests (addons, migration, i18n, captcha) |

Voir [docs/guide.md](docs/guide.md#tests) pour la référence complète (ports, Launcher).

## Scripts utiles

- **Dashboard** : `python scripts/run_dashboard.py` → http://127.0.0.1:8766/
- **API** : `python scripts/run_api.py` → http://127.0.0.1:8765/
- **Validation sélecteurs (live)** : `python scripts/validate_selectors.py site_configs/norev.json --live`
- **Migration configs** : `python -B src/auto_to_site_config.py --migrate` (ou `--dry-run`)
- **CLI unifié** : `python scripts/cli.py backup|diff|merge|lint|validate|verify-env` (ex. `cli.py verify-env --site-configs`, `cli.py lint site_configs/norev.json`) ; voir [scripts/README.md](scripts/README.md)
- **Menu en locale** : `python scripts/print_launcher_menu.py` (variable `LOCALE=en` pour l’anglais)

## Packaging

- **Docker** : `docker build -t camoufox-optimizer .` (voir [Dockerfile](Dockerfile), [requirements.txt](requirements.txt))
- **PyInstaller** : `python addons/addon-packaging/build_pyinstaller.py` (voir [addons/addon-packaging/README.md](addons/addon-packaging/README.md))

## Publication (tag)

Pour publier une version (ex. v1.2.49) :

1. **Tests** : `python -m unittest discover -s tests -p test_*.py` (ou Launcher [15], ou `run_tests.bat`).
2. **VERSION et CHANGELOG** : mettre à jour si besoin (section [X.Y.Z] dans CHANGELOG, fichier `VERSION`). Le numéro dans `VERSION` doit correspondre à la version que vous taguez (même X.Y.Z que la section CHANGELOG).
3. **Tag et push** :

```bash
git tag v1.2.48
git push origin v1.2.48
```

## Développement

Pour contribuer ou développer : voir [CONTRIBUTING.md](CONTRIBUTING.md) (checklist tests, couverture, style). Lancer les tests (Launcher [15] ou [tests/README.md](tests/README.md)), consulter les add-ons ([addons/README.md](addons/README.md)), config et dépannage ([docs/guide.md](docs/guide.md)). Prérequis : `site_configs/kofi.json` et `site_configs/norev.json` pour certains tests. Optionnel : `pip install -r requirements-dev.txt` pour la couverture (ou utiliser `run_tests_with_coverage.bat` sous Windows). Les tests sont aussi exécutés en CI (GitHub Actions) sur push/PR.

**Avant de soumettre** : exécuter la suite de tests (Launcher [15], `run_tests.bat` ou `python -m unittest discover -s tests -p test_*.py`). Optionnel : `run_tests_with_coverage.bat` ou `coverage report -m` pour vérifier la couverture. Détails dans [CONTRIBUTING.md](CONTRIBUTING.md).

## Pour aller plus loin

Publier une version → section [Publication](#publication-tag). Backlog et évolutions → [docs/plan_suite.md](docs/plan_suite.md) (sections 5 et 8).

## Voir aussi

- [CONTRIBUTING.md](CONTRIBUTING.md) — Comment contribuer (tests, couverture, style)
- [Publication](#publication-tag) — Checklist avant tag (tests, VERSION, CHANGELOG, tag et push)
- [src/README.md](src/README.md) — Modules principaux (checkout_runner, injection_engine, addons_loader, etc.)
- [docs/README.md](docs/README.md) — Index de la documentation (guide, plan_suite, optimisations)
- [addons/README.md](addons/README.md) — Liste des add-ons et configuration
- [data/README.md](data/README.md) — Fichiers de config (add-ons, settings)
- [docs/guide.md](docs/guide.md) — Guide complet (config JSON, scripts, add-ons, dépannage)
- [docs/plan_suite.md](docs/plan_suite.md) — Plan de livraison et évolutions récentes
- [ROADMAPplansiterecorder robustesse.md](ROADMAPplansiterecorder robustesse.md) — Plan site recorder robustesse (Phase 1 et 2 ; récap CLI, CI, doc)
- [scripts/README.md](scripts/README.md) — Scripts CLI et touches Launcher
- [site_configs/README.md](site_configs/README.md) — Configurations par site
- [tests/README.md](tests/README.md) — Lancer les tests (Launcher [15])
- [profiles/README.md](profiles/README.md) — Profils (Launcher [1], structure)
