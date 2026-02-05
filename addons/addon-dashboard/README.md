# Dashboard Add-on - Contrôle Complet du Système

Interface web complète pour contrôler l'entièreté du système Camoufox Optimizer depuis le navigateur.

## 🚀 Fonctionnalités

### 📊 **Métriques & Monitoring**
- Cartes de synthèse (succès, échecs, en cours)
- Graphique d'activité sur 7 jours
- Tableau des derniers runs avec filtres avancés
- Export CSV/JSON des données
- Rafraîchissement automatique (30s)

### 🛒 **Lancement de Checkouts**
- Sélection du profil, URL et configuration
- Démarrage de checkouts depuis l'interface
- **Suivi en temps réel** :
  - Barre de progression
  - Logs en direct
  - État du checkout (running, success, failed)
- Historique des checkouts lancés

### 👤 **Gestion des Profils**
- Liste complète des profils disponibles
- Création de nouveaux profils (UI)
- Édition et suppression

### ⚙️ **Éditeur de Configurations**
- Sélecteur de configuration
- **Éditeur JSON intégré** avec :
  - Coloration syntaxique
  - Validation en temps réel
  - Détection d'erreurs
  - Sauvegarde directe
- Affichage des erreurs de validation

### 🧩 **Gestionnaire d'Add-ons**
- Liste de tous les add-ons installés
- État d'activation (actif/inactif)
- **Activation/désactivation en un clic**
- Modification automatique de `addons.json`

### 🔧 **Outils Système**
- **État du système** :
  - Nombre de profils
  - Nombre de configs
  - Add-ons actifs
  - Uptime du dashboard
- **Exécution de scripts** :
  - `verify_environment` - Vérifier l'environnement
  - `migrate_config` - Migrer les configs
  - `check_profile_site` - Compatibilité profil/site
  - `dry_run_checkout` - Simulation de checkout
  - `generate_config_doc` - Générer documentation

## 📡 API REST Complète

### Métriques
```http
GET /api/metrics
GET /api/metrics?profile=user1&status=success&period=7
```

### Profils
```http
GET /api/profiles
```

### Configurations
```http
GET /api/configs
GET /api/config/{config_name}
PUT /api/config/{config_name}
POST /api/config/validate
```

### Checkouts
```http
POST /api/checkout/start
GET /api/checkout/running
```

### Add-ons
```http
GET /api/addons
PUT /api/addon/{addon_name}
```

### Système
```http
GET /api/system/info
POST /api/script/{script_name}
```

## 🎯 Utilisation

### Démarrage du serveur
```bash
# Via script dédié
python scripts/run_dashboard.py

# Via Launcher
Launcher.bat → [11] Dashboard
```

Le dashboard sera accessible sur **http://localhost:8766**

### Lancer un Checkout depuis l'interface

1. Aller dans l'onglet **🛒 Checkout**
2. Sélectionner un **profil** (ex: `user1`)
3. Entrer l'**URL** du produit (ex: `https://example.com/product`)
4. Sélectionner la **configuration** (ex: `example.json`)
5. Cliquer sur **▶ Démarrer Checkout**
6. Suivre la progression en temps réel avec les logs

### Éditer une Configuration

1. Aller dans l'onglet **⚙️ Configs**
2. Sélectionner une config dans le menu déroulant
3. Modifier le JSON dans l'éditeur
4. Cliquer sur **✓ Valider** pour vérifier les erreurs
5. Cliquer sur **💾 Sauvegarder** pour enregistrer

### Activer/Désactiver un Add-on

1. Aller dans l'onglet **🧩 Add-ons**
2. Voir la liste de tous les add-ons
3. Cliquer sur **Activer** ou **Désactiver** selon l'état
4. Le fichier `addons.json` est automatiquement mis à jour

### Exécuter un Script

1. Aller dans l'onglet **🔧 Système**
2. Sélectionner un script dans le menu déroulant
3. Cliquer sur **Exécuter**
4. Voir le résultat dans la zone de sortie

## 🎨 Interface

### Design Moderne
- Interface responsive (desktop & mobile)
- Navigation par onglets
- Cartes et sections claires
- Thème moderne avec couleurs cohérentes

