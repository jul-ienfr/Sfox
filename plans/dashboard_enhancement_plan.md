# Plan d'Architecture - Dashboard Camoufox v2 (COMPLET ÉTENDU)
## Remplace le Launcher.bat par une Interface Web Universelle

## 📋 Analyse du Launcher - 17 Fonctionnalités à Intégrer

### **SECTION 1 : PROFILS** (Launcher items 1-2)
- [x] Créer/gérer des profils → UI formulaire
- [x] Ouvrir dossier Profils → Accès directe depuis dashboard
- [ ] Afficher détails profils (identity, fingerprint, etc.)

### **SECTION 2 : CHECKOUT** (Launcher items 3-4, 4H)
- [x] Lancer checkout (profil + URLs) → Déjà dans Checkout tab
- [ ] Site Recorder (enregistrer + générer config)
- [ ] Checkout Hybride (achat + apprentissage sur blocage)

### **SECTION 3 : FICHIERS/CONFIG** (Launcher items 5, 5D)
- [ ] Ouvrir dossier Configs sites → Gestionnaire fichiers
- [ ] Ouvrir dossier Data → Gestionnaire fichiers
- [ ] **Éditeur JSON universel** pour tous les fichiers

### **SECTION 4 : MAINTENANCE/TEST** (Launcher items 6-8)
- [ ] Installation/réparation dépendances
- [ ] Tester fingerprint d'un profil
- [ ] Migrer fingerprints (Chrome + Camoufox)

### **SECTION 5 : OUTILS** (Launcher items 9-17)
- [ ] Convertisseur session/config site (3 sous-options)
  - [ ] Convertir session → auto.json
  - [ ] Générer Playwright depuis auto.json
  - [ ] Générer config site depuis auto.json
