# 📦 Dashboard Addons Mapping & Integration Plan

## Vue d'Ensemble

Le dashboard Camoufox v2 doit s'intégrer avec les **add-ons existants** et créer des **nouveaux add-ons spécifiques au dashboard**.

### Philosophie
- ✅ Si un add-on existe déjà → L'intégrer au dashboard
- ✅ Si fonctionnalité manquante → Créer nouvel add-on pour dashboard
- ✅ Chargement conditionnel → Onglet n'apparaît QUE si add-on actif
- ✅ Architecture modulaire → Dashboard Core + Add-ons optionnels

---

## 🔄 ADD-ONS EXISTANTS → INTÉGRATION DASHBOARD

### Déjà Existants (23 add-ons)

#### 1. **addon-dashboard** (📊 Dashboard Principal)
- **Statut** : CORE
- **Fonction** : Frontend dashboard, routing, navigation
- **Intégration** : Conteneur principal + AddonLoader
- **Modifications** : Ajouter système chargement dynamique add-ons
- **Dashboard Tab** : ✅ Pas d'onglet (c'est le framework)

#### 2. **addon-scheduler** (📅 Planning)
- **Statut** : EXISTANT
- **Fonction** : Programmation checkouts, cron, scheduling
- **Intégration** : Ajouter interface dashboard tab + API endpoints
- **Modifications** : Créer `static/js/tabs/planning.js` + API REST
- **Dashboard Tab** : ✅ 📅 Planning (si actif)

#### 3. **addon-notifications** (📱 Notifications)
- **Statut** : EXISTANT
- **Fonction** : Discord, Slack, Email webhooks, alertes
- **Intégration** : Interface configuration + centre notifications
- **Modifications** : Ajouter tab dashboard, UI configuration channels
- **Dashboard Tab** : ✅ 📱 Notifications (si actif)

#### 4. **addon-queue** (🛒 File d'Attente Checkout)
- **Statut** : EXISTANT
- **Fonction** : File d'attente checkouts, processing
- **Intégration** : Afficher dans onglet Checkout, status temps réel
- **Modifications** : API endpoints pour queue status
- **Dashboard Tab** : ✅ Section dans 🛒 Checkout

#### 5. **addon-monitoring** (📊 Monitoring Avancé)
- **Statut** : EXISTANT
- **Fonction** : Surveillance système, santé
- **Intégration** : Metrics dashboard, health checks
- **Modifications** : Ajouter endpoint `/api/system/health`
- **Dashboard Tab** : ✅ Section dans 📊 Métriques

#### 6. **addon-api** (🔌 API REST)
- **Statut** : EXISTANT
- **Fonction** : Serveur API (port 8765)
- **Intégration** : Est utilisé par le dashboard
- **Modifications** : Ajouter endpoints dashboard spécifiques
- **Dashboard Tab** : ✅ Pas d'onglet (backend)

#### 7. **addon-audit** (🔒 Audit Logs)
- **Statut** : EXISTANT
- **Fonction** : Journal d'audit, tracking changements
- **Intégration** : Afficher dans onglet Sécurité
- **Modifications** : API endpoint pour audit trail
- **Dashboard Tab** : ✅ Section dans futur onglet 🔒 Sécurité

#### 8. **addon-telemetry** (📊 Télémétrie)
- **Statut** : EXISTANT
- **Fonction** : Suivi usage, analytics basique
- **Intégration** : Contribue aux Métriques dashboard
- **Modifications** : Fournir données via API endpoints
- **Dashboard Tab** : ✅ Section dans 📊 Métriques

#### 9. **addon-i18n** (🌍 Internationalisation)
- **Statut** : EXISTANT
- **Fonction** : Multi-langues (FR/EN)
- **Intégration** : Appliqué globalement au dashboard
- **Modifications** : Ajouter translations dashboard (FR/EN)
- **Dashboard Tab** : ✅ Section dans ℹ️ À Propos

#### 10. **addon-sniper** (🎯 Sniper Mode)
- **Statut** : EXISTANT
- **Fonction** : Achat optimisé sur stock limité
- **Intégration** : Configuration dashboard + monitoring
- **Modifications** : Ajouter interface config + stats
- **Dashboard Tab** : ✅ Section dans 🛒 Checkout (si actif)

#### 11. **addon-arbitrage** (💰 Arbitrage)
- **Statut** : EXISTANT
- **Fonction** : Comparaison prix multi-sites
- **Intégration** : Configuration dashboard + results
- **Modifications** : Ajouter interface config + statistiques
- **Dashboard Tab** : ✅ Section dans 🛒 Checkout (si actif)

#### 12. **addon-proxy** (🔀 Proxy Manager)
- **Statut** : EXISTANT
- **Fonction** : Gestion proxy list rotation
- **Intégration** : Configuration dans Configs tab
- **Modifications** : Interface proxy list management
- **Dashboard Tab** : ✅ Section dans ⚙️ Configs (si actif)

