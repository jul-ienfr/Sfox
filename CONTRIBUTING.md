# Contribuer

Merci de votre intérêt pour contribuer au projet. Ce document renvoie vers la documentation existante.

**Sommaire** : [Installation rapide (développeurs)](#installation-rapide-développeurs) · [Avant de soumettre](#avant-de-soumettre) · [Prérequis](#prérequis) · [Documentation](#documentation)

## Installation rapide (développeurs)

Après avoir cloné le dépôt (ou fait un `git pull`) et être entré dans le dossier du projet :

```bash
pip install -r requirements.txt
```

Optionnel (pour la couverture) : `pip install -r requirements-dev.txt`.

Vérifier que les tests passent : `python -m unittest discover -s tests -p test_*.py` (ou Launcher [15], ou [run_tests.bat](run_tests.bat) sous Windows). Voir [Prérequis](#prérequis) ci-dessous pour les fichiers requis par certains tests.

## Avant de soumettre

1. **Tests** : exécuter la suite de tests (70 tests).
   - En ligne de commande : `python -m unittest discover -s tests -p test_*.py` (ajoutez `-v` pour le mode verbeux).
   - Launcher : option **[15] Lancer les tests**.
   - Windows : double-cliquer sur [run_tests.bat](run_tests.bat).

2. **Config** (recommandé si vous modifiez `data/` ou `site_configs/`) : exécuter `python scripts/cli.py verify-env --site-configs` et, optionnellement, linter les configs : `python scripts/cli.py lint site_configs/norev.json` (ou chaque fichier de `site_configs/`). La CI exécute ces vérifications dans le workflow [config-check.yml](.github/workflows/config-check.yml).

3. **Couverture** (optionnel) : vérifier la couverture du code.
   - `pip install -r requirements-dev.txt` puis `coverage run -m unittest discover -s tests -p test_*.py` et `coverage report -m`.
   - Windows : [run_tests_with_coverage.bat](run_tests_with_coverage.bat).

4. **Style** : le projet utilise [.editorconfig](.editorconfig) (indentation, encodage, fin de ligne). Voir [docs/guide.md](docs/guide.md#tests) section Tests, paragraphe « Style (contributeurs) ».

## Prérequis

- Python 3.10+ (testé en CI : 3.10, 3.11, 3.12, 3.13)
- Fichiers `site_configs/kofi.json` et `site_configs/norev.json` pour certains tests (addons diff, lint, validate_selectors).

## Documentation

- **Développement** : [README.md](README.md#développement) (section Développement).
- **Tests** : [tests/README.md](tests/README.md) et [docs/guide.md](docs/guide.md#tests).
- **Add-ons** : [addons/README.md](addons/README.md).
- **Config et dépannage** : [docs/guide.md](docs/guide.md).
- **Sécurité** : [SECURITY.md](SECURITY.md) (signalement des vulnérabilités).
- **Publication** : [README.md](README.md#publication-tag) (checklist avant tag : tests, VERSION, CHANGELOG, tag et push).
- **Référence rapide** : [docs/plan_suite.md](docs/plan_suite.md) section 6 (hooks, prérequis Python, publication).
- **Plan et livrables** : [ROADMAPplansiterecorder robustesse.md](ROADMAPplansiterecorder robustesse.md) (récap Phase 2 : CLI, CI, où trouver la doc).

La CI (GitHub Actions) exécute à chaque push et pull request sur les branches `main` et `master` : les **tests** (workflow [tests.yml](.github/workflows/tests.yml)) et la **vérification des configs** (workflow [config-check.yml](.github/workflows/config-check.yml) : verify-env et lint des site_configs). Lors de l’ouverture d’une **pull request**, un modèle (`.github/PULL_REQUEST_TEMPLATE.md`) affiche une checklist (tests, doc, couverture optionnelle). Pour ouvrir une **issue** (bug, évolution), des modèles sont disponibles dans `.github/ISSUE_TEMPLATE/` (Bug, Évolution).
