# Étape 02 : Planifier

**Tâche :** Mettre en production tous les éléments du plan roadmap-swiftfox-evolution (5 chantiers)
**Début :** 2026-02-18T20:47:26Z

---

## Plan d'implémentation

### Vue d'ensemble

Implémenter les 5 chantiers du roadmap en respectant l'ordre de dépendances :
- **Chantier 5** (Tests) et **Chantier 4** (Refactoring) en premier car ils stabilisent la base
- **Chantier 1** (Self-Healing) ensuite car il dépend du système d'erreurs
- **Chantier 3** (Variables/Conditions) en parallèle
- **Chantier 2** (IA-Assisted) en dernier car il s'appuie sur les infras précédentes

### Prérequis

- [x] Analyse du codebase complète (8 agents, step-01)
- [x] injection_engine.py structure mappée (74 fonctions, 5663 LOC)
- [x] Checkout modules existants identifiés (37 fichiers dans src/checkout/)
- [x] AI assistant addon existant avec suggest_selector/suggest_fix

---

## CHANTIER 4 : Refactoring injection_engine (PRIORITÉ 1)

> Extraire 4 sous-modules de `injection_engine.py` (5663 LOC → < 2500 LOC). Move, don't rewrite.

### 4.1 — `src/checkout/iframe_handler.py` (NOUVEAU)