#### 13. **addon-captcha** (🤖 CAPTCHA Solver)
- **Statut** : EXISTANT
- **Fonction** : Résolution CAPTCHAs
- **Intégration** : Statistiques dans Métriques
- **Modifications** : Endpoint stats CAPTCHA solving
- **Dashboard Tab** : ✅ Section dans 📊 Métriques (si actif)

#### 14. **addon-mobile** (📱 Mobile Support)
- **Statut** : EXISTANT
- **Fonction** : Support sites mobile
- **Intégration** : Configurations + statistiques
- **Modifications** : Interface gestion configs mobile
- **Dashboard Tab** : ✅ Section dans ⚙️ Configs (si actif)

#### 15. **addon-video** (🎥 Video Recording)
- **Statut** : EXISTANT
- **Fonction** : Enregistrement sessions vidéo
- **Intégration** : Gallery vidéos + config
- **Modifications** : Interface gallery vidéos checkouts
- **Dashboard Tab** : ✅ Section optionnelle 🎥 Videos (si actif)

#### 16. **addon-packaging** (📦 Build/Packaging)
- **Statut** : EXISTANT
- **Fonction** : Packaging PyInstaller
- **Intégration** : Accès via onglet Système
- **Modifications** : Bouton "Build Exe" dans Système
- **Dashboard Tab** : ✅ Section dans 🔧 Système (si actif)

#### 17. **addon-lint** (✅ Linting)
- **Statut** : EXISTANT
- **Fonction** : Validation configs
- **Intégration** : Outils dans onglet Configs
- **Modifications** : API `/api/configs/lint`
- **Dashboard Tab** : ✅ Outil dans ⚙️ Configs

#### 18. **addon-diff** (📊 Diff Tool)
- **Statut** : EXISTANT
- **Fonction** : Comparaison configs
- **Intégration** : Viewer dans onglet Configs
- **Modifications** : API `/api/configs/diff`
- **Dashboard Tab** : ✅ Outil dans ⚙️ Configs

#### 19. **addon-autocomplete** (🔍 Autocomplete)
- **Statut** : EXISTANT
- **Fonction** : Autocomplétion selectors
- **Intégration** : Dans éditeur configs
- **Modifications** : Intégration Monaco Editor
- **Dashboard Tab** : ✅ Fonctionnalité dans ⚙️ Configs

#### 20. **addon-test-selectors** (🧪 Test Selectors)
- **Statut** : EXISTANT
- **Fonction** : Test CSS/XPath selectors
- **Intégration** : Tool dans Configs
- **Modifications** : Interface web test selectors
- **Dashboard Tab** : ✅ Outil dans ⚙️ Configs

#### 21. **addon-cookie-consent** (🍪 Cookie Management)
- **Statut** : EXISTANT
- **Fonction** : Gestion cookies
- **Intégration** : Configuration checkouts
- **Modifications** : Interface config cookies
- **Dashboard Tab** : ✅ Section dans ⚙️ Configs

#### 22. **addon-promo-coupon** (🎟️ Promo/Coupon)
- **Statut** : EXISTANT
- **Fonction** : Gestion codes promo
- **Intégration** : Configuration checkouts
- **Modifications** : Interface gestion coupon codes
- **Dashboard Tab** : ✅ Section dans ⚙️ Configs (si actif)

#### 23. **addon-browser-extension** ❌ (N'existe pas)
- **Status** : N/A
- **Note** : Non-pertinent pour dashboard

---

## 🆕 NOUVEAUX ADD-ONS À CRÉER (DASHBOARD-SPECIFIC)

Fonctionnalités du dashboard non couvertes par add-ons existants :

### Phase 1-2 : ESSENTIELS

#### **addon-json-editor** (📁 JSON Editor)
- **Priorité** : 🔴 CRITICAL
- **Raison** : Éditeur universel fichiers JSON projet
- **Fonctionnalités** :
  - File tree explorer (data/, site_configs/, addons/)
  - Monaco Editor multi-tabs
  - CRUD fichiers (créer, éditer, supprimer)
  - Format/prettify JSON
  - Recherche globale (Ctrl+F)
  - Validation schéma
  - Download/Upload
- **Dépendances** : -
- **Endpoints API** : `/api/json/*`
- **Permissions** : `read_files`, `write_files`

#### **addon-system-tools** (🔧 System Tools)
- **Priorité** : 🔴 CRITICAL
- **Raison** : Wrapper tous scripts système + logs
- **Fonctionnalités** :
  - Interface scripts launcher
  - Logs console temps réel (WebSocket)
  - Process manager (start/stop/kill)
  - Mode Sandbox (tests isolés)
  - Fingerprint tester
  - Site recorder
  - Migration fingerprints
  - Tests runner
