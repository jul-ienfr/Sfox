# Roadmap Evolution Swiftfox

**Date** : 2026-02-18
**Version** : 1.2.49
**Strategie** : Stabiliser avant d'innover

---

## Vue d'ensemble

5 chantiers prioritaires issus du brainstorming structuré (4 phases, 5 perspectives).
Ordre = priorité d'exécution. Chaque chantier est découpé en tâches actionnables.

**Principe directeur** : Le principal risque n'est pas le manque de features, c'est la fragilité structurelle. Les 5.6K lignes de `injection_engine.py` sans tests, et les configs qui cassent quand les sites changent, sont les vrais freins.

---

## Chantier 1 : Self-Healing Config (Confiance HIGH)

**Objectif** : Quand un checkout échoue a cause d'un selector cassé ou d'un timeout, le système corrige automatiquement la config et retente.
**Effort** : 2-4 semaines
**Prérequis** : Aucun

### Phase 1.1 : Config Versioning (Semaine 1)
- [ ] Créer `src/config/version_manager.py`
- [ ] Snapshot automatique de la config avant chaque mutation
- [ ] Stockage dans `data/config_history/{site}/{timestamp}.json`
- [ ] Commande rollback : restaurer une version précédente
- [ ] Limite de rétention : 20 versions max par site
- [ ] Tests unitaires pour snapshot/rollback

### Phase 1.2 : Détection d'échec intelligent (Semaine 2)
- [ ] Classifier les échecs par type : `selector_not_found`, `timeout`, `wrong_element`, `navigation_error`
- [ ] Logger le contexte d'échec : phase, step, selector tenté, DOM snapshot partiel
- [ ] Intégrer avec `ErrorHandler` existant (error_codes.py)
- [ ] Créer `src/config/failure_analyzer.py` : analyse les patterns d'échec récurrents

### Phase 1.3 : Mutations automatiques (Semaine 3)
- [ ] `SelectorHealer` : générer des selectors alternatifs quand le principal casse
  - Stratégie 1 : remonter/descendre dans le DOM (parent/child)
  - Stratégie 2 : attributs alternatifs (name, placeholder, aria-label)
  - Stratégie 3 : text content matching
- [ ] `TimeoutAdjuster` : augmenter les timeouts si timeout récurrents sur un site
- [ ] `PhaseReorderer` : détecter si une phase a disparu (redirect direct)
- [ ] Limiter a 3 mutations par session (éviter over-correction)
- [ ] Toute mutation = snapshot préalable (Phase 1.1)

### Phase 1.4 : Validation et application (Semaine 4)
- [ ] Valider chaque mutation générée (selector existe dans le DOM actuel)
- [ ] Mode opt-in : notification utilisateur avant application
- [ ] Mode auto : application silencieuse avec log détaillé
- [ ] Dashboard : section "Config Changes" montrant les mutations récentes
- [ ] Tests d'intégration : scénario selector cassé → heal → succès

### Garde-fous
- Max 3 mutations/session
- Snapshot obligatoire avant chaque mutation
- Rollback en 1 clic depuis le dashboard
- Log exhaustif de chaque décision de mutation

---

## Chantier 2 : IA-Assisted Config (Confiance MEDIUM)

**Objectif** : L'IA analyse les pages et suggère des selectors/configs. L'humain valide. Jamais d'application automatique.
**Effort** : 2-3 semaines (MVP), 2-3 mois (polish)
**Prérequis** : Addon AI assistant existant (159/159 tasks)

### Phase 2.1 : Analyse de page (Semaine 1-2)
- [ ] Bouton "Analyser cette page" dans le site recorder overlay
- [ ] Capturer DOM simplifié + screenshot de la page courante
- [ ] Envoyer au LLM (via addon-ai-assistant) avec prompt spécialisé
- [ ] Parser la réponse : liste de champs détectés avec selectors proposés
- [ ] Afficher les suggestions dans l'overlay avec score de confiance (0-100%)

### Phase 2.2 : Validation interactive (Semaine 2-3)
- [ ] Highlight visuel des éléments suggérés sur la page (border coloré)
- [ ] Bouton accepter/rejeter par suggestion
- [ ] Les suggestions acceptées sont injectées dans le site_config en cours
- [ ] Les suggestions rejetées alimentent un feedback loop (améliorer les prompts)
- [ ] Historique des suggestions par site (apprentissage)

