# 🚀 Quick Start - Dashboard Camoufox

## Démarrer le dashboard

### Option 1 : Via le script Python existant

```bash
python scripts/run_dashboard.py
```

Le dashboard sera accessible à : **http://localhost:8766/**

### Option 2 : Démarrer manuellement

```python
from addons.addon_dashboard import run_dashboard_server

# Démarrer sur localhost:8766
run_dashboard_server(host="127.0.0.1", port=8766)

# Ou sur 0.0.0.0 si accessible à distance (non recommandé en production)
run_dashboard_server(host="0.0.0.0", port=8766)
```

---

## 📋 Vérifier l'installation

### 1. Structure de dossiers

Assure-toi que tous ces fichiers existent :

```
addons/addon-dashboard/
├── __init__.py                 ✅
├── manifest.json               ✅
├── README.md                   ✅
├── templates/
│   └── dashboard.html         ✅
└── static/
    ├── css/
    │   ├── main.css           ✅
    │   └── navigation.css      ✅
    └── js/
        ├── app.js             ✅
        └── addon-loader.js    ✅
```

Vérifier avec :
```bash
ls -la addons/addon-dashboard/
ls -la addons/addon-dashboard/templates/
ls -la addons/addon-dashboard/static/css/
ls -la addons/addon-dashboard/static/js/
```

### 2. Tester les endpoints API

```bash
# Santé serveur
curl http://localhost:8766/api/health

# Add-ons actifs (pour chargement dynamique)
curl http://localhost:8766/api/addons/active

# Info système
curl http://localhost:8766/api/system/info

# Métriques
curl http://localhost:8766/api/metrics
```

### 3. Ouvrir dans le navigateur

Ouvre un navigateur et va à :
```
http://localhost:8766/
```

---

## ✅ Checklist de test

- [ ] Dashboard se charge sans erreurs
- [ ] Navigation entre les 7 onglets fonctionne
- [ ] Toggle thème (clair/sombre) fonctionne
- [ ] Thème persiste après rafraîchissement (F5)
- [ ] Compteur uptime (en haut à droite) s'incrémente
- [ ] Console navigateur (F12) sans erreurs
- [ ] CSS et images se chargent correctement
- [ ] Responsive sur mobile (<768px)
- [ ] `/api/addons/active` retourne JSON valide

---

## 🎨 Tester les onglets

### Onglet Analytics (📊)
- Doit afficher 7 onglets principaux
- Bouton rafraîchir les métriques
- Tableau des runs

### Onglet Checkout (🛒)
- Sélecteurs (profil, URL, config)
- Bouton "Démarrer Checkout"
- Zone "Checkouts en cours"

### Onglet Configuration (⚙️)
- Sélecteur config
- Éditeur JSON
- Boutons Sauvegarder/Valider

### Onglet System (🖥️)
- Info système (profils, configs, URLs, add-ons)
- Sélecteur scripts
- Bouton Exécuter

### Onglet Advanced (🔧)
- Vide pour Phase 1 (à remplir Phase 2)

### Onglet Add-ons (🧩)
- Liste tous les add-ons
- Toggle actif/inactif
- Badge statut

### Onglet About (ℹ️)
- Infos système
- Version
- Crédits

---

## 🐛 Dépannage

### "Dashboard template not found"

**Problème** : Le fichier `templates/dashboard.html` n'existe pas ou mauvais chemin

**Solution** :
```bash
# Vérifier que le fichier existe
ls -la addons/addon-dashboard/templates/dashboard.html

# Vérifier les permissions
chmod 644 addons/addon-dashboard/templates/dashboard.html
```

### "CSS/JS ne se charge pas" (404 en console)

**Problème** : Les fichiers statiques ne sont pas trouvés

**Solution** :
```bash
# Vérifier les fichiers existent
ls -la addons/addon-dashboard/static/css/
ls -la addons/addon-dashboard/static/js/

# Vérifier les permissions
chmod 644 addons/addon-dashboard/static/css/*.css
chmod 644 addons/addon-dashboard/static/js/*.js
```

### Port 8766 déjà utilisé

**Solution** :
```python
# Dans run_dashboard_server(), changer le port
run_dashboard_server(host="127.0.0.1", port=8767)
```

### Erreur "Modules not found"

Assure-toi que le projet utilise Python 3.7+ avec les imports :
```python
import json
import mimetypes
import threading
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
```

Ces modules font partie de stdlib Python, aucune installation supplémentaire nécessaire.

---

## 📊 Vérifier les performances

### Ouvrir DevTools (F12)

**Onglet Network** :
- `dashboard.html` : ~15 KB
- `main.css` : ~15 KB
- `navigation.css` : ~5 KB
- `app.js` : ~7 KB
- `addon-loader.js` : ~6 KB
- **Total** : ~50 KB

**Onglet Console** :
- Aucune erreur (rouge)
- Aucun warning (orange) sur les fichiers du dashboard

**Onglet Performance** :
- Temps de chargement : <500ms
- DOM ready : <200ms

### Monitorer RAM (Terminal)

Sur Windows :
```cmd
tasklist /FI "IMAGENAME eq python.exe" /V | find "python"
```

Sur Linux/Mac :
```bash
ps aux | grep "run_dashboard"
# ou
top | grep python
```

Consommation attendue : **20-40 MB RAM**

---

## 🔗 URLs utiles

- **Dashboard** : http://localhost:8766/
- **API Health** : http://localhost:8766/api/health
- **API Add-ons** : http://localhost:8766/api/addons
- **API Add-ons actifs** : http://localhost:8766/api/addons/active
- **API Metrics** : http://localhost:8766/api/metrics
- **API System** : http://localhost:8766/api/system/info

---

## 📚 Documentation complète

Pour plus de détails sur l'implémentation :

- **Rapport Phase 1** : [`plans/dashboard_phase1_implementation_report.md`](../plans/dashboard_phase1_implementation_report.md)
- **Plan architecture** : [`plans/dashboard_optimized_layout.md`](../plans/dashboard_optimized_layout.md)
- **Mapping add-ons** : [`plans/dashboard_addons_mapping.md`](../plans/dashboard_addons_mapping.md)
- **Consolidation UX** : [`plans/dashboard_ux_consolidation.md`](../plans/dashboard_ux_consolidation.md)

---

## ✨ Prochaines étapes (Phase 2)

1. Implémenter le contenu des onglets
2. Créer les 12 nouveaux add-ons
3. Ajouter les formulaires et interactions
4. Intégrer Chart.js pour les graphiques
5. Ajouter les tests unitaires

---

**Besoin d'aide ?** Consulte le rapport d'implémentation Phase 1 ! 🚀
