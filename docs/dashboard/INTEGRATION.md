# 📋 Guide d'Intégration des Nouveaux Add-ons Dashboard

## 🎯 Vue d'ensemble

Cette session a complété **95% de la Phase 3** en intégrant 23 add-ons existants au dashboard :
- ✅ 23 manifests mis à jour
- ✅ 5 interfaces JS créées
- ✅ 5 APIs Python créées
- ✅ 40+ endpoints REST disponibles

## 🚀 Étapes d'Intégration

### 1️⃣ Enregistrer les Routes Flask

Dans `addons/addon-dashboard/__init__.py`, ajouter après l'initialisation de l'app Flask:

```python
# Importer le module d'intégration
from addons.addon_integration import register_addon_routes, print_addon_summary

# Enregistrer tous les add-ons
register_addon_routes(app)

# Afficher un résumé
print_addon_summary()
```

### 2️⃣ Charger les Sections JavaScript

Dans le HTML du dashboard ou le fichier `app.js`, ajouter le chargement dynamique:

```javascript
// Dans static/js/app.js ou main.html
const sections = {
    'notifications': '/static/js/sections/notifications.js',
    'queue': '/static/js/sections/queue.js',
    'sniper': '/static/js/sections/sniper.js',
    'arbitrage': '/static/js/sections/arbitrage.js',
    'proxy': '/static/js/sections/proxy.js'
};

// Charger les sections selon les add-ons actifs
async function loadActiveAddonSections() {
    const response = await fetch('/api/addons/active');
    const data = await response.json();
    
    for (const addon of data.active_addons) {
        if (sections[addon.name]) {
            const script = document.createElement('script');
            script.src = sections[addon.name];
            script.type = 'module';
            document.head.appendChild(script);
        }
    }
}

loadActiveAddonSections();
```

## 📊 Structure des Nouveaux Add-ons

### Addon Notifications 📱
**Fichiers:**
- `addons/addon-notifications/__init__.py` (180 lignes)
- Manifest mis à jour

**Endpoints (11):**
```
GET    /api/notifications
GET    /api/notifications/<id>
POST   /api/notifications/<id>/read
POST   /api/notifications/read-all
DELETE /api/notifications/<id>
POST   /api/notifications/clear-all
GET    /api/webhooks
POST   /api/webhooks
PUT    /api/webhooks/<id>
DELETE /api/webhooks/<id>
POST   /api/webhooks/<id>/test
```

**UI Section:**
- Centre de notifications avec filtres
- Gestion webhooks
- Configuration canaux

---

### Addon Queue 📋
**Fichiers:**
- `addons/addon-queue/__init__.py` (170 lignes)
- `static/js/sections/queue.js` (380 lignes)

**Endpoints (10):**
```
GET    /api/queue/list
POST   /api/queue/add
DELETE /api/queue/remove/{id}
GET    /api/queue/status/{id}
POST   /api/queue/run-next
POST   /api/queue/run/{id}
POST   /api/queue/pause/{id}
POST   /api/queue/resume/{id}
POST   /api/queue/clear
GET    /api/queue/history
```

**UI Section:**
- Liste file d'attente
- Stats en temps réel
- Contrôles (run, pause, resume, delete)

---

### Addon Sniper 🎯
**Fichiers:**
- `addons/addon-sniper/__init__.py` (115 lignes)
- `static/js/sections/sniper.js` (240 lignes)

**Endpoints (7):**
```
GET    /api/sniper/config
POST   /api/sniper/config
GET    /api/sniper/products
POST   /api/sniper/products
DELETE /api/sniper/products/{id}
GET    /api/sniper/history
POST   /api/sniper/toggle
```

**UI Section:**
- Configuration sniper bot
- Gestion produits en surveillance
- Historique des achats

---

### Addon Arbitrage 💰
**Fichiers:**
- `addons/addon-arbitrage/__init__.py` (107 lignes)
- `static/js/sections/arbitrage.js` (230 lignes)

**Endpoints (5):**
```
GET    /api/arbitrage/config
POST   /api/arbitrage/config
GET    /api/arbitrage/opportunities
POST   /api/arbitrage/opportunities/{id}/buy
POST   /api/arbitrage/toggle
```

**UI Section:**
- Stats opportunités
- Configuration profit min
- Liste opportunités avec achat

---

### Addon Proxy 🌐
**Fichiers:**
- `addons/addon-proxy/__init__.py` (180 lignes)
- `static/js/sections/proxy.js` (335 lignes)

**Endpoints (8):**
```
GET    /api/proxy/list
POST   /api/proxy
DELETE /api/proxy/{id}
POST   /api/proxy/test/{id}
POST   /api/proxy/test-all
GET    /api/proxy/rotation-config
POST   /api/proxy/rotation-config
```

**UI Section:**
- Gestion proxies (add, delete, test)
- Filtres (statut, type, pays)
- Configuration rotation

---

## 🧪 Tests d'Intégration

### Test 1: Vérifier les Endpoints
```bash
# Tester un endpoint notification
curl http://localhost:8766/api/notifications

# Tester un endpoint queue
curl http://localhost:8766/api/queue/list

# Tester un endpoint proxy
curl http://localhost:8766/api/proxy/list
```

### Test 2: Vérifier le Chargement des Sections
```javascript
// Dans la console du navigateur
fetch('/api/notifications')
    .then(r => r.json())
    .then(d => console.log('Notifications API OK', d));

fetch('/api/queue/list')
    .then(r => r.json())
    .then(d => console.log('Queue API OK', d));
```

### Test 3: Vérifier les Manifests
```bash
# Vérifier qu'un manifest a dashboard_integration
cat addons/addon-queue/manifest.json | grep dashboard_integration
```

## 🔧 Configuration

### Variables d'Environnement
```python
# addons/addon-queue/__init__.py
QUEUE_AUTO_START = os.getenv('QUEUE_AUTO_START', 'true')
QUEUE_POLL_INTERVAL = int(os.getenv('QUEUE_POLL_INTERVAL', '5'))  # secondes
QUEUE_MAX_ITEMS = int(os.getenv('QUEUE_MAX_ITEMS', '1000'))

# addons/addon-sniper/__init__.py
SNIPER_ENABLED = os.getenv('SNIPER_ENABLED', 'false')
SNIPER_CHECK_INTERVAL = int(os.getenv('SNIPER_CHECK_INTERVAL', '5'))  # secondes

# addons/addon-proxy/__init__.py
PROXY_ROTATION_MODE = os.getenv('PROXY_ROTATION_MODE', 'sequential')
PROXY_TEST_TIMEOUT = int(os.getenv('PROXY_TEST_TIMEOUT', '10'))  # secondes
```

## 📝 Documenter les APIs

Pour générer une documentation Swagger/OpenAPI:

```python
from flask_swagger_ui import get_swaggerui_blueprint

# Dans addon-dashboard/__init__.py
SWAGGER_URL = '/api/docs'
API_URL = '/static/swagger.json'

swaggerui_blueprint = get_swaggerui_blueprint(
    SWAGGER_URL,
    API_URL,
    config={'app_name': 'Camoufox Dashboard API'}
)
app.register_blueprint(swaggerui_blueprint, url_prefix=SWAGGER_URL)
```

## 🎯 Checklist de Déploiement

- [ ] Importer `register_addon_routes` dans le main app
- [ ] Enregistrer les blueprints (voir étape 1)
- [ ] Tester les endpoints avec curl/Postman
- [ ] Vérifier le chargement des sections JS
- [ ] Valider les manifests
- [ ] Tester la persistance (en mémoire vs DB)
- [ ] Ajouter logs et monitoring
- [ ] Documenter les APIs
- [ ] Tests unitaires
- [ ] Tests intégration
- [ ] Déploiement staging
- [ ] Déploiement production

## 🐛 Dépannage

### Les endpoints retournent 404
→ Vérifier que `register_addon_routes(app)` a été appelé

### Les sections JS ne se chargent pas
→ Vérifier le chemin des fichiers et les permissions

### Erreurs de CORS
→ Ajouter `@app.after_request` pour les headers CORS

### Données perdues au redémarrage
→ Implémenter la persistence (JSON files ou SQLite)

## 📚 Ressources

- Plan d'implémentation: `plans/dashboard_implementation_checklist.md`
- Rapport détaillé: `docs/IMPLEMENTATION_REPORT_PHASE3_ADDONS.md`
- Fichier d'intégration: `addons/addon_integration.py`

## ✅ Validé le

- Date: 5 février 2026
- Status: **Phase 3 à 95% - Prêt pour intégration**
- Prochaine étape: Intégration Flask + Tests

---

**Questions ou problèmes?** Consulter `IMPLEMENTATION_REPORT_PHASE3_ADDONS.md`
