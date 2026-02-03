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

---

## 3. Fichier de Site (ex: `sites/norev.json`)

Ce fichier définit la stratégie pour un site web spécifique.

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

#### Phases et chargement
Avant chaque phase, le moteur :
1. Attend que la page soit au moins en état `domcontentloaded` (`wait_for_load_state`).
2. Attend que les éléments nécessaires à la phase soient présents (sélecteurs des steps).
3. En phase paiement (phase_5), applique une logique dédiée : attente iframe si configurée, pas de reload si `phase_5_skip_reload` est activé.

Avant de valider la fin d'une phase (clic sur le bouton de transition), tous les champs de la phase sont vérifiés ; en cas d'erreur, correction puis revérification (jusqu'à 3 tentatives par défaut). Une capture d'écran est prise après cette vérification et avant le clic sur le bouton.

#### Phase paiement
La phase paiement (phase_5 / phase_payment) utilise des paramètres spécifiques :
- **Attente iframe** : si `phase_5_iframe_wait_selector` est défini, le moteur attend que l'iframe soit attachée avant de remplir les champs (Mollie, Stripe, Payline, etc.).
- **Pas de reload** : si `phase_5_skip_reload` est `true`, la page n'est pas rechargée en cas de timeout éléments (évite de casser un chargement asynchrone).
- **Types d'interaction** : `button`, `input`, `dropdown_paytr`, ou champs dans iframe (`fill_iframe_input`).

#### Phase finale (confirmation)
Après le dernier clic de paiement, le moteur attend la page de confirmation via `final_phase_wait` :
- Attente qu'au moins un des `confirmation_selectors` soit visible (`confirmation_timeout_ms`).
- Une capture d'écran `process_completed` est prise après chargement de la page de confirmation.
- Les sélecteurs génériques par défaut incluent `[class*='confirmation']`, `[class*='success']`, `[class*='thank-you']`, `[class*='order-complete']`.

#### Modes de remplissage et interaction
Chaque step est associé à un type d'interaction (défini dans `selectors` via `interaction`) :

| Type | Comportement |
| --- | --- |
| `input` | Saisie caractère par caractère via `press_sequentially` (délais issus de `typing_behavior`). |
| `button` | Clic ou tap (en profil mobile) après scroll vers l'élément. |
| `dropdown` / `dropdown_paytr` | Ouverture du sélecteur, recherche de l'option, sélection. |

En profil mobile, les clics utilisent le **tap** au lieu du click. Les paramètres `typing_behavior` et `click_behavior` dans la config globale s'appliquent à ces interactions.

#### Iframes paiement
Pour les champs de paiement dans une iframe (Mollie, Stripe, Payline), le moteur attend que l'iframe soit attachée (`phase_5_iframe_wait_selector`) puis remplit les champs via `fill_iframe_input`. Sur certains sites, désactiver le reload en phase paiement (`phase_5_skip_reload: true`) évite de casser un chargement asynchrone. Si les clics dans l'iframe échouent (cross-origin), activer l'option navigateur `disable_coop` (voir doc Camoufox) peut être nécessaire.

#### Add-ons
Les fonctionnalités optionnelles sont fournies sous forme d'add-ons (répertoire `addons/`). Activer un add-on en l'ajoutant dans `addons/addons.json` → `addons_enabled`. Chaque add-on déclare ses hooks dans `manifest.json` et enregistre ses callbacks via `register(register_hook)` dans `__init__.py`. Hooks fournis par le core : `before_run`, `after_run`, `before_phase`, `after_phase`, `on_step_failure`, `on_checkout_success`, `on_checkout_failure`, `config_loaded`. Voir `addons/README.md`.

#### Modes de checkout et méthodes de paiement
- **checkout_methods** : définit les modes de passage de commande (guest = invité sans compte, compte = connexion, shop_pay / paypal = paiement express). La préférence est dans `settings.checkout_method_preference` (ex. `"guest"`).
- **payment_methods** : définit les méthodes de paiement (carte, PayPal, Shop Pay, Mollie, etc.). Chaque méthode a `target_phase` (souvent phase_4 ou phase_5) et `steps` (sélecteurs à remplir ou cliquer). La préférence est dans `settings.payment_method_preference`.
- **shipping_methods** : définit les méthodes de livraison (point relais, domicile, etc.) avec `target_phase` et `steps`. La préférence est dans `settings.shipping_method_preference`.

#### Retry et gestion des erreurs
- **retry** : `field_max_attempts` (défaut 3) = nombre de tentatives de correction par champ avant abandon ; `phase_max_attempts` = tentatives par phase ; `delay_between_attempts_sec` = délai entre tentatives.
- **execution_settings.error_handlers** : liste de règles `{ "trigger_text": "texte sur la page", "fatal_if_match": true }` pour détecter un message d'erreur et arrêter le processus.
- En cas d'échec après retries, le moteur prend une capture d'écran et arrête le checkout.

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
- **Outils config [10]** : menu diff / lint / validate des site_config. En CLI : `python scripts/diff_config.py`, `scripts/lint_config.py`, `scripts/validate_selectors.py`.
- **Dashboard [11]** : interface web http://127.0.0.1:8766/ (filtres, exports CSV/JSON, pré-filtres par URL). Voir la section [Add-on Dashboard](#add-on-dashboard).
- **Checkout depuis la file [12]** : consomme un élément de la file addon-queue (`data/addon_queue.json`) et lance le checkout.
- **Migrer site_configs [13]** : applique les paramètres par défaut manquants à tous les JSON de `site_configs/`.
- **API serveur [14]** : lance addon-api (http://127.0.0.1:8765/health et /status).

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

| Paramètre | Description | Exemple |
| :--- | :--- | :--- |
| `selector` | Le sélecteur CSS pour trouver l'élément. | `"input#email"` |
| `interaction` | Le type d'interaction à effectuer. | `"input"`, `"button"`, `"dropdown"` |
| `wait_after` | Temps d'attente (en s) après l'interaction. | `2.0` |
| `product_selector` | (Pour `add_to_cart_button`) Permet de trouver le bouton "Ajouter au panier" spécifique à un produit sur une page de listing. `{product_handle}` est remplacé par la fin de l'URL du produit. | `"div.product-item:has(a[href*='{product_handle}'])"` |

---

## Scripts

Référence rapide des scripts (depuis la racine du projet). Voir aussi Launcher [10] à [16].

| Script | Usage |
|--------|--------|
| `scripts/run_dashboard.py` | Dashboard web (http://127.0.0.1:8766/), Launcher [11] |
| `scripts/run_api.py` | API REST (http://127.0.0.1:8765/), Launcher [14] |
| `scripts/validate_selectors.py <config> [--live [URL]]` | Valider sélecteurs ; `--live` = vérification navigateur |
| `scripts/print_launcher_menu.py` | Afficher le menu en locale (env LOCALE), Launcher [16] |
| `scripts/run_migrate_configs.py` | Migrer site_configs (défauts), Launcher [13] |
| `scripts/run_checkout_from_queue.py` | Checkout depuis la file (addon-queue), Launcher [12] |
| `scripts/run_config_tools.py` | Menu diff / lint / validate, Launcher [10] |
| `scripts/diff_config.py`, `lint_config.py` | Diff ou lint d'une config (voir option [10]) |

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

**CI (GitHub Actions)** : les tests sont exécutés automatiquement à chaque push et pull request sur les branches `main` et `master`. Workflow : `.github/workflows/tests.yml` (Python 3.10, 3.11, 3.12, 3.13). Un rapport de **couverture** (`coverage report -m`) est affiché dans les logs de la CI.

**Couverture en local** : `pip install -r requirements-dev.txt` (ou `pip install coverage`), puis `coverage run -m unittest discover -s tests -p test_*.py` et `coverage report -m` (optionnel : `coverage html` pour un rapport HTML dans `htmlcov/`). Sous Windows : double-cliquer sur **run_tests_with_coverage.bat** à la racine. Le fichier **.coveragerc** limite le rapport à `src/`, `addons/` et `scripts/`.

**Référence rapide** : Dashboard http://127.0.0.1:8766/ (Launcher [11]), API http://127.0.0.1:8765/ (Launcher [14]), Tests Launcher [15]. Voir [README racine](../README.md#référence-rapide) pour le tableau récapitulatif.

**Style (contributeurs)** : le projet utilise [.editorconfig](../.editorconfig) à la racine (indentation, encodage UTF-8, fin de ligne LF) pour un style cohérent. Voir [editorconfig.org](https://editorconfig.org).

---

## Dépannage

- **Dashboard vide ou « 0 run(s) »** : les données viennent de addon-monitoring. Vérifier que **addon-monitoring** est activé dans `addons/addons.json` (`addons_enabled`) et qu’au moins un checkout a été lancé (Launcher [3]). Les runs sont enregistrés dans `data/addon_monitoring_metrics.json`. Voir la section [Add-on Dashboard](#add-on-dashboard) et [addons/addon-monitoring/README.md](../addons/addon-monitoring/README.md).
- **Le Launcher ne démarre pas / erreur Python** : vérifier que Python 3 est installé (`python --version` ; 3.10 à 3.13 recommandé, testé en CI). Lancer [6] Installation / réparation des dépendances depuis le Launcher ou exécuter `python -B src/install_dependencies.py`.
- **Le navigateur ne s'ouvre pas** : s'assurer que Camoufox/Playwright est installé (`playwright install` ou `playwright install chromium`). Vérifier que le chemin vers le navigateur dans le profil ou les settings est correct.
- **Les champs ne sont pas remplis** : la config site peut être obsolète (sélecteurs changés). Utiliser [4] Site Recorder pour réenregistrer un parcours, ou [10] Outils config pour valider/diff les sélecteurs. Tester en mode live : `python scripts/validate_selectors.py site_configs/<site>.json --live [URL]`.
- **CAPTCHA bloquant** : activer addon-captcha dans `addons/addons.json`, configurer `data/addon_captcha_config.json` (clé API ; fournisseur : 2Captcha, Anti-Captcha ou CapMonster Cloud) et ajouter `addon_captcha` dans `execution_settings.challenge_detection.solvers` de la config site. Voir la section « Add-on CAPTCHA » ci-dessus.
- **Erreur "config invalide" ou "phases_order vide"** : lancer la migration des configs (Launcher [13] ou `python -B src/auto_to_site_config.py --migrate --dry-run` pour un aperçu).
- **Les tests échouent** : voir la section [Tests](#tests) ci-dessus (commande, Launcher [15], 70 tests). Vérifier que `site_configs/kofi.json` et `site_configs/norev.json` existent pour certains tests addons.
- **Menu en anglais** : Launcher [16] affiche le menu dans la locale courante (variable d'environnement `LOCALE=en` pour l'anglais). Ou exécuter `set LOCALE=en` avant de lancer le Launcher.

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