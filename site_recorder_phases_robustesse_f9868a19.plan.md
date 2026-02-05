---
name: Site recorder phases robustesse
overview: Plan complet pour générer des site.json les plus complets, performants et fonctionnels possibles. Couvre chargement/vérification des phases, contrôle des champs, captures d'écran, phase paiement, templates plateformes, data/, scripts src/, site_configs, profils, priorité sélecteurs, résilience, validation, config_version, rapport diagnostic, iframes, script santé, délais humains, complétude des blocs, field_transforms/error_handlers/pre_purchase_wait/challenge_detection, champs avancés sélecteurs, optimisation performance, gestion erreurs, checklist qualité, bannières cookies, champs autocomplete, mode mobile, codes promo, compatibilité profil/site, backup/historique, diff/merge, environnements test/prod, troubleshooting détaillé, détection changements de site, schéma JSON, tests automatisés/CI, CLI unifié, fusion sessions, mode debug, préservation commentaires, validation URLs/domaines, templates minimale, export multi-format, métriques/statistiques, notifications/alertes, i18n, session persistence, queue management, proxy management, caching, template inheritance, product availability monitoring, price/stock verification, cart quantity management, order confirmation parsing, receipt/invoice handling, account creation/login, gift options, shipping estimate verification, tax handling, plugin system, conditional logic avancée, API REST, dashboard/web UI, documentation auto-générée, performance profiling, memory/resource monitoring, dependency management, payment gateway detection, multi-language checkout, address validation, rate limiting/délais aléatoires, fallback navigateur, cohérence fingerprint, audit trail, log rotation, enregistrement vidéo, planification/cron, retry autre profil, multi-région, webhook callbacks, rate limiting API, health check endpoint, A/B testing configs, rapport dry-run détaillé, config diff en CI, accessibilité a11y, cookie consent par site, test sélecteurs à la demande, score robustesse sélecteurs, config lint, détection code mort, détection doublons, wizard config, script migration config, overlay config, variables d'environnement, suggestion sélecteurs, validation config vs site en direct, comparaison screenshots, rollback phase, solveurs CAPTCHA, backup/restauration profils, multi-comptes par site, mock requêtes réseau, mode offline partiel, télémétrie optionnelle, packaging/déploiement, modes de checkout et méthodes de paiement (guest/compte/PayPal/Shop Pay/autres), achat à date précise et dès disponibilité (schedule, pre_purchase_wait), architecture add-ons (fonctionnalités optionnelles en add-ons pour base légère).
todos: []
isProject: false
---

# Plan : Robustesse des phases et génération JSON site

## Priorisation

- **À faire en premier** : **base minimum** (Phase 1) — 26 étapes dans le core : chargement/vérification des phases, contrôle des champs, captures d’écran, phase paiement, génération site.json, interactions, optimisation Playwright/Camoufox, recorder, templates plateformes, complétude des blocs, field_transforms/error_handlers/pre_purchase_wait/challenge_detection, sélecteurs avancés, performance, gestion erreurs, checklist qualité, modes checkout, schedule/pre_purchase_wait, **architecture add-ons** (répertoire, hooks, chargement dynamique).
- **Ensuite** : **tout le reste en add-ons** (Phase 2+) — sections 11–18, 21, 24, 27, 29–30, 37–120 implémentées uniquement sous forme d’add-ons dans `addons/` (voir section 123 et tableau « Phase 1 – Base minimum » plus bas).

---

## Contexte actuel

- **Site recorder** (`[src/site_recorder.py](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\src\site_recorder.py)`) : enregistre les actions manuelles, génère le site config via `auto_to_site_config`.
- **Injection engine** (`[src/injection_engine.py](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\src\injection_engine.py)`) : exécute le checkout avec phases, `wait_for_phase_elements_ready`, `verify_and_retry_phase`, `take_process_screenshot`.
- **Documentations** : `[docs/guide.md](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\docs\guide.md)`, `[docs/optimisations_playwright.md](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\docs\optimisations_playwright.md)`, `[docs/structure.md](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\docs\structure.md)`.

---

## 1. Chargement de phase (toutes phases, y compris phase 1)

**Objectif** : garantir que la page est chargée et que les éléments à remplir/cliquer sont présents avant toute action.

**Modifications dans `injection_engine.py**` :


| Étape              | Action actuelle                                              | Renforcement proposé                                                                                                                    |
| ------------------ | ------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------- |
| Avant toute phase  | `wait_for_phase_elements_ready` (timeout + reload si besoin) | Ajouter `page.wait_for_load_state("load")` ou `domcontentloaded` avant l'attente des éléments, pour toutes les phases y compris phase 1 |
| Détection éléments | Vérification par sélecteurs des steps de la phase            | S'appuyer sur `_check_phase_elements_exist` avec `min_visible` configurable via `execution_settings`                                    |


**Référence doc** : `optimisations_playwright.md` – privilégier `wait_for_load_state` et `wait_for_selector` plutôt que `wait_for_timeout`.

**Fichiers** :

- `[injection_engine.py](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\src\injection_engine.py)` (bloc ~lignes 4096-4136)
- `[checkout_phases.py](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\src\checkout_phases.py)` – pas de changement fonctionnel, utilisation des helpers existants

---

## 2. Contrôle de tous les champs avant validation de phase (3 tentatives max)

**Objectif** : avant de valider chaque phase, contrôler **tous les champs** de la phase. Si un champ est incorrect, le corriger, revérifier, et répéter jusqu'à **3 fois** avant d'abandonner.

**État actuel** : `verify_and_retry_phase` (lignes 3030-3230) vérifie les champs remplis et les checkboxes, corrige les erreurs, et boucle jusqu'à `max_retries` (défaut 3 via `field_max_attempts`).

**Modifications** :

1. Étendre la liste des champs à vérifier : tous les steps non-bouton de la phase (input/dropdown/checkbox), pas uniquement filled_fields_in_phase.
2. Garantir retry.field_max_attempts = 3 par défaut.
3. Ordre : exécution steps → verify_and_retry_phase (max 3 fois) → screenshot phase → clics boutons fin de phase.

**Règles à appliquer** : (1) Contrôle de tous les champs (steps non-bouton) ; (2) Champ incorrect → corriger via secure_fill_input/fill_iframe_input/human_click ; (3) Revérifier après correction ; (4) 3 tentatives max avant abandon. Étendre `filled_fields` à tous les steps de type input/dropdown/checkbox de la phase. Garantir `field_max_attempts` = 3 par défaut.

---

## 3. Capture d'écran avant validation de fin de phase

**Objectif** : prise de capture d'écran avant de valider la fin de phase (avant clic sur le bouton de transition).

**État actuel** : `take_process_screenshot(page, pm, site_name, phase, logger, merged_config)` est appelé à la ligne 4513, **après** `verify_and_retry_phase` et **avant** les clics sur les boutons de fin de phase. C'est déjà conforme à « avant de valider la fin de phase ».

**Actions** :

- Conserver l’ordre actuel.
- Documenter dans `guide.md` que la capture est prise après vérification et avant les boutons de transition.

---

## 4. Phase de paiement – logique spécifique

**Objectif** : appliquer une logique dédiée à la phase paiement, conforme à la doc.

**Éléments déjà en place** :

- `phase_5_ready_timeout_ms`, `phase_5_iframe_wait_selector`, `phase_5_skip_reload`, `phase_5_initial_wait_sec`
- `get_payment_method_for_phase` pour récupérer les steps du paiement
- Attente iframe avant remplissage (Mollie, Payline, Stripe)
- Gestion `fill_iframe_input` pour champs en iframe

**Modifications proposées** :

1. **Documentation** : créer ou enrichir une section « Phase paiement » dans `guide.md` décrivant :
  - Comportement attendu (attente iframe, pas de reload si chargement asynchrone)
  - Paramètres `phase_5_*` et leur usage
  - Types d’interaction : `button`, `input`, `dropdown_paytr`, iframe
2. **Logique** : centraliser la détection de phase paiement (`phase in ("phase_5", "phase_payment")` ou `payment_method is not None`) et appliquer systématiquement :
  - Attente iframe si `phase_5_iframe_wait_selector` est défini
  - Sinon `phase_5_initial_wait_sec` si défini
  - Pas de reload si `phase_5_skip_reload` est true
3. **Configs générées** : dans `auto_to_site_config.py`, inclure par défaut les clés `phase_5_*` dans `execution_settings` pour les sites avec phase paiement.

---

## 5. Phase finale (après paiement) – capture confirmation

**Objectif** : après chargement de la page de confirmation, prendre une capture d’écran.

**État actuel** :

- `_wait_for_final_page` attend les `confirmation_selectors` ou un délai fixe
- `take_process_screenshot(page, pm, site_name, "process_completed", ...)` est appelé après

**Améliorations** :

1. **Attente robuste** : dans `_wait_for_final_page`, attendre explicitement qu’au moins un `confirmation_selector` soit visible avant de considérer la page chargée (déjà partiel, à rendre systématique).
2. **Screenshot** : garder la capture `process_completed` après confirmation, et documenter qu’il s’agit de la capture « page de confirmation ».

**Fichiers** : `injection_engine.py` (~lignes 3241-3290, 4609-4614).

---

## 6. Application à tous les JSON sites générés

**Objectif** : que chaque JSON généré par `auto_to_site_config` embarque les paramètres nécessaires.

**Modifications dans `[auto_to_site_config.py](c:\Users\julie\Desktop\Partage\Camoufox_Optimizer\src\auto_to_site_config.py)**` :

1. `**get_default_values**` (lignes 187-250) : s’assurer que les valeurs par défaut incluent :
  - `phase_ready_timeout_ms`, `phase_element_wait_ms`
  - `final_phase_wait` avec `confirmation_selectors` génériques
  - `phase_5_ready_timeout_ms`, `phase_5_iframe_wait_selector` (optionnels, selon détection de phase paiement)
2. `**generate_site_config**` : toujours produire une section `execution_settings` complète, y compris pour les nouveaux sites.
3. **Template par site** : lors de la détection d’une phase paiement (Payline, Mollie, Stripe, PayTR, etc.), ajouter automatiquement les paramètres `phase_5_*` pertinents.

---

## 7. Modes de remplissage et types d’interaction

**Référence** : `guide.md` (typing_behavior, click_behavior), `optimisations_playwright.md` (locators, évitement de wait_for_timeout).

**Comportement actuel** :

- **Remplissage** : `human_fill` utilise `press_sequentially` (typing caractère par caractère) avec délais issus de `typing_behavior`.
- **Clics** : `human_click` utilise scroll, `_click_or_tap` (tap si mobile).
- **Types** : `interaction` = `input`, `button`, `dropdown`, `dropdown_paytr` selon le type d’élément.

**Actions** :

1. **Documentation** : dans `guide.md`, ajouter une section « Modes de remplissage et interaction » qui décrit :
  - `input` : typing via `press_sequentially`
  - `button` : clic/tap
  - `dropdown` / `dropdown_paytr` : ouverture + recherche + sélection
  - Profil mobile : utilisation de tap au lieu de click
2. `**auto_to_site_config**` : s’assurer que `detect_interaction_type` et `INTERACTION_MAP` produisent des valeurs alignées avec la doc (déjà cohérents, à vérifier).
3. **Configs** : les JSON générés doivent toujours définir `interaction` pour chaque sélecteur (déjà le cas via `generate_selector_config`).

---

## 8. Optimisation génération JSON (Camoufox + Playwright)

