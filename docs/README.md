# Documentation

Ce dossier contient la documentation du projet. **Version du projet** : 1.2.29 (fichier [VERSION](../VERSION) ; détail dans [CHANGELOG.md](../CHANGELOG.md)). À la racine : [Launcher.bat](../Launcher.bat) (menu principal), [run_tests.bat](../run_tests.bat) (69 tests), [run_tests_with_coverage.bat](../run_tests_with_coverage.bat) (tests + couverture). Optionnel : [requirements-dev.txt](../requirements-dev.txt) (dépendances couverture). Pour contribuer : [CONTRIBUTING.md](../CONTRIBUTING.md). Modèle de PR : [.github/PULL_REQUEST_TEMPLATE.md](../.github/PULL_REQUEST_TEMPLATE.md). Modèles d'issues (Bug, Évolution) : [.github/ISSUE_TEMPLATE/](../.github/ISSUE_TEMPLATE/).

## Documents principaux

| Document | Contenu |
|----------|---------|
| [guide.md](guide.md) | **Guide complet** : configuration JSON, phases, flux paiement, scripts, add-ons (API, Dashboard, CAPTCHA), section Tests (69 tests), dépannage. Sommaire et section Voir aussi. |
| [plan_suite.md](plan_suite.md) | **Plan de livraison** : Phase 1, add-ons, Launcher, scripts, backlog. **Évolutions récentes** (changelog post-plan). Version projet 1.2.29. Référence rapide (hooks, config spéciale). |

## Autres documents

| Document | Contenu |
|----------|---------|
| [structure.md](structure.md) | Structure du projet (dossiers, rôles). |
| [optimisations.md](optimisations.md) | Optimisations générales. |
| [optimisations_playwright.md](optimisations_playwright.md) | Optimisations Playwright / navigateur. |
| [isolation_indetectabilite.md](isolation_indetectabilite.md) | Isolation et indétectabilité. |
| [outils_isolation.md](outils_isolation.md) | Outils d’isolation. |

## Voir aussi

- [CONTRIBUTING.md](../CONTRIBUTING.md) — Comment contribuer (tests, couverture, style)
- [SECURITY.md](../SECURITY.md) — Politique de sécurité (signalement des vulnérabilités)
- [README — Publication](../README.md#publication-tag) — Checklist avant tag (tests, VERSION, CHANGELOG, tag et push)
- [README racine](../README.md) — Structure du projet, tableau Documentation
- [src/README.md](../src/README.md) — Modules principaux
- [addons/README.md](../addons/README.md) — Add-ons
- [site_configs/README.md](../site_configs/README.md) — Configurations par site
- [data/README.md](../data/README.md) — Fichiers de config
- [scripts/README.md](../scripts/README.md) — Scripts CLI
- [tests/README.md](../tests/README.md) — Tests unitaires
