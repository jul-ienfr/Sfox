## Description

<!-- Décrivez brièvement les changements de cette PR. -->

## Checklist

- [ ] Les tests passent : `python -m unittest discover -s tests -p test_*.py` (ou Launcher [15], ou `run_tests.bat` sous Windows)
- [ ] Si modification de `data/` ou `site_configs/` : la vérification config passe (`python scripts/cli.py verify-env --site-configs`, ou la CI config-check)
- [ ] La documentation a été mise à jour si nécessaire (README, guide.md, CONTRIBUTING, etc.)
- [ ] (Optionnel) Couverture vérifiée : `run_tests_with_coverage.bat` ou `coverage report -m`

## Référence

Voir [CONTRIBUTING.md](../CONTRIBUTING.md) pour l’installation et la checklist complète.
