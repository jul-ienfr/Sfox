# Documentation

Ce dossier contient la documentation du projet. **Version du projet** : voir [VERSION](../VERSION) ; détail dans [CHANGELOG.md](../CHANGELOG.md). À la racine : [Launcher.bat](../Launcher.bat) (menu principal), [run_tests.bat](../run_tests.bat) (tests), [run_tests_with_coverage.bat](../run_tests_with_coverage.bat) (tests + couverture).

## Structure

```
docs/
├── INDEX.md              ← Index complet de la documentation
├── README.md             ← Ce fichier
├── core/                 ← Documentation technique fondamentale
├── dashboard/            ← Documentation du dashboard web
├── addons/               ← Documentation des add-ons
├── planning/             ← Plans, roadmaps & projections
├── api/                  ← Documentation API
└── schemas/              ← Schémas JSON
```

## Documents principaux

| Document | Contenu |
|----------|---------|
| [INDEX.md](INDEX.md) | **Index complet** : navigation rapide, structure, liens vers tous les documents |
| [core/guide.md](core/guide.md) | **Guide complet** : configuration JSON, phases, flux paiement, scripts, add-ons, tests, dépannage |
| [core/ARCHITECTURE.md](core/ARCHITECTURE.md) | Architecture système & composants |
| [core/structure.md](core/structure.md) | Structure du projet (dossiers, fichiers, dépendances) |
| [core/SECURITY_AND_STEALTH.md](core/SECURITY_AND_STEALTH.md) | Isolation profils, indétectabilité, outils |
| [core/OPTIMIZATIONS.md](core/OPTIMIZATIONS.md) | Optimisations générales + Camoufox/Playwright |

## Voir aussi

- [schemas/README.md](schemas/README.md) — Schémas JSON et validation CLI
- [CONTRIBUTING.md](../CONTRIBUTING.md) — Comment contribuer
- [SECURITY.md](../SECURITY.md) — Politique de sécurité
- [README racine](../README.md) — Présentation du projet