- **Dépendances** : -
- **Endpoints API** : `/api/script/*`, `/api/system/*`, `/ws/logs`
- **Permissions** : `run_scripts`, `view_logs`

### Phase 3-4 : FONCTIONNALITÉS AVANCÉES

#### **addon-reporting** (📈 Reporting & Analytics)
- **Priorité** : 🟠 HIGH
- **Raison** : Rapports, exports, dashboards personnalisés
- **Fonctionnalités** :
  - Builder rapports drag & drop
  - Export PDF/Excel/CSV
  - Dashboards personnalisables (GridStack.js)
  - Alertes règles avancées
  - Comparaison périodes
  - Heatmap succès/échecs
- **Dépendances** : addon-notifications
- **Endpoints API** : `/api/metrics/export`, `/api/reports`, `/api/dashboards`
- **Permissions** : `read_metrics`, `export_data`, `create_reports`

#### **addon-security** (🔒 Security & Auth)
- **Priorité** : 🟠 HIGH
- **Raison** : Authentification, permissions, audit
- **Fonctionnalités** :
  - Login/Logout (sessions)
  - Gestion utilisateurs (CRUD)
  - Rôles & permissions (Admin/Operator/Viewer)
  - Journal audit complet
  - API keys management
  - 2FA (TOTP/SMS)
  - Vault sécurisé (cartes)
- **Dépendances** : addon-audit (optionnel)
- **Endpoints API** : `/api/auth/*`, `/api/security/*`
- **Permissions** : `manage_users`, `manage_roles`, `view_audit`

### Phase 5+ : AVANCÉES OPTIONNELLES

#### **addon-themes** (🎨 Customization)
- **Priorité** : 🟡 MEDIUM
- **Raison** : Personnalisation UX
- **Fonctionnalités** :
  - Thèmes prédéfinis + custom
  - Mode clair/sombre
  - Raccourcis clavier
  - Layouts personnalisables
  - Accessibilité (WCAG)
- **Dépendances** : -
- **Endpoints API** : `/api/settings/theme`
- **Permissions** : `modify_theme`

#### **addon-ai-ml** (🤖 AI & Machine Learning)
- **Priorité** : 🟡 MEDIUM
- **Raison** : Prédictions, ML models, chatbot
- **Fonctionnalités** :
  - Prédiction succès checkout
  - Recommandations profils/configs
  - Chatbot assistant IA
  - Vision (analyse screenshots)
  - NLP (generation rapports)
- **Dépendances** : addon-reporting
- **Endpoints API** : `/api/ai/predict`, `/api/ai/chat`, `/api/ai/vision`
- **Permissions** : `use_ai`

#### **addon-orchestration** (🌐 Multi-Instance)
- **Priorité** : 🟡 MEDIUM
- **Raison** : Distribution, load balancing
- **Fonctionnalités** :
  - Dashboard multi-instances
  - Load balancing
  - Failover automatique
  - Sync d'état distribuée
  - Geo-routing
- **Dépendances** : addon-monitoring, addon-api
- **Endpoints API** : `/api/orchestration/*`
- **Permissions** : `manage_instances`

#### **addon-database** (💾 Database & Analytics)
- **Priorité** : 🟡 MEDIUM
- **Raison** : Big data, data warehouse
- **Fonctionnalités** :
  - Migration JSON → PostgreSQL/MongoDB
  - Data warehouse ETL
  - Analytics temps réel (Spark)
  - Requêtes SQL avancées
  - Jupyter notebooks intégrés
- **Dépendances** : -
- **Endpoints API** : `/api/db/query`, `/api/db/analytics`
- **Permissions** : `query_database`, `analytics`

#### **addon-testing** (🔬 Testing & QA)
- **Priorité** : 🟡 LOW
- **Raison** : Test runner, coverage, QA
- **Fonctionnalités** :
  - Test runner (unit/integration/E2E)
  - Coverage reporting
  - Performance testing
  - Mocking & stubbing
  - Continuous testing
- **Dépendances** : addon-system-tools
- **Endpoints API** : `/api/testing/*`
- **Permissions** : `run_tests`

#### **addon-devops** (📦 DevOps & CI/CD)
- **Priorité** : 🟡 LOW
- **Raison** : CI/CD, Docker, Kubernetes
- **Fonctionnalités** :
  - CI/CD pipelines (GitHub Actions, GitLab)
  - Docker image builder
  - Kubernetes deployment
  - Monitoring (Prometheus/Grafana)
  - Secret management (Vault)
- **Dépendances** : addon-testing, addon-monitoring
- **Endpoints API** : `/api/devops/*`
- **Permissions** : `manage_deployments`

#### **addon-business-intel** (💰 Business Intelligence)
- **Priorité** : 🟡 LOW
- **Raison** : ROI, KPIs, finance
- **Fonctionnalités** :
  - Analyse financière (coût/ROI)
  - Business metrics (CLV, churn)
  - Forecasting & scenarios
  - Executive dashboards
  - Compliance tracking (GDPR)
- **Dépendances** : addon-reporting
- **Endpoints API** : `/api/business/*`
- **Permissions** : `view_analytics`

#### **addon-gamification** (🎮 Gamification)
- **Priorité** : 🟡 LOW
- **Raison** : Engagement, motivation
- **Fonctionnalités** :
  - Points & badges system
  - Achievements & trophies
  - Leaderboards
  - Skill trees
  - Rewards system
- **Dépendances** : addon-security
- **Endpoints API** : `/api/gamification/*`
- **Permissions** : `view_gamification`

---

## 📊 SUMMARY TABLE

### Add-ons Existants (23)
| Add-on | Dashboard Tab | Modifications Requises |
|--------|---------------|------------------------|
| addon-dashboard | - (Core) | Ajouter AddonLoader |
| addon-scheduler | 📅 Planning | Créer tab UI + API |
| addon-notifications | 📱 Notifications | Ajouter tab config |
| addon-queue | 🛒 Checkout | Ajouter section + API |
| addon-monitoring | 📊 Métriques | Endpoint health |
| addon-api | - (Backend) | Ajouter endpoints |
| addon-audit | 🔒 Sécurité | Endpoint audit trail |
| addon-telemetry | 📊 Métriques | Endpoint data |
| addon-i18n | ℹ️ À Propos | Translations FR/EN |
| addon-sniper | 🛒 Checkout | Section config (si actif) |
| addon-arbitrage | 🛒 Checkout | Section config (si actif) |
| addon-proxy | ⚙️ Configs | Section config (si actif) |
| addon-captcha | 📊 Métriques | Section stats (si actif) |
| addon-mobile | ⚙️ Configs | Section config (si actif) |
| addon-video | 🎥 Videos | Onglet optionnel |
| addon-packaging | 🔧 Système | Bouton build (si actif) |
| addon-lint | ⚙️ Configs | Outil lint |
| addon-diff | ⚙️ Configs | Outil diff |
| addon-autocomplete | ⚙️ Configs | Intégration éditeur |
| addon-test-selectors | ⚙️ Configs | Outil test |
| addon-cookie-consent | ⚙️ Configs | Section config |
| addon-promo-coupon | ⚙️ Configs | Section config (si actif) |

### Nouveaux Add-ons Dashboard (9)
| Add-on | Type | Priorité | Phase |
|--------|------|----------|-------|
| addon-json-editor | 🆕 | 🔴 Critical | 1-2 |
| addon-system-tools | 🆕 | 🔴 Critical | 1-2 |
| addon-reporting | 🆕 | 🟠 High | 3-4 |
| addon-security | 🆕 | 🟠 High | 3-4 |
| addon-themes | 🆕 | 🟡 Medium | 5 |
| addon-ai-ml | 🆕 | 🟡 Medium | 5 |
| addon-orchestration | 🆕 | 🟡 Medium | 5 |
| addon-database | 🆕 | 🟡 Medium | 5 |
| addon-testing | 🆕 | 🟡 Low | 6 |
| addon-devops | 🆕 | 🟡 Low | 6 |
| addon-business-intel | 🆕 | 🟡 Low | 6 |
| addon-gamification | 🆕 | 🟡 Low | 6 |

---

## 🎯 STRATÉGIE D'IMPLÉMENTATION

### Étape 1 : Intégrer Add-ons Existants (Semaine 1)
- Ajouter `manifest.json` `dashboard_integration` à chaque add-on
- Créer interfaces dashboard pour chaque fonctionnalité
- Mettre en place AddonLoader
- API endpoints pour data integration

### Étape 2 : Créer Add-ons Dashboard Critiques (Semaine 2-3)
1. **addon-json-editor** : Éditeur JSON universel
2. **addon-system-tools** : Scripts & logs

### Étape 3 : Ajouter Fonctionnalités Avancées (Semaine 4-6)
1. **addon-reporting** : Rapports & exports
2. **addon-security** : Auth & permissions

### Étape 4+ : Fonctionnalités Optionnelles
- Créer 8 add-ons optionnels selon priorités

---

## ✅ CHECKLIST D'INTÉGRATION

- [ ] Vérifier chaque add-on existant a `dashboard_integration` dans manifest
- [ ] Créer API endpoints pour chaque add-on (data exposure)
- [ ] Implémenter AddonLoader JavaScript complet
- [ ] Créer addon-json-editor
- [ ] Créer addon-system-tools
- [ ] Tester chargement dynamique add-ons
- [ ] Valider affichage conditionnel onglets/sections
- [ ] Tester dépendances entre add-ons
- [ ] Documentation intégration add-ons
