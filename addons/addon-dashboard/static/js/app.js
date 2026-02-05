/* ========================================
   CAMOUFOX DASHBOARD v2 - ENHANCED APP
   Phase 2 : Graphiques + Interactions avancées
   ======================================== */

class DashboardApp {
    constructor() {
        this.currentTab = 'analytics';
        this.theme = this.loadTheme();
        this.data = {
            metrics: null,
            profiles: [],
            configs: [],
            urls: [],
            addons: [],
            system: null
        };
        this.charts = new Map(); // Store chart instances
        this.chartsManager = null; // Charts manager instance
        this.jsonEditor = null; // JSON Editor instance
        this.logViewer = null; // Log Viewer instance
        this.profilesTab = null; // Profiles tab instance
        this.scriptsTab = null; // Scripts tab instance
        this.init();
    }

    async init() {
        // Initialiser le thème
        this.setTheme(this.theme);
        
        // Initialiser i18n
        this.initI18n();
        
        // Event listeners
        this.setupEventListeners();
        
        // Router
        this.setupRouter();
        
        // Charger toutes les données en une seule fois (OPTIMISÉ)
        await this.loadAllData();
        
        // Uptime counter
        this.startUptimeCounter();
        
        // Keyboard shortcuts
        this.setupKeyboardShortcuts();
        
        console.log('🚀 Dashboard v2 initialized successfully');
    }

    /**
     * Charger toutes les données en une seule requête groupée
     * OPTIMISATION: 1 requête au lieu de 7
     */
    async loadAllData() {
        try {
            // Charger toutes les données en parallèle
            const [metrics, profiles, configs, urls, addons, system] = await Promise.all([
                fetch('/api/metrics').then(r => r.json()).catch(() => ({runs: [], success_count: 0, failure_count: 0})),
                fetch('/api/profiles').then(r => r.json()).catch(() => ({profiles: []})),
                fetch('/api/configs').then(r => r.json()).catch(() => ({configs: []})),
                fetch('/api/urls').then(r => r.json()).catch(() => ({urls: []})),
                fetch('/api/addons').then(r => r.json()).catch(() => ({addons: {}})),
                fetch('/api/system/info').then(r => r.json()).catch(() => ({}))
            ]);

            this.data.metrics = metrics;
            this.data.profiles = profiles.profiles || [];
            this.data.configs = configs.configs || [];
            this.data.urls = urls.urls || [];
            this.data.addons = addons.addons || {};
            this.data.system = system;

            // Masquer les onglets des addons désactivés
            this.updateTabsVisibility();

            // Mettre à jour l'onglet actif avec les données
            this.updateCurrentTab();
            
            console.log('📊 All data loaded');
        } catch (error) {
            console.error('❌ Error loading data:', error);
            this.showError('Erreur lors du chargement des données');
        }
    }

    /**
     * Masquer/afficher les onglets en fonction des addons activés
     */
    updateTabsVisibility() {
        // Mapping: nom d'onglet -> addon requis
        const tabAddonMapping = {
            'sandbox': 'addon-sandbox',
            'logs': 'addon-log-viewer',
        };

        // Vérifier si un addon est activé
        const isAddonEnabled = (addonName) => {
            const addon = this.data.addons[addonName];
            return addon && addon.enabled === true;
        };

        // Pour chaque onglet conditionnel
        for (const [tabName, addonName] of Object.entries(tabAddonMapping)) {
            const isEnabled = isAddonEnabled(addonName);
            
            // Masquer/afficher le nav-tab
            const navTab = document.querySelector(`[data-tab="${tabName}"]`);
            if (navTab) {
                navTab.style.display = isEnabled ? '' : 'none';
            }
            
            // Masquer/afficher le tab-content
            const tabContent = document.getElementById(`tab-${tabName}`);
            if (tabContent) {
                tabContent.style.display = isEnabled ? '' : 'none';
                if (!isEnabled) {
                    tabContent.classList.remove('active');
                }
            }
        }

        // Si l'onglet actuel est masqué, rediriger vers Analytics
        const currentNavTab = document.querySelector(`[data-tab="${this.currentTab}"]`);
        if (currentNavTab && currentNavTab.style.display === 'none') {
            this.switchTab('analytics');
        }

        console.log('📑 Tabs visibility updated based on enabled addons');
    }

    /**
     * Mettre à jour l'onglet actuel avec les données chargées
     */
    updateCurrentTab() {
        switch(this.currentTab) {
            case 'analytics':
                this.renderAnalytics();
                break;
            case 'profiles':
                this.renderProfiles();
                break;
            case 'checkout':
                this.renderCheckout();
                break;
            case 'sites':
                this.renderSites();
                break;
            case 'settings':
                this.renderSettings();
                break;
            case 'system':
                this.renderSystem();
                break;
            case 'advanced':
                this.renderAdvanced();
                break;
            case 'logs':
                this.renderLogs();
                break;
            case 'addons':
                this.renderAddons();
                break;
            case 'sandbox':
                this.renderSandbox();
                break;
        }
    }