Extraire les fonctions iframe de `src/injection_engine.py` :
- `_extract_iframe_selector()` (ligne 1945) — parsing du compound selector iframe>>selector
- `fill_iframe_input()` (ligne 1964) — switch into iframe, fill, switch back
- `_check_iframe_field_status()` (ligne 3342) — vérifier le statut d'un champ dans une iframe
- Inclure les imports nécessaires : `Page`, `Locator`, `Logger`, exceptions
- Pattern : suivre la structure de `src/checkout/shadow_dom.py` (119 LOC, même pattern d'encapsulation)
- Exporter : `extract_iframe_selector`, `fill_iframe_input`, `check_iframe_field_status`

### 4.2 — `src/checkout/dropdown_handler.py` (NOUVEAU)

Consolider le code dropdown dispersé :
- `handle_dropdown_paytr()` (injection_engine.py:1590-1710) — dropdown spécifique PayTR
- `handle_dropdown_input()` (injection_engine.py:2411-2541) — dropdown générique avec fallback
- Intégrer le code de `src/dropdown_helper.py` (93 LOC, Radix UI/Shadcn)
- Intégrer avec `src/checkout/custom_select.py` (197 LOC, is_custom_select/handle_custom_select)
- Exporter : `handle_dropdown`, `handle_dropdown_paytr`, `is_dropdown_field`
- Note : `custom_select.py` reste séparé (already extracted) mais `dropdown_handler` l'appelle

### 4.3 — `src/checkout/field_filler.py` (NOUVEAU)

Extraire les fonctions de remplissage de champ :
- `secure_fill_input()` (injection_engine.py:2133-2410) — remplissage sécurisé avec clear, humanTyping, vérification
- `get_field_value()` (injection_engine.py:1471-1589) — résolution de la valeur depuis le profil
- `_apply_field_transforms()` (injection_engine.py:3250-3275) — transformations de valeur par config
- `_get_current_field_value()` (injection_engine.py:3286-3341) — lire la valeur courante d'un champ
- `_detect_field_error_message()` (injection_engine.py:3436-3540) — détecter les messages d'erreur associés
- `compare_values()` (injection_engine.py:3276-3285) — comparaison normalisée
- `verify_and_retry_phase()` (injection_engine.py:3575-3787) — boucle verify+retry d'une phase
- `check_for_errors()` (injection_engine.py:3541-3574) — vérifier les erreurs page après remplissage
- Helpers : `_identity_country_code()` (1420), `_phone_national_for_paypal()` (1433), `get_or_create_site_password()` (1458)
- Pattern : suivre `src/checkout/field_safety.py` (308 LOC)
- Exporter : `secure_fill_input`, `get_field_value`, `verify_and_retry_phase`, `check_for_errors`

### 4.4 — `src/checkout/click_handler.py` (NOUVEAU)

Extraire les fonctions de clic/interaction :
- `_native_tap_with_offset_and_variable_timing()` (injection_engine.py:2047-2075) — tap mobile
- `_humanized_mouse_move_then_click()` (injection_engine.py:2076-2109) — mouvement souris humain
- `_click_or_tap()` (injection_engine.py:2110-2132) — dispatch click ou tap selon device
- `human_click()` (injection_engine.py:2542-2724) — click complet avec scroll, overlay dismiss, retry
- `is_checkbox_checked()` (injection_engine.py:2725-2763) — vérification état checkbox
- `handle_pickup_point_selection()` (injection_engine.py:2764-3182) — sélection point relais (418 LOC)
- `scroll_element_into_view()` (injection_engine.py:1729-1760) — scroll vers élément
- Exporter : `human_click`, `click_or_tap`, `is_checkbox_checked`, `handle_pickup_point_selection`, `scroll_element_into_view`

### 4.5 — `src/injection_engine.py` (MODIFIER)

Après les 4 extractions :
- Remplacer les fonctions extraites par des imports depuis les 4 nouveaux modules
- Garder les fonctions d'orchestration : `run_injection()` (3858-5664), `handle_logic_step()` (3183-3249)
- Garder les fonctions de phase detection : `detect_visible_phase()` (1820), `wait_for_phase_elements_ready()` (1843), `_check_phase_elements_exist()` (1792)
- Garder les fonctions d'element finding : `find_element()` (1305), `element_exists_fast()` (1136), etc.
- Garder les fonctions de config/speed : `get_speed_profile()` (151), `get_typing_config()` (180), etc.
- Garder la gestion pause/captcha (338-1135)
- Garder les utilitaires de wait : `_wait_for_selector_before()` (666), `_wait_after_selector()` (718)
- Objectif : ~2500 LOC restantes (orchestration + detection + config + captcha + pause)
- Les re-exports assurent la rétrocompatibilité pour le code externe

### 4.6 — `src/dropdown_helper.py` (SUPPRIMER)

- Le contenu est intégré dans `src/checkout/dropdown_handler.py`
- Vérifier qu'aucun import externe ne pointe vers ce fichier
- Supprimer après migration

---

## CHANTIER 5 : Test Coverage ciblé (PRIORITÉ 2)

> Atteindre 30%+ de couverture sur injection_engine et checkout_runner.

### 5.1 — `tests/fixtures/` (NOUVEAU DOSSIER)

Créer 5 pages HTML statiques :

#### `tests/fixtures/simple_form.html`
- 5 champs : email, first_name, last_name, phone, address
- 1 bouton submit
- Structure simple sans framework

#### `tests/fixtures/dropdown_form.html`
- 2 select natifs : country (10 options), state (5 options)
- 1 custom dropdown simulant Radix UI (div avec role="combobox")
- 1 searchable dropdown (input + dropdown list)

#### `tests/fixtures/iframe_form.html`
- 1 iframe simulant Stripe (card_number, cvv, expiry dans un iframe)
- 1 champ hors iframe (email)
- 1 bouton submit hors iframe

#### `tests/fixtures/multistep_form.html`
- 2 pages simulées (step1 visible, step2 hidden)
- Bouton "Suivant" pour passer de step1 à step2
- Step1 : identity fields, Step2 : payment fields

#### `tests/fixtures/captcha_form.html`
- Formulaire simple avec un div placeholder CAPTCHA
- Checkbox "Je ne suis pas un robot" simulée

### 5.2 — `tests/conftest.py` (MODIFIER ou CRÉER)

- Ajouter fixture `html_server` : HTTPServer local servant les fichiers de `tests/fixtures/`
- Ajouter fixture `mock_page` : mock de Page Playwright pour tests unitaires rapides
- Ajouter fixture `mock_profile_data` : profil type complet avec identité + carte
- Ajouter fixture `mock_config` : site_config minimal valide
- Pattern : utiliser `pytest.fixture(scope="session")` pour le serveur HTTP

### 5.3 — `tests/test_injection_engine.py` (MODIFIER)

Ajouter 25 tests :
- **fill_field** (10 tests) : texte simple, email, phone, avec clear, avec humanTyping, champ readonly, champ hidden, honeypot detection, champ déjà rempli, valeur vide
- **dropdown** (5 tests) : select natif, custom dropdown, searchable, PayTR dropdown, value not found
- **iframe** (5 tests) : switch in, fill card, switch back, iframe not found, timeout
- **click** (5 tests) : button click, submit, link, dynamic element, overlay blocking

### 5.4 — `tests/test_checkout_runner.py` (MODIFIER)

Ajouter 16 tests :
- **lifecycle** (5 tests) : init, load config, load profile, execute, complete
- **error handling** (5 tests) : timeout, selector not found, navigation error, phase skip, max retries
- **cookies** (3 tests) : save, load, corruption recovery
- **phases** (3 tests) : skip phase, retry phase, fallback phase

### 5.5 — `tests/test_self_healing.py` (NOUVEAU)

3 tests d'intégration pour le Chantier 1 :
- Scénario : selector cassé → healer génère alternative → succès
- Scénario : timeout récurrent → TimeoutAdjuster augmente → succès
- Scénario : snapshot → mutation → rollback

### 5.6 — `.coveragerc` (MODIFIER)

- Ajouter les nouveaux modules au scope de couverture
- Configurer les exclusions pour les blocs `if sys.platform == "win32"`

---

## CHANTIER 1 : Self-Healing Config (PRIORITÉ 3)

> Quand un checkout échoue à cause d'un selector/timeout cassé, corriger auto et retenter.

### 1.1 — `src/config/version_manager.py` (NOUVEAU)

- Classe `ConfigVersionManager`
- `snapshot(site_name, config_dict)` → sauve dans `data/config_history/{site}/{timestamp}.json`
- `rollback(site_name, timestamp=None)` → restaure la version précédente (ou celle spécifiée)
- `list_versions(site_name)` → liste horodatée des versions
- `_enforce_retention(site_name, max_versions=20)` → supprime les plus anciennes
- `_diff(config_a, config_b)` → retourne un diff structuré des changements
- Pattern : suivre `src/checkout/snapshot.py` pour le stockage fichier
- Dépend de : `pathlib`, `json`, `datetime`, `logging`

### 1.2 — `src/config/failure_analyzer.py` (NOUVEAU)

- Classe `FailureAnalyzer`
- `classify(error_context: CheckoutErrorContext)` → retourne `FailureType` enum :
  - `selector_not_found`, `timeout`, `wrong_element`, `navigation_error`, `iframe_failure`, `dropdown_failure`
- `log_failure(site_name, failure_type, context_data)` → stocke dans `data/failure_history/{site}.json`
- `get_patterns(site_name)` → analyse les patterns d'échec récurrents (regroupement par type, fréquence)
- `suggest_healing_action(failure_type, context)` → recommande une action : `heal_selector`, `adjust_timeout`, `reorder_phases`, `no_action`
- Intégrer avec `src/checkout/error_handler.py` (ErrorAction enum, CheckoutErrorContext dataclass)
- Intégrer avec `src/error_codes.py` (ErrorDetector, ErrorCategory)

### 1.3 — `src/config/selector_healer.py` (NOUVEAU)

- Classe `SelectorHealer`
- `heal(page, broken_selector, field_name, context)` → retourne `Optional[str]` (nouveau selector)
- Stratégies internes (appelées séquentiellement) :
  1. `_try_parent_child(page, selector)` → remonter/descendre dans le DOM
  2. `_try_alt_attributes(page, field_name)` → chercher par name, placeholder, aria-label
  3. `_try_text_content(page, field_name)` → matching par contenu texte
- `max_attempts = 3` par session
- Log chaque tentative de healing dans `_selector_healing_log` (déjà défini injection_engine.py:65)

- Classe `TimeoutAdjuster`
- `adjust(site_name, phase, current_timeout, failure_count)` → retourne le nouveau timeout
- Règle : si 3+ timeouts sur le même site/phase → timeout * 1.5 (max 60s)
- Persiste les ajustements dans `data/timeout_adjustments/{site}.json`

- Classe `PhaseReorderer`
- `detect_missing_phase(page, config, expected_phases)` → retourne les phases à skip
- `suggest_reorder(failure_history)` → propose un nouvel ordre si redirect direct détecté

### 1.4 — `src/config/healing_integration.py` (NOUVEAU)

- Fonction `apply_healing(page, config, failure_context, version_manager)` :
  1. Snapshot la config avant mutation
  2. Appeler `FailureAnalyzer.suggest_healing_action()`
  3. Si heal_selector : appeler `SelectorHealer.heal()`
  4. Si adjust_timeout : appeler `TimeoutAdjuster.adjust()`
  5. Si reorder_phases : appeler `PhaseReorderer.suggest_reorder()`
  6. Valider la mutation (selector existe dans DOM)
  7. Appliquer si valide, rollback sinon
  8. Max 3 mutations/session
- Exporter : `apply_healing`, `HealingResult` dataclass

### 1.5 — `src/injection_engine.py` (MODIFIER)

- Importer `apply_healing` depuis `src/config/healing_integration.py`
- Dans `run_injection()` (ligne ~3858), après un échec de `secure_fill_input` ou `human_click` :
  - Appeler `apply_healing()` si le type d'erreur est éligible
  - Si healing réussi : retry l'étape avec le nouveau config
  - Si healing échoue : suivre le comportement normal (retry/skip/stop)
- Modifier la boucle de retry existante (injection_engine.py utilise ErrorHandler.handle())

### 1.6 — `src/checkout/error_handler.py` (MODIFIER)

- Ajouter `ErrorAction.HEAL = "heal"` dans l'enum (ligne 36)
- Modifier `_determine_default_action()` pour retourner `HEAL` si pattern récurrent détecté
- Ajouter callback optionnel `on_heal` dans la signature de `handle()`

### 1.7 — `data/config_history/` (NOUVEAU DOSSIER)

- Créé automatiquement par `ConfigVersionManager.snapshot()`
- Structure : `data/config_history/{site_name}/{timestamp}.json`

### 1.8 — `data/failure_history/` (NOUVEAU DOSSIER)

- Créé automatiquement par `FailureAnalyzer.log_failure()`
- Structure : `data/failure_history/{site_name}.json`

### 1.9 — `data/timeout_adjustments/` (NOUVEAU DOSSIER)

- Créé automatiquement par `TimeoutAdjuster.adjust()`

### 1.10 — Dashboard: Section "Config Changes"

#### `addons/addon-dashboard/static/js/sections/config-changes.js` (NOUVEAU)
- Afficher les mutations récentes par site
- Timeline des changements avec diff avant/après
- Bouton rollback en 1 clic (appel API POST /api/config/rollback)

#### `addons/addon-dashboard/__init__.py` (MODIFIER)
- Ajouter route GET `/api/config/history/{site}` → retourne les versions
- Ajouter route POST `/api/config/rollback` → appelle ConfigVersionManager.rollback()
- Ajouter route GET `/api/config/healing-log` → retourne l'historique de healing

---

## CHANTIER 3 : Enrichir site_config (PRIORITÉ 4)

> Variables `{{}}`, conditions `when`, et templates de config.

### 3.1 — `src/config/variable_resolver.py` (NOUVEAU)

- Classe `VariableResolver`
- 10 variables standard :
  - `{{identity.email}}`, `{{identity.first_name}}`, `{{identity.last_name}}`
  - `{{identity.phone}}`, `{{identity.address}}`, `{{identity.city}}`
  - `{{identity.zip}}`, `{{identity.country}}`
  - `{{card.number}}`, `{{card.cvv}}`, `{{card.expiry}}`
- `resolve(template_string, profile_data)` → retourne la string avec variables remplacées
- `resolve_config(config_dict, profile_data)` → résout récursivement dans tout le dict
- Utilise `re.sub(r'\{\{(\w+\.\w+)\}\}', replacer, value)` pour le parsing
- Gestion variable manquante : `{{identity.missing}}` → lève `VariableNotFoundError` ou log warning
- Pattern : le `get_field_value()` de injection_engine.py:1471 fait déjà un mapping similaire, mais statique

### 3.2 — `src/config/condition_evaluator.py` (NOUVEAU)

- Classe `ConditionEvaluator`
- 3 opérateurs :
  - `url_contains(page, pattern)` → `pattern in page.url`
  - `element_exists(page, selector)` → `element_exists_fast(page, selector)`
  - `profile_field_equals(profile_data, field, value)` → `profile_data[field] == value`
- `evaluate(condition_dict, page, profile_data)` → retourne `bool`
- Syntaxe dans le site_config :
  ```json
  { "when": { "url_contains": "/shipping" } }
  { "when": { "element_exists": "#express-checkout" } }
  { "when": { "country": "FR" } }
  ```
- Skip silencieux si condition non remplie + log

### 3.3 — `src/config/template_engine.py` (NOUVEAU)

- Fonction `init_from_template(template_name, url, domain)` → retourne un site_config dict
- Templates basés sur `data/platform_templates.json` (déjà existant, 244 lignes, 7 plateformes)
- Le template fournit : phases_order, selectors de base, execution_settings
- Le recorder affine ensuite les selectors spécifiques au site
- Templates disponibles : prestashop, shopify, woocommerce, bigcommerce, magento, wix, generic

### 3.4 — `src/injection_engine.py` (MODIFIER)

- Au début de `run_injection()` (ligne ~3900, après le chargement du config) :
  - Appeler `VariableResolver.resolve_config(config, profile_data)` pour résoudre les `{{}}`
  - Résultat : toutes les valeurs `{{identity.xxx}}` remplacées par les données du profil
- Dans la boucle des phases (ligne ~4100+) :
  - Avant chaque phase : vérifier `when` condition si présente
  - Appeler `ConditionEvaluator.evaluate(phase.get("when"), page, profile_data)`
  - Si false : skip la phase avec log

### 3.5 — `docs/schemas/site_config.schema.json` (MODIFIER)

- Ajouter `"when"` comme propriété optionnelle sur les phases
- Ajouter pattern pour `{{variable}}` dans les valeurs de type string
- Documenter les 3 opérateurs when

---

## CHANTIER 2 : IA-Assisted Config (PRIORITÉ 5)

> L'IA analyse les pages et suggère des selectors. L'humain valide.

### 2.1 — `src/recorder_ai_assist.py` (NOUVEAU)

- Classe `RecorderAIAssist`
- `analyze_page(page)` :
  1. Capture DOM simplifié via `context_builder.build_step_failure_context()` (addon-ai-assistant/context_builder.py)
  2. Capture screenshot via `page.screenshot()`
  3. Appelle `llm_engine.suggest_selector()` avec le contexte
  4. Parse la réponse : liste de `{field_name, selector, confidence, type}`
- `highlight_suggestions(page, suggestions)` :
  - Injecte JS pour ajouter des borders colorés sur les éléments détectés
  - Vert = confiance > 80%, Orange = 50-80%, Rouge = < 50%
- `apply_suggestion(config, field_name, new_selector)` :
  - Met à jour le site_config en mémoire
  - Snapshot via ConfigVersionManager avant modification

### 2.2 — `addons/addon-ai-assistant/prompts/` (MODIFIER)

Ajouter/affiner 4 prompts spécialisés :
- `form_fields.txt` — détecter email, nom, adresse, téléphone
- `payment_fields.txt` — détecter carte, CVV, expiration, iframes PSP
- `navigation.txt` — détecter boutons suivant/valider/payer
- `phase_detection.txt` — identifier les étapes du checkout
- Utiliser les task types existants : `suggest_selector`, `detect_phases` (llm_engine.py)
- Score de confiance 0-100% inclus dans la réponse

### 2.3 — `src/site_recorder.py` (MODIFIER)

- Ajouter bouton "Analyser (IA)" dans l'overlay du recorder
- Au clic : appeler `RecorderAIAssist.analyze_page()`
- Afficher les résultats dans l'overlay avec highlight
- Bouton accepter/rejeter par suggestion
- Les suggestions acceptées → `apply_suggestion()` dans le config
- Les suggestions rejetées → feedback loop via `addon-ai-assistant/feedback.py`

### 2.4 — `addons/addon-dashboard/__init__.py` (MODIFIER)

- Route POST `/api/ai/analyze-page` → lance analyse IA sur URL donnée
- Route GET `/api/ai/suggestions/{site}` → retourne l'historique des suggestions
- Intégrer avec les routes `/api/ai-assistant/*` existantes

---

## Mapping des critères d'acceptation

| CA | Description | Fichiers |
|----|-------------|----------|
| CA1 | injection_engine.py < 2500 LOC | Chantier 4 : 4 modules extraits |
| CA2 | Config versioning avec snapshot/rollback | Chantier 1 : version_manager.py |
| CA3 | Auto-healing des selectors cassés | Chantier 1 : selector_healer.py, healing_integration.py |
| CA4 | Dashboard "Config Changes" | Chantier 1 : config-changes.js + routes API |
| CA5 | Variables {{}} dans site_config | Chantier 3 : variable_resolver.py |
| CA6 | Conditions `when` sur phases | Chantier 3 : condition_evaluator.py |
| CA7 | Templates platform (3+) | Chantier 3 : template_engine.py |
| CA8 | Bouton "Analyser (IA)" dans recorder | Chantier 2 : recorder_ai_assist.py |
| CA9 | Prompts IA spécialisés (4 types) | Chantier 2 : prompts/ |
| CA10 | 25+ tests injection_engine | Chantier 5 : test_injection_engine.py |
| CA11 | 16+ tests checkout_runner | Chantier 5 : test_checkout_runner.py |
| CA12 | 5 fixtures HTML | Chantier 5 : tests/fixtures/ |
| CA13 | Coverage 30%+ injection_engine | Chantier 5 |
| CA14 | Coverage 30%+ checkout_runner | Chantier 5 |

---

## Risques et considérations

| Risque | Mitigation |
|--------|------------|
| Refactoring injection_engine casse les tests existants | Move mécanique uniquement, re-exports pour rétrocompatibilité |
| Variables `{{}}` conflit avec d'autres templates | Regex strict `\{\{(\w+\.\w+)\}\}`, pas de nesting |
| Healing auto boucle infinie | Max 3 mutations/session, snapshot obligatoire |
| AI suggestions fausses | Jamais d'application auto, score de confiance, humain valide |
| Playwright non dispo en CI pour tests | Tests unitaires avec mocks, E2E optionnel avec flag |

---

## Ordre d'exécution

```
Phase 1 : Chantier 4 (Refactoring) — Extraction des 4 modules
  4.1 iframe_handler → 4.2 dropdown_handler → 4.3 field_filler → 4.4 click_handler → 4.5 cleanup injection_engine

Phase 2 : Chantier 5 (Tests) — Fixtures et tests unitaires
  5.1 fixtures HTML → 5.2 conftest → 5.3 tests injection → 5.4 tests checkout

Phase 3 : Chantier 1 (Self-Healing) — Config versioning + auto-repair
  1.1 version_manager → 1.2 failure_analyzer → 1.3 selector_healer → 1.4 healing_integration → 1.5-1.6 intégration → 1.10 dashboard

Phase 4 : Chantier 3 (Variables/Conditions) — Enrichir site_config
  3.1 variable_resolver → 3.2 condition_evaluator → 3.3 template_engine → 3.4 intégration

Phase 5 : Chantier 2 (IA-Assisted) — Analyse de page IA
  2.1 recorder_ai_assist → 2.2 prompts → 2.3 intégration recorder → 2.4 dashboard

Phase 6 : Tests finaux
  5.5 test_self_healing → 5.6 coverage config
```

---

## Résumé

**Fichiers à modifier :** 7 fichiers existants
**Nouveaux fichiers :** 17 fichiers
**Tests :** 6 fichiers de test (3 modifiés, 3 nouveaux)
**Nouveaux dossiers :** 4 (config_history, failure_history, timeout_adjustments, fixtures)
**LOC estimées :** ~3000 nouvelles lignes, ~3000 déplacées

---
## Étape terminée
**Statut :** ✓ Terminé
**Fichiers planifiés :** 24
**Tests planifiés :** 6
**Suivant :** step-03-execute.md
**Horodatage :** 2026-02-18T21:00:00Z