### Composants Interactifs
- **Barres de progression** animées
- **Logs en temps réel** avec scrolling automatique
- **Alertes visuelles** (succès, erreur, info)
- **Badges de statut** colorés

### Filtres & Recherche
- Filtrage par profil, statut, période
- Filtrage par URL/site
- Mise à jour dynamique sans rechargement

## 🔌 Intégration API

### Exemple: Lancer un checkout via API
```bash
curl -X POST http://localhost:8766/api/checkout/start \
  -H "Content-Type: application/json" \
  -d '{
    "profile": "user1",
    "url": "https://example.com/product",
    "config": "example.json"
  }'
```

### Exemple: Éditer une config via API
```bash
# Récupérer la config
curl http://localhost:8766/api/config/example.json

# Sauvegarder la config modifiée
curl -X PUT http://localhost:8766/api/config/example.json \
  -H "Content-Type: application/json" \
  -d '{"content": {...}}'
```

### Exemple: Activer un add-on via API
```bash
curl -X PUT http://localhost:8766/api/addon/addon-captcha \
  -H "Content-Type: application/json" \
  -d '{"enabled": true}'
```

## 📊 État en Mémoire

Le dashboard maintient un état volatile pour les checkouts en cours :

```python
_system_state = {
    "running_checkouts": {
        "checkout_123": {
            "profile": "user1",
            "url": "https://example.com",
            "config": "example.json",
            "status": "running",
            "progress": 75,
            "log": ["...", "..."],
            "started_at": "2026-02-04T23:15:00"
        }
    }
}
```

**Note**: Les checkouts en cours sont stockés en mémoire uniquement. Redémarrer le serveur efface cet état temporaire.

## 🌐 Internationalisation

Le dashboard supporte plusieurs langues via le paramètre URL `locale`:

```
http://localhost:8766/?locale=fr  # Français (défaut)
http://localhost:8766/?locale=en  # Anglais
```

## 🔒 Sécurité

**Important** : Ce dashboard est conçu pour un usage local uniquement.

- Pas d'authentification par défaut
- Écoute sur `127.0.0.1` (localhost uniquement)
- CORS activé pour développement
- **Ne PAS exposer sur internet** sans authentification

Pour un usage en production, ajoutez :
- Authentification (JWT, session)
- HTTPS
- Rate limiting
- Validation stricte des inputs

## 📁 Structure des Fichiers

```
addons/addon-dashboard/
├── __init__.py          # Serveur HTTP + API REST
├── manifest.json        # Métadonnées add-on
└── README.md           # Documentation (ce fichier)
```

## 🚀 Améliorations Futures

### En cours d'implémentation
- Intégration réelle avec `src/checkout_runner.py`
- Création de profils depuis l'interface
- Logs persistants des checkouts
- Graphiques avancés (taux de succès par site, etc.)

### Roadmap
- Support WebSocket pour logs temps réel
- Éditeur visuel de configs (formulaires)
- Terminal intégré pour exécution de commandes
- Notifications push (browser notifications)
- Export de rapports détaillés (PDF, HTML)
- Mode sombre / thèmes personnalisables

## 📖 Voir Aussi

- [`docs/guide.md`](../../docs/guide.md) - Guide complet du système
- [`docs/ADDONS_API_HOOKS.md`](../../docs/ADDONS_API_HOOKS.md) - API des hooks
- [`addons/addon-api/README.md`](../addon-api/README.md) - API REST externe
- [`addons/addon-monitoring/README.md`](../addon-monitoring/README.md) - Métriques

## 🐛 Dépannage

### Le dashboard ne démarre pas
```bash
# Vérifier que le port 8766 n'est pas déjà utilisé
netstat -an | findstr 8766  # Windows
lsof -i :8766               # Linux/Mac

# Ou utiliser un autre port
python scripts/run_dashboard.py --port 8800
```

### Les checkouts ne se lancent pas
- Vérifier que les profils existent dans `data/profiles/`
- Vérifier que les configs existent dans `site_configs/`
- Consulter les logs du serveur dashboard

### L'API ne répond pas
- Vérifier que le serveur est démarré
- Tester avec `curl http://localhost:8766/api/health`
- Vérifier les CORS si appel depuis un autre domaine

## 📝 Licence

Fait partie du projet Camoufox Optimizer - Voir LICENSE du projet principal.