    /**
     * Configuration des event listeners
     */
    setupEventListeners() {
        // Toggle thème
        const themeToggle = document.getElementById('theme-toggle');
        if (themeToggle) {
            themeToggle.addEventListener('click', () => this.toggleTheme());
        }

        // Navigation tabs
        document.querySelectorAll('.nav-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                e.preventDefault();
                const tabName = tab.getAttribute('data-tab');
                this.switchTab(tabName);
            });
        });

        // Hash change pour navigation
        window.addEventListener('hashchange', () => this.handleHashChange());
    }

    /**
     * Keyboard shortcuts
     */
    setupKeyboardShortcuts() {
        document.addEventListener('keydown', (e) => {
            // Ctrl+T = Toggle thème
            if ((e.ctrlKey || e.metaKey) && e.key === 't') {
                e.preventDefault();
                this.toggleTheme();
            }
            // Ctrl+R = Rafraîchir données
            if ((e.ctrlKey || e.metaKey) && e.key === 'r') {
                e.preventDefault();
                this.loadAllData();
                this.showSuccess('✓ Données rafraîchies');
            }
            // 1-8 = Navigation rapide
            const num = parseInt(e.key);
            if (num >= 1 && num <= 9 && !e.ctrlKey && !e.metaKey) {
                const tabs = ['analytics', 'profiles', 'checkout', 'sites', 'settings', 'system', 'advanced', 'addons', 'about'];
                if (tabs[num - 1]) this.switchTab(tabs[num - 1]);
            }
        });
    }

    /**
     * Configuration du router hash-based
     */
    setupRouter() {
        const hash = window.location.hash.substring(1) || 'analytics';
        this.switchTab(hash);
    }

    /**
     * Gérer les changements de hash
     */
    handleHashChange() {
        const hash = window.location.hash.substring(1) || 'analytics';
        this.switchTab(hash);
    }

    /**
     * Changer d'onglet
     */
    switchTab(tabName) {
        const validTabs = ['analytics', 'profiles', 'checkout', 'sites', 'settings', 'system', 'advanced', 'addons', 'logs', 'sandbox', 'about'];
        if (!validTabs.includes(tabName)) {
            tabName = 'analytics';
        }

        // Masquer tous les tabs
        document.querySelectorAll('.tab-content').forEach(tab => {
            tab.classList.remove('active');
        });

        // Masquer tous les nav tabs
        document.querySelectorAll('.nav-tab').forEach(tab => {
            tab.classList.remove('active');
        });

        // Afficher le tab sélectionné
        const selectedTab = document.getElementById(`tab-${tabName}`);
        if (selectedTab) {
            selectedTab.classList.add('active');
        }

        // Marquer le nav tab comme actif
        const navTab = document.querySelector(`[data-tab="${tabName}"]`);
        if (navTab) {
            navTab.classList.add('active');
        }

        // Mettre à jour le hash
        if (window.location.hash.substring(1) !== tabName) {
            window.location.hash = tabName;
        }

        this.currentTab = tabName;
        this.updateCurrentTab();
        console.log(`📑 Switched to tab: ${tabName}`);
    }

    /**
     * RENDU: Onglet Analytics avec graphiques
     */
    renderAnalytics() {
        const container = document.querySelector('#tab-analytics .tab-body');
        if (!container || !this.data.metrics) return;

        const metrics = this.data.metrics;
        const runs = metrics.runs || [];
        
        // Calculer statistiques
        const successCount = metrics.success_count || 0;
        const failureCount = metrics.failure_count || 0;
        const runningCount = metrics.running_count || 0;
        const totalRuns = runs.length;
        const successRate = totalRuns > 0 ? Math.round((successCount / totalRuns) * 100) : 0;

        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Succès</div>
                    <span class="card-badge badge-success">+${successCount}</span>
                </div>
                <div class="card-body">
                    <div class="card-value">${successCount}</div>
                    <div class="card-label">Checkouts réussis</div>
                    <div class="progress mt-2">
                        <div class="progress-bar" style="width: ${successRate}%"></div>
                    </div>
                </div>
            </div>
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Échecs</div>
                    <span class="card-badge badge-danger">-${failureCount}</span>
                </div>
                <div class="card-body">
                    <div class="card-value">${failureCount}</div>
                    <div class="card-label">Checkouts échoués</div>
                    <div class="progress mt-2">
                        <div class="progress-bar" style="width: ${failureCount > 0 ? Math.min(100, failureCount * 10) : 0}%; background: linear-gradient(90deg, #ef4444, #dc2626);"></div>
                    </div>
                </div>
            </div>
            <div class="card">
                <div class="card-header">
                    <div class="card-title">En cours</div>
                    <span class="card-badge badge-warning">⏳</span>
                </div>
                <div class="card-body">
                    <div class="card-value">${runningCount}</div>
                    <div class="card-label">Checkouts actifs</div>
                </div>
            </div>
            <div class="card">
                <div class="card-header">
                    <div class="card-title">Taux Réussite</div>
                    <span class="card-badge badge-success">${successRate}%</span>
                </div>
                <div class="card-body">
                    <div class="card-value">${successRate}%</div>
                    <div class="card-label">Succès/Total</div>
                </div>
            </div>
            
            <div class="card" style="grid-column: 1 / 3;">
                <div class="card-header">
                    <div class="card-title">📈 Tendance Taux de Réussite</div>
                </div>
                <div class="card-body" style="height: 250px;">
                    <canvas id="chart-trend"></canvas>
                </div>
            </div>
            
            <div class="card" style="grid-column: 3 / 5;">
                <div class="card-header">
                    <div class="card-title">🥧 Répartition Statuts</div>
                </div>
                <div class="card-body" style="height: 250px;">
                    <canvas id="chart-status"></canvas>
                </div>
            </div>
            
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">Derniers Runs (${totalRuns} total)</div>
                    <button class="btn btn-secondary btn-small" onclick="window.dashboardApp.loadAllData()">
                        🔄 Rafraîchir
                    </button>
                </div>
                <div class="card-body">
                    ${this.renderRunsTable(runs)}
                </div>
            </div>
        `;
        
        // Initialiser ChartsManager et créer les graphiques
        setTimeout(() => {
            if (!this.chartsManager) {
                this.chartsManager = new ChartsManager();
            }
            
            if (runs.length > 0) {
                this.chartsManager.createTrendChart('chart-trend', runs);
                this.chartsManager.createStatusChart('chart-status', {
                    success_count: successCount,
                    failure_count: failureCount,
                    running_count: runningCount,
                    pending_count: totalRuns - successCount - failureCount - runningCount
                });
            }
        }, 100);
    }

    renderRunsTable(runs) {
        if (!runs.length) {
            return '<p class="text-muted">Aucun run enregistré</p>';
        }

        const recentRuns = runs.slice(-15).reverse();
        return `
            <div class="table-responsive">
                <table>
                    <thead>
                        <tr>
                            <th>Profil</th>
                            <th>URL</th>
                            <th>Début</th>
                            <th>Statut</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${recentRuns.map(run => `
                            <tr>
                                <td>${run.profile || '-'}</td>
                                <td><code style="font-size: 0.85rem;">${this.truncate(run.urls?.[0] || '-', 35)}</code></td>
                                <td>${this.formatDate(run.started_at)}</td>
                                <td>${this.renderStatus(run.status)}</td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    }

    /**
     * RENDU: Onglet Profils
     */
    renderProfiles() {
        // Initialiser ProfilesTab si nécessaire
        if (!this.profilesTab) {
            this.profilesTab = new ProfilesTab(this);
            window.profilesTab = this.profilesTab; // Rendre global pour les onclick
        }
        this.profilesTab.render();
    }

    /**
     * RENDU: Onglet Checkout
     */
    renderCheckout() {
        const container = document.querySelector('#tab-checkout .tab-body');
        if (!container) return;

        container.innerHTML = `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">Lancer un Checkout</div>
                </div>
                <div class="card-body">
                    <form id="checkout-form" onsubmit="window.dashboardApp.startCheckout(event)">
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 1rem;">
                            <div class="form-group">
                                <label>Profil</label>
                                <select id="checkout-profile" required>
                                    <option value="">-- Sélectionner --</option>
                                    ${this.data.profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Configuration</label>
                                <select id="checkout-config" required>
                                    <option value="">-- Sélectionner --</option>
                                    ${this.data.configs.map(c => `<option value="${c.name}">${c.name}</option>`).join('')}
                                </select>
                            </div>
                        </div>
                        <div class="form-group">
                            <label>URL du site</label>
                            <select id="checkout-url" required>
                                <option value="">-- Sélectionner --</option>
                                ${this.data.urls.map(u => `<option value="${u}">${this.truncate(u, 60)}</option>`).join('')}
                            </select>
                        </div>
                        <div class="form-group">
                            <label>
                                <input type="checkbox" id="checkout-schedule">
                                Programmer le lancement
                            </label>
                            <input type="datetime-local" id="checkout-schedule-time" style="display: none;">
                        </div>
                        <div class="btn-group">
                            <button type="submit" class="btn btn-success">
                                ▶ Démarrer Checkout
                            </button>
                            <button type="button" class="btn btn-secondary" onclick="window.dashboardApp.loadAllData()">
                                🔄 Rafraîchir
                            </button>
                        </div>
                    </form>
                </div>
            </div>
        `;

        // Toggle schedule input
        const scheduleCheckbox = document.getElementById('checkout-schedule');
        const scheduleTime = document.getElementById('checkout-schedule-time');
        if (scheduleCheckbox && scheduleTime) {
            scheduleCheckbox.addEventListener('change', () => {
                scheduleTime.style.display = scheduleCheckbox.checked ? 'block' : 'none';
            });
        }
    }

    async startCheckout(event) {
        event.preventDefault();
        
        const profile = document.getElementById('checkout-profile').value;
        const url = document.getElementById('checkout-url').value;
        const config = document.getElementById('checkout-config').value;

        if (!profile || !url || !config) {
            this.showError('Tous les champs sont requis');
            return;
        }

        try {
            const response = await fetch('/api/checkout/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ profile, url, config })
            });
            
            const result = await response.json();
            
            if (result.error) {
                this.showError(result.error);
            } else {
                this.showSuccess(`✓ Checkout démarré: ${result.checkout_id}`);
                document.getElementById('checkout-form').reset();
                setTimeout(() => this.loadAllData(), 1000);
            }
        } catch (error) {
            this.showError('Erreur lors du démarrage du checkout');
        }
    }

    /**
     * RENDU: Onglet Sites - Gestion des configurations de sites
     */
    renderSites() {
        const container = document.querySelector('#tab-sites .tab-body');
        if (!container) return;

        // Initialiser l'état des filtres si nécessaire
        if (!this.configViewState) {
            this.configViewState = {
                filter: 'all', // all, template, production
                search: '',
                viewMode: 'grid', // grid, list
                selectedConfig: null
            };
        }

        const state = this.configViewState;
        const configs = this.data.configs || [];

        // Compter les configs par catégorie
        const templateCount = configs.filter(c => c.name.startsWith('_')).length;
        const productionCount = configs.length - templateCount;

        const t = (key) => i18n?.t(key) || key;
        
        container.innerHTML = `
            <!-- Toolbar -->
            <div class="config-toolbar">
                <div class="toolbar-left">
                    <!-- Filtre type -->
                    <select id="config-filter" class="toolbar-select" onchange="window.dashboardApp.filterConfigs(this.value)">
                        <option value="all" ${state.filter === 'all' ? 'selected' : ''}>📦 ${t('config.all')} (${configs.length})</option>
                        <option value="production" ${state.filter === 'production' ? 'selected' : ''}>🟢 ${t('config.production')} (${productionCount})</option>
                        <option value="template" ${state.filter === 'template' ? 'selected' : ''}>📋 ${t('config.templates')} (${templateCount})</option>
                    </select>

                    <!-- Recherche -->
                    <div class="search-box">
                        <input type="text" id="config-search" placeholder="🔍 ${t('config.search')}" 
                               value="${state.search}"
                               onkeyup="window.dashboardApp.searchConfigs(this.value)">
                    </div>
                </div>

                <div class="toolbar-right">
                    <!-- Actions globales -->
                    <button class="btn btn-primary btn-small" onclick="window.dashboardApp.createNewConfig()">
                        ➕ ${t('config.new')}
                    </button>
                    
                    <!-- Vue toggle -->
                    <div class="view-toggle">
                        <button class="btn-icon ${state.viewMode === 'grid' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setConfigsView('grid')" title="${t('config.grid_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="1" width="6" height="6" rx="1"/>
                                <rect x="9" y="1" width="6" height="6" rx="1"/>
                                <rect x="1" y="9" width="6" height="6" rx="1"/>
                                <rect x="9" y="9" width="6" height="6" rx="1"/>
                            </svg>
                        </button>
                        <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setConfigsView('list')" title="${t('config.list_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="2" width="14" height="3" rx="1"/>
                                <rect x="1" y="7" width="14" height="3" rx="1"/>
                                <rect x="1" y="12" width="14" height="3" rx="1"/>
                            </svg>
                        </button>
                    </div>
                </div>
            </div>

            <!-- Container des configs -->
            <div id="configs-container" class="configs-container ${state.viewMode}-view">
                ${this.renderConfigsContent(configs, state)}
            </div>

            <!-- Modal d'édition -->
            <div id="config-editor-modal" class="modal" style="display: none;">
                <div class="modal-backdrop" onclick="window.dashboardApp.closeConfigEditor()"></div>
                <div class="modal-content modal-large">
                    <div class="modal-header">
                        <h3 id="config-editor-title">${t('config.edit_title')}</h3>
                        <button class="btn-icon" onclick="window.dashboardApp.closeConfigEditor()">✕</button>
                    </div>
                    <div class="modal-body">
                        <div id="config-editor-container" style="height: 500px; border: 1px solid var(--border-color); border-radius: 8px;"></div>
                        <div id="config-validation-status" style="margin-top: 1rem; padding: 0.75rem; border-radius: 6px;"></div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.dashboardApp.formatConfigEditor()">✨ ${t('config.format')}</button>
                        <button class="btn btn-secondary" onclick="window.dashboardApp.validateConfigEditor()">✓ ${t('config.validate')}</button>
                        <button class="btn btn-primary" onclick="window.dashboardApp.saveConfigFromEditor()">💾 ${t('config.save')}</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Rendu du contenu des configs (cartes ou liste)
     */
    renderConfigsContent(configs, state) {
        let filtered = configs.slice();

        // Filtre par type
        if (state.filter === 'template') {
            filtered = filtered.filter(c => c.name.startsWith('_'));
        } else if (state.filter === 'production') {
            filtered = filtered.filter(c => !c.name.startsWith('_'));
        }

        // Filtre par recherche
        if (state.search) {
            const searchLower = state.search.toLowerCase();
            filtered = filtered.filter(c => 
                c.name.toLowerCase().includes(searchLower) ||
                (c.domains && c.domains.some(d => d.toLowerCase().includes(searchLower)))
            );
        }

        // Trier par nom
        filtered.sort((a, b) => a.name.localeCompare(b.name));

        if (filtered.length === 0) {
            const t = (key) => i18n?.t(key) || key;
            return `
                <div class="empty-state" style="grid-column: 1 / -1;">
                    <div class="empty-icon">📦</div>
                    <h3>${t('config.empty')}</h3>
                    <p>${t('config.empty_hint')}</p>
                </div>
            `;
        }

        return filtered.map(config => this.renderConfigCard(config, state.viewMode)).join('');
    }

    /**
     * Rendu d'une carte config
     */
    renderConfigCard(config, viewMode) {
        const t = (key) => i18n?.t(key) || key;
        const isTemplate = config.name.startsWith('_');
        const displayName = config.name.replace('.json', '');
        const domains = config.domains || [];
        const phases = config.phases_count || 0;
        const sizeKB = config.size ? (config.size / 1024).toFixed(1) : '?';
        const modified = config.modified ? this.formatDate(config.modified) : 'N/A';

        if (viewMode === 'list') {
            return `
                <div class="config-list-item" data-config="${config.name}">
                    <div class="config-list-icon ${isTemplate ? 'template' : 'production'}">
                        ${isTemplate ? '📋' : '🔧'}
                    </div>
                    <div class="config-list-name">${displayName}</div>
                    <div class="config-list-domains">${domains.slice(0, 2).join(', ') || t('config.no_domain')}${domains.length > 2 ? ' (+' + (domains.length - 2) + ')' : ''}</div>
                    <div class="config-list-phases">${phases} ${t('config.phases')}</div>
                    <div class="config-list-size">${sizeKB} KB</div>
                    <div class="config-list-actions">
                        <button class="btn btn-small btn-primary" onclick="window.dashboardApp.editConfig('${config.name}')">✏️</button>
                        <button class="btn btn-small btn-secondary" onclick="window.dashboardApp.duplicateConfig('${config.name}')">📋</button>
                        <button class="btn btn-small btn-danger" onclick="window.dashboardApp.deleteConfig('${config.name}')">🗑️</button>
                    </div>
                </div>
            `;
        }

        // Vue grille par défaut
        return `
            <div class="config-card ${isTemplate ? 'template' : 'production'}" data-config="${config.name}">
                <div class="card-header">
                    <div class="card-title-row">
                        <span class="config-icon">${isTemplate ? '📋' : '🔧'}</span>
                        <span class="card-title">${displayName}</span>
                    </div>
                    <span class="card-badge ${isTemplate ? 'badge-info' : 'badge-success'}">
                        ${isTemplate ? 'Template' : t('config.production')}
                    </span>
                </div>
                <div class="card-body">
                    <div class="config-domains">
                        ${domains.length > 0 
                            ? domains.slice(0, 3).map(d => `<span class="domain-tag">${d}</span>`).join('') + 
                              (domains.length > 3 ? `<span class="domain-more">+${domains.length - 3}</span>` : '')
                            : `<span class="no-domains">${t('config.no_domain')}</span>`
                        }
                    </div>
                    <div class="config-stats">
                        <div class="stat">
                            <span class="stat-value">${phases}</span>
                            <span class="stat-label">${t('config.phases')}</span>
                        </div>
                        <div class="stat">
                            <span class="stat-value">${sizeKB}</span>
                            <span class="stat-label">KB</span>
                        </div>
                    </div>
                    <div class="config-modified">${t('config.modified')}: ${modified}</div>
                </div>
                <div class="card-footer">
                    <button class="btn btn-primary btn-small" onclick="window.dashboardApp.editConfig('${config.name}')">
                        ✏️ ${t('config.edit')}
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="window.dashboardApp.duplicateConfig('${config.name}')">
                        📋 ${t('config.duplicate')}
                    </button>
                    <button class="btn btn-danger btn-small" onclick="window.dashboardApp.deleteConfig('${config.name}')">
                        🗑️
                    </button>
                </div>
            </div>
        `;
    }

    formatDate(timestamp) {
        if (!timestamp) return 'N/A';
        let date;
        // Support both ISO strings and Unix timestamps
        if (typeof timestamp === 'string') {
            date = new Date(timestamp);
        } else {
            date = new Date(timestamp * 1000);
        }
        if (isNaN(date.getTime())) return 'N/A';
        const lang = i18n?.currentLanguage || 'fr';
        return date.toLocaleDateString(lang === 'fr' ? 'fr-FR' : 'en-US', { day: '2-digit', month: 'short', year: 'numeric' });
    }

    // Filtres et recherche configs
    filterConfigs(filter) {
        this.configViewState.filter = filter;
        this.renderSites();
    }

    searchConfigs(query) {
        this.configViewState.search = query;
        clearTimeout(this._configSearchTimeout);
        this._configSearchTimeout = setTimeout(() => {
            const container = document.getElementById('configs-container');
            if (container) {
                container.innerHTML = this.renderConfigsContent(this.data.configs || [], this.configViewState);
            }
        }, 200);
    }

    setConfigsView(mode) {
        this.configViewState.viewMode = mode;
        this.renderSites();
    }

    // Actions sur configs
    async editConfig(name) {
        this.configViewState.selectedConfig = name;
        
        // Charger le contenu
        try {
            const response = await fetch(`/api/config/${encodeURIComponent(name)}`);
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }

            // Ouvrir la modal
            const modal = document.getElementById('config-editor-modal');
            const title = document.getElementById('config-editor-title');
            const container = document.getElementById('config-editor-container');
            
            title.textContent = `Éditer: ${name}`;
            modal.style.display = 'flex';

            // Initialiser Monaco si disponible
            if (window.monaco && !this.configMonacoEditor) {
                this.configMonacoEditor = monaco.editor.create(container, {
                    value: JSON.stringify(data.content, null, 2),
                    language: 'json',
                    theme: document.documentElement.getAttribute('data-theme') === 'dark' ? 'vs-dark' : 'vs',
                    automaticLayout: true,
                    minimap: { enabled: true },
                    formatOnPaste: true,
                    tabSize: 2
                });
            } else if (this.configMonacoEditor) {
                this.configMonacoEditor.setValue(JSON.stringify(data.content, null, 2));
            } else {
                // Fallback textarea si Monaco pas dispo
                container.innerHTML = `<textarea id="config-fallback-editor" style="width: 100%; height: 100%; font-family: monospace;">${JSON.stringify(data.content, null, 2)}</textarea>`;
            }

            // Reset validation status
            document.getElementById('config-validation-status').innerHTML = '';
            
        } catch (error) {
            this.showError('Erreur lors du chargement');
        }
    }

    closeConfigEditor() {
        document.getElementById('config-editor-modal').style.display = 'none';
    }

    formatConfigEditor() {
        try {
            const content = this.getConfigEditorContent();
            const parsed = JSON.parse(content);
            const formatted = JSON.stringify(parsed, null, 2);
            this.setConfigEditorContent(formatted);
            this.showSuccess('✨ JSON formaté');
        } catch (e) {
            this.showError('JSON invalide: ' + e.message);
        }
    }

    validateConfigEditor() {
        const statusDiv = document.getElementById('config-validation-status');
        try {
            const content = this.getConfigEditorContent();
            const parsed = JSON.parse(content);
            
            // Vérifications de base
            const warnings = [];
            const errors = [];

            // Vérifier structure
            if (!parsed.site_name) warnings.push('site_name manquant');
            if (!parsed.phases || !Array.isArray(parsed.phases)) errors.push('phases manquant ou invalide');
            if (!parsed.domains || !Array.isArray(parsed.domains)) warnings.push('domains manquant');

            if (errors.length > 0) {
                statusDiv.className = 'validation-error';
                statusDiv.innerHTML = `❌ Erreurs: ${errors.join(', ')}`;
            } else if (warnings.length > 0) {
                statusDiv.className = 'validation-warning';
                statusDiv.innerHTML = `⚠️ Avertissements: ${warnings.join(', ')}`;
            } else {
                statusDiv.className = 'validation-success';
                statusDiv.innerHTML = `✅ Configuration valide (${parsed.phases?.length || 0} phases, ${parsed.domains?.length || 0} domaines)`;
            }
        } catch (e) {
            statusDiv.className = 'validation-error';
            statusDiv.innerHTML = `❌ JSON invalide: ${e.message}`;
        }
    }

    async saveConfigFromEditor() {
        const name = this.configViewState.selectedConfig;
        if (!name) return;

        try {
            const content = this.getConfigEditorContent();
            const parsed = JSON.parse(content);

            const response = await fetch(`/api/config/${encodeURIComponent(name)}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ content: parsed })
            });

            const result = await response.json();
            
            if (result.error) {
                this.showError(result.error);
            } else {
                this.showSuccess('✅ Configuration sauvegardée');
                this.closeConfigEditor();
                await this.loadAllData();
            }
        } catch (error) {
            this.showError('JSON invalide ou erreur de sauvegarde');
        }
    }

    getConfigEditorContent() {
        if (this.configMonacoEditor) {
            return this.configMonacoEditor.getValue();
        }
        const fallback = document.getElementById('config-fallback-editor');
        return fallback ? fallback.value : '';
    }

    setConfigEditorContent(content) {
        if (this.configMonacoEditor) {
            this.configMonacoEditor.setValue(content);
        } else {
            const fallback = document.getElementById('config-fallback-editor');
            if (fallback) fallback.value = content;
        }
    }

    async createNewConfig() {
        const name = prompt('Nom de la nouvelle configuration (sans .json):');
        if (!name) return;

        const filename = name.endsWith('.json') ? name : name + '.json';

        try {
            const response = await fetch('/api/config/create', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    name: filename,
                    content: {
                        site_name: name.replace('.json', ''),
                        domains: [],
                        phases: [],
                        created: new Date().toISOString()
                    }
                })
            });

            const result = await response.json();
            
            if (result.error) {
                this.showError(result.error);
            } else {
                this.showSuccess('✅ Configuration créée');
                await this.loadAllData();
                this.editConfig(filename);
            }
        } catch (error) {
            this.showError('Erreur lors de la création');
        }
    }

    async duplicateConfig(name) {
        const newName = prompt(`Nouveau nom pour la copie de ${name}:`, name.replace('.json', '_copy.json'));
        if (!newName) return;

        const filename = newName.endsWith('.json') ? newName : newName + '.json';

        try {
            const response = await fetch('/api/config/duplicate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ source: name, target: filename })
            });

            const result = await response.json();
            
            if (result.error) {
                this.showError(result.error);
            } else {
                this.showSuccess('✅ Configuration dupliquée');
                await this.loadAllData();
            }
        } catch (error) {
            this.showError('Erreur lors de la duplication');
        }
    }

    async deleteConfig(name) {
        if (!confirm(`Supprimer la configuration "${name}" ?\n\nUne sauvegarde sera créée.`)) return;

        try {
            const response = await fetch(`/api/config/${encodeURIComponent(name)}`, {
                method: 'DELETE',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ create_backup: true })
            });

            const result = await response.json();
            
            if (result.error) {
                this.showError(result.error);
            } else {
                this.showSuccess('✅ Configuration supprimée (backup créé)');
                await this.loadAllData();
            }
        } catch (error) {
            this.showError('Erreur lors de la suppression');
        }
    }

    // Legacy methods for backwards compatibility
    async loadConfig() {
        const name = document.getElementById('config-select')?.value;
        if (!name) return;
        this.editConfig(name);
    }

    async saveConfig() {
        await this.saveConfigFromEditor();
    }

    async validateConfig() {
        this.validateConfigEditor();
    }

    /**
     * RENDU: Onglet Settings - Paramètres du dashboard
     */
    async renderSettings() {
        const container = document.querySelector('#tab-settings .tab-body');
        if (!container) return;

        const t = (key) => i18n?.t(key) || key;
        const currentTheme = this.theme || 'dark';
        const currentLang = i18n?.currentLanguage || 'fr';

        // Charger les thèmes disponibles
        let themes = [];
        try {
            const response = await fetch('/api/themes/list');
            const data = await response.json();
            themes = data.themes || [];
        } catch (e) {
            themes = [
                { id: 'light', name: 'Light Mode' },
                { id: 'dark', name: 'Dark Mode' }
            ];
        }

        // Charger les préférences
        let prefs = {};
        try {
            const response = await fetch('/api/themes/preferences');
            prefs = await response.json();
        } catch (e) {
            prefs = { theme: currentTheme, language: currentLang };
        }

        container.innerHTML = `
            <div class="settings-grid">
                <!-- Apparence -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎨 ${t('settings.appearance')}</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label>${t('settings.theme')}</label>
                            <select id="settings-theme" class="form-select" onchange="window.dashboardApp.changeTheme(this.value)">
                                ${themes.map(th => `
                                    <option value="${th.id}" ${th.id === currentTheme ? 'selected' : ''}>
                                        ${th.name}
                                    </option>
                                `).join('')}
                            </select>
                            <p class="form-hint">${t('settings.theme_hint')}</p>
                        </div>

                        <div class="form-group mt-2">
                            <label>${t('settings.language')}</label>
                            <select id="settings-language" class="form-select" onchange="window.dashboardApp.changeLanguage(this.value)">
                                <option value="fr" ${currentLang === 'fr' ? 'selected' : ''}>🇫🇷 Français</option>
                                <option value="en" ${currentLang === 'en' ? 'selected' : ''}>🇬🇧 English</option>
                            </select>
                            <p class="form-hint">${t('settings.language_hint')}</p>
                        </div>
                    </div>
                </div>

                <!-- Préférences -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚡ ${t('settings.preferences')}</div>
                    </div>
                    <div class="card-body">
                        <div class="form-group">
                            <label class="checkbox-label">
                                <input type="checkbox" id="settings-animations" 
                                       ${prefs.reduced_motion ? '' : 'checked'}
                                       onchange="window.dashboardApp.toggleAnimations(this.checked)">
                                <span>${t('settings.animations')}</span>
                            </label>
                            <p class="form-hint">${t('settings.animations_hint')}</p>
                        </div>

                        <div class="form-group mt-2">
                            <label class="checkbox-label">
                                <input type="checkbox" id="settings-shortcuts" 
                                       ${prefs.keyboard_shortcuts !== false ? 'checked' : ''}
                                       onchange="window.dashboardApp.toggleShortcuts(this.checked)">
                                <span>${t('settings.shortcuts')}</span>
                            </label>
                            <p class="form-hint">${t('settings.shortcuts_hint')}</p>
                        </div>
                    </div>
                </div>

                <!-- Actions -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔧 ${t('settings.actions')}</div>
                    </div>
                    <div class="card-body">
                        <button class="btn btn-secondary mb-1" onclick="window.dashboardApp.resetSettings()">
                            🔄 ${t('settings.reset')}
                        </button>
                        <p class="form-hint">${t('settings.reset_hint')}</p>

                        <button class="btn btn-primary mt-2" onclick="window.dashboardApp.saveAllSettings()">
                            💾 ${t('settings.save_all')}
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    // Settings actions
    async changeTheme(themeId) {
        this.setTheme(themeId);
        
        // Sauvegarder côté serveur
        try {
            await fetch('/api/themes/preferences', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ theme: themeId })
            });
        } catch (e) {
            console.warn('Could not save theme preference to server');
        }
        
        this.showSuccess(i18n?.t('settings.theme_changed') || 'Thème modifié');
    }

    changeLanguage(lang) {
        if (i18n) {
            i18n.setLanguage(lang);
            // Re-render current tab to apply translations
            this.renderSettings();
        }
        this.showSuccess(i18n?.t('settings.language_changed') || 'Langue modifiée');
    }

    async toggleAnimations(enabled) {
        document.body.classList.toggle('reduced-motion', !enabled);
        try {
            await fetch('/api/themes/preferences', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ reduced_motion: !enabled })
            });
        } catch (e) {}
    }

    async toggleShortcuts(enabled) {
        this.keyboardShortcutsEnabled = enabled;
        try {
            await fetch('/api/themes/preferences', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ keyboard_shortcuts: enabled })
            });
        } catch (e) {}
    }

    async resetSettings() {
        if (!confirm(i18n?.t('settings.reset_confirm') || 'Réinitialiser tous les paramètres ?')) return;
        
        localStorage.removeItem('dashboard-theme');
        localStorage.removeItem('dashboard_language');
        this.setTheme('dark');
        if (i18n) i18n.setLanguage('fr');
        
        try {
            await fetch('/api/themes/preferences', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    theme: 'dark',
                    language: 'fr',
                    reduced_motion: false,
                    keyboard_shortcuts: true
                })
            });
        } catch (e) {}
        
        this.renderSettings();
        this.showSuccess(i18n?.t('settings.reset_done') || 'Paramètres réinitialisés');
    }

    async saveAllSettings() {
        const prefs = {
            theme: this.theme,
            language: i18n?.currentLanguage || 'fr',
            reduced_motion: document.body.classList.contains('reduced-motion'),
            keyboard_shortcuts: this.keyboardShortcutsEnabled !== false
        };
        
        try {
            await fetch('/api/themes/preferences', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(prefs)
            });
            this.showSuccess(i18n?.t('settings.saved') || 'Paramètres sauvegardés');
        } catch (e) {
            this.showError(i18n?.t('settings.save_error') || 'Erreur de sauvegarde');
        }
    }

    /**
     * RENDU: Onglet System
     */
    renderSystem() {
        const container = document.querySelector('#tab-system .tab-body');
        if (!container || !this.data.system) return;

        const sys = this.data.system;
        container.innerHTML = `
            <!-- Statistiques système -->
            <div class="system-stats-grid" style="margin-bottom: 2rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Profils</div>
                    </div>
                    <div class="card-body">
                        <div class="card-value">${sys.profiles_count || 0}</div>
                        <div class="card-label">Profils disponibles</div>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Configs</div>
                    </div>
                    <div class="card-body">
                        <div class="card-value">${sys.configs_count || 0}</div>
                        <div class="card-label">Configurations</div>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">URLs</div>
                    </div>
                    <div class="card-body">
                        <div class="card-value">${sys.urls_count || 0}</div>
                        <div class="card-label">URLs enregistrées</div>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Add-ons</div>
                    </div>
                    <div class="card-body">
                        <div class="card-value">${sys.addons_enabled_count || 0}/${sys.addons_total_count || 0}</div>
                        <div class="card-label">Actifs / Total</div>
                    </div>
                </div>
            </div>

            <!-- Outils Système -->
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header">
                    <div class="card-title">🔧 Scripts Système</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 1rem;">
                        <!-- Vérifier environnement -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">✓ Vérifier Environnement</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Vérifie la configuration système et les dépendances</p>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('verify_environment')">
                                Vérifier
                            </button>
                        </div>

                        <!-- Test Fingerprint -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">🔍 Test Fingerprint</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Teste les fingerprints d'un profil</p>
                            <div style="margin-bottom: 0.5rem;">
                                <select id="fingerprint-profile" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color);">
                                    <option value="">-- Sélectionner profil --</option>
                                    ${this.data.profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                                </select>
                            </div>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('test_fingerprint', {profile: document.getElementById('fingerprint-profile').value})">
                                Tester
                            </button>
                        </div>

                        <!-- Migrer Fingerprints -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">🔄 Migrer Fingerprints</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Migrer depuis Chrome/Camoufox</p>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('migrate_fingerprints')">
                                Migrer
                            </button>
                        </div>

                        <!-- Config Diff -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">📊 Comparer Configs</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Comparer deux configurations</p>
                            <button class="btn btn-small btn-secondary" onclick="alert('Fonctionnalité en développement')">
                                Comparer
                            </button>
                        </div>

                        <!-- Config Lint -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">🔎 Lint Config</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Vérifier les erreurs de config</p>
                            <div style="margin-bottom: 0.5rem;">
                                <select id="lint-config" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color);">
                                    <option value="">-- Sélectionner --</option>
                                    ${this.data.configs.map(c => `<option value="${c.name}">${c.name}</option>`).join('')}
                                </select>
                            </div>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('config_lint', {config: document.getElementById('lint-config').value})">
                                Vérifier
                            </button>
                        </div>

                        <!-- Config Validate -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">✓ Valider Config</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Valider les sélecteurs</p>
                            <div style="margin-bottom: 0.5rem;">
                                <select id="validate-config" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color);">
                                    <option value="">-- Sélectionner --</option>
                                    ${this.data.configs.map(c => `<option value="${c.name}">${c.name}</option>`).join('')}
                                </select>
                            </div>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('config_validate', {config: document.getElementById('validate-config').value})">
                                Valider
                            </button>
                        </div>

                        <!-- Migrer Configs -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">📤 Migrer Configs</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Migrer au format actuel</p>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('migrate_configs')">
                                Migrer
                            </button>
                        </div>

                        <!-- Run Tests -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">🧪 Lancer Tests</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Exécuter suite de tests</p>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('run_tests')">
                                Lancer
                            </button>
                        </div>

                        <!-- Install Dependencies -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">📦 Dépendances</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Vérifier/installer dépendances</p>
                            <button class="btn btn-small btn-primary" onclick="window.dashboardApp.runScript('install_dependencies')">
                                Vérifier
                            </button>
                        </div>

                        <!-- Site Recorder -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">🎬 Site Recorder</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Enregistrer une session de checkout</p>
                            <div style="margin-bottom: 0.5rem;">
                                <select id="recorder-profile" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color); margin-bottom: 0.5rem;">
                                    <option value="">-- Profil --</option>
                                    ${this.data.profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                                </select>
                                <input type="url" id="recorder-url" placeholder="https://example.com" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color);">
                            </div>
                            <button class="btn btn-small btn-success" onclick="window.dashboardApp.launchSiteRecorder()">
                                🎬 Démarrer
                            </button>
                        </div>

                        <!-- Hybrid Checkout -->
                        <div style="border: 1px solid var(--border-color); border-radius: var(--border-radius); padding: 1rem;">
                            <h4 style="margin: 0 0 0.5rem; color: var(--text-color);">🔄 Checkout Hybride</h4>
                            <p style="margin: 0 0 1rem; font-size: 0.85rem; color: var(--text-muted);">Achat + Apprentissage auto</p>
                            <div style="margin-bottom: 0.5rem;">
                                <select id="hybrid-profile" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color); margin-bottom: 0.5rem;">
                                    <option value="">-- Profil --</option>
                                    ${this.data.profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                                </select>
                                <select id="hybrid-config" style="width: 100%; padding: 0.4rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color);">
                                    <option value="">-- Config --</option>
                                    ${this.data.configs.map(c => `<option value="${c.name}">${c.name}</option>`).join('')}
                                </select>
                            </div>
                            <button class="btn btn-small btn-success" onclick="window.dashboardApp.launchHybridCheckout()">
                                🔄 Lancer
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Résultat des scripts -->
            <div id="script-output" style="display: none; margin-top: 2rem;">
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📋 Résultat</div>
                    </div>
                    <div class="card-body">
                        <textarea id="script-result" readonly style="width: 100%; min-height: 200px; padding: 1rem; border: 1px solid var(--border-color); border-radius: var(--border-radius); background: var(--input-bg); color: var(--text-color); font-family: 'Monaco', 'Courier New', monospace; font-size: 0.85rem;"></textarea>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Exécuter un script
     */
    async runScript(scriptName, params = {}) {
        try {
            const btn = event?.target;
            if (btn) btn.disabled = true;
            if (btn) btn.textContent = '⏳ En cours...';

            const response = await fetch(`/api/script/${scriptName}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(params)
            });

            const result = await response.json();
            
            // Afficher le résultat
            const outputDiv = document.getElementById('script-output');
            const resultArea = document.getElementById('script-result');
            
            if (outputDiv && resultArea) {
                let output = result.output || '';
                if (result.errors && result.errors.length > 0) {
                    output += '\n\n❌ Erreurs:\n' + result.errors.join('\n');
                }
                resultArea.value = output;
                outputDiv.style.display = 'block';
                resultArea.scrollTop = resultArea.scrollHeight;
            }

            if (result.status === 'success') {
                this.showSuccess(`✓ ${scriptName} exécuté`);
            } else {
                this.showError(`❌ ${scriptName} échoué`);
            }

            if (btn) {
                btn.disabled = false;
                btn.textContent = btn.textContent.replace('⏳ En cours...', '');
            }
        } catch (error) {
            this.showError('Erreur lors de l\'exécution du script');
            if (event?.target) {
                event.target.disabled = false;
            }
        }
    }

    /**
     * Lancer Site Recorder
     */
    async launchSiteRecorder() {
        const profile = document.getElementById('recorder-profile')?.value;
        const url = document.getElementById('recorder-url')?.value;

        if (!profile) {
            this.showError('Sélectionnez un profil');
            return;
        }
        if (!url || !url.startsWith('http')) {
            this.showError('Entrez une URL valide');
            return;
        }

        this.showSuccess(`🎬 Lancement Site Recorder pour ${url}...`);
        
        // Dans un vrai scénario, on appellerait un endpoint qui lance le script Python
        // Pour l'instant, on affiche un message
        alert(`Site Recorder va s'ouvrir dans une nouvelle fenêtre.\n\nProfil: ${profile}\nURL: ${url}\n\nSuivez les instructions dans le terminal pour enregistrer votre session.`);
        
        // Optionnel: Appeler un endpoint pour lancer le script
        try {
            await this.runScript('site_recorder', {profile, url});
        } catch (error) {
            console.error('Erreur launch recorder:', error);
        }
    }

    /**
     * Lancer Hybrid Checkout
     */
    async launchHybridCheckout() {
        const profile = document.getElementById('hybrid-profile')?.value;
        const config = document.getElementById('hybrid-config')?.value;

        if (!profile) {
            this.showError('Sélectionnez un profil');
            return;
        }
        if (!config) {
            this.showError('Sélectionnez une config');
            return;
        }

        this.showSuccess(`🔄 Lancement Hybrid Checkout...`);
        
        alert(`Mode Hybride va démarrer.\n\nProfil: ${profile}\nConfig: ${config}\n\nLe checkout s'exécutera normalement.\nEn cas de blocage, vous pourrez cliquer manuellement.\nLes actions seront apprises automatiquement.`);
        
        // Optionnel: Appeler un endpoint
        try {
            await this.runScript('hybrid_checkout', {profile, config});
        } catch (error) {
            console.error('Erreur launch hybrid:', error);
        }
    }

    /**
     * RENDU: Onglet Add-ons - Version améliorée avec catégories et filtres
     */
    renderAddons() {
        const container = document.querySelector('#tab-addons .tab-body');
        if (!container) return;

        // Définition des catégories d'add-ons
        const categories = {
            'interface': {
                label: '🎨 Interface',
                description: 'Dashboard, thèmes, internationalisation',
                addons: ['addon-dashboard', 'addon-themes', 'addon-i18n', 'addon-json-editor', 'addon-log-viewer']
            },
            'automation': {
                label: '🤖 Automatisation',
                description: 'Checkout, captcha, formulaires',
                addons: ['addon-autocomplete', 'addon-captcha', 'addon-cookie-consent', 'addon-scheduler', 'addon-queue']
            },
            'monitoring': {
                label: '📊 Monitoring',
                description: 'Surveillance, rapports, télémétrie',
                addons: ['addon-monitoring', 'addon-telemetry', 'addon-performance-monitor', 'addon-reporting', 'addon-notifications']
            },
            'security': {
                label: '🔒 Sécurité',
                description: 'Proxy, audit, protection',
                addons: ['addon-proxy', 'addon-security', 'addon-audit', 'addon-sandbox']
            },
            'tools': {
                label: '🔧 Outils',
                description: 'Diff, lint, tests, packaging',
                addons: ['addon-diff', 'addon-lint', 'addon-test-selectors', 'addon-packaging', 'addon-mobile', 'addon-video']
            },
            'commerce': {
                label: '🛒 Commerce',
                description: 'Sniper, arbitrage, promo',
                addons: ['addon-sniper', 'addon-arbitrage', 'addon-promo-coupon', 'addon-api']
            }
        };

        // État des filtres (persister dans localStorage si besoin)
        if (!this.addonsViewState) {
            this.addonsViewState = {
                filter: 'all', // all, active, inactive
                viewMode: 'grid', // grid, list
                category: 'all', // all ou nom de catégorie
                search: ''
            };
        }

        const state = this.addonsViewState;
        const allAddons = this.data.addons || {};

        // Barre des contrôles
        container.innerHTML = `
            <div class="addons-toolbar">
                <div class="toolbar-left">
                    <!-- Filtre statut -->
                    <select id="addon-filter" class="toolbar-select" onchange="window.dashboardApp.filterAddons(this.value)">
                        <option value="all" ${state.filter === 'all' ? 'selected' : ''}>📦 Tous (${Object.keys(allAddons).length})</option>
                        <option value="active" ${state.filter === 'active' ? 'selected' : ''}>✅ Actifs (${Object.values(allAddons).filter(a => a.enabled).length})</option>
                        <option value="inactive" ${state.filter === 'inactive' ? 'selected' : ''}>⏸️ Inactifs (${Object.values(allAddons).filter(a => !a.enabled).length})</option>
                    </select>

                    <!-- Filtre catégorie -->
                    <select id="addon-category" class="toolbar-select" onchange="window.dashboardApp.filterAddonCategory(this.value)">
                        <option value="all" ${state.category === 'all' ? 'selected' : ''}>📁 Toutes catégories</option>
                        ${Object.entries(categories).map(([key, cat]) => 
                            `<option value="${key}" ${state.category === key ? 'selected' : ''}>${cat.label}</option>`
                        ).join('')}
                    </select>

                    <!-- Recherche -->
                    <div class="search-box">
                        <input type="text" id="addon-search" placeholder="🔍 Rechercher..." 
                               value="${state.search}"
                               onkeyup="window.dashboardApp.searchAddons(this.value)">
                    </div>
                </div>

                <div class="toolbar-right">
                    <!-- Basculer vue grille/liste -->
                    <div class="view-toggle">
                        <button class="btn-icon ${state.viewMode === 'grid' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setAddonsView('grid')" title="Vue grille">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="1" width="6" height="6" rx="1"/>
                                <rect x="9" y="1" width="6" height="6" rx="1"/>
                                <rect x="1" y="9" width="6" height="6" rx="1"/>
                                <rect x="9" y="9" width="6" height="6" rx="1"/>
                            </svg>
                        </button>
                        <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setAddonsView('list')" title="Vue liste">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="2" width="14" height="3" rx="1"/>
                                <rect x="1" y="7" width="14" height="3" rx="1"/>
                                <rect x="1" y="12" width="14" height="3" rx="1"/>
                            </svg>
                        </button>
                    </div>
                </div>
            </div>

            <!-- Conteneur des add-ons -->
            <div id="addons-container" class="addons-container ${state.viewMode}-view">
                ${this.renderAddonsContent(allAddons, categories, state)}
            </div>
        `;
    }

    /**
     * Rendu du contenu des add-ons selon les filtres
     */
    renderAddonsContent(allAddons, categories, state) {
        // Filtrer les add-ons
        let filteredAddons = Object.entries(allAddons);
        
        // Filtre par statut
        if (state.filter === 'active') {
            filteredAddons = filteredAddons.filter(([_, info]) => info.enabled);
        } else if (state.filter === 'inactive') {
            filteredAddons = filteredAddons.filter(([_, info]) => !info.enabled);
        }

        // Filtre par catégorie
        if (state.category !== 'all') {
            const catAddons = categories[state.category]?.addons || [];
            filteredAddons = filteredAddons.filter(([name]) => catAddons.includes(name));
        }

        // Filtre par recherche
        if (state.search) {
            const searchLower = state.search.toLowerCase();
            filteredAddons = filteredAddons.filter(([name, info]) => 
                name.toLowerCase().includes(searchLower) || 
                (info.description || '').toLowerCase().includes(searchLower)
            );
        }

        // Trier par nom
        filteredAddons.sort((a, b) => a[0].localeCompare(b[0]));

        if (filteredAddons.length === 0) {
            return `
                <div class="empty-state" style="grid-column: 1 / -1;">
                    <div class="empty-icon">🔍</div>
                    <h3>Aucun add-on trouvé</h3>
                    <p>Modifiez vos filtres pour voir plus de résultats</p>
                </div>
            `;
        }

        // Vue par catégorie si "all" et pas de recherche
        if (state.category === 'all' && !state.search && state.filter === 'all') {
            return this.renderAddonsByCategory(filteredAddons, categories, state.viewMode);
        }

        // Vue plate
        return filteredAddons.map(([name, info]) => 
            this.renderAddonCard(name, info, state.viewMode, this.getAddonCategory(name, categories))
        ).join('');
    }

    /**
     * Rendu groupé par catégories
     */
    renderAddonsByCategory(addons, categories, viewMode) {
        let html = '';
        const addonsByName = Object.fromEntries(addons);

        for (const [catKey, category] of Object.entries(categories)) {
            const catAddons = category.addons.filter(name => addonsByName[name]);
            if (catAddons.length === 0) continue;

            html += `
                <div class="addon-category-section" style="grid-column: 1 / -1;">
                    <div class="category-header">
                        <h3>${category.label}</h3>
                        <span class="category-desc">${category.description}</span>
                        <span class="category-count">${catAddons.length} add-on${catAddons.length > 1 ? 's' : ''}</span>
                    </div>
                    <div class="category-addons ${viewMode}-view">
                        ${catAddons.map(name => 
                            this.renderAddonCard(name, addonsByName[name], viewMode, catKey)
                        ).join('')}
                    </div>
                </div>
            `;
        }

        // Add-ons sans catégorie
        const categorized = Object.values(categories).flatMap(c => c.addons);
        const uncategorized = addons.filter(([name]) => !categorized.includes(name));
        
        if (uncategorized.length > 0) {
            html += `
                <div class="addon-category-section" style="grid-column: 1 / -1;">
                    <div class="category-header">
                        <h3>📦 Autres</h3>
                        <span class="category-desc">Add-ons non catégorisés</span>
                        <span class="category-count">${uncategorized.length} add-on${uncategorized.length > 1 ? 's' : ''}</span>
                    </div>
                    <div class="category-addons ${viewMode}-view">
                        ${uncategorized.map(([name, info]) => 
                            this.renderAddonCard(name, info, viewMode, 'other')
                        ).join('')}
                    </div>
                </div>
            `;
        }

        return html;
    }

    /**
     * Rendu d'une carte add-on (grille ou liste)
     */
    renderAddonCard(name, info, viewMode, category) {
        const displayName = name.replace('addon-', '').replace(/-/g, ' ');
        
        if (viewMode === 'list') {
            return `
                <div class="addon-list-item" data-addon="${name}" data-category="${category}">
                    <div class="addon-list-status ${info.enabled ? 'active' : 'inactive'}"></div>
                    <div class="addon-list-name">${displayName}</div>
                    <div class="addon-list-desc">${info.description || 'Pas de description'}</div>
                    <div class="addon-list-version">v${info.version || '1.0.0'}</div>
                    <button class="btn ${info.enabled ? 'btn-danger' : 'btn-success'} btn-small" 
                            onclick="window.dashboardApp.toggleAddon('${name}', ${!info.enabled})">
                        ${info.enabled ? '✗ Désactiver' : '✓ Activer'}
                    </button>
                </div>
            `;
        }

        // Vue grille par défaut
        return `
            <div class="addon-card" data-addon="${name}" data-category="${category}">
                <div class="card-header">
                    <div class="card-title">${displayName}</div>
                    <span class="card-badge ${info.enabled ? 'badge-success' : 'badge-warning'}">
                        ${info.enabled ? '✓ Actif' : '✗ Inactif'}
                    </span>
                </div>
                <div class="card-body">
                    <p class="addon-description">${info.description || 'Pas de description'}</p>
                    <p class="addon-version">v${info.version || '1.0.0'}</p>
                    <button class="btn ${info.enabled ? 'btn-danger' : 'btn-success'} btn-small" 
                            onclick="window.dashboardApp.toggleAddon('${name}', ${!info.enabled})">
                        ${info.enabled ? '✗ Désactiver' : '✓ Activer'}
                    </button>
                </div>
            </div>
        `;
    }

    /**
     * Obtenir la catégorie d'un add-on
     */
    getAddonCategory(addonName, categories) {
        for (const [key, cat] of Object.entries(categories)) {
            if (cat.addons.includes(addonName)) return key;
        }
        return 'other';
    }

    /**
     * Filtrer par statut (tous/actifs/inactifs)
     */
    filterAddons(filter) {
        this.addonsViewState.filter = filter;
        this.renderAddons();
    }

    /**
     * Filtrer par catégorie
     */
    filterAddonCategory(category) {
        this.addonsViewState.category = category;
        this.renderAddons();
    }

    /**
     * Rechercher des add-ons
     */
    searchAddons(query) {
        this.addonsViewState.search = query;
        // Debounce pour éviter trop de re-rendus
        clearTimeout(this._searchTimeout);
        this._searchTimeout = setTimeout(() => {
            const container = document.getElementById('addons-container');
            if (container) {
                const allAddons = this.data.addons || {};
                const categories = this.getAddonCategories();
                container.innerHTML = this.renderAddonsContent(allAddons, categories, this.addonsViewState);
            }
        }, 200);
    }

    /**
     * Changer la vue (grille/liste)
     */
    setAddonsView(mode) {
        this.addonsViewState.viewMode = mode;
        this.renderAddons();
    }

    /**
     * Récupérer les catégories d'add-ons
     */
    getAddonCategories() {
        return {
            'interface': {
                label: '🎨 Interface',
                description: 'Dashboard, thèmes, internationalisation',
                addons: ['addon-dashboard', 'addon-themes', 'addon-i18n', 'addon-json-editor', 'addon-log-viewer']
            },
            'automation': {
                label: '🤖 Automatisation',
                description: 'Checkout, captcha, formulaires',
                addons: ['addon-autocomplete', 'addon-captcha', 'addon-cookie-consent', 'addon-scheduler', 'addon-queue']
            },
            'monitoring': {
                label: '📊 Monitoring',
                description: 'Surveillance, rapports, télémétrie',
                addons: ['addon-monitoring', 'addon-telemetry', 'addon-performance-monitor', 'addon-reporting', 'addon-notifications']
            },
            'security': {
                label: '🔒 Sécurité',
                description: 'Proxy, audit, protection',
                addons: ['addon-proxy', 'addon-security', 'addon-audit', 'addon-sandbox']
            },
            'tools': {
                label: '🔧 Outils',
                description: 'Diff, lint, tests, packaging',
                addons: ['addon-diff', 'addon-lint', 'addon-test-selectors', 'addon-packaging', 'addon-mobile', 'addon-video']
            },
            'commerce': {
                label: '🛒 Commerce',
                description: 'Sniper, arbitrage, promo',
                addons: ['addon-sniper', 'addon-arbitrage', 'addon-promo-coupon', 'addon-api']
            }
        };
    }

    async toggleAddon(name, enable) {
        try {
            const response = await fetch(`/api/addon/${name}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled: enable })
            });
            
            const result = await response.json();
            
            if (result.error) {
                this.showError(result.error);
            } else {
                this.showSuccess(`✓ Add-on ${name} ${enable ? 'activé' : 'désactivé'}`);
                await this.loadAllData();
            }
        } catch (error) {
            this.showError('Erreur lors de la modification de l\'add-on');
        }
    }

    /**
     * Rendu de l'onglet Advanced avec sections d'add-ons
     */
    renderAdvanced() {
        const container = document.querySelector('#tab-advanced .tab-body');
        if (!container) return;

        // Récupérer les add-ons actifs
        const activeAddons = Object.entries(this.data.addons)
            .filter(([_, info]) => info.enabled)
            .map(([name]) => name);

        // HTML pour les sections d'outils
        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 1rem;">
                <!-- Sections disponibles -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔍 Config Lint</div>
                        <span class="card-badge badge-success">Disponible</span>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Vérifiez la qualité de vos configurations</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openLintSection()">
                            🔍 Ouvrir
                        </button>
                    </div>
                </div>

                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📊 Config Diff</div>
                        <span class="card-badge badge-success">Disponible</span>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Comparez deux configurations</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openDiffSection()">
                            📊 Comparer
                        </button>
                    </div>
                </div>

                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎯 Test Sélecteurs</div>
                        <span class="card-badge badge-success">Disponible</span>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Testez vos sélecteurs CSS/XPath</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openTestSelectorsSection()">
                            🎯 Tester
                        </button>
                    </div>
                </div>

                ${activeAddons.includes('addon-captcha') ? `
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🤖 Stats CAPTCHA</div>
                        <span class="card-badge badge-success">Actif</span>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Statistiques de résolution CAPTCHA</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openCaptchaSection()">
                            📊 Voir
                        </button>
                    </div>
                </div>
                ` : ''}

                ${activeAddons.includes('addon-mobile') ? `
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📱 Tests Mobile</div>
                        <span class="card-badge badge-success">Actif</span>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Testez en mode mobile</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openMobileSection()">
                            📱 Tester
                        </button>
                    </div>
                </div>
                ` : ''}

                ${activeAddons.includes('addon-video') ? `
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎥 Enregistrement</div>
                        <span class="card-badge badge-success">Actif</span>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Enregistrez les sessions vidéo</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openVideoSection()">
                            🎥 Enregistrer
                        </button>
                    </div>
                </div>
                ` : ''}
            </div>

            <!-- Section Modals Container -->
            <div id="section-modal" style="display: none; position: fixed; top: 0; left: 0; right: 0; bottom: 0; background: rgba(0,0,0,0.5); z-index: 9999;">
                <div style="position: relative; width: 90%; max-width: 900px; max-height: 90vh; margin: 5vh auto; background: var(--card-bg); border-radius: var(--border-radius); overflow: auto;">
                    <div class="card-header">
                        <div class="card-title" id="modal-title">Section</div>
                        <button onclick="window.dashboardApp.closeSectionModal()" class="btn btn-small">✕</button>
                    </div>
                    <div id="modal-content" class="card-body"></div>
                </div>
            </div>
        `;
    }

    openLintSection() {
        this.openSectionModal('🔍 Config Lint', () => {
            const container = document.getElementById('modal-content');
            if (container && window.LintSection) {
                const section = new window.LintSection(container);
                section.render();
            }
        });
    }

    openDiffSection() {
        this.openSectionModal('📊 Config Diff', () => {
            const container = document.getElementById('modal-content');
            if (container && window.DiffSection) {
                const section = new window.DiffSection(container);
                section.render();
            }
        });
    }

    openTestSelectorsSection() {
        this.openSectionModal('🎯 Test Sélecteurs', () => {
            const container = document.getElementById('modal-content');
            if (container && window.TestSelectorsSection) {
                const section = new window.TestSelectorsSection(container);
                section.render();
            }
        });
    }

    openCaptchaSection() {
        this.openSectionModal('🤖 Stats CAPTCHA', () => {
            const container = document.getElementById('modal-content');
            if (container && window.CaptchaSection) {
                const section = new window.CaptchaSection(container);
                section.render();
            }
        });
    }

    openMobileSection() {
        this.openSectionModal('📱 Tests Mobile', () => {
            const container = document.getElementById('modal-content');
            if (container && window.MobileSection) {
                const section = new window.MobileSection(container);
                section.render();
            }
        });
    }

    openVideoSection() {
        this.openSectionModal('🎥 Enregistrement Vidéo', () => {
            const container = document.getElementById('modal-content');
            if (container && window.VideoSection) {
                const section = new window.VideoSection(container);
                section.render();
            }
        });
    }

    openSectionModal(title, renderCallback) {
        const modal = document.getElementById('section-modal');
        const titleEl = document.getElementById('modal-title');
        const content = document.getElementById('modal-content');
        
        if (modal) modal.style.display = 'block';
        if (titleEl) titleEl.textContent = title;
        if (content) {
            content.innerHTML = '<div class="loading"></div>';
            setTimeout(renderCallback, 50);
        }
    }

    closeSectionModal() {
        const modal = document.getElementById('section-modal');
        if (modal) modal.style.display = 'none';
    }

    /**
     * Rendu de l'onglet Logs avec Log Viewer
     */
    renderLogs() {
        // Initialiser le Log Viewer si nécessaire
        if (!this.logViewer) {
            this.logViewer = new LogViewer();
            this.logViewer.init();
        }
    }

    /**
     * RENDU: Onglet Sandbox
     */
    renderSandbox() {
        const container = document.querySelector('#tab-sandbox .tab-body');
        if (!container) return;

        // Initialiser SandboxSection si disponible
        if (window.SandboxSection) {
            const sandboxSection = new window.SandboxSection(container);
            sandboxSection.init();
        } else {
            container.innerHTML = `
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🧪 Mode Sandbox</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted">Module Sandbox en cours de chargement...</p>
                        <p class="text-muted mt-2">Si le module ne se charge pas, vérifiez que le fichier sandbox.js est présent.</p>
                    </div>
                </div>
            `;
        }
    }

    /**
     * Gestion des thèmes
     */
    setTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        this.theme = theme;
        this.saveTheme(theme);
        this.updateThemeToggleIcon(theme);
    }

    toggleTheme() {
        const newTheme = this.theme === 'light' ? 'dark' : 'light';
        this.setTheme(newTheme);
    }

    updateThemeToggleIcon(theme) {
        const themeToggle = document.getElementById('theme-toggle');
        if (themeToggle) {
            themeToggle.textContent = theme === 'light' ? '🌙' : '☀️';
        }
    }

    saveTheme(theme) {
        try {
            localStorage.setItem('dashboard-theme', theme);
        } catch (e) {
            console.warn('localStorage not available:', e);
        }
    }

    loadTheme() {
        try {
            return localStorage.getItem('dashboard-theme') || 'light';
        } catch (e) {
            return 'light';
        }
    }

    /**
     * Initialisation i18n
     */
    initI18n() {
        if (typeof i18n === 'undefined') {
            console.warn('i18n module not loaded');
            return;
        }

        // Charger la langue sauvegardée ou utiliser français par défaut
        const savedLang = localStorage.getItem('dashboard_language') || 'fr';
        i18n.setLanguage(savedLang);

        // Mettre à jour le sélecteur de langue
        const languageSelector = document.getElementById('language-selector');
        if (languageSelector) {
            languageSelector.value = savedLang;
            
            // Event listener pour changement de langue
            languageSelector.addEventListener('change', (e) => {
                const newLang = e.target.value;
                i18n.setLanguage(newLang);
                
                // Recharger la vue actuelle pour appliquer les traductions dynamiques
                this.switchTab(this.currentTab);
                
                console.log(`🌍 Langue changée: ${newLang}`);
            });
        }
        
        // Appliquer les traductions immédiatement au chargement
        setTimeout(() => {
            if (i18n.applyTranslations) {
                i18n.applyTranslations();
            }
        }, 150);
    }

    /**
     * Counter d'uptime
     */
    startUptimeCounter() {
        let seconds = 0;
        setInterval(() => {
            seconds++;
            const hours = Math.floor(seconds / 3600);
            const minutes = Math.floor((seconds % 3600) / 60);
            const secs = seconds % 60;
            
            const uptime = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
            const uptimeEl = document.getElementById('uptime');
            if (uptimeEl) {
                uptimeEl.textContent = `Uptime: ${uptime}`;
            }
        }, 1000);
    }

    /**
     * Utilitaires
     */
    truncate(str, len) {
        return str.length > len ? str.substring(0, len) + '...' : str;
    }

    formatDate(iso) {
        if (!iso) return '-';
        try {
            return new Date(iso).toLocaleString('fr-FR');
        } catch {
            return iso;
        }
    }

    renderStatus(status) {
        const statusMap = {
            'success': { class: 'status-success', label: '✓ Succès' },
            'failure': { class: 'status-failure', label: '✗ Échec' },
            'running': { class: 'status-running', label: '⏳ En cours' },
            'pending': { class: 'status-pending', label: '⏸ En attente' }
        };
        const s = statusMap[status] || { class: 'status-pending', label: status || '?' };
        return `<span class="status ${s.class}"><span class="status-dot"></span>${s.label}</span>`;
    }

    showSuccess(message) {
        this.showAlert(message, 'success');
    }

    showError(message) {
        this.showAlert(message, 'error');
    }

    showAlert(message, type) {
        const alert = document.createElement('div');
        alert.className = `alert alert-${type}`;
        alert.innerHTML = `<span>${message}</span>`;
        alert.style.cssText = `position: fixed; top: 20px; right: 20px; z-index: 9999; max-width: 400px; animation: slideIn 0.3s ease;`;
        
        document.body.appendChild(alert);
        
        setTimeout(() => {
            alert.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => alert.remove(), 300);
        }, 3000);
    }
}

// Initialiser l'app au chargement du DOM
document.addEventListener('DOMContentLoaded', () => {
    window.dashboardApp = new DashboardApp();
});
