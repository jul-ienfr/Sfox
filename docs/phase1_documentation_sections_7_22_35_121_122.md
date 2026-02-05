# Documentation complémentaire Phase 1 - Sections 7, 22, 35, 121, 122

Cet document complète `docs/guide.md` avec les sections manquantes de la Phase 1.

---

## Section 7: Modes de remplissage et interaction

### Vue d'ensemble

Chaque champ (`selector`) dans le fichier de configuration possède un mode **`interaction`** qui détermine comment le bot va remplir ou manipuler cet élément :

| Mode | Description | Utilisation |
|------|-------------|------------|
| `input` | Remplissage texte avec délai aléatoire entre les touches | Champs texte (email, adresse, téléphone) |
| `button` | Clic simple sur un élément bouton | Boutons de validation, clics de phase |
| `dropdown` | Sélection dans une liste déroulante native HTML | `<select>`, listes pays/régions |
| `dropdown_paytr` | Sélection spécialisée pour PayTR (JavaScript inject) | Formulaire de paiement PayTR |
| `checkbox` | Cocher/décocher une case | Acceptation CGV, newsletters |
| `type` | Alias pour `input` (compatibilité) | Identique à `input` |
| `fill` | Alias pour `input` (compatibilité) | Identique à `input` |

### Configuration par mode

#### Mode `input`
```json
{
  "email": {
    "selector": "input[type='email']",
    "interaction": "input",
    "wait_after": 0.3,
    "press_sequentially": true,
    "verify_as": "text"
  }
}
```

**Options** :
- `press_sequentially` (défaut: true) : frapper les touches une par une avec délai aléatoire
- `verify_as` : vérification après remplissage (`text` par défaut, ou `digits_only` pour les champs numériques)
- `wait_after` : délai d'attente après remplissage (secondes)

#### Mode `button`
```json
{
  "validate_phase_button": {
    "selector": "button[type='submit']",
    "interaction": "button",
    "wait_after": 2.0,
    "execute_in_order": false
  }
}
```

**Options** :
- `execute_in_order` (défaut: false) : cliquer dans l'ordre strict des étapes de la phase
- `wait_after` : délai après le clic (secondes)
- `skip_if_not_found` : continuer si le bouton n'existe pas (étape optionnelle)

#### Mode `dropdown`
```json
{
  "country": {
    "selector": "select[name='country']",
    "interaction": "dropdown",
    "wait_after": 0.5,
    "select_by": "value"
  }
}
```

