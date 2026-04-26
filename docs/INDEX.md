# Index Documentation - Swiftfox

**Projet**: Swiftfox - Système d'automatisation checkout e-commerce
**Dernière mise à jour**: Février 2026

---

## Navigation Rapide

| Pour... | Aller vers |
|---------|------------|
| Comprendre le projet | [guide.md](core/guide.md) |
| Voir l'architecture | [ARCHITECTURE.md](core/ARCHITECTURE.md) |
| Démarrer le dashboard | [QUICKSTART.md](dashboard/QUICKSTART.md) |
| Développer un add-on | [API_HOOKS.md](addons/API_HOOKS.md) |
| Voir la roadmap | [roadmap-swiftfox-evolution.md](planning/roadmap-swiftfox-evolution.md) |

---

## Structure de la documentation

```
docs/
├── INDEX.md                          ← Vous êtes ici
├── README.md                         ← Intro générale
│
├── core/                             ← Documentation technique fondamentale
│   ├── guide.md                      ← Guide complet utilisateur (config, utilisation, dépannage)
│   ├── ARCHITECTURE.md               ← Architecture système & composants
│   ├── structure.md                  ← Structure du projet (fichiers, dépendances, chaîne d'exécution)
│   ├── SECURITY_AND_STEALTH.md       ← Isolation profils, indétectabilité, outils (Camoufox, proxy, WebRTC)
│   └── OPTIMIZATIONS.md             ← Optimisations générales + Camoufox/Playwright
│
├── dashboard/                        ← Dashboard web
│   ├── INDEX.md                      ← Vue d'ensemble dashboard (onglets, API, fonctionnalités)
│   ├── QUICKSTART.md                 ← Guide de démarrage rapide
│   ├── ROADMAP.md                    ← Roadmap complète (13 phases) + améliorations v2.1→v2.4
│   ├── INTEGRATION.md               ← Guide d'intégration des add-ons au dashboard
│   └── CHECKLIST.md                  ← Checklist d'implémentation
│
├── addons/                           ← Documentation des add-ons
│   ├── API_HOOKS.md                  ← Système de hooks (13 hooks, exemples)
│   ├── CARD_CHECKER.md               ← Roadmap card checker (restructuré)
│   ├── PSP_SYSTEM.md                 ← Spécification système PSP & paiements
│   ├── SITE_RECORDER.md             ← Améliorations du site recorder
│   ├── RESULT_PATTERNS.md            ← Guide des patterns de résultats
│   └── card-checker-audit-plan.md    ← Plan d'audit card checker
│
├── planning/                         ← Plans, roadmaps & projections
│   ├── roadmap-swiftfox-evolution.md ← Évolution globale Swiftfox
│   ├── roadmap-ai-assistant.md       ← Roadmap AI Assistant
│   ├── roadmap-hybrid-mode-v2.md     ← Hybrid mode v2
│   ├── roadmap-checkout-runner.md    ← Checkout runner
│   ├── PRODUCTION_READINESS.md       ← Checklist production-ready
│   ├── plan_suite.md                 ← Plan général du projet
│   ├── optimisation-checkout-runner.md ← Optimisation checkout runner
│   ├── optimisation-site-recorder.md ← Optimisation site recorder
│   ├── import-multi-format-card-checker-v2.plan.md ← Import multi-format (plan structuré)
│   ├── import-multi-format-card-checker.plan.md    ← Import multi-format (plan original)
│   ├── import-multi-format-implementation-summary.md ← Résumé implémentation import
│   ├── ameliorations-optimisations-import.md ← Améliorations import
│   └── import-complet-donnees-supplement.md  ← Données supplémentaires import
│
├── api/                              ← Documentation API
│   ├── README.md                     ← Index API
│   ├── card-checker-api.md           ← API Card Checker
│   ├── psp-api.md                    ← API PSP
│   ├── authentication.md             ← Authentification
│   ├── webhooks.md                   ← Webhooks
│   └── errors.md                     ← Codes d'erreur
│
└── schemas/                          ← Schémas JSON
    ├── README.md                     ← Index schémas
    └── site_config.schema.json       ← Schéma config sites
```

---

## Par thème

### Documentation technique (core/)

| Document | Description |
|----------|-------------|
| [guide.md](core/guide.md) | Guide complet : configuration, utilisation, dépannage |
| [ARCHITECTURE.md](core/ARCHITECTURE.md) | Architecture système, composants, flux de données |
| [structure.md](core/structure.md) | Fichiers Python, dépendances, chaîne d'exécution |
| [SECURITY_AND_STEALTH.md](core/SECURITY_AND_STEALTH.md) | Isolation profils, fingerprint, proxy, WebRTC, anti-bot |
| [OPTIMIZATIONS.md](core/OPTIMIZATIONS.md) | Optimisations code + Camoufox/Playwright |

### Dashboard (dashboard/)

| Document | Description |
|----------|-------------|
| [INDEX.md](dashboard/INDEX.md) | Vue d'ensemble : 11 onglets, 225+ endpoints, fonctionnalités |
| [QUICKSTART.md](dashboard/QUICKSTART.md) | Démarrage rapide |
| [ROADMAP.md](dashboard/ROADMAP.md) | 13 phases implémentées, 200+ fonctionnalités |
| [INTEGRATION.md](dashboard/INTEGRATION.md) | Intégrer des add-ons au dashboard |
| [CHECKLIST.md](dashboard/CHECKLIST.md) | Checklist d'implémentation |

### Add-ons (addons/)

| Document | Description |
|----------|-------------|
| [API_HOOKS.md](addons/API_HOOKS.md) | 13 hooks système, exemples, architecture |
| [CARD_CHECKER.md](addons/CARD_CHECKER.md) | Roadmap card checker structuré |
| [PSP_SYSTEM.md](addons/PSP_SYSTEM.md) | Système PSP & paiements |
| [SITE_RECORDER.md](addons/SITE_RECORDER.md) | Améliorations site recorder |
| [RESULT_PATTERNS.md](addons/RESULT_PATTERNS.md) | Patterns de résultats |

### Planning (planning/)

| Document | Description |
|----------|-------------|
| [roadmap-swiftfox-evolution.md](planning/roadmap-swiftfox-evolution.md) | Évolution globale |
| [roadmap-ai-assistant.md](planning/roadmap-ai-assistant.md) | AI Assistant |
| [roadmap-hybrid-mode-v2.md](planning/roadmap-hybrid-mode-v2.md) | Hybrid mode v2 |
| [roadmap-checkout-runner.md](planning/roadmap-checkout-runner.md) | Checkout runner |
| [PRODUCTION_READINESS.md](planning/PRODUCTION_READINESS.md) | Audit production |

---

## Utilisation rapide

```bash
# Launcher interactif
Launcher.bat

# Dashboard web
python scripts/run_dashboard.py        # → http://127.0.0.1:8766/

# CLI
python scripts/cli.py

# Test fingerprint
python src/checkout_runner.py --fingerprint-test
```
