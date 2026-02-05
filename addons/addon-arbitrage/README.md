# Add-on Arbitrage - Analyse de Compétitivité et Achat Automatique

**Version** : 1.0.0  
**Catégorie** : Automation  
**Dépendances** : addon-monitoring, addon-queue, addon-notifications

## 📋 Vue d'ensemble

L'add-on **Arbitrage** scanne automatiquement les catalogues de sites e-commerce, compare les prix avec des concurrents, calcule la marge nette (en tenant compte des frais), et déclenche l'achat automatiquement si la rentabilité dépasse un seuil configuré.

**Cas d'usage** :
- 🔍 Détecteur d'opportunités d'arbitrage (buy low, sell high)
- 📊 Monitoring de compétitivité prix sur plusieurs plateformes
- 🤖 Achat automatique quand marge est suffisante
- 💰 Calcul intelligent de marge (frais de shipping, paiement, etc.)

---

## 🎯 Flux de Travail

```
┌─────────────────┐
│ Scan catalogues │
│ (Crawl4AI/      │
│  Crawlee)       │
└────────┬────────┘
         │
         ▼
┌─────────────────────┐
│ Extraire produits & │
│ prix source         │
└────────┬────────────┘
         │
         ▼
┌──────────────────────────────┐
│ Pour chaque produit:         │
│ - Chercher sur sites concur. │
│ - Extraire prix concurrent   │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────────┐
│ Calculer marge nette:        │
│ - Coût achat                 │
│ + Frais shipping             │
│ + Frais paiement (2.9%)      │
│ - Prix vente                 │
│ = Marge                      │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────┐     ┌──────────────────┐
│ Marge > seuil?           │ NO  │ Sauvegarder pour │
│ (défaut: 15%)            ├────▶│ rapport/analyse  │
└────────┬─────────────────┘     └──────────────────┘
         │ OUI
         ▼
┌──────────────────────┐
│ Notifier utilisateur │
└────────┬─────────────┘
         │
         ▼
┌──────────────────────────────┐
│ Achat auto si activé?        │
│ (défaut: désactivé, manuel)  │
└────────┬─────────────────────┘
         │ OUI
         ▼
┌──────────────────────┐
│ Ajouter à queue      │
│ (addon-queue)        │
└────────┬─────────────┘
         │
         ▼
┌──────────────────────────────┐
│ Vérifier limites quotidiennes│
│ - Max spend: 500€/jour       │
│ - Max items: 10/jour         │
└────────┬─────────────────────┘
         │
         ▼
┌──────────────────────────┐
│ Lancer checkout auto via │
│ checkout_runner.py       │
└──────────────────────────┘
```

---

## 🚀 Installation et Activation

### 1. Copier la configuration

```bash
cp data/addon_arbitrage_config.json.example data/addon_arbitrage_config.json
```

### 2. Installer les dépendances optionnelles

**Option A - Crawl4AI (recommandé - léger et rapide)** :
```bash
pip install crawl4ai
```

**Option B - Crawlee (pour crawling massif)** :
```bash
pip install crawlee
```

**Les deux** (si besoin flexibility) :
```bash
pip install crawl4ai crawlee price-parser
```

### 3. Activer dans `addons/addons.json`

```json
{
  "addons_enabled": ["addon-arbitrage"]
}
```

### 4. Configurer `data/addon_arbitrage_config.json`

```json
{
  "enabled": true,
  "scan_mode": "crawl4ai",
  "target_sites": [
    {
      "name": "Mon Site Source",
      "url": "https://mysite.com/products",
      "platform": "shopify"
    }
  ],
  "comparison_sites": [
    {
      "name": "Concurrent 1",
      "search_url_template": "https://competitor.com/search?q={product_name}",
      "platform": "woocommerce"
    }
  ]
}
```

---

## ⚙️ Configuration Détaillée

### `target_sites` – Sites à scanner

```json
{
  "name": "Identifiant du site",
  "url": "https://example.com/category",
  "platform": "shopify|prestashop|woocommerce|bigcommerce|magento|wix",
  "scan_depth": 3
}
```

**`platform`** : Utilisé pour déterminer les sélecteurs CSS (depuis [`platform_templates.json`](../data/platform_templates.json))

### `comparison_sites` – Sites concurrents

```json
{
  "name": "Concurrent 1",
  "search_url_template": "https://competitor.com/search?q={product_name}",
  "platform": "woocommerce"
}
```

La variable `{product_name}` est remplacée par le nom du produit trouvé.

### `arbitrage_criteria` – Critères de rentabilité

| Paramètre | Défaut | Description |
|-----------|--------|-------------|
| `min_margin_percent` | 15.0 | Marge minimale en % |
| `min_margin_absolute` | 5.0 | Marge minimale en € |
| `max_price_source` | 100.0 | Prix maximal source (filtre) |
| `include_shipping_cost` | true | Inclure coût livraison |
| `include_payment_fees` | true | Inclure frais paiement |
| `payment_fee_percent` | 2.9 | % de frais paiement (ex: Stripe) |
| `fixed_costs_per_item` | 0.0 | Coûts fixes par article (manutention, etc.) |

**Exemple de calcul** :

```
Produit: Chaussure de running
Prix achat (source): 50€
Coût shipping (estimé): 3€
Frais paiement (2.9% de 85€): 2.47€
Coûts fixes: 1€

Coûts totaux: 50 + 3 + 2.47 + 1 = 56.47€

Prix vente (concurrent): 85€
Marge = 85 - 56.47 = 28.53€
Marge % = (28.53 / 50) × 100 = 57%

Résultat: ✅ 28.53€ de profit (57% marge)
```

### `auto_purchase` – Achat automatique

| Paramètre | Description |
|-----------|-------------|
| `enabled` | Activer l'achat automatique (défaut: false) |
| `require_manual_approval` | Exiger approbation utilisateur avant achat |
| `max_daily_spend` | Limite dépense quotidienne (€) |
| `max_items_per_day` | Limite nombre articles/jour |

⚠️ **Recommandation** : Gardez `require_manual_approval: true` lors du test !

### `crawling` – Paramètres de crawling

| Paramètre | Description |
|-----------|-------------|
| `max_concurrent_pages` | Pages simultanées (défaut: 5) |
| `delay_between_pages_ms` | Délai entre pages (ms) – respectueux du serveur |
| `timeout_per_page_sec` | Timeout par page (sec) |
| `headless` | Navigateur headless (true = plus rapide) |
| `use_proxy` | Utiliser proxies (intégration addon-proxy) |

---

## 🎮 Commandes CLI

### Lancer un scan manuel

```bash
python -m addons.addon_arbitrage
```

Ou depuis Launcher [14] API, route POST `/api/addons/arbitrage/scan`.

### Afficher les opportunités détectées

```bash
python scripts/cli.py arbitrage-report
```

Affiche les 10 meilleures opportunités avec marge, prix source/vente, etc.

### Importer opportunités en queue (achat)

```bash
python scripts/cli.py arbitrage-import --margin-min 20 --count 5
```

Importe les 5 meilleures opportunités (marge ≥ 20%) dans la queue de checkout.

---

## 📊 Données et Rapports

### Fichiers générés

| Fichier | Description |
|---------|-------------|
| `data/addon_arbitrage_products.json` | Tous les produits scannés |
| `data/addon_arbitrage_opportunities.json` | Opportunités avec marge calculée |
| `data/addon_arbitrage_purchases.json` | Log des achats effectués (auto ou manual) |

### Structure d'une opportunité

```json
{
  "product": {
    "name": "Chaussure Running XYZ",
    "sku": "ABC123",
    "url": "https://mysite.com/products/xyz",
    "price": 50.0,
    "description": "Description courte"
  },
  "source_price": 50.0,
  "competitor_price": 85.0,
  "competitor_site": "Concurrent 1",
  "margin_data": {
    "buy_price": 50.0,
    "sell_price": 85.0,
    "shipping_cost": 3.0,
    "payment_fee": 2.47,
    "fixed_costs": 1.0,
    "total_costs": 56.47,
    "margin_absolute": 28.53,
    "margin_percent": 57.0,
    "profitable": true
  },
  "timestamp": "2025-02-04T21:30:00"
}
```

---

## 🔗 Intégration avec autres add-ons

### addon-monitoring

Suivi des statistiques d'arbitrage (nombre d'opportunités, marge moyenne, etc.) dans le dashboard.

### addon-queue

Opportunités détectées ajoutées automatiquement à la queue de checkout si `auto_purchase.enabled: true`.

### addon-notifications

Notifications en temps réel quand une opportunité est détectée (si `notifications.on_opportunity_found: true`).

---

## ⚠️ Considérations Légales et Éthiques

### ✅ Pratiques acceptables

- Monitoring de prix pour analyser la compétitivité
- Achat-revente légitime (arbitrage licite)
- Automatisation de recherche et achat pour optimiser temps

### ❌ Pratiques à éviter

- **Price scraping agressif** : Respecter le `robots.txt` et les termes d'usage
- **Faux profils/identités** : Utiliser des identités cohérentes (cf. addon-fingerprinting)
- **Vente de données** : Ne pas stocker/revendre les prix scannés
- **Abuse de ressources serveur** : Limiter la concurrence, respecter les délais

**Recommandations** :
1. Configurer `delay_between_pages_ms` ≥ 1000 ms
2. Vérifier les conditions d'utilisation du site
3. Limiter la fréquence de scan (1× par jour, par exemple)
4. Utiliser `User-Agent` classique (Playwright/Camoufox le font)

---

## 🐛 Dépannage

### "Crawl4AI n'est pas installé"

```bash
pip install crawl4ai
```

### "Aucune opportunité détectée"

1. Vérifier que `target_sites` et `comparison_sites` sont correctement configurés
2. Vérifier l'URL : `curl https://mysite.com/products` fonctionne ?
3. Augmenter `scan_depth` pour plus de produits
4. Vérifier `arbitrage_criteria.min_margin_percent` (peut être trop strict)

### "Achat déclenché sans approbation"

Vérifier `auto_purchase.require_manual_approval: true` est défini.

### "Queue importe mais pas d'achat"

Vérifier que addon-queue et checkout_runner.py sont configurés et [`addon-queue`](../../addons/addon-queue/) est activé.

---

## 📈 Cas d'usage Avancés

### Monitoring de plusieurs catégories

```json
"target_sites": [
  {"name": "Chaussures", "url": "https://mysite.com/shoes", "platform": "shopify"},
  {"name": "Vêtements", "url": "https://mysite.com/clothes", "platform": "shopify"},
  {"name": "Accessoires", "url": "https://mysite.com/accessories", "platform": "shopify"}
]
```

### Intégration avec scheduler

Via Launcher [11] ou API, planifier un scan quotidien :

```bash
# Chaque jour à 9h
python -B src/scheduler.py add --addon arbitrage --time 09:00
```

### Alertes Slack/Discord

Activer via addon-notifications :

```json
"notifications": {
  "on_opportunity_found": true,
  "channels": ["slack", "discord"]
}
```

---

## 📝 Références

- [`data/platform_templates.json`](../data/platform_templates.json) – Templates sélecteurs par plateforme
- [`addons/addon-queue/README.md`](../addon-queue/README.md) – Queue de checkout
- [`addons/addon-notifications/README.md`](../addon-notifications/README.md) – Notifications
- [`src/checkout_runner.py`](../../src/checkout_runner.py) – Exécution checkout

---

## 🤝 Contribution

Pour suggérer des améliorations ou signaler des bugs : créer une issue sur le dépôt ou contacter l'équipe.
