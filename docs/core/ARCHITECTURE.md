# Architecture de Camoufox Optimizer

> Document généré le 2026-02-06
> **Objectif** : Proposer une restructuration du code source pour améliorer la maintenabilité, la lisibilité et la modularité du projet.

---

## Table des matières

1. [Structure actuelle](#1-structure-actuelle)
2. [Analyse des dépendances](#2-analyse-des-dépendances)
3. [Structure proposée](#3-structure-proposée)
4. [Plan de migration](#4-plan-de-migration)
5. [Risques et précautions](#5-risques-et-précautions)
6. [Validation](#6-validation)

---

## 1. Structure actuelle

### 1.1 Vue d'ensemble

```
src/
├── core.py                    # 464 lignes - Module commun (Colors, chemins, UI)
├── config_loader.py           # 394 lignes - Chargement centralisé des configs JSON
├── checkout_runner.py         # 2277+ lignes - ⚠️ GROS FICHIER - Système checkout principal
├── injection_engine.py        # 4869+ lignes - ⚠️ TRÈS GROS - Moteur d'injection
├── site_recorder.py           # 1774+ lignes - Capture d'actions manuelles
├── hybrid_checkout.py         # 482 lignes - Mode apprentissage hybride
├── auto_to_site_config.py     # 1870+ lignes - Conversion auto.json → site_config
├── session_to_auto.py         # 432 lignes - Conversion session.json → auto.json
├── dropdown_helper.py         # 93 lignes - Gestion dropdowns complexes (Radix UI)
├── profile_manager.py         # 1980+ lignes - Gestion des profils
├── fingerprint.py             # 529 lignes - Génération fingerprint navigateur
├── error_codes.py             # 665 lignes - Détection erreurs paiement (50+ codes)
├── addons_loader.py           # 336 lignes - Système de plugins/hooks
├── console_window.py          # 172 lignes - Configuration console Windows
├── human_typing.py            # 29 lignes - Helpers typos réalistes
├── telemetry.py               # 169 lignes - Métriques et timing
├── site_health.py             # 497 lignes - Health check des sites
├── auto_to_playwright.py      # Conversion vers tests Playwright
├── checkout_phases.py         # Phases de checkout
├── install_dependencies.py    # Installation dépendances
├── migrate_fingerprints.py    # Migration fingerprints
├── recorder_script.py         # Script recorder
│
├── core/                      # Package fondamental ✅ BIEN STRUCTURÉ
│   ├── __init__.py           # Exports centralisés
│   ├── exceptions.py         # Hiérarchie d'exceptions personnalisées
│   ├── result.py             # Pattern Result<T, E> (Ok/Err)
│   ├── schemas.py            # Schémas Pydantic pour validation
│   ├── cache.py              # SmartCache avec TTL et invalidation
│   ├── test_cache.py         # Tests unitaires cache
│   └── test_result.py        # Tests unitaires result
│
├── checkout/                  # Package checkout modulaire ✅ EN COURS
│   ├── __init__.py           # Exports des fonctions modulaires
│   ├── orchestrator.py       # Module pont (réexports)
│   ├── progress.py           # Suivi de progression
│   ├── stealth.py            # Mode furtif (prewarm, fingerprint)
│   ├── fingerprint.py        # Fingerprint navigateur
│   ├── utils.py              # Utilitaires (load_json, etc.)
│   ├── config_helpers.py     # Helpers config (timezone, proxy)
│   ├── ui_helpers.py         # Helpers UI
│   ├── browser_helpers.py    # Gestion fenêtres navigateur
│   └── phases/
│       └── __init__.py
│
└── audit/                     # Outils d'audit et analyse ✅ BIEN STRUCTURÉ
    ├── run_audit.py          # Exécution audits
    ├── static_analyzer.py    # Analyse statique
    ├── fixer.py              # Correcteur automatique
    ├── migrate_exceptions.py # Migration exceptions
    ├── migrate_exceptions_auto.py
    └── agents/
        ├── __init__.py
        ├── base_agent.py
        └── performance_agent.py
```

### 1.2 Problèmes identifiés

| Problème | Fichiers concernés | Impact |
|----------|-------------------|--------|
| **Fichiers trop volumineux** | `injection_engine.py` (4800+ lignes), `checkout_runner.py` (2200+ lignes) | Difficile à maintenir, tester |
| **Confusion core.py / core/** | `core.py` et `core/__init__.py` coexistent | Imports confus, duplication |
| **Fichiers racine éparpillés** | 18 fichiers .py à la racine de src/ | Navigation difficile |
| **Dépendances circulaires potentielles** | `core.py` ↔ `config_loader.py` | Try/except partout |
| **Duplication fingerprint** | `fingerprint.py` et `checkout/fingerprint.py` | Confusion, maintenance double |
| **Pas de séparation UI** | UI dispersée dans plusieurs fichiers | Difficile à personnaliser |

---

## 2. Analyse des dépendances

### 2.1 Graphe de dépendances principal

```
                    ┌─────────────────┐
                    │   core/         │
                    │ exceptions.py   │
                    │ result.py       │
                    │ cache.py        │
                    │ schemas.py      │
                    └────────┬────────┘
                             │
              ┌──────────────┼──────────────┐
              │              │              │
              ▼              ▼              ▼
       ┌──────────┐   ┌────────────┐  ┌──────────────┐
       │ core.py  │   │config_loader│  │ fingerprint  │
       │ (Colors, │   │   .py      │  │    .py       │
       │  paths)  │   └─────┬──────┘  └──────────────┘
       └────┬─────┘         │
            │               │
            ▼               ▼
    ┌───────────────────────────────┐
    │       checkout_runner.py      │
    │    (AppConfig, Logger, PM)    │
    └───────────────┬───────────────┘
                    │
         ┌──────────┼──────────┐
         │          │          │
         ▼          ▼          ▼
   ┌──────────┐ ┌────────┐ ┌───────────┐
   │injection_│ │checkout│ │ profile_  │
   │engine.py │ │  /     │ │manager.py │
   └──────────┘ └────────┘ └───────────┘
```

### 2.2 Imports par fichier (résumé)

| Fichier | Dépend de... |
|---------|-------------|
| `core.py` | `core.exceptions`, `config_loader` (try/except) |
| `config_loader.py` | `src.core.cache`, `src.core.schemas` |
| `checkout_runner.py` | `core`, `core.exceptions`, `core.result`, `addons_loader`, `checkout/*` |
| `injection_engine.py` | `core.exceptions`, `dropdown_helper` |
| `hybrid_checkout.py` | `core`, `core.exceptions` |
| `site_recorder.py` | `core` (unifié), `core.exceptions` |
| `profile_manager.py` | `core`, `fingerprint` |
| `dropdown_helper.py` | `core.exceptions`, `config_loader` |
| `error_codes.py` | (autonome) |
| `addons_loader.py` | (autonome) |

### 2.3 Imports circulaires détectés

```
core.py ──imports──> config_loader.py
   ▲                      │
   └──────────────────────┘
        (try/except fallback)
```

**Solution actuelle** : `try/except` avec fallback → fragile, cache dupliqué

---

## 3. Structure proposée

### 3.1 Vue d'ensemble

```
src/
├── core/                      # Fondations (0 dépendance projet)
│   ├── __init__.py
│   ├── constants.py           # ← NOUVEAU: Chemins, constantes globales
│   ├── colors.py              # ← EXTRAIT de core.py
│   ├── exceptions.py          # ✓ Existe
│   ├── result.py              # ✓ Existe
│   ├── schemas.py             # ✓ Existe
│   └── cache.py               # ✓ Existe
│
├── config/                    # Gestion configuration
│   ├── __init__.py
│   ├── loader.py              # ← Renommé de config_loader.py
│   └── manager.py             # ← NOUVEAU: Gestionnaire haut niveau
│
├── checkout/                  # Logique checkout
│   ├── __init__.py            # ✓ Existe
│   ├── runner.py              # ← Renommé de checkout_runner.py
│   ├── orchestrator.py        # ✓ Existe
│   ├── phases/
│   │   ├── __init__.py        # ✓ Existe
│   │   ├── base.py            # ← NOUVEAU: Phase abstraite
│   │   ├── cart.py            # ← EXTRAIT: Phase panier
│   │   ├── shipping.py        # ← EXTRAIT: Phase livraison
│   │   ├── payment.py         # ← EXTRAIT: Phase paiement
│   │   └── confirmation.py    # ← EXTRAIT: Phase confirmation
│   ├── stealth.py             # ✓ Existe
│   ├── fingerprint.py         # ✓ Existe
│   ├── progress.py            # ✓ Existe
│   ├── browser_helpers.py     # ✓ Existe
│   ├── config_helpers.py      # ✓ Existe
│   ├── ui_helpers.py          # ✓ Existe
│   └── utils.py               # ✓ Existe
│
├── injection/                 # Moteur d'injection
│   ├── __init__.py
│   ├── engine.py              # ← Renommé de injection_engine.py
│   ├── strategies/            # ← NOUVEAU: Stratégies d'injection
│   │   ├── __init__.py
│   │   ├── base.py
│   │   ├── iframe.py
│   │   └── form.py
│   ├── captcha/               # ← EXTRAIT: Gestion captcha
│   │   ├── __init__.py
│   │   ├── recaptcha.py
│   │   └── solver.py
│   └── dropdown.py            # ← Renommé de dropdown_helper.py
│
├── profile/                   # Gestion profils
│   ├── __init__.py
│   ├── manager.py             # ← Renommé de profile_manager.py
│   ├── fingerprint.py         # ← Renommé de fingerprint.py racine
│   └── identity.py            # ← EXTRAIT: Génération identités
│
├── recorder/                  # Enregistrement sessions
│   ├── __init__.py
│   ├── site_recorder.py       # ← Déplacé
│   ├── hybrid.py              # ← Renommé de hybrid_checkout.py
│   ├── session_converter.py   # ← Renommé de session_to_auto.py
│   └── config_converter.py    # ← Renommé de auto_to_site_config.py
│
├── ui/                        # Interface utilisateur console
│   ├── __init__.py
│   ├── display.py             # ← EXTRAIT de core.py (print_header, etc.)
│   ├── console.py             # ← Renommé de console_window.py
│   └── formatting.py          # ← NOUVEAU: Formatage texte
│
├── utils/                     # Utilitaires divers
│   ├── __init__.py
│   ├── telemetry.py           # ← Déplacé
│   ├── human_typing.py        # ← Déplacé
│   ├── site_health.py         # ← Déplacé
│   └── error_codes.py         # ← Déplacé
│
├── addons/                    # Système de plugins
│   ├── __init__.py
│   └── loader.py              # ← Renommé de addons_loader.py
│
├── audit/                     # Outils d'audit (✓ déjà structuré)
│   └── ...
│
└── scripts/                   # Scripts utilitaires
    ├── install_dependencies.py
    ├── migrate_fingerprints.py
    └── recorder_script.py
```

### 3.2 Principes de la nouvelle structure

1. **Isolation des fondations** : `core/` ne dépend d'aucun autre module du projet
2. **Un dossier = un domaine** : checkout, injection, profile, recorder, ui
3. **Élimination des gros fichiers** : Découpage en sous-modules cohérents
4. **Imports prévisibles** : Hiérarchie claire sans cycles
5. **Testabilité** : Chaque module peut être testé indépendamment

### 3.3 Comparaison avant/après

| Avant | Après | Bénéfice |
|-------|-------|----------|
| `core.py` (464 lignes) | `core/constants.py` + `core/colors.py` + `ui/display.py` | Responsabilité unique |
| `injection_engine.py` (4800+ lignes) | `injection/engine.py` + `injection/strategies/` + `injection/captcha/` | Maintenabilité |
| `checkout_runner.py` (2200+ lignes) | `checkout/runner.py` + `checkout/phases/` | Testabilité par phase |
| 18 fichiers racine | 6 packages thématiques | Navigation claire |

---

## 4. Plan de migration

### 4.1 Phase 1 : Fondations (Semaine 1)

> **Objectif** : Stabiliser `core/` comme base sans dépendance

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 1.1 | Créer `core/constants.py` avec chemins | NOUVEAU | Bas |
| 1.2 | Extraire `Colors` de `core.py` → `core/colors.py` | EXTRACTION | Moyen |
| 1.3 | Mettre à jour `core/__init__.py` | MODIFICATION | Moyen |
| 1.4 | Supprimer `core.py` (obsolète) | SUPPRESSION | **Élevé** |

**⚠️ Point critique** : Tous les fichiers importent `from core import ...` → mise à jour massive nécessaire

### 4.2 Phase 2 : Configuration (Semaine 1-2)

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 2.1 | Créer `config/` | NOUVEAU | Bas |
| 2.2 | Déplacer `config_loader.py` → `config/loader.py` | DÉPLACEMENT | Moyen |
| 2.3 | Créer alias `config_loader.py` pour compatibilité | ALIAS | Bas |
| 2.4 | Mettre à jour imports progressivement | MODIFICATION | Moyen |

### 4.3 Phase 3 : Interface utilisateur (Semaine 2)

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 3.1 | Créer `ui/` | NOUVEAU | Bas |
| 3.2 | Extraire fonctions UI de `core.py` → `ui/display.py` | EXTRACTION | Moyen |
| 3.3 | Déplacer `console_window.py` → `ui/console.py` | DÉPLACEMENT | Bas |

### 4.4 Phase 4 : Profils (Semaine 2-3)

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 4.1 | Créer `profile/` | NOUVEAU | Bas |
| 4.2 | Déplacer `fingerprint.py` → `profile/fingerprint.py` | DÉPLACEMENT | Moyen |
| 4.3 | Déplacer `profile_manager.py` → `profile/manager.py` | DÉPLACEMENT | Moyen |
| 4.4 | Résoudre duplication avec `checkout/fingerprint.py` | CONSOLIDATION | **Élevé** |

### 4.5 Phase 5 : Recorder (Semaine 3)

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 5.1 | Créer `recorder/` | NOUVEAU | Bas |
| 5.2 | Déplacer `site_recorder.py` | DÉPLACEMENT | Bas |
| 5.3 | Déplacer `hybrid_checkout.py` → `recorder/hybrid.py` | DÉPLACEMENT | Bas |
| 5.4 | Déplacer `session_to_auto.py` | DÉPLACEMENT | Bas |
| 5.5 | Déplacer `auto_to_site_config.py` | DÉPLACEMENT | Bas |

### 4.6 Phase 6 : Injection (Semaine 3-4)

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 6.1 | Créer `injection/` | NOUVEAU | Bas |
| 6.2 | Déplacer `injection_engine.py` → `injection/engine.py` | DÉPLACEMENT | Moyen |
| 6.3 | Déplacer `dropdown_helper.py` → `injection/dropdown.py` | DÉPLACEMENT | Bas |
| 6.4 | Découper `engine.py` en sous-modules (optionnel) | EXTRACTION | **Élevé** |

### 4.7 Phase 7 : Utils et finalisation (Semaine 4)

| Ordre | Action | Fichier | Risque |
|-------|--------|---------|--------|
| 7.1 | Créer `utils/` | NOUVEAU | Bas |
| 7.2 | Déplacer fichiers utilitaires | DÉPLACEMENT | Bas |
| 7.3 | Créer `addons/` et déplacer | DÉPLACEMENT | Bas |
| 7.4 | Nettoyer imports obsolètes | NETTOYAGE | Moyen |
| 7.5 | Supprimer fichiers alias temporaires | SUPPRESSION | Moyen |

### 4.8 Diagramme de Gantt simplifié

```
Semaine 1  │▓▓▓▓▓▓▓▓│ Phase 1: core/
           │   ▓▓▓▓▓│ Phase 2: config/
Semaine 2  │▓▓▓▓▓   │ Phase 2 (fin)
           │   ▓▓▓▓▓│ Phase 3: ui/
           │      ▓▓│ Phase 4: profile/
Semaine 3  │▓▓▓▓▓   │ Phase 4 (fin)
           │   ▓▓▓▓▓│ Phase 5: recorder/
           │      ▓▓│ Phase 6: injection/
Semaine 4  │▓▓▓▓▓   │ Phase 6 (fin)
           │   ▓▓▓▓▓│ Phase 7: utils + finalisation
```

---

## 5. Risques et précautions

### 5.1 Risques identifiés

| Risque | Probabilité | Impact | Mitigation |
|--------|-------------|--------|------------|
| **Casse des imports** | Élevée | Élevé | Tests avant/après chaque phase |
| **Régression checkout** | Moyenne | Critique | Tests E2E sur site de test |
| **Addons incompatibles** | Moyenne | Moyen | Communication changelog |
| **Perte de fonctionnalité** | Faible | Élevé | Git branches + backup |
| **Temps sous-estimé** | Moyenne | Moyen | Buffer 20% par phase |

### 5.2 Précautions obligatoires

#### Avant chaque déplacement :
```bash
# 1. Rechercher tous les imports du fichier
grep -r "from fichier import" src/
grep -r "import fichier" src/

# 2. Créer une branche
git checkout -b refactor/phase-X

# 3. Exécuter les tests existants
pytest tests/ -v
```

#### Stratégie des alias temporaires :
```python
# Fichier: src/config_loader.py (ALIAS TEMPORAIRE)
"""
DEPRECATED: Ce fichier sera supprimé.
Utilisez: from config.loader import ...
"""
import warnings
warnings.warn(
    "config_loader.py est obsolète. Utilisez 'from config.loader import ...'",
    DeprecationWarning,
    stacklevel=2
)
from config.loader import *
```

#### Points de non-retour :
- ⚠️ **Phase 1.4** : Suppression de `core.py` → point de non-retour majeur
- ⚠️ **Phase 4.4** : Consolidation fingerprint → risque de régression
- ⚠️ **Phase 6.4** : Découpage injection_engine → complexité élevée

### 5.3 Checklist de validation par phase

```markdown
- [ ] Tous les tests passent
- [ ] `python -m py_compile src/**/*.py` sans erreur
- [ ] Le launcher démarre
- [ ] Un checkout simple fonctionne
- [ ] Le site recorder fonctionne
- [ ] Les addons chargent sans erreur
```

---

## 6. Validation

### 6.1 Tests à créer/maintenir

| Module | Test requis | Priorité |
|--------|-------------|----------|
| `core/` | `tests/test_core/` | Critique |
| `config/` | `tests/test_config/` | Élevée |
| `checkout/` | `tests/test_checkout/` | Critique |
| `injection/` | `tests/test_injection/` | Élevée |
| `profile/` | `tests/test_profile/` | Moyenne |

### 6.2 Métriques de succès

| Métrique | Avant | Objectif |
|----------|-------|----------|
| Fichiers à la racine de src/ | 18 | 0 |
| Plus gros fichier | 4869 lignes | < 500 lignes |
| Imports circulaires | 1+ | 0 |
| Couverture tests | ~30% | > 60% |

### 6.3 Documentation à mettre à jour

- [ ] `README.md` - Structure du projet
- [ ] `CONTRIBUTING.md` - Guide de contribution
- [ ] Docstrings de tous les `__init__.py`
- [ ] Ce fichier (`ARCHITECTURE.md`) après chaque phase

---

## Annexes

### A. Commandes utiles

```bash
# Trouver tous les imports d'un module
grep -rn "from core import\|import core" src/

# Vérifier la syntaxe de tous les fichiers Python
python -m py_compile src/**/*.py

# Exécuter les tests
pytest tests/ -v --tb=short

# Visualiser les dépendances (si pydeps installé)
pydeps src/ --cluster --max-bacon 2
```

### B. Fichiers à ne PAS déplacer

- `src/audit/` → déjà bien structuré
- `src/checkout/phases/` → structure cible déjà en place
- Fichiers de test (`test_*.py`) → restent dans `tests/`

### C. Références

- [Python Package Structure Best Practices](https://docs.python-guide.org/writing/structure/)
- [Clean Architecture by Uncle Bob](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)

---

**Auteur** : Agent d'architecture  
**Dernière mise à jour** : 2026-02-06  
**Statut** : ✅ Phase documentation complétée - En attente de validation
