# 📚 Index Documentation - Dashboard Camoufox v2.4

**Version**: 2.4.0  
**Status**: ✅ Production  
**Dernière mise à jour**: 6 février 2026

---

## 🎯 Vue d'ensemble

Le Dashboard Camoufox est une interface web moderne pour gérer les checkouts automatisés.

### Accès
- **URL**: http://127.0.0.1:8766/
- **Lancement**: `python scripts/run_dashboard.py`

---

## 📋 Onglets Actuels (11)

| # | Onglet | Icône | Description |
|---|--------|-------|-------------|
| 1 | **Analytics** | 📊 | KPIs, graphiques Chart.js, tableau des runs |
| 2 | **Profiles** | 👤 | Gestion des profils de checkout (CRUD, filtres, vue liste/grille) |
| 3 | **Checkout** | 🛒 | Lancer un checkout, suivi temps réel |
| 4 | **Sites** | 🌐 | Configurations de sites (JSON), import/export |
| 5 | **Settings** | ⚙️ | Préférences dashboard (thème, langue, animations) |
| 6 | **System** | 🖥️ | Infos système, scripts, outils |
| 7 | **Advanced** | 🔧 | Fonctionnalités des add-ons avancés |
| 8 | **Add-ons** | 🧩 | Gestionnaire d'extensions (toggle activation) |
| 9 | **Logs** | 📋 | Visualisation logs temps réel |
| 10 | **Sandbox** | 🧪 | Tests A/B des configurations |
| 11 | **About** | ℹ️ | Version, documentation, raccourcis |

---

## 📖 Documentation Disponible

### Guides Principaux

| Document | Description |
|----------|-------------|
| [QUICKSTART.md](QUICKSTART.md) | Guide de démarrage rapide |
| [INTEGRATION.md](INTEGRATION.md) | Intégration des add-ons au dashboard |
| [guide.md](../core/guide.md) | Guide complet du projet |
| [structure.md](../core/structure.md) | Structure du projet |

### Plans & Roadmap

| Document | Description |
|----------|-------------|
| [CHECKLIST.md](CHECKLIST.md) | Checklist complète des 10 phases |
| [ROADMAP.md](ROADMAP.md) | Roadmap dashboard (13 phases) |

---

## 🗂️ Structure des Fichiers

```
addons/addon-dashboard/
├── __init__.py              # Backend Python (4500+ lignes, 225+ endpoints)
├── websocket_handler.py     # 🆕 Handler WebSocket temps réel
├── manifest.json            # Métadonnées addon
├── README.md                # Documentation addon
├── templates/
│   └── dashboard.html       # Template principal (480+ lignes)
└── static/
    ├── manifest.json        # 🆕 PWA Web App Manifest
    ├── service-worker.js    # 🆕 PWA Service Worker
    ├── css/
    │   ├── main.css         # Styles globaux + thèmes
    │   ├── navigation.css   # Navigation
    │   ├── profiles.css     # Onglet profils
    │   ├── json-editor.css  # Éditeur JSON
    │   ├── log-viewer.css   # Visualiseur logs
    │   ├── sandbox.css      # Mode sandbox
    │   ├── widgets.css      # 🆕 Styles widgets configurables
    │   └── mobile.css       # 🆕 Styles responsive mobile
    └── js/
        ├── app.js           # Application principale (2600+ lignes)
        ├── i18n.js          # Internationalisation FR/EN
        ├── charts.js        # Graphiques Chart.js
        ├── json-editor.js   # Éditeur JSON
        ├── log-viewer.js    # Visualiseur logs
        ├── addon-loader.js  # Chargeur dynamique d'add-ons
        ├── api-client.js    # 🆕 Client API optimisé (batch, cache)
        ├── websocket-client.js  # 🆕 Client WebSocket
        ├── notifications.js # 🆕 Alertes intelligentes
        ├── widgets.js       # 🆕 Widgets configurables
        ├── pdf-export.js    # 🆕 Export PDF rapports
        ├── tabs/
        │   └── profiles-tab.js  # Logique onglet profils
        └── sections/        # 21 sections d'add-ons
            └── ...          # (voir DASHBOARD_V2_IMPROVEMENTS.md)
```

