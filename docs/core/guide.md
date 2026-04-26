# Documentation de la Configuration JSON

Ce document explique la structure et les options des fichiers de configuration JSON utilisés par le bot.

## Sommaire

- [Démarrage rapide (premier run)](#démarrage-rapide-premier-run)
- [1. Philosophie de Configuration](#1-philosophie-de-configuration)
- [2. app_config.json - Paramètres Globaux](#2-app_configjson---paramètres-globaux)
- [3. Fichier de Site](#3-fichier-de-site-ex-sitesnorevjson)
- [Scripts](#scripts)
- [Add-on API (REST)](#add-on-api-rest)
- [Add-on Dashboard](#add-on-dashboard)
- [Add-on CAPTCHA (reCAPTCHA)](#add-on-captcha-recaptcha)
- [Tests](#tests)
- [Dépannage](#dépannage)
- [Glossaire](#glossaire)
- [Voir aussi](#voir-aussi)
- [Publication (checklist avant tag)](../README.md#publication-tag)

---

## Démarrage rapide (premier run)

1. **Lancer le Launcher** : exécuter `Launcher.bat` à la racine du projet.
2. **Créer un profil** : option [1] – créer / gérer des profils. Renseigner identité, carte de test, fingerprint.
3. **Vérifier une config site** : s’assurer qu’un fichier existe dans `site_configs/` pour le domaine cible (ex. `norev.json` pour norev.com). Sinon, utiliser [4] Site Recorder pour enregistrer un parcours et générer une config.
4. **Lancer un checkout** : option [3] – choisir le profil, saisir l’URL du produit (ou plusieurs URLs séparées par une virgule). Le bot ouvre le navigateur, remplit les champs et valide selon la config du site.
5. **Fichiers utiles** : `data/urls.txt` pour pré-remplir des URLs ; `data/settings.json` pour timeouts et launcher ; `addons/addons.json` pour activer des add-ons (monitoring, notifications, etc.). Voir `data/README.md` et `addons/README.md`.

Pour migrer les anciennes configs vers les nouveaux paramètres par défaut : Launcher [13] ou `python -B src/auto_to_site_config.py --migrate` (ou `--dry-run` pour un aperçu).

### Langue (LOCALE)

Si l’add-on **addon-i18n** est activé dans `addons/addons.json`, la langue de l’interface (menus, messages checkout, tableau des profils) suit la variable d’environnement **LOCALE** : `fr` (défaut) ou `en`. Exemple sous Windows : `set LOCALE=en` avant de lancer le Launcher ou un script Python. Sous Linux/macOS : `export LOCALE=en`. **Entrées localisées** (menus, messages, tableaux) :

| Touche Launcher | Entrée |
|-----------------|--------|
| — | Menu Python : `python scripts/print_launcher_menu.py` |
| [1] | Gestionnaire de profils + tableau des profils (core) |
| [3] | Checkout |
| [4] | Site Recorder (flux « Génération du site config ») |
| [6] | Installation / réparation dépendances |
| [8] | Migration fingerprints |
| [9] | Convertisseur session → auto, générateur Playwright, auto → site config |
| [10] | Outils config (diff / lint / validate) |
| [11] | Dashboard (message au lancement) |
| [12] | Checkout depuis la file |
| [13] | Migration site_configs |
| [14] | API serveur (message au lancement) |

Le Launcher.bat affiche le menu en français ; pour un menu en anglais, lancer `python scripts/print_launcher_menu.py` après `set LOCALE=en`.

---

## 1. Philosophie de Configuration

Le bot utilise un système de configuration à deux niveaux :

1.  **`app_config.json` (Configuration Globale)** : Ce fichier définit le comportement par défaut du bot pour toutes les interactions (vitesse de frappe, timeouts, etc.).
2.  **Fichiers de site (ex: `sites/norev.json`)** : Chaque fichier de site définit la logique spécifique à un domaine (sélecteurs, ordre des phases, etc.).

**Important** : Les paramètres définis dans un fichier de site (comme `norev.json`) peuvent **surcharger** les paramètres globaux de `app_config.json`. Cela permet d'ajuster finement le comportement pour un site lent ou complexe sans affecter les autres.

---

## 2. `app_config.json` - Paramètres Globaux

Ce fichier contrôle le comportement "physique" du bot.

### `global_settings`
| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `max_concurrent_instances` | Nombre maximum de profils à exécuter en parallèle. | `2` |
| `default_timeouts` | Délais d'attente par défaut pour les actions Playwright. | `{ "navigation": 60000, "element_interaction": 5000 }` |

### `typing_behavior`
| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `delay_min_ms` / `delay_max_ms` | Délai aléatoire (en ms) entre chaque touche frappée. | `40` / `110` |
| `tab_after_fill` | Appuie sur "Tab" après avoir rempli un champ. | `true` |
| `wait_after_fill_min` / `wait_after_fill_max` | Attente aléatoire (en s) après avoir rempli un champ. | `0.3` / `0.7` |

### `click_behavior`
| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `scroll_wait_before` | Temps d'attente (en s) après avoir scrollé vers un élément. | `0.3` |
| `click_max_retries` | Nombre de tentatives si un clic échoue. | `3` |
| `click_retry_interval` | Temps d'attente (en s) entre chaque tentative de clic. | `1` |

### `engine_settings`
Délais d'attente fixes utilisés par le moteur d'injection.

| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `wait_after_button_click` | Attente (en s) après un clic sur un bouton. | `2.0` |
| `wait_after_phase_verify` | Attente (en s) après une phase de vérification/correction. | `1.0` |

#### Délais et rythme humain (speed_profile)
Les délais (typing, clics, scroll) sont déterminés par le **speed_profile** du site (`rapide`, `moyen`, `lent`) et par `data/settings.json` → `speed_profiles`. Le moteur fusionne : (1) paramètres explicites du site, (2) profil de vitesse indiqué par le site (`speed_profile`), (3) profil par défaut (`default_speed_profile`), (4) valeurs globales.

- **Typing** : `delay_min_ms`, `delay_max_ms` (entre chaque touche), `wait_after_fill_min` / `wait_after_fill_max` (après remplissage). En mobile : `delay_min_ms_mobile`, `delay_max_ms_mobile`. Appliqués dans **injection_engine** (remplissage champs, iframe).
- **Clics** : `delay_before_click_ms_min/max`, `delay_after_click_ms_min/max`, `scroll_wait_before`. Issus du speed_profile `click` dans settings. Appliqués dans **injection_engine** (human_click).
- **Scroll / phase** : `scroll_post_delay_sec` (engine_defaults.delays), `wait_after_phase_verify` (engine_settings). Utilisés après scroll et après `verify_and_retry_phase`.
- **Dropdowns** : **dropdown_helper** utilise le même `active_speed_profile` et `speed_profiles` pour les timeouts d’ouverture et de sélection.

Pour qu’un site soit cohérent : le champ `speed_profile` du site_config doit correspondre à une clé de `settings.speed_profiles` (ex. `rapide`). Les valeurs du profil écrasent les globales pour ce run.

---

## 3. Fichier de Site (ex: `sites/norev.json`)

Ce fichier définit la stratégie pour un site web spécifique.

**Template minimal** : pour démarrer rapidement un nouveau site sans enregistrement, copier `site_configs/_template_minimal.json` vers `site_configs/<domaine>.json`, puis adapter `domains`, les sélecteurs et les steps des phases. Voir plan §54.

### `domains`
Liste des noms de domaine auxquels cette configuration s'applique.

```json
"domains": ["norev.com", "mollie.com"]
```

### `settings`
Paramètres spécifiques au site.

| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `shipping_method_preference` | Clé de la méthode de livraison à utiliser (doit correspondre à une clé dans `shipping_methods`). | `"chronopost_pickup"` |
| `max_limited_edition_pieces` | Si l'URL contient un nombre de pièces supérieur, le profil est ignoré. | `150` |

### `execution_settings`
Contrôle le flux d'exécution.

| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `max_retries` | Nombre de tentatives de correction si la vérification d'une phase échoue. | `2` |
| `pre_purchase_wait` | Fait attendre le bot qu'un produit devienne disponible (pour les "drops"). | `{ "enabled": true, "wait_for_selector": "button[name='add']:not([disabled])" }` |
| `cart_verification` | Vérifie que tous les produits ont bien été ajoutés au panier en mode multi-produits. | `{ "enabled": true, "max_retries": 3, ... }` |
| `error_handlers` | Détecte des messages d'erreur sur la page pour arrêter le processus. | `[{ "trigger_text": "incorrect", "fatal_if_match": true }]` |
| `phase_ready_timeout_ms` | Délai max (ms) pour considérer les éléments d'une phase prêts. | `6000` |
| `phase_element_wait_ms` | Délai (ms) pour l'attente d'un élément (ex. dans une iframe). | `800` |
| `phase_5_ready_timeout_ms` | Délai max (ms) pour la phase paiement (iframe souvent plus lente). | `18000` |
| `phase_5_iframe_wait_selector` | Sélecteur de l'iframe de paiement à attendre avant remplissage. | `"iframe[name='mollie']"` |
| `phase_5_skip_reload` | Si `true`, pas de rechargement en phase paiement (chargement asynchrone). | `true` |
| `phase_5_initial_wait_sec` | Attente fixe (s) avant de chercher les champs en phase paiement si pas d'iframe. | `2` |

#### Phases et cycle de vie
Les phases d'injection sont exécutées dans l'ordre défini par `phases_order`. Pour **chaque phase** :

1. **Chargement** : le moteur appelle `wait_for_load_state("load")` ou `domcontentloaded` pour s'assurer que la page est prête, puis attend que les éléments nécessaires (sélecteurs des steps) soient présents (`phase_ready_timeout_ms`, reload si timeout selon la config).
2. **Exécution des steps** : remplissage des champs (input, dropdown) et clics (boutons) selon `injection_phases` et `selectors`.
3. **Vérification** : avant de valider la fin de phase, **tous les champs** de la phase (inputs, dropdowns, checkboxes) sont contrôlés via `verify_and_retry_phase`. Si un champ est incorrect, il est corrigé puis revérifié, jusqu'à **3 tentatives** par défaut (`retry.field_max_attempts`).
4. **Capture d'écran** : une capture est prise **après** la vérification des champs et **avant** les clics sur les boutons de transition de phase. Cela permet un diagnostic en cas d'échec.
5. **Boutons de fin de phase** : clic(s) sur le(s) bouton(s) de passage à la phase suivante.

En phase paiement (phase_5), une logique dédiée s'applique (voir ci-dessous).

#### Phase paiement
La phase paiement (`phase_5` ou `phase_payment`) utilise une logique spécifique :

- **Détection** : le moteur identifie la phase paiement via le nom de phase ou la présence d'un `payment_method` avec des steps.
- **Attente iframe** : si `phase_5_iframe_wait_selector` est défini (Mollie, Stripe, Payline, PayTR, etc.), le moteur attend que l'iframe soit attachée avant de remplir les champs (`phase_5_ready_timeout_ms`).
- **Pas de reload** : si `phase_5_skip_reload` est `true`, la page n'est pas rechargée en cas de timeout sur les éléments (évite de casser un chargement asynchrone des iframes).
- **Attente initiale** : si `phase_5_initial_wait_sec` est défini et qu'il n'y a pas d'iframe à attendre, une attente fixe est appliquée avant de chercher les champs.

**Paramètres phase_5** (résumé) :

| Paramètre | Rôle |
| --- | --- |
| `phase_5_ready_timeout_ms` | Délai max pour considérer la phase paiement prête (souvent plus long que les autres phases). |
| `phase_5_iframe_wait_selector` | Sélecteur de l'iframe à attendre avant remplissage. |
| `phase_5_skip_reload` | Désactive le reload en cas de timeout (chargement asynchrone). |
| `phase_5_initial_wait_sec` | Attente fixe (s) si pas d'iframe. |

**Types d'interaction en phase paiement** : `button` (validation), `input` (champs carte dans la page ou en iframe), `dropdown_paytr` (sélecteurs type PayTR), ou remplissage dans iframe via `fill_iframe_input`.

#### Phase finale (confirmation)
Après le dernier clic de paiement, le moteur attend la page de confirmation via `final_phase_wait` :
- Attente qu'au moins un des `confirmation_selectors` soit visible (`confirmation_timeout_ms`).
- Une capture d'écran `process_completed` est prise après chargement de la page de confirmation (capture « page de confirmation »).
- Les sélecteurs génériques par défaut incluent `[class*='confirmation']`, `[class*='success']`, `[class*='thank-you']`, `[class*='order-complete']`.

#### Flux phase paiement → phase finale
1. **Phase paiement** : le moteur détecte la phase (nom `phase_5` / `phase_payment` ou présence d’un `payment_method`). Il applique alors : attente de l’iframe si `phase_5_iframe_wait_selector` est défini ; sinon attente fixe `phase_5_initial_wait_sec` si définie ; pas de rechargement de page si `phase_5_skip_reload` est `true`. Les steps (carte, CVV, etc.) sont remplis puis vérifiés ; capture d’écran de la phase ; clic sur le bouton de validation du paiement.
2. **Phase finale** : après ce clic, `_wait_for_final_page` est appelée : attente `networkidle`, puis attente qu’au moins un `confirmation_selector` soit visible (timeout `confirmation_timeout_ms`), puis délai fixe `wait_seconds`. Ensuite une capture d’écran `process_completed` est prise (page de confirmation).

#### Modes de remplissage et types d'interaction
Chaque step est associé à un type d'interaction (défini dans `selectors` via `interaction`). Comportement du moteur :

| Type | Comportement |
| --- | --- |
| `input` | Saisie **caractère par caractère** via `press_sequentially`, avec délais issus de `typing_behavior` (delay_min_ms / delay_max_ms, wait_after_fill). |
| `button` | Scroll vers l'élément, puis **clic** (ou **tap** en profil mobile). Paramètres `click_behavior` (scroll_wait_before, click_max_retries). |
| `dropdown` | Ouverture du sélecteur (clic), **recherche** de l'option (texte ou valeur), puis **sélection**. |
| `dropdown_paytr` | Même principe que `dropdown`, adapté aux sélecteurs type PayTR (mois/année carte, etc.). |

**Profil mobile** : lorsque le profil utilise un device mobile, les clics utilisent le **tap** au lieu du click pour une interaction plus réaliste. Les paramètres `typing_behavior` et `click_behavior` de la config globale s'appliquent à ces interactions.

#### Iframes paiement – stratégie
- **Détection** : iframes de paiement repérées par `phase_5_iframe_wait_selector` (ex. `iframe[name='mollie']`) ou par un sélecteur de step contenant une iframe (domaine tiers : Stripe, Payline, Mollie, PayTR).
- **Attente** : avant toute interaction, le moteur attend que l'iframe soit attachée (`wait_for_selector(..., state="attached")`, timeout `phase_5_ready_timeout_ms`), puis utilise `wait_for_load_state` sur la page principale.
- **Remplissage** : les champs dans l'iframe sont ciblés via `frame.locator(selector)` et remplis avec `fill_iframe_input` (injection_engine).
- **Pas de reload** : `phase_5_skip_reload: true` évite de recharger la page si les éléments mettent du temps (chargement asynchrone de l'iframe).
- **Cross-origin** : si les clics dans l'iframe échouent, activer l'option navigateur `disable_coop` (doc Camoufox). Voir aussi docs/optimisations_playwright.md.

#### Bannières cookies / consentement GDPR
De nombreux sites affichent une bannière cookies ou un bandeau de consentement GDPR qui bloque les clics tant qu’il n’a pas été accepté. Lors de la **génération** d’un site_config à partir d’un enregistrement (`auto_to_site_config`), un clic sur un tel élément est **détecté** (sélecteurs courants : `#accept-cookies`, `button[aria-label*='Accept']`, `.gdpr-accept`, `.cookie-consent button`, `[data-testid*='cookie']`, textes « Accepter », « Accept », « Allow all », etc.) et généré comme **step `accept_cookies`** en **phase 1** (avant add_to_cart), avec **skip_if_not_found: true** pour ne pas faire échouer le checkout si la bannière est absente. Les patterns de détection sont configurables dans `data/platform_templates.json` (clé **cookie_consent_selectors** dans le template `generic`). L’add-on **addon-cookie-consent** (optionnel) documente et étend cette prise en charge. Voir aussi plan robustesse section 37.

#### Champs autocomplete (section 38)
Les champs adresse, ville, code postal, email, nom, etc. déclenchent souvent l’**autocomplete du navigateur** (dropdown de suggestions). Lors de la **génération** (`auto_to_site_config`), ces champs sont listés dans `data/platform_templates.json` (clé **autocomplete_fields** du template `generic` ou de la plateforme) et reçoivent **autocomplete_aware: true**. Le moteur applique alors une **attente plus longue après le remplissage** (par défaut 0,6–1,2 s) pour laisser le temps au dropdown de s’afficher. Les paramètres optionnels `wait_after_fill_min_autocomplete` et `wait_after_fill_max_autocomplete` (dans `typing_behavior`) permettent d’ajuster ce délai. L’add-on **addon-autocomplete** (optionnel) documente et peut étendre cette prise en charge.

#### Mode mobile (sélecteurs alternatifs, section 39)
Lorsqu’un **profil mobile** est utilisé (`device_type: "mobile"` dans l’identité), le moteur utilise le **tap** (touch) au lieu du clic souris et des paramètres de frappe adaptés (délais, attente après fill). En outre, pour chaque step (champs, boutons, checkboxes), si la config du sélecteur définit **selector_mobile** et/ou **selector_alt_mobile**, ceux-ci sont utilisés à la place de `selector` et `selector_alt` en mode mobile. Cela permet d’avoir des sélecteurs dédiés au DOM ou au viewport mobile (souvent différent du desktop). L’add-on **addon-mobile** (optionnel) documente cette convention et peut étendre la config.

#### Codes promo / coupon (section 40)
Le step **apply_promo_code** permet d’appliquer un code promo ou coupon lors du checkout. La phase concernée doit contenir ce step ; la config doit définir les selectors **promo_code_input** (champ de saisie) et **promo_code_apply_button** (bouton Appliquer / Valider). La valeur utilisée est **identity.promo_code** du profil. Si elle est vide, le step est ignoré. En mode mobile, les sélecteurs **selector_mobile** / **selector_alt_mobile** sont utilisés comme pour les autres steps. L’add-on **addon-promo-coupon** (optionnel) documente la convention et peut étendre la config.

#### Add-ons
Les fonctionnalités optionnelles sont fournies sous forme d'add-ons (répertoire `addons/`). Activer un add-on en l'ajoutant dans `addons/addons.json` → `addons_enabled`. Chaque add-on déclare ses hooks dans `manifest.json` et enregistre ses callbacks via `register(register_hook)` dans `__init__.py`. Hooks fournis par le core : `before_run`, `after_run`, `before_phase`, `after_phase`, `on_step_failure`, `on_checkout_success`, `on_checkout_failure`, `config_loaded`. Voir `addons/README.md`.

#### Modes de checkout et méthodes de paiement
- **checkout_methods** : définit les modes de passage de commande (guest = invité sans compte, compte = connexion, shop_pay / paypal = paiement express). La préférence est dans `settings.checkout_method_preference` (ex. `"guest"`).
- **payment_methods** : définit les méthodes de paiement (carte, PayPal, Shop Pay, Mollie, etc.). Chaque méthode a `target_phase` (souvent phase_4 ou phase_5) et `steps` (sélecteurs à remplir ou cliquer). La préférence est dans `settings.payment_method_preference`.
- **shipping_methods** : définit les méthodes de livraison (point relais, domicile, etc.) avec `target_phase` et `steps`. La préférence est dans `settings.shipping_method_preference`.

#### Retry et gestion des erreurs
- **retry** : `field_max_attempts` (défaut 3) = nombre de tentatives de correction par champ avant abandon ; `phase_max_attempts` = tentatives par phase ; `delay_between_attempts_sec` = délai entre tentatives (backoff léger recommandé, pas de répétition immédiate).
- **execution_settings.error_handlers** : liste de règles `{ "trigger_text": "texte sur la page", "fatal_if_match": true }` pour détecter un message d'erreur et arrêter le processus.
- **error_detection** : le moteur peut s'appuyer sur `engine_defaults.json` (sélecteurs `.error`, `[class*='invalid']`, `[role='alert']`) pour détecter les erreurs formulaire après chaque champ ou après vérification.
- En cas d'échec après retries, le moteur prend une capture d'écran puis arrête le checkout.

#### Schedule et attente avant achat
- **schedule** : permet de lancer le checkout à une heure précise (drops, restocks). `enabled: true` et `start_at` en ISO 8601 (UTC). Le bot attend jusqu'à cette heure puis démarre.
- **pre_purchase_wait** (dans `execution_settings`) : attend qu'un élément soit disponible avant d'ajouter au panier (produit en stock, bouton actif). `enabled: true`, `wait_for_selector` (ex. `"button[name='add']:not([disabled])"`), `check_interval_seconds`, `timeout_seconds`. Utile pour les drops où le bouton n'est actif qu'à une certaine heure.

### `schedule`
Permet de programmer le démarrage du bot à une heure précise (format ISO 8601, en UTC).

```json
"schedule": {
  "enabled": true,
  "start_at": "2026-03-15T09:00:00Z"
}
```

### `config_version`
Chaque site_config généré inclut `config_version` (ex. `"1.0"`) pour faciliter les migrations : en cas de changement de structure (nouveaux champs obligatoires, renommages), un script ou la doc peut indiquer les adaptations à faire selon la version. Conserver cette clé lors des modifications manuelles.

#### Migration des configs existantes
Pour appliquer les nouveaux paramètres par défaut (ex. `phase_element_wait_ms`, `error_handlers`, `pre_purchase_wait`, `checkout_methods`, etc.) à un site_config déjà existant : soit régénérer le fichier via `auto_to_site_config.py` à partir d’un enregistrement, soit fusionner à la main les clés manquantes en s’inspirant de `get_default_values()` dans `auto_to_site_config.py` ou d’un site_config récent (ex. norev.json). Migration en une commande : Launcher [13] ou `python -B src/auto_to_site_config.py --migrate` (ou `--dry-run`). Les clés optionnelles ajoutées en base n’obligent pas à migrer les anciens fichiers ; le moteur utilise des valeurs par défaut si une clé est absente.

#### Scripts et Launcher
- **Ouvrir Data [5D]** : ouvre le dossier `data/` (configs addons, settings).
- **Outils config [10]** : menu diff / lint / validate des site_config. En CLI : `python scripts/diff_config.py`, `scripts/lint_config.py`, `scripts/validate_selectors.py`. **CLI unifié** (section 43) : `python scripts/cli.py backup|diff|merge|lint|validate|verify-env` avec les options appropriées (ex. `cli.py backup --data`, `cli.py merge site_configs/base.json site_configs/override.json --out result.json`, `cli.py verify-env --site-configs`).
- **Dashboard [11]** : interface web http://127.0.0.1:8766/ (filtres, exports CSV/JSON, pré-filtres par URL). Voir la section [Add-on Dashboard](#add-on-dashboard).
- **Checkout depuis la file [12]** : consomme un élément de la file addon-queue (`data/addon_queue.json`) et lance le checkout. Voir [addon-queue/README.md](../addons/addon-queue/README.md).
- **Migrer site_configs [13]** : applique les paramètres par défaut manquants à tous les JSON de `site_configs/`.
- **Rapport diagnostic** : après génération d’un site_config, l’option `--report` de `auto_to_site_config.py` génère `report_<site>.json` et `report_<site>.md` dans `site_configs/`. Options utiles : `--auto fichier.json` (génération non interactive), `--preserve-comments` (conserver les `_comment` du fichier existant, plan §52), `--merge-sessions f1.json f2.json` (fusionner plusieurs enregistrements puis générer, plan §50). En CLI : `python scripts/cli.py generate --auto data/auto/xxx.json [--report] [--preserve-comments]` ou `generate --merge-sessions rec/s1/session.json rec/s2/session.json`.
- **Vérification environnement [17]** : `python scripts/verify_environment.py` vérifie data/, site_configs/, profiles/ et dépendances (Python, Playwright). Option `--site-configs` pour valider chaque site_config. Utile avant site_recorder ou checkout.
- **API serveur [14]** : lance addon-api (http://127.0.0.1:8765/health et /status).

#### Plateformes e-commerce supportées
Lors de la génération d'un site_config à partir d'un enregistrement, le module `auto_to_site_config` peut **détecter la plateforme** (PrestaShop, Shopify, WooCommerce, BigCommerce, Magento/Adobe Commerce) via les sélecteurs et l'URL de la session. Le fichier `data/platform_templates.json` définit par plateforme : **selector_patterns** (détection), **phases_order_fallback**, **cart_verification**, **confirmation_selectors**. Les sélecteurs enregistrés gardent la priorité ; les templates fournissent les fallbacks. Références : PrestaShop DevDocs, Shopify Dev, WooCommerce Developer, BigCommerce, Adobe Commerce.

### `phases_order`
Définit l'ordre d'exécution des phases d'injection. L'ordre est crucial.

```json
"phases_order": [
  "phase_1_cart",
  "phase_2_checkout_info",
  "phase_3_shipping_choice",
  "phase_4_payment_mollie"
]
```

### `injection_phases`
Associe chaque phase à une liste d'actions (remplir un champ, cliquer sur un bouton). Le nom de l'action doit correspondre à une clé dans `selectors`.

```json
"injection_phases": {
  "phase_2_checkout_info": [ "email", "first_name", "last_name", ... ],
  "phase_3_shipping_choice": [ "go_to_payment_button" ]
}
```

### `shipping_methods`
Définit les différentes méthodes de livraison disponibles et les étapes pour les sélectionner.

#### `pickup_point_strategy`
C'est ici que vous configurez la sélection du point relais.

| Paramètre | Description | Valeurs Possibles |
| :--- | :--- | :--- |
| `strategy` | La stratégie à utiliser pour choisir le point relais. | `"prefer_list"` ou `"first_available"` |
| `wait_for_list_timeout_seconds` | Temps d'attente maximum (en s) pour que la liste des points relais apparaisse. | `20` |
| `list_container_selector` | Sélecteur du conteneur qui englobe toute la liste des points relais. | `"div.pickup-point-list"` |
| `item_selector` | Sélecteur pour un seul point relais dans la liste. | `"button.pickup-point-item"` |
| `item_name_selector` | Sélecteur pour trouver le nom du point relais à l'intérieur d'un `item_selector`. | `"strong"` |
| `preferred_names` | **(Utilisé uniquement avec `strategy: "prefer_list"`)** Une liste de noms de points relais à rechercher, par ordre de priorité. | `["Créatio'M", "MONDIAL RELAY - TABAC PRESSE"]` |

**Exemple de Stratégies :**

1.  **Chercher des noms préférés, puis prendre le premier si non trouvés :**
    ```json
    "pickup_point_strategy": {
      "strategy": "prefer_list",
      "preferred_names": ["Mon Relais Préféré", "Un Autre Relais"]
    }
    ```

2.  **Toujours prendre le premier point relais disponible :**
    ```json
    "pickup_point_strategy": {
      "strategy": "first_available"
    }
    ```

### `selectors`
Le dictionnaire de tous les sélecteurs CSS utilisés dans `injection_phases`. Chaque clé est un nom d'action.

**Priorité des sélecteurs** (du plus robuste au plus fragile) : (1) `data-testid` (getByTestId) ; (2) getByRole / getByLabel (label visible, rôles ARIA) ; (3) attribut `name` ; (4) `id` stable ; (5) CSS générique en dernier recours. Le Site Recorder et `auto_to_site_config` appliquent cet ordre (sélecteur principal + `selector_alt`).

| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `selector` | Le sélecteur CSS pour trouver l'élément. | `"input#email"` |
| `interaction` | Le type d'interaction à effectuer. | `"input"`, `"button"`, `"dropdown"` |
| `wait_after` | Temps d'attente (en s) après l'interaction. | `2.0` |
| `product_selector` | (Pour `add_to_cart_button`) Permet de trouver le bouton "Ajouter au panier" spécifique à un produit sur une page de listing. `{product_handle}` est remplacé par la fin de l'URL du produit. | `"div.product-item:has(a[href*='{product_handle}'])"` |

---

## Scripts

Référence rapide des scripts (depuis la racine du projet). Voir aussi Launcher [10] à [17].

| Script | Usage |
|--------|--------|
| `scripts/run_dashboard.py` | Dashboard web (http://127.0.0.1:8766/), Launcher [11] |
| `scripts/run_api.py` | API REST (http://127.0.0.1:8765/), Launcher [14] |
| `scripts/validate_selectors.py <config> [--live [URL]]` | Valider sélecteurs ; `--live` = vérification navigateur |
| `scripts/print_launcher_menu.py` | Afficher le menu en locale (env LOCALE), Launcher [16] |
| `scripts/verify_environment.py` | Vérification environnement (data/, configs, profils, deps), Launcher [17] |
| `scripts/run_migrate_configs.py` | Migrer site_configs (défauts), Launcher [13] |
| `scripts/run_checkout_from_queue.py` | Checkout depuis la file (addon-queue), Launcher [12] |
| `scripts/run_config_tools.py` | Menu diff / lint / validate, Launcher [10] |
| `scripts/diff_config.py`, `lint_config.py` | Diff ou lint d'une config (voir option [10]) |
| `scripts/cli.py` | **CLI unifié** : `backup`, `diff`, `merge`, `lint`, `validate`, `verify-env` (voir [scripts/README.md](../scripts/README.md)) |

### Validation des configs en local

Avant de pousser des changements sur `data/` ou `site_configs/`, exécuter : `python scripts/cli.py verify-env --site-configs` (vérifie data/, site_configs/, structure des configs). Optionnel : linter chaque config avec `python scripts/cli.py lint site_configs/<fichier>.json`. La CI exécute ces vérifications dans le workflow config-check. Voir [CONTRIBUTING.md](../CONTRIBUTING.md) et [docs/schemas/README.md](schemas/README.md) pour la validation optionnelle via schéma JSON.

---

## Add-on API (REST)

L’add-on **addon-api** expose un serveur HTTP minimal (port 8765 par défaut) pour health check et métriques. Lancement : Launcher [14] ou `scripts/run_api.py`.

### Endpoints

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/health` | Health check. Réponse : `{"status": "ok", "service": "addon-api"}`. |
| GET | `/status` | Métriques addon-monitoring (même source que le dashboard). Réponse JSON : `runs`, `success_count`, `failure_count`. |

Base URL par défaut : `http://127.0.0.1:8765`. Toute autre route renvoie 404.

**Rate limiting** : 60 requêtes par minute et par client (adresse IP) ; au-delà, réponse **429 Too Many Requests** avec en-tête `Retry-After`. **CORS** : en-têtes `Access-Control-Allow-Origin: *` ; méthode `OPTIONS` gérée pour les requêtes preflight.

Voir aussi [addons/addon-api/README.md](../addons/addon-api/README.md).

---

## Add-on Dashboard

L’add-on **addon-dashboard** sert une interface web (port 8766 par défaut) pour visualiser les runs enregistrés par addon-monitoring. Lancement : Launcher [11] ou `scripts/run_dashboard.py`. URL : `http://127.0.0.1:8766/`.

### Langue et paramètres d’URL

- **Langue** : interface en français par défaut ; ajouter `?locale=en` pour l’anglais.
- **Pré-filtres** : au chargement, les paramètres d’URL suivants appliquent automatiquement les filtres :
  - `profile` : nom du profil (ou vide pour « sans profil »)
  - `status` : `success`, `failure` ou `running`
  - `period` : `7` (7 derniers jours) ou `30` (30 derniers jours)
  - `url` : URL du run (encodée si nécessaire) ou vide pour « sans URL »

Exemple : `http://127.0.0.1:8766/?period=7&status=success` affiche uniquement les runs en succès des 7 derniers jours.

### Filtres et affichage

- **Filtres** : Profil, Statut (succès / échec / en cours), Période (tous / 7 j / 30 j), Site / URL. Le total affiché et les cartes (succès, échecs, en cours) sont calculés sur les runs filtrés.
- **Graphique** : activité des 7 derniers jours (succès / échecs par jour).
- **Tableau** : 30 derniers runs (profil, URL, début, statut, durée). Bouton **Rafraîchir** et option **Rafraîchir auto (30 s)**.

### Exports

| Lien / Endpoint | Description |
|-----------------|-------------|
| `/api/health` | Health check. Réponse : `{"status": "ok", "service": "addon-dashboard"}`. |
| `/api/status` | Données brutes (JSON) : `runs`, `success_count`, `failure_count`. Accepte les paramètres de requête `profile`, `status`, `period` (7 ou 30), `url` pour filtrer. |
| `/api/export/csv` | Téléchargement CSV (profile, url, started_at, status, finished_at, duration_sec). Mêmes paramètres de filtrage. Les liens « Télécharger CSV » / « Télécharger JSON » de la page utilisent automatiquement les filtres en cours. |
| `/api/export/json` | Téléchargement JSON (même structure que `/api/status`, fichier `dashboard_metrics.json`). Mêmes paramètres de filtrage. |

Les réponses des routes API incluent les en-têtes CORS (`Access-Control-Allow-Origin: *`) pour permettre les appels depuis un autre domaine ; la méthode `OPTIONS` est gérée pour les requêtes preflight.

Les données proviennent de `data/addon_monitoring_metrics.json` (rempli par addon-monitoring lors des checkouts). Voir aussi [addons/addon-dashboard/README.md](../addons/addon-dashboard/README.md) et [addons/addon-monitoring/README.md](../addons/addon-monitoring/README.md).

---

## Add-on CAPTCHA (reCAPTCHA)

L’add-on **addon-captcha** permet de résoudre automatiquement reCAPTCHA v2 et v3 via un service externe.

### Activation

1. Ajouter `addon-captcha` dans `addons/addons.json` → `addons_enabled`.
2. Copier `data/addon_captcha_config.json.example` vers `data/addon_captcha_config.json`.
3. Renseigner la clé API et le fournisseur (voir ci-dessous).
4. Dans la **config site** (ex. `site_configs/norev.json`), ajouter `addon_captcha` dans `execution_settings.challenge_detection.solvers` pour que le moteur appelle le solveur en cas de défi détecté.

### Fournisseurs supportés

| Fournisseur | `captcha_provider` | reCAPTCHA v2 | reCAPTCHA v3 |
|-------------|--------------------|--------------|--------------|
| 2Captcha   | `2captcha`         | Oui          | Oui          |
| Anti-Captcha | `anticaptcha`    | Oui          | Oui          |
| CapMonster Cloud | `capmonster` ou `capmonster_cloud` | Oui | Oui |

### Fichier de configuration

Fichier : `data/addon_captcha_config.json`.

| Paramètre | Description |
|-----------|-------------|
| `captcha_api_key` | Clé API du fournisseur (obligatoire). |
| `captcha_provider` | `2captcha`, `anticaptcha` ou `capmonster` (défaut : `2captcha`). |
| `recaptcha_version` | `v2`, `v3` ou `auto` (détection selon la page ; défaut : `auto`). |
| `recaptcha_v3_action` | Action v3 si le site en utilise une (défaut : `verify`). |
| `anticaptcha_min_score` | Score minimum v3 pour Anti-Captcha (0.1–0.9 ; défaut : 0.3). |
| `capmonster_min_score` | Score minimum v3 pour CapMonster Cloud (défaut : 0.3). |

### Variables d’environnement

Elles surchargent le fichier si définies :

- **CAPTCHA_API_KEY** : clé API.
- **CAPTCHA_PROVIDER** : `2captcha`, `anticaptcha` ou `capmonster`.
- **RECAPTCHA_VERSION** : `v2`, `v3` ou `auto`.

---

## Tests

Depuis la racine du projet : `python -m unittest discover -s tests -p test_*.py` (ajoutez `-v` pour le mode verbeux). Ou Launcher **[15] Lancer les tests**. Sous Windows : double-cliquer sur `run_tests.bat` à la racine.

La suite couvre **70 tests** : addons (diff, lint, validate_selectors, dashboard, api, monitoring, audit, queue, scheduler, notifications, proxy, telemetry, video, i18n, captcha), migration et validation des site_configs. Voir [tests/README.md](../tests/README.md) pour le détail des fichiers de test et des prérequis (`site_configs/kofi.json`, `site_configs/norev.json` pour certains tests).

**CI (GitHub Actions)** : les tests sont exécutés automatiquement à chaque push et pull request sur les branches `main` et `master`. Workflows : `.github/workflows/tests.yml` (Python 3.10, 3.11, 3.12, 3.13 ; couverture) et `.github/workflows/config-check.yml` (vérification environnement et validation des site_configs via `python scripts/cli.py verify-env --site-configs`).

**Couverture en local** : `pip install -r requirements-dev.txt` (ou `pip install coverage`), puis `coverage run -m unittest discover -s tests -p test_*.py` et `coverage report -m` (optionnel : `coverage html` pour un rapport HTML dans `htmlcov/`). Sous Windows : double-cliquer sur **run_tests_with_coverage.bat** à la racine. Le fichier **.coveragerc** limite le rapport à `src/`, `addons/` et `scripts/`.

**Référence rapide** : Dashboard http://127.0.0.1:8766/ (Launcher [11]), API http://127.0.0.1:8765/ (Launcher [14]), Tests Launcher [15]. Voir [README racine](../README.md#référence-rapide) pour le tableau récapitulatif.

**Style (contributeurs)** : le projet utilise [.editorconfig](../.editorconfig) à la racine (indentation, encodage UTF-8, fin de ligne LF) pour un style cohérent. Voir [editorconfig.org](https://editorconfig.org).

---

## Dépannage

- **Dashboard vide ou « 0 run(s) »** : les données viennent de addon-monitoring. Vérifier que **addon-monitoring** est activé dans `addons/addons.json` (`addons_enabled`) et qu’au moins un checkout a été lancé (Launcher [3]). Les runs sont enregistrés dans `data/addon_monitoring_metrics.json`. Voir la section [Add-on Dashboard](#add-on-dashboard) et [addons/addon-monitoring/README.md](../addons/addon-monitoring/README.md).
- **Le Launcher ne démarre pas / erreur Python** : vérifier que Python 3 est installé (`python --version` ; 3.10 à 3.13 recommandé, testé en CI). Lancer [6] Installation / réparation des dépendances depuis le Launcher ou exécuter `python -B src/install_dependencies.py`.
- **Le navigateur ne s'ouvre pas** : s'assurer que Camoufox/Playwright est installé (`playwright install` ou `playwright install chromium`). Vérifier que le chemin vers le navigateur dans le profil ou les settings est correct.
- **Les champs ne sont pas remplis** : la config site peut être obsolète (sélecteurs changés). Utiliser [4] Site Recorder pour réenregistrer un parcours, ou [10] Outils config pour valider/diff les sélecteurs. Tester en mode live : `python scripts/validate_selectors.py site_configs/<site>.json --live [URL]`.
- **Timeout pendant le checkout / « Timeout waiting for selector »** : le site ou un élément met trop de temps à répondre. Augmenter les timeouts dans la config site (`settings`, `engine_defaults`) ou dans `data/settings.json` (speed_profiles, engine_defaults.delays). Vérifier la connexion et que le sélecteur ciblé existe bien (validate en `--live`).
- **Élément introuvable / phase bloquée** : le moteur attend un élément (bouton, champ) qui n’apparaît pas. Vérifier les sélecteurs dans la config (selector, selector_alt) et l’ordre des phases (`phases_order`). Utiliser `skip_if_not_found: true` pour les étapes optionnelles (ex. bannière cookies). Tester avec `validate_selectors.py --live [URL]` pour voir quels sélecteurs sont trouvés.
- **Champs de paiement dans une iframe non trouvés** : si le formulaire de carte ou les champs de paiement sont dans une iframe, la config site doit prévoir le bloc iframe (sélecteur de l’iframe, puis sélecteurs des champs à l’intérieur). Voir la section 3 (Fichier de Site) et la doc sur les iframes paiement (stratégie dans injection_engine). Réenregistrer avec [4] Site Recorder en laissant le focus dans l’iframe si nécessaire.
- **CAPTCHA bloquant** : activer addon-captcha dans `addons/addons.json`, configurer `data/addon_captcha_config.json` (clé API ; fournisseur : 2Captcha, Anti-Captcha ou CapMonster Cloud) et ajouter `addon_captcha` dans `execution_settings.challenge_detection.solvers` de la config site. Voir la section « Add-on CAPTCHA » ci-dessus.
- **Erreur "config invalide" ou "phases_order vide"** : lancer la migration des configs (Launcher [13] ou `python -B src/auto_to_site_config.py --migrate --dry-run` pour un aperçu).
- **Les tests échouent** : voir la section [Tests](#tests) ci-dessus (commande, Launcher [15], 70 tests). Vérifier que `site_configs/kofi.json` et `site_configs/norev.json` existent pour certains tests addons.
- **Menu en anglais** : Launcher [16] affiche le menu dans la locale courante (variable d'environnement `LOCALE=en` pour l'anglais). Ou exécuter `set LOCALE=en` avant de lancer le Launcher.
- **Sauvegarder les configs avant modification** : `python scripts/cli.py backup` (sauvegarde `site_configs/` dans `backups/`). Avec `--data` et/ou `--profiles` pour inclure `data/` et `profiles/`. Voir [scripts/README.md](../scripts/README.md).
- **Comparer ou fusionner deux configs site** : après regénération ou pour fusionner une override dans une base : `python scripts/cli.py diff site_configs/ancien.json site_configs/nouveau.json` et `python scripts/cli.py merge base.json override.json --out result.json`. Menu [10] Outils config propose aussi diff / lint / validate.
- **Valider la structure d’une config (schéma)** : le schéma JSON est dans `docs/schemas/site_config.schema.json` ; les scripts de validation (lint, verify-env --site-configs) vérifient la cohérence des champs sans nécessairement utiliser le schéma. Voir [docs/schemas/README.md](schemas/README.md).

### FAQ (dépannage)

- **Où lancer la vérification des configs ?** Depuis la racine du projet : `python scripts/cli.py verify-env --site-configs`. La CI exécute cette vérification (workflow config-check). Voir [Validation des configs en local](#validation-des-configs-en-local).
- **Le checkout s'arrête sur un champ ou un bouton — que faire ?** Vérifier les sélecteurs (selector, selector_alt) et l'ordre des phases dans la config site ; pour les étapes optionnelles (ex. bannière cookies), utiliser `skip_if_not_found: true`. Tester avec `validate_selectors.py --live [URL]`. Voir les entrées « Élément introuvable / phase bloquée » et « Les champs ne sont pas remplis » ci-dessus.
- **Où sont documentés les scripts et le CLI ?** [scripts/README.md](../scripts/README.md) et la section [Scripts](#scripts) ci-dessus (tableau, Validation des configs en local).

---

## Glossaire

| Terme | Description |
|-------|-------------|
| **site_config** | Fichier JSON dans `site_configs/` définissant pour un domaine les sélecteurs, phases, méthodes de checkout/paiement, réglages. |
| **selector / selector_alt** | Sélecteur CSS ou XPath pour cibler un élément ; `selector_alt` est une alternative utilisée si le premier échoue. |
| **phase** | Étape du parcours checkout (ex. add_to_cart, fill_shipping, payment). Ordre défini par `phases_order`. |
| **verify-env** | Vérification de l'environnement (data/, site_configs/, profiles/, structure). CLI : `python scripts/cli.py verify-env --site-configs`. |
| **lint** | Contrôle de cohérence d'une config site (sélecteurs, doublons, champs requis). CLI : `python scripts/cli.py lint site_configs/<fichier>.json`. |
| **CLI unifié** | Point d'entrée `scripts/cli.py` : sous-commandes backup, diff, merge, lint, validate, verify-env. |
| **config-check** | Workflow CI (`.github/workflows/config-check.yml`) qui exécute verify-env et lint des site_configs sur push/PR. |
| **speed_profile** | Profil de vitesse (ex. rapide, moyen, lent) qui définit les délais de frappe, clics et attentes pour un site. |

---

## Phases du Checkout et Logique de Robustesse

### Ordre d'exécution par phase

Pour chaque phase du checkout, le moteur [`injection_engine.py`](../src/injection_engine.py) suit cet ordre strict :

1. **Attente chargement page** : `page.wait_for_load_state("domcontentloaded")` ou `"load"` selon `execution_settings.phase_wait_load_state` (par défaut `domcontentloaded`).
2. **Attente éléments prêts** : `wait_for_phase_elements_ready()` vérifie que les sélecteurs des steps de la phase sont présents dans le DOM (timeout : `phase_ready_timeout_ms`).
3. **Exécution des steps** : remplissage des champs (input, dropdown), clics sur checkboxes, selon l'ordre défini dans `injection_phases[phase]`.
4. **Vérification et correction** : `verify_and_retry_phase()` contrôle **tous les champs** de la phase (input, dropdown, checkbox). Si un champ est incorrect, le moteur le corrige et revérifie, jusqu'à **3 tentatives** (configurable via `retry.field_max_attempts`).
5. **Détection erreurs** : si `execution_settings.check_errors_after_verify` est `true`, le moteur vérifie les messages d'erreur sur la page (via `error_handlers`).
6. **Capture d'écran** : `take_process_screenshot()` prend une capture avant de passer aux boutons de fin de phase.
7. **Boutons de fin de phase** : clics sur les boutons de validation (type `button` dans les steps), qui déclenchent la transition vers la phase suivante.

Ce workflow garantit que tous les champs sont corrects avant de valider la phase, réduisant les erreurs de formulaire.

### Phase paiement (phase_5) – Logique spécifique

La **phase paiement** (identifiée par `phase in ("phase_5", "phase_payment")` ou présence de `payment_methods`) applique une logique dédiée :

- **Timeout étendu** : `phase_5_ready_timeout_ms` (défaut 18000 ms, soit 18 s) au lieu du timeout standard, car les passerelles de paiement (Stripe, Mollie, PayTR) chargent des iframes ou scripts tiers.
- **Attente iframe** : si `phase_5_iframe_wait_selector` est défini (ex. `iframe[src*='stripe.com']`), le moteur attend explicitement que l'iframe soit attachée au DOM avant de remplir les champs.
- **Pas de reload** : si `phase_5_skip_reload` est `true`, le moteur ne tente pas de recharger la page en cas de timeout (utile pour les iframes chargées en asynchrone).
- **Attente initiale** : si `phase_5_initial_wait_sec` est défini, le moteur attend ce délai (en secondes) avant de commencer la phase paiement.

**Exemple de configuration** (extrait de `site_configs/norev.json`) :

```json
"execution_settings": {
  "phase_5_ready_timeout_ms": 18000,
  "phase_5_iframe_wait_selector": "iframe[src*='mollie']",
  "phase_5_skip_reload": true,
  "phase_5_initial_wait_sec": 2
}
```

**Références** : [injection_engine.py lignes 4160-4177](../src/injection_engine.py), section 4 du plan.

### Phase finale – Capture de confirmation

Après le paiement (ou la dernière phase active), le moteur attend la **page de confirmation** :

- **Attente confirmation** : `_wait_for_final_page()` attend que l'un des `confirmation_selectors` soit visible (timeout : `confirmation_timeout_ms`, défaut 12000 ms).
- **Capture d'écran** : `take_process_screenshot(page, pm, site_name, "process_completed", ...)` est appelée après confirmation.
- **Extraction données** : optionnel – le moteur peut extraire le numéro de commande, montant total, etc. (non implémenté par défaut ; voir section 67 du plan pour extension).

**Configuration** :

```json
"execution_settings": {
  "final_phase_wait": {
    "enabled": true,
    "wait_seconds": 8,
    "confirmation_timeout_ms": 12000,
    "confirmation_selectors": [
      "[class*='confirmation']",
      "[class*='thank-you']",
      "[class*='order-complete']",
      "h1:has-text('Merci')"
    ]
  }
}
```

**Références** : [auto_to_site_config.py lignes 298-309](../src/auto_to_site_config.py), section 5 du plan.

---

## Modes de Checkout et Méthodes de Paiement

### Achat sans compte (guest)

**Configuration** : `settings.checkout_method_preference: "guest"` dans le site config.

**Comportement** : le moteur exécute toutes les phases dans l'ordre (`phases_order`) et remplit les champs du formulaire (email, nom, adresse, etc.) sans étape de login. C'est le mode par défaut pour la plupart des sites.

**Exemple** :

```json
"settings": {
  "checkout_method_preference": "guest"
},
"checkout_methods": {
  "guest": {
    "target_phase": null,
    "steps": [],
    "skip_phases": []
  }
}
```

### Achat avec compte (connecté)

Pour un checkout connecté, deux approches :

1. **Login dans une phase dédiée** : ajouter des steps `email_login` et `password_login` dans `phase_2` ou une phase dédiée, avec les sélecteurs correspondants.
2. **Méthode express** (PayPal, Shop Pay) : voir section suivante.

**Données** : les identifiants sont stockés dans `profiles/<profil>/metadata.json` → `identity.account_password` ou `identity.site_passwords[domaine]`.

**Référence** : section 69 du plan (Account creation / login flow), section 121 du plan (synthèse modes de checkout).

### Achat avec PayPal

**Configuration** : `settings.checkout_method_preference: "paypal"` + bloc `checkout_methods.paypal`.

**Comportement** : à la phase ciblée (`target_phase`, ex. `phase_2`), le moteur exécute les steps définis (ex. clic sur le bouton PayPal), puis **saute les phases** listées dans `skip_phases` (formulaire, shipping, paiement classique). Le checkout continue sur le site PayPal (redirection externe), puis revient sur le site marchand pour confirmation.

**Exemple** (extrait de `site_configs/norev.json`) :

```json
"settings": {
  "checkout_method_preference": "paypal"
},
"checkout_methods": {
  "paypal": {
    "target_phase": "phase_2_checkout_info",
    "steps": ["select_paypal_provider"],
    "skip_phases": [
      "phase_2_checkout_info",
      "phase_3_shipping_choice",
      "phase_4_payment"
    ]
  }
}
```

**Champs spécifiques PayPal** : `phone_paypal`, `country_paypal`, `email_paypal` (formats adaptés à PayPal) – remplis depuis l'identité du profil.

**Référence** : section 121.4 du plan.

### Achat avec Shop Pay (Shopify)

Similaire à PayPal, mais pour Shopify : clic sur le bouton Shop Pay, puis checkout externe sur les serveurs Shopify.

**Exemple** :

```json
"settings": {
  "checkout_method_preference": "shop_pay"
},
"checkout_methods": {
  "shop_pay": {
    "target_phase": "phase_2_checkout_info",
    "steps": ["select_shop_pay_provider"],
    "skip_phases": ["phase_2_checkout_info", "phase_3_shipping_choice", "phase_4_payment"]
  }
}
```

**Référence** : section 121.5 du plan, [site_configs/norev.json](../site_configs/norev.json).

### Paiement par carte (Stripe, Mollie, Payline)

**Configuration** : bloc `payment_methods` avec `target_phase: "phase_5"` (ou `phase_payment`) et steps pour remplir les champs de carte dans une iframe ou un formulaire.

**Iframes paiement** : si les champs de carte sont dans une iframe (Stripe, Mollie), le moteur utilise `fill_iframe_input()` pour cibler l'iframe puis remplir les champs à l'intérieur. Voir la section [Phase paiement](#phase-paiement-phase_5--logique-spécifique) ci-dessus pour les paramètres `phase_5_iframe_wait_selector`, `phase_5_skip_reload`.

**Exemple** (carte Mollie) :

```json
"payment_methods": {
  "mollie_card": {
    "target_phase": "phase_5",
    "steps": ["mollie_cardholder_name", "mollie_card_number", "mollie_expiry_date", "mollie_verification_code"],
    "skip_phases": []
  }
}
```

Les sélecteurs des champs (ex. `mollie_card_number`) sont définis dans `selectors`, avec `interaction: "input"` et éventuellement un préfixe `iframe` dans le sélecteur pour indiquer qu'ils sont dans une iframe.

**Référence** : sections 4, 28, 81 du plan.

---

## Plateformes E-commerce Supportées

Le moteur détecte automatiquement la plateforme e-commerce du site (PrestaShop, Shopify, WooCommerce, etc.) lors de la génération du site config via [`auto_to_site_config.py`](../src/auto_to_site_config.py). Cette détection permet d'appliquer des **templates** (sélecteurs par défaut, confirmation_selectors, cart_verification) adaptés à chaque plateforme.

### Plateformes détectables

| Plateforme | Patterns de détection | Sélecteurs spécifiques |
|------------|----------------------|------------------------|
| **PrestaShop** | `#f-`, `input[id^='f-']`, `.blockcart`, `ps_checkout` | IDs formulaires dynamiques `#f-{name}_{id}`, cart `.cart-item`, confirmation `#order-confirmation` |
| **Shopify** | `form[action*='/cart']`, `.shopify`, `[data-shopify`, `.myshopify.com` | Cart `.cart-item`, `.cart__item`, drawer `#CartDrawer`, confirmation `[class*='thank-you']` |
| **WooCommerce** | `.woocommerce`, `woocommerce_`, `wc_add_to_cart` | Cart `.woocommerce-cart-form tr.cart_item`, confirmation `.woocommerce-order` |
| **BigCommerce** | `.bigcommerce`, `data-cart`, `/cart.php` | Cart `.cart-item`, confirmation `[class*='order-confirmation']` |
| **Magento** | `Magento_`, `.minicart`, `checkout-cart` | Cart `.minicart-items .product-item`, confirmation `.checkout-success` |
| **Wix** | `wix-ecommerce`, `[data-hook` | Cart `[data-hook='cart-item']`, confirmation `[data-hook='order-confirmation']` |

**Fichier de référence** : [`data/platform_templates.json`](../data/platform_templates.json) – contient les patterns de détection et les templates par plateforme.

### Utilisation des templates

Lors de la génération d'un site config (`python -B src/auto_to_site_config.py`), le moteur :

1. **Détecte la plateforme** via `detect_platform()` en analysant les sélecteurs et l'URL de la session enregistrée.
2. **Charge le template** correspondant depuis `platform_templates.json`.
3. **Fusionne les valeurs** du template (cart_verification, confirmation_selectors) avec les valeurs générées depuis la session, en donnant priorité aux valeurs enregistrées.

**Avantages** :

- **Sélecteurs de secours** : si un sélecteur enregistré casse, le template fournit des alternatives génériques.
- **Configuration minimale** : les sites sur plateformes connues héritent automatiquement des bonnes pratiques (cart_verification, confirmation_selectors).
- **Résilience** : les templates incluent plusieurs variantes de sélecteurs (ex. `.cart-item`, `.cart__item`, `.CartItem` pour Shopify).

**Référence** : section 10 du plan, [auto_to_site_config.py lignes 78-148](../src/auto_to_site_config.py).

---

## Priorité des Sélecteurs (Playwright Best Practices)

Le moteur génère et utilise les sélecteurs selon les **bonnes pratiques Playwright** : privilégier les attributs stables (`data-testid`, `name`, `aria-label`) plutôt que les sélecteurs CSS fragiles (classes, nth-child).

### Ordre de priorité (du plus robuste au plus fragile)

1. **`data-testid`** (getByTestId) : `[data-testid="email-input"]` – le plus stable, recommandé par Playwright.
2. **`name`** : `input[name="email"]` – stable pour les formulaires.
3. **`aria-label`** / **label associé** : `[aria-label="Email"]`, `label:has-text("Email") + input` – accessibilité et résilience.
4. **`placeholder`** : `input[placeholder*="Email"]` – moins stable (texte peut changer).
5. **`id`** : `#email-field` – stable si l'ID n'est pas dynamique.
6. **CSS générique / XPath** : `.form-input.email`, `div > div > input` – fragile, en dernier recours.

### Génération automatique

Le script [`recorder_script.py`](../src/recorder_script.py) (injecté par [`site_recorder.py`](../src/site_recorder.py)) capture automatiquement ces attributs lors de l'enregistrement :

- `element_testid` (data-testid)
- `element_name` (name)
- `element_aria_label` (aria-label)
- `element_placeholder` (placeholder)
- `field_label` (label associé via `<label for="id">` ou parent `<label>`)

La fonction [`generate_selector_config()`](../src/auto_to_site_config.py) (lignes 863-1012) utilise ces attributs pour générer le `selector` principal et les `selector_alt` par ordre de priorité.

**Exemple de sélecteur généré** :

```json
"email": {
  "selector": "[data-testid='email-input']",
  "selector_alt": [
    "input[name='email']",
    "input[aria-label='Email']",
    "input[placeholder*='Email']",
    "#email-field"
  ],
  "interaction": "input",
  "verify_as": "text"
}
```

**Références** : section 23 du plan, [recorder_script.py lignes 74-117](../src/recorder_script.py), [auto_to_site_config.py lignes 863-1012](../src/auto_to_site_config.py).

---

## Modes de Remplissage et Types d'Interaction

Le moteur utilise différents **types d'interaction** selon la nature de l'élément (champ texte, bouton, dropdown, checkbox).

### Types d'interaction

| Type | Usage | Fonction utilisée | Comportement |
|------|-------|-------------------|--------------|
| **`input`** | Champs texte, email, password, tel | [`secure_fill_input()`](../src/injection_engine.py) | Frappe caractère par caractère avec `press_sequentially()` (délais aléatoires) |
| **`button`** | Boutons, liens | [`human_click()`](../src/injection_engine.py) | Scroll vers l'élément, puis clic (ou tap si mobile) |
| **`dropdown`** | Menus déroulants (`<select>`) | [`handle_dropdown_input()`](../src/injection_engine.py) | Ouverture, recherche de l'option, sélection |
| **`dropdown_paytr`** | Dropdowns PayTR (spécifiques) | [`handle_dropdown_paytr()`](../src/injection_engine.py) | Clic sur le dropdown, recherche puis clic sur l'option |
| **`checkbox`** | Cases à cocher | [`human_click()`](../src/injection_engine.py) | Clic sur la checkbox (géré via `checkboxes` dans la config) |

### Comportements par type

#### Input (frappe humaine)

Le moteur utilise `page.locator(selector).press_sequentially(value)` avec des délais aléatoires issus de `human_behavior.typing_delay` (ex. `[28, 85]` ms entre chaque touche) et `speed_profile` (rapide, moyen, lent).

**Référence** : [`human_typing.py`](../src/human_typing.py), `human_behavior` dans la config site.

#### Button (clic avec scroll)

Le moteur scrolle vers l'élément (`scroll_into_view`), attend un court délai (`scroll_before_click`), puis effectue un clic. Si le profil est mobile (`device_key: "mobile"`), le moteur utilise `tap()` au lieu de `click()`.

**Référence** : [`injection_engine.py`](../src/injection_engine.py) fonction `human_click()`, `_click_or_tap()`.

#### Dropdown (sélection)

Le moteur ouvre le dropdown, recherche l'option correspondant à la valeur attendue (texte ou value), puis la sélectionne. Pour les dropdowns avec recherche (ex. pays), le moteur peut taper le début du nom pour filtrer les options.

**Référence** : [`dropdown_helper.py`](../src/dropdown_helper.py), fonction `handle_dropdown_input()`.

### Détection automatique

Le type d'interaction est détecté automatiquement lors de l'enregistrement via [`detect_interaction_type()`](../src/auto_to_site_config.py) (lignes 813-860) :

- `BUTTON`, `A`, `INPUT:submit`, `INPUT:button` → `interaction: "button"`
- `INPUT:text`, `INPUT:email`, `INPUT:tel`, `TEXTAREA` → `interaction: "input"`
- `SELECT` → `interaction: "dropdown"`
- `INPUT:checkbox` → géré via `checkboxes` au lieu de `selectors`

**Référence** : section 7 du plan, [auto_to_site_config.py lignes 187-201](../src/auto_to_site_config.py).

---

## Voir aussi

- [CONTRIBUTING.md](../CONTRIBUTING.md) — Comment contribuer (tests, couverture, style)
- [SECURITY.md](../SECURITY.md) — Politique de sécurité (signalement des vulnérabilités)
- [README — Publication](../README.md#publication-tag) — Checklist avant tag (tests, VERSION, CHANGELOG, tag et push)
- [README.md](README.md) — Index de la documentation (ce dossier)
- [src/README.md](../src/README.md) — Modules principaux (checkout_runner, injection_engine, addons_loader, etc.)
- [addons/README.md](../addons/README.md) — Liste des add-ons et configuration
- [data/README.md](../data/README.md) — Fichiers de config (add-ons, settings)
- [site_configs/README.md](../site_configs/README.md) — Configurations par site (création, migration, validation)
- [tests/README.md](../tests/README.md) — Lancer les tests (Launcher [15])
- [docs/plan_suite.md](plan_suite.md) — Plan de livraison et évolutions récentes (changelog) ; section 6 Référence rapide (hooks, prérequis Python, publication)
- [ROADMAPplansiterecorder robustesse.md](../ROADMAPplansiterecorder robustesse.md) — Plan site recorder robustesse (Phase 1 et 2 ; récap Phase 2 : CLI, CI, doc)