**Objectif** : appliquer les bonnes pratiques des documentations [Camoufox](https://camoufox.com/python/usage) et [Playwright](https://playwright.dev/docs/best-practices) pour optimiser les JSON sites générés par `auto_to_site_config`.

### 8.1 Playwright – Locators et sélecteurs

**Doc Playwright** : privilégier les locators user-facing plutôt que les sélecteurs CSS fragiles.


| Priorité | Type                 | Usage dans `generate_selector_config`                                           | Injection engine             |
| -------- | -------------------- | ------------------------------------------------------------------------------- | ---------------------------- |
| 1        | `data-testid`        | Si `element_testid` ou `data-testid` détecté → `[data-testid="x"]` en premier   | page.locator() accepte       |
| 2        | `get_by_label`       | Si `field_label` présent → `label:has-text('X') + input` ou `input[aria-label]` | Enrichir selector_alt        |
| 3        | `get_by_placeholder` | Si `placeholder` → `input[placeholder*='X']` en alternative                     | Déjà partiel (alternatives)  |
| 4        | `get_by_role`        | Boutons : `button:has-text("X")` préféré aux classes génériques                 | Déjà pour boutons génériques |
| 5        | CSS fallback         | `#id`, `[name=]`, `.class`                                                      | Comportement actuel          |


**Modifications dans `auto_to_site_config.py**` :

- Détecter `data-testid` / `element_testid` dans les événements enregistrés et le mettre en priorité dans les alternatives.
- Enrichir `selector_alt` avec `label:has-text(...)+input`, `input[placeholder*='...']`, `[aria-label='...']` quand disponibles.
- Éviter les chaînes CSS profondes (nth-child, div > div > ...) – préférer ID, name, aria-label.

### 8.2 Playwright – Attentes

**Doc** : éviter `wait_for_timeout`, privilégier `wait_for_load_state` et `wait_for_selector` avec `state`.


| Paramètre JSON           | Valeur recommandée                                  | Source                        |
| ------------------------ | --------------------------------------------------- | ----------------------------- |
| `phase_ready_timeout_ms` | 4000–15000 selon site                               | execution_settings            |
| `phase_element_wait_ms`  | 800                                                 | timeouts                      |
| `wait_for_load_state`    | `domcontentloaded` ou `load` avant attente éléments | injection_engine              |
| `state` pour wait        | `visible` ou `attached`                             | Playwright locator.wait_for() |


**Dans `get_default_values**` : inclure `phase_element_wait_ms`, documenter les timeouts.

### 8.3 Camoufox – Options navigateur

**Doc Camoufox** : options applicables aux configs ou au launcher.


| Option                | Description                                                  | Usage dans JSON / config                                |
| --------------------- | ------------------------------------------------------------ | ------------------------------------------------------- |
| `block_images`        | Bloque requêtes images (économie proxy)                      | `browser.block_images` dans app_config ou site override |
| `humanize`            | Mouvement souris humanisé                                    | Déjà dans human_behavior                                |
| `headless`            | Sans interface                                               | Option launcher                                         |
| `disable_coop`        | Permet clics dans iframes cross-origin (Turnstile, paiement) | À ajouter si iframe paiement échoue au clic             |
| `wait_for_load_state` | `domcontentloaded`, `networkidle`                            | injection_engine                                        |


**Modifications** :

- Documenter `disable_coop: true` dans `guide.md` pour les sites avec iframes paiement (Mollie, Stripe, Cloudflare Turnstile).
- Si génération détecte phase paiement avec iframe, suggérer `disable_coop` dans les commentaires du JSON.

### 8.4 Synthèse des champs à générer par défaut

Dans `get_default_values` et `generate_site_config`, garantir :

```
execution_settings: {
  phase_ready_timeout_ms: 6000,
  phase_element_wait_ms: 800,
  phase_5_ready_timeout_ms: 18000,
  final_phase_wait: { enabled, wait_seconds, confirmation_selectors },
  ...
}
retry: { field_max_attempts: 3, phase_max_attempts: 3, ... }
```

Et pour chaque sélecteur généré : `selector` prioritaire + `selector_alt` avec alternatives user-facing (label, placeholder, testid) quand disponibles.

---

## 9. Améliorations site_recorder et chaîne de génération site.json

**Objectif** : optimiser site_recorder.py et tous les fichiers liés à la génération du site.json, en s'appuyant sur les documentations Camoufox et Playwright.

### 9.1 site_recorder.py


| Amélioration                               | Référence doc | Détail                                                                                                                                                 |
| ------------------------------------------ | ------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Attente page chargée                       | Playwright    | Avant d'injecter le recorder, appeler `page.wait_for_load_state("domcontentloaded")` pour garantir que le DOM est prêt (éviter capture sur page vide). |
| Camoufox humanize                          | Camoufox      | Activer `humanize=True` lors du lancement Camoufox pour enregistrement réaliste (mouvement souris similaire au checkout réel).                         |
| Option Camoufox par défaut                 | Camoufox      | Le checkout utilise Camoufox ; enregistrer avec Camoufox assure cohérence (même moteur, mêmes comportements).                                          |
| Données enrichies vers auto_to_site_config | -             | S'assurer que `generate_site_config_from_session` transmet tous les champs utiles (events complets avec element_testid, field_label, etc.).            |


### 9.2 recorder_script.py (injection JS)


| Amélioration                 | Référence doc           | Détail                                                                                                                                                                               |
| ---------------------------- | ----------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Champs explicites Playwright | Playwright Locators     | Ajouter `element_testid`, `element_placeholder` et `field_label` comme champs explicites dans tous les événements (click, input, change), pas uniquement dans selector_alternatives. |
| Priorité data-testid         | Playwright              | Mettre `[data-testid="x"]` en tête des alternatives quand présent (meilleure résilience selon la doc).                                                                               |
| Champ field_label            | Playwright get_by_label | Pour les inputs, récupérer le texte du label associé (`label[for=id]` ou parent `<label>`) pour générer des sélecteurs type `label:has-text()+input`.                                |
| Role implicite               | Playwright get_by_role  | Capturer `element_role` (déjà partiel) ; si absent, déduire role depuis tag (button→button, input[type=checkbox]→checkbox).                                                          |


### 9.3 session_to_auto.py


| Amélioration                | Détail                                                                                                       |
| --------------------------- | ------------------------------------------------------------------------------------------------------------ |
| Préserver champs Playwright | Conserver `element_testid`, `element_placeholder`, `field_label` lors du filtrage/dédoublonnage.             |
| extract_best_selector       | Prioriser `[data-testid="x"]` quand disponible ; puis `[name=]` pour formulaires.                            |
| Déduplication               | Garder le premier événement quand doublons ; préférer les événements avec selector_alternatives plus riches. |


### 9.4 auto_to_site_config.py (en lien avec section 8)


| Amélioration                 | Détail                                                                                                                |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| Utiliser element_testid      | Si `event.get("element_testid")` présent, mettre `[data-testid="x"]` en primary selector ou en tête des alternatives. |
| Utiliser field_label         | Si `field_label` présent, ajouter `label:has-text("X") + input` dans selector_alt.                                    |
| Utiliser element_placeholder | Si `element_placeholder` présent, ajouter `input[placeholder*="X"]` dans selector_alt.                                |


### 9.5 Chaîne de données (flux)

```
site_recorder (Camoufox/Chromium)
    → recorder_script.js (capture events avec element_testid, field_label, placeholder)
    → session.json (events complets)
    → generate_site_config_from_session OU session_to_auto → auto_to_site_config
    → site_config.json (sélecteurs optimisés Playwright)
```

**Fichiers concernés** : `site_recorder.py`, `recorder_script.py`, `session_to_auto.py`, `auto_to_site_config.py`.

---

## 10. Templates par plateforme e-commerce (site.json cohérent et fonctionnel)

**Objectif** : s'appuyer sur les documentations et structures connues des principales plateformes e-commerce pour générer un site.json le plus cohérent et fonctionnel possible par plateforme.

### 10.1 Plateformes ciblées


| Plateforme                                                                                                                       | Référence doc                                   | Priorité                                 |
| -------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------- | ---------------------------------------- |
| PrestaShop                                                                                                                       | devdocs.prestashop-project.org, ps_checkout     | Déjà partiellement supporté (#f-{name}_) |
| Shopify                                                                                                                          | shopify.dev, checkout.liquid                    | norev = Shopify                          |
| WooCommerce                                                                                                                      | developer.woocommerce.com, woocommerce-checkout | Tier 1                                   |
| BigCommerce                                                                                                                      | developer.bigcommerce.com                       | Tier 1                                   |
| Adobe Commerce (Magento)                                                                                                         | developer.adobe.com                             | Tier 1                                   |
| Wix eCommerce                                                                                                                    | developers.wix.com                              | Tier 2                                   |
| Big Cartel, Ecwid, Gumroad, Kajabi, SamCart, Snipcart, Squarespace, Teachable, Thinkific, Volusion, VTEX, X-Cart, Zen Cart, etc. | Docs officielles                                | Extensible                               |


### 10.2 Détection de plateforme

**Méthodes** (à implémenter dans `auto_to_site_config.py` ou module dédié) :


| Méthode      | Exemple                                                                       |
| ------------ | ----------------------------------------------------------------------------- |
| URL patterns | `/commande` (PrestaShop FR), `/cart`, `/checkout` (Shopify), `/panier`        |
| Meta tags    | `generator` content (PrestaShop, WooCommerce, Shopify)                        |
| Cookies      | `PrestaShop-*`, `woocommerce_*`, `_shopify_*`                                 |
| DOM markers  | `#checkout`, `.woocommerce-checkout`, `[data-shopify-checkout]`, `.blockcart` |
| Scripts/IDs  | `prestashop`, `Shopify.theme`, `wc_add_to_cart_params`                        |


**Fonction** : `detect_ecommerce_platform(session_data: dict, start_url: str, events: list) -> str | None`  
Retourne `"prestashop"`, `"shopify"`, `"woocommerce"`, etc. ou `None`.

### 10.3 Templates par plateforme (cart_verification, selectors)

**PrestaShop** (déjà en partie dans otto-models, injection_engine) :

- IDs formulaires : `#f-{fieldname}_{id}` → `input[id^='f-{fieldname}']`, `input[name='{fieldname}']`
- Cart : `cart_item_container`: `.cart-item, tr.cart-line, .product-line`, `cart_drawer`: `#blockcart-modal`, `add_to_cart`: `button[data-button-action='add-to-cart']`, `proceed`: `div.cart-detailed-actions a.btn`
- Payment : `#payment-confirmation button`, `#js-payment-confirmation`

**Shopify** (norev) :

- Cart : `form[action*='/cart']`, `.cart-item`, `.cart__item`, `#CartDrawer`, `cart_item_link`: `a[href*='/products/']`
- Add to cart : `button[name='add']`, `[data-add-to-cart]`
- Checkout : URL `/checkout` (souvent redirection externe)
- Confirmation : `[class*='order-confirmation']`, `[class*='thank-you']`

**WooCommerce** :

- Cart : `.woocommerce-cart-form`, `.cart_item`, `.cart_item a`, `remove_item`: `.remove`
- Add to cart : `button[name='add-to-cart']`, `.single_add_to_cart_button`
- Checkout : `.woocommerce-checkout`, `#order_review`
- Confirmation : `.woocommerce-order`, `.order-received`

**BigCommerce** :

- Cart : `.cart-item`, `#cart`, `.line-item`
- Checkout : `.checkout-form`, `#checkout`

**Magento / Adobe Commerce** :

- Cart : `.cart.table-wrapper`, `.minicart`, `.cart-item`
- Checkout : `#checkout`, `.opc-sidebar`, `.checkout-shipping-address`

**Générique (fallback)** :

- `cart_item_container`: `.cart-item, .line-item, tr.cart-line, .product-line, [class*='cart-item']`
- `remove_item`: `button[aria-label*='Remove'], a[href*='remove'], .remove`
- `confirmation_selectors`: `[class*='confirmation'], [class*='thank-you'], [class*='success'], h1:has-text('Merci')`

### 10.4 Intégration dans auto_to_site_config

1. **Nouveau module ou section** : `platform_templates.py` ou dict `PLATFORM_TEMPLATES` dans `auto_to_site_config.py`.
2. **Lors de `generate_site_config**` :
  - Appeler `detect_ecommerce_platform(session_data, start_url, events)`.
  - Si plateforme détectée, merger les templates (cart_verification, confirmation_selectors, selectors par défaut) avec les valeurs générées.
  - Les sélecteurs enregistrés gardent priorité ; les templates fournissent les fallbacks et structures manquantes.
3. `**generate_selector_config**` : étendre les patterns existants (PrestaShop #f-_, Chrono Relais) avec des patterns par plateforme (WooCommerce, Shopify, etc.) lorsque l’événement correspond.

### 10.5 Fichier de référence plateformes

Créer `data/platform_templates.json` ou `site_configs/_platform_templates.json` contenant :

```json
{
  "prestashop": { "cart_verification": {...}, "confirmation_selectors": [...], "id_pattern": "#f-{name}_" },
  "shopify": { "cart_verification": {...}, "confirmation_selectors": [...] },
  "woocommerce": { "cart_verification": {...}, "confirmation_selectors": [...] },
  "bigcommerce": {...},
  "magento": {...},
  "generic": {...}
}
```

Ce fichier sera chargé par `auto_to_site_config` et utilisé lors de la génération.

### 10.6 Documentation par plateforme

Enrichir `docs/guide.md` avec une section « Plateformes e-commerce supportées » listant :

- Plateformes détectables
- Patterns de sélecteurs par plateforme
- Liens vers doc officielle (PrestaShop devdocs, Shopify dev, WooCommerce developer, etc.)

---

## 11. Tests et validation

- **Tests end-to-end** : valider les configs générées sur des sites de démo (PrestaShop demo, Shopify test store, WooCommerce sandbox).
- **Mode dry-run** : option pour simuler le checkout sans paiement réel et vérifier que la config fonctionne.

---

## 12. Versioning et rétrocompatibilité

- Documenter les changements de structure et la procédure de migration entre versions.
- Maintenir le support des anciennes configs (sans platform_templates) pour éviter les régressions.
- S’appuyer sur `config_version` pour les migrations.

---

## 13. Sites hybrides et cas atypiques

- **Checkout externe** : Shopify, Gumroad, etc. – détection et gestion spécifique.
- **Sites multilingues** : prioriser sélecteurs par attributs (`name`, `id`, `data-*`) plutôt que par texte.
- **Headless / checkout personnalisé** : fallback vers patterns génériques.

---

## 14. Contribution de nouvelles plateformes

- Documenter le format attendu pour `platform_templates.json` et la procédure d’ajout.
- Fournir des exemples de `session.json` idéaux par plateforme pour tests.

---

## 15. Feedback utilisateur lors de l’enregistrement

- Afficher en temps réel : phase courante, nombre d’événements capturés.
- Avant génération : résumé des phases et champs détectés pour validation/correction.

---

## 16. Observabilité et diagnostic

- **Logs structurés** (JSON) pour analyse des échecs par phase, par site.
- **Rapport post-checkout** : phases OK/KO, screenshots pour diagnostic.

---

## 17. Performance et timeouts

- **Timeouts par plateforme** : dans `platform_templates`, ex. `phase_5_ready_timeout_ms` pour sites lents.
- **Détection de lenteur** : adapter dynamiquement les délais selon le temps de réponse.

---

## 18. Documentation technique

- Schéma de flux « De l’enregistrement au checkout » (recorder → session → auto_to_site_config → injection_engine).
- Page Troubleshooting : erreurs fréquentes et solutions.

---

## 19. Garantir un site.json fonctionnel (critères de sortie)

**Objectif** : s'assurer que le site.json généré est exécutable par l'injection_engine et aboutit à un checkout complet.

- **Validation du format** : valider le JSON avant sauvegarde (champs obligatoires : domains, phases_order, injection_phases, selectors avec selector et interaction). Compatibilité avec checkout_phases.py.
- **Génération checkout_methods, payment_methods, shipping_methods** : générer ou adapter depuis configs de référence selon plateforme détectée ; documenter/automatiser depuis la session.
- **Génération checkboxes et logic_rules** : détecter les checkboxes (CGV, newsletter), générer verify_by_fields, linked_fields.
- **Critère de succès** : fonctionnel = checkout complet aboutit à la page de confirmation (ou clic final en mode test).
- **Extension FIELD_MAPPING_PATTERNS** : étendre le mapping pour plateformes et champs non reconnus.

---

## 20. Répertoire data/ et utilisation pour site.json

**Objectif** : exploiter tous les fichiers du dossier `data/` pour enrichir et valider la génération du site.json.


| Fichier                                    | Rôle pour site.json / checkout                                                                                    |
| ------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| **engine_defaults.json**                   | Référence execution_settings, cart_verification, error_detection, iframe, delays. Merger avec platform_templates. |
| **countries.json**                         | Codes pays – mapping champs country, vérification dropdown.                                                       |
| **pickup_point_config.json**               | Patterns points relais – enrichir shipping_methods pickup_point_strategy.                                         |
| **identity_defaults.json**                 | locations, phone_formats – validation valeurs, field_transforms.                                                  |
| **identity_data.json**                     | Données identités – référence noms de champs attendus.                                                            |
| **settings.json**                          | speed_profiles, global_settings.retry – fusion avec site.json.                                                    |
| **test_cards.json** / **cards.txt**        | Cartes de test – validation champs paiement.                                                                      |
| **urls.txt**                               | URLs checkout – extraction domaine.                                                                               |
| **ui_config.json** / **messages.json**     | Labels, messages – feedback utilisateur.                                                                          |
| **fingerprint_data.json**                  | Config navigateur (optionnel).                                                                                    |
| **points_relais.json**                     | Liste points relais – stratégie prefer_list.                                                                      |
| **platform_templates.json** (à créer)      | Templates plateformes e-commerce (section 10).                                                                    |
| **auto/**                                  | Fichiers auto.json – source pour auto_to_site_config.                                                             |
| **last_recorder.json** / **last_run.json** | Dernière session – restaurer contexte.                                                                            |


**Actions** : charger ces fichiers dans auto_to_site_config et generate_site_config pour fusionner les valeurs par défaut et enrichir selectors/checkboxes.

---

## 21. Scripts src/ et chaîne de génération/checkout

**Objectif** : intégrer tous les scripts de `src/` dans la chaîne et exploiter leurs rôles pour produire un site.json fonctionnel.


| Script                      | Rôle pour site.json / checkout                                                                                                  |
| --------------------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| **site_recorder.py**        | Point d'entrée enregistrement. Lance le navigateur, injecte recorder_script, capture session.json, appelle auto_to_site_config. |
| **recorder_script.py**      | Script JS injecté – capture clics, inputs, navigations. Enrichir getRichSelectors (data-testid, placeholder, label).            |
| **session_to_auto.py**      | Convertit session.json → auto.json. extract_best_selector, deduplicate_clicks.                                                  |
| **auto_to_site_config.py**  | Convertit auto.json → site_config.json. Détection phases, mapping champs, génération selectors. Référence norev, kofi, paytr.   |
| **auto_to_playwright.py**   | Convertit auto.json → script Playwright. Alternative/validation.                                                                |
| **injection_engine.py**     | Exécute le checkout avec site_config. Phases, verify_and_retry_phase, take_process_screenshot, _wait_for_final_page.            |
| **checkout_phases.py**      | Définit phases_order, get_phase_steps, get_payment_method_for_phase. Référence pour structure site.json.                        |
| **checkout_runner.py**      | Point d'entrée checkout. Charge profil, site_config, lance injection_engine.                                                    |
| **hybrid_checkout.py**      | Mode hybride multi-profils/URLs.                                                                                                |
| **config_loader.py**        | Charge settings, site_config, fusion configs.                                                                                   |
| **profile_manager.py**      | Gestion profils fingerprint (création, modification, suppression).                                                              |
| **core.py**                 | PROFILES_DIR, display_profiles, list_profiles_for_display, constantes.                                                          |
| **fingerprint.py**          | Génération/validation fingerprint navigateur.                                                                                   |
| **human_typing.py**         | Frappe humaine simulée.                                                                                                         |
| **dropdown_helper.py**      | Sélection dropdowns (country, etc.). Utilise speed_profiles timeouts.                                                           |
| **install_dependencies.py** | Installation dépendances.                                                                                                       |
| **migrate_fingerprints.py** | Migration fingerprints existants.                                                                                               |
| **console_window.py**       | Console UI.                                                                                                                     |


**Actions** : documenter le flux recorder → session_to_auto → auto_to_site_config → injection_engine. Assurer cohérence des interfaces entre scripts.

---

## 22. Site configs existants et profils

**Objectif** : exploiter tous les site_configs et profils comme références pour générer des site.json cohérents.

### 22.1 Site configs (site_configs/)


| Config                     | Domaine     | Rôle de référence                                                        |
| -------------------------- | ----------- | ------------------------------------------------------------------------ |
| **norev.json**             | norev.com   | Shopify, chronopost_pickup, mollie_card. Config de référence principale. |
| **kofi.json**              | ko-fi.com   | Structure phases, selectors alternatifs.                                 |
| **paytr.json**             | PayTR       | Phase paiement turc, moyen profile pour stabilité.                       |
| **paytr_turkish_geo.json** | PayTR       | Variante géo Turquie.                                                    |
| **otto-models.json**       | otto-models | Exemple PrestaShop / autre plateforme.                                   |
| **ngenius_payments.json**  | browserscan | Config minimale (selectors basiques).                                    |


**Actions** : étendre REFERENCE_CONFIGS dans auto_to_site_config pour inclure otto-models, ngenius_payments selon plateforme détectée. S'inspirer des structures checkout_methods, payment_methods, shipping_methods.

### 22.2 Profils


| Type                    | Emplacement                                                 | Rôle                                                                           |
| ----------------------- | ----------------------------------------------------------- | ------------------------------------------------------------------------------ |
| **Profils fingerprint** | `profiles/` (metadata.json, cookies_*.json par profil)      | Identité navigateur, cookies. Utilisés par checkout_runner, site_recorder.     |
| **Speed profiles**      | `data/settings.json` → speed_profiles (rapide, moyen, lent) | Timeouts, délais frappe/clic. Référencés par speed_profile dans site.json.     |
| **Payment profiles**    | `data/reel.json` → payment_profiles                         | Cartes réelles pour mode REEL. Profil Manager crée 1 PC + 1 Mobile par profil. |


**Actions** : s'assurer que site.json généré référence un speed_profile valide (rapide par défaut). Conserver compatibilité avec profile_manager et checkout_runner.

---

## 23. Priorité des sélecteurs

**Objectif** : définir un ordre de priorité quand plusieurs sélecteurs existent pour un même élément.

Ordre proposé (du plus robuste au plus fragile) :

1. `data-testid` (getByTestId)
2. `getByRole` / `getByLabel` (label visible, rôles ARIA)
3. `name` (attribut name)
4. `id` (stable)
5. CSS générique / XPath (en dernier recours)

**Actions** : documenter dans guide.md et optimisations_playwright.md. Appliquer dans recorder_script (getRichSelectors), auto_to_site_config (generate_selector_config), session_to_auto (extract_best_selector).

---

## 24. Résilience pendant l'enregistrement

**Objectif** : gérer les cas problématiques pendant l'enregistrement (popup inattendue, page lente, blocage).

- **Détection de popup** : fermer ou ignorer les modales/cookies qui bloquent.
- **Pause / reprise** : option pour mettre en pause l'enregistrement et reprendre.
- **Sauvegarde partielle** : sauvegarder session.json même si l'enregistrement s'interrompt.
- **Page lente** : augmenter les timeouts pendant l'enregistrement ou avertir l'utilisateur.

**Actions** : intégrer dans site_recorder.py et recorder_script.py (injection).

---

## 25. Validation post-génération

**Objectif** : valider automatiquement le site.json généré avant de le considérer fonctionnel.

- **Structure** : champs obligatoires (domains, phases_order, injection_phases, selectors).
- **Sélecteurs** : format valide, pas de sélecteurs vides.
- **Compatibilité checkout_phases** : phases_order cohérent avec get_phase_steps, get_payment_method_for_phase.

**Actions** : fonction ou script de validation dans auto_to_site_config.py, exécuté après generate_site_config. Intégrer dans le critère de succès (section 19).

---

## 26. Versioning des configs (config_version)

**Objectif** : utiliser config_version pour gérer les migrations entre versions.

- **Format** : config_version (ex. "1.0") dans chaque site.json.
- **Migrations** : si structure change, procédure de mise à jour des anciennes configs.
- **Documentation** : documenter les changements de structure et la procédure de migration (section 12).

**Actions** : ajouter config_version à la sortie de auto_to_site_config. Documenter dans guide.md.

---

## 27. Export / rapport de diagnostic

**Objectif** : générer un rapport après enregistrement ou génération pour faciliter le debug.

Contenu du rapport :

- Phases détectées
- Sélecteurs générés par champ
- Champs mappés (FIELD_MAPPING)
- Avertissements (sélecteurs fragiles, champs non reconnus, checkboxes manquantes)
- Résumé des étapes (clics, inputs, navigations)

**Actions** : option `--report` ou export JSON/Markdown après auto_to_site_config ou site_recorder.

---

## 28. Gestion des iframes (phase paiement)

**Objectif** : stratégie claire pour les phases paiement en iframe (Stripe, PayTR, etc.).

- **Détection** : repérer les iframes de paiement (src, domaine tiers).
- **Attente** : wait_for_load_state sur l'iframe avant interaction.
- **Sélecteurs** : cibler l'iframe puis les champs à l'intérieur (frame.locator).
- **Référence** : engine_defaults.iframe (max_retries, scroll_timeout_ms) ; injection_engine.

**Actions** : documenter dans guide.md et optimisations_playwright.md. Vérifier que injection_engine gère correctement les iframes (disable_coop Camoufox si cross-origin).

---

## 29. Script de santé / vérification

**Objectif** : script qui vérifie l'intégrité de l'environnement avant enregistrement ou checkout.

Vérifications :

- Fichiers data/ présents et valides (engine_defaults, countries, settings, etc.)
- Site configs cohérents (domains, phases_order)
- Profils valides (profiles/, metadata.json)
- Dépendances (Python, Camoufox, Playwright)

**Actions** : script `verify_environment.py` ou option dans Launcher. Exécutable avant site_recorder ou checkout_runner.

---

## 30. Délais et rythme humain

**Objectif** : paramétrer et documenter les délais selon le speed_profile.

- **Typing** : delay_min_ms, delay_max_ms (rapide < moyen < lent).
- **Clics** : delay_before_click, delay_after_click.
- **Scroll** : scroll_post_delay, wait_after_phase_verify.
- **Référence** : settings.json speed_profiles ; engine_defaults.delays ; human_behavior dans site.json.

**Actions** : documenter dans guide.md comment les délais sont appliqués (injection_engine, human_typing, dropdown_helper). S'assurer que site.json human_behavior et speed_profile sont cohérents.

---

## 31. Complétude des blocs site.json (inventaire exhaustif)

**Objectif** : garantir que chaque site.json généré contient tous les blocs nécessaires pour être complet, performant et fonctionnel.

**Blocs obligatoires à générer systématiquement** :


| Bloc                   | Champs clés                                                                        | Source / fusion                     |
| ---------------------- | ---------------------------------------------------------------------------------- | ----------------------------------- |
| **domains**            | Liste domaines                                                                     | Extraire depuis URL session         |
| **config_version**     | "1.0"                                                                              | Toujours                            |
| **speed_profile**      | rapide, moyen, lent                                                                | Défaut rapide                       |
| **phases_order**       | Ordre phases                                                                       | Détecter depuis session             |
| **injection_phases**   | Steps par phase                                                                    | Mapper événements → steps           |
| **selectors**          | selector, selector_alt, interaction, verify_as                                     | generate_selector_config            |
| **retry**              | field_max_attempts, phase_max_attempts, navigation_max_attempts                    | engine_defaults, settings           |
| **human_behavior**     | mouse_steps, typing_delay, after_step_delay, scroll_before_click                   | settings speed_profile              |
| **execution_settings** | phase_ready_timeout_ms, phase_element_wait_ms, final_phase_wait, cart_verification | get_default_values, engine_defaults |
| **settings**           | checkout_method_preference, shipping_method_preference, payment_method_preference  | Référence norev/kofi                |
| **engine_settings**    | timeouts, wait_after_*, error_handlers, pre_purchase_wait                          | engine_defaults, platform_templates |


**Blocs conditionnels (selon détection)** :


| Bloc                    | Quand                                                | Exemple                         |
| ----------------------- | ---------------------------------------------------- | ------------------------------- |
| **checkout_methods**    | Si phase sélection méthode (guest, shop_pay, paypal) | norev                           |
| **shipping_methods**    | Si livraison avec choix (pickup_point_strategy)      | norev, otto-models              |
| **payment_methods**     | Si phase paiement avec steps                         | norev, paytr, otto-models       |
| **checkboxes**          | Si CGV, newsletter, conditions                       | verify_by_fields, linked_fields |
| **logic_rules**         | Si règles conditionnelles                            | Rares                           |
| **field_transforms**    | Si zip_code, phone, formats spécifiques              | identity_defaults               |
| **schedule**            | Si achat différé                                     | Optionnel                       |
| **challenge_detection** | Si Cloudflare, reCAPTCHA, Turnstile                  | engine_defaults                 |


**Actions** : dans auto_to_site_config.generate_site_config, produire systématiquement tous les blocs obligatoires ; générer les blocs conditionnels selon plateforme et phase détectée.

---

## 32. field_transforms, error_handlers, pre_purchase_wait, challenge_detection

**Objectif** : générer les blocs avancés qui améliorent la robustesse et la fonctionnalité.

### 32.1 field_transforms

- **zip_code** : correction formats (69000 → 69001 si invalide) ; mapping par pays.
- **phone** : `phone_french_national_with_spaces`, `phone_international`, formats par pays (identity_defaults.phone_formats).
- **Autres** : uppercase pour nom, trim, formats date.

**Actions** : charger identity_defaults dans auto_to_site_config ; générer field_transforms selon champs détectés et pays.

### 32.2 error_handlers

- **trigger_text** : "incorrect", "paiement a échoué", "PRODUIT EPUISE", "Out of stock", etc.
- **fatal_if_match** : true si erreur bloquante.
- **check_timing** : "before_phase", "after_verify".

**Actions** : merger error_handlers depuis engine_defaults et platform_templates ; inclure dans engine_settings.

### 32.3 pre_purchase_wait

- Pour drops / achats programmés : attendre que le bouton add-to-cart soit cliquable.
- **wait_for_selector** : `button[name='add']:not([disabled])`.
- **check_interval_seconds**, **timeout_seconds**.

**Actions** : générer si phase_1 contient add_to_cart et site type "drop" ; sinon optionnel.

### 32.4 challenge_detection

- **trigger_selectors** : iframes Cloudflare, reCAPTCHA, Turnstile.
- **trigger_text** : "Checking your browser", "Verify you are human".
- **solvers** : flaresolverr, recaptcha_audio, tesseract.
- **action** : pause_manual ou auto.

**Actions** : inclure challenge_detection dans execution_settings depuis engine_defaults ; activer si plateforme connue pour challenges.

---

## 33. Champs avancés des sélecteurs (skip_if_not_found, execute_in_order, wait_for_selector_before)

**Objectif** : générer des sélecteurs riches avec options de robustesse.


| Champ                            | Usage                                                    | Exemple                     |
| -------------------------------- | -------------------------------------------------------- | --------------------------- |
| **skip_if_not_found**            | Étape optionnelle (popup, champ facultatif)              | fermer_popup_newsletter     |
| **execute_in_order**             | Exécuter les selector_alt dans l'ordre si primary échoue | true pour boutons           |
| **wait_for_selector_before**     | Attendre élément avant interaction                       | div.modal.show avant fermer |
| **wait_for_selector_timeout**    | Timeout pour wait_for                                    | 6                           |
| **wait_before** / **wait_after** | Délais avant/après action                                | 1.0, 2.0                    |
| **force_click**                  | Clic forcé si normal échoue                              | popups                      |
| **verification_method**          | "visual", "text", "skip"                                 | checkboxes                  |
| **verify_as**                    | "text", "skip"                                           | inputs                      |


**Actions** : détecter dans session les étapes optionnelles (popup fermée, champ masqué) ; générer skip_if_not_found. Pour boutons modaux, générer wait_for_selector_before. Documenter dans guide.md.

---

## 34. Optimisation performance

**Objectif** : générer des site.json qui exécutent le checkout le plus rapidement possible sans perdre en fiabilité.

- **Timeouts adaptés** : phase_ready_timeout_ms selon site (4–15 s) ; phase_5 plus long (18 s) ; éviter valeurs excessives.
- **Ordre des sélecteurs** : mettre les sélecteurs les plus rapides en primary (data-testid, id, name) ; CSS profond en fallback.
- **Éviter wait_for_timeout** : privilégier wait_for_load_state, wait_for_selector avec state visible/attached.
- **wait_between_phases** : réduire si site réactif (0.1–1.0) ; augmenter si site lent.
- **Réduction des selector_alt** : garder 3–5 alternatives pertinentes, pas plus (éviter essais inutiles).

**Actions** : dans generate_selector_config, ordonner selector_alt par vitesse estimée. Dans get_default_values, proposer timeouts adaptés selon plateforme (platform_templates).

---

## 35. Gestion erreurs et robustesse exécution

**Objectif** : que le checkout détecte et gère les erreurs de manière fiable.

- **Messages d'erreur formulaire** : détecter .error, [class*='invalid'], [role='alert'] ; vérifier après chaque champ ou après verify.
- **Retry intelligent** : backoff léger entre tentatives ; ne pas répéter immédiatement.
- **Screenshot d'échec** : prendre capture avant abandon (déjà en place).
- **Logs structurés** : logger phase, step, erreur pour diagnostic.
- **Détection blocage** : si timeout sur élément critique, tenter reload ou abandon avec screenshot.

**Actions** : vérifier que injection_engine utilise error_detection (engine_defaults) ; documenter stratégie retry dans guide.md.

---

## 36. Checklist qualité et score fonctionnel

**Objectif** : critères mesurables pour valider qu'un site.json est complet, performant et fonctionnel.

**Checklist complétude** :

- domains présent et non vide
- phases_order cohérent avec injection_phases
- Tous les steps des injection_phases ont une entrée dans selectors
- execution_settings avec phase_ready_timeout_ms, final_phase_wait, confirmation_selectors
- Au moins un confirmation_selector pour la phase finale
- Phase paiement : phase_5_* ou payment_methods si applicable
- checkout_methods, shipping_methods, payment_methods si phases correspondantes
- retry avec field_max_attempts >= 3

**Checklist performance** :

- Pas de timeout > 30 s sauf phase_5 et final_phase
- selector_alt limité à 5 alternatives par step
- Sélecteurs user-facing (data-testid, label, name) en priorité

**Checklist fonctionnalité** :

- Dry-run ou test sur site démo réussi
- verify_and_retry_phase couvre tous les steps non-bouton
- field_transforms pour zip_code, phone si champs présents

**Score** : nombre de critères validés / total. Objectif >= 90 % pour considérer le site.json "production-ready".

**Actions** : implémenter validate_site_config() dans auto_to_site_config ; exécuter après generate_site_config ; option --strict pour bloquer si score < seuil.

---

## 37. Bannières cookies / consentement GDPR

**Objectif** : gérer les bannières cookies qui bloquent l'interaction sur de nombreux sites.

- **Détection** : repérer les bannières cookies / consentement GDPR.
- **Sélecteurs courants** : `#accept-cookies`, `button[aria-label*='Accept']`, `.gdpr-accept`, `.cookie-consent button`, `[data-testid*='cookie']`, `a:has-text('Accepter')`.
- **Placement** : générer un step `accept_cookies` ou `fermer_banner_cookies` en phase 1 (avant add_to_cart).
- **Options** : skip_if_not_found (bannière absente sur certains sites).

**Actions** : détecter dans session un clic sur bannière cookies ; générer step avec skip_if_not_found. Ajouter patterns dans platform_templates. Documenter dans guide.md.

---

## 38. Champs avec autocomplete

**Objectif** : gérer les champs adresse, ville, etc. avec suggestions dynamiques.

- **Comportement** : taper → attendre suggestions → sélectionner ou valider Entrée.
- **Attente** : délai après frappe pour affichage des suggestions (ex. 0.5 s).
- **Sélection** : clic sur suggestion ou Entrée selon site.
- **Champs concernés** : address, city, zip_code (autocomplete Google, etc.).

**Actions** : documenter stratégie dans guide.md. Dans auto_to_site_config, détecter champs autocomplete (attribut autocomplete, data-*) et générer wait_after ou step spécifique. injection_engine : gérer type `input_autocomplete` si nécessaire.

---

## 39. Mode mobile / responsive

**Objectif** : supporter le checkout sur mobile (DOM différent, sélecteurs alternatifs).

- **Profil mobile** : device_key "mobile" dans profils fingerprint.
- **Sélecteurs** : certains sites ont structure desktop vs mobile (menus hamburger, formulaires différents).
- **Stratégie** : sélecteurs communs quand possible ; sinon selector_alt pour mobile ou device_specific_selectors.
- **Interaction** : tap au lieu de click (déjà géré par injection_engine).

**Actions** : documenter dans guide.md. Optionnel : générer selector_alt adaptés mobile si device détecté pendant enregistrement. Compatibilité profile_manager (device_key).

---

## 40. Codes promo

**Objectif** : gérer l'application et la validation des codes promo.

- **Steps** : `apply_promo_code` (input + bouton appliquer), `validate_promo`, `remove_promo` (optionnel).
- **Gestion erreurs** : code invalide, déjà utilisé → messages d'erreur, ne pas bloquer le flux.
- **Placement** : souvent en phase 2 ou 3 (avant paiement).

**Actions** : détecter dans session les champs promo / coupon ; générer steps apply_promo_code avec skip_if_not_found. Documenter dans guide.md.

---

## 41. Compatibilité profil / site

**Objectif** : s'assurer que les données du profil (identity) correspondent aux attentes du site.

- **Champs profil** : first_name, last_name, email, address, zip_code, city, country, phone.
- **Formats** : téléphone (national vs international), pays (code vs nom complet), zip (format par pays).
- **Settings** : `use_full_country_name` (norev) – true si site attend "France" au lieu de "FR".
- **field_transforms** : adapter zip_code, phone selon pays et site.

**Actions** : charger identity_defaults, countries dans auto_to_site_config ; générer field_transforms et settings cohérents. Valider dans validate_site_config que les champs profil requis sont couverts.

---

## 42. Backup et historique des configs

**Objectif** : éviter les régressions lors des régénérations.

- **Backup** : avant écrasement, sauvegarder l'ancienne config (ex. `site_configs/norev.json.bak` ou `site_configs/backup/norev_2026-02-03.json`).
- **Historique** : conserver N dernières versions (ex. 5) avec config_version + date.
- **Restauration** : option pour restaurer une version précédente.

**Actions** : dans auto_to_site_config (ou script wrapper), backup avant save. Créer dossier `site_configs/backup/` si absent. Documenter procédure restauration.

---

## 43. Diff / merge de configs

**Objectif** : comparer et fusionner des configs (ancienne vs nouvelle, modifications manuelles).

- **Diff** : comparer deux site.json (champs modifiés, ajoutés, supprimés).
- **Merge** : garder les blocs édités manuellement, fusionner les blocs générés automatiquement.
- **Outils** : script `diff_site_configs.py` ou option `--diff` dans auto_to_site_config.

**Actions** : script ou fonction diff_config(old, new) ; output Markdown ou JSON. Option merge : priorité manuelle sur généré pour sections marquées.

---

## 44. Environnements (test vs prod)

**Objectif** : distinguer URL et configs selon environnement.

- **URLs** : sandbox / test (ex. demo.prestashop.com) vs production.
- **Configs** : timeouts plus longs en test ; mode test (checkout s'arrête avant paiement) ; domains différents.
- **Structure** : `domains` peut inclure test et prod ; ou configs séparées (norev_test.json, norev.json).

**Actions** : documenter dans guide.md. Optionnel : paramètre --env test|prod dans auto_to_site_config ou checkout_runner pour charger config adaptée.

---

## 45. Troubleshooting détaillé

**Objectif** : page ou section doc dédiée aux erreurs fréquentes et solutions.


| Erreur                       | Cause probable                 | Solution                                                         |
| ---------------------------- | ------------------------------ | ---------------------------------------------------------------- |
| Element not found            | Sélecteur cassé, popup, iframe | Vérifier selector_alt, wait_for_selector_before, disable_coop    |
| Timeout phase_5              | Iframe paiement lent           | Augmenter phase_5_ready_timeout_ms, phase_5_iframe_wait_selector |
| Champ incorrect après verify | Format invalide                | field_transforms (zip_code, phone)                               |
| Bannière bloque              | Cookies non acceptés           | Ajouter step accept_cookies en phase 1                           |
| Checkout externe             | Shopify, Gumroad               | Voir section 13 (sites hybrides)                                 |


**Actions** : créer ou enrichir docs/troubleshooting.md. Intégrer liens depuis guide.md et messages d'erreur.

---

## 46. Détection des changements de site

**Objectif** : alerter lorsque le site évolue et casse les sélecteurs.

- **Surveillance** : lors du checkout, noter les sélecteurs qui échouent (fallback sur selector_alt).
- **Logs** : enregistrer les échecs par step, par site.
- **Alerte** : si un step échoue souvent, suggérer re-enregistrement ou mise à jour manuelle.
- **Rapport** : inclure dans rapport diagnostic (section 27) les steps à risque.

**Actions** : dans injection_engine, logger les fallbacks (primary selector failed, used alt). Script ou option pour analyser les logs et lister les steps instables. Documenter procédure de mise à jour.

---

## 47. Schéma JSON

**Objectif** : valider strictement la structure des site.json via un schéma JSON (JSON Schema).

- **Schéma** : définir schema site_config_schema.json (domains, phases_order, injection_phases, selectors, execution_settings, etc.).
- **Validation** : au chargement (config_loader, injection_engine), valider contre le schéma avant utilisation.
- **Erreurs** : messages clairs si champ manquant, type incorrect, format invalide.

**Actions** : créer docs/schemas/site_config_schema.json. Intégrer validation dans config_loader ou module dédié. Réutiliser dans validate_site_config (section 25, 36).

---

## 48. Tests automatisés / CI

**Objectif** : garantir la qualité du code et éviter les régressions.

- **Tests unitaires** : auto_to_site_config (generate_selector_config, get_default_values, detect_phases), validate_site_config, session_to_auto (extract_best_selector).
- **Tests d'intégration** : flux session.json → auto.json → site_config.json sur fixtures connues.
- **CI** : GitHub Actions ou autre – lancer les tests à chaque push/PR.

**Actions** : créer tests/ avec pytest ; fixtures (session.json, auto.json, site_config.json de référence). Configurer CI (ex. .github/workflows/test.yml).

---

## 49. CLI unifié

**Objectif** : un seul point d'entrée pour toutes les opérations.

- **Commandes** : `record` (site_recorder), `generate` (auto_to_site_config), `checkout` (checkout_runner), `validate` (validate_site_config), `diff` (diff_site_configs), `verify-env` (script santé).
- **Exemple** : `python cli.py record --url https://norev.com`, `python cli.py generate --auto data/auto/xxx.json`, `python cli.py validate site_configs/norev.json`.
- **Options** : --report, --strict, --env, --backup.

**Actions** : créer src/cli.py (argparse ou click). Dérouter vers les scripts existants. Documenter dans README ou guide.md.

---

## 50. Fusion de plusieurs sessions

**Objectif** : re-générer une config à partir de plusieurs enregistrements (session A + session B).

- **Cas d'usage** : site avec parcours variables, plusieurs plateformes, checkout guest vs connecté.
- **Fusion** : merger les événements des sessions, dédupliquer, résoudre conflits (priorité session la plus récente ou manuelle).
- **Options** : `--merge-sessions session1.json session2.json` dans auto_to_site_config.

**Actions** : fonction merge_sessions(sessions: list) dans auto_to_site_config ou module dédié. Option CLI --merge.

---

## 51. Mode debug / step-by-step

**Objectif** : exécuter le checkout pas à pas pour faciliter le diagnostic.

- **Mode** : pause après chaque step ; capture d'écran après chaque action ; logs détaillés (locator utilisé, valeur injectée).
- **Options** : `--debug` ou `--step-by-step` dans checkout_runner / injection_engine.
- **Sortie** : screenshots par step, log JSON structuré.

**Actions** : ajouter flag debug dans injection_engine ; pause entre steps, logs verbeux. Documenter dans guide.md et troubleshooting.

---

## 52. Préservation des commentaires

**Objectif** : conserver les commentaires lors de la régénération ou les générer automatiquement.

- **Préservation** : lors de l'écrasement d'un site.json, merger les blocs `_comment` existants avec les nouveaux.
- **Génération** : ajouter `_comment`, `_generated_by`, `_generated_at` à la sortie (déjà partiel dans otto-models).
- **Édition manuelle** : ne pas écraser les commentaires personnalisés dans les sections non régénérées.

**Actions** : dans auto_to_site_config.generate_site_config, merger ou préserver _comment. Option --preserve-comments.

---

## 53. Validation des URLs et domaines

**Objectif** : s'assurer que les URLs et domaines sont cohérents.

- **URLs** : format valide (http/https), domaine résolvable.
- **Domaines** : cohérence entre `domains` dans site.json et URL de la session.
- **Détection** : alerte si domaine dans `domains` ne correspond pas à l'URL utilisée.

**Actions** : fonction validate_urls_and_domains(config, source_url) ; intégrer dans validate_site_config. Vérifier que tous les domaines sont des sous-domaines ou domaines parents de l'URL.

---

## 54. Templates de config minimale

**Objectif** : modèle minimal pour démarrer rapidement un nouveau site.

- **Template** : structure minimale (domains, phases_order, injection_phases, selectors avec 2–3 steps, execution_settings basiques).
- **Option** : `--minimal` dans auto_to_site_config pour générer une base plutôt qu'une config complète.
- **Utilisation** : point de départ pour personnalisation manuelle.

**Actions** : créer site_configs/_template_minimal.json. Option --minimal dans auto_to_site_config. Documenter dans guide.md.

---

## 55. Export multi-format

**Objectif** : exporter les configs dans d'autres formats.

- **Formats** : YAML (plus lisible), CSV (pour analyse), ou format custom.
- **Conversion** : site.json ↔ YAML ; export des selectors en tableau pour audit.
- **Options** : `--format yaml` dans auto_to_site_config ou script export_site_config.py.

**Actions** : module ou script de conversion JSON ↔ YAML. Option --export-format dans CLI.

---

## 56. Métriques et statistiques

**Objectif** : suivre les performances et taux de succès.

- **Métriques** : taux de succès par site, par phase, par step ; durée moyenne par phase ; temps total checkout.
- **Stockage** : logs structurés ou fichier data/checkout_stats.json.
- **Rapport** : résumé périodique (quotidien, hebdo) ou sur demande.

**Actions** : dans injection_engine, enregistrer métriques (phase, step, durée, succès/échec). Script ou option pour générer rapport statistiques.

---

## 57. Notifications / alertes

**Objectif** : alerter en cas d'échec de checkout (runs non supervisés).

- **Canaux** : email, webhook (Discord, Slack, etc.), fichier log.
- **Déclencheurs** : échec phase critique, timeout final, erreur fatale.
- **Config** : dans settings.json ou site.json, section notifications (enabled, webhook_url, email, etc.).

**Actions** : module notifications.py ; intégrer dans injection_engine ou checkout_runner en fin de run. Config optionnelle.

---

## 58. Internationalisation (i18n)

**Objectif** : supporter plusieurs langues pour l'UI (Launcher, messages).

- **Fichiers** : messages.json par locale (messages_fr.json, messages_en.json) ou clés i18n dans messages.json.
- **Sélection** : langue selon paramètre utilisateur ou locale système.
- **Champs** : labels dans ui_config.json, messages d'erreur, libellés Launcher.

**Actions** : structurer messages.json par locale ou utiliser gettext. Charger la langue appropriée dans config_loader / core. Documenter procédure ajout langue.

---

## 59. Session persistence / resume

**Objectif** : reprendre un checkout interrompu là où il s'est arrêté.

- **Sauvegarde état** : après chaque phase, sauvegarder état (phase courante, champs remplis, cookies).
- **Reprise** : option `--resume` pour reprendre depuis l'état sauvegardé.
- **Fichier** : data/checkout_state_{profile}_{site}.json.

**Actions** : dans injection_engine, sauvegarder état après chaque phase. Option --resume dans checkout_runner pour charger l'état et reprendre.

---

## 60. Queue management

**Objectif** : file d'attente pour exécuter plusieurs checkouts en séquence.

- **Queue** : liste de tâches (profil + site + options).
- **Exécution** : traiter la queue une par une ou en parallèle (max_concurrent_instances).
- **Statut** : suivi des tâches (pending, running, completed, failed).

**Actions** : module queue_manager.py. Option --queue dans CLI. Intégration avec hybrid_checkout pour multi-profils/URLs.

---

## 61. Proxy management

**Objectif** : rotation de proxies, proxy par profil.

- **Config** : proxy par profil (metadata.json) ou global (settings.json).
- **Rotation** : changer de proxy entre runs ou en cas d'échec.
- **Validation** : vérifier que le proxy fonctionne avant utilisation.

**Actions** : dans checkout_runner / fingerprint, charger proxy depuis profil. Module proxy_manager.py pour rotation et validation.

---

## 62. Caching

**Objectif** : cache des sélecteurs, configs pour accélérer les runs suivants.

- **Cache sélecteurs** : si un sélecteur fonctionne, le mémoriser pour éviter de tester les alternatives.
- **Cache configs** : charger une fois, réutiliser entre runs.
- **Invalidation** : expiration après N jours ou détection de changement de site.

**Actions** : dans injection_engine, cache en mémoire ou fichier. Dans config_loader, cache déjà en place (_config_cache).

---

## 63. Template inheritance

**Objectif** : configs qui héritent d'une base (ex. shopify_base.json → norev.json).

- **Base** : shopify_base.json avec structure commune (phases, selectors génériques).
- **Override** : norev.json hérite de shopify_base et surcharge les champs spécifiques.
- **Champ** : `extends: "shopify_base.json"` dans norev.json.

**Actions** : dans config_loader, détecter `extends`, charger la base, merger avec la config fille. Documenter dans guide.md.

---

## 64. Product availability monitoring

**Objectif** : surveiller les restocks / drops avant checkout.

- **Monitoring** : vérifier périodiquement si le produit est en stock.
- **Notification** : alerte quand disponible.
- **Déclenchement** : lancer le checkout automatiquement.

**Actions** : module monitor.py. Intégration avec pre_purchase_wait (section 32). Option --monitor dans CLI.

---

## 65. Price / stock verification

**Objectif** : vérifier prix et stock avant confirmation.

- **Prix** : comparer prix affiché vs prix attendu (profil ou config).
- **Stock** : vérifier que le produit est toujours en stock avant paiement.
- **Action** : abandon si prix incorrect ou rupture de stock.

**Actions** : dans injection_engine, étape de vérification avant phase paiement. Sélecteurs pour prix et stock dans site.json.

---

## 66. Cart quantity management

**Objectif** : vérifier / ajuster les quantités dans le panier.

- **Vérification** : quantité dans le panier = quantité désirée.
- **Ajustement** : augmenter ou diminuer si nécessaire.
- **Config** : `desired_quantity` par produit dans profil ou config.

**Actions** : étendre cart_verification (section 31) pour inclure quantités. Sélecteurs pour input quantité.

---

## 67. Order confirmation parsing

**Objectif** : extraire numéro de commande, détails de confirmation.

- **Parsing** : extraire order_id, total, date depuis la page de confirmation.
- **Sélecteurs** : confirmation_selectors pour order_id, total, etc.
- **Sauvegarde** : enregistrer dans data/orders.json ou log.

**Actions** : dans injection_engine, après _wait_for_final_page, extraire les infos. Ajouter confirmation_data_selectors dans site.json.

---

## 68. Receipt / invoice handling

**Objectif** : télécharger ou capturer la facture.

- **Téléchargement** : clic sur lien "Télécharger facture" si présent.
- **Capture** : screenshot de la facture affichée.
- **Sauvegarde** : data/receipts/{order_id}.pdf ou .png.

**Actions** : step optionnel après confirmation. Sélecteur pour lien facture dans site.json.

---

## 69. Account creation / login flow

**Objectif** : checkout connecté (création compte, login).

- **Création** : remplir formulaire d'inscription (email, password, confirm_password).
- **Login** : remplir formulaire de connexion.
- **Détection** : détecter si le site demande login ou permet guest.

**Actions** : checkout_methods avec `account_login` ou `account_create`. Steps dédiés dans injection_phases.

---

## 70. Gift options

**Objectif** : emballage cadeau, message cadeau.

- **Checkbox** : "C'est un cadeau".
- **Message** : champ texte pour message cadeau.
- **Config** : gift_options dans profil ou site.json.

**Actions** : steps gift_checkbox, gift_message dans injection_phases. Sélecteurs dans site.json.

---

## 71. Shipping estimate verification

**Objectif** : vérifier coût livraison avant confirmation.

- **Extraction** : extraire coût de livraison affiché.
- **Comparaison** : comparer avec coût attendu (profil ou config).
- **Action** : alerte si différence significative.

**Actions** : step de vérification dans phase shipping. Sélecteur pour coût de livraison dans site.json.

---

## 72. Tax handling

**Objectif** : TVA, taxes régionales.

- **Extraction** : extraire montant de TVA / taxes.
- **Vérification** : comparer avec taux attendu selon pays.
- **Config** : tax_rate par pays dans identity_defaults ou site.json.

**Actions** : step de vérification avant paiement. Sélecteurs pour taxes dans site.json.

---

## 73. Plugin / extension system

**Objectif** : système de plugins pour des sites spécifiques.

- **Plugins** : modules Python dans plugins/ (ex. plugins/shopify_advanced.py).
- **Hooks** : before_phase, after_phase, before_step, after_step.
- **Chargement** : auto-détection ou config `plugins: ["shopify_advanced"]`.

**Actions** : architecture plugin dans injection_engine. Documenter API plugin dans guide.md.

---

## 74. Conditional logic avancée

**Objectif** : règles if-else plus complexes dans les configs.

- **Conditions** : if field_value == "X" then execute step_Y else step_Z.
- **Opérateurs** : ==, !=, contains, regex, etc.
- **Config** : logic_rules avec conditions avancées.

**Actions** : étendre logic_rules (section 33). Parser et exécuter conditions dans injection_engine.

---

## 75. API REST

**Objectif** : API pour déclencher des checkouts, obtenir le statut.

- **Endpoints** : POST /checkout (profil, site, options), GET /checkout/{id}/status, GET /checkouts (liste).
- **Authentification** : token ou API key.
- **Framework** : Flask, FastAPI.

**Actions** : module api.py. Wrapper autour de checkout_runner. Documenter API dans docs/api.md.

---

## 76. Dashboard / Web UI

**Objectif** : interface visuelle au lieu du CLI.

- **Fonctionnalités** : lancer checkout, voir statut, gérer profils, éditer configs.
- **Stack** : Flask/FastAPI + HTML/JS ou framework (React, Vue).
- **Déploiement** : local ou serveur.

**Actions** : module web_ui/ avec templates. Intégration avec API (section 75). Documenter dans README.

---

## 77. Documentation auto-générée

**Objectif** : générer la doc depuis les commentaires et docstrings.

- **Outils** : Sphinx, pdoc, mkdocs.
- **Source** : docstrings des fonctions, modules.
- **Output** : HTML, Markdown.

**Actions** : configurer Sphinx ou mkdocs. Ajouter docstrings complètes. Script pour générer docs/.

---

## 78. Performance profiling

**Objectif** : identifier les steps lents, goulots d'étranglement.

- **Profiling** : mesurer temps par step, par phase.
- **Rapport** : steps les plus lents, suggestions d'optimisation.
- **Outils** : cProfile, line_profiler.

**Actions** : option --profile dans checkout_runner. Rapport de profiling après run.

---

## 79. Memory / resource monitoring

**Objectif** : surveiller la mémoire du navigateur.

- **Monitoring** : mémoire utilisée, CPU.
- **Alerte** : si mémoire > seuil, fermer onglets ou redémarrer navigateur.
- **Logs** : enregistrer usage mémoire par phase.

**Actions** : dans injection_engine, monitorer via Playwright API. Logs structurés.

---

## 80. Dependency management

**Objectif** : mise à jour automatique des dépendances, version pinning.

- **Requirements** : requirements.txt avec versions exactes.
- **Mise à jour** : script pour vérifier et mettre à jour les dépendances.
- **CI** : Dependabot ou Renovate pour PRs automatiques.

**Actions** : pin versions dans requirements.txt. Script update_dependencies.py. Configurer Dependabot.

---

## 81. Payment gateway detection

**Objectif** : identifier Stripe, PayPal, Mollie, etc. et adapter automatiquement.

- **Détection** : iframe src, domaine, scripts chargés.
- **Adaptation** : charger les sélecteurs et stratégie appropriés depuis platform_templates.
- **Gateways** : Stripe, PayPal, Mollie, Payline, Adyen, etc.

**Actions** : fonction detect_payment_gateway dans auto_to_site_config. Merger selectors depuis platform_templates.

---

## 82. Multi-language checkout forms

**Objectif** : détecter la langue du formulaire et adapter.

- **Détection** : attribut lang, labels des champs.
- **Adaptation** : utiliser sélecteurs par attributs (name, id) plutôt que par texte.
- **Fallback** : si texte en langue inconnue, utiliser selector_alt.

**Actions** : dans auto_to_site_config, prioriser sélecteurs non textuels. Documenter dans guide.md (section 13 sites multilingues).

---

## 83. Address validation

**Objectif** : vérifier le format d'adresse par pays.

- **Formats** : zip_code, phone par pays (identity_defaults).
- **Validation** : regex ou API (Google Address Validation).
- **Correction** : suggérer correction si format invalide.

**Actions** : fonction validate_address(country, address, zip, phone). Intégrer dans injection_engine avant remplissage.

---

## 84. Rate limiting / délais aléatoires

**Objectif** : éviter les patterns trop réguliers pour limiter la détection bot.

- **Délais** : randomiser les délais entre actions (typing, clics, phases) selon speed_profile.
- **Jitter** : ajouter un léger jitter aux timeouts pour éviter régularité.
- **Config** : human_behavior, engine_defaults.delays déjà partiels ; s'assurer que tout le flux utilise des plages aléatoires.

**Actions** : dans injection_engine et human_typing, utiliser systématiquement des plages (min, max) plutôt que des valeurs fixes. Documenter dans guide.md.

---

## 85. Fallback navigateur

**Objectif** : si Camoufox échoue (crash, timeout), basculer sur Chromium.

- **Détection** : échec lancement Camoufox, crash pendant run.
- **Fallback** : relancer avec Chromium (navigateur déjà présent dans Navigateur/).
- **Config** : option `browser_fallback: true` dans settings.json.

**Actions** : dans checkout_runner / site_recorder, try Camoufox puis Chromium si échec. Documenter dans troubleshooting.

---

## 86. Cohérence fingerprint enregistrement vs run

**Objectif** : s'assurer que le fingerprint utilisé au run est cohérent avec celui de l'enregistrement.

- **Enregistrement** : enregistrer le profil (fingerprint) utilisé dans session.json / last_recorder.json.
- **Run** : utiliser le même profil si possible pour éviter écarts (résolution, user-agent).
- **Alerte** : avertir si le profil a changé entre enregistrement et run.

**Actions** : stocker profile_used dans session.json. Lors du run, suggérer le même profil. Documenter dans guide.md.

---

## 87. Audit trail

**Objectif** : journal détaillé de toutes les actions pour traçabilité.

- **Contenu** : qui (profil), quand (timestamp), quelle phase/step, résultat (succès/échec), valeur injectée (masquée si sensible).
- **Format** : JSON structuré ou log dédié (data/audit.log).
- **Rétention** : configurable (N jours).

**Actions** : module audit.py. Appeler à chaque step dans injection_engine. Option --audit dans checkout_runner.

---

## 88. Log rotation

**Objectif** : rotation et archivage des logs pour limiter la taille des fichiers.

- **Rotation** : par taille (ex. 10 Mo) ou par jour.
- **Archivage** : compresser les anciens logs (logs/archive/).
- **Conservation** : garder N fichiers ou N jours.

**Actions** : utiliser RotatingFileHandler (Python) ou outil externe (logrotate). Configurer dans settings.json ou script de lancement.

---

## 89. Enregistrement vidéo de session

**Objectif** : enregistrer une vidéo du checkout (debug, preuve).

- **Capture** : Playwright/Camoufox permet d'enregistrer la vidéo de la page.
- **Déclenchement** : option --record-video dans checkout_runner.
- **Sauvegarde** : data/videos/{profile}*{site}*{timestamp}.webm.

**Actions** : activer record_video_path dans le contexte browser. Sauvegarder la vidéo en fin de run (succès ou échec).

---

## 90. Planification / cron

**Objectif** : planifier des checkouts à des heures précises (au-delà du schedule dans site.json).

- **Cron** : tâche cron ou Task Scheduler (Windows) pour lancer le Launcher ou CLI à heure fixe.
- **Config** : fichier data/schedule.json (liste de tâches : profil, site, heure, récurrence).
- **Intégration** : script scheduler.py qui lit schedule.json et lance les checkouts.

**Actions** : module scheduler.py. Option --schedule pour charger les tâches. Documenter configuration cron/Task Scheduler.

---

## 91. Retry avec autre profil

**Objectif** : en cas d'échec, réessayer automatiquement avec un autre profil.

- **Déclenchement** : échec après N tentatives avec le profil courant.
- **Sélection** : profil suivant dans la liste (même device_key ou alternatif).
- **Config** : max_profiles_retry dans settings.json.

**Actions** : dans checkout_runner ou queue_manager, en cas d'échec, relancer avec un autre profil. Option --retry-with-other-profiles.

---

## 92. Multi-région

**Objectif** : lancer des checkouts depuis plusieurs régions (proxies, locales).

- **Régions** : proxy par région (EU, US, etc.), locale (fr-FR, en-US).
- **Config** : profil ou tâche avec region_id ; proxy et locale associés.
- **Utilisation** : tests géo, achats multi-pays.

**Actions** : associer region à un proxy et une locale dans metadata.json ou config. Dans injection_engine, appliquer locale et proxy selon région.

---

## 93. Webhook callbacks

**Objectif** : notifier un système externe (URL) à la fin du checkout (succès/échec).

- **Payload** : POST vers URL configurée avec { status, profile, site, order_id?, error?, timestamp }.
- **Config** : webhook_url dans site.json ou settings.json ; optionnel par site.
- **Sécurité** : signature HMAC ou token dans header.

**Actions** : module webhook.py. Appeler en fin de run dans checkout_runner. Documenter format payload.

---

## 94. Rate limiting API

**Objectif** : limiter le débit par client si l'API REST est exposée.

- **Limite** : N requêtes par minute par clé API ou IP.
- **Réponse** : 429 Too Many Requests si dépassement.
- **Implémentation** : middleware FastAPI/Flask ou redis pour comptage.

**Actions** : dans api.py (section 75), ajouter middleware rate limit. Config max_requests_per_minute.

---

## 95. Health check endpoint

**Objectif** : endpoint HTTP simple pour vérifier que le service tourne.

- **Endpoint** : GET /health ou /ready.
- **Réponse** : 200 OK avec { status: "ok", version: "x.y" }.
- **Utilisation** : load balancer, monitoring, Docker healthcheck.

**Actions** : dans api.py, ajouter route /health. Optionnel : vérifier dépendances (fichiers data/, Camoufox).

---

## 96. A/B testing de configs

**Objectif** : tester plusieurs variantes de site.json et comparer taux de succès.

- **Variantes** : config A vs config B (sélecteurs différents, timeouts différents).
- **Métriques** : taux de succès, durée moyenne par variante.
- **Décision** : choisir la variante la plus performante.

**Actions** : script ou option --ab-test config_a.json config_b.json avec N runs par config. Rapport comparatif.

---

## 97. Rapport dry-run détaillé

**Objectif** : après un dry-run, rapport détaillé des steps qui auraient été exécutés.

- **Contenu** : liste des phases et steps, sélecteurs qui auraient été utilisés, valeurs qui auraient été injectées (masquées).
- **Format** : Markdown ou JSON.
- **Utilisation** : validation avant run réel.

**Actions** : en mode dry-run, enregistrer chaque step "simulé" et générer un rapport en fin de run.

---

## 98. Config diff en CI

**Objectif** : en CI, échouer si la config générée diffère de celle committée sans processus de review.

- **Workflow** : sur PR qui modifie auto_to_site_config ou recorder, régénérer les configs de test et comparer avec les fichiers committés.
- **Échec** : si diff, le build échoue avec message "Config générée différente, vérifier et committer la nouvelle version".
- **Option** : label ou option pour accepter la diff (approbation manuelle).

**Actions** : dans GitHub Actions (ou équivalent), étape "Generate configs" puis "Diff with committed". Fail si diff non approuvée.

---

## 99. Accessibilité (a11y)

**Objectif** : privilégier les sélecteurs compatibles lecteurs d'écran et rôles ARIA.

- **Priorité** : getByRole, getByLabel, aria-label, name, id avant CSS arbitraire.
- **Génération** : dans auto_to_site_config, favoriser les sélecteurs ARIA quand disponibles.
- **Documentation** : rappeler dans guide.md et optimisations_playwright.md.

**Actions** : dans generate_selector_config et recorder_script, capturer et prioriser aria-label, role. Aligner avec section 23 (priorité sélecteurs).

---

## 100. Cookie consent par site

**Objectif** : mémoriser par site quel sélecteur de bannière cookies a fonctionné.

- **Stockage** : data/cookie_consent_by_site.json { "norev.com": { "selector": "...", "worked_at": "..." } }.
- **Utilisation** : lors de la génération ou du run, suggérer ou utiliser le sélecteur connu.
- **Mise à jour** : si un nouveau sélecteur est utilisé avec succès, le sauvegarder.

**Actions** : module cookie_consent_cache.py. Dans injection_engine ou phase 1, si step accept_cookies, enregistrer le sélecteur utilisé. Consulter le cache pour nouveaux sites.

---

## 101. Test de sélecteurs à la demande

**Objectif** : tester des sélecteurs sur le site en direct sans lancer tout le checkout.

- **Outil** : script ou option `python cli.py test-selectors --site norev.json --step email` ou `--selector "input[name='email']"`.
- **Comportement** : ouvrir la page, appliquer le sélecteur, afficher trouvé / non trouvé, nombre d'éléments.
- **Utilisation** : debug rapide après changement de site.

**Actions** : module test_selectors.py ou option dans CLI. Utiliser injection_engine ou Playwright pour tester un sélecteur sur l'URL du site.

---

## 102. Score de robustesse des sélecteurs

**Objectif** : attribuer un score à chaque sélecteur et suggérer des améliorations.

- **Critères** : data-testid=10, id=8, name=6, aria-label=7, placeholder=5, CSS générique=2.
- **Rapport** : score par step, score moyen par config, steps à améliorer.
- **Suggestion** : "Préférer [data-testid='email'] si disponible".

**Actions** : fonction score_selector(selector) dans auto_to_site_config ou module dédié. Intégrer dans rapport diagnostic (section 27) et validate_site_config.

---

## 103. Config lint

**Objectif** : linter pour site.json (bonnes pratiques, clés dépréciées, cohérence).

- **Règles** : champs obligatoires, types corrects, pas de clés dépréciées, phases_order cohérent avec injection_phases.
- **Output** : liste d'erreurs et avertissements (format ESLint-like).
- **Intégration** : exécutable en CI ou avant sauvegarde.

**Actions** : module config_lint.py. Règles configurables (fichier .lintrc ou dans settings). Option `cli.py lint site_configs/norev.json`.

---

## 104. Détection de code mort

**Objectif** : repérer les sélecteurs définis mais jamais utilisés dans injection_phases.

- **Analyse** : parcourir selectors, vérifier que chaque clé est référencée dans au moins une phase.
- **Rapport** : liste des sélecteurs inutilisés (candidats à suppression ou oubli).
- **Option** : --strict pour considérer les inutilisés comme erreur.

**Actions** : fonction dans validate_site_config ou config_lint. Avertissement ou erreur selon option.

---

## 105. Détection de doublons

**Objectif** : repérer steps ou sélecteurs redondants dans les phases.

- **Steps** : même step répété deux fois dans une phase ; steps identiques dans des phases différentes (selon contexte).
- **Sélecteurs** : selector identique à selector_alt ; entrées selectors quasi-dupliquées.
- **Rapport** : doublons détectés pour nettoyage manuel ou fusion.

**Actions** : fonction detect_duplicates(config) dans config_lint ou validate_site_config. Rapport dans --report.

---

## 106. Assistant / wizard de config

**Objectif** : création guidée d'une config (questions → génération de base).

- **Questions** : URL du site, type de checkout (guest/connecté), plateforme connue, nombre de phases.
- **Sortie** : config minimale avec domains, phases_order, structure selectors à compléter.
- **Interface** : CLI interactif ou mode --wizard.

**Actions** : script wizard_config.py. S'appuyer sur _template_minimal.json (section 54) et platform_templates.

---

## 107. Script de migration de config

**Objectif** : migration automatique d'une version de config à l'autre (ex. 1.0 → 2.0).

- **Règles** : mapping des champs renommés, ajout de champs par défaut, suppression de champs dépréciés.
- **Script** : migrate_config.py --from 1.0 --to 2.0 site_configs/*.json.
- **Backup** : sauvegarder l'ancienne version avant migration (section 42).

**Actions** : module migrate_config.py. Règles de migration par version dans docs ou code. Documenter dans section 12 (versioning).

---

## 108. Overlay de config

**Objectif** : surcharger des clés via CLI ou fichier sans modifier le JSON.

- **CLI** : `--override execution_settings.phase_ready_timeout_ms=10000` ou `--override-file overrides.json`.
- **Fichier** : overrides.json avec clés partielles (merge profond avec config chargée).
- **Usage** : tests rapides, environnements sans toucher à la config committée.

**Actions** : dans config_loader, accepter overrides (dict ou fichier). Dans CLI, parser --override et passer à config_loader.

---

## 109. Variables d'environnement

**Objectif** : support de variables d'environnement dans la config.

- **Syntaxe** : `"webhook_url": "${WEBHOOK_URL}"` ou `"$API_KEY"`.
- **Résolution** : au chargement, remplacer ${VAR} par os.environ.get("VAR", "").
- **Sécurité** : ne pas logger les valeurs sensibles.

**Actions** : dans config_loader, fonction resolve_env_vars(config). Documenter convention dans guide.md.

---

## 110. Suggestion de sélecteurs

**Objectif** : en cas d'échec d'un sélecteur, analyser le DOM et proposer des alternatives.

- **Déclenchement** : step échoue (primary + selector_alt tous en échec).
- **Analyse** : récupérer le HTML de la page, identifier les éléments pertinents (input, button avec attributs).
- **Suggestion** : proposer 3–5 sélecteurs candidats (data-testid, name, id, aria-label).
- **Output** : log ou rapport avec suggestions pour mise à jour manuelle de la config.

**Actions** : dans injection_engine, en cas d'échec, appeler suggest_selectors(page, step_name). Module suggest_selectors.py utilisant Playwright pour inspecter le DOM.

---

## 111. Validation config vs site en direct

**Objectif** : vérifier que la config correspond au site actuel en chargeant la page et en testant les sélecteurs.

- **Processus** : pour chaque phase (ou phase 1 uniquement), charger l'URL, vérifier que les sélecteurs des steps trouvent des éléments.
- **Rapport** : steps OK / KO, sélecteur qui a fonctionné (primary ou alt).
- **Option** : `cli.py validate-live site_configs/norev.json` ou intégré dans verify_environment.

**Actions** : module validate_config_live.py. Utiliser injection_engine ou Playwright pour goto + test locator. Intégrer dans section 29 (script santé) ou CI.

---

## 112. Comparaison de screenshots

**Objectif** : comparer des captures entre runs pour détecter des régressions visuelles.

- **Capture** : screenshot à des points clés (après chaque phase ou step) avec nom standardisé.
- **Comparaison** : diff pixel ou structural (ex. perceptual hashing) entre run actuel et baseline.
- **Alerte** : si différence au-dessus d'un seuil, alerter ou échouer le run.

**Actions** : module screenshot_diff.py. Stocker baseline dans data/baselines/{site}/. Option --compare-screenshots. Intégration optionnelle en CI.

---

## 113. Retour arrière (rollback)

**Objectif** : revenir à la phase précédente et ré-exécuter (ex. après erreur d'adresse).

- **Déclenchement** : manuel (touche ou commande) ou automatique si erreur détectée après une phase.
- **Comportement** : revenir à l'URL/état de la phase N-1, ré-afficher les champs, permettre correction puis reprendre.
- **Limite** : pas de rollback au-delà de la phase 1 (ou selon config).

**Actions** : dans injection_engine, conserver l'URL ou l'état par phase (section 59 session persistence). Commande ou option --rollback pour revenir une phase.

---

## 114. Intégration solveurs CAPTCHA

**Objectif** : intégration détaillée avec 2Captcha, Anti-Captcha, etc. (au-delà de challenge_detection).

- **Providers** : 2Captcha, Anti-Captcha, CapMonster, reCAPTCHA v2/v3, hCaptcha, Turnstile.
- **Flow** : détecter le défi → envoyer à l'API du solver → récupérer la solution → injecter (token, clic, etc.).
- **Config** : solver_api_key, solver_provider dans settings ou site.json.

**Actions** : module captcha_solvers.py. Intégrer dans injection_engine à côté de challenge_detection (section 32). Documenter providers supportés.

---

## 115. Backup / restauration de profils

**Objectif** : sauvegarder et restaurer les profils navigateur (cookies, storage).

- **Backup** : copie du dossier profiles/NomProfil (cookies, metadata, storage si présent) vers data/backups/profiles/.
- **Restauration** : remplacer le profil actuel par une version sauvegardée.
- **Utilisation** : avant mise à jour risquée, ou pour cloner un profil.

**Actions** : option dans profile_manager ou script backup_profiles.py. Restore depuis backup. Documenter dans guide.md.

---

## 116. Multi-comptes par site

**Objectif** : gérer plusieurs comptes / identités par site avec la même config.

- **Stockage** : plusieurs identités par site (email, password, adresse) dans profil ou fichier dédié.
- **Sélection** : au lancement, choisir le compte à utiliser pour ce run.
- **Rotation** : option pour alterner entre comptes (répartition de charge ou limites).

**Actions** : étendre metadata.json ou identity_data pour multi-comptes par site. Dans checkout_runner, sélection du compte. Option --account-id.

---

## 117. Mock de requêtes réseau

**Objectif** : pour les tests, mocker certaines requêtes (ex. passerelle de paiement).

- **Usage** : tests sans appeler les vrais APIs (paiement, livraison).
- **Playwright** : route.fulfill() pour intercepter et répondre avec une réponse fictive.
- **Config** : liste d'URLs ou patterns à mocker et réponses (fichier JSON ou code).

**Actions** : module mock_network.py. Option --mock payment,api.delivery.com. Intégrer dans injection_engine avant run (mode test uniquement). Documenter pour contributeurs.

---

## 118. Mode offline partiel

**Objectif** : utiliser configs et données en cache quand le réseau est indisponible pour certaines étapes.

- **Cache** : configs, pages critiques (optionnel), données identity déjà chargées.
- **Comportement** : si échec réseau sur une ressource non critique, continuer avec cache ; si ressource critique (checkout, paiement), échouer proprement.
- **Détection** : détecter offline (pas de réponse réseau) et basculer en mode dégradé.

**Actions** : dans config_loader, cache déjà en place. Pour injection_engine, option --offline-cache : utiliser uniquement données déjà en mémoire. Documenter limites.

---

## 119. Télémétrie optionnelle

**Objectif** : stats d'usage anonymes (avec consentement) pour améliorer le produit.

- **Données** : nombre de runs par jour, taux de succès par phase (agrégé), version du logiciel, plateforme détectée (sans URL ni profil).
- **Consentement** : demander au premier lancement ; stocker choix dans settings (telemetry_enabled: true/false).
- **Désactivation** : toujours possible ; pas de télémétrie par défaut si sensibilité.

**Actions** : module telemetry.py. Envoi batch vers endpoint dédié (ou désactivé si pas de serveur). Documenter dans README et respecter vie privée.

---

## 120. Packaging / déploiement

**Objectif** : packager le projet pour distribution et déploiement.

- **PyInstaller** : exécutable standalone (python + deps) pour Windows.
- **Docker** : image Docker avec Camoufox/Chromium pour runs en conteneur.
- **Documentation** : README avec instructions build, variables d'environnement, déploiement sur serveur.

**Actions** : spec PyInstaller (ou équivalent), Dockerfile. Script build.py ou Makefile pour build. Section déploiement dans docs.

---

## 121. Modes de checkout et méthodes de paiement (synthèse)

**Objectif** : centraliser et expliciter la prise en charge de la connexion aux comptes, de l'achat sans compte (guest), de l'achat avec compte, et des méthodes de paiement (PayPal, Shop Pay, carte, etc.).

### 121.1 Connexion aux comptes sur les sites

- **Login** : formulaire de connexion (email, password) ; steps dédiés dans injection_phases (section 69).
- **Création de compte** : formulaire d'inscription si le site le propose ; checkout_methods avec `account_login` ou `account_create`.
- **Données** : `account_password`, `site_passwords` (par domaine) dans le profil ; injection_engine remplit les champs depuis l'identité.
- **Multi-comptes** : section 116 – plusieurs identités par site, sélection au lancement.

### 121.2 Achat sans compte (guest)

- **Config** : `settings.checkout_method_preference: "guest"`.
- **Comportement** : `checkout_methods.guest` avec `steps: []` ; aucune phase sautée ; formulaire checkout rempli normalement (email, nom, adresse, etc.).
- **Génération** : dans auto_to_site_config, inclure `checkout_methods.guest` et `checkout_method_preference: "guest"` par défaut pour les sites à formulaire classique.

### 121.3 Achat avec compte (connecté)

- **Config** : selon le site, `checkout_method_preference` peut rester `guest` avec steps de login en phase 2, ou méthode dédiée.
- **Comportement** : remplir formulaire + champs login si présents ; ou utiliser une méthode express (Shop Pay, PayPal) qui saute les phases formulaire.
- **Référence** : section 69 (account creation / login flow).

### 121.4 Achat avec PayPal

- **Config** : `checkout_method_preference: "paypal"` ; `checkout_methods.paypal` avec `target_phase`, `steps: ["select_paypal_provider"]`, `skip_phases: ["phase_2_checkout_info", "phase_3_shipping_choice", "phase_4_payment"]` (selon site).
- **Comportement** : à la phase ciblée, exécuter les steps (ex. clic sur bouton PayPal) ; les phases suivantes sont sautées ; redirection vers PayPal puis retour site.
- **Champs dédiés** : injection_engine gère `phone_paypal`, `country_paypal`, `email_paypal`, etc. (format spécifique PayPal).
- **Référence** : norev.json ; section 81 (payment gateway detection).

### 121.5 Achat avec Shop Pay (ou équivalent)

- **Config** : `checkout_method_preference: "shop_pay"` ; `checkout_methods.shop_pay` avec `steps: ["select_shop_pay_provider"]`, `skip_phases` idem.
- **Comportement** : clic sur le provider Shop Pay ; saut des phases formulaire ; checkout externe ou express.
- **Référence** : norev.json ; section 13 (sites hybrides, checkout externe Shopify).

### 121.6 Autres systèmes (Mollie, Stripe, PayTR, carte, etc.)

- **Paiement par carte** : `payment_methods` avec `target_phase: "phase_5"` (ou phase_payment), `steps` pour remplir iframe / formulaire carte (section 4, 28, 81).
- **Mollie, Stripe, Payline** : phase_5_iframe_wait_selector, fill_iframe_input ; détection passerelle pour adapter les sélecteurs (section 81).
- **PayTR** : config dédiée (paytr.json) ; interaction dropdown_paytr, champs spécifiques.

### 121.7 Génération dans auto_to_site_config

- **Détection** : selon la session enregistrée, détecter si l'utilisateur a choisi guest, PayPal, Shop Pay, ou formulaire + carte.
- **Sortie** : générer systématiquement `settings.checkout_method_preference`, `checkout_methods` (guest, paypal, shop_pay si applicables), `payment_methods` (carte, mollie, etc. si phase paiement avec steps).
- **Référence** : sections 19, 31 (complétude blocs), 22 (site_configs existants norev, kofi, paytr).

**Actions** : documenter cette synthèse dans guide.md (section « Modes de checkout et méthodes de paiement »). S'assurer que validate_site_config vérifie la cohérence checkout_method_preference / checkout_methods / payment_methods. Référencer cette section depuis les sections 19, 69, 81.

---

## 122. Achat à date précise et achat dès disponibilité (synthèse)

**Objectif** : expliciter la prise en charge de l'achat à une date/heure précise et de l'achat dès que le produit est disponible (drops, restocks).

### 122.1 Achat à une date précise

- **Config dans site.json** : bloc `schedule` avec `enabled: true` et `start_at` (ISO 8601 UTC, ex. `"2026-03-15T09:00:00Z"`).
- **Comportement** : au démarrage du run, checkout_runner lit `config.schedule` ; si `start_at` est dans le futur, il attend (time.sleep) jusqu'à cette date/heure puis lance le checkout.
- **Référence code** : `checkout_runner.py` (vers 943–960) – parsing de `start_at`, calcul du délai, attente.
- **Planification externe** : section 90 (Planification / cron) – scheduler.py + schedule.json ou cron/Task Scheduler pour lancer le processus à une heure précise (sans utiliser schedule dans le JSON).

**Actions** : documenter dans guide.md le format `schedule.start_at` et le fuseau (UTC). S'assurer que auto_to_site_config peut générer le bloc schedule (section 31) si achat différé détecté ou demandé.

### 122.2 Achat dès que le produit est disponible

- **Config** : `execution_settings.pre_purchase_wait` ou `engine_settings.pre_purchase_wait` avec `enabled: true`, `wait_for_selector` (ex. `button[name='add']:not([disabled])`), `check_interval_seconds`, `timeout_seconds` (ex. 3600), optionnel `verbose_wait`.
- **Comportement** : en phase 1 (ou phase panier), avant de cliquer sur add-to-cart, injection_engine attend que le sélecteur soit satisfait (bouton actif, produit en stock). Vérification toutes les `check_interval_seconds` jusqu'à `timeout_seconds`.
- **Référence code** : `injection_engine.py` (vers 3793–3797, 3960–3974) – boucle d'attente, screenshot en cas d'échec (fail_pre_purchase_wait).
- **Monitoring** : section 64 (Product availability monitoring) – surveiller les restocks/drops, alerte quand disponible, déclenchement automatique du checkout.

**Actions** : documenter dans guide.md pre_purchase_wait (drops, restocks). S'assurer que auto_to_site_config génère ce bloc (section 32) lorsque phase_1 contient add_to_cart et que le site est de type "drop" ou sur demande.

### 122.3 Combinaison des deux

- **Scénario** : lancer le run à une heure programmée (scheduler ou schedule.start_at), puis sur la page produit utiliser pre_purchase_wait jusqu'à ce que le bouton add-to-cart soit cliquable.
- **Ordre** : attente date/heure → ouverture URL → attente disponibilité (pre_purchase_wait) → exécution du reste du checkout.

**Actions** : mentionner ce scénario dans guide.md et dans la section troubleshooting (sites de type drop avec heure de mise en vente).

---

## 123. Architecture add-ons (fonctionnalités optionnelles)

**Objectif** : ne pas surcharger la base ; implémenter les fonctionnalités optionnelles sous forme d'add-ons chargés à la demande.

### 123.1 Base minimale (core)

**Inclus dans la base** (indispensable au fonctionnement) :

- **Checkout** : checkout_runner, injection_engine, checkout_phases, config_loader, core.
- **Enregistrement** : site_recorder, recorder_script, session_to_auto, auto_to_site_config.
- **Profils** : profile_manager, fingerprint (création profils).
- **Données essentielles** : settings.json, countries.json, engine_defaults.json (chargés par config_loader).
- **Fichiers** : Launcher.bat, dépendances Python minimales.

Tout le reste peut être optionnel et fourni sous forme d'add-on.

### 123.2 Add-ons (répertoire et chargement)

- **Répertoire** : `addons/` (ou `plugins/`) à la racine du projet.
- **Structure par add-on** : `addons/<nom>/` avec au minimum un fichier `__init__.py` ou `manifest.json` (nom, version, hooks, dépendances).
- **Chargement** : au démarrage, le core lit la liste des add-ons activés (ex. `settings.addons_enabled: ["monitoring", "notifications"]` ou `addons/addons.json`). Il charge dynamiquement les modules activés.
- **API / hooks** : le core expose des points d'accroche (before_run, after_phase, on_failure, etc.) ; chaque add-on peut s'enregistrer sur ces hooks (section 73 Plugin system).

### 123.3 Mapping plan → add-ons

Fonctionnalités optionnelles à livrer en add-ons (exemples) :


| Add-on                   | Sections plan concernées | Description                                                       |
| ------------------------ | ------------------------ | ----------------------------------------------------------------- |
| **addon-monitoring**     | 64, 56                   | Product availability monitoring, métriques/statistiques           |
| **addon-notifications**  | 57, 93                   | Notifications/alertes, webhook callbacks                          |
| **addon-video**          | 89                       | Enregistrement vidéo de session                                   |
| **addon-captcha**        | 114                      | Intégration solveurs CAPTCHA (2Captcha, etc.)                     |
| **addon-audit**          | 87                       | Audit trail                                                       |
| **addon-api**            | 75, 94, 95               | API REST, rate limiting API, health check endpoint                |
| **addon-dashboard**      | 76                       | Dashboard / Web UI                                                |
| **addon-scheduler**      | 90                       | Planification / cron (scheduler.py, schedule.json)                |
| **addon-queue**          | 60                       | Queue management                                                  |
| **addon-proxy**          | 61                       | Proxy management (rotation, validation)                           |
| **addon-diff**           | 43                       | Diff / merge de configs                                           |
| **addon-lint**           | 103, 104, 105            | Config lint, détection code mort, doublons                        |
| **addon-test-selectors** | 101, 111                 | Test sélecteurs à la demande, validation config vs site en direct |
| **addon-telemetry**      | 119                      | Télémétrie optionnelle                                            |
| **addon-i18n**           | 58                       | Internationalisation (messages par locale)                        |
| **addon-packaging**      | 120                      | Scripts packaging / déploiement (PyInstaller, Docker)             |


La base reste légère ; l'utilisateur (ou la distribution) installe uniquement les add-ons nécessaires.

### 123.4 Contrat add-on / core

- **Manifest** : chaque add-on déclare son nom, version, hooks utilisés, dépendances éventuelles (pip).
- **Hooks fournis par le core** : before_run, after_run, before_phase, after_phase, on_step_failure, on_checkout_success, on_checkout_failure, config_loaded, etc.
- **Pas d'impact si absent** : le core vérifie la présence des add-ons avant d'appeler un hook ; si aucun add-on n'est enregistré, aucun appel supplémentaire.

### 123.5 Documentation et distribution

- **Documentation** : guide.md – section « Add-ons » listant les add-ons disponibles, comment les activer, quels hooks ils utilisent.
- **Distribution** : add-ons fournis dans le dépôt (dossier addons/) ou dans un dépôt séparé (installables via pip ou copie).
- **Compatibilité** : version minimale du core requise par chaque add-on (manifest).

**Actions** : définir l'API hooks dans le core (injection_engine, checkout_runner). Créer le répertoire addons/ et le mécanisme de chargement (liste activée, import dynamique). Migrer progressivement les fonctionnalités optionnelles existantes en add-ons. Documenter dans guide.md et dans la section 73 (Plugin system).

---

## Diagramme du flux de phase (cible)

```mermaid
flowchart TD
    subgraph PhaseLoop [Boucle phases]
        A[Chargement phase] --> B[wait_for_load_state]
        B --> C[wait_for_phase_elements_ready]
        C --> D{Elements presents?}
        D -->|Non| E[Reload si autorise]
        E --> C
        D -->|Oui| F[Exec steps fill/click]
        F --> G[verify_and_retry_phase]
        G --> H{Tous elements OK?}
        H -->|Non| I[Screenshot fail + return]
        H -->|Oui| J[take_process_screenshot phase]
        J --> K[Clics boutons fin phase]
        K --> L[Phase suivante]
    end
    
    subgraph FinalPhase [Phase finale apres paiement]
        M[Clic bouton Pay] --> N[_wait_for_final_page]
        N --> O[Attente confirmation_selectors]
        O --> P[take_process_screenshot process_completed]
    end
```



---

## Priorisation : Base minimum d’abord, reste en add-ons

**Principe** : implémenter en premier la **base minimum** (core) indispensable au fonctionnement ; tout le reste sera livré sous forme d’**add-ons** (section 123), sans surcharger la base.

### Phase 1 – Base minimum (à créer en premier)

À implémenter **dans le core** (fichiers existants ou nouveaux essentiels) :


| #   | Section | Contenu                                                                                                                 |
| --- | ------- | ----------------------------------------------------------------------------------------------------------------------- |
| 1   | 1       | Chargement de phase (wait_for_load_state + éléments présents) dans injection_engine                                     |
| 2   | 2       | Contrôle de tous les champs avant validation (verify_and_retry_phase, 3 tentatives)                                     |
| 3   | 3       | Capture d’écran avant validation de fin de phase (déjà en place, documenter)                                            |
| 4   | 4       | Phase paiement – logique spécifique (phase_5_*, iframe, doc)                                                            |
| 5   | 5       | Phase finale – capture confirmation (_wait_for_final_page, screenshot)                                                  |
| 6   | 6       | Application à tous les JSON (get_default_values, execution_settings, final_phase_wait)                                  |
| 7   | 7       | Modes de remplissage et types d’interaction (doc guide.md)                                                              |
| 8   | 8       | Optimisation génération JSON (locators Playwright, timeouts dans auto_to_site_config)                                   |
| 9   | 9       | Améliorations site_recorder, recorder_script, session_to_auto (données enrichies, wait_for_load_state)                  |
| 10  | 10      | Templates plateformes (détection, data/platform_templates.json, intégration auto_to_site_config)                        |
| 11  | 19      | Site.json fonctionnel (validation format, checkout_methods/payment_methods/shipping_methods, checkboxes, FIELD_MAPPING) |
| 12  | 20      | Répertoire data/ (charger engine_defaults, countries, identity_defaults, settings dans auto_to_site_config)             |
| 13  | 22      | Site configs et profils (REFERENCE_CONFIGS, speed_profile, compatibilité)                                               |
| 14  | 23      | Priorité des sélecteurs (appliquer dans recorder_script, auto_to_site_config, session_to_auto)                          |
| 15  | 25      | Validation post-génération (fonction validate_site_config minimale dans auto_to_site_config)                            |
| 16  | 26      | config_version (ajout en sortie, doc migrations)                                                                        |
| 17  | 28      | Gestion iframes paiement (doc, vérifier injection_engine)                                                               |
| 18  | 31      | Complétude des blocs (tous blocs obligatoires + conditionnels dans generate_site_config)                                |
| 19  | 32      | field_transforms, error_handlers, pre_purchase_wait, challenge_detection (génération selon détection)                   |
| 20  | 33      | Champs avancés sélecteurs (skip_if_not_found, execute_in_order, wait_for_selector_before)                               |
| 21  | 34      | Optimisation performance (timeouts adaptés, ordre selector_alt)                                                         |
| 22  | 35      | Gestion erreurs (error_detection, doc retry)                                                                            |
| 23  | 36      | Checklist qualité (validate_site_config avec score, option --strict)                                                    |
| 24  | 121     | Modes de checkout et méthodes de paiement (doc synthèse, cohérence validate_site_config)                                |
| 25  | 122     | Achat à date précise et dès disponibilité (doc schedule, pre_purchase_wait, scénario drops)                             |
| 26  | 123     | Architecture add-ons (API hooks dans le core, répertoire addons/, chargement dynamique, manifest)                       |


**Livrable Phase 1** : base fonctionnelle (enregistrement → génération site.json → checkout) + mécanisme add-ons prêt. Aucune fonctionnalité optionnelle lourde dans le core.

### Phase 2+ – Tout le reste en add-ons

Les sections **non listées ci-dessus** sont implémentées **uniquement sous forme d’add-ons** (répertoire `addons/`, section 123). Exemples :

- 11–18 (tests, versioning, sites hybrides, contribution, feedback, observabilité, doc technique) → add-ons ou doc légère
- 21 (scripts src/ – doc flux) → doc dans guide, pas de nouveau module
- 24, 27, 29, 30 → addon-resilience, addon-report, addon-verify-env, addon-delays
- 37–46 (cookies, autocomplete, mobile, codes promo, backup, diff, env, troubleshooting, détection changements) → addons dédiés
- 47–120 (schéma, tests CI, CLI, fusion, debug, overlay, env vars, suggestion sélecteurs, validate-live, screenshots, rollback, CAPTCHA, backup profils, multi-comptes, mock, offline, telemetry, packaging, queue, proxy, caching, template inheritance, monitoring, price/stock, cart quantity, order parsing, receipt, account login, gift, shipping estimate, tax, plugin avancé, conditional logic, API, dashboard, doc auto, profiling, memory, dependency, payment gateway, multi-language, address validation, rate limiting, fallback browser, fingerprint, audit, log rotation, video, cron, retry profil, multi-région, webhook, rate limit API, health check, A/B, dry-run report, config diff CI, a11y, cookie consent, test selectors, score robustesse, lint, code mort, doublons, wizard, migration, overlay, env vars, suggestion selectors, validate-live, screenshot diff, etc.) → un add-on par groupe ou par thème (voir section 123.3)

L’ordre de développement des add-ons est laissé au choix (priorité métier, dépendances).

---

## Ordre d’implémentation suggéré

### Phase 1 – Base minimum (26 étapes)

1. Renforcer le chargement de phase (wait_for_load_state + éléments présents) dans `injection_engine.py`.
2. Enrichir la documentation (`guide.md`) : phases, paiement, modes d’interaction.
3. Adapter `auto_to_site_config.py` : section 8 (optimisations Camoufox/Playwright).
4. Adapter `auto_to_site_config.py` pour inclure systématiquement les paramètres de phase et de confirmation.
5. Étendre `verify_and_retry_phase` (section 2) – règle métier prioritaire.
6. Vérifier et documenter le flux de la phase paiement et de la phase finale.
7. Mettre à jour docs/optimisations_playwright.md avec les références officielles.
8. Améliorer site_recorder.py, recorder_script.py, session_to_auto.py (section 9) – champs Playwright, wait_for_load_state.
9. Implémenter section 10 (templates plateformes e-commerce) : détection plateforme, data/platform_templates.json, intégration dans auto_to_site_config.
10. Section 19 (site.json fonctionnel) : validation format, génération checkout_methods/payment_methods/shipping_methods, checkboxes, FIELD_MAPPING.
11. Section 20 (data/) : charger engine_defaults, countries, identity_defaults, settings dans auto_to_site_config.
12. Section 22 (site_configs et profils) : REFERENCE_CONFIGS, speed_profile, compatibilité.
13. Section 23 (priorité sélecteurs) : appliquer dans recorder_script, auto_to_site_config, session_to_auto.
14. Section 25 (validation post-génération) : fonction validate_site_config dans auto_to_site_config.
15. Section 26 (config_version) : ajouter à la sortie, documenter migrations.
16. Section 28 (iframes paiement) : documenter stratégie, vérifier injection_engine.
17. Section 31 (complétude blocs) : tous blocs obligatoires + conditionnels dans generate_site_config.
18. Section 32 (field_transforms, error_handlers, pre_purchase_wait, challenge_detection) : génération selon détection.
19. Section 33 (champs avancés sélecteurs) : skip_if_not_found, execute_in_order, wait_for_selector_before.
20. Section 34 (optimisation performance) : timeouts adaptés, ordre selector_alt.
21. Section 35 (gestion erreurs) : error_detection, doc retry.
22. Section 36 (checklist qualité) : validate_site_config avec score, option --strict.
23. Section 121 (modes checkout et paiement) : documenter synthèse dans guide.md, cohérence validate_site_config.
24. Section 122 (achat à date précise et dès disponibilité) : documenter schedule et pre_purchase_wait dans guide.md.
25. Section 123 (architecture add-ons) : API hooks dans le core, répertoire addons/, chargement dynamique, manifest ; documenter dans guide.md.
26. Migration optionnelle (base) : mettre à jour les JSON existants pour appliquer les nouveaux paramètres par défaut.

### Phase 2+ – Add-ons (tout le reste)

Toutes les sections **non incluses dans la Phase 1** (11–18, 21, 24, 27, 29–30, 37–120) sont implémentées **uniquement sous forme d'add-ons**. Voir section 123.3 (mapping plan → add-ons) : addon-monitoring, addon-notifications, addon-video, addon-captcha, addon-audit, addon-api, addon-dashboard, addon-scheduler, addon-queue, addon-proxy, addon-diff, addon-lint, addon-test-selectors, addon-telemetry, addon-i18n, addon-packaging, etc. L'ordre de développement des add-ons est laissé au choix (priorité métier).

---

*Les sections 37–120 sont à implémenter en add-ons (voir Phase 2+ et section 123.3).*