**Options** :
- `select_by` : `value` (valeur de l'option), `text` (texte affiché), `index` (position)
- Sélection intelligente : le bot cherche l'option correspondant à la valeur

#### Mode `dropdown_paytr`
```json
{
  "paytr_card_holder": {
    "selector": ".paytr-cardholder",
    "interaction": "dropdown_paytr",
    "wait_after": 0.5
  }
}
```

Utilisé pour les formulaires PayTR où les éléments sont générés en JavaScript.

### Profils mobiles

Lorsque le profil detecte un mode **mobile** (appareils tactiles, userAgent Android/iOS) :
- Mode `button` utilise **tap** (toucher) au lieu de **click** (clic souris)
- Mode `input` utilise toujours le clavier logiciel
- Délais `wait_after` sont augmentés de 20-30%

Configuration détection mobile dans `identity` du profil :
```json
{
  "identity": {
    "device_type": "mobile",
    "fingerprint": {
      "userAgent": "Mozilla/5.0 (Linux; Android 14...)",
      "maxTouchPoints": 10
    }
  }
}
```

### Autocomplete et suggestions

Certains champs déclenchent des **suggestions de remplissage automatique** (navigateur ou site). Pour ces champs, ajoutez `autocomplete_aware: true` :

```json
{
  "email": {
    "selector": "input[type='email']",
    "interaction": "input",
    "autocomplete_aware": true,
    "wait_after": 0.8
  }
}
```

Le bot attendera alors plus longtemps après le remplissage pour que les suggestions se ferment.

---

## Section 22: Site configs et profils de référence

### Configuration de référence (REFERENCE_CONFIGS)

Le système `auto_to_site_config.py` utilise des **configurations de référence** pour apprendre la structure standard d'un site.json :

```python
REFERENCE_CONFIGS = [
    "norev.json",        # Site marchand général
    "kofi.json",         # Ko-fi (plateforme donation)
    "paytr.json",        # PayTR (Turkish payment gateway)
    "otto-models.json",  # PrestaShop
    "ngenius_payments.json"  # N Genius (payment)
]
```

**Rôle de chaque référence** :
- **norev.json** : Configuration la plus complète, utilisée comme base principale
- **kofi.json** : Cas spécial (donation, pas panier), pour les sites de collecte
- **paytr.json** : Gestion des champs spécialisés turcs (ville, district, ville PayTR)
- **otto-models.json** : PrestaShop specifics (id format `#f-*`, checkout phases)
- **ngenius_payments.json** : Configuration minimale pour payment-only

### Speed Profiles et compatibilité

Le système **speed_profile** (rapide, moyen, lent) est compatible avec les profils fingerprint du bot :

| Speed Profile | Timing de frappe | Delays clics | Scroll | Cas d'usage |
|---|---|---|---|---|
| `rapide` | 28-85ms par touche | 0.1-0.3s | Pas de delay | Bot automatisé, sites rapides |
| `moyen` | 60-120ms par touche | 0.3-0.8s | 0.3s avant clic | Comportement normal |
| `lent` | 100-200ms par touche | 0.5-1.5s | 0.5s avant clic | Sites anti-bot strictes |

**Configuration dans site_config** :
```json
{
  "speed_profile": "moyen",
  "human_behavior": {
    "typing_delay": [60, 120],
    "click_duration": 0.15,
    "scroll_before_click": true
  }
}
```

**Fusion des configs** (ordre de priorité) :
1. Paramètres explicites du site (`site_config.json`)
2. Speed profile indiqué dans le site (`speed_profile`)
3. Profil du fingerprint (`identity.device_type`, `fingerprint.userAgent`)
4. Profil global par défaut (`data/settings.json` → `default_speed_profile`)

### Compatibilité avec ProfileManager

Les profils fingerprint et les speed_profiles sont fusionnés par `injection_engine.py` :

```python
speed_config = app_config.get_merged_speed_config(config)
merged_config["typing_behavior"] = speed_config["typing_behavior"]
merged_config["_is_mobile"] = (device_type == "mobile" or maxTouchPoints > 0)
```

---

## Section 35: Gestion des erreurs et retry

### Stratégie de retry

Le bot utilise une **stratégie de retry multi-niveaux** configurable dans `retry` et `execution_settings` :

```json
{
  "retry": {
    "navigation_max_attempts": 3,
    "phase_max_attempts": 3,
    "field_max_attempts": 3,
    "delay_between_attempts_sec": 2
  }
}
```

**Niveaux de retry** :
- **Navigation** : réessai de `page.goto(url)` si la page ne charge pas
- **Phase** : réessai de la phase complète si des éléments ne sont pas trouvés
- **Field** : réessai de remplissage d'un champ spécifique (3 tentatives par défaut)

### Détection d'erreurs (error_handlers)

Les erreurs sont détectées via **patterns textuels** définies dans `execution_settings.error_handlers` :

```json
{
  "execution_settings": {
    "error_handlers": [
      {
        "error_type": "product_sold_out",
        "selectors": [
          "text:has('produit indisponible')",
          "text:has('out of stock')",
          "[class*='unavailable']"
        ],
        "action": "stop"
      },
      {
        "error_type": "network_error",
        "selectors": ["text:has('network error')"],
        "action": "retry"
      }
    ]
  }
}
```

**Actions possibles** :
- `stop` : arrêter complètement le checkout
- `retry` : réessayer la phase actuelle
- `screenshot` : capturer l'écran et continuer
- `skip` : ignorer l'erreur et passer à la phase suivante

### Logs structurés et screenshots d'échec

Chaque **failure** est enregistrée avec :
1. **Timestamp** : date/heure de l'erreur
2. **Phase** : nom de la phase (`phase_1`, `phase_2`, etc.)
3. **Step** : étape échouée (nom du champ)
4. **Screenshot** : sauvegardé dans `profiles/<nom>/screenshots/` avec timestamp
5. **Message** : description de l'erreur

Fichiers de log :
- `profiles/<nom>/logs/checkout.log` : logs texte
- `profiles/<nom>/screenshots/<date>_<phase>_fail.png` : captures d'erreur

### Vérification post-remplissage (verify_and_retry_phase)

Après chaque phase, le bot vérifie que **tous les champs requis** sont bien remplis :

```python
fields_to_verify = [all_fillable_steps]  # input, dropdown, checkbox
if not verify_and_retry_phase(page, config, logger, data_map, fields_to_verify):
    logger.write("!!", "Verification failed after retries", "RED")
    return False
```

**Options de vérification** :
- `verify_as: "text"` : compare la valeur texte du champ
- `verify_as: "digits_only"` : compare les chiffres seulement (phone, zip)
- `verify_as: "selected_text"` : pour les dropdowns, vérifie l'option sélectionnée

---

## Section 121: Modes de checkout et méthodes de paiement

### Modes de checkout (checkout_method_preference)

Le bot supporte plusieurs **modes de checkout** selon le site :

```json
{
  "settings": {
    "checkout_method_preference": "guest"
  },
  "checkout_methods": {
    "guest": {
      "description": "Mode invité, remplissage manuel",
      "target_phase": "phase_1",
      "steps": []
    },
    "account": {
      "description": "Connexion/création de compte",
      "target_phase": "phase_1",
      "steps": ["login_email", "login_password", "login_button"]
    },
    "paypal": {
      "description": "Redirect vers PayPal",
      "target_phase": "phase_payment",
      "steps": ["paypal_button"]
    },
    "shop_pay": {
      "description": "Shop Pay (Shopify)",
      "target_phase": "phase_2",
      "steps": ["shop_pay_button"]
    }
  }
}
```

**Mode `guest`** (défaut) :
- Pas de connexion requise
- Remplissage complet du formulaire (email, adresse, paiement)
- Idéal pour tester rapidement

**Mode `account`** :
- Connexion avec email/mot de passe
- Utilise le profil pour récupérer les identifiants
- Adresse de livraison pré-remplie après connexion

**Mode `paypal` / `shop_pay`** :
- Redirection vers une page externe
- Pas de remplissage manuel requis
- Nécessite une attente spécifique pour la confirmation

### Méthodes de paiement (payment_method_preference)

Chaque **méthode de paiement** correspond à une phase et à des étapes :

```json
{
  "settings": {
    "payment_method_preference": "card"
  },
  "payment_methods": {
    "card": {
      "description": "Carte bancaire",
      "target_phase": "phase_5",
      "steps": ["card_number", "card_name", "expiry", "cvv"],
      "is_payment_click_only": false
    },
    "paypal": {
      "description": "PayPal",
      "target_phase": "phase_payment",
      "steps": ["paypal_button"],
      "is_payment_click_only": true
    },
    "apple_pay": {
      "description": "Apple Pay",
      "target_phase": "phase_payment",
      "steps": ["apple_pay_button"],
      "is_payment_click_only": true
    }
  }
}
```

**`is_payment_click_only: true`** :
- La méthode nécessite seulement un clic sur le bouton
- Pas de remplissage de champs supplémentaires
- Exemples : PayPal, Apple Pay, Google Pay

### Cohérence checkout/payment/shipping

Pour garantir la cohérence :
1. `checkout_method_preference` doit correspondre à une clé dans `checkout_methods`
2. `payment_method_preference` doit correspondre à une clé dans `payment_methods`
3. `shipping_method_preference` doit correspondre à une clé dans `shipping_methods`

Validation effectuée par [`validate_site_config()`](src/auto_to_site_config.py:1304) (section 25).

---

## Section 122: Achat à date précise et dès disponibilité

### Achat à date/heure précise (schedule)

Pour effectuer un achat à une **date et heure spécifiques** (ex. drop de produit) :

```json
{
  "execution_settings": {
    "schedule": {
      "enabled": true,
      "start_at": "2026-02-15T12:00:00+01:00",
      "timezone": "Europe/Paris"
    }
  }
}
```

**Fonctionnement** :
1. Le bot attend jusqu'à `start_at`
2. À l'heure exacte, il démarre le checkout
3. Les timeouts restent normaux (pas d'attente pendant la boucle d'attente)

**Format ISO 8601** : `YYYY-MM-DDTHH:MM:SS±HH:MM`

Exemple :
- `2026-02-15T12:00:00+01:00` : 15 février 2026 à midi (CET)
- `2026-02-15T07:00:00-05:00` : Même instant, fuseau horaire New York

### Achat dès disponibilité (pre_purchase_wait)

Pour acheter un produit **dès qu'il devient disponible** (restocks, drops) :

```json
{
  "execution_settings": {
    "pre_purchase_wait": {
      "enabled": true,
      "wait_for_selector": "button:not([disabled])[class*='add-to-cart']",
      "check_interval_seconds": 2,
      "timeout_seconds": 3600
    }
  }
}
```

**Fonctionnement** :
1. Le bot attend que le sélecteur `wait_for_selector` devienne **visible et activé**
2. Vérifie toutes les 2 secondes si le produit est disponible
3. Timeout après 1 heure (3600s)
4. Dès que disponible, démarre le checkout (clic "Ajouter au panier", etc.)

**Cas d'usage** :
- **Drops** : produit apparaît à une date précise
- **Restocks** : produit à nouveau disponible après rupture de stock
- **Limités** : produit à nombre limité, recharging périodiquement

### Combinaison schedule + pre_purchase_wait

Les deux peuvent être utilisés ensemble :

```json
{
  "execution_settings": {
    "schedule": {
      "enabled": true,
      "start_at": "2026-02-15T12:00:00+01:00"
    },
    "pre_purchase_wait": {
      "enabled": true,
      "wait_for_selector": "button[class*='buy'][not(disabled)]",
      "timeout_seconds": 600
    }
  }
}
```

**Ordre d'exécution** :
1. Attend jusqu'à `start_at` (12h00)
2. À 12h00, commence à vérifier la disponibilité (check_interval: 2s)
3. Timeout après 10 minutes (600s = 12h00 à 12h10)
4. Dès que disponible, clic et checkout

---

## Résumé des sections documentées

| Section | Thème | Fichier |
|---------|-------|---------|
| 7 | Modes de remplissage (input, button, dropdown) | Ce document |
| 22 | REFERENCE_CONFIGS et speed_profiles | Ce document |
| 35 | Gestion erreurs, retry, logs | Ce document |
| 121 | Modes checkout et paiement | Ce document |
| 122 | Schedule et pre_purchase_wait | Ce document |

Ces sections complètent les 15 sections techniques déjà implémentées (sections 1-6, 10, 19-20, 25-26, 28, 31-33, 36).

**État Phase 1 : 20/26 sections documentées ✅**