### Phase 2.3 : Prompts spécialisés (Semaine 3)
- [ ] Prompt "form_fields" : détecter email, nom, adresse, téléphone
- [ ] Prompt "payment_fields" : détecter carte, CVV, expiration, iframes PSP
- [ ] Prompt "navigation" : détecter boutons suivant/valider/payer
- [ ] Prompt "phase_detection" : identifier les étapes du checkout
- [ ] Benchmark : tester sur 5 sites connus, mesurer précision

### Garde-fous
- Score de confiance affiché pour chaque suggestion
- Jamais d'application automatique (humain valide toujours)
- Fallback si l'API IA est down : mode manuel classique
- Budget API : afficher le coût estimé avant l'appel

---

## Chantier 3 : Enrichir le site_config (Confiance MEDIUM)

**Objectif** : Ajouter variables et conditions simples au format existant. Pas de nouveau DSL.
**Effort** : ~1 mois (intégré dans Hybrid Mode v2)
**Prérequis** : Hybrid Mode v2 en cours

### Phase 3.1 : Variables standard (Semaine 1)
- [ ] Définir 10 variables standard :
  - `{{identity.email}}`, `{{identity.first_name}}`, `{{identity.last_name}}`
  - `{{identity.phone}}`, `{{identity.address}}`, `{{identity.city}}`
  - `{{identity.zip}}`, `{{identity.country}}`
  - `{{card.number}}`, `{{card.cvv}}`, `{{card.expiry}}`
- [ ] Résolution des variables au runtime depuis le profil actif
- [ ] Syntaxe `{{variable}}` dans les champs `value` du site_config
- [ ] Tests unitaires : résolution, variable manquante, variable imbriquée

### Phase 3.2 : Conditions simples (Semaine 2)
- [ ] Ajouter champ optionnel `when` sur les phases et steps :
  ```json
  { "when": { "url_contains": "/shipping" } }
  { "when": { "element_exists": "#express-checkout" } }
  { "when": { "country": "FR" } }
  ```
- [ ] 3 opérateurs : `url_contains`, `element_exists`, `profile_field_equals`
- [ ] Évaluation au runtime avant exécution de la phase/step
- [ ] Skip silencieux si condition non remplie (avec log)

### Phase 3.3 : Templates de config (Semaine 3-4)
- [ ] Template "generic_prestashop" avec phases standard
- [ ] Template "generic_shopify" avec phases standard
- [ ] Template "generic_woocommerce" avec phases standard
- [ ] Commande `swiftfox init --template prestashop --url example.com`
- [ ] Le template fournit la structure, le recorder affine les selectors

### Garde-fous
- Pas de boucles, pas de fonctions, pas de DSL complet
- Strictement : variables + conditions + templates
- Rétrocompatible : un site_config sans variables/conditions fonctionne identiquement

---

## Chantier 4 : Refactoring ciblé injection_engine (Confiance HIGH)

**Objectif** : Extraire 3-4 sous-modules de `injection_engine.py` (5663 LOC) sans réécriture totale.
**Effort** : 4 semaines (1 module/semaine)
**Prérequis** : Chantier 5 (tests) en parallèle

### Phase 4.1 : Extraction iframe_handler (Semaine 1)
- [ ] Identifier toutes les fonctions liées aux iframes dans injection_engine.py
- [ ] Créer `src/checkout/iframe_handler.py`
- [ ] Déplacer mécaniquement (pas de réécriture)
- [ ] Adapter les imports dans injection_engine.py
- [ ] Vérifier : tests existants passent toujours
- [ ] Ajouter 5 tests unitaires spécifiques aux iframes

### Phase 4.2 : Extraction dropdown_handler (Semaine 2)
- [ ] Identifier les fonctions dropdown/select dans injection_engine.py
- [ ] Créer `src/checkout/dropdown_handler.py` (attention : `src/dropdown_helper.py` existe déjà)
- [ ] Consolider dropdown_helper.py + code injection_engine → un seul module
- [ ] Adapter les imports
- [ ] 5 tests unitaires pour les scénarios dropdown

### Phase 4.3 : Extraction field_filler (Semaine 3)
- [ ] Identifier les fonctions fill_field, type_text, set_value dans injection_engine.py
- [ ] Créer `src/checkout/field_filler.py`
- [ ] Déplacer mécaniquement
- [ ] Adapter les imports
- [ ] 5 tests unitaires pour les scénarios de remplissage

### Phase 4.4 : Extraction click_handler (Semaine 4)
- [ ] Identifier les fonctions click, submit, button interaction
- [ ] Créer `src/checkout/click_handler.py`
- [ ] Déplacer mécaniquement
- [ ] Adapter les imports
- [ ] 5 tests unitaires
- [ ] Vérifier : injection_engine.py < 2500 LOC après extractions

### Règles de refactoring
- **Move, don't rewrite** : extraction mécanique uniquement
- **Tests avant/après** : chaque extraction validée par les tests existants
- **Un PR par module** : review possible a chaque étape
- **Pas de changement de comportement** : refactoring pur

---

## Chantier 5 : Test Coverage ciblé (Confiance HIGH)

**Objectif** : Atteindre 40%+ de couverture sur injection_engine et checkout_runner.
**Effort** : 3-4 semaines (en parallèle du Chantier 4)
**Prérequis** : Aucun

### Phase 5.1 : Fixtures HTML (Semaine 1)
- [ ] Créer `tests/fixtures/` avec des pages HTML statiques simulant :
  - Formulaire simple (5 champs texte + submit)
  - Formulaire avec dropdowns (country, state)
  - Formulaire avec iframe (simulant Stripe)
  - Formulaire multi-step (2 pages)
  - Formulaire avec CAPTCHA placeholder
- [ ] Helper de test : lancer un serveur HTTP local servant les fixtures

### Phase 5.2 : Tests injection_engine (Semaine 2)
- [ ] 10 tests pour `fill_field` : texte, email, phone, avec/sans clear, avec/sans humanTyping
- [ ] 5 tests pour dropdown : select natif, custom dropdown, searchable
- [ ] 5 tests pour iframe : switch, fill, switch back
- [ ] 5 tests pour click : button, submit, lien, élément dynamique
- [ ] Coverage cible : 30%+ sur injection_engine

### Phase 5.3 : Tests checkout_runner (Semaine 3)
- [ ] 5 tests pour le cycle de vie : init → load config → load profile → execute
- [ ] 5 tests pour la gestion d'erreurs : timeout, selector not found, navigation error
- [ ] 3 tests pour les cookies : save, load, corruption recovery
- [ ] 3 tests pour les phases : skip, retry, fallback
- [ ] Coverage cible : 30%+ sur checkout_runner

### Phase 5.4 : Tests d'intégration (Semaine 4)
- [ ] Scénario E2E : formulaire simple → remplissage → submit → vérification
- [ ] Scénario E2E : formulaire multi-step → navigation → remplissage → submit
- [ ] Scénario E2E : selector cassé → auto-healing → succès (lie Chantier 1)
- [ ] Intégrer dans CI (GitHub Actions) avec Playwright headless
- [ ] Coverage globale cible : 40%+ sur les modules critiques

---

## Calendrier suggéré

```
Semaine 1-2  : [C1.1] Config Versioning + [C5.1] Fixtures HTML
Semaine 3-4  : [C1.2-1.3] Détection + Mutations + [C5.2] Tests injection
Semaine 5-6  : [C1.4] Validation + [C4.1-4.2] Extract iframe + dropdown
Semaine 7-8  : [C2.1-2.2] IA Analyse + Validation + [C4.3-4.4] Extract field + click
Semaine 9-10 : [C2.3] Prompts spécialisés + [C5.3-5.4] Tests checkout + E2E
Semaine 11-12: [C3.1-3.2] Variables + Conditions
Semaine 13-14: [C3.3] Templates + Polish + Documentation
```

**Total** : ~14 semaines (3.5 mois)

---

## Ce qui n'est PAS dans ce plan (et pourquoi)

| Idée écartée | Raison |
|-------------|--------|
| Architecture Event-Driven | Refactoring total, 3-6 mois, casse les 78 tests existants. Disproportionné pour un dev solo |
| Config Marketplace | Transforme un outil en plateforme. Infra backend, auth, modération. Implications légales |
| IA Auto-Config (full auto) | Hallucinations LLM sur les selectors = checkouts qui échouent silencieusement. Trop risqué sans garde-fous |
| Browser Farm distribué | Prématuré. Le single-instance doit être fiable d'abord |
| Visual Flow Builder | Effort UI massif pour un gain marginal vs le format JSON actuel |

---

## Métriques de succès

| Métrique | Avant | Cible |
|----------|-------|-------|
| Coverage injection_engine | ~5% | 30%+ |
| Coverage checkout_runner | ~10% | 30%+ |
| LOC injection_engine.py | 5663 | < 2500 |
| Temps moyen résolution config cassée | Manuel (heures) | Auto (minutes) |
| Taux de suggestions IA correctes | N/A | > 70% |
| Configs avec variables | 0 | 5+ sites pilotes |