---

## 🔌 API Endpoints (225+)

### Core Dashboard
| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/api/health` | Health check |
| GET | `/api/status` | Status général |
| GET | `/api/metrics` | Métriques runs |
| GET | `/api/profiles` | Liste profils |
| GET | `/api/configs` | Liste configs |
| GET | `/api/addons` | Liste add-ons |
| GET | `/api/urls` | URLs configurées |
| POST | `/api/checkout/start` | Lancer checkout |
| POST | `/api/batch` | 🆕 Batch multiple endpoints |

### Exports
| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/api/export/csv` | Export CSV |
| GET | `/api/export/json` | Export JSON |

### Gestion Profils
| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/api/profile/{name}` | Détails profil |
| POST | `/api/profiles/create` | Créer profil |
| PUT | `/api/profile/{name}` | Modifier profil |
| DELETE | `/api/profile/{name}` | Supprimer profil |

### Gestion Configs
| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/api/config/{name}` | Contenu config |
| POST | `/api/config/create` | Créer config |
| PUT | `/api/config/{name}` | Modifier config |
| DELETE | `/api/config/{name}` | Supprimer config |

### Add-ons Intégrés
- `/api/logs/*` - Log Viewer
- `/api/json/*` - JSON Editor
- `/api/sandbox/*` - Mode Sandbox
- `/api/schedules/*` - Scheduler
- `/api/security/*` - Sécurité
- `/api/themes/*` - Thèmes
- `/api/reporting/*` - Rapports
- `/api/ai-ml/*` - IA/ML
- `/api/database/*` - Database
- `/api/orchestration/*` - Orchestration
- `/api/testing/*` - Tests
- `/api/business-intel/*` - Business Intel
- `/api/devops/*` - DevOps
- `/api/gamification/*` - Gamification

---

## 🎨 Fonctionnalités

### Thèmes
- Light, Dark, Nord, Dracula, Solarized
- Thèmes personnalisés
- Persistance localStorage

### i18n
- Français (par défaut)
- English
- Sélecteur dans la navbar

### Raccourcis Clavier
| Raccourci | Action |
|-----------|--------|
| `Ctrl+T` | Toggle thème |
| `Ctrl+R` | Rafraîchir données |
| `1-9, 0` | Navigation onglets |

### Accessibilité
- High Contrast mode
- Reduce Motion
- Larger Text
- Keyboard Navigation
- Screen Reader Mode

---

## 🚀 Nouvelles Fonctionnalités v2.4

### Implémentées ✅
- [x] **WebSocket temps réel** - Logs et notifications en temps réel
- [x] **API optimisée** - Batch requests, cache intelligent, retry automatique
- [x] **PWA / Mode offline** - Service Worker, installation sur l'écran d'accueil
- [x] **Export PDF** - Rapports Analytics, Profils, Configs
- [x] **Widgets configurables** - Drag & drop, redimensionnement, auto-refresh
- [x] **UX Mobile améliorée** - Navigation bottom bar, responsive complet
- [x] **Alertes intelligentes** - Notifications toast, push, règles configurables
- [x] **Drag & drop** - Réorganiser les profils/configs
- [x] **Graphiques historiques** - Comparaisons temporelles
- [x] **Intégration Telegram/Discord** - Bots interactifs complets
- [x] **Mode sombre automatique** - Préférences système

📖 **Documentation détaillée**: [ROADMAP.md](ROADMAP.md)

---

## 📞 Support

- **Débogage**: Console navigateur (F12)
- **Logs serveur**: Terminal Python
- **Documentation**: Voir [guide.md](../core/guide.md)

---

**Dernière mise à jour**: 6 février 2026
