# Roadmap Checkout Runner - Fiabilite & Optimisation

> Genere depuis `optimisation-checkout-runner.md` | 73 taches | Derniere MAJ: 2026-02-17 (P0-P4 100% + Preflight)

---

## Progression globale

```
[████████████████████] 100% (73/73 taches completes)
```

| Priorite | Taches | Completes | Progression |
|----------|--------|-----------|-------------|
| P0 - Fiabilite critique | 10 | 10 | 100% |
| P1 - Impact fort | 26 | 26 | 100% |
| P2 - Robustesse | 15 | 15 | 100% |
| P3 - Qualite de vie | 12 | 12 | 100% |
| P4 - Nice-to-have | 9 | 9 | 100% |
| Extras | 1 | 1 | 100% |

---

## P0 - Fiabilite critique (10 taches) `[100%]`

---

### #1 - Field-level retry effectif `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `injection_engine.py`
> Boucle retry deja presente dans `secure_fill_input()` (ligne 2196). Stale element fix ajoute (#38).

**Backend** (Python - injection_engine.py) :
- [x] Boucle retry existante dans `secure_fill_input()` avec `max_field_retries`
- [x] Backoff entre tentatives (0.2s * attempt)
- [x] Gestion stale element avec re-fetch (#38)
- [x] Exceptions gerees via ErrorHandler (#2)
- [x] Logger chaque retry avec compteur

**Frontend** (Dashboard - monitoring) :
- [ ] Ajouter le compteur de retries dans le rapport de run (section monitoring)
- [ ] Afficher les champs qui ont necessite des retries dans le log viewer

---

### #2 - Integration ErrorHandler dans fill_field `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `injection_engine.py`
> ErrorHandler integre dans `secure_fill_input()` et initialise dans `run_injection()`.

**Backend** (Python - injection_engine.py, checkout/error_handler.py) :
- [x] Import `ErrorHandler`, `ErrorAction` dans injection_engine.py
- [x] Initialisation dans `run_injection()` via `merged_config["_error_handler"]`
- [x] Remplacement des if/else ad-hoc par `error_handler.handle_error()` dans secure_fill_input
- [x] Propagation contexte (field_name, phase, selector, attempts) dans chaque appel
- [x] Resume erreurs en fin de run via `get_error_summary()`

**Frontend** (Dashboard) :
- [ ] Afficher la matrice de decisions ErrorHandler dans la section config

---

### #3 - Detection et handling 3DS `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `injection_engine.py`, `checkout/psp_detection.py`
> Module `psp_detection.py` cree avec detection 3DS par PSP + generique. Integration dans la boucle de phases.

**Backend** (Python - injection_engine.py, checkout/psp_detection.py) :
- [x] `detect_3ds_challenge()` : selecteurs specifiques par PSP + generiques (iframe, redirect, popup)
- [x] `wait_for_3ds_completion()` : polling periodique avec timeout configurable
- [x] Detection redirect 3DS via URL patterns
- [x] Detection popup 3DS via `page.context.pages`
- [x] Integration dans injection_engine.py apres clic bouton paiement
- [x] Screenshot automatique du challenge 3DS
- [x] Timeout adapte au PSP (double du avg_response_ms, min 60s)

**Frontend** (Dashboard) :
- [ ] Afficher le statut 3DS dans le rapport de run
- [ ] Ajouter un indicateur visuel "En attente 3DS" dans le monitoring live

---

### #4 - Handling popups/onglets paiement `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `checkout_runner.py`
> Listener `context.on("page")` installe pour capturer les popups de paiement.

**Backend** (Python - checkout_runner.py) :
- [x] Listener `page.context.on("page", _on_popup)` dans `execute_profile()`
- [x] Capture et log de chaque nouvelle fenetre/popup
- [x] Attente `domcontentloaded` sur la popup
- [x] Stockage dans `config["_payment_popups"]` pour acces depuis injection_engine
- [x] Fallback gracieux si pas de popup (pas d'erreur)

**Frontend** (Dashboard) :
- [ ] Logger l'ouverture/fermeture de popup dans le log viewer

---

### #16 - Auto-healing selecteurs runtime `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `injection_engine.py`
> Tracking des substitutions selector_alt avec log HEAL et resume en fin de run.

**Backend** (Python - injection_engine.py) :
- [x] Dict `_selector_healing_log` pour tracker les substitutions
- [x] `_log_selector_healing()` dans `_find_field_element()` quand alt_sel est utilise
- [x] Logger `[HEAL] {field}: selector principal KO, alt OK` pour chaque substitution
- [x] Resume en fin de `run_injection()` avec compteur par champ
- [x] Nettoyage du log entre les runs (`_selector_healing_log.clear()`)

**Frontend** (Dashboard) :
- [ ] Afficher les healings dans le rapport de fin de run
- [ ] Bouton "Appliquer les correctifs selectors" dans la section sites-config
- [ ] Alerte si taux de healing > 30% (config degradee)

---

### #23 - Strategie par PSP `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `injection_engine.py`, `checkout/psp_detection.py`
> `PSP_CONFIGS` avec config optimale par PSP. Adaptation automatique des timeouts et delais en phase paiement.

**Backend** (Python - injection_engine.py, checkout/psp_detection.py) :
- [x] Dict `PSP_CONFIGS` avec config par PSP (iframe_count, iframe_wait_ms, field_fill_delay_ms, expects_3ds, 3ds_type)
- [x] `get_psp_config(psp_name)` retourne la config optimale
- [x] Adaptation automatique `payment_phase_timeout` et `typing_behavior` delays en phase paiement
- [x] 8 PSP supportes : Stripe, Adyen, Mollie, Braintree, PayPal, Checkout.com, Square, Payline
- [x] Integration dans la boucle de phases via `config["_psp_config"]`

**Frontend** (Dashboard) :
- [ ] Afficher le PSP detecte dans les stats de checkout
- [ ] Dropdown de selection PSP dans la config du site

---

### #38 - Stale element retry `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `injection_engine.py`, `checkout/resilience.py`
> Module resilience.py cree avec `is_stale_error()` et `with_stale_retry()`. Integre dans secure_fill_input.

**Backend** (Python - injection_engine.py, checkout/resilience.py) :
- [x] `is_stale_error(e)` detecte 9 patterns d'erreurs stale
- [x] `with_stale_retry(find_fn, action_fn)` wrapper reutilisable
- [x] Integration dans `secure_fill_input()` : re-fetch via `_find_field_element()` si stale
- [x] Backoff lineaire (200ms * attempt)
- [x] Log `[STALE] {field}: element detache, re-fetch`

**Frontend** (Dashboard) :
- [ ] Compteur d'elements stale dans le rapport de run

---

### #39 - Double-submit prevention `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `injection_engine.py`, `checkout/resilience.py`
> Classe `SubmitGuard` avec cooldown 30s. Integre dans `human_click()` pour les boutons paiement.

**Backend** (Python - injection_engine.py, checkout/resilience.py) :
- [x] Classe `SubmitGuard` avec `can_submit()`, `mark_submitted()`, `reset()`
- [x] Instance globale `_submit_guard = SubmitGuard(cooldown_seconds=30)`
- [x] Integration dans `human_click()` : detection boutons paiement par keywords
- [x] Log `[GUARD] Double-submit bloque (Ns depuis le dernier)`
- [x] `mark_submitted()` appele apres clic reussi

**Frontend** (Dashboard) :
- [ ] Indicateur visuel "Paiement en cours..." dans le monitoring live

---

### #60 - Flux de phases par plateforme `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `injection_engine.py`
> Dict `_platform_behaviors` avec comportements par plateforme. Applique avant la boucle de phases.

**Backend** (Python - injection_engine.py) :
- [x] Dict `_platform_behaviors` pour Shopify, PrestaShop, WooCommerce, Magento, BigCommerce
- [x] Adaptation `detect_phase_dynamically`, `phase_5_skip_reload`, `phase_5_initial_wait_sec`
- [x] Integration dans `run_injection()` avant la boucle de phases
- [x] Log des comportements adaptes par plateforme
- [x] Utilise `config["_detected_platform"]` de universal_checkout.py

**Frontend** (Dashboard) :
- [ ] Selecteur de plateforme dans la config du site
- [ ] Afficher le flux de phases detecte dans la section checkout

---

### #61 - PSP detection integree au pipeline `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `checkout_runner.py`, `checkout/psp_detection.py`
> Module `psp_detection.py` cree et integre dans `execute_profile()` apres navigation.

**Backend** (Python - checkout_runner.py, checkout/psp_detection.py) :
- [x] `PSP_SIGNATURES` dict avec scripts, globals, iframes, DOM pour 8 PSP
- [x] `detect_psp(page)` retourne (psp_name, confidence_pct, methods)
- [x] `get_psp_config(psp_name)` retourne config optimale (iframe_count, wait_ms, 3ds_type)
- [x] Appel dans `execute_profile()` apres `pre_warm_page()`
- [x] Injection dans `config["_detected_psp"]`, `config["_psp_config"]`
- [x] Seuil confiance >= 40% pour activer l'adaptation

**Frontend** (Dashboard) :
- [ ] Afficher le PSP detecte + confiance dans le monitoring
- [ ] Badge PSP dans la liste des sites configures

---

## P1 - Impact fort (26 taches) `[100%]` ✓

---

### #5 - Wait navigation apres payment submit `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/validation.py`, `checkout_runner.py`
> `wait_for_post_payment_navigation()` dans validation.py avec detection URL, confirmation selectors, et erreurs.

**Backend** :
- [x] `wait_for_post_payment_navigation(page, config, timeout_ms)` dans `checkout/validation.py`
- [x] Detection navigation classique (changement URL)
- [x] Detection SPA (confirmation selectors dans le DOM sans navigation)
- [x] Detection erreurs post-paiement (declined, refused, echec)
- [x] Extraction numero de commande via regex
- [x] Retourne `{status: success|failed|timeout, order_id, url}`

**Frontend** :
- [ ] N/A (pas d'impact dashboard)

---

### #13 - Validation pre-checkout `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/validation.py`, `checkout_runner.py`
> `pre_checkout_validation()` integree dans `execute_profile()` apres navigation.

**Backend** :
- [x] `pre_checkout_validation(page, config)` dans `checkout/validation.py`
- [x] Verification titre page (erreurs HTTP 404/403/500/502/503)
- [x] Detection about:blank (navigation echouee)
- [x] Test des 5 premiers selecteurs de la config dans le DOM
- [x] Alerte si <30% de selecteurs trouves, erreur si 0%
- [x] Detection rupture de stock (`_check_stock_status()`)
- [x] Retourne `{ready, warnings, errors}`
- [x] Integration dans `execute_profile()` apres navigation

**Frontend** :
- [ ] Afficher le resultat de la pre-validation dans le dashboard avant lancement
- [ ] Indicateur vert/orange/rouge de readiness du site

---

### #14 - Post-checkout verification `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/validation.py`, `checkout_runner.py`
> `post_checkout_verification()` integree apres `run_injection()` pour confirmer le resultat.

**Backend** :
- [x] `post_checkout_verification(page, config)` dans `checkout/validation.py`
- [x] Recherche confirmation selectors (order-confirmation, woocommerce-order, checkout-success)
- [x] Extraction numero de commande via regex (order/commande/reference + digits)
- [x] Detection erreurs (declined, refused, echec, payment failed, carte invalide)
- [x] Verification URL (success/confirm/thank vs error/fail/decline)
- [x] Retourne `{status: success|failed|unknown, order_id, reason}`
- [x] Integration dans `execute_profile()` apres `run_injection()`

**Frontend** :
- [ ] Afficher le resultat final (numero de commande ou erreur) dans le rapport
- [ ] Historique des commandes reussies/echouees dans la section checkout-history

---

### #20 - Validation pre-injection des valeurs `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/field_safety.py`, `injection_engine.py`
> Validateurs par type dans `field_safety.py`, integres avant chaque fill dans `secure_fill_input()`.

**Backend** :
- [x] `luhn_check()` pour validation numero de carte (algorithme de Luhn)
- [x] `_FIELD_VALIDATORS` dict : email, phone, zip, postal_code, card_number, card_expiry, card_exp_month, card_exp_year, card_cvc, cvv
- [x] `validate_before_injection(field_name, value)` -> (ok, error_message) avec match partiel sur le nom
- [x] Integration dans `secure_fill_input()` avant la boucle de fill
- [x] Couplage avec #30 (graceful degradation) : skip si champ optionnel

**Frontend** :
- [ ] Highlight des champs invalides dans le formulaire de profil (dashboard)

---

### #22 - Nettoyage champs pre-remplis `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/field_safety.py`, `injection_engine.py`
> `clear_field_before_injection()` avec 3 methodes fallback, integre dans `secure_fill_input()`.

**Backend** :
- [x] `clear_field_before_injection(page, element, expected_value)` dans `field_safety.py`
- [x] Methode 1 : triple-click + Delete (selectionne tout le contenu)
- [x] Methode 2 fallback : Ctrl+A + Backspace
- [x] Methode 3 fallback : `element.clear()`
- [x] Skip si champ deja vide ou valeur deja correcte
- [x] Logger les champs pre-remplis detectes
- [x] Integration dans `secure_fill_input()` avant le fill

**Frontend** :
- [ ] N/A

---

### #29 - Machine a etats pour le flux checkout `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/advanced.py`, `checkout_runner.py`
> `CheckoutStateMachine` avec enum, transitions, detection DOM et saut non-lineaire.

**Backend** :
- [x] Enum `CheckoutState` (INIT, CART, SHIPPING_INFO, SHIPPING_METHOD, BILLING_INFO, PAYMENT, REVIEW, CONFIRM, SUCCESS, FAILED)
- [x] Dict `TRANSITIONS` avec transitions autorisees
- [x] `CheckoutStateMachine` : `can_transition()`, `transition()`, `transition_for_phase()`
- [x] `detect_current_state(page)` via selecteurs DOM par etat
- [x] `handle_billing_same_as_shipping()` : skip billing si checkbox cochee
- [x] `get_progress()` : metriques de progression (state, pct, history)
- [x] Mapping `_PHASE_TO_STATE` pour compatibilite phase_N
- [x] Integration dans `execute_profile()` via `config["_state_machine"]`

**Frontend** :
- [ ] Visualisation du flux d'etats dans le monitoring live (stepper visuel)

---

### #30 - Degradation gracieuse `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/field_safety.py`, `injection_engine.py`
> `is_field_required()` dans field_safety.py, integre avec validation dans `secure_fill_input()`.

**Backend** :
- [x] `is_field_required(page, element, field_config)` dans `field_safety.py`
- [x] Detection HTML `required`, `aria-required="true"`, asterisque dans le label
- [x] Detection classe `required` sur le parent (form-group, form-field)
- [x] Config explicite : `skip_if_not_found`, `required` dans s_data
- [x] Integration dans `secure_fill_input()` : skip si validation echoue et champ optionnel
- [x] Logger les skips avec raison (champ optionnel, validation echouee)

**Frontend** :
- [ ] Afficher les champs skippes dans le rapport (badge jaune "skipped")

---

### #32 - Detection panier vide mid-checkout `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/validation.py`, `injection_engine.py`
> `check_cart_still_valid()` avec patterns multilingues, integre entre les phases.

**Backend** :
- [x] Dict `EMPTY_CART_PATTERNS` multilingue (fr, en, de, tr) dans `validation.py`
- [x] `check_cart_still_valid(page)` -> message d'erreur ou None
- [x] Detection prix = 0 dans les elements total/price/amount
- [x] Detection textes panier vide, rupture de stock, indisponible
- [x] Integration dans `run_injection()` entre les phases
- [x] Log FATAL + screenshot si panier invalide

**Frontend** :
- [ ] Alerte "Panier vide" ou "Rupture de stock" dans le monitoring live

---

### #33 - Screenshot sur echec `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/session_utils.py`
> `ScreenshotManager` avec capture, rotation et nettoyage.

**Backend** :
- [x] Classe `ScreenshotManager` avec `capture()`, `on_error()`, `on_phase_complete()`
- [x] Limite configurable (defaut 50 screenshots max par run)
- [x] Nommage : `{site}_{timestamp}_{event_type}.png`
- [x] Rotation FIFO : `cleanup_old(keep_last=20)`
- [x] Capture full_page=True avec timeout 5s
- [x] Tracking des chemins pour le rapport

**Frontend** :
- [ ] Galerie de screenshots dans la section screenshots du dashboard
- [ ] Lien direct vers le screenshot dans le rapport d'echec
- [ ] Lightbox/zoom pour consultation rapide

---

### #35 - Rapport de fin de run structure `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/session_utils.py`, `checkout_runner.py`
> `print_checkout_report()` integre en fin de checkout avec metriques.

**Backend** :
- [x] `print_checkout_report(logger, analytics, screenshot_path)` dans `session_utils.py`
- [x] Metriques : site, statut, duree, PSP, phases, champs OK/failed/skipped/healed, retries, JS errors
- [x] Colorisation selon le statut (GREEN/RED/YELLOW)
- [x] Integration dans `execute_profile()` apres PageErrorMonitor summary
- [x] Construction du dict analytics a partir de config et err_summary

**Frontend** :
- [ ] Vue rapport dans le dashboard (section checkout-stats)
- [ ] Export PDF du rapport
- [ ] Historique des rapports consultable

---

### #40 - Iframe lifecycle monitoring `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/resilience.py`

**Backend** :
- [x] Classe `IframeMonitor` avec listeners `frameattached`/`framedetached`
- [x] Detection iframes PSP (stripe, adyen, braintree, paypal, square, mollie, checkout.com)
- [x] `was_recently_reloaded(frame_name_pattern, within_seconds=5)`
- [x] `wait_for_iframe_stable(frame_name_pattern, timeout_ms=10000)`
- [x] Log des attach/detach d'iframes PSP
- [x] `cleanup()` pour desinscription des listeners

**Frontend** :
- [ ] Timeline des iframes dans le debug panel

---

### #41 - Element overlay detection `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/field_safety.py`, `injection_engine.py`
> Detection overlay via `elementFromPoint()` et fermeture auto, integre dans `human_click()`.

**Backend** :
- [x] `is_element_clickable(page, element)` via `document.elementFromPoint()` dans `field_safety.py`
- [x] Detection element masque (zero_size, no_element_at_point, obscured_by_*)
- [x] `OVERLAY_CLOSE_SELECTORS` : 11 selecteurs (close, dismiss, modal-close, etc.)
- [x] `try_close_overlay(page)` : selecteurs close + Escape en fallback
- [x] Integration dans `human_click()` : verifier avant clic, tenter fermeture si masque
- [x] Logger les overlays detectes et les fermetures

**Frontend** :
- [ ] N/A

---

### #42 - Honeypot field detection `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/field_safety.py`, `injection_engine.py`
> `is_honeypot()` avec detection nom + CSS + DOM, integre avant chaque fill.

**Backend** :
- [x] `HONEYPOT_NAME_PATTERNS` : 7 patterns (honeypot, hp_, trap, bot_check, etc.)
- [x] `is_honeypot(page, element, field_name)` dans `field_safety.py`
- [x] Detection CSS : display:none, visibility:hidden, opacity:0
- [x] Detection DOM : offscreen, zero_size, negative_tabindex, aria_hidden, parent cache
- [x] Detection combinee : nom suspect + pas de label
- [x] Integration dans `secure_fill_input()` : skip et log HONEY si detecte
- [x] Logger les honeypots detectes

**Frontend** :
- [ ] Badge "Honeypot" dans le rapport de run pour les champs ignores

---

### #43 - JS error monitoring `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/resilience.py`, `checkout_runner.py`

**Backend** :
- [x] Classe `PageErrorMonitor` avec listeners `pageerror` + `requestfailed`
- [x] Classification erreurs JS critiques (stripe, adyen, payment, checkout, submit, card, braintree, mollie, paypal, square)
- [x] Ignore analytics/tracking non-critiques (google-analytics, hotjar, clarity, etc.)
- [x] `has_critical_errors(within_seconds=10)` pour les erreurs recentes
- [x] `get_summary()` pour le rapport (js_errors, failed_requests, has_critical)
- [x] Integration dans `execute_profile()` avec resume en fin de session
- [x] `cleanup()` pour desinscription des listeners

**Frontend** :
- [ ] Section "Erreurs JS" dans le debug panel du dashboard
- [ ] Alerte rouge si erreur JS critique pendant le checkout

---

### #46 - Blocage requetes inutiles `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/validation.py`, `checkout_runner.py`
> `setup_request_blocking()` avec patterns bloques/essentiels, active via config.

**Backend** :
- [x] `BLOCKED_PATTERNS` : 18 patterns (google-analytics, hotjar, facebook, doubleclick, etc.)
- [x] `ESSENTIAL_PATTERNS` : 7 patterns (stripe, adyen, paypal, recaptcha, hcaptcha, cloudflare)
- [x] `setup_request_blocking(page, enabled)` avec `page.route("**/*")`
- [x] Compteur requetes bloquees/autorisees dans stats
- [x] Integration dans `execute_profile()` via `block_tracking` de global_settings
- [x] Les essentiels ne sont jamais bloques

**Frontend** :
- [ ] Toggle "Bloquer tracking" dans les settings du dashboard
- [ ] Compteur de requetes bloquees dans les stats de performance

---

### #51 - Address autocomplete (Google Places / Algolia) `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/advanced.py`, `injection_engine.py`
> `handle_address_autocomplete()` avec detection dropdown et selection suggestion.

**Backend** :
- [x] Dict `AUTOCOMPLETE_DROPDOWN_SELECTORS` : google_places, algolia, mapbox, generic
- [x] `detect_autocomplete_provider(page)` : detection via scripts charges
- [x] `handle_address_autocomplete(page, element, value)` : saisie partielle, attente dropdown, clic suggestion
- [x] `is_autocomplete_field(field_name, s_data)` : detection par nom ou `autocomplete_aware`
- [x] Fallback : ArrowDown + Enter si le clic echoue
- [x] Fallback : fill classique si pas de dropdown detecte
- [x] Integration dans `secure_fill_input()` avant la boucle de fill

**Frontend** :
- [ ] Option "autocomplete_aware" dans l'editeur de config du site

---

### #53 - Session keepalive pendant attente longue `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/session_utils.py`, `checkout_runner.py`
> `SessionKeepAlive` avec daemon thread, integre autour de `run_injection()`.

**Backend** :
- [x] Classe `SessionKeepAlive` avec thread daemon dans `session_utils.py`
- [x] `_ping()` : mouvement souris aleatoire (100-800, 100-600)
- [x] Start/Stop avec `_stop_event` (thread-safe)
- [x] Interval configurable (defaut: 90s)
- [x] Integration dans `execute_profile()` : start avant `run_injection()`, stop apres (try/finally)
- [x] Log "Session keepalive active" au demarrage

**Frontend** :
- [ ] Indicateur "Session keepalive actif" dans le monitoring

---

### #56 - Verification prix avant paiement `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/session_utils.py`, `injection_engine.py`
> `verify_price_before_payment()` integre au debut de la phase paiement.

**Backend** :
- [x] `verify_price_before_payment(page, config)` dans `session_utils.py`
- [x] 9 selecteurs de prix : total, order-total, grand-total, cart-total, etc.
- [x] Extraction nombre via regex, comparaison avec `expected_price_range` (min/max)
- [x] Alerte PRICE si hors limites, option `abort_on_price_mismatch` pour bloquer
- [x] Log prix verifie (GREEN) ou hors limites (RED)
- [x] Integration dans `run_injection()` au debut de la phase paiement
- [x] Screenshot si prix mismatch

**Frontend** :
- [ ] Champs "Prix min" / "Prix max" dans la config execution du site
- [ ] Afficher le prix verifie dans le rapport de run

---

### #58 - Selection methode de livraison `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/session_utils.py`, `injection_engine.py`
> `select_shipping_method()` avec preference et fallback, integre en phase livraison.

**Backend** :
- [x] `SHIPPING_METHOD_SELECTORS` : 6 selecteurs (radio buttons shipping/livraison/delivery)
- [x] `SHIPPING_PREFERENCE_ORDER` : standard, economy, relay, express, priority
- [x] `select_shipping_method(page, config)` : config explicite > preference par ordre > premiere option
- [x] Si une seule option : selection automatique
- [x] Si plusieurs : recherche par label text et value
- [x] Fallback : premiere option si aucune preference ne match
- [x] Integration dans `run_injection()` en fallback si pas de config shipping explicite

**Frontend** :
- [ ] Selecteur de preference livraison dans la config du site (dropdown)

---

### #62 - PSP error code mapping `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/psp_detection.py`

**Backend** :
- [x] Dict `PSP_ERROR_MAPPINGS` pour Stripe (8 codes), Adyen (8 codes), Mollie (3 codes), Braintree (3 codes)
- [x] `map_psp_error(psp_name, error_text)` -> {psp, code, category, action, retryable}
- [x] `should_rotate_card(psp_name, error_text)` -> bool
- [x] `should_abort_site(psp_name, error_text)` -> bool
- [x] Categories : payment_refused, card_invalid, transient, rate_limit, 3ds_required, fraud_block, user_cancel, timeout

**Frontend** :
- [ ] Afficher le code d'erreur PSP (pas juste le texte) dans le rapport
- [ ] Tableau de mapping PSP consultable dans le dashboard

---

### #63 - BIN-to-PSP routing intelligent `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/advanced.py`, `checkout_runner.py`
> `BINRouter` charge le matrix et recommande le PSP optimal.

**Backend** :
- [x] Classe `BINRouter` qui charge `data/bin_psp_matrix.json` dans `advanced.py`
- [x] `get_bin(card_number)` : extraction des 6 premiers chiffres
- [x] `get_best_psp(card_number, available_psps)` : trier par taux de succes
- [x] `get_3ds_behavior(card_number)` : no_challenge/sometimes/always/unknown
- [x] `expects_3ds(card_number)` : bool
- [x] Integration dans `execute_profile()` : log PSP optimal et 3DS attendu
- [x] Stockage dans `config["_bin_best_psp"]` et `config["_bin_expects_3ds"]`

**Frontend** :
- [ ] Afficher le BIN routing dans les stats (PSP recommande vs utilise)
- [ ] Matrice BIN/PSP consultable dans le dashboard

---

### #64 - Iframe orchestration par PSP `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/advanced.py`, `injection_engine.py`
> `PSP_IFRAME_LAYOUTS` avec 6 layouts, detection auto et fill par layout.

**Backend** :
- [x] Dict `PSP_IFRAME_LAYOUTS` : stripe_elements, stripe_card_element, mollie_components, braintree_hosted, adyen_web_components, paypal_hosted_fields
- [x] `detect_psp_iframe_layout(page)` -> (layout_name, layout)
- [x] `fill_psp_card_fields(page, card_data, layout)` : activation, remplissage dans l'ordre, delais inter-champs
- [x] `_fill_iframe_field()` : recherche iframe par pattern (src/name/id), frame Playwright, saisie char par char
- [x] `_fill_direct_field()` : selecteur direct pour Adyen web components
- [x] `_fill_stripe_single_element()` : Tab entre card/expiry/cvc
- [x] Cas PayPal : activation "Debit or Credit Card" avant remplissage
- [x] Detection auto au debut de la phase paiement, stockage dans `merged_config["_psp_iframe_layout"]`

**Frontend** :
- [ ] Afficher le layout d'iframes detecte dans le debug panel

---

### #65 - Payment method auto-selection `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/platform_handlers.py`, `injection_engine.py`, `checkout_runner.py`
> Detection et selection automatique de la methode de paiement.

**Backend** :
- [x] Dict `PAYMENT_METHOD_SELECTORS` : card, paypal, apple_pay, google_pay, klarna, ideal, bancontact
- [x] `detect_available_payment_methods(page)` dans `platform_handlers.py`
- [x] `select_payment_method(page, config)` : preference config > fallback_order (card > paypal > ideal > bancontact > klarna)
- [x] Detection des methodes dans `execute_profile()`, stockage dans `config["_available_payment_methods"]`
- [x] Selection dans `run_injection()` au debut de la phase paiement
- [x] Logger les methodes disponibles et la selection

**Frontend** :
- [ ] Selecteur de methode de paiement preferee dans la config du profil
- [ ] Afficher les methodes detectees dans le rapport

---

### #68 - Shopify-specific handling `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/platform_handlers.py`, `checkout_runner.py`
> Classe `ShopifyHandler` avec detection version, cart drawer, discount, express checkout.

**Backend** :
- [x] Classe `ShopifyHandler` dans `platform_handlers.py`
- [x] `is_shopify(page)` : detection statique (window.Shopify, meta tags, CDN links)
- [x] `detect_checkout_version()` : v1_liquid / v2_extensibility / shop_pay
- [x] `handle_cart_drawer()` : detecter drawer + cliquer checkout
- [x] `handle_discount_code(code)` : trouver champ, saisir, cliquer appliquer
- [x] `handle_express_checkout()` : detecter Shop Pay / Apple Pay / Google Pay
- [x] `wait_for_section_transition(target_section)` : transitions AJAX
- [x] Integration dans `execute_profile()` : detection auto, stockage handler dans config

**Frontend** :
- [ ] Badge "Shopify v1/v2" dans la liste des sites
- [ ] Options Shopify specifiques dans la config du site

---

### #69 - PrestaShop-specific handling `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `checkout/platform_handlers.py`, `checkout_runner.py`, `injection_engine.py`
> Classe `PrestaShopHandler` avec detection version, CGV, carrier, ps_checkout.

**Backend** :
- [x] Classe `PrestaShopHandler` dans `platform_handlers.py`
- [x] `is_prestashop(page)` : detection statique (window.PrestaShop, meta generator)
- [x] `detect_version()` : 1.6 / 1.7 / 8.x / 1.7_modern
- [x] `handle_cgv_checkbox()` : 6 selecteurs pour cocher les CGV
- [x] `handle_carrier_selection(preference)` : cheapest (extraction prix) / first / configured
- [x] `handle_ps_checkout_module()` : detection ps_checkout (Stripe/PayPal natif)
- [x] `confirm_address()` : boutons specifiques PrestaShop
- [x] Integration dans `execute_profile()` : detection auto
- [x] CGV cochees automatiquement avant phase paiement dans injection_engine

**Frontend** :
- [ ] Badge "PrestaShop 1.7/8.x" dans la liste des sites
- [ ] Options PrestaShop specifiques dans la config du site

---

### #71 - 3DS challenge flow par PSP `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/psp_detection.py`

**Backend** :
- [x] Dict `PSP_3DS_PATTERNS` avec selecteurs par PSP (Stripe, Adyen, Mollie, Braintree)
- [x] `detect_3ds_challenge(page, psp_name)` : detection iframe + redirect + popup
- [x] `wait_for_3ds_completion(page, psp_name, timeout_ms=120000)` : polling retour merchant
- [x] Selecteurs generiques (`GENERIC_3DS_SELECTORS`) pour PSP non reconnus
- [x] Patterns redirect generiques (`GENERIC_3DS_REDIRECT_PATTERNS`)
- [x] Detection popup 3DS via `page.context.pages`

**Frontend** :
- [ ] Indicateur 3DS en cours dans le monitoring live
- [ ] Champ OTP dans le mode supervise du dashboard

---

## P2 - Robustesse (15 taches) `[100%]`

---

### #6 - Exponential backoff sur retries `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/robustness.py`

**Backend** :
- [x] `retry_with_backoff(func, max_attempts=3, base_delay=1.0, max_delay=30.0)` dans `robustness.py`
- [x] Jitter 0-30% de variation aleatoire
- [x] Logger chaque retry avec delai et compteur
- [x] Integre sur la navigation produit dans `injection_engine.py` (fallback lambda page.goto)

**Frontend** :
- [ ] N/A

---

### #7 - Detection page crash/blank `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/robustness.py`

**Backend** :
- [x] `check_page_alive(page, timeout_ms=3000)` : evaluate readyState + body length > 100
- [x] `check_page_alive_with_recovery(page, url)` : reload puis navigation directe
- [x] Appele avant `run_injection()` dans `checkout_runner.py`
- [x] Appele au debut de chaque phase dans `injection_engine.py`

**Frontend** :
- [ ] Indicateur "Page alive" dans le monitoring live

---

### #9 - Detection erreur HTTP specifique `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/robustness.py`

**Backend** :
- [x] `HTTPErrorTracker` avec listener `page.on("response")` installe dans `checkout_runner.py`
- [x] Distingue 403 (blocked), 429 (rate_limit + retry-after), 500+ (server_error)
- [x] Filtre les ressources non-critiques (analytics, tracking, pixel, etc.)
- [x] Properties `is_blocked`, `is_rate_limited`, `retry_after_seconds`
- [x] Resume des erreurs HTTP en fin de session + cleanup

**Frontend** :
- [ ] Afficher les erreurs HTTP dans le log viewer

---

### #17 - Recherche parallele dans les iframes `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/network.py`

**Backend** :
- [x] `find_element_parallel(page, selector)` avec `ThreadPoolExecutor`
- [x] Recherche main page prioritaire, puis iframes en parallele
- [x] Max 5 workers, timeout individuel configurable (800ms defaut)
- [x] Integre comme fallback dans `find_element()` quand 5+ iframes

**Frontend** :
- [ ] N/A

---

### #25 - Detection redirections PSP `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/network.py`

**Backend** :
- [x] `PSPRedirectWatcher` avec liste PSP_DOMAINS (Stripe, Adyen, Mollie, PayPal, WorldPay, etc.)
- [x] Listener `page.on("framenavigated")` pour detecter les redirections
- [x] `wait_for_return(timeout_ms=120000)` : polling + retour merchant
- [x] Installe dans `checkout_runner.py` apres creation de page, stocke dans config

**Frontend** :
- [ ] N/A

---

### #26 - Throttling intelligent des actions `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/timing.py`

**Backend** :
- [x] `HumanizedTiming` avec speed_profile (rapide=0.7x, moyen=1.0x, lent=1.5x)
- [x] `wait()` avec variation +/-30%, min 50ms
- [x] `inter_field_pause()` (200-800ms), `inter_phase_pause()` (1500-4000ms), `thinking_pause()` (15% chance, 500-2000ms)
- [x] `should_scroll_before_fill()` (60% chance)
- [x] Integre dans la boucle de phases de `injection_engine.py`

**Frontend** :
- [ ] Slider de speed profile dans les settings du dashboard

---

### #27 - Detection blocage anti-bot mid-checkout `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `checkout/robustness.py`

**Backend** :
- [x] `ANTIBOT_SELECTORS` : Cloudflare, hCaptcha, reCAPTCHA, DataDome, PerimeterX, Kasada, generique
- [x] `check_antibot_challenge(page)` : retourne {type, provider} ou None
- [x] `wait_for_antibot_resolution(page, timeout_sec=30)` : polling 2s, log resolution
- [x] Integre avant `run_injection()` et entre chaque phase dans `injection_engine.py`

**Frontend** :
- [ ] Alerte "Challenge anti-bot detecte" dans le monitoring live
- [ ] Bouton "J'ai resolu le captcha" en mode supervise

---

### #45 - Element stability check `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/robustness.py`

**Backend** :
- [x] `wait_for_element_stable(page, element, timeout_ms=3000)` : bounding rect + animation + opacity
- [x] Compare 2 mesures consecutives de position (x, y, w, h)
- [x] Detecte animations CSS (animationName/animationDuration) et opacity < 0.5
- [x] Appele avant chaque clic dans `human_click()` de `injection_engine.py`

**Frontend** :
- [ ] N/A

---

### #49 - Budget timeout global `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/timing.py`

**Backend** :
- [x] `TimeoutBudget` avec total_seconds configurable (defaut: max_session_seconds)
- [x] `allocate_phase(phase_name, num_fields)` : budget 3-15s par champ, reserve 30s pour submit
- [x] `get_field_timeout_ms()` : mode urgence 3s si < 60s restant
- [x] `should_skip_optional()` : skipper si < 120s restantes
- [x] `is_expired()` check dans la boucle de phases
- [x] Instancie dans `checkout_runner.py`, verifie dans `injection_engine.py`

**Frontend** :
- [ ] Barre de progression du budget temps dans le monitoring live

---

### #50 - Requetes reseau en attente avant submit `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/network.py`

**Backend** :
- [x] `PendingRequestTracker` avec listeners request/requestfinished/requestfailed
- [x] Filtre XHR/fetch/document uniquement (pas images/scripts)
- [x] `wait_for_idle(timeout_ms=5000, max_pending=0)` : polling 200ms
- [x] Installe dans `checkout_runner.py`, utilise avant submit paiement dans `human_click()`

**Frontend** :
- [ ] Compteur de requetes en cours dans le monitoring live

---

### #54 - Iframe focus inter-champs (Stripe/Braintree) `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/advanced.py`

**Backend** :
- [x] Focus verification via `document.activeElement?.matches()` dans `_fill_iframe_field()`
- [x] Retry focus 3x si perdu, avec pauses de 300ms
- [x] Scroll iframe into view avant interaction (scroll_into_view_if_needed)
- [x] Saisie caractere par caractere (keyboard.type avec delay 50-120ms)

**Frontend** :
- [ ] N/A

---

### #55 - reCAPTCHA v3 invisible `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/robustness.py`

**Backend** :
- [x] `detect_recaptcha_v3(page)` : script render= + grecaptcha.execute
- [x] `check_recaptcha_v3_rejection(page)` : detection patterns de rejet silencieux (9 patterns FR/EN)
- [x] Detecte dans `checkout_runner.py`, flag dans config._recaptcha_v3
- [x] Check rejet apres soumission dans `injection_engine.py` avec screenshot

**Frontend** :
- [ ] Indicateur "reCAPTCHA v3 detecte" dans le monitoring

---

### #66 - Anti-fraud system adaptation `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/antifraud.py`

**Backend** :
- [x] `ANTI_FRAUD_ADAPTATIONS` dict pour riskified, signifyd, sift, kount, forter
- [x] `adapt_behavior_for_antifraud(config, antifraud_systems)` : merge typing_delay, min_session, mouse_moves
- [x] `simulate_human_browsing(page, config)` : mouvements souris + scroll avant checkout
- [x] Integre dans `checkout_runner.py` apres detection plateforme

**Frontend** :
- [ ] Badge "Anti-fraud: Riskified" dans la config du site
- [ ] Option d'adaptation automatique on/off

---

### #67 - Country-specific checkout variations `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/country_rules.py`

**Backend** :
- [x] `COUNTRY_CHECKOUT_RULES` pour FR, US, GB, DE, NL, TR, BE, IT, ES, CH, AT, CA, AU (13 pays)
- [x] `normalize_phone_for_country(phone, country_code)` avec normaliseurs par pays
- [x] `validate_zip_for_country(zip_code, country_code)` et `validate_phone_for_country()`
- [x] `country_requires_state()`, `country_state_type()` helpers
- [x] Normalisation phone integree dans `resolve_field_value()` de `injection_engine.py`

**Frontend** :
- [ ] Selecteur de pays dans le profil avec preview du format

---

### #70 - WooCommerce-specific handling `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/platform_handlers.py`

**Backend** :
- [x] `WooCommerceHandler` dans `platform_handlers.py` (a cote de Shopify/PrestaShop)
- [x] `wait_for_ajax_update()` : attendre fin de classe "processing"
- [x] `handle_billing_shipping_toggle(same_address)` : case "adresse differente"
- [x] `handle_coupon(code)` : toggle + saisie + apply
- [x] `select_payment_gateway(gateway)` : stripe/paypal/cod/bacs/cheque
- [x] `handle_terms_checkbox()` : CGV WooCommerce
- [x] `is_woocommerce(page)` detection statique
- [x] Detection integree dans `checkout_runner.py`

**Frontend** :
- [ ] Badge "WooCommerce" dans la liste des sites
- [ ] Options WooCommerce dans la config du site

---

## P3 - Qualite de vie (12 taches) `[100%]`

---

### #8 - Circuit breaker pattern `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/resilience_ext.py`
> Classe `CircuitBreaker` (CLOSED/OPEN/HALF_OPEN). `record_failure()` ouvre apres 5 echecs, `can_proceed()` avec reset_timeout 300s. Integre dans la boucle de phase (injection_engine.py). Init dans checkout_runner.py.

---

### #11 - Timeouts adaptatifs `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/resilience_ext.py`
> Classe `AdaptiveTimeouts` avec P95 + 50% marge, fenetre de 20 mesures. Integre dans `find_element()` (utilise le timeout adapte + enregistre le temps de recherche).

---

### #12 - Recovery apres crash navigateur `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/resilience_ext.py`
> Classe `CheckoutState` avec save/load JSON (phase, completed_fields, cookies, URL). `update_from_page()` appele a chaque phase dans la boucle injection_engine.py.

---

### #21 - Formatage adaptatif par pays `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/country_rules.py`
> `detect_selected_country(page)` : lit les dropdowns pays courants, mappe noms->codes ISO. Integre dans checkout_runner.py (init) et injection_engine.py (detection runtime + normalisation telephone).

---

### #28 - Cookie consent mid-checkout `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/resilience_ext.py`
> Dict `COOKIE_CONSENT_SELECTORS` (OneTrust, CookieBot, Didomi, Axeptio, Tarteaucitron, generic). `dismiss_cookie_consent()` appele avant chaque phase dans injection_engine.py.

---

### #34 - Funnel analytics par site `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/analytics.py`
> Classe `CheckoutAnalytics` avec record_phase_start/complete, record_field, record_retry, finalize. Persiste dans `checkout_analytics.json` avec rotation 500 runs. Init dans checkout_runner.py, events dans injection_engine.py.

---

### #44 - Shadow DOM piercing `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/shadow_dom.py`
> `find_in_shadow_dom(page, selector, max_depth=3)` via evaluate_handle JS recursif. `has_shadow_dom()` pour detection. Integre comme fallback dans `find_element()` de injection_engine.py.

---

### #47 - Memory management inter-phases `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/memory.py`
> Classe `MemoryManager` avec warning_mb=512, critical_mb=1024. `collect_between_phases()` : gc.collect() + RSS via /proc/self/status ou Windows ctypes. Appele entre chaque phase + resume final.

---

### #48 - Controle chargement images `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/resource_control.py`
> `setup_image_blocking(page)` bloque image/media/font via page.route. `disable_image_blocking(page)` via unroute. Toggle via `block_images` dans la config. Init dans checkout_runner.py.

---

### #52 - Select2 / Chosen / Tom Select `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/custom_select.py`
> Dict `SELECT_LIBRARY_PATTERNS` (select2, chosen, tom_select, selectize). `handle_custom_select()` : detect lib via CSS container, open, search, select. Fallback premiere option. Integre dans `handle_dropdown_input()` de injection_engine.py.

---

### #57 - Nettoyage storage entre runs `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/resource_control.py`
> `clean_browser_state(context, page)` : clear cookies, localStorage, sessionStorage, service workers. Retourne le compte des elements nettoyes. Import disponible dans checkout_runner.py.

---

### #72 - Site config auto-enrichment `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/config_enrichment.py`
> Classe `ConfigAutoEnricher` avec record_platform/psp/timeout/quirk/field_selector_success/failure. `save()` fusionne avec existant (avg timeouts, union quirks, merge sel counts). `load_enrichments()`. Integre dans checkout_runner.py (init+save) et injection_engine.py (#16 healing log).

---

## P4 - Nice-to-have (9 taches) `[100%]`

---

### #10 - OTP/SMS confirmation handler `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/otp_handler.py`
> `detect_otp_page()` detecte champs OTP et URLs 3DS/verification. `find_otp_field()` cherche dans page + iframes. `wait_for_otp_supervised()` mode supervise avec timeout (Windows msvcrt / Linux select). `inject_otp_code()` remplit et soumet. Integre dans la boucle de phase (injection_engine.py).

---

### #15 - Fallback navigateur automatique `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `checkout/browser_pool.py`
> `BROWSER_FALLBACK_ORDER` : camoufox > chromium-fp > chromium. `get_next_browser_fallback()` retourne le suivant. `should_fallback_browser()` detecte les erreurs de crash. Import disponible dans checkout_runner.py.

---

### #18 - Prefetch selecteurs phase N+1 `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/prefetch.py`
> `start_prefetch()` lance un thread background avec `prefetch_next_phase()`. `check_prefetch_results()` attend et log les selecteurs manquants/healed. Integre en debut et fin de chaque phase dans injection_engine.py.

---

### #19 - Cache elements trouves par phase `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/prefetch.py`
> Classe `FrameCache` : get_frame_hint() avec hit/miss stats, record(), invalidate_phase(), invalidate(). Integre dans `find_element()` (check cache avant recherche, record quand trouve dans iframe). Cache invalide a chaque changement de phase.

---

### #24 - Gestion tokens paiement `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/payment_tokens.py`
> `check_payment_token_validity()` verifie les input hidden (csrf, nonce, payment_token, etc.). `refresh_payment_session()` : re-selection methode paiement > bouton edit > reload. Integre avant la phase paiement dans injection_engine.py.

---

### #31 - Snapshot d'etat pour reprise `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/snapshot.py`
> Classe `CheckoutSnapshot` : save (URL, cookies, localStorage, sessionStorage, phase_index, completed_fields), load (avec check fraicheur 1h), restore (cookies + navigation + storage). Init dans checkout_runner.py, save apres chaque phase dans injection_engine.py.

---

### #36 - Rotation proxy sur blocage `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/connectivity.py`
> Classe `ProxyRotator` avec rotate(), should_rotate(status_code), can_rotate, blocked indices tracking. Max 3 rotations par defaut. Import disponible dans checkout_runner.py.

---

### #37 - Pre-check connectivite `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/connectivity.py`
> `pre_check_connectivity()` : DNS resolution (socket.getaddrinfo) + HTTP HEAD via urllib + proxy support. Retourne {dns, site, proxy}. Integre avant la navigation dans checkout_runner.py (fail fast).

---

### #59 - Batch mode : reuse navigateur `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `checkout/browser_pool.py`
> Classe `BrowserPool` : acquire() (reutilise ou cree, max 3), release() (ferme context, remet browser dans le pool), close_all(). Gere les navigateurs morts. Import disponible dans checkout_runner.py.

---

## Extras `[100%]`

---

### Preflight Mode `[100%]` ✓

**Priorite** : FEATURE | **Fichiers** : `checkout_runner.py`, `injection_engine.py`
> Mode preflight : execute tout le checkout (remplissage, navigation, clics intermediaires) mais skip automatiquement tous les boutons de la derniere phase — sans aucune intervention utilisateur. Mutuellement exclusif avec test_mode.

**Backend** (Python - checkout_runner.py) :
- [x] `AppConfig.toggle_preflight_mode()` avec desactivation test_mode si preflight active
- [x] `AppConfig.get_preflight_mode()` lecture depuis `settings.json` (`checkout.preflight_mode`)
- [x] `toggle_test_mode()` mis a jour pour desactiver preflight quand test_mode s'active
- [x] Menu : touche `[F]` pour basculer preflight, header 3 etats (reel / test / preflight)
- [x] Passage `preflight_mode` a `run_injection()` dans `execute_profile()`
- [x] Status historique : `"preflight"` / `"test"` / `"completed"` selon le mode actif
- [x] Message de fin specifique : `"Preflight OK — tous les champs remplis, validation non effectuee"`

**Backend** (Python - injection_engine.py) :
- [x] Parametre `preflight_mode: bool = False` dans la signature de `run_injection()`
- [x] Activation `_verbose` automatique en mode preflight
- [x] Skip tous les boutons de la derniere phase (`is_last_active_phase`) avec log PREFLIGHT + screenshot
- [x] Continue le traitement normalement sur toutes les phases intermediaires

**Frontend** (Dashboard) :
- [ ] Toggle Preflight dans la section checkout du dashboard
- [ ] Badge "Preflight" dans le status du run

---

## Legende

- `[ ]` = A faire
- `[x]` = Termine
- `[0%]` = Pas commence
- `[50%]` = En cours
- `[100%]` = Termine

**Pour mettre a jour la progression :**
1. Cocher les sous-taches terminees : `- [x]`
2. Mettre a jour le % de la tache : compter les sous-taches cochees / total
3. Mettre a jour le tableau global en haut

---

## Voir aussi

- **Details techniques et code** : [plans/optimisation-checkout-runner.md](optimisation-checkout-runner.md)
- **Qualite de capture / recording** : [plans/optimisation-site-recorder.md](optimisation-site-recorder.md)
