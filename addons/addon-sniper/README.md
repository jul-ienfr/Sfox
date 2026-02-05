# Add-on Sniper Bot

🎯 **Bot ultra-rapide pour achats time-critical : drops et restocks**

## Vue d'ensemble

L'add-on **Sniper Bot** permet d'automatiser l'achat de produits dans des scénarios où le timing est critique :
- **Drops programmés** : achats à une date/heure précise (ex. sneakers, collections limitées)
- **Restocks** : achat dès qu'un produit redevient disponible (monitoring continu)

Le bot minimise les délais d'attente et exécute le checkout le plus rapidement possible.

---

## Fonctionnalités

### 1. Monitoring de disponibilité
- Détection automatique de l'activation du bouton "Ajouter au panier"
- Polling configurable (intervalle en secondes)
- Timeout maximal pour éviter les attentes infinies

### 2. Attente de drop programmé
- Synchronisation à la milliseconde avec l'heure de drop (format ISO 8601 UTC)
- Pré-chargement de la page produit
- Compte à rebours visible dans les logs

### 3. Checkout ultra-rapide
- Timeouts minimisés sur toutes les phases
- Pas de vérification de champs (gain de temps)
- Screenshots désactivés (sauf en cas d'échec)
- Priorité à la vitesse

### 4. Multi-targets
- Gestion de plusieurs produits simultanément
- Exécution parallèle (async/await)
- Rapport global de succès/échec

---

## Installation

L'add-on est inclus dans le répertoire `addons/addon-sniper/`.

### Activation

Ajoutez l'add-on dans `addons/addons.json` :

```json
{
  "enabled": [
    "addon-i18n",
    "addon-queue",
    "addon-notifications",
    "addon-sniper"
  ]
}
```

### Configuration

Créez `data/addon_sniper_config.json` à partir de l'exemple :

```bash
copy data\addon_sniper_config.json.example data\addon_sniper_config.json
```

---

## Configuration

### Structure du fichier de configuration

```json
{
  "sniper_targets": [
    {
      "site": "example",
      "mode": "availability",
      "product_url": "https://example.com/products/limited-sneakers",
      "monitor_interval_seconds": 2,
      "availability_selector": "button[name='add']:not(:disabled)",
      "max_wait_seconds": 3600
    },
    {
      "site": "example2",
      "mode": "scheduled",
      "product_url": "https://example2.com/drops/new-collection",
      "drop_time_utc": "2026-02-10T15:00:00Z",
      "availability_selector": "button.add-to-cart:enabled"
    }
  ],
  "sniper_settings": {
    "ultra_fast_checkout": true,
    "skip_screenshots": true,
    "skip_field_verification": true,
    "minimal_timeouts": true
  }
}
```

### Paramètres des targets

| Champ | Type | Description |
|-------|------|-------------|
| `site` | string | Nom du site_config correspondant (ex. `kofi`, `norev`) |
| `mode` | string | `"availability"` (restock) ou `"scheduled"` (drop programmé) |
| `product_url` | string | URL exacte du produit à surveiller |
| `monitor_interval_seconds` | int | Intervalle de polling en secondes (mode `availability`) |
| `availability_selector` | string | Sélecteur CSS du bouton "Ajouter au panier" actif |
| `drop_time_utc` | string | Date/heure ISO 8601 UTC du drop (mode `scheduled`) |
| `max_wait_seconds` | int | Timeout maximal pour le monitoring (optionnel) |

### Modes de fonctionnement

#### Mode `availability` (Restock)
Surveille en continu la disponibilité du produit :
```json
{
  "mode": "availability",
  "monitor_interval_seconds": 2,
  "max_wait_seconds": 3600
}
```

#### Mode `scheduled` (Drop programmé)
Attend jusqu'à une heure précise puis lance le checkout :
```json
{
  "mode": "scheduled",
  "drop_time_utc": "2026-02-10T15:00:00Z"
}
```

---

## Utilisation

### 1. Via le launcher principal

Le Sniper Bot s'intègre automatiquement au système de hooks :

```bash
python Launcher.bat
```

Les hooks déclenchés :
- `before_run` : initialise le bot avec la config
- `on_product_available` : déclenché quand le produit est détecté disponible
- `on_checkout_success` / `on_checkout_failure` : callbacks de fin

### 2. Utilisation autonome (API)

```python
from addons.addon_sniper import SniperBot

# Créer l'instance du bot
bot = SniperBot(config_path="data/addon_sniper_config.json")

# Lancer tous les targets
results = await bot.run_all()

# Résultats : { "example": True, "example2": False }
```

### 3. Target unique

```python
from addons.addon_sniper import ProductMonitor, SniperCheckout

# Monitoring seul
monitor = ProductMonitor(
    page=page,
    product_url="https://example.com/product",
    availability_selector="button[name='add']:not(:disabled)",
    interval_seconds=2,
    logger=logger
)
is_available = await monitor.monitor_until_available(max_wait_seconds=600)

# Checkout ultra-rapide
checkout = SniperCheckout(
    page=page,
    site_config=site_config,
    profile_data=profile_data,
    logger=logger
)
success = await checkout.execute_checkout()
```

---

## Workflow détaillé

### Scénario 1 : Restock (mode `availability`)

```
┌─────────────────────────────────────┐
│  1. Chargement de la page produit  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  2. Polling du bouton "Add to Cart" │
│     Intervalle : 2 secondes         │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  3. Bouton activé détecté !         │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  4. Checkout ultra-rapide           │
│     - Timeouts minimaux             │
│     - Pas de vérification champs    │
│     - Pas de screenshots            │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  5. Notification de succès/échec    │
└─────────────────────────────────────┘
```

### Scénario 2 : Drop programmé (mode `scheduled`)

```
┌─────────────────────────────────────┐
│  1. Chargement de la page produit  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  2. Attente jusqu'à l'heure du drop │
│     Exemple : 15:00:00 UTC          │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  3. Drop time atteinte !            │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  4. Vérification disponibilité      │
│     (bouton "Add to Cart" enabled)  │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  5. Checkout ultra-rapide           │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  6. Notification de succès/échec    │
└─────────────────────────────────────┘
```

---

## Hooks disponibles

L'add-on s'enregistre sur les hooks suivants :

### `before_run`
- Initialise le SniperBot avec la configuration
- Charge les targets depuis `addon_sniper_config.json`
- Valide que les sites existent dans `site_configs/`

### `on_product_available`
- Déclenché quand le bouton "Ajouter au panier" devient actif
- Peut être utilisé par d'autres add-ons pour être notifié

### `on_checkout_success`
- Appelé après un checkout réussi
- Envoie une notification (si addon-notifications activé)
- Log dans l'historique

### `on_checkout_failure`
- Appelé en cas d'échec du checkout
- Capture un screenshot de debug
- Envoie une alerte

---

## Intégration avec les autres add-ons

### addon-queue
Le Sniper Bot peut ajouter des targets à la queue pour traitement ultérieur :
```json
{
  "use_queue": true,
  "queue_priority": "high"
}
```

### addon-notifications
Reçoit automatiquement des alertes :
- ✅ Produit disponible
- ✅ Checkout réussi
- ❌ Checkout échoué

### addon-monitoring
Les métriques du bot sont enregistrées :
- Temps de réaction (détection → checkout)
- Taux de succès par site
- Latence réseau

---

## Exemples de configuration

### Exemple 1 : Sneaker drop (Nike)
```json
{
  "site": "nike",
  "mode": "scheduled",
  "product_url": "https://www.nike.com/launch/t/dunk-low-panda",
  "drop_time_utc": "2026-02-15T09:00:00Z",
  "availability_selector": "button[data-test='add-to-cart']:not([disabled])"
}
```

### Exemple 2 : Restock GPU (NVIDIA)
```json
{
  "site": "nvidia",
  "mode": "availability",
  "product_url": "https://www.nvidia.com/en-us/shop/geforce/gpu/?page=1&limit=9&locale=en-us&category=GPU&gpu=RTX%204090",
  "monitor_interval_seconds": 1,
  "availability_selector": "button.btn-success:contains('ADD TO CART')",
  "max_wait_seconds": 7200
}
```

### Exemple 3 : Collection limitée (Shopify)
```json
{
  "site": "supreme",
  "mode": "scheduled",
  "product_url": "https://www.supremenewyork.com/shop/new/all/box-logo-hoodie",
  "drop_time_utc": "2026-02-20T11:00:00Z",
  "availability_selector": "input[name='commit'][value='add to cart']"
}
```

---

## Dépannage

### Le bot n'achète pas malgré la disponibilité
- Vérifiez que `availability_selector` cible le bon élément
- Testez le sélecteur avec DevTools : `document.querySelector("votre_selector")`
- Vérifiez les logs : le bouton est-il détecté comme "enabled" ?

### Drop manqué (arrivé trop tard)
- Réduisez `monitor_interval_seconds` à 1 seconde
- Utilisez un VPS proche du serveur cible (latence réduite)
- Vérifiez la synchronisation de l'heure système (NTP)

### Checkout échoué après disponibilité
- Le site a peut-être détecté l'automatisation
- Vérifiez que le fingerprint Camoufox est cohérent
- Testez manuellement pour valider que le site fonctionne

### Timeout pendant le monitoring
- Augmentez `max_wait_seconds` si le restock est attendu plus tard
- Vérifiez que la page produit ne redirige pas (ex. 404)

---

## Optimisations avancées

### Réduire la latence
```json
{
  "sniper_settings": {
    "ultra_fast_checkout": true,
    "skip_screenshots": true,
    "skip_field_verification": true,
    "minimal_timeouts": true,
    "network_idle_timeout_ms": 500
  }
}
```

### Multithreading (plusieurs produits)
```python
import asyncio

targets = [
    {"site": "nike", "product_url": "..."},
    {"site": "adidas", "product_url": "..."},
]

tasks = [bot.snipe_target(t) for t in targets]
results = await asyncio.gather(*tasks)
```

---

## Sécurité et éthique

⚠️ **Avertissement** : Ce bot est conçu pour des usages légitimes (achats personnels). 

- Ne pas utiliser pour du scalping commercial
- Respecter les conditions d'utilisation des sites
- Limiter le nombre de requêtes (rate limiting)
- Ne pas surcharger les serveurs des sites

---

## Changelog

### v1.0.0 (2026-02-04)
- ✅ Support des modes `availability` et `scheduled`
- ✅ Monitoring async avec timeout configurable
- ✅ Checkout ultra-rapide (timeouts minimaux)
- ✅ Intégration hooks système
- ✅ Multi-targets parallèle

---

## Support

Pour toute question ou problème :
1. Consultez les logs dans `logs/sniper_*.log`
2. Vérifiez la configuration avec `python scripts/lint_config.py`
3. Testez les sélecteurs avec l'add-on `addon-test-selectors`

---

## Voir aussi

- [`addon-monitoring`](../addon-monitoring/README.md) : Métriques et statistiques
- [`addon-queue`](../addon-queue/README.md) : Gestion de files d'attente
- [`addon-notifications`](../addon-notifications/README.md) : Alertes et notifications
- [Guide complet](../../docs/guide.md) : Documentation générale du système
