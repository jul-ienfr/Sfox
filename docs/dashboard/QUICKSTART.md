# 🚀 Dashboard Camoufox v2.0 - Guide de Démarrage Rapide

## Démarrage du Dashboard

### Méthode 1: Script Python (Recommandé)

```bash
python scripts/run_dashboard.py
```

Le dashboard sera accessible sur : **http://127.0.0.1:8766/**

### Méthode 2: Directement avec Python

```bash
cd c:/Users/julie/Desktop/Partage/Camoufox_Optimizer
python -c "import sys; sys.path.insert(0, 'src'); from addons.addon_dashboard import run_dashboard_server; run_dashboard_server()"
```

---

## 📊 Fonctionnalités Disponibles

### 8 Onglets Opérationnels

1. **Analytics** 📊
   - KPIs en temps réel
   - Graphiques Chart.js (tendance + répartition)
   - Tableau des runs

2. **Checkout** 🛒
   - Formulaire de lancement
   - Suivi en temps réel
   - Historique

3. **Configuration** ⚙️
   - Liste des configs
   - Éditeur JSON
   - Validation

4. **Système** 🖥️
   - Infos serveur
   - Uptime counter
   - Statistiques

5. **Avancé** 🔧
   - JSON Editor complet
   - Validation syntaxique
   - Formatage automatique

6. **Logs** 📋
   - Liste des logs
   - Filtrage avancé
   - Export JSON/CSV

7. **Add-ons** 📦
   - Gestion des add-ons
   - Toggle activation
   - Metadata

8. **About** ℹ️
   - Version
   - Documentation
   - Crédits

---

## ⌨️ Raccourcis Clavier

| Raccourci | Action |
|-----------|--------|
| `Ctrl + T` | Changer de thème (light/dark) |
| `Ctrl + R` | Rafraîchir les données |
| `1` | Aller à Analytics |
| `2` | Aller à Checkout |
| `3` | Aller à Configuration |
| `4` | Aller à Système |
| `5` | Aller à Avancé |
| `6` | Aller à Logs |
| `7` | Aller à Add-ons |
| `8` | Aller à About |

---

## 🎨 Thèmes

Le dashboard supporte **2 thèmes** :

- **Light** : Fond blanc, texte sombre
- **Dark** : Fond sombre, texte clair

Le thème est sauvegardé dans **localStorage** et persiste entre les sessions.

---

## 📡 API Endpoints

### Dashboard Core (19 endpoints)

```
GET  /dashboard
GET  /api/metrics
GET  /api/profiles
GET  /api/configs
GET  /api/urls
GET  /api/addons
GET  /api/system/info
POST /api/checkout/start
...
```

### JSON Editor (5 endpoints)

```
GET  /api/json-editor/files
POST /api/json-editor/load
POST /api/json-editor/save
POST /api/json-editor/validate
POST /api/json-editor/format
```

### Log Viewer (4 endpoints)

```
GET  /api/logs/list
POST /api/logs/filter
POST /api/logs/clear
GET  /api/logs/export
```

**Total**: 28 endpoints REST

---

## 🔧 Personnalisation

### Changer le port

Modifier [`scripts/run_dashboard.py`](scripts/run_dashboard.py:43) :

```python
mod.run_dashboard_server(host="127.0.0.1", port=9999)
```

### Changer l'hôte

Pour accéder depuis le réseau :

```python
mod.run_dashboard_server(host="0.0.0.0", port=8766)
```

---

## 📈 Performance

- **Démarrage**: <1s
- **Chargement page**: <500ms
- **Navigation**: <50ms (hash routing)
- **RAM**: 25-35 MB
- **Requêtes API**: <100ms moyenne

---

## 🐛 Dépannage

### Le dashboard ne démarre pas

**Vérifier que le port n'est pas utilisé :**

```bash
netstat -ano | findstr :8766
```

**Changer de port si nécessaire.**

### Les graphiques ne s'affichent pas

**Vérifier la connexion internet** (Chart.js est chargé depuis CDN).

Si hors ligne, télécharger Chart.js localement :

```bash
curl https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js -o static/js/chart.min.js
```

Puis modifier [`dashboard.html`](addons/addon-dashboard/templates/dashboard.html:11) :

```html
<script src="/static/js/chart.min.js"></script>
```

### Les données ne se chargent pas

**Ouvrir la console du navigateur** (F12) et vérifier les erreurs.

Les API doivent retourner du JSON valide.

---

## 📚 Documentation Complète

- [ROADMAP.md](ROADMAP.md) - Roadmap & améliorations (13 phases)
- [INDEX.md](INDEX.md) - Index dashboard (onglets, API, fonctionnalités)
- [INTEGRATION.md](INTEGRATION.md) - Guide d'intégration des add-ons
- [`addons/addon-dashboard/README.md`](../../addons/addon-dashboard/README.md) - README dashboard

---

## 🎉 Profitez !

Le dashboard est **100% opérationnel** et prêt à être utilisé !

**Accès**: http://127.0.0.1:8766/

---

**Version**: 2.0.0  
**Date**: 2026-02-05  
**Statut**: ✅ Production Ready