- [ ] Outils config (diff/lint/validate)
- [x] Dashboard (ce qu'on est en train de faire !)
- [ ] Checkout depuis file (addon-queue)
- [ ] Migrer site_configs (défauts)
- [ ] API serveur (addon-api, port 8765)
- [ ] Lancer les tests
- [ ] Afficher menu (i18n fr/en)
- [ ] Vérifier environnement

---

## 🎯 Plan d'Intégration Dashboard = Dashboard Launcher

### **STRUCTURE DES ONGLETS PROPOSÉE**

```
┌──────────────────────────────────────────────────────────────┐
│ 🚀 CAMOUFOX DASHBOARD - Contrôle Universel                  │
├──────────────────────────────────────────────────────────────┤
│ [📊][🛒][👤][⚙️][📁][🧩][📅][🔧][🔒][📈][🎨][📱][ℹ️]  │
└──────────────────────────────────────────────────────────────┘

📊 Métriques           - Monitoring & analytics
🛒 Checkout            - Lancer checkout + file
👤 Profils             - Gérer profils
⚙️ Configs             - Éditeur JSON sites
📁 JSON Editor         - Tous fichiers JSON
🧩 Add-ons             - Activation & config
📅 Planning            - Programmation & workflows
🔧 Système             - Outils & scripts
🔒 Sécurité            - Auth & permissions (NOUVEAU)
📈 Reporting           - Rapports & exports (NOUVEAU)
🎨 Personnalisation    - Thème & UX (NOUVEAU)
📱 Notifications       - Alertes & webhooks (NOUVEAU)
ℹ️ À Propos            - Info système & help
```

---

## 🏗️ ARCHITECTURE DÉTAILLÉE

### **ONGLET 1: 📊 Métriques** (Existant + Amélioré)
```
SECTION A : Vue d'ensemble (Dashboards)
├─ Cartes KPI : succès / échecs / en cours / taux conversion
├─ Métrique uptime système
├─ Checkouts complétés (jour/semaine/mois)
└─ Alerte anomalies (RED si < 70% succès)

SECTION B : Graphiques avancés
├─ Graphique 7 jours (succès vs échecs)
├─ Comparaison périodes (semaine vs semaine -1)
├─ Heatmap succès/échecs par heure/jour
├─ Courbe tendance avec prévisions
└─ Widgets personnalisables (drag & drop)

SECTION C : Tableau des runs (30 derniers)
├─ Filtres avancés (profil, statut, date)
├─ Tags colorés par type
├─ Replay bouton (pour échecs)
└─ Export CSV/PDF

SECTION D : Export & Rapports
├─ Générer rapport PDF (périodique)
├─ Export Excel avec graphiques
├─ Planifier envois automatiques
└─ Custom KPIs
```

### **ONGLET 2: 🛒 Checkout** (Amélioré)
```
SECTION A : Lancer un checkout
├─ Sélectionner profil (dropdown)
├─ Sélectionner URL (urls.txt)
├─ Sélectionner config site
└─ Bouton "▶ Démarrer"

SECTION B : Checkouts en cours
└─ Progression + logs temps réel

SECTION C : File d'attente (addon-queue)
├─ Voir les checkouts en attente
├─ Ajouter à la file
├─ Bouton "Lancer depuis file"
└─ Historique de la file
```

### **ONGLET 3: 👤 Profils** (Amélioré)
```
SECTION A : Créer profil
├─ Bouton "+ Nouveau profil"
├─ Formulaire interactif
│  ├─ Nom du profil
│  ├─ Navigateur (Chrome/Camoufox)
│  ├─ Création identity
│  └─ Génération fingerprint
└─ Sauvegarder

SECTION B : Liste profils existants
├─ Afficher tous les profils
├─ Pour chaque profil :
│  ├─ Nom + statut
│  ├─ Identity (email, nom, adresse)
│  ├─ Fingerprint (user-agent, etc.)
│  ├─ Dernière utilisation
│  ├─ Statistiques (succès/échecs)
│  ├─ Boutons :
│  │  ├─ Éditer identity
│  │  ├─ Voir fingerprint
│  │  ├─ Tester FP
│  │  ├─ Dupliquer
│  │  ├─ Exporter
│  │  ├─ Comparer avec autre
│  │  └─ Supprimer
│  └─ Path vers dossier

SECTION C : Outils profils
├─ Migrer fingerprints
│  ├─ Dry-run
│  └─ Migrer
├─ Backup/Restore profils
├─ Import profils (from JSON)
└─ Ouvrir dossier Profils
```

### **ONGLET 4: ⚙️ Configs** (Amélioré)
```
SECTION A : Éditeur de config site
├─ Sélectionner une config
├─ Éditeur JSON avec coloration
├─ Formulaire UI contextuel (optionnel)
├─ Validation en temps réel
├─ Aperçu structure
└─ Sauvegarder

SECTION B : Outils configs
├─ Diff entre deux configs
├─ Lint (vérifier erreurs)
├─ Validate (schéma)
├─ Suggestions d'optimisations
├─ Linter report
└─ Repair (correction auto)

SECTION C : Templates & Import
├─ Créer depuis template
├─ Migrer configs défaut
├─ Importer config
├─ Exporter config
├─ Collections personnalisées
└─ Partage de configs (encrypted)

SECTION D : Comparaison & Versioning
├─ Historique versions
├─ Rollback à version antérieure
├─ Changelog des modifications
└─ Branches de test
```

### **ONGLET 5: 📁 JSON Editor** (NOUVEAU - Universel)
```
DOSSIERS PRINCIPAUX :
├─ data/
│  ├─ settings.json
│  ├─ engine_defaults.json
│  ├─ schedule.json
│  ├─ addon_*.json (configs add-ons)
│  ├─ identity_data.json
│  ├─ countries.json
│  └─ [autres fichiers]
│
├─ site_configs/
│  └─ [tous les *.json des sites]
│
└─ addons/
   ├─ addons.json (config activation)
   └─ [dossiers add-ons]

UI EDITOR :
├─ Explorateur fichiers (tree view)
├─ Lecteur JSON
├─ Éditeur avec validation
├─ Aperçu de la structure
├─ Onglets multiples
├─ Boutons :
│  ├─ Créer fichier
│  ├─ Renommer
│  ├─ Dupliquer
│  ├─ Sauvegarder
│  ├─ Valider (schéma)
│  ├─ Télécharger
│  ├─ Upload fichier
│  ├─ Format/prettify
│  ├─ Comparer fichiers
│  └─ Supprimer
│
└─ Recherche globale (Ctrl+F)
   ├─ Regex support
   ├─ Replace across files
   └─ Highlight matches
```

### **ONGLET 6: 🧩 Add-ons** (Amélioré)
```
SECTION A : Gestionnaire add-ons
├─ Liste tous les add-ons (21+)
├─ Pour chaque :
│  ├─ Statut (actif/inactif)
│  ├─ Description
│  ├─ Version + changelog
│  ├─ Dépendances
│  ├─ Taille disque
│  ├─ Dernière update
│  └─ Bouton Toggle
└─ Sync avec addons.json

SECTION B : Marketplace (Nouveau)
├─ Add-ons communautaires
├─ Installer depuis marketplace
├─ Évaluations & votes
├─ Changelog communautaires
└─ Sécurité check

SECTION C : Sections dynamiques (si actif)
├─ 🎯 Sniper (si addon-sniper actif)
├─ 💰 Arbitrage (si addon-arbitrage actif)
├─ ⏰ Scheduler (si addon-scheduler actif)
├─ 🔔 Notifications (si addon-notifications actif)
└─ [autres add-ons...]

SECTION D : Création d'add-ons (Nouveau)
├─ Template generator
├─ Code editor
├─ Local testing
└─ Publish to marketplace
```

### **ONGLET 7: 📅 Planning** (NOUVEAU - Avancé)
```
SECTION A : Vue calendrier
├─ Affichage mois/semaine/jour
├─ Checkouts programmés (color-coded)
├─ Workflows visuels
├─ Cliquer pour détails
├─ Drag & drop pour modifier
└─ Multi-views (agenda, gantt, kanban)

SECTION B : Créer checkout programmé
├─ Profil
├─ URL
├─ Config site
├─ Date/heure (datetime picker)
├─ Mode (once/daily/weekly/custom cron)
├─ Condition optionnelle
├─ Retry policy
├─ Notification triggers
└─ Sauvegarder

SECTION C : Workflows visuels (Nouveau)
├─ Builder drag & drop
├─ Étapes conditionnelles (Si X alors Y)
├─ Chaînes d'actions
├─ Variables globales
├─ Webhooks entrants/sortants
├─ Scripts Python/JS inline
├─ Intégrations (Zapier/Make)
└─ Tester workflow

SECTION D : Gestion schedules
├─ Lister tous les schedules
├─ Modifier/supprimer
├─ Exécuter maintenant
├─ Dupliquer schedule
├─ Voir historique exécutions
├─ Statistiques succès/échecs
└─ Sync avec files

SECTION E : Automation Avancée
├─ Règles conditionnelles
├─ Escalade d'alertes
├─ Auto-retry avec backoff exponentiel
├─ Rate limiting
├─ Throttling
└─ Circuit breaker
```

### **ONGLET 8: 🔧 Système** (Amélioré)
```
SECTION A : État du système
├─ Profils : N
├─ Configs : N
├─ URLs : N
├─ Add-ons actifs : N/total
├─ Checkouts complétés : N
├─ Uptime : hh:mm:ss
├─ Santé système (CPU, RAM, disque)
└─ Dernier update

SECTION B : Scripts & Outils
├─ [6] Installation/réparation dépendances
├─ [7] Tester fingerprint
├─ [8] Migrer fingerprints
├─ [4] Site Recorder
├─ [4H] Hybrid Checkout
├─ [9] Convertisseur session/config
├─ [10] Config Tools
├─ [13] Migrer configs défaut
├─ [14] API Server
├─ [15] Lancer tests
├─ [17] Vérifier environnement
└─ Scripts personnalisés

SECTION C : Logs & Monitoring
├─ Console logs en direct
├─ Historique récent
├─ Filtrer par niveau (DEBUG/INFO/WARN/ERROR)
├─ Recherche logs
├─ Export logs
├─ Logs structurés (JSON)
├─ Streaming en temps réel
└─ Archive & rotation

SECTION D : Mode Sandbox (Nouveau)
├─ Environnement isolé de test
├─ Mocks de réponses API
├─ Tests A/B de configs
├─ Simulation checkouts
└─ Profiler performance
```

### **ONGLET 9: 🔒 Sécurité** (NOUVEAU)
```
SECTION A : Authentification
├─ Login/Mot de passe
├─ 2FA (TOTP/SMS)
├─ OAuth (Google, GitHub)
├─ Sessions management
├─ Timeout inactivité
└─ Remember device

SECTION B : Permissions & Rôles
├─ Admin (accès complet)
├─ Opérateur (lancer checkouts)
├─ Lecteur (view-only)
├─ Custom roles
├─ Assignation utilisateurs
└─ Audit d'accès

SECTION C : Chiffrement & Confidentialité
├─ Vault sécurisé (cartes bancaires)
├─ Chiffrement données sensibles
├─ Clés de chiffrement gérées
├─ Secrets management
├─ Variables d'environnement cachées
└─ Masquage données (PII)

SECTION D : Journal d'Audit
├─ Qui a fait quoi et quand
├─ IP source & user agent
├─ Actions modifiant l'état
├─ Tentatives d'accès échouées
├─ Export audit trail
├─ Alertes sécurité
└─ Compliance reports

SECTION E : API Keys & Tokens
├─ Générer API keys
├─ Revoquer tokens
├─ Rate limiting par clé
├─ Permissions par clé
├─ Historique utilisation
└─ Expirations

SECTION F : Paramètres de Sécurité
├─ HTTPS obligatoire
├─ CORS configuration
├─ CSP headers
├─ CSRF protection
├─ Password policy
└─ Backup encryption
```

### **ONGLET 10: 📈 Reporting** (NOUVEAU)
```
SECTION A : Rapports personnalisés
├─ Builder de rapports (drag & drop)
├─ Sélectionner métriques
├─ Filtres multiples
├─ Période personnalisée
├─ Groupements (par profil, config, etc.)
└─ Sauvegarde templates

SECTION B : Exports
├─ Format PDF (avec design)
├─ Format Excel (multi-sheets)
├─ Format CSV
├─ Envoi email automatique
├─ Webhook export
├─ Compression archives
└─ Cloud storage (Google Drive, OneDrive)

SECTION C : Dashboards Personnalisés
├─ Créer dashboard custom
├─ Widgets personnalisables
├─ Drag & drop layout
├─ Sauvegarder favoris
├─ Partager dashboards
├─ Planifier rafraîchissement
└─ Export dashboard

SECTION D : Analytics Avancées
├─ Cohort analysis
├─ Funnel analysis
├─ Churn prediction
├─ LTV calculation
├─ Anomaly detection
├─ Forecast trends
└─ Custom metrics

SECTION E : Alertes Intelligentes
├─ Règles d'alerte personnalisables
├─ Escalade (email → SMS → appel)
├─ Agrégation d'alertes
├─ Mode silence/ne pas déranger
├─ Historique alertes
└─ Notification logs
```

### **ONGLET 11: 🎨 Personnalisation** (NOUVEAU)
```
SECTION A : Thème & Apparence
├─ Thèmes prédéfinis
├─ Mode clair/sombre (auto)
├─ Couleurs personnalisables
├─ Logo personnalisé
├─ Font sizes
├─ Densité d'affichage (compact/normal/spacious)
└─ Sauvegarde thème

SECTION B : Layouts & UX
├─ Layout d'onglets personnalisable
├─ Widgets favoris (pinned)
├─ Collapsible sections
├─ Sidebar positioning (left/right)
├─ Responsive breakpoints
└─ Mémoriser scroll positions

SECTION C : Raccourcis Clavier
├─ Afficher tous les raccourcis (?)
├─ Personnaliser raccourcis
├─ Commandes rapides (Ctrl+K)
├─ Vim mode (optionnel)
├─ Export raccourcis
└─ Import configuration

SECTION D : Accessibilité
├─ Contraste amélioré
├─ Reader mode (lecteur d'écran)
├─ Taille police réglable
├─ Spacing augmenté
├─ Focus indicators visibles
├─ Keyboard navigation
└─ Language override

SECTION E : Intégrations UI
├─ Thème IDE (VSCode matching)
├─ Wallpapers
├─ Animations (activer/désactiver)
├─ Sound effects
└─ Notifications toast

SECTION F : Import/Export Config
├─ Exporter settings
├─ Importer settings
├─ Sync settings (cloud)
├─ Gérer versions locales
└─ Reset à défauts
```

### **ONGLET 12: 📱 Notifications** (NOUVEAU)
```
SECTION A : Centre de Notifications
├─ Notifications persistantes
├─ Toast temporaires
├─ Historique (30 jours)
├─ Marquer comme lu/non lu
├─ Suppression groupée
├─ Filtrer par type
└─ Recherche notifications

SECTION B : Configuration Alertes
├─ Créer règles d'alerte
├─ Conditions multiples
├─ Escalade (email → SMS → appel)
├─ Fréquence min entre alertes
├─ Fenêtres de silence
├─ Groupement par type
└─ Sauvegarder profils alerte

SECTION C : Canaux de Notification
├─ Notifications in-app
├─ Email SMTP
├─ SMS (Twilio)
├─ Discord webhooks
├─ Slack webhooks
├─ Telegram bot
├─ Microsoft Teams
├─ Custom webhooks
└─ Webhook signing (sécurité)

SECTION D : Templates d'Alertes
├─ Templates prédéfinis
├─ Créer custom templates
├─ Variables disponibles (profil, status, etc.)
├─ Rich formatting (HTML/MD)
├─ Attachements fichiers
└─ Prévisualisation avant envoi

SECTION E : Test & Monitoring
├─ Test channel envoi
├─ Historique livraison
├─ Retry failed notifications
├─ Rate limiting configuration
├─ Quota management
└─ Analytics notifications

SECTION F : Intégrations Webhooks
├─ Webhooks entrants (GitHub, GitLab)
├─ Webhooks sortants (custom)
├─ Event routing
├─ Payload transformation
├─ Retry policy
└─ Signature verification
```

### **ONGLET 13: ℹ️ À Propos** (Amélioré)
```
SECTION A : Infos système
├─ Version Camoufox
├─ Version Python
├─ OS / Architecture
├─ Navigateurs disponibles
├─ Chemins clés
├─ Taille stockage utilisé
└─ Configuration système

SECTION B : Langue & Paramètres Généraux
├─ Sélecteur langue
│  ├─ Français
│  ├─ English
│  ├─ Español
│  └─ [autres langues]
├─ Thème (clair/sombre)
├─ Taille console
├─ Autorefresh interval
└─ Sauvegarder préférences

SECTION C : Backup & Restore
├─ Créer backup complet
├─ Lister backups
├─ Restaurer backup
├─ Auto-backup schedule
├─ Cloud backup (Dropbox, Google Drive)
├─ Encryption backup
└─ Restore point management

SECTION D : Mise à Jour
├─ Version actuelle
├─ Vérifier mises à jour
├─ Changelog versions
├─ Auto-update setting
├─ Rollback version
└─ Update history

SECTION E : Documentation & Help
├─ Lien guide.md
├─ Lien README
├─ Tutoriels interactifs (guided tours)
├─ Contextual help (tooltips)
├─ FAQ dynamique
├─ Vidéos démonstration
├─ Support / Issues
├─ Discord community
└─ Documentation API

SECTION F : À Propos de Camoufox
├─ Équipe
├─ Licence
├─ Sponsors
├─ Crédits
└─ Contact
```

---

## 🔌 API REST - Endpoints Complétés

### Authentication
```
POST   /api/auth/login                        # Login
POST   /api/auth/logout                       # Logout
POST   /api/auth/register                     # Register
POST   /api/auth/2fa/setup                    # 2FA setup
POST   /api/auth/2fa/verify                   # 2FA verify
POST   /api/auth/refresh-token                # Refresh token
GET    /api/auth/me                           # Current user
```

### JSON Editor
```
GET    /api/json/browse?path=data             # Explorer fichiers
GET    /api/json/read?path=data/urls.txt      # Lire fichier
PUT    /api/json/write?path=...               # Écrire fichier
DELETE /api/json/delete?path=...              # Supprimer fichier
POST   /api/json/validate?path=...            # Valider JSON
POST   /api/json/diff                         # Comparer fichiers
POST   /api/json/search                       # Recherche
POST   /api/json/backup                       # Backup fichier
```

### Scripts & Outils
```
POST   /api/script/site-recorder              # Lancer recorder
POST   /api/script/hybrid-checkout            # Lancer hybrid
POST   /api/script/install-dependencies       # Réparer dépendances
POST   /api/script/test-fingerprint/{pid}     # Tester FP profil
POST   /api/script/migrate-fingerprints       # Migrer FP
POST   /api/script/session-to-auto            # Convertir session
POST   /api/script/auto-to-playwright         # Générer PW
POST   /api/script/auto-to-site-config        # Générer config
POST   /api/script/config-diff                # Diff configs
POST   /api/script/config-lint                # Lint config
POST   /api/script/config-validate            # Validate config
POST   /api/script/migrate-configs            # Migrer configs
POST   /api/script/run-tests                  # Lancer tests
POST   /api/script/verify-environment         # Vérifier env
POST   /api/system/api-server/start           # Démarrer API
POST   /api/system/api-server/stop            # Arrêter API
GET    /api/system/health                     # Health check
GET    /api/system/metrics                    # System metrics
```

### Queue Management
```
GET    /api/queue/list                        # Lister file
POST   /api/queue/add                         # Ajouter à file
DELETE /api/queue/remove/{id}                 # Retirer
GET    /api/queue/status/{id}                 # Status item
POST   /api/queue/run-next                    # Exécuter suivant
POST   /api/queue/pause/{id}                  # Pause item
POST   /api/queue/resume/{id}                 # Resume item
```

### Profiles
```
GET    /api/profiles                          # Lister profils
GET    /api/profiles/{id}                     # Détails profil
POST   /api/profiles                          # Créer profil
PUT    /api/profiles/{id}                     # Modifier profil
DELETE /api/profiles/{id}                     # Supprimer profil
POST   /api/profiles/{id}/duplicate            # Dupliquer profil
POST   /api/profiles/{id}/backup               # Backup profil
POST   /api/profiles/{id}/test-fingerprint     # Tester FP
GET    /api/profiles/{id}/statistics           # Statistiques
```

### Configs
```
GET    /api/configs                           # Lister configs
GET    /api/configs/{id}                      # Détails config
POST   /api/configs                           # Créer config
PUT    /api/configs/{id}                      # Modifier config
DELETE /api/configs/{id}                      # Supprimer config
POST   /api/configs/{id}/validate              # Valider config
GET    /api/configs/{id}/history               # Historique versions
POST   /api/configs/{id}/rollback               # Rollback version
```

### Metrics & Analytics
```
GET    /api/metrics/overview                  # Vue d'ensemble
GET    /api/metrics/runs                      # Statistiques runs
GET    /api/metrics/trends                    # Tendances
GET    /api/metrics/heatmap                   # Heatmap succès/échecs
POST   /api/metrics/export                    # Export rapport
GET    /api/metrics/alerts                    # Alertes
```

### Notifications & Webhooks
```
GET    /api/notifications                     # Lister notifs
GET    /api/notifications/{id}                # Détails notif
POST   /api/notifications/{id}/read            # Marquer lu
DELETE /api/notifications/{id}                # Supprimer notif
POST   /api/webhooks                          # Créer webhook
PUT    /api/webhooks/{id}                     # Modifier webhook
DELETE /api/webhooks/{id}                     # Supprimer webhook
GET    /api/webhooks/{id}/history              # Historique appels
POST   /api/webhooks/{id}/test                 # Tester webhook
```

### Workflows
```
GET    /api/workflows                         # Lister workflows
GET    /api/workflows/{id}                    # Détails workflow
POST   /api/workflows                         # Créer workflow
PUT    /api/workflows/{id}                    # Modifier workflow
DELETE /api/workflows/{id}                    # Supprimer workflow
POST   /api/workflows/{id}/run                 # Exécuter workflow
GET    /api/workflows/{id}/executions          # Historique exécutions
```

### Security & Permissions
```
GET    /api/security/users                    # Lister utilisateurs
POST   /api/security/users                    # Créer utilisateur
PUT    /api/security/users/{id}                # Modifier utilisateur
DELETE /api/security/users/{id}                # Supprimer utilisateur
GET    /api/security/roles                    # Lister rôles
POST   /api/security/api-keys                  # Générer API key
DELETE /api/security/api-keys/{id}             # Révoquer key
GET    /api/security/audit-log                 # Audit trail
```

### Settings & Preferences
```
GET    /api/settings                          # Récup settings
PUT    /api/settings                          # Mettre à jour settings
GET    /api/settings/theme                    # Récup thème
PUT    /api/settings/theme                    # Mettre à jour thème
GET    /api/settings/notifications             # Config notifications
PUT    /api/settings/notifications             # Modifier config
POST   /api/settings/backup                    # Backup settings
POST   /api/settings/restore                   # Restore settings
```

### Add-ons Management
```
GET    /api/addons                            # Lister add-ons
GET    /api/addons/{id}                       # Détails add-on
POST   /api/addons/{id}/enable                 # Activer add-on
POST   /api/addons/{id}/disable                # Désactiver add-on
POST   /api/addons/install                     # Installer from marketplace
POST   /api/addons/{id}/update                 # Mettre à jour add-on
POST   /api/addons/{id}/uninstall              # Désinstaller add-on
GET    /api/addons/marketplace                 # Marketplace
```

---

## 📊 État Système - État Persistant

### En Mémoire
```python
_running_scripts = {
    "site-recorder": {"status": "running", "pid": 1234, "start": "2026-02-04T22:00:00Z"},
    "tests": {"status": "completed", "passed": 45, "failed": 2, "duration": 125}
}

_system_info = {
    "profiles": 5,
    "configs": 12,
    "urls": 42,
    "uptime": 3600,
    "last_update": "2026-02-04T22:36:00Z",
    "users_online": 2,
    "active_workflows": 3
}

_active_sessions = {
    "session_uuid": {"user_id": 1, "start": "2026-02-04T20:00:00Z", "ip": "192.168.1.1"}
}

_alerts = [
    {"type": "warning", "message": "Low disk space", "timestamp": "...", "acknowledged": false}
]
```

### Persistant
- Tous les fichiers JSON du projet
- Logs dans `data/logs/`
- Queue dans mémoire (ou DB simple SQLite)
- Settings utilisateur dans `data/user_settings.json`
- Backup snapshots dans `data/backups/`
- Audit trail dans `data/audit_logs.db`
- Webhook history dans `data/webhooks_history.db`
- API keys dans `data/api_keys.db` (chiffré)

---

## ✅ Checklist d'Implémentation COMPLÈTE

### Phase 1 : Infrastructure de Base
- [ ] Réorganiser HTML en onglets (13 totaux)
- [ ] Styliser interface modern/responsive
- [ ] Système de routing onglets robuste
- [ ] Base pour API endpoints
- [ ] System de cache (Redis optional)
- [ ] Message queue (pour jobs longs)

### Phase 2 : Onglets Existants (Amélioration)
- [ ] 👤 Profils : Affichage + édition complète
- [ ] ⚙️ Configs : Éditeur + outils (diff/lint)
- [ ] 🧩 Add-ons : Sections dynamiques

### Phase 3 : Onglets de Base (Implémentation)
- [ ] 📁 JSON Editor : Explorateur + éditeur universel
- [ ] 📅 Planning : Calendrier + scheduling
- [ ] 🔧 Système : Tous les scripts/outils
- [ ] ℹ️ À Propos : Infos + langue

### Phase 4 : Onglets Avancés (Sécurité & Analytics)
- [ ] 🔒 Sécurité : Auth + permissions + audit
- [ ] 📈 Reporting : Rapports + exports + alertes
- [ ] 🎨 Personnalisation : Thème + layouts
- [ ] 📱 Notifications : Webhooks + channels

### Phase 5 : Fonctionnalités Avancées
- [ ] 📊 Métriques : Dashboards personnalisables + ML
- [ ] 🛒 Checkout : Queue améliorée + replay
- [ ] 📅 Planning : Workflows visuels + automation

### Phase 6 : Scripts & Outils
- [ ] Wrapper pour scripts Python existants
- [ ] Gestion des processus asynchrones
- [ ] Streaming logs en temps réel
- [ ] Gestion des erreurs/timeouts

### Phase 7 : Intégrations Externes
- [ ] Discord/Slack webhooks
- [ ] Google Sheets API
- [ ] OAuth providers
- [ ] Cloud storage (Drive, OneDrive)

### Phase 8 : Testing & QA
- [ ] Tests unitaires API
- [ ] Tests E2E
- [ ] Tests de charge
- [ ] Audit sécurité

### Phase 9 : Polissage
- [ ] Documentation complète
- [ ] Tutoriels interactifs
- [ ] Performance & optimisations
- [ ] UX/design final

---

## 🎯 Bénéfice Final

✅ **Dashboard = Remplacement complet du Launcher.bat**
✅ Pas besoin de terminal pour aucune fonctionnalité
✅ Interface web moderne et responsive
✅ Toutes les 17 fonctionnalités du Launcher accessibles
✅ **NOUVEAU: Sécurité multi-utilisateurs complète**
✅ **NOUVEAU: Analytics & reporting avancés**
✅ **NOUVEAU: Workflows visuels & automation**
✅ **NOUVEAU: Notifications & alertes intelligentes**
✅ **NOUVEAU: Personnalisation complète UX**
✅ Contrôle complet du système en un seul endroit
✅ Futur : Compatible avec autres OS (Linux, Mac)
✅ Futur : Mobile app (React Native)
✅ Futur : Collaboration multi-utilisateurs
✅ Futur : Marketplace d'extensions communautaires

---

## 🚀 FONCTIONNALITÉS AVANCÉES SUPPLÉMENTAIRES

### **ONGLET 14: 🤖 Intelligence Artificielle & ML** (NOUVEAU)
```
SECTION A : Prédictions & Recommandations
├─ Prédiction de succès checkout (ML model)
├─ Recommandation de meilleurs profils par site
├─ Optimisation automatique des configs
├─ Détection d'anomalies comportementales
├─ Prédiction de temps d'exécution
└─ Scoring de qualité des fingerprints

SECTION B : Auto-Apprentissage
├─ Apprentissage des patterns de succès
├─ Amélioration automatique des sélecteurs
├─ Adaptation aux changements de sites
├─ Détection de nouvelles protections anti-bot
├─ Suggestions d'amélioration proactives
└─ Base de connaissances évolutive

SECTION C : Chatbot Assistant IA
├─ Assistant conversationnel intégré
├─ Aide contextuelle intelligente
├─ Génération de configs par description
├─ Debugging assisté par IA
├─ Suggestions de solutions aux erreurs
└─ Documentation interactive

SECTION D : Vision par Ordinateur
├─ Analyse de screenshots échecs
├─ Détection automatique de CAPTCHAs
├─ Reconnaissance d'éléments UI
├─ Validation visuelle de checkouts
├─ Détection de changements visuels
└─ OCR pour extraction de données

SECTION E : NLP & Traitement Texte
├─ Analyse de logs en langage naturel
├─ Génération de rapports automatiques
├─ Traduction automatique multi-langues
├─ Extraction d'informations structurées
├─ Sentiment analysis sur feedback
└─ Génération de documentation

SECTION F : Training & Fine-tuning
├─ Interface pour labelliser données
├─ Entraînement de modèles personnalisés
├─ Évaluation de performance modèles
├─ A/B testing de modèles
├─ Export/import de modèles
└─ Versioning des modèles
```

### **ONGLET 15: 🌐 Multi-Instance & Orchestration** (NOUVEAU)
```
SECTION A : Gestion Multi-Instances
├─ Dashboard central pour N instances
├─ Synchronisation d'état temps réel
├─ Distribution de charge intelligente
├─ Failover automatique
├─ Health monitoring distribué
└─ Configuration centralisée

SECTION B : Orchestration de Flotte
├─ Déploiement sur plusieurs machines
├─ Scaling horizontal automatique
├─ Load balancing intelligent
├─ Gestion de ressources distribuées
├─ Coordination de checkouts massifs
└─ Pool de profils partagés

SECTION C : Cloud & Infrastructure
├─ Déploiement Docker/Kubernetes
├─ Auto-scaling basé sur charge
├─ Multi-cloud (AWS, GCP, Azure)
├─ Infrastructure as Code (Terraform)
├─ CI/CD intégré
└─ Monitoring infrastructure

SECTION D : Distributed Queueing
├─ Message queue distribuée (RabbitMQ/Kafka)
├─ Job scheduling distribué
├─ Priority queues
├─ Dead letter queues
├─ Retry policies avancées
└─ Event sourcing

SECTION E : Coordination & Consensus
├─ Leader election
├─ Distributed locks
├─ Consensus algorithms (Raft)
├─ State synchronization
├─ Conflict resolution
└─ Split-brain prevention

SECTION F : Edge Computing
├─ Déploiement en edge locations
├─ Cache distribué géographique
├─ Latence minimale par région
├─ Geo-routing intelligent
└─ Data sovereignty compliance
```

### **ONGLET 16: 💾 Base de Données & Big Data** (NOUVEAU)
```
SECTION A : Gestionnaire de BDD
├─ Migration de JSON vers SQL/NoSQL
├─ PostgreSQL pour données relationnelles
├─ MongoDB pour données flexibles
├─ Redis pour cache haute performance
├─ TimescaleDB pour séries temporelles
└─ Elasticsearch pour recherche full-text

SECTION B : Data Warehouse
├─ ETL pipelines (Extract, Transform, Load)
├─ Data lake pour analytics historiques
├─ Agrégations pré-calculées
├─ Partitioning & sharding
├─ Compression & archivage
└─ Cold storage pour vieilles données

SECTION C : Analytics en Temps Réel
├─ Streaming analytics (Apache Flink/Spark)
├─ Complex event processing
├─ Real-time aggregations
├─ Sliding windows
├─ Alertes en temps réel
└─ Live dashboards

SECTION D : Requêtes Avancées
├─ Query builder visuel
├─ SQL editor avec autocomplétion
├─ Requêtes saved & favoris
├─ Query optimization suggestions
├─ Explain plans visualization
└─ Performance profiling

SECTION E : Data Science Tools
├─ Jupyter notebooks intégrés
├─ Pandas/NumPy pour analyse
├─ Visualisations interactives (Plotly)
├─ Statistical analysis tools
├─ Feature engineering
└─ Model training pipelines

SECTION F : Backup & Recovery
├─ Backups automatiques incrémentiels
├─ Point-in-time recovery
├─ Cross-region replication
├─ Disaster recovery plans
├─ Backup testing automatique
└─ Retention policies
```

### **ONGLET 17: 🔬 Testing & QA** (NOUVEAU)
```
SECTION A : Test Runner Intégré
├─ Lancer tests unitaires
├─ Tests d'intégration
├─ Tests end-to-end
├─ Tests de régression
├─ Tests de performance
└─ Tests de sécurité

SECTION B : Test Generation
├─ Génération automatique de tests
├─ Property-based testing
├─ Mutation testing
├─ Fuzz testing
├─ Contract testing
└─ Visual regression testing

SECTION C : Mocking & Stubbing
├─ Mock de sites web
├─ Stub de réponses API
├─ Network simulation
├─ Error injection
├─ Latency simulation
└─ Service virtualization

SECTION D : Coverage & Reporting
├─ Code coverage visualization
├─ Branch coverage
├─ Test reports HTML/PDF
├─ Trends historiques
├─ Flaky tests detection
└─ Test impact analysis

SECTION E : Performance Testing
├─ Load testing (1000+ req/s)
├─ Stress testing
├─ Spike testing
├─ Endurance testing
├─ Scalability testing
└─ Capacity planning

SECTION F : Continuous Testing
├─ Tests automatiques sur commit
├─ Parallel test execution
├─ Test sharding
├─ Smart test selection
├─ Fast feedback loops
└─ Quality gates
```

### **ONGLET 18: 📦 DevOps & Infrastructure** (NOUVEAU)
```
SECTION A : Container Management
├─ Docker images builder
├─ Container registry privé
├─ Multi-stage builds
├─ Image scanning sécurité
├─ Layer optimization
└─ Container orchestration

SECTION B : Kubernetes Integration
├─ Helm charts déploiement
├─ Pods management
├─ Services & ingress
├─ ConfigMaps & Secrets
├─ Auto-scaling HPA/VPA
└─ Rolling updates

SECTION C : CI/CD Pipelines
├─ Pipeline builder visuel
├─ GitHub Actions intégration
├─ GitLab CI/CD
├─ Jenkins integration
├─ Deployment strategies (Blue/Green, Canary)
└─ Rollback automatique

SECTION D : Infrastructure Monitoring
├─ Prometheus metrics
├─ Grafana dashboards
├─ Distributed tracing (Jaeger)
├─ Log aggregation (ELK stack)
├─ APM (Application Performance Monitoring)
└─ Error tracking (Sentry)

SECTION E : Secret Management
├─ HashiCorp Vault integration
├─ Encrypted secrets at rest
├─ Secret rotation automatique
├─ Access policies granulaires
├─ Audit trail des accès
└─ Emergency access procedures

SECTION F : Observability
├─ OpenTelemetry integration
├─ Metrics, logs, traces unifiés
├─ Service mesh (Istio)
├─ Chaos engineering tools
├─ Synthetic monitoring
└─ Real user monitoring (RUM)
```

### **ONGLET 19: 💰 Business Intelligence & ROI** (NOUVEAU)
```
SECTION A : Analyse Financière
├─ Coût par checkout (succès/échec)
├─ ROI par profil/config/site
├─ Analyse des dépenses infrastructure
├─ Budget tracking & forecasting
├─ Cost optimization suggestions
└─ Profit margin analysis

SECTION B : Business Metrics
├─ Customer lifetime value (CLV)
├─ Acquisition cost
├─ Conversion funnel analysis
├─ Churn rate & retention
├─ Revenue per user
└─ Market basket analysis

SECTION C : Competitive Intelligence
├─ Benchmark vs concurrents
├─ Market share analysis
├─ Pricing intelligence
├─ Trend analysis
├─ SWOT analysis
└─ Gap analysis

SECTION D : Forecasting & Planning
├─ Demand forecasting
├─ Capacity planning
├─ Resource allocation
├─ Scenario planning
├─ What-if analysis
└─ Monte Carlo simulations

SECTION E : Executive Dashboards
├─ KPI scorecard
├─ OKR tracking
├─ Board reports
├─ Investor metrics
├─ Quarterly reviews
└─ Strategic planning views

SECTION F : Compliance & Governance
├─ GDPR compliance tracking
├─ Audit trails
├─ Policy enforcement
├─ Risk management
├─ Regulatory reporting
└─ Data governance
```

### **ONGLET 20: 🎮 Gamification & Engagement** (NOUVEAU)
```
SECTION A : Système de Points
├─ Points par checkout réussi
├─ Bonus multiplicateurs
├─ Streak rewards
├─ Daily challenges
├─ Achievement unlocks
└─ Leaderboards

SECTION B : Badges & Achievements
├─ Badges de progression
├─ Trophées rares
├─ Milestones célébration
├─ Social sharing
├─ Collection showcase
└─ Prestige levels

SECTION C : Compétitions
├─ Tournois hebdomadaires
├─ Classements globaux
├─ Team battles
├─ Seasonal events
├─ Prize pools
└─ Hall of fame

SECTION D : Progression System
├─ Niveaux d'expérience (XP)
├─ Skill trees
├─ Unlockables features
├─ Mastery system
├─ Prestige mechanics
└─ Legacy perks

SECTION E : Social Features
├─ Profils publics
├─ Friend system
├─ Guilds/Teams
├─ Chat & forums
├─ Activity feed
└─ Sharing & collaboration

SECTION F : Rewards & Incentives
├─ Virtual currency
├─ Premium features unlock
├─ Exclusive configs
├─ Early access
├─ VIP status
└─ Real prizes integration
```

---

## 📡 INTÉGRATIONS TIERCES AVANCÉES

### E-commerce & Payment
```
├─ Stripe/PayPal for subscriptions
├─ Crypto payments (BTC, ETH)
├─ Invoice generation
├─ Billing management
└─ Revenue tracking
```

### Communication
```
├─ Twilio (SMS/Voice)
├─ SendGrid (Email)
├─ Discord bots
├─ Slack apps
├─ Telegram bots
├─ WhatsApp Business
└─ Microsoft Teams apps
```

### Cloud Services
```
├─ AWS S3 (storage)
├─ Google Cloud Storage
├─ Azure Blob Storage
├─ Cloudflare (CDN/Security)
├─ Vercel (hosting)
└─ Netlify (hosting)
```

### Analytics & Tracking
```
├─ Google Analytics
├─ Mixpanel
├─ Amplitude
├─ Segment
├─ Hotjar
└─ PostHog (open-source)
```

### Authentication Providers
```
├─ Auth0
├─ Okta
├─ Firebase Auth
├─ AWS Cognito
├─ Azure AD
└─ LDAP/Active Directory
```

### Development Tools
```
├─ GitHub/GitLab API
├─ Jira integration
├─ Confluence
├─ Linear
├─ Notion API
└─ Trello
```

---

## 🎯 ROADMAP LONG TERME (2026-2028)

### 2026 Q1-Q2 : Foundation
- [ ] Onglets 1-8 (Core features)
- [ ] API complète
- [ ] Authentification basique
- [ ] Tests & Documentation

### 2026 Q3-Q4 : Advanced Features
- [ ] Onglets 9-13 (Sécurité, Reporting, Personnalisation, Notifications)
- [ ] Workflows visuels
- [ ] Intégrations tierces majeures
- [ ] Performance optimization

### 2027 Q1-Q2 : Intelligence & Scale
- [ ] Onglets 14-16 (IA/ML, Multi-instance, Database)
- [ ] Machine learning models
- [ ] Cloud déploiement
- [ ] Enterprise features

### 2027 Q3-Q4 : DevOps & Quality
- [ ] Onglets 17-18 (Testing, DevOps)
- [ ] CI/CD complet
- [ ] Infrastructure as Code
- [ ] Observability complète

### 2028 Q1-Q2 : Business & Community
- [ ] Onglets 19-20 (BI/ROI, Gamification)
- [ ] Marketplace communautaire
- [ ] Mobile apps (iOS/Android)
- [ ] API publique v2

### 2028 Q3-Q4 : Innovation
- [ ] Web3 integration
- [ ] Blockchain tracking
- [ ] AR/VR dashboards
- [ ] Quantum-ready encryption
