/* ========================================
   SwiftFox DASHBOARD v2 - ENHANCED APP
   Phase 2 : Graphiques + Interactions avancées
   ======================================== */

// CSRF token for POST requests
window._csrfToken = null;
const _originalFetch = window.fetch;
async function fetchCsrfToken() {
    try {
        const resp = await _originalFetch(`/api/csrf-token?_t=${Date.now()}`);
        const data = await resp.json();
        window._csrfToken = data.token;
        // Propager au client API si disponible
        if (window.dashboardAPI && window.dashboardAPI.setHeader) {
            window.dashboardAPI.setHeader('X-CSRF-Token', data.token);
        }
    } catch(e) { console.warn('CSRF token fetch failed:', e); }
}

// Override fetch to add CSRF token + auto-retry on 403
window.fetch = async function(url, options = {}) {
    if (options.method && options.method !== 'GET') {
        options.headers = options.headers || {};
        if (window._csrfToken) {
            if (options.headers instanceof Headers) {
                options.headers.set('X-CSRF-Token', window._csrfToken);
            } else {
                options.headers['X-CSRF-Token'] = window._csrfToken;
            }
        }
    }
    const resp = await _originalFetch.call(this, url, options);
    // Auto-refresh CSRF token on 403 and retry once
    if (resp.status === 403 && options.method && options.method !== 'GET' && !options._csrfRetried) {
        await fetchCsrfToken();
        if (window._csrfToken) {
            options._csrfRetried = true;
            options.headers = options.headers || {};
            if (options.headers instanceof Headers) {
                options.headers.set('X-CSRF-Token', window._csrfToken);
            } else {
                options.headers['X-CSRF-Token'] = window._csrfToken;
            }
            return _originalFetch.call(this, url, options);
        }
    }
    return resp;
};

class DashboardApp {
    constructor() {
        this.currentTab = 'dashboard';
        this.currentSubTab = {}; // Track current sub-tab per parent tab
        this.theme = this.loadTheme();
        this.data = {
            metrics: null,
            profiles: [],
            configs: [],
            urls: [],
            addons: {},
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
        // Fetch CSRF token early for POST request protection
        await fetchCsrfToken();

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
        
        // Health check (connection status indicator)
        this.startHealthCheck();
        
        // Keyboard shortcuts
        this.setupKeyboardShortcuts();
        
        // Onboarding tour pour les nouveaux utilisateurs
        this.checkFirstVisit();
        
        console.log('🚀 Dashboard v2 initialized successfully');
    }

    /**
     * Vérifier si c'est la première visite et lancer le tour
     */
    checkFirstVisit() {
        const hasVisited = localStorage.getItem('dashboard-visited');
        if (!hasVisited) {
            // Proposer le tour après un court délai
            setTimeout(() => {
                this.offerOnboardingTour();
            }, 1000);
        }
    }

    /**
     * Proposer le tour d'onboarding
     */
    offerOnboardingTour() {
        const t = (key) => i18n?.t(key) || key;
        
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'onboarding-offer-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="window.dashboardApp.skipOnboarding()"></div>
            <div class="modal-content" style="max-width: 400px; text-align: center;">
                <div class="modal-body" style="padding: 2rem;">
                    <div style="font-size: 4rem; margin-bottom: 1rem;">🎉</div>
                    <h3>${t('onboarding.welcome')}</h3>
                    <p style="color: var(--text-secondary); margin: 1rem 0;">${t('onboarding.welcome_desc')}</p>
                    <div style="display: flex; gap: 1rem; justify-content: center; margin-top: 1.5rem;">
                        <button class="btn btn-secondary" onclick="window.dashboardApp.skipOnboarding()">${t('onboarding.skip')}</button>
                        <button class="btn btn-primary" onclick="window.dashboardApp.startOnboardingTour()">🚀 ${t('onboarding.start_tour')}</button>
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    skipOnboarding() {
        document.getElementById('onboarding-offer-modal')?.remove();
        localStorage.setItem('dashboard-visited', 'true');
    }

    /**
     * Démarrer le tour d'onboarding
     */
    startOnboardingTour() {
        document.getElementById('onboarding-offer-modal')?.remove();
        
        this.tourSteps = [
            {
                element: '.nav-tab[data-tab="analytics"]',
                title: i18n?.t('onboarding.step1_title') || 'Analytics',
                content: i18n?.t('onboarding.step1_desc') || 'Consultez vos statistiques de checkouts, taux de succès et tendances.',
                position: 'bottom'
            },
            {
                element: '.nav-tab[data-tab="profiles"]',
                title: i18n?.t('onboarding.step2_title') || 'Profils',
                content: i18n?.t('onboarding.step2_desc') || 'Gérez vos profils utilisateur avec identité, adresse et paiement.',
                position: 'bottom'
            },
            {
                element: '.nav-tab[data-tab="checkout"]',
                title: i18n?.t('onboarding.step3_title') || 'Checkout',
                content: i18n?.t('onboarding.step3_desc') || 'Lancez des checkouts, gérez la queue et suivez la progression.',
                position: 'bottom'
            },
            {
                element: '.nav-tab[data-tab="sites"]',
                title: i18n?.t('onboarding.step4_title') || 'Sites',
                content: i18n?.t('onboarding.step4_desc') || 'Configurez les sites avec leurs sélecteurs et étapes de paiement.',
                position: 'bottom'
            },
            {
                element: '.nav-tab[data-tab="settings"]',
                title: i18n?.t('onboarding.step5_title') || 'Paramètres',
                content: i18n?.t('onboarding.step5_desc') || 'Personnalisez le thème, les notifications et vos préférences.',
                position: 'bottom'
            },
            {
                element: '#theme-toggle',
                title: i18n?.t('onboarding.step6_title') || 'Thème',
                content: i18n?.t('onboarding.step6_desc') || 'Changez entre les thèmes clair et sombre en un clic.',
                position: 'left'
            }
        ];
        
        this.currentTourStep = 0;
        this.showTourStep();
    }

    showTourStep() {
        const step = this.tourSteps[this.currentTourStep];
        if (!step) {
            this.endTour();
            return;
        }

        const element = document.querySelector(step.element);
        if (!element) {
            // Skip si l'élément n'existe pas
            this.currentTourStep++;
            this.showTourStep();
            return;
        }

        // Supprimer les éléments de tour précédents
        document.querySelectorAll('.tour-spotlight, .tour-tooltip').forEach(el => el.remove());

        // Créer le spotlight
        const rect = element.getBoundingClientRect();
        const spotlight = document.createElement('div');
        spotlight.className = 'tour-spotlight';
        spotlight.style.cssText = `
            top: ${rect.top - 5}px;
            left: ${rect.left - 5}px;
            width: ${rect.width + 10}px;
            height: ${rect.height + 10}px;
        `;
        document.body.appendChild(spotlight);

        // Créer le tooltip
        const tooltip = document.createElement('div');
        tooltip.className = 'tour-tooltip';
        tooltip.innerHTML = `
            <div class="tour-progress">
                ${this.tourSteps.map((_, i) => `
                    <div class="tour-progress-dot ${i < this.currentTourStep ? 'completed' : ''} ${i === this.currentTourStep ? 'active' : ''}"></div>
                `).join('')}
            </div>
            <h4>${step.title}</h4>
            <p>${step.content}</p>
            <div class="tour-actions">
                <button class="tour-btn tour-btn-skip" onclick="window.dashboardApp.endTour()">${i18n?.t('onboarding.skip') || 'Passer'}</button>
                <button class="tour-btn tour-btn-next" onclick="window.dashboardApp.nextTourStep()">
                    ${this.currentTourStep < this.tourSteps.length - 1 ? (i18n?.t('onboarding.next') || 'Suivant →') : (i18n?.t('onboarding.finish') || 'Terminer ✓')}
                </button>
            </div>
            <div class="tour-arrow tour-arrow-${step.position === 'bottom' ? 'top' : step.position === 'top' ? 'bottom' : step.position}"></div>
        `;

        // Positionner le tooltip
        const tooltipTop = step.position === 'bottom' ? rect.bottom + 15 : 
                          step.position === 'top' ? rect.top - 150 :
                          rect.top;
        const tooltipLeft = step.position === 'left' ? rect.left - 340 :
                           step.position === 'right' ? rect.right + 15 :
                           rect.left + (rect.width / 2) - 160;
        
        tooltip.style.cssText = `top: ${tooltipTop}px; left: ${Math.max(10, tooltipLeft)}px;`;
        document.body.appendChild(tooltip);

        // Scroll vers l'élément si nécessaire
        element.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }

    nextTourStep() {
        this.currentTourStep++;
        if (this.currentTourStep >= this.tourSteps.length) {
            this.endTour();
        } else {
            this.showTourStep();
        }
    }

    endTour() {
        document.querySelectorAll('.tour-spotlight, .tour-tooltip').forEach(el => el.remove());
        localStorage.setItem('dashboard-visited', 'true');
        this.showSuccess(i18n?.t('onboarding.completed') || 'Tour terminé ! Bon checkout 🎉');
    }

    /**
     * Relancer le tour manuellement (depuis les paramètres)
     */
    restartTour() {
        localStorage.removeItem('dashboard-visited');
        this.startOnboardingTour();
    }

    // ========== DAILY STREAK ==========

    /**
     * Obtenir le daily streak actuel
     */
    getDailyStreak() {
        try {
            const data = JSON.parse(localStorage.getItem('daily-streak') || '{}');
            const today = new Date().toDateString();
            const yesterday = new Date(Date.now() - 86400000).toDateString();
            
            // Mettre à jour si c'est un nouveau jour
            if (data.lastVisit !== today) {
                if (data.lastVisit === yesterday) {
                    // Continuer le streak
                    data.current = (data.current || 0) + 1;
                } else {
                    // Streak cassé, repartir de 1
                    data.current = 1;
                }
                data.lastVisit = today;
                
                // Mettre à jour le meilleur score
                if (data.current > (data.best || 0)) {
                    data.best = data.current;
                }
                
                localStorage.setItem('daily-streak', JSON.stringify(data));
            }
            
            return {
                current: data.current || 1,
                best: data.best || 1,
                lastVisit: data.lastVisit
            };
        } catch {
            return { current: 1, best: 1, lastVisit: new Date().toDateString() };
        }
    }

    /**
     * Charger toutes les données en une seule requête groupée
     * OPTIMISATION: 1 requête au lieu de 7
     */
    async loadAllData() {
        try {
            // Charger toutes les données en parallèle (chaque fetch gère ses erreurs pour ne pas faire échouer tout le lot)
            const [metrics, profiles, configs, urls, addons, system, proxies] = await Promise.all([
                fetch('/api/metrics').then(r => r.ok ? r.json() : {}).catch(() => ({runs: [], success_count: 0, failure_count: 0})),
                fetch('/api/profiles').then(r => r.ok ? r.json() : {}).catch(() => ({profiles: []})),
                fetch('/api/configs').then(r => r.ok ? r.json() : {}).catch(() => ({configs: []})),
                fetch('/api/urls').then(r => r.ok ? r.json() : {}).catch(() => ({urls: []})),
                fetch('/api/addons').then(r => r.ok ? r.json() : {}).catch(() => ({addons: {}})),
                fetch('/api/system/info').then(r => r.ok ? r.json() : {}).catch(() => ({})),
                fetch('/api/proxy/list').then(r => r.ok ? r.json() : {}).catch(() => ({proxies: []}))
            ]);

            this.data.metrics = metrics && typeof metrics === 'object' ? metrics : { runs: [], success_count: 0, failure_count: 0 };
            this.data.profiles = Array.isArray(profiles?.profiles) ? profiles.profiles : [];
            this.data.configs = Array.isArray(configs?.configs) ? configs.configs : [];
            this.data.urls = Array.isArray(urls?.urls) ? urls.urls : [];
            this.data.addons = addons && typeof addons.addons === 'object' ? addons.addons : {};
            this.data.system = system && typeof system === 'object' ? system : {};
            this.data.proxies = Array.isArray(proxies?.proxies) ? proxies.proxies : [];

            // Masquer les onglets des addons désactivés
            this.updateTabsVisibility();

            // Mettre à jour l'onglet actif avec les données
            this.updateCurrentTab();
            
            console.log('📊 All data loaded');
        } catch (error) {
            console.error('❌ Error loading data:', error);
            this.showError('Erreur lors du chargement des données');
            this.data.addons = typeof this.data.addons === 'object' && !Array.isArray(this.data.addons) ? this.data.addons : {};
            this.updateCurrentTab();
        }
    }

    /**
     * Masquer/afficher les onglets en fonction des addons activés
     */
    updateTabsVisibility() {
        // Update main tabs visibility (card-checker, refunds, etc.)
        this.updateAddonTabsVisibility();
        
        // Update sub-tabs visibility based on addons
        this.updateAddonSubTabs();

        // Si l'onglet actuel est masqué, rediriger vers Dashboard
        const currentNavTab = document.querySelector(`[data-tab="${this.currentTab}"]`);
        if (currentNavTab && currentNavTab.style.display === 'none') {
            this.switchTab('dashboard');
        }

        console.log('📑 Tabs visibility updated based on enabled addons');
    }

    /**
     * Mettre à jour l'onglet actuel avec les données chargées
     */
    updateCurrentTab() {
        switch(this.currentTab) {
            case 'dashboard':
                this.renderDashboard();
                break;
            case 'profiles':
                this.renderProfiles();
                break;
            case 'checkout':
                this.renderCheckout();
                break;
            case 'sites-config':
                this.renderSitesConfig();
                break;
            case 'system':
                this.renderSystem();
                break;
            case 'services':
                this.renderServices();
                break;
            case 'tests-debug':
                this.renderTestsDebug();
                break;
            case 'addons':
                this.renderAddons();
                break;
            case 'card-checker': {
                // Card Checker: forcer l'affichage du menu complet (3DS, Config, Analytics, etc.)
                const ccContainer = document.getElementById('tab-card-checker');
                const ccMount = document.getElementById('card-checker-mount');
                const hasFullUI = ccContainer && ccContainer.querySelector('.cc-subtabs-container');
                if (!hasFullUI && ccMount) {
                    if (typeof initCardChecker === 'function') {
                        initCardChecker(ccMount);
                    } else {
                        ccMount.innerHTML = '<div style="padding:2rem;text-align:center;color:var(--danger);">Le script Card Checker n\'a pas chargé. Rechargez la page (Ctrl+F5).</div>';
                    }
                } else if (window.cardCheckerSection && !window.cardCheckerSection._initialized && !window.cardCheckerSection._initializing) {
                    window.cardCheckerSection.init();
                }
                break;
            }
            case 'refunds':
                // Refunds initialized by refunds.js
                if (window.refundsSection && !window.refundsSection._initialized) {
                    window.refundsSection.init();
                    window.refundsSection._initialized = true;
                }
                break;
            case 'ai-assistant': {
                const aiMount = document.getElementById('ai-assistant-mount');
                if (aiMount && !aiMount._aiInitialized) {
                    const AICls = window.AIAssistantSection || (SectionBase._registry && SectionBase._registry.get('ai-assistant'));
                    if (AICls) {
                        const section = new AICls(aiMount);
                        if (typeof section.init === 'function') section.init();
                        aiMount._aiInitialized = true;
                    } else {
                        aiMount.innerHTML = '<p class="text-muted" style="padding:2rem;text-align:center;">Module AI Assistant non chargé. Rechargez la page (Ctrl+F5).</p>';
                    }
                }
                break;
            }
            case 'browser-use': {
                const buMount = document.getElementById('browser-use-container');
                if (buMount && !buMount._buInitialized) {
                    const BUCls = window.BrowserUseSection;
                    if (BUCls) {
                        const section = new BUCls(buMount);
                        if (typeof section.init === 'function') section.init();
                        buMount._buInitialized = true;
                    } else {
                        buMount.innerHTML = '<p class="text-muted" style="padding:2rem;text-align:center;">Module BrowserUseSection non chargé. Rechargez la page (Ctrl+F5).</p>';
                    }
                }
                break;
            }
            case 'about':
                // Static content, no initialization needed
                break;
        }
    }
    
    /**
     * Render sub-section content based on parent tab and sub-tab
     */
    renderSubSection(parentTab, subtabName) {
        const containerId = `${parentTab}-${subtabName}`;
        const container = document.getElementById(containerId);
        if (!container) return;

        // Mapping of sub-sections to their render logic
        const renderMap = {
            // Dashboard sub-tabs
            'dashboard-overview': () => this.renderDashboardOverview(container),
            'dashboard-realtime': () => this.renderRealtimeSection(container),
            'dashboard-analytics-detail': () => this.renderAnalyticsDetail(container),
            'dashboard-performance': () => this.renderPerformanceSection(container),
            'dashboard-kpis': () => this.renderKpisSection(container),
            'dashboard-business-intel': () => this.renderBusinessIntelSection(container),
            'dashboard-costs': () => this.renderCostTrackingSection(container),
            'dashboard-reports': () => this.renderReportsSection(container),
            'dashboard-exports': () => this.renderExportsSection(container),
            'dashboard-alerts': () => this.renderAlertsSection(container),
            
            // Profiles sub-tabs
            'profiles-list': () => this.renderProfilesList(container),
            'profiles-fingerprints': () => this.renderFingerprintSection(container),
            
            // Checkout sub-tabs
            'checkout-launch': () => this.renderCheckoutLaunch(container),
            'checkout-queue': () => this.renderQueueSection(container),
            'checkout-batch': () => this.renderBatchSection(container),
            'checkout-priorities': () => this.renderPrioritiesSection(container),
            'checkout-scheduler': () => this.renderSchedulerSection(container),
            'checkout-automation': () => this.renderAutomationSection(container),
            'checkout-templates': () => this.renderTemplatesSection(container),
            'checkout-sniper': () => this.renderSniperSection(container),
            'checkout-arbitrage': () => this.renderArbitrageSection(container),
            'checkout-retry': () => this.renderRetrySection(container),
            'checkout-errors': () => this.renderCheckoutErrorsSection(container),
            'checkout-history': () => this.renderCheckoutHistorySection(container),
            'checkout-stats': () => this.renderCheckoutStatsSection(container),
            
            // Sites & Config sub-tabs
            'sites-config-sites': () => this.renderSitesList(container),
            'sites-config-templates': () => this.renderSitesTemplatesSection(container),
            'sites-config-settings': () => this.renderDashboardSettings(container),
            'sites-config-recorder': () => this.renderRecorderSection(container),
            'sites-config-visual-editor': () => this.renderVisualEditorSection(container),
            'sites-config-selectors': () => this.renderSelectorsSection(container),
            'sites-config-forms': () => this.renderFormsConfig(container),
            'sites-config-tools': () => this.renderConfigTools(container),
            'sites-config-validation': () => this.renderValidationSection(container),
            'sites-config-import-export': () => this.renderImportExportSection(container),
            'sites-config-backup': () => this.renderBackupSection(container),
            'sites-config-history': () => this.renderSitesHistorySection(container),
            
            // System sub-tabs
            'system-instances': () => this.renderInstancesSection(container),
            'system-workspaces': () => this.renderWorkspacesSection(container),
            'system-processes': () => this.renderProcessesSection(container),
            'system-monitoring': () => this.renderMonitoringSection(container),
            'system-activity': () => this.renderActivitySection(container),
            'system-performance': () => this.renderSystemPerformanceSection(container),
            'system-health': () => this.renderSystemHealthSection(container),
            'system-infra': () => this.renderInfraSection(container),
            'system-orchestration': () => this.renderOrchestrationSection(container),
            'system-config': () => this.renderSystemConfigSection(container),
            'system-logs': () => this.renderSystemLogsSection(container),
            'system-updates': () => this.renderSystemUpdatesSection(container),
            'system-browsers': () => this.renderBrowsersSection(container),

            // Services sub-tabs
            'services-proxies': () => this.renderProxiesSection(container),
            'services-rotation': () => this.renderRotationSection(container),
            'services-connectivity': () => this.renderConnectivitySection(container),
            'services-captcha': () => this.renderCaptchaSection(container),
            'services-captcha-stats': () => this.renderCaptchaStatsSection(container),
            'services-api-keys': () => this.renderApiKeysSection(container),
            'services-credits': () => this.renderCreditsSection(container),
            'services-usage': () => this.renderUsageSection(container),
            'services-webhooks': () => this.renderWebhooksSection(container),
            'services-communications': () => this.renderCommunicationsSection(container),
            'services-third-party': () => this.renderThirdPartySection(container),
            
            // Tests & Debug sub-tabs
            'tests-debug-sandbox': () => this.renderSandboxSection(container),
            'tests-debug-console': () => this.renderConsoleSection(container),
            'tests-debug-selectors': () => this.renderTestSelectorsSection(container),
            'tests-debug-logs': () => this.renderLogsSection(container),
            'tests-debug-errors': () => this.renderErrorsSection(container),
            'tests-debug-debugger': () => this.renderDebuggerSection(container),
            'tests-debug-profiler': () => this.renderProfilerSection(container),
            'tests-debug-media': () => this.renderMediaSection(container),
            'tests-debug-replay': () => this.renderReplaySection(container),
            'tests-debug-screenshots-diff': () => this.renderScreenshotsDiffSection(container),
            'tests-debug-security': () => this.renderSecuritySection(container),
            'tests-debug-fingerprint-analysis': () => this.renderFingerprintAnalysisSection(container),
            'tests-debug-audit': () => this.renderAuditSection(container),
        };

        const renderFn = renderMap[containerId];
        if (renderFn) {
            try {
                renderFn();
            } catch (err) {
                console.error(`Render error for ${containerId}:`, err);
                container.innerHTML = `<div class="error-message"><p>Erreur de chargement: ${err.message}</p></div>`;
            }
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

        // Navigation tabs (excluding dropdown toggle)
        document.querySelectorAll('.nav-tab:not(.nav-dropdown-toggle)').forEach(tab => {
            tab.addEventListener('click', (e) => {
                e.preventDefault();
                const tabName = tab.getAttribute('data-tab');
                if (tabName) {
                    this.switchTab(tabName);
                }
            });
        });

        // Dropdown menu items
        document.querySelectorAll('.dropdown-item').forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                const tabName = item.getAttribute('data-tab');
                if (tabName) {
                    this.switchTab(tabName);
                    // Close dropdown
                    document.querySelector('.nav-dropdown')?.classList.remove('open');
                }
            });
        });

        // Dropdown toggle
        const dropdownToggle = document.querySelector('.nav-dropdown-toggle');
        if (dropdownToggle) {
            dropdownToggle.addEventListener('click', (e) => {
                e.preventDefault();
                e.stopPropagation();
                const dropdown = dropdownToggle.closest('.nav-dropdown');
                dropdown?.classList.toggle('open');
                // Also toggle overflow on nav-tabs to ensure dropdown is visible
                const navTabs = document.querySelector('.nav-tabs');
                if (navTabs) {
                    navTabs.classList.toggle('dropdown-open', dropdown?.classList.contains('open'));
                }
            });
        }

        // Close dropdown when clicking outside
        document.addEventListener('click', (e) => {
            if (!e.target.closest('.nav-dropdown')) {
                document.querySelector('.nav-dropdown')?.classList.remove('open');
            }
        });

        // Sub-tabs event listeners
        document.querySelectorAll('.sub-tab').forEach(subTab => {
            subTab.addEventListener('click', (e) => {
                e.preventDefault();
                const subtabName = subTab.getAttribute('data-subtab');
                const parentTab = subTab.getAttribute('data-parent');
                if (subtabName && parentTab) {
                    this.switchSubTab(parentTab, subtabName);
                }
            });
        });

        // Hash change pour navigation
        window.addEventListener('hashchange', () => this.handleHashChange());

        // Pull to refresh (mobile)
        this.setupPullToRefresh();
        
        // Scroll to top button
        this.setupScrollToTopButton();
        
        // Sidebar collapsible
        this.setupSidebarCollapse();
    }

    /**
     * Switch sub-tab within a parent tab
     */
    switchSubTab(parentTab, subtabName) {
        // Get all sub-tabs for this parent
        const subTabs = document.querySelectorAll(`.sub-tab[data-parent="${parentTab}"]`);
        subTabs.forEach(tab => {
            tab.classList.toggle('active', tab.getAttribute('data-subtab') === subtabName);
        });

        // Get all sub-content containers for this parent (exclude sub-tabs nav itself)
        const prefix = parentTab;
        document.querySelectorAll(`[id^="${prefix}-"].sub-content`).forEach(content => {
            const contentId = content.id.replace(`${prefix}-`, '');
            content.classList.toggle('hidden', contentId !== subtabName);
            content.classList.toggle('active', contentId === subtabName);
        });

        // Store current sub-tab for this parent
        this.currentSubTab[parentTab] = subtabName;

        // Render the sub-section content
        this.renderSubSection(parentTab, subtabName);
        console.log(`📌 Switched to sub-tab: ${parentTab}/${subtabName}`);
    }

    /**
     * Update visibility of addon-dependent sub-tabs and all addon-related elements
     */
    updateAddonSubTabs() {
        const activeAddons = Object.entries(this.data.addons || {})
            .filter(([_, info]) => info.enabled)
            .map(([name]) => name);

        // 1. Masquer les sous-onglets qui dépendent d'un addon désactivé
        document.querySelectorAll('.sub-tab[data-addon]').forEach(subTab => {
            const requiredAddon = subTab.getAttribute('data-addon');
            const isVisible = activeAddons.includes(requiredAddon);
            subTab.classList.toggle('visible', isVisible);
            subTab.classList.toggle('addon-disabled', !isVisible);
            if (!isVisible) {
                subTab.style.display = 'none';
            } else {
                subTab.style.display = '';
            }
        });

        // 2. Masquer tout élément avec data-addon
        document.querySelectorAll('[data-addon]').forEach(element => {
            const requiredAddon = element.getAttribute('data-addon');
            const isVisible = activeAddons.includes(requiredAddon);
            if (!element.classList.contains('sub-tab')) {
                element.classList.toggle('addon-disabled', !isVisible);
                if (!isVisible) {
                    element.style.display = 'none';
                } else {
                    element.style.display = '';
                }
            }
        });

        // 3. Masquer les contenus de sous-sections liés aux addons désactivés
        document.querySelectorAll('.sub-content[data-addon]').forEach(content => {
            const requiredAddon = content.getAttribute('data-addon');
            const isVisible = activeAddons.includes(requiredAddon);
            if (!isVisible) {
                content.classList.add('addon-disabled');
                content.style.display = 'none';
            } else {
                content.classList.remove('addon-disabled');
            }
        });

        // 4. Désactiver visuellement les catégories vides (toutes les sous-tabs cachées)
        document.querySelectorAll('.sub-tabs-group, .checkout-category, .nav-group, .services-nav-category').forEach(group => {
            const visibleTabs = group.querySelectorAll('.sub-tab:not([style*="display: none"])');
            if (visibleTabs.length === 0) {
                group.style.display = 'none';
            } else {
                group.style.display = '';
            }
        });
    }

    /**
     * Sidebar collapsible
     */
    setupSidebarCollapse() {
        const sidebar = document.querySelector('.sidebar');
        if (!sidebar) return;

        // Créer le bouton toggle
        const toggleBtn = document.createElement('button');
        toggleBtn.className = 'sidebar-toggle';
        toggleBtn.innerHTML = '◀';
        toggleBtn.setAttribute('aria-label', 'Toggle sidebar');
        toggleBtn.setAttribute('data-tooltip', i18n?.t('sidebar.toggle') || 'Réduire/Agrandir');
        sidebar.appendChild(toggleBtn);

        // Restaurer l'état depuis localStorage
        const isCollapsed = localStorage.getItem('sidebar-collapsed') === 'true';
        if (isCollapsed) {
            sidebar.classList.add('collapsed');
            document.body.classList.add('sidebar-collapsed');
        }

        // Event listener
        toggleBtn.addEventListener('click', () => this.toggleSidebar());
    }

    /**
     * Toggle sidebar collapsed state
     */
    toggleSidebar() {
        const sidebar = document.querySelector('.sidebar');
        if (!sidebar) return;

        sidebar.classList.toggle('collapsed');
        document.body.classList.toggle('sidebar-collapsed');
        
        const isCollapsed = sidebar.classList.contains('collapsed');
        localStorage.setItem('sidebar-collapsed', isCollapsed.toString());
    }

    /**
     * Pull to refresh pour mobile
     */
    setupPullToRefresh() {
        // Créer l'élément pull-to-refresh
        const pullElement = document.createElement('div');
        pullElement.className = 'pull-to-refresh';
        pullElement.innerHTML = `
            <div class="pull-indicator">
                <span class="arrow">↓</span>
                <span class="text">${i18n?.t('action.pull_refresh') || 'Tirer pour rafraîchir'}</span>
            </div>
        `;
        document.body.prepend(pullElement);

        let startY = 0;
        let currentY = 0;
        let pulling = false;
        const threshold = 80;

        const mainContent = document.querySelector('.main-content') || document.body;

        mainContent.addEventListener('touchstart', (e) => {
            if (window.scrollY === 0) {
                startY = e.touches[0].clientY;
                pulling = true;
            }
        }, { passive: true });

        mainContent.addEventListener('touchmove', (e) => {
            if (!pulling) return;
            currentY = e.touches[0].clientY;
            const pullDistance = currentY - startY;

            if (pullDistance > 0 && window.scrollY === 0) {
                pullElement.classList.add('pulling');
                pullElement.style.transform = `translateY(${Math.min(pullDistance - 60, 0)}px)`;
                
                if (pullDistance > threshold) {
                    pullElement.classList.add('ready');
                    pullElement.querySelector('.text').textContent = i18n?.t('action.release_refresh') || 'Relâcher pour rafraîchir';
                } else {
                    pullElement.classList.remove('ready');
                    pullElement.querySelector('.text').textContent = i18n?.t('action.pull_refresh') || 'Tirer pour rafraîchir';
                }
            }
        }, { passive: true });

        mainContent.addEventListener('touchend', async () => {
            if (!pulling) return;
            const pullDistance = currentY - startY;

            if (pullDistance > threshold) {
                pullElement.innerHTML = `
                    <div class="pull-indicator">
                        <div class="spinner"></div>
                        <span class="text">${i18n?.t('action.refreshing') || 'Actualisation...'}</span>
                    </div>
                `;
                pullElement.classList.add('refreshing');
                
                await this.loadAllData();
                
                setTimeout(() => {
                    pullElement.classList.remove('pulling', 'ready', 'refreshing');
                    pullElement.style.transform = '';
                    pullElement.innerHTML = `
                        <div class="pull-indicator">
                            <span class="arrow">↓</span>
                            <span class="text">${i18n?.t('action.pull_refresh') || 'Tirer pour rafraîchir'}</span>
                        </div>
                    `;
                    this.showSuccess(i18n?.t('action.data_refreshed') || 'Données actualisées');
                }, 500);
            } else {
                pullElement.classList.remove('pulling', 'ready');
                pullElement.style.transform = '';
            }

            pulling = false;
            startY = 0;
            currentY = 0;
        });
    }

    /**
     * Scroll to top button - Bouton flottant pour remonter en haut
     */
    setupScrollToTopButton() {
        // Éviter les doublons
        if (document.querySelector('.scroll-to-top-widget')) return;
        
        const widget = document.createElement('div');
        widget.className = 'scroll-to-top-widget';
        widget.id = 'scroll-to-top-widget';
        widget.innerHTML = `
            <button class="scroll-to-top-btn" id="scroll-to-top-btn" title="Retour en haut">
                ⬆️
            </button>
        `;
        document.body.appendChild(widget);
        
        // Add CSS first
        this.addScrollToTopStyles();
        
        // Show/hide based on scroll position
        const btn = document.getElementById('scroll-to-top-btn');
        
        // Trouver le conteneur de scroll (essayer plusieurs possibilités)
        const scrollContainers = [
            document.querySelector('.dashboard-content'),
            document.querySelector('.tab-content'),
            document.querySelector('main'),
            document.querySelector('#app'),
            document.documentElement
        ].filter(Boolean);
        
        const checkScroll = () => {
            // Vérifier tous les conteneurs possibles + window
            let maxScrollTop = window.scrollY || window.pageYOffset || 0;
            
            scrollContainers.forEach(container => {
                if (container && container.scrollTop > maxScrollTop) {
                    maxScrollTop = container.scrollTop;
                }
            });
            
            if (maxScrollTop > 200) {
                btn.classList.add('visible');
            } else {
                btn.classList.remove('visible');
            }
        };
        
        // Écouter le scroll sur tous les conteneurs possibles
        scrollContainers.forEach(container => {
            if (container) {
                container.addEventListener('scroll', checkScroll, { passive: true });
            }
        });
        window.addEventListener('scroll', checkScroll, { passive: true });
        
        // Click handler
        btn.addEventListener('click', () => this.scrollToTop());
        
        // Initial check
        setTimeout(checkScroll, 500);
    }

    addScrollToTopStyles() {
        if (document.getElementById('scroll-to-top-styles')) return;
        
        const styles = document.createElement('style');
        styles.id = 'scroll-to-top-styles';
        styles.textContent = `
            .scroll-to-top-widget {
                position: fixed;
                bottom: 80px;
                right: 30px;
                z-index: 99999;
            }
            .scroll-to-top-btn {
                width: 56px;
                height: 56px;
                border-radius: 50%;
                background: linear-gradient(135deg, #f97316, #ea580c);
                border: none;
                color: white;
                font-size: 24px;
                cursor: pointer;
                box-shadow: 0 4px 20px rgba(249, 115, 22, 0.5);
                transition: all 0.3s ease;
                opacity: 0;
                transform: translateY(20px) scale(0.8);
                pointer-events: none;
                display: flex;
                align-items: center;
                justify-content: center;
            }
            .scroll-to-top-btn.visible {
                opacity: 1;
                transform: translateY(0) scale(1);
                pointer-events: auto;
            }
            .scroll-to-top-btn:hover {
                transform: translateY(-5px) scale(1.1);
                box-shadow: 0 8px 30px rgba(249, 115, 22, 0.6);
                background: linear-gradient(135deg, #fb923c, #f97316);
            }
            .scroll-to-top-btn:active {
                transform: translateY(0) scale(0.95);
            }
        `;
        document.head.appendChild(styles);
    }

    scrollToTop() {
        // Try to scroll the main content area first
        const mainContent = document.querySelector('.dashboard-content');
        if (mainContent) {
            mainContent.scrollTo({ top: 0, behavior: 'smooth' });
        }
        // Also scroll window
        window.scrollTo({ top: 0, behavior: 'smooth' });
    }

    /**
     * Keyboard shortcuts - Navigation clavier complète
     */
    setupKeyboardShortcuts() {
        // Focus management
        this.focusableElements = [];
        this.currentFocusIndex = -1;

        document.addEventListener('keydown', (e) => {
            // Skip si on est dans un input/textarea
            const isInputFocused = ['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement?.tagName);
            
            // F5 = Recharger la page (utile en mode pywebview)
            if (e.key === 'F5') {
                e.preventDefault();
                location.reload();
            }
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
            // Ctrl+K = Command palette / Search
            if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
                e.preventDefault();
                this.showCommandPalette();
            }
            // Ctrl+S = Sauvegarder (si contexte d'édition)
            if ((e.ctrlKey || e.metaKey) && e.key === 's') {
                e.preventDefault();
                this.saveCurrentContext();
            }
            // Escape = Fermer modals/overlays
            if (e.key === 'Escape') {
                this.closeAllModals();
            }
            // ? = Aide raccourcis
            if (e.key === '?' && !isInputFocused) {
                e.preventDefault();
                this.showKeyboardHelp();
            }
            
            // Navigation par numéros (1-9) - seulement si pas dans un input
            if (!isInputFocused) {
                const num = parseInt(e.key);
                if (num >= 1 && num <= 9 && !e.ctrlKey && !e.metaKey) {
                    const tabs = ['dashboard', 'profiles', 'checkout', 'sites-config', 'system', 'services', 'tests-debug', 'card-checker', 'addons'];
                    if (tabs[num - 1]) this.switchTab(tabs[num - 1]);
                }
                
                // G + lettre = Go to (navigation rapide)
                if (e.key === 'g') {
                    this.waitingForGoKey = true;
                    setTimeout(() => { this.waitingForGoKey = false; }, 1000);
                }
                if (this.waitingForGoKey && e.key !== 'g') {
                    this.waitingForGoKey = false;
                    switch(e.key) {
                        case 'a': this.switchTab('dashboard'); break;
                        case 'p': this.switchTab('profiles'); break;
                        case 'c': this.switchTab('checkout'); break;
                        case 's': this.switchTab('sites-config'); break;
                        case 't': this.switchTab('sites-config'); break;
                    }
                }
            }
            
            // Tab navigation améliorée avec focus visible
            if (e.key === 'Tab') {
                document.body.classList.add('keyboard-navigation');
            }
        });

        // Enlever le mode keyboard-navigation au clic souris
        document.addEventListener('mousedown', () => {
            document.body.classList.remove('keyboard-navigation');
        });

        // Ajouter les attributs d'accessibilité
        this.enhanceAccessibility();
    }

    /**
     * Améliorer l'accessibilité des éléments
     */
    enhanceAccessibility() {
        // Ajouter role et tabindex aux éléments interactifs
        document.querySelectorAll('.nav-tab').forEach((tab, i) => {
            tab.setAttribute('role', 'tab');
            tab.setAttribute('tabindex', '0');
            tab.setAttribute('aria-selected', tab.classList.contains('active') ? 'true' : 'false');
        });

        document.querySelectorAll('.card').forEach(card => {
            card.setAttribute('role', 'region');
        });

        document.querySelectorAll('button:not([tabindex])').forEach(btn => {
            btn.setAttribute('tabindex', '0');
        });
    }

    /**
     * Command Palette (Ctrl+K)
     */
    showCommandPalette() {
        if (document.getElementById('command-palette')) return;

        const t = (key) => i18n?.t(key) || key;
        const commands = [
            { id: 'analytics', icon: '📊', label: t('tab.analytics'), action: () => this.switchTab('analytics') },
            { id: 'profiles', icon: '👤', label: t('tab.profiles'), action: () => this.switchTab('profiles') },
            { id: 'checkout', icon: '🛒', label: t('tab.checkout'), action: () => this.switchTab('checkout') },
            { id: 'sites', icon: '🌐', label: t('tab.sites'), action: () => this.switchTab('sites') },
            { id: 'settings', icon: '⚙️', label: t('tab.settings'), action: () => this.switchTab('settings') },
            { id: 'theme', icon: '🎨', label: t('action.toggle_theme') || 'Changer de thème', action: () => this.toggleTheme() },
            { id: 'refresh', icon: '🔄', label: t('action.refresh') || 'Rafraîchir', action: () => this.loadAllData() },
            { id: 'tour', icon: '🎓', label: t('onboarding.restart'), action: () => this.restartTour() },
            { id: 'help', icon: '❓', label: t('action.keyboard_help') || 'Aide raccourcis', action: () => this.showKeyboardHelp() },
        ];

        const modal = document.createElement('div');
        modal.id = 'command-palette';
        modal.innerHTML = `
            <div class="command-palette-backdrop" onclick="window.dashboardApp.closeCommandPalette()"></div>
            <div class="command-palette-content">
                <input type="text" id="command-search" placeholder="🔍 Rechercher une commande..." autofocus>
                <div class="command-list" id="command-list">
                    ${commands.map(cmd => `
                        <div class="command-item" data-id="${cmd.id}" tabindex="0">
                            <span class="command-icon">${cmd.icon}</span>
                            <span class="command-label">${cmd.label}</span>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
        modal.style.cssText = `
            position: fixed; top: 0; left: 0; right: 0; bottom: 0; z-index: 10000;
            display: flex; align-items: flex-start; justify-content: center; padding-top: 15vh;
        `;
        document.body.appendChild(modal);

        // Styles inline pour la palette
        const content = modal.querySelector('.command-palette-content');
        content.style.cssText = `
            background: var(--bg-primary); border: 1px solid var(--border-color);
            border-radius: 12px; box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            width: 500px; max-width: 90vw; overflow: hidden;
        `;
        modal.querySelector('.command-palette-backdrop').style.cssText = `
            position: absolute; top: 0; left: 0; right: 0; bottom: 0;
            background: rgba(0,0,0,0.5);
        `;
        modal.querySelector('#command-search').style.cssText = `
            width: 100%; padding: 1rem; border: none; border-bottom: 1px solid var(--border-color);
            font-size: 1rem; background: transparent; color: var(--text-primary); outline: none;
        `;
        modal.querySelectorAll('.command-item').forEach(item => {
            item.style.cssText = `
                display: flex; align-items: center; gap: 12px; padding: 12px 16px;
                cursor: pointer; transition: background 0.15s;
            `;
            item.onmouseenter = () => item.style.background = 'var(--bg-secondary)';
            item.onmouseleave = () => item.style.background = '';
            item.onclick = () => {
                const cmd = commands.find(c => c.id === item.dataset.id);
                if (cmd) {
                    this.closeCommandPalette();
                    cmd.action();
                }
            };
        });

        // Filtrage
        document.getElementById('command-search').addEventListener('input', (e) => {
            const query = e.target.value.toLowerCase();
            document.querySelectorAll('.command-item').forEach(item => {
                const label = item.querySelector('.command-label').textContent.toLowerCase();
                item.style.display = label.includes(query) ? 'flex' : 'none';
            });
        });
    }

    closeCommandPalette() {
        document.getElementById('command-palette')?.remove();
    }

    /**
     * Afficher l'aide des raccourcis clavier
     */
    showKeyboardHelp() {
        const t = (key) => i18n?.t(key) || key;
        const shortcuts = [
            { keys: '1-9', desc: t('shortcut.nav_tabs') || 'Navigation entre onglets' },
            { keys: 'Ctrl+K', desc: t('shortcut.command_palette') || 'Palette de commandes' },
            { keys: 'Ctrl+T', desc: t('shortcut.toggle_theme') || 'Changer de thème' },
            { keys: 'Ctrl+R', desc: t('shortcut.refresh') || 'Rafraîchir les données' },
            { keys: 'Ctrl+S', desc: t('shortcut.save') || 'Sauvegarder' },
            { keys: 'Escape', desc: t('shortcut.close_modal') || 'Fermer les modals' },
            { keys: 'G + A/P/C/S/T', desc: t('shortcut.goto') || 'Navigation rapide (Go to)' },
            { keys: '?', desc: t('shortcut.help') || 'Afficher cette aide' },
        ];

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'keyboard-help-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="this.parentElement.remove()"></div>
            <div class="modal-content" style="max-width: 450px;">
                <div class="modal-header">
                    <h3>⌨️ ${t('keyboard.shortcuts') || 'Raccourcis clavier'}</h3>
                    <button class="btn-icon" onclick="this.closest('.modal').remove()">✕</button>
                </div>
                <div class="modal-body">
                    <div style="display: flex; flex-direction: column; gap: 8px;">
                        ${shortcuts.map(s => `
                            <div style="display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid var(--border-color);">
                                <kbd style="background: var(--bg-tertiary); padding: 4px 8px; border-radius: 4px; font-family: monospace;">${s.keys}</kbd>
                                <span style="color: var(--text-secondary);">${s.desc}</span>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    /**
     * Fermer tous les modals ouverts
     */
    closeAllModals() {
        document.querySelectorAll('.modal').forEach(m => m.remove());
        this.closeCommandPalette();
    }

    /**
     * Sauvegarder le contexte actuel (config, profil en édition, etc.)
     */
    saveCurrentContext() {
        // Si on est en édition de config
        if (this.configViewState?.selectedConfig) {
            this.saveConfigFromEditor();
            return;
        }
        // Sinon, feedback
        this.showSuccess(i18n?.t('action.nothing_to_save') || 'Rien à sauvegarder');
    }

    /**
     * Configuration du router hash-based
     */
    setupRouter() {
        const hash = window.location.hash.substring(1) || 'dashboard';
        this.switchTab(hash);
        // Initialize addon-dependent sub-tabs visibility
        this.updateAddonSubTabs();
    }

    /**
     * Gérer les changements de hash
     */
    handleHashChange() {
        const hash = window.location.hash.substring(1) || 'dashboard';
        this.switchTab(hash);
    }

    /**
     * Changer d'onglet
     */
    switchTab(tabName) {
        // New restructured tabs (8 main + 3 in dropdown)
        const validTabs = ['dashboard', 'profiles', 'checkout', 'sites-config', 'system', 'services', 'tests-debug', 'card-checker', 'refunds', 'ai-assistant', 'browser-use', 'addons', 'about'];
        
        // Legacy tab mapping for backward compatibility
        const legacyMapping = {
            'analytics': 'dashboard',
            'sites': 'sites-config',
            'settings': 'sites-config',
            'advanced': 'dashboard',
            'logs': 'tests-debug',
            'sandbox': 'tests-debug'
        };
        
        // Map legacy tab names to new ones
        if (legacyMapping[tabName]) {
            tabName = legacyMapping[tabName];
        }
        
        if (!validTabs.includes(tabName)) {
            tabName = 'dashboard';
        }

        // Masquer tous les tabs
        document.querySelectorAll('.tab-content').forEach(tab => {
            tab.classList.remove('active');
        });

        // Masquer tous les nav tabs et dropdown items
        document.querySelectorAll('.nav-tab, .dropdown-item').forEach(tab => {
            tab.classList.remove('active');
        });

        // Afficher le tab sélectionné
        const selectedTab = document.getElementById(`tab-${tabName}`);
        if (selectedTab) {
            selectedTab.classList.add('active');
        }

        // Marquer le nav tab comme actif (could be in dropdown)
        const navTab = document.querySelector(`.nav-tab[data-tab="${tabName}"]`);
        if (navTab) {
            navTab.classList.add('active');
        }
        
        // Also check dropdown items
        const dropdownItem = document.querySelector(`.dropdown-item[data-tab="${tabName}"]`);
        if (dropdownItem) {
            dropdownItem.classList.add('active');
            // Also highlight the "Plus" dropdown toggle
            const dropdownToggle = document.querySelector('.nav-dropdown-toggle');
            if (dropdownToggle) {
                dropdownToggle.classList.add('active');
            }
        }

        // Mettre à jour le hash
        if (window.location.hash.substring(1) !== tabName) {
            window.location.hash = tabName;
        }

        this.currentTab = tabName;
        this.updateCurrentTab();
        
        // Initialize first sub-tab if not already set
        this.initializeSubTabs(tabName);
        
        console.log(`📑 Switched to tab: ${tabName}`);
    }
    
    /**
     * Initialize sub-tabs for a parent tab
     */
    initializeSubTabs(parentTab) {
        // If we haven't visited this tab's sub-tabs yet, activate the first one
        if (!this.currentSubTab[parentTab]) {
            const firstSubTab = document.querySelector(`.sub-tab[data-parent="${parentTab}"].active`);
            if (firstSubTab) {
                const subtabName = firstSubTab.getAttribute('data-subtab');
                this.currentSubTab[parentTab] = subtabName;
                this.renderSubSection(parentTab, subtabName);
            }
        } else {
            // Re-render the current sub-section
            this.renderSubSection(parentTab, this.currentSubTab[parentTab]);
        }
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
        
        // Daily streak
        const streak = this.getDailyStreak();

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
            
            <div class="card" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: white;">
                <div class="card-header">
                    <div class="card-title" style="color: white;">🔥 Daily Streak</div>
                    <span class="card-badge" style="background: rgba(255,255,255,0.2); color: white;">${streak.current} jours</span>
                </div>
                <div class="card-body">
                    <div class="card-value" style="font-size: 2.5rem;">${streak.current}</div>
                    <div class="card-label" style="color: rgba(255,255,255,0.8);">Jours consécutifs</div>
                    ${streak.best > 0 ? `<div class="card-label" style="color: rgba(255,255,255,0.6); font-size: 0.75rem; margin-top: 0.5rem;">Record: ${streak.best} jours 🏆</div>` : ''}
                </div>
            </div>
            
            <div class="card" style="grid-column: 1 / 3;" id="card-chart-trend">
                <div class="card-header" style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="card-title">📈 Tendance Taux de Réussite</div>
                    <button class="btn btn-secondary btn-small" onclick="window.dashboardApp.exportChartToPNG('chart-trend', 'trend-chart')" data-tooltip="${i18n?.t('action.export_png') || 'Export PNG'}">📷</button>
                </div>
                <div class="card-body" style="height: 250px;">
                    <canvas id="chart-trend"></canvas>
                </div>
            </div>
            
            <div class="card" style="grid-column: 3 / 5;" id="card-chart-status">
                <div class="card-header" style="display: flex; justify-content: space-between; align-items: center;">
                    <div class="card-title">🥧 Répartition Statuts</div>
                    <button class="btn btn-secondary btn-small" onclick="window.dashboardApp.exportChartToPNG('chart-status', 'status-chart')" data-tooltip="${i18n?.t('action.export_png') || 'Export PNG'}">📷</button>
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

    /* ========================================
       NEW RESTRUCTURED TAB RENDERERS
       ======================================== */

    /**
     * RENDU: Onglet Dashboard (remplace Analytics)
     */
    renderDashboard() {
        // Initialize first sub-tab if not done
        const currentSubTab = this.currentSubTab['dashboard'] || 'overview';
        this.renderSubSection('dashboard', currentSubTab);
    }

    /**
     * RENDU: Dashboard - Vue d'ensemble (KPIs)
     */
    renderDashboardOverview(container) {
        if (!container || !this.data.metrics) return;

        const metrics = this.data.metrics;
        const runs = metrics.runs || [];
        const successCount = metrics.success_count || 0;
        const failureCount = metrics.failure_count || 0;
        const runningCount = metrics.running_count || 0;
        const totalRuns = runs.length;
        const successRate = totalRuns > 0 ? Math.round((successCount / totalRuns) * 100) : 0;
        const streak = this.getDailyStreak();

        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Succès</div>
                        <span class="card-badge badge-success">+${successCount}</span>
                    </div>
                    <div class="card-body">
                        <div class="card-value">${successCount}</div>
                        <div class="card-label">Checkouts réussis</div>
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
                <div class="card" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: white;">
                    <div class="card-header">
                        <div class="card-title" style="color: white;">🔥 Streak</div>
                    </div>
                    <div class="card-body">
                        <div class="card-value">${streak.current}</div>
                        <div class="card-label" style="color: rgba(255,255,255,0.8);">Jours</div>
                    </div>
                </div>
            </div>
            <div class="card mt-3">
                <div class="card-header">
                    <div class="card-title">Derniers Runs</div>
                    <button class="btn btn-secondary btn-small" onclick="window.dashboardApp.loadAllData()">🔄</button>
                </div>
                <div class="card-body">
                    ${this.renderRunsTable(runs)}
                </div>
            </div>
        `;
    }

    /**
     * RENDU: Dashboard - Analytics détaillé
     */
    renderAnalyticsDetail(container) {
        if (!container) return;
        // Use existing AnalyticsSection if available
        if (window.AnalyticsSection) {
            const section = new window.AnalyticsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Analytics non chargé</p>';
        }
    }

    /**
     * RENDU: Dashboard - Business Intel
     */
    renderBusinessIntelSection(container) {
        if (!container) return;
        if (window.BusinessIntelSection) {
            const section = new window.BusinessIntelSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Business Intelligence non chargé. Activez l\'add-on correspondant.</p>';
        }
    }

    /**
     * RENDU: Dashboard - Cost Tracking
     */
    renderCostTrackingSection(container) {
        if (!container) return;
        if (window.CostTrackingSection) {
            const section = new window.CostTrackingSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Cost Tracking non chargé. Activez l\'add-on correspondant.</p>';
        }
    }

    /**
     * RENDU: Dashboard - Reports
     */
    renderReportsSection(container) {
        if (!container) return;
        if (window.ReportsSection) {
            const section = new window.ReportsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Reports non chargé. Activez l\'add-on correspondant.</p>';
        }
    }

    /**
     * RENDU: Onglet Sites & Config
     */
    renderSitesConfig() {
        const currentSubTab = this.currentSubTab['sites-config'] || 'sites';
        this.renderSubSection('sites-config', currentSubTab);
    }

    /**
     * RENDU: Sites & Config - Liste des sites
     */
    renderSitesList(container) {
        if (!container) return;
        // Reuse existing sites rendering logic
        this._renderSitesContent(container);
    }

    _renderSitesContent(container) {
        if (!this.configViewState) {
            this.configViewState = { search: '', filter: 'all', category: 'all', viewMode: 'grid', selectedConfig: null };
        }
        const configs = this.data.configs || [];
        const state = this.configViewState;
        
        // Compter les configs par type
        const templateCount = configs.filter(c => c.name.startsWith('_')).length;
        const productionCount = configs.length - templateCount;
        
        container.innerHTML = `
            <div class="card" style="grid-column: 1 / -1;">
                <div class="card-header" style="flex-wrap: wrap; gap: 1rem;">
                    <div class="card-title">🌐 Configurations de Sites (${configs.length})</div>
                    <div class="config-toolbar-compact" style="display: flex; gap: 0.75rem; align-items: center; flex-wrap: wrap;">
                        <!-- Filtre type -->
                        <select class="form-select-small" onchange="window.dashboardApp.filterConfigs(this.value)" style="min-width: 150px;">
                            <option value="all" ${state.filter === 'all' ? 'selected' : ''}>📦 Tous (${configs.length})</option>
                            <option value="production" ${state.filter === 'production' ? 'selected' : ''}>🟢 Production (${productionCount})</option>
                            <option value="template" ${state.filter === 'template' ? 'selected' : ''}>📋 Templates (${templateCount})</option>
                        </select>
                        
                        <!-- Recherche -->
                        <input type="text" placeholder="🔍 Rechercher..." class="form-control" style="width: 180px;" 
                            oninput="window.dashboardApp.searchConfigs(this.value)" value="${state.search || ''}">
                        
                        <!-- Toggle Vue -->
                        <div class="view-toggle" style="display: flex; gap: 4px;">
                            <button class="btn-icon ${state.viewMode === 'grid' ? 'active' : ''}" 
                                    onclick="window.dashboardApp.setConfigsView('grid')" 
                                    data-tooltip="Vue grille" style="padding: 6px 8px;">
                                <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                    <rect x="1" y="1" width="6" height="6" rx="1"/>
                                    <rect x="9" y="1" width="6" height="6" rx="1"/>
                                    <rect x="1" y="9" width="6" height="6" rx="1"/>
                                    <rect x="9" y="9" width="6" height="6" rx="1"/>
                                </svg>
                            </button>
                            <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                    onclick="window.dashboardApp.setConfigsView('list')" 
                                    data-tooltip="Vue liste" style="padding: 6px 8px;">
                                <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                    <rect x="1" y="2" width="14" height="3" rx="1"/>
                                    <rect x="1" y="7" width="14" height="3" rx="1"/>
                                    <rect x="1" y="12" width="14" height="3" rx="1"/>
                                </svg>
                            </button>
                        </div>
                        
                        <!-- Actions rapides -->
                        <button class="btn btn-success btn-small" onclick="window.dashboardApp.openSiteRecorder()" data-tooltip="Enregistrer une session checkout">
                            🎬 Recorder
                        </button>
                        <button class="btn btn-warning btn-small" onclick="window.dashboardApp.openHybridCheckout()" data-tooltip="Checkout + Apprentissage auto" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); border: none;">
                            🔄 Hybride
                        </button>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.createNewConfig()">➕ Nouveau</button>
                    </div>
                </div>
                <div class="card-body">
                    <div id="configs-container" class="configs-container ${state.viewMode}-view">
                        ${configs.length === 0 ? '<p class="text-muted">Aucune configuration trouvée</p>' : 
                            this.renderConfigsContent(configs, state)}
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * RENDU: Sites & Config - Recorder
     */
    renderRecorderSection(container) {
        if (!container) return;
        if (window.RecorderSection) {
            // Reuse existing instance to avoid duplicate event listeners
            if (!this._recorderSection || this._recorderSection.container !== container) {
                this._recorderSection = new window.RecorderSection(container);
            }
            const section = this._recorderSection;
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Recorder non chargé</p>';
        }
    }

    /**
     * RENDU: Sites & Config - Outils (Diff, Lint, Test selectors)
     */
    renderConfigTools(container) {
        if (!container) return;
        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📊 Config Diff</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Comparer deux configurations</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openDiffSection()">Ouvrir Diff</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔍 Lint</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Analyser la qualité des configs</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openLintModal()">Ouvrir Lint</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎯 Test Sélecteurs</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Tester les sélecteurs CSS/XPath</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openTestSelectorsSection()">Ouvrir Test</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * RENDU: Sites & Config - Formulaires (Autocomplete, Cookie Consent, Mobile)
     */
    renderFormsConfig(container) {
        if (!container) return;
        
        // Charger les configs depuis localStorage ou défaut
        const formsConfig = this.loadFormsConfig();
        
        container.innerHTML = `
            <style>
                .forms-grid {
                    display: grid;
                    grid-template-columns: repeat(3, 1fr);
                    gap: 1.25rem;
                }
                @media (max-width: 1200px) {
                    .forms-grid { grid-template-columns: repeat(2, 1fr); }
                }
                @media (max-width: 768px) {
                    .forms-grid { grid-template-columns: 1fr; }
                }
                
                .form-card {
                    background: var(--card-bg, #1a1a2e);
                    border: 1px solid var(--border-color, #333);
                    border-radius: 12px;
                    overflow: hidden;
                    display: flex;
                    flex-direction: column;
                }
                
                .form-card-header {
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    padding: 1rem 1.25rem;
                    background: var(--bg-secondary, #252540);
                    border-bottom: 1px solid var(--border-color, #333);
                }
                
                .form-card-title {
                    display: flex;
                    align-items: center;
                    gap: 0.5rem;
                    font-weight: 600;
                    font-size: 1rem;
                }
                
                .form-card-title .icon {
                    font-size: 1.25rem;
                }
                
                /* Toggle Switch Style */
                .switch {
                    position: relative;
                    width: 48px;
                    height: 26px;
                }
                .switch input {
                    opacity: 0;
                    width: 0;
                    height: 0;
                }
                .switch .slider {
                    position: absolute;
                    cursor: pointer;
                    top: 0;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    background-color: #444;
                    transition: 0.3s;
                    border-radius: 26px;
                }
                .switch .slider:before {
                    position: absolute;
                    content: "";
                    height: 20px;
                    width: 20px;
                    left: 3px;
                    bottom: 3px;
                    background-color: white;
                    transition: 0.3s;
                    border-radius: 50%;
                }
                .switch input:checked + .slider {
                    background-color: #10b981;
                }
                .switch input:checked + .slider:before {
                    transform: translateX(22px);
                }
                
                .form-card-body {
                    padding: 1rem 1.25rem;
                    flex: 1;
                    display: flex;
                    flex-direction: column;
                }
                
                .form-card-desc {
                    font-size: 0.85rem;
                    color: var(--text-secondary, #888);
                    margin-bottom: 1rem;
                }
                
                .form-options-list {
                    display: flex;
                    flex-direction: column;
                    gap: 0.5rem;
                    flex: 1;
                }
                
                .form-option {
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    padding: 0.6rem 0.75rem;
                    background: var(--bg-tertiary, rgba(255,255,255,0.03));
                    border-radius: 8px;
                    transition: background 0.2s;
                }
                .form-option:hover {
                    background: var(--bg-hover, rgba(255,255,255,0.06));
                }
                
                .form-option-label {
                    font-size: 0.85rem;
                    color: var(--text-primary, #fff);
                }
                
                .form-option-hint {
                    font-size: 0.7rem;
                    color: var(--text-secondary, #888);
                    font-style: italic;
                    margin-top: 0.15rem;
                }
                
                .form-option-input {
                    display: flex;
                    flex-direction: column;
                    gap: 0.35rem;
                    padding: 0.6rem 0.75rem;
                    background: var(--bg-tertiary, rgba(255,255,255,0.03));
                    border-radius: 8px;
                }
                .form-option-input label {
                    font-size: 0.8rem;
                    color: var(--text-secondary, #888);
                }
                .form-option-input input,
                .form-option-input select {
                    padding: 0.4rem 0.6rem;
                    font-size: 0.85rem;
                    border-radius: 6px;
                    border: 1px solid var(--border-color, #444);
                    background: var(--bg-primary, #0f0f1a);
                    color: var(--text-primary, #fff);
                }
                
                /* Custom Checkbox Style */
                .custom-check {
                    position: relative;
                    width: 20px;
                    height: 20px;
                    cursor: pointer;
                }
                .custom-check input {
                    opacity: 0;
                    width: 0;
                    height: 0;
                }
                .custom-check .checkmark {
                    position: absolute;
                    top: 0;
                    left: 0;
                    width: 20px;
                    height: 20px;
                    background: var(--bg-secondary, #252540);
                    border: 2px solid var(--border-color, #444);
                    border-radius: 4px;
                    transition: all 0.2s;
                }
                .custom-check input:checked + .checkmark {
                    background: #3b82f6;
                    border-color: #3b82f6;
                }
                .custom-check .checkmark:after {
                    content: "";
                    position: absolute;
                    display: none;
                    left: 6px;
                    top: 2px;
                    width: 5px;
                    height: 10px;
                    border: solid white;
                    border-width: 0 2px 2px 0;
                    transform: rotate(45deg);
                }
                .custom-check input:checked + .checkmark:after {
                    display: block;
                }
                
                .form-card-footer {
                    padding: 0.75rem 1.25rem;
                    border-top: 1px solid var(--border-color, #333);
                }
                .form-card-footer .btn {
                    width: 100%;
                    padding: 0.6rem;
                    font-size: 0.85rem;
                }
            </style>
            
            <div class="forms-grid">
                <!-- Autocomplete -->
                <div class="form-card">
                    <div class="form-card-header">
                        <div class="form-card-title">
                            <span class="icon">✍️</span>
                            Autocomplete
                        </div>
                        <label class="switch">
                            <input type="checkbox" id="autocomplete-enabled" ${formsConfig.autocomplete.enabled ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                            <span class="slider"></span>
                        </label>
                    </div>
                    <div class="form-card-body">
                        <p class="form-card-desc">Remplissage automatique des champs de formulaire</p>
                        <div class="form-options-list">
                            <label class="form-option">
                                <span class="form-option-label">Remplir email</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="autocomplete-email" ${formsConfig.autocomplete.autoEmail ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <label class="form-option">
                                <span class="form-option-label">Remplir adresse</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="autocomplete-address" ${formsConfig.autocomplete.autoAddress ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <label class="form-option">
                                <span class="form-option-label">Remplir paiement</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="autocomplete-payment" ${formsConfig.autocomplete.autoPayment ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <div class="form-option-input">
                                <label>Délai (ms)</label>
                                <input type="number" id="autocomplete-delay" value="${formsConfig.autocomplete.delay || 100}" min="0" max="2000" step="50" onchange="window.dashboardApp.saveFormsConfig()">
                            </div>
                        </div>
                    </div>
                    <div class="form-card-footer">
                        <button class="btn btn-secondary" onclick="window.dashboardApp.openAutocompleteSection()">⚙️ Configuration avancée</button>
                    </div>
                </div>
                
                <!-- Cookie Consent -->
                <div class="form-card">
                    <div class="form-card-header">
                        <div class="form-card-title">
                            <span class="icon">🍪</span>
                            Cookie Consent
                        </div>
                        <label class="switch">
                            <input type="checkbox" id="cookie-enabled" ${formsConfig.cookies.enabled ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                            <span class="slider"></span>
                        </label>
                    </div>
                    <div class="form-card-body">
                        <p class="form-card-desc">Gestion automatique des bannières cookies GDPR</p>
                        <div class="form-options-list">
                            <label class="form-option">
                                <span class="form-option-label">Auto-accepter</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="cookie-auto-accept" ${formsConfig.cookies.autoAccept ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <div class="form-option" style="flex-direction: column; align-items: stretch;">
                                <div style="display: flex; justify-content: space-between; align-items: center;">
                                    <span class="form-option-label">Essentiels uniquement</span>
                                    <label class="custom-check">
                                        <input type="checkbox" id="cookie-essential-only" ${formsConfig.cookies.essentialOnly ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                        <span class="checkmark"></span>
                                    </label>
                                </div>
                                <span class="form-option-hint">Si non dispo, accepte tout</span>
                            </div>
                            <label class="form-option">
                                <span class="form-option-label">Détecter GDPR</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="cookie-gdpr-detect" ${formsConfig.cookies.gdprDetect ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <div class="form-option-input">
                                <label>Délai (ms)</label>
                                <input type="number" id="cookie-delay" value="${formsConfig.cookies.delay || 500}" min="0" max="5000" step="100" onchange="window.dashboardApp.saveFormsConfig()">
                            </div>
                        </div>
                    </div>
                    <div class="form-card-footer">
                        <button class="btn btn-secondary" onclick="window.dashboardApp.openCookieConsentSection()">⚙️ Règles par site</button>
                    </div>
                </div>
                
                <!-- Mobile Mode -->
                <div class="form-card">
                    <div class="form-card-header">
                        <div class="form-card-title">
                            <span class="icon">📱</span>
                            Mobile Mode
                        </div>
                        <label class="switch">
                            <input type="checkbox" id="mobile-enabled" ${formsConfig.mobile.enabled ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                            <span class="slider"></span>
                        </label>
                    </div>
                    <div class="form-card-body">
                        <p class="form-card-desc">Émulation mobile pour sites avec version dédiée</p>
                        <div class="form-options-list">
                            <div class="form-option-input">
                                <label>Device préféré</label>
                                <select id="mobile-device" onchange="window.dashboardApp.saveFormsConfig()">
                                    <option value="iphone-14" ${formsConfig.mobile.device === 'iphone-14' ? 'selected' : ''}>iPhone 14 Pro</option>
                                    <option value="iphone-12" ${formsConfig.mobile.device === 'iphone-12' ? 'selected' : ''}>iPhone 12</option>
                                    <option value="pixel-7" ${formsConfig.mobile.device === 'pixel-7' ? 'selected' : ''}>Pixel 7</option>
                                    <option value="samsung-s23" ${formsConfig.mobile.device === 'samsung-s23' ? 'selected' : ''}>Samsung S23</option>
                                    <option value="custom" ${formsConfig.mobile.device === 'custom' ? 'selected' : ''}>Personnalisé</option>
                                </select>
                            </div>
                            <label class="form-option">
                                <span class="form-option-label">Touch events</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="mobile-touch" ${formsConfig.mobile.touchEvents ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <label class="form-option">
                                <span class="form-option-label">User-Agent mobile</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="mobile-useragent" ${formsConfig.mobile.mobileUA ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                            <label class="form-option">
                                <span class="form-option-label">Viewport responsive</span>
                                <label class="custom-check">
                                    <input type="checkbox" id="mobile-viewport" ${formsConfig.mobile.responsiveViewport ? 'checked' : ''} onchange="window.dashboardApp.saveFormsConfig()">
                                    <span class="checkmark"></span>
                                </label>
                            </label>
                        </div>
                    </div>
                    <div class="form-card-footer">
                        <button class="btn btn-secondary" onclick="window.dashboardApp.openMobileSection()">⚙️ Sélecteurs avancés</button>
                    </div>
                </div>
            </div>
        `;
    }
    
    /**
     * Charger la config des formulaires
     */
    loadFormsConfig() {
        const saved = localStorage.getItem('SwiftFox_forms_config');
        const defaults = {
            autocomplete: {
                enabled: true,
                autoEmail: true,
                autoAddress: true,
                autoPayment: true,
                delay: 100
            },
            cookies: {
                enabled: true,
                autoAccept: true,
                essentialOnly: false,
                gdprDetect: true,
                delay: 500
            },
            mobile: {
                enabled: false,
                device: 'iphone-14',
                touchEvents: true,
                mobileUA: true,
                responsiveViewport: true
            }
        };
        
        if (saved) {
            try {
                return { ...defaults, ...JSON.parse(saved) };
            } catch (e) {
                return defaults;
            }
        }
        return defaults;
    }
    
    /**
     * Sauvegarder la config des formulaires
     */
    saveFormsConfig() {
        const config = {
            autocomplete: {
                enabled: document.getElementById('autocomplete-enabled')?.checked ?? true,
                autoEmail: document.getElementById('autocomplete-email')?.checked ?? true,
                autoAddress: document.getElementById('autocomplete-address')?.checked ?? true,
                autoPayment: document.getElementById('autocomplete-payment')?.checked ?? true,
                delay: parseInt(document.getElementById('autocomplete-delay')?.value) || 100
            },
            cookies: {
                enabled: document.getElementById('cookie-enabled')?.checked ?? true,
                autoAccept: document.getElementById('cookie-auto-accept')?.checked ?? true,
                essentialOnly: document.getElementById('cookie-essential-only')?.checked ?? false,
                gdprDetect: document.getElementById('cookie-gdpr-detect')?.checked ?? true,
                delay: parseInt(document.getElementById('cookie-delay')?.value) || 500
            },
            mobile: {
                enabled: document.getElementById('mobile-enabled')?.checked ?? false,
                device: document.getElementById('mobile-device')?.value || 'iphone-14',
                touchEvents: document.getElementById('mobile-touch')?.checked ?? true,
                mobileUA: document.getElementById('mobile-useragent')?.checked ?? true,
                responsiveViewport: document.getElementById('mobile-viewport')?.checked ?? true
            }
        };
        
        localStorage.setItem('SwiftFox_forms_config', JSON.stringify(config));
        this.showSuccess('Configuration sauvegardée');
    }

    /**
     * RENDU: Sites & Config - Paramètres dashboard
     */
    renderDashboardSettings(container) {
        if (!container) return;
        const t = (key) => i18n?.t(key) || key;
        const currentTheme = this.theme || 'dark';

        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🎨 ${t('settings.appearance')}</div>
                </div>
                <div class="card-body">
                    <div class="form-group">
                        <label>${t('settings.theme')}</label>
                        <select class="form-control" onchange="window.dashboardApp.setTheme(this.value)">
                            <option value="dark" ${currentTheme === 'dark' ? 'selected' : ''}>🌙 Dark</option>
                            <option value="light" ${currentTheme === 'light' ? 'selected' : ''}>☀️ Light</option>
                        </select>
                    </div>
                </div>
            </div>
            <div class="card" id="ai-settings-card">
                <div class="card-header">
                    <div class="card-title">🤖 Intelligence Artificielle</div>
                </div>
                <div class="card-body">
                    <p class="text-muted mb-2">Configure le provider IA pour la génération automatique de site_config.json</p>
                    <div class="form-group">
                        <label for="ai-provider">Provider</label>
                        <select id="ai-provider" class="form-control" onchange="window.dashboardApp.onAIProviderChange(this.value)">
                            <option value="none">-- Aucun --</option>
                            <option value="openai">OpenAI (GPT-4o)</option>
                            <option value="anthropic">Anthropic (Claude)</option>
                            <option value="google">Google (Gemini)</option>
                            <option value="mistral">Mistral AI</option>
                            <option value="ollama">Ollama (local)</option>
                        </select>
                    </div>
                    <div id="ai-api-key-group" class="form-group hidden">
                        <label for="ai-api-key">Clé API</label>
                        <div class="input-group">
                            <input type="password" id="ai-api-key" class="form-control" placeholder="sk-...">
                            <button type="button" class="btn btn-secondary btn-small" onclick="const i=document.getElementById('ai-api-key');i.type=i.type==='password'?'text':'password'">👁</button>
                        </div>
                        <small id="ai-api-key-status" class="form-help"></small>
                    </div>
                    <div id="ai-model-group" class="form-group hidden">
                        <label for="ai-model">Modèle</label>
                        <select id="ai-model" class="form-control"></select>
                    </div>
                    <div id="ai-base-url-group" class="form-group hidden">
                        <label for="ai-base-url">URL de base (Ollama)</label>
                        <input type="url" id="ai-base-url" class="form-control" placeholder="http://localhost:11434">
                    </div>
                    <div class="form-group">
                        <label class="checkbox-label">
                            <input type="checkbox" id="ai-sans-login" onchange="window.dashboardApp.onAISansLoginChange(this.checked)">
                            <span>Mode sans login (DuckDuckGo AI Chat)</span>
                        </label>
                        <small class="form-help">Utilise DuckDuckGo AI Chat sans clé API. Gratuit mais limité.</small>
                    </div>
                    <div id="ai-ddg-model-group" class="form-group hidden">
                        <label for="ai-ddg-model">Modèle DuckDuckGo</label>
                        <select id="ai-ddg-model" class="form-control">
                            <option value="gpt-4o-mini">GPT-4o Mini</option>
                            <option value="claude-3-haiku">Claude 3 Haiku</option>
                            <option value="meta-llama/Llama-3.3-70B-Instruct-Turbo">Llama 3.3 70B</option>
                            <option value="mistralai/Mixtral-8x7B-Instruct-v0.1">Mixtral 8x7B</option>
                        </select>
                    </div>
                    <div class="form-actions" style="margin-top:1rem;">
                        <button class="btn btn-secondary btn-small" id="btn-ai-test" onclick="window.dashboardApp.testAIConnection()">🔌 Tester la connexion</button>
                        <button class="btn btn-primary btn-small" id="btn-ai-save" onclick="window.dashboardApp.saveAIConfig()">💾 Sauvegarder</button>
                    </div>
                    <div id="ai-test-result" class="hidden" style="margin-top:0.75rem;padding:0.5rem;border-radius:6px;font-size:0.85rem;"></div>
                </div>
            </div>
        `;
        // Charger la config IA existante
        this.loadAIConfig();
    }

    async loadAIConfig() {
        try {
            const resp = await fetch('/api/ai/config');
            if (!resp.ok) return;
            const config = await resp.json();
            this._aiProviders = config.providers || {};
            const providerSel = document.getElementById('ai-provider');
            if (providerSel && config.provider && config.provider !== 'none') {
                providerSel.value = config.provider;
                this.onAIProviderChange(config.provider);
            }
            if (config.api_key_set) {
                const keyInput = document.getElementById('ai-api-key');
                if (keyInput) keyInput.placeholder = config.api_key_masked || 'Clé configurée';
                const keyStatus = document.getElementById('ai-api-key-status');
                if (keyStatus) { keyStatus.textContent = '✅ Clé API configurée'; keyStatus.style.color = 'var(--success)'; }
            }
            if (config.model) {
                setTimeout(() => {
                    const modelSel = document.getElementById('ai-model');
                    if (modelSel) modelSel.value = config.model;
                }, 100);
            }
            if (config.base_url) {
                const urlInput = document.getElementById('ai-base-url');
                if (urlInput) urlInput.value = config.base_url;
            }
            if (config.sans_login) {
                const cb = document.getElementById('ai-sans-login');
                if (cb) { cb.checked = true; this.onAISansLoginChange(true); }
                if (config.model) {
                    setTimeout(() => {
                        const ddgModel = document.getElementById('ai-ddg-model');
                        if (ddgModel) ddgModel.value = config.model;
                    }, 100);
                }
            }
        } catch (e) {
            console.error('[AI Config] Load failed:', e);
        }
    }

    onAIProviderChange(provider) {
        const keyGroup = document.getElementById('ai-api-key-group');
        const modelGroup = document.getElementById('ai-model-group');
        const urlGroup = document.getElementById('ai-base-url-group');
        const modelSel = document.getElementById('ai-model');

        if (provider === 'none' || !provider) {
            keyGroup?.classList.add('hidden');
            modelGroup?.classList.add('hidden');
            urlGroup?.classList.add('hidden');
            return;
        }

        keyGroup?.classList.remove('hidden');
        modelGroup?.classList.remove('hidden');
        urlGroup?.classList.toggle('hidden', provider !== 'ollama');
        if (provider === 'ollama') keyGroup?.classList.add('hidden');

        // Remplir les modèles
        if (modelSel && this._aiProviders && this._aiProviders[provider]) {
            const info = this._aiProviders[provider];
            modelSel.innerHTML = (info.models || []).map(m =>
                `<option value="${m}" ${m === info.default_model ? 'selected' : ''}>${m}</option>`
            ).join('');
        }
    }

    onAISansLoginChange(checked) {
        const ddgGroup = document.getElementById('ai-ddg-model-group');
        ddgGroup?.classList.toggle('hidden', !checked);
        if (checked) {
            // Désactiver le provider classique si sans-login coché
            const providerSel = document.getElementById('ai-provider');
            if (providerSel) providerSel.value = 'none';
            this.onAIProviderChange('none');
        }
    }

    async saveAIConfig() {
        const provider = document.getElementById('ai-provider')?.value || 'none';
        const apiKey = document.getElementById('ai-api-key')?.value || '';
        const model = document.getElementById('ai-model')?.value || '';
        const baseUrl = document.getElementById('ai-base-url')?.value || '';
        const sansLogin = document.getElementById('ai-sans-login')?.checked || false;
        const ddgModel = document.getElementById('ai-ddg-model')?.value || 'gpt-4o-mini';

        const payload = {
            provider,
            model: sansLogin ? ddgModel : model,
            base_url: baseUrl,
            sans_login: sansLogin
        };
        if (apiKey && !apiKey.startsWith('****')) payload.api_key = apiKey;

        const btn = document.getElementById('btn-ai-save');
        if (btn) { btn.disabled = true; btn.textContent = 'Sauvegarde...'; }
        try {
            const resp = await fetch('/api/ai/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const result = await resp.json();
            if (result.success) {
                window.notifications?.success('IA', 'Configuration sauvegardée');
            } else {
                throw new Error(result.error || 'Erreur');
            }
        } catch (e) {
            window.notifications?.error('IA', e.message);
        } finally {
            if (btn) { btn.disabled = false; btn.textContent = '💾 Sauvegarder'; }
        }
    }

    async testAIConnection() {
        const resultDiv = document.getElementById('ai-test-result');
        const btn = document.getElementById('btn-ai-test');
        if (resultDiv) { resultDiv.classList.remove('hidden'); resultDiv.style.background = 'var(--bg-tertiary)'; resultDiv.textContent = 'Test en cours...'; }
        if (btn) btn.disabled = true;
        try {
            const resp = await fetch('/api/ai/test', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });
            const result = await resp.json();
            if (result.success) {
                if (resultDiv) { resultDiv.style.background = 'var(--success-light)'; resultDiv.style.color = 'var(--success-dark)'; resultDiv.textContent = `✅ Connexion OK (${result.provider}) - Réponse: ${result.response}`; }
            } else {
                if (resultDiv) { resultDiv.style.background = 'var(--danger-light)'; resultDiv.style.color = 'var(--danger-dark)'; resultDiv.textContent = `❌ Erreur: ${result.error}`; }
            }
        } catch (e) {
            if (resultDiv) { resultDiv.style.background = 'var(--danger-light)'; resultDiv.style.color = 'var(--danger-dark)'; resultDiv.textContent = `❌ ${e.message}`; }
        } finally {
            if (btn) btn.disabled = false;
        }
    }

    /**
     * RENDU: Onglet Services
     */
    renderServices() {
        const currentSubTab = this.currentSubTab['services'] || 'proxies';
        this.renderSubSection('services', currentSubTab);
    }

    /**
     * RENDU: Services - Proxies
     */
    renderProxiesSection(container) {
        if (!container) return;
        if (window.ProxySection) {
            const section = new window.ProxySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Proxy non chargé. Activez l\'add-on addon-proxy.</p>';
        }
    }

    /**
     * RENDU: Services - CAPTCHA
     */
    renderCaptchaSection(container) {
        if (!container) return;
        if (window.CaptchaSection) {
            const section = new window.CaptchaSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module CAPTCHA non chargé. Activez l\'add-on addon-captcha.</p>';
        }
    }

    /**
     * RENDU: Services - Communications (Email, SMS, Notifications)
     */
    renderCommunicationsSection(container) {
        if (!container) return;
        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📧 Email</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Gestion emails de confirmation</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openEmailSection()">Gérer Emails</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📱 SMS</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Vérification SMS et OTP</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openSMSSection()">Gérer SMS</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔔 Notifications</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Telegram, Discord, webhooks</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openNotificationsSection()">Configurer</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * RENDU: Onglet Tests & Debug
     */
    renderTestsDebug() {
        const currentSubTab = this.currentSubTab['tests-debug'] || 'sandbox';
        this.renderSubSection('tests-debug', currentSubTab);
    }

    /**
     * RENDU: Tests & Debug - Sandbox
     */
    renderSandboxSection(container) {
        if (!container) return;
        if (window.SandboxSection) {
            const section = new window.SandboxSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Sandbox non chargé</p>';
        }
    }

    /**
     * RENDU: Tests & Debug - Logs
     */
    renderLogsSection(container) {
        if (!container) return;
        // Initialize LogViewer if available
        if (window.LogViewer && !this.logViewer) {
            this.logViewer = new LogViewer(container);
        } else if (this.logViewer) {
            this.logViewer.container = container;
            this.logViewer.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module LogViewer non chargé</p>';
        }
    }

    /**
     * RENDU: Tests & Debug - Errors
     */
    renderErrorsSection(container) {
        if (!container) return;
        if (window.ErrorsSection) {
            const section = new window.ErrorsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Error Analysis non chargé</p>';
        }
    }

    /**
     * RENDU: Tests & Debug - Media (Screenshots, Video)
     */
    renderMediaSection(container) {
        if (!container) return;
        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📸 Screenshots</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Galerie des captures d'écran</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openScreenshotsSection()">Voir Screenshots</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎥 Vidéos</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Enregistrements vidéo</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openVideoSection()">Voir Vidéos</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * RENDU: Tests & Debug - Security (Security, Audit)
     */
    renderSecuritySection(container) {
        if (!container) return;
        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔒 Sécurité</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Authentification et permissions</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openSecurityModalSection()">Gérer Sécurité</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Audit</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Logs d'audit et conformité</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openAuditSection()">Voir Audit</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🧪 Testing Suite</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Tests automatisés</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openTestingSection()">Lancer Tests</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * RENDU: Profiles - Liste des profils
     */
    renderProfilesList(container) {
        if (!container) return;
        // Initialize ProfilesTab if needed
        if (!this.profilesTab) {
            this.profilesTab = new ProfilesTab(this);
            window.profilesTab = this.profilesTab;
        }
        this.profilesTab.render(container);
    }

    /**
     * RENDU: Profiles - Manager avancé
     */
    renderProfilesManagerSection(container) {
        if (!container) return;
        if (window.ProfilesManagerSection) {
            const section = new window.ProfilesManagerSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Profiles Manager non chargé</p>';
        }
    }

    /**
     * RENDU: Profiles - Fingerprints
     */
    renderFingerprintSection(container) {
        if (!container) return;
        if (window.FingerprintSection) {
            const section = new window.FingerprintSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Fingerprint non chargé</p>';
        }
    }

    /**
     * RENDU: Checkout - Lancer
     */
    renderCheckoutLaunch(container) {
        if (!container) return;
        // Reuse existing checkout launch logic
        this._renderCheckoutContent(container);
    }

    _renderCheckoutContent(container) {
        const configs = this.data.configs || [];
        const profiles = this.data.profiles || [];
        const urls = this.data.urls || [];
        const proxies = this.data.proxies || [];
        
        container.innerHTML = `
            <div class="checkout-launcher">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">
                            <span style="font-size: 1.5rem;">🚀</span>
                            Lancer un Checkout
                        </div>
                    </div>
                    <div class="card-body">
                        
                        <!-- ═══════════ SECTION: ESSENTIEL (COMPACT) ═══════════ -->
                        <div class="checkout-essentials-grid">
                            <!-- URL Produit -->
                            <div class="form-group checkout-url-group">
                                <label style="display: flex; align-items: center; justify-content: space-between;">
                                    <span>📌 URL Produit</span>
                                    <div style="display: flex; gap: 0.5rem; align-items: center;">
                                        <label style="font-size: 0.75rem; display: flex; align-items: center; gap: 0.25rem;">
                                            <input type="radio" name="url-mode" value="select" checked onchange="window.dashboardApp.toggleUrlMode('select')"> urls.txt
                                        </label>
                                        <label style="font-size: 0.75rem; display: flex; align-items: center; gap: 0.25rem;">
                                            <input type="radio" name="url-mode" value="custom" onchange="window.dashboardApp.toggleUrlMode('custom')"> Perso
                                        </label>
                                        <button type="button" class="btn btn-secondary btn-xs" onclick="window.dashboardApp.openUrlsEditor()">✏️</button>
                                    </div>
                                </label>
                                <div id="url-select-container">
                                    <select id="checkout-url-select" class="form-control" onchange="window.dashboardApp.onUrlSelect()">
                                        <option value="">-- Sélectionner une URL --</option>
                                        ${urls.map((u, i) => {
                                            const isMulti = u.includes(',');
                                            const urlCount = isMulti ? u.split(',').length : 1;
                                            const displayUrl = isMulti 
                                                ? `🛒 ${urlCount} articles: ${this._truncateUrl(u.split(',')[0].trim(), 40)}...` 
                                                : this._truncateUrl(u, 70);
                                            return `<option value="${this._escapeHtml(u)}" title="${this._escapeHtml(u)}" ${isMulti ? 'style="color: #10b981; font-weight: 500;"' : ''}>${i + 1}. ${this._escapeHtml(displayUrl)}</option>`;
                                        }).join('')}
                                    </select>
                                    <div id="url-full-display" style="display: none; margin-top: 0.35rem; padding: 0.35rem 0.5rem; background: var(--bg-tertiary, rgba(255,255,255,0.05)); border-radius: 4px; border-left: 2px solid var(--primary-color, #3b82f6);">
                                        <p id="url-full-text" style="font-size: 0.75rem; color: var(--text-primary); margin: 0; word-break: break-all; font-family: monospace;"></p>
                                    </div>
                                    <p id="url-multi-info" style="display: none; font-size: 0.7rem; color: var(--color-success, #10b981); margin-top: 0.25rem;">🛒 Multi-articles</p>
                                </div>
                                <div id="url-custom-container" style="display: none;">
                                    <input type="text" id="checkout-url-custom" class="form-control" placeholder="https://..." oninput="window.dashboardApp.onUrlInput()">
                                </div>
                            </div>
                            
                            <!-- Config Site -->
                            <div class="form-group">
                                <label>⚙️ Config Site</label>
                                <select id="checkout-config" class="form-control" onchange="window.dashboardApp.onConfigChange()">
                                    <option value="auto" selected>🔍 Auto-détection</option>
                                    <option disabled>───────────</option>
                                    ${configs.map(c => `<option value="${c.name}" data-domain="${c.domain || ''}">${c.name}</option>`).join('')}
                                </select>
                                <p id="config-match-info" style="font-size: 0.65rem; margin-top: 0.15rem; color: var(--text-tertiary);">Auto selon URL</p>
                            </div>
                            
                            <!-- Profil -->
                            <div class="form-group">
                                <label>👤 Profil</label>
                                <select id="checkout-profile" class="form-control" onchange="window.dashboardApp.onProfileSelect()">
                                    <option value="">-- Sélectionner --</option>
                                    ${profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                                </select>
                            </div>
                            
                            <!-- Mode d'exécution inline -->
                            <div class="form-group">
                                <label>⚡ Mode</label>
                                <select id="checkout-exec-mode" class="form-control">
                                    <option value="normal">🖥️ Normal</option>
                                    <option value="headless">👻 Headless</option>
                                    <option value="test">🧪 Test</option>
                                </select>
                            </div>
                        </div>
                    
                        <!-- ═══════════ SECTIONS COLLAPSIBLES EN GRILLE ═══════════ -->
                        <div class="checkout-sections-grid">
                        
                        <!-- ═══════════ SECTION: CIBLAGE ARTICLE ═══════════ -->
                        <details class="checkout-section-collapsible">
                            <summary>🎯 Ciblage Article</summary>
                            <div class="checkout-section-content">
                                <div class="checkout-form-grid cols-3">
                                    <div class="form-group">
                                        <label>Taille / Variante</label>
                                        <input type="text" id="checkout-variant" class="form-control" placeholder="M, 42, Noir...">
                                    </div>
                                    <div class="form-group">
                                        <label>Tailles alternatives</label>
                                        <input type="text" id="checkout-variant-fallback" class="form-control" placeholder="L, S, 43...">
                                    </div>
                                    <div class="form-group">
                                        <label>Quantité</label>
                                        <input type="number" id="checkout-quantity" class="form-control" value="1" min="1" max="99">
                                    </div>
                                    <div class="form-group">
                                        <label>Prix min (€)</label>
                                        <input type="number" id="checkout-price-min" class="form-control" placeholder="0" min="0" step="0.01">
                                    </div>
                                    <div class="form-group">
                                        <label>Prix max (€)</label>
                                        <input type="number" id="checkout-price-max" class="form-control" placeholder="Illimité" min="0" step="0.01">
                                    </div>
                                    <div class="form-group">
                                        <label>SKU / ID</label>
                                        <input type="text" id="checkout-sku" class="form-control" placeholder="Optionnel">
                                    </div>
                                </div>
                                <label class="radio-card" style="margin-top: 0.75rem;">
                                    <input type="checkbox" id="checkout-check-stock">
                                    📦 Vérifier disponibilité avant checkout
                                </label>
                            </div>
                        </details>
                        
                        <!-- ═══════════ SECTION: LIVRAISON ═══════════ -->
                        <details class="checkout-section-collapsible">
                            <summary>🚚 Livraison</summary>
                            <div class="checkout-section-content">
                                <!-- Info profil - toujours visible -->
                                <div id="delivery-profile-info" style="padding: 0.5rem 0.75rem; background: rgba(59, 130, 246, 0.1); border-radius: 6px; margin-bottom: 0.75rem; font-size: 0.8rem;">
                                    <span style="color: #3b82f6;">ℹ️ <span id="delivery-info-text">Sélectionnez un profil pour charger l'adresse de livraison.</span></span>
                                </div>
                                
                                <!-- Adresse de livraison (lecture seule - vient du profil) -->
                                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; margin-bottom: 0.75rem;">
                                    <div class="form-group">
                                        <label>Prénom</label>
                                        <input type="text" id="delivery-firstname" class="form-control delivery-readonly" placeholder="—" readonly>
                                    </div>
                                    <div class="form-group">
                                        <label>Nom</label>
                                        <input type="text" id="delivery-lastname" class="form-control delivery-readonly" placeholder="—" readonly>
                                    </div>
                                </div>
                                <div class="form-group" style="margin-bottom: 0.5rem;">
                                    <label>Adresse</label>
                                    <input type="text" id="delivery-address" class="form-control delivery-readonly" placeholder="—" readonly>
                                </div>
                                <div class="form-group" style="margin-bottom: 0.5rem;">
                                    <label>Complément</label>
                                    <input type="text" id="delivery-address2" class="form-control delivery-readonly" placeholder="—" readonly>
                                </div>
                                <div style="display: grid; grid-template-columns: 1fr 2fr 1fr; gap: 0.5rem; margin-bottom: 0.75rem;">
                                    <div class="form-group">
                                        <label>Code postal</label>
                                        <input type="text" id="delivery-zip" class="form-control delivery-readonly" placeholder="—" readonly>
                                    </div>
                                    <div class="form-group">
                                        <label>Ville</label>
                                        <input type="text" id="delivery-city" class="form-control delivery-readonly" placeholder="—" readonly>
                                    </div>
                                    <div class="form-group">
                                        <label>Pays</label>
                                        <select id="delivery-country" class="form-control delivery-readonly" disabled>
                                            <option value="FR">France</option>
                                            <option value="BE">Belgique</option>
                                            <option value="CH">Suisse</option>
                                            <option value="LU">Luxembourg</option>
                                            <option value="DE">Allemagne</option>
                                            <option value="ES">Espagne</option>
                                            <option value="IT">Italie</option>
                                            <option value="UK">Royaume-Uni</option>
                                        </select>
                                    </div>
                                </div>
                                <div class="form-group" style="margin-bottom: 0.75rem;">
                                    <label>Téléphone</label>
                                    <input type="tel" id="delivery-phone" class="form-control delivery-readonly" placeholder="—" readonly>
                                </div>
                                
                                <hr style="border-color: var(--border-color); margin: 0.75rem 0;">
                                
                                <!-- Mode de livraison (modifiable) -->
                                <div class="form-group" style="margin-bottom: 0.75rem;">
                                    <label>Mode de livraison</label>
                                    <div style="display: flex; gap: 0.5rem; flex-wrap: wrap;">
                                        <label class="radio-card"><input type="radio" name="delivery-mode" value="domicile" checked onchange="window.dashboardApp.toggleDeliveryMode('domicile')"> 🏠 Domicile</label>
                                        <label class="radio-card"><input type="radio" name="delivery-mode" value="relais" onchange="window.dashboardApp.toggleDeliveryMode('relais')"> 📍 Relais</label>
                                        <label class="radio-card"><input type="radio" name="delivery-mode" value="express" onchange="window.dashboardApp.toggleDeliveryMode('express')"> ⚡ Express</label>
                                    </div>
                                </div>
                                <div id="relais-options" style="display: none; margin-bottom: 0.75rem;">
                                    <div class="form-group">
                                        <label>Point relais préféré</label>
                                        <select id="checkout-relais" class="form-control">
                                            <option value="auto">🎯 Automatique (plus proche)</option>
                                            <option value="mondial_relay">Mondial Relay</option>
                                            <option value="relais_colis">Relais Colis</option>
                                            <option value="locker">Locker / Consigne</option>
                                        </select>
                                    </div>
                                </div>
                                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem;">
                                    <div class="form-group">
                                        <label>Créneau préféré</label>
                                        <select id="checkout-delivery-slot" class="form-control">
                                            <option value="">Peu importe</option>
                                            <option value="morning">Matin</option>
                                            <option value="afternoon">Après-midi</option>
                                            <option value="evening">Soir</option>
                                            <option value="weekend">Week-end</option>
                                        </select>
                                    </div>
                                    <div class="form-group">
                                        <label>Assurance colis</label>
                                        <select id="checkout-insurance" class="form-control">
                                            <option value="none">Aucune</option>
                                            <option value="basic">Basique</option>
                                            <option value="premium">Premium</option>
                                        </select>
                                    </div>
                                </div>
                            </div>
                        </details>
                    
                    <!-- ═══════════ SECTION: PAIEMENT ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>💳 Paiement</summary>
                        <div class="checkout-section-content">
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
                                <div class="form-group">
                                    <label>Méthode</label>
                                    <select id="checkout-payment-method" class="form-control">
                                        <option value="card">💳 Carte bancaire</option>
                                        <option value="paypal">🅿️ PayPal</option>
                                        <option value="apple_pay">🍎 Apple Pay</option>
                                        <option value="google_pay">📱 Google Pay</option>
                                        <option value="klarna">💜 Klarna</option>
                                        <option value="afterpay">🟢 Afterpay</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Montant max (€)</label>
                                    <input type="number" id="checkout-max-amount" class="form-control" placeholder="Illimité" min="0" step="0.01">
                                </div>
                                <div class="form-group">
                                    <label>Carte secondaire (fallback)</label>
                                    <select id="checkout-card-fallback" class="form-control">
                                        <option value="">Aucune</option>
                                        ${profiles.filter(p => p.payment).map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Paiement fractionné</label>
                                    <select id="checkout-installments" class="form-control">
                                        <option value="1">Paiement unique</option>
                                        <option value="3">3x sans frais</option>
                                        <option value="4">4x sans frais</option>
                                        <option value="10">10x</option>
                                    </select>
                                </div>
                            </div>
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-top: 0.5rem;">
                                <div class="form-group">
                                    <label>Code promo</label>
                                    <input type="text" id="checkout-promo-code" class="form-control" placeholder="CODE2024">
                                </div>
                                <div class="form-group">
                                    <label>Points fidélité</label>
                                    <select id="checkout-loyalty" class="form-control">
                                        <option value="none">Ne pas utiliser</option>
                                        <option value="all">Utiliser tout</option>
                                        <option value="partial">Utiliser en partie</option>
                                    </select>
                                </div>
                            </div>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: PROXY & SÉCURITÉ ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>🔐 Proxy & Anti-Bot</summary>
                        <div class="checkout-section-content">
                            <label style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.75rem;">
                                <input type="checkbox" id="checkout-use-proxy" onchange="window.dashboardApp.toggleProxyOptions()">
                                🌐 Utiliser un proxy
                            </label>
                            <div id="proxy-options" style="display: none; margin-bottom: 0.75rem;">
                                <div class="form-group">
                                    <label>Sélection proxy</label>
                                    <select id="checkout-proxy" class="form-control">
                                        <option value="auto">🔄 Rotation automatique</option>
                                        <option value="random">🎲 Aléatoire</option>
                                        <option value="sticky">📌 Sticky (même IP)</option>
                                        ${proxies.map(p => `<option value="${p.id || p.host}">${p.host}:${p.port} ${p.country ? '(' + p.country + ')' : ''}</option>`).join('')}
                                    </select>
                                </div>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-proxy-rotate-retry">
                                    🔄 Changer de proxy à chaque retry
                                </label>
                            </div>
                            
                            <div class="form-group">
                                <label>Résolution CAPTCHA</label>
                                <select id="checkout-captcha-mode" class="form-control">
                                    <option value="auto">🤖 Automatique (service)</option>
                                    <option value="manual">👆 Manuel (pause)</option>
                                    <option value="2captcha">2Captcha</option>
                                    <option value="anticaptcha">Anti-Captcha</option>
                                    <option value="capmonster">CapMonster</option>
                                    <option value="skip">⏭️ Ignorer</option>
                                </select>
                            </div>
                            
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-top: 0.5rem;">
                                <div class="form-group">
                                    <label>Délais aléatoires</label>
                                    <select id="checkout-random-delays" class="form-control">
                                        <option value="none">Désactivé</option>
                                        <option value="low">Faible (0.5-1s)</option>
                                        <option value="medium" selected>Moyen (1-3s)</option>
                                        <option value="high">Élevé (2-5s)</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>User-Agent</label>
                                    <select id="checkout-user-agent" class="form-control">
                                        <option value="auto">Auto (profil)</option>
                                        <option value="chrome">Chrome récent</option>
                                        <option value="firefox">Firefox récent</option>
                                        <option value="safari">Safari</option>
                                        <option value="mobile">Mobile</option>
                                    </select>
                                </div>
                            </div>
                            
                            <label style="display: flex; align-items: center; gap: 0.5rem; margin-top: 0.5rem;">
                                <input type="checkbox" id="checkout-human-behavior" checked>
                                🖱️ Simulation comportement humain (mouvements souris)
                            </label>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: TIMING ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>⏱️ Timing & Scheduling</summary>
                        <div class="checkout-section-content">
                            <div class="form-group">
                                <label>Lancement</label>
                                <select id="checkout-launch-mode" class="form-control" onchange="window.dashboardApp.toggleScheduleOptions()">
                                    <option value="now">▶️ Immédiat</option>
                                    <option value="delay">⏳ Après un délai</option>
                                    <option value="scheduled">📅 Date/heure précise</option>
                                    <option value="restock">📦 Attendre restock</option>
                                </select>
                            </div>
                            <div id="schedule-delay-options" style="display: none;">
                                <div class="form-group">
                                    <label>Délai (minutes)</label>
                                    <input type="number" id="checkout-delay-minutes" class="form-control" value="5" min="1" max="1440">
                                </div>
                            </div>
                            <div id="schedule-datetime-options" style="display: none;">
                                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
                                    <div class="form-group">
                                        <label>Date</label>
                                        <input type="date" id="checkout-schedule-date" class="form-control">
                                    </div>
                                    <div class="form-group">
                                        <label>Heure</label>
                                        <input type="time" id="checkout-schedule-time" class="form-control">
                                    </div>
                                </div>
                            </div>
                            <div id="schedule-restock-options" style="display: none;">
                                <div class="form-group">
                                    <label>Intervalle de vérification (secondes)</label>
                                    <input type="number" id="checkout-restock-interval" class="form-control" value="30" min="5" max="300">
                                </div>
                            </div>
                            
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-top: 0.75rem;">
                                <div class="form-group">
                                    <label>Timeout global (sec)</label>
                                    <input type="number" id="checkout-timeout" class="form-control" value="300" min="60" max="900">
                                </div>
                                <div class="form-group">
                                    <label>Timeout par phase (sec)</label>
                                    <input type="number" id="checkout-phase-timeout" class="form-control" value="60" min="10" max="180">
                                </div>
                            </div>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: RETRY & RECOVERY ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>🔄 Retry & Recovery</summary>
                        <div class="checkout-section-content">
                            <label style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 0.75rem;">
                                <input type="checkbox" id="checkout-auto-retry">
                                🔄 Activer le retry automatique
                            </label>
                            <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 0.75rem;">
                                <div class="form-group">
                                    <label>Max tentatives</label>
                                    <input type="number" id="checkout-retry-max" class="form-control" value="3" min="1" max="10">
                                </div>
                                <div class="form-group">
                                    <label>Délai entre retries (sec)</label>
                                    <input type="number" id="checkout-retry-delay" class="form-control" value="10" min="1" max="120">
                                </div>
                                <div class="form-group">
                                    <label>Backoff</label>
                                    <select id="checkout-retry-backoff" class="form-control">
                                        <option value="none">Constant</option>
                                        <option value="linear">Linéaire</option>
                                        <option value="exponential" selected>Exponentiel</option>
                                    </select>
                                </div>
                            </div>
                            <label style="display: flex; align-items: center; gap: 0.5rem; margin-top: 0.5rem;">
                                <input type="checkbox" id="checkout-retry-change-profile">
                                👤 Changer de profil si échec
                            </label>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: SESSION & DONNÉES ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>💾 Session & Données</summary>
                        <div class="checkout-section-content">
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-reuse-cookies" checked>
                                    🍪 Réutiliser cookies existants
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-save-cookies" checked>
                                    💾 Sauvegarder cookies après
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-incognito">
                                    🕵️ Mode incognito
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-prefill-session">
                                    📝 Pré-remplir depuis session précédente
                                </label>
                            </div>
                            <div class="form-group" style="margin-top: 0.75rem;">
                                <label>Fingerprint</label>
                                <select id="checkout-fingerprint" class="form-control">
                                    <option value="auto">Auto (depuis profil)</option>
                                    <option value="random">Aléatoire</option>
                                    <option value="consistent">Consistant (même profil = même FP)</option>
                                </select>
                            </div>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: NOTIFICATIONS ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>📧 Notifications</summary>
                        <div class="checkout-section-content">
                            <p style="font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 0.75rem;">Recevoir une notification quand le checkout...</p>
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem;">
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="notify-success" checked>
                                    ✅ Réussi
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="notify-failure" checked>
                                    ❌ Échoué
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="notify-captcha">
                                    🤖 CAPTCHA détecté
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="notify-oos">
                                    📦 Out of stock
                                </label>
                            </div>
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem; margin-top: 0.75rem;">
                                <div class="form-group">
                                    <label>Canal</label>
                                    <select id="checkout-notify-channel" class="form-control">
                                        <option value="none">Aucun</option>
                                        <option value="desktop">🖥️ Desktop</option>
                                        <option value="discord">💬 Discord Webhook</option>
                                        <option value="telegram">📱 Telegram</option>
                                        <option value="email">📧 Email</option>
                                        <option value="sms">📲 SMS</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Webhook URL</label>
                                    <input type="text" id="checkout-webhook-url" class="form-control" placeholder="https://...">
                                </div>
                            </div>
                            <label style="display: flex; align-items: center; gap: 0.5rem; margin-top: 0.5rem;">
                                <input type="checkbox" id="notify-sound">
                                🔊 Son d'alerte
                            </label>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: LOGGING & DEBUG ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>📊 Logging & Debug</summary>
                        <div class="checkout-section-content">
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
                                <div class="form-group">
                                    <label>Niveau de log</label>
                                    <select id="checkout-log-level" class="form-control">
                                        <option value="minimal">Minimal</option>
                                        <option value="normal" selected>Normal</option>
                                        <option value="verbose">Verbose</option>
                                        <option value="debug">Debug</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Vitesse de frappe</label>
                                    <select id="checkout-typing-speed" class="form-control">
                                        <option value="instant">Instantané</option>
                                        <option value="fast">Rapide</option>
                                        <option value="normal" selected>Normal</option>
                                        <option value="slow">Lent</option>
                                        <option value="human">Humain</option>
                                    </select>
                                </div>
                            </div>
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.5rem; margin-top: 0.5rem;">
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-screenshots" checked>
                                    📸 Screenshots
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-record-video">
                                    🎬 Enregistrer vidéo
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-har-capture">
                                    🌐 HAR network capture
                                </label>
                                <label style="display: flex; align-items: center; gap: 0.5rem;">
                                    <input type="checkbox" id="checkout-console-logs">
                                    💻 Console browser logs
                                </label>
                            </div>
                        </div>
                    </details>
                    
                    <!-- ═══════════ SECTION: MULTI-INSTANCE ═══════════ -->
                    <details class="checkout-section-collapsible">
                        <summary>🎮 Multi-Instance & Queue</summary>
                        <div class="checkout-section-content">
                            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 0.75rem;">
                                <div class="form-group">
                                    <label>Priorité</label>
                                    <select id="checkout-priority" class="form-control">
                                        <option value="low">🔽 Basse</option>
                                        <option value="normal" selected>➡️ Normale</option>
                                        <option value="high">🔼 Haute</option>
                                        <option value="urgent">⚡ Urgente</option>
                                    </select>
                                </div>
                                <div class="form-group">
                                    <label>Tag / Label</label>
                                    <input type="text" id="checkout-tag" class="form-control" placeholder="Ex: drop-nike, promo...">
                                </div>
                                <div class="form-group">
                                    <label>Limite simultanée par site</label>
                                    <input type="number" id="checkout-site-limit" class="form-control" value="1" min="1" max="10">
                                </div>
                                <div class="form-group">
                                    <label>Dépendance (attendre)</label>
                                    <select id="checkout-dependency" class="form-control">
                                        <option value="">Aucune</option>
                                        <option value="previous">Checkout précédent</option>
                                    </select>
                                </div>
                            </div>
                        </div>
                    </details>
                    
                        </div><!-- /checkout-sections-grid -->
                    
                        <!-- ═══════════ BOUTON LANCER ═══════════ -->
                        <button class="checkout-launch-btn" onclick="window.dashboardApp.launchCheckout()">
                            <span style="font-size: 1.25rem;">🚀</span>
                            Lancer le Checkout
                        </button>
                    </div>
                </div>
            </div>
            
            <style>
                /* Grille compacte pour les essentiels */
                .checkout-essentials-grid {
                    display: grid;
                    grid-template-columns: 2fr 1fr 1fr 1fr;
                    gap: 1rem;
                    margin-bottom: 1rem;
                    padding: 1rem;
                    background: var(--bg-secondary, #1a1a2e);
                    border-radius: 10px;
                    border: 1px solid var(--border-color, #333);
                }
                .checkout-essentials-grid .form-group {
                    margin-bottom: 0;
                }
                .checkout-essentials-grid label {
                    font-size: 0.8rem;
                    font-weight: 500;
                    margin-bottom: 0.35rem;
                    display: block;
                }
                .checkout-url-group {
                    grid-column: span 1;
                }
                .btn-xs {
                    font-size: 0.7rem !important;
                    padding: 0.15rem 0.4rem !important;
                }
                
                /* Grille 2 colonnes pour les sections */
                .checkout-sections-grid {
                    display: grid;
                    grid-template-columns: 1fr 1fr;
                    gap: 0.75rem;
                    margin-bottom: 1rem;
                }
                
                .checkout-section-collapsible {
                    border: 1px solid var(--border-color, #333);
                    border-radius: 8px;
                    overflow: hidden;
                    margin: 0 !important;
                }
                .checkout-section-collapsible summary {
                    padding: 0.5rem 0.75rem;
                    background: var(--bg-secondary, #1a1a2e);
                    cursor: pointer;
                    font-weight: 500;
                    font-size: 0.85rem;
                    user-select: none;
                }
                .checkout-section-collapsible summary:hover {
                    background: var(--bg-tertiary, #252540);
                }
                .checkout-section-content {
                    padding: 0.75rem;
                    background: var(--bg-primary, #0f0f1a);
                    font-size: 0.85rem;
                }
                .checkout-section-content .form-group {
                    margin-bottom: 0.5rem;
                }
                .checkout-section-content label {
                    font-size: 0.8rem;
                }
                
                .radio-card {
                    display: flex;
                    flex-direction: column;
                    align-items: center;
                    gap: 0.25rem;
                    padding: 0.5rem;
                    border: 1px solid var(--border-color, #333);
                    border-radius: 6px;
                    cursor: pointer;
                    text-align: center;
                    transition: all 0.2s;
                    font-size: 0.85rem;
                }
                .radio-card:hover {
                    border-color: var(--color-primary, #6366f1);
                }
                .radio-card:has(input:checked) {
                    border-color: var(--color-primary, #6366f1);
                    background: rgba(99, 102, 241, 0.1);
                }
                .radio-card input {
                    margin-bottom: 0.15rem;
                }
                
                .checkout-launch-btn {
                    width: 100%;
                    padding: 0.875rem 1.5rem;
                    font-size: 1rem;
                }
                
                @media (max-width: 1200px) {
                    .checkout-essentials-grid {
                        grid-template-columns: 1fr 1fr;
                    }
                    .checkout-url-group {
                        grid-column: span 2;
                    }
                }
                
                @media (max-width: 900px) {
                    .checkout-sections-grid {
                        grid-template-columns: 1fr;
                    }
                }
                
                @media (max-width: 768px) {
                    .checkout-essentials-grid {
                        grid-template-columns: 1fr;
                    }
                    .checkout-url-group {
                        grid-column: span 1;
                    }
                }
            </style>
        `;
        
        // Synchroniser l'ouverture des sections collapsibles (paires)
        setTimeout(() => {
            this._initCollapsibleSync();
        }, 100);
    }
    
    /**
     * Synchronise l'ouverture des sections collapsibles par paires
     */
    _initCollapsibleSync() {
        const grid = document.querySelector('.checkout-sections-grid');
        if (!grid) return;
        
        const sections = grid.querySelectorAll('.checkout-section-collapsible');
        
        sections.forEach((section, index) => {
            section.addEventListener('toggle', (e) => {
                // Trouver la section voisine (paire: 0-1, 2-3, 4-5, etc.)
                const pairIndex = index % 2 === 0 ? index + 1 : index - 1;
                const pairSection = sections[pairIndex];
                
                if (pairSection && section.open !== pairSection.open) {
                    // Synchroniser l'état (ouvrir ou fermer ensemble)
                    if (section.open) {
                        pairSection.setAttribute('open', '');
                    } else {
                        pairSection.removeAttribute('open');
                    }
                }
            });
        });
    }
    
    /**
     * Toggle entre sélection URL et URL personnalisée
     */
    toggleUrlMode(mode) {
        const selectContainer = document.getElementById('url-select-container');
        const customContainer = document.getElementById('url-custom-container');
        
        if (mode === 'select') {
            selectContainer.style.display = 'block';
            customContainer.style.display = 'none';
            // Déclencher la détection auto si une URL est sélectionnée
            this.onUrlSelect();
        } else {
            selectContainer.style.display = 'none';
            customContainer.style.display = 'block';
            // Déclencher la détection auto si une URL est entrée
            this.onUrlInput();
        }
    }
    
    /**
     * Quand une URL est sélectionnée depuis le dropdown
     */
    onUrlSelect() {
        const select = document.getElementById('checkout-url-select');
        const multiInfo = document.getElementById('url-multi-info');
        const urlFullDisplay = document.getElementById('url-full-display');
        const urlFullText = document.getElementById('url-full-text');
        
        if (select && select.value) {
            // Afficher l'URL complète
            if (urlFullDisplay && urlFullText) {
                urlFullDisplay.style.display = 'block';
                urlFullText.textContent = select.value;
            }
            
            // Détecter si c'est une URL multi-articles
            const isMulti = select.value.includes(',');
            if (multiInfo) {
                multiInfo.style.display = isMulti ? 'block' : 'none';
                if (isMulti) {
                    const count = select.value.split(',').length;
                    multiInfo.textContent = `🛒 Commande multi-articles détectée (${count} articles)`;
                }
            }
            
            // Auto-détecter la config (utiliser la première URL si multi)
            const firstUrl = select.value.split(',')[0].trim();
            this._autoDetectConfig(firstUrl);
        } else {
            if (multiInfo) multiInfo.style.display = 'none';
            if (urlFullDisplay) urlFullDisplay.style.display = 'none';
        }
    }
    
    /**
     * Quand une URL personnalisée est entrée
     */
    onUrlInput() {
        const input = document.getElementById('checkout-url-custom');
        if (input && input.value) {
            this._autoDetectConfig(input.value);
        }
    }
    
    /**
     * Auto-détecte la config site basée sur l'URL
     */
    _autoDetectConfig(url) {
        const configSelect = document.getElementById('checkout-config');
        const autoBadge = document.getElementById('config-auto-badge');
        const matchInfo = document.getElementById('config-match-info');
        
        if (!configSelect || !url) return;
        
        // Si on est en mode auto, on cherche la config mais on ne change pas la sélection
        const isAutoMode = configSelect.value === 'auto';
        
        try {
            const urlObj = new URL(url);
            const domain = urlObj.hostname.replace(/^www\./, '');
            
            // Chercher une config qui match le domaine
            let matchedConfig = null;
            let matchedOption = null;
            
            for (const option of configSelect.options) {
                if (option.value === 'auto' || option.value === '') continue;
                
                const configDomain = option.dataset.domain || '';
                const configName = option.value.toLowerCase();
                
                if (configDomain && domain.includes(configDomain.replace(/^www\./, ''))) {
                    matchedConfig = option.value;
                    matchedOption = option;
                    break;
                }
                // Fallback: match par nom de config
                if (domain.includes(configName) || configName.includes(domain.split('.')[0])) {
                    matchedConfig = option.value;
                    matchedOption = option;
                    break;
                }
            }
            
            if (matchedConfig) {
                // Si pas en mode auto, sélectionner la config trouvée
                if (!isAutoMode && matchedOption) {
                    matchedOption.selected = true;
                }
                
                if (autoBadge) autoBadge.style.display = 'inline';
                if (matchInfo) {
                    matchInfo.innerHTML = `✅ <strong>${matchedConfig}</strong> sera utilisée pour <em>${domain}</em>`;
                    matchInfo.style.display = 'block';
                    matchInfo.style.color = 'var(--color-success, #10b981)';
                }
                
                // Stocker la config détectée pour le lancement
                this._detectedConfig = matchedConfig;
            } else {
                this._detectedConfig = null;
                if (autoBadge) autoBadge.style.display = 'none';
                if (matchInfo) {
                    matchInfo.innerHTML = `⚠️ Aucune configuration trouvée pour <em>${domain}</em> — <a href="#sites-config" style="color: var(--color-primary);">Créer une config</a>`;
                    matchInfo.style.display = 'block';
                    matchInfo.style.color = 'var(--color-warning, #f59e0b)';
                }
            }
        } catch (e) {
            // URL invalide
            this._detectedConfig = null;
            if (autoBadge) autoBadge.style.display = 'none';
            if (matchInfo) {
                matchInfo.textContent = '💡 La configuration sera détectée automatiquement selon l\'URL du produit';
                matchInfo.style.display = 'block';
                matchInfo.style.color = 'var(--text-secondary)';
            }
        }
    }
    
    /**
     * Quand la config est changée manuellement
     */
    onConfigChange() {
        const autoBadge = document.getElementById('config-auto-badge');
        const matchInfo = document.getElementById('config-match-info');
        if (autoBadge) autoBadge.style.display = 'none';
        if (matchInfo) matchInfo.style.display = 'none';
    }
    
    /**
     * Quand un profil est sélectionné - pré-remplir les infos de livraison
     */
    onProfileSelect() {
        const profileName = document.getElementById('checkout-profile')?.value;
        const infoText = document.getElementById('delivery-info-text');
        
        // Fonction helper pour vider un champ
        const clearField = (id) => {
            const el = document.getElementById(id);
            if (el) el.value = '';
        };
        
        if (!profileName) {
            // Aucun profil sélectionné - vider les champs et afficher message
            if (infoText) infoText.textContent = 'Sélectionnez un profil pour charger l\'adresse de livraison.';
            clearField('delivery-firstname');
            clearField('delivery-lastname');
            clearField('delivery-address');
            clearField('delivery-address2');
            clearField('delivery-zip');
            clearField('delivery-city');
            clearField('delivery-phone');
            const countryEl = document.getElementById('delivery-country');
            if (countryEl) countryEl.value = 'FR';
            return;
        }
        
        // Trouver le profil dans les données
        const profile = (this.data.profiles || []).find(p => p.name === profileName);
        
        if (!profile) {
            console.warn('[checkout] Profil non trouvé:', profileName);
            if (infoText) infoText.textContent = 'Profil non trouvé.';
            return;
        }
        
        // Mettre à jour le texte d'info
        if (infoText) infoText.textContent = `Adresse chargée depuis "${profileName}" (non modifiable ici).`;
        
        // Pré-remplir les champs de livraison
        const shipping = profile.shipping || profile.address || profile;
        
        // Nom / Prénom
        const firstname = shipping.first_name || shipping.firstname || shipping.prenom || profile.first_name || profile.firstname || '';
        const lastname = shipping.last_name || shipping.lastname || shipping.nom || profile.last_name || profile.lastname || '';
        
        if (document.getElementById('delivery-firstname')) {
            document.getElementById('delivery-firstname').value = firstname;
        }
        if (document.getElementById('delivery-lastname')) {
            document.getElementById('delivery-lastname').value = lastname;
        }
        
        // Adresse
        const address = shipping.address || shipping.street || shipping.adresse || '';
        const address2 = shipping.address2 || shipping.complement || shipping.apt || '';
        
        if (document.getElementById('delivery-address')) {
            document.getElementById('delivery-address').value = address;
        }
        if (document.getElementById('delivery-address2')) {
            document.getElementById('delivery-address2').value = address2;
        }
        
        // Ville / Code postal / Pays
        const city = shipping.city || shipping.ville || '';
        const zip = shipping.zip || shipping.postal_code || shipping.code_postal || '';
        const country = shipping.country || shipping.pays || 'FR';
        
        if (document.getElementById('delivery-city')) {
            document.getElementById('delivery-city').value = city;
        }
        if (document.getElementById('delivery-zip')) {
            document.getElementById('delivery-zip').value = zip;
        }
        if (document.getElementById('delivery-country')) {
            document.getElementById('delivery-country').value = country;
        }
        
        // Téléphone
        const phone = shipping.phone || shipping.telephone || shipping.tel || profile.phone || '';
        if (document.getElementById('delivery-phone')) {
            document.getElementById('delivery-phone').value = phone;
        }
        
        // Ouvrir automatiquement la section Livraison pour montrer les données
        const allDetails = document.querySelectorAll('.checkout-section-collapsible');
        allDetails.forEach(d => {
            if (d.querySelector('summary')?.textContent?.includes('Livraison')) {
                d.setAttribute('open', 'true');
            }
        });
        
        this.showSuccess(`Adresse de livraison chargée depuis "${profileName}"`);
    }
    
    /**
     * Toggle entre livraison domicile et point relais
     */
    toggleDeliveryMode(mode) {
        const relaisOptions = document.getElementById('relais-options');
        if (relaisOptions) {
            relaisOptions.style.display = mode === 'relais' ? 'block' : 'none';
        }
    }
    
    /**
     * Toggle options proxy
     */
    toggleProxyOptions() {
        const checkbox = document.getElementById('checkout-use-proxy');
        const options = document.getElementById('proxy-options');
        if (options && checkbox) {
            options.style.display = checkbox.checked ? 'block' : 'none';
        }
    }
    
    /**
     * Toggle options de scheduling
     */
    toggleScheduleOptions() {
        const mode = document.getElementById('checkout-launch-mode')?.value;
        const delayOptions = document.getElementById('schedule-delay-options');
        const datetimeOptions = document.getElementById('schedule-datetime-options');
        const restockOptions = document.getElementById('schedule-restock-options');
        
        if (delayOptions) delayOptions.style.display = mode === 'delay' ? 'block' : 'none';
        if (datetimeOptions) datetimeOptions.style.display = mode === 'scheduled' ? 'block' : 'none';
        if (restockOptions) restockOptions.style.display = mode === 'restock' ? 'block' : 'none';
    }
    
    /**
     * Ouvre l'éditeur d'URLs
     */
    openUrlsEditor() {
        const urls = this.data.urls || [];
        
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'urls-editor-modal';
        modal.style.cssText = 'display: flex; position: fixed; inset: 0; z-index: 9999; align-items: center; justify-content: center;';
        modal.innerHTML = `
            <div class="modal-backdrop" style="position: absolute; inset: 0; background: rgba(0,0,0,0.7);" onclick="window.dashboardApp.closeUrlsEditor()"></div>
            <div class="modal-content" style="position: relative; background: var(--bg-primary, #1a1a2e); border-radius: 12px; width: 90%; max-width: 700px; max-height: 80vh; display: flex; flex-direction: column;">
                <div class="modal-header" style="padding: 1rem 1.5rem; border-bottom: 1px solid var(--border-color, #333); display: flex; justify-content: space-between; align-items: center;">
                    <h3 style="margin: 0;">📝 Gérer urls.txt</h3>
                    <button class="btn-icon" onclick="window.dashboardApp.closeUrlsEditor()" style="background: none; border: none; font-size: 1.5rem; cursor: pointer;">✕</button>
                </div>
                <div class="modal-body" style="padding: 1rem 1.5rem; overflow-y: auto; flex: 1;">
                    <div style="margin-bottom: 1rem;">
                        <p style="font-size: 0.85rem; color: var(--text-secondary); margin-bottom: 0.5rem;">
                            💡 <strong>Astuce :</strong> Séparer plusieurs URLs par une virgule sur la même ligne = achat multi-articles dans la même commande
                        </p>
                    </div>
                    
                    <!-- Liste des URLs existantes -->
                    <div id="urls-list" style="display: flex; flex-direction: column; gap: 0.5rem; margin-bottom: 1rem;">
                        ${urls.length === 0 ? '<p style="color: var(--text-secondary); text-align: center; padding: 2rem;">Aucune URL. Ajoutez-en ci-dessous.</p>' : ''}
                        ${urls.map((u, i) => {
                            const isMulti = u.includes(',');
                            return `
                                <div class="url-item" style="display: flex; gap: 0.5rem; align-items: center; padding: 0.5rem; background: var(--bg-secondary, #252540); border-radius: 6px;">
                                    <span style="color: var(--text-secondary); width: 30px;">${i + 1}.</span>
                                    ${isMulti ? '<span title="Multi-articles" style="color: #10b981;">🛒</span>' : ''}
                                    <input type="text" class="form-control url-edit-input" data-index="${i}" value="${this._escapeHtml(u)}" style="flex: 1; font-size: 0.85rem;">
                                    <button class="btn-icon" onclick="window.dashboardApp.removeUrl(${i})" style="color: #ef4444; background: none; border: none; cursor: pointer;" title="Supprimer">🗑️</button>
                                </div>
                            `;
                        }).join('')}
                    </div>
                    
                    <!-- Ajouter une nouvelle URL -->
                    <div style="display: flex; gap: 0.5rem; padding-top: 1rem; border-top: 1px solid var(--border-color, #333);">
                        <input type="text" id="new-url-input" class="form-control" placeholder="https://... (ou plusieurs séparées par virgule)" style="flex: 1;">
                        <button class="btn btn-primary" onclick="window.dashboardApp.addUrl()">➕ Ajouter</button>
                    </div>
                </div>
                <div class="modal-footer" style="padding: 1rem 1.5rem; border-top: 1px solid var(--border-color, #333); display: flex; justify-content: flex-end; gap: 0.5rem;">
                    <button class="btn btn-secondary" onclick="window.dashboardApp.closeUrlsEditor()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.dashboardApp.saveUrls()">💾 Sauvegarder</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        
        // Focus sur le champ d'ajout
        setTimeout(() => document.getElementById('new-url-input')?.focus(), 100);
    }
    
    /**
     * Ferme l'éditeur d'URLs
     */
    closeUrlsEditor() {
        document.getElementById('urls-editor-modal')?.remove();
    }
    
    /**
     * Ajoute une URL à la liste
     */
    addUrl() {
        const input = document.getElementById('new-url-input');
        const url = input?.value.trim();
        
        if (!url) {
            this.showToast('Veuillez entrer une URL', 'warning');
            return;
        }
        
        // Ajouter à la liste
        const urlsList = document.getElementById('urls-list');
        const emptyMsg = urlsList?.querySelector('p');
        if (emptyMsg) emptyMsg.remove();
        
        const newIndex = urlsList?.querySelectorAll('.url-item').length || 0;
        const isMulti = url.includes(',');
        
        const newItem = document.createElement('div');
        newItem.className = 'url-item';
        newItem.style.cssText = 'display: flex; gap: 0.5rem; align-items: center; padding: 0.5rem; background: var(--bg-secondary, #252540); border-radius: 6px;';
        newItem.innerHTML = `
            <span style="color: var(--text-secondary); width: 30px;">${newIndex + 1}.</span>
            ${isMulti ? '<span title="Multi-articles" style="color: #10b981;">🛒</span>' : ''}
            <input type="text" class="form-control url-edit-input" data-index="${newIndex}" value="${this._escapeHtml(url)}" style="flex: 1; font-size: 0.85rem;">
            <button class="btn-icon" onclick="this.closest('.url-item').remove()" style="color: #ef4444; background: none; border: none; cursor: pointer;" title="Supprimer">🗑️</button>
        `;
        urlsList?.appendChild(newItem);
        
        // Vider le champ
        input.value = '';
        input.focus();
    }
    
    /**
     * Supprime une URL de la liste
     */
    removeUrl(index) {
        const items = document.querySelectorAll('.url-item');
        items[index]?.remove();
        
        // Renuméroter
        document.querySelectorAll('.url-item').forEach((item, i) => {
            const numSpan = item.querySelector('span');
            if (numSpan) numSpan.textContent = `${i + 1}.`;
            const input = item.querySelector('input');
            if (input) input.dataset.index = i;
        });
    }
    
    /**
     * Sauvegarde les URLs
     */
    async saveUrls() {
        const inputs = document.querySelectorAll('.url-edit-input');
        const urls = Array.from(inputs).map(input => input.value.trim()).filter(u => u);
        
        try {
            const response = await fetch('/api/urls', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ urls })
            });
            
            const result = await response.json();
            
            if (result.success || result.saved) {
                this.showToast('✅ URLs sauvegardées !', 'success');
                this.data.urls = urls;
                this.closeUrlsEditor();
                
                // Rafraîchir le select des URLs
                const select = document.getElementById('checkout-url-select');
                if (select) {
                    select.innerHTML = '<option value="">-- Sélectionner une URL --</option>' +
                        urls.map((u, i) => {
                            const isMulti = u.includes(',');
                            const urlCount = isMulti ? u.split(',').length : 1;
                            const displayUrl = isMulti 
                                ? `🛒 ${urlCount} articles: ${this._truncateUrl(u.split(',')[0].trim(), 40)}...` 
                                : this._truncateUrl(u, 70);
                            return `<option value="${this._escapeHtml(u)}" title="${this._escapeHtml(u)}" ${isMulti ? 'style="color: #10b981; font-weight: 500;"' : ''}>${i + 1}. ${this._escapeHtml(displayUrl)}</option>`;
                        }).join('');
                }
            } else {
                this.showToast(result.error || 'Erreur lors de la sauvegarde', 'error');
            }
        } catch (error) {
            console.error('Erreur sauvegarde URLs:', error);
            this.showToast('Erreur de connexion', 'error');
        }
    }
    
    /**
     * Tronque une URL pour l'affichage
     */
    _truncateUrl(url, maxLength) {
        if (!url) return '';
        if (url.length <= maxLength) return url;
        return url.substring(0, maxLength - 3) + '...';
    }
    
    /**
     * Escape HTML pour éviter XSS
     */
    _escapeHtml(str) {
        if (!str) return '';
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }
    
    /**
     * Lance un checkout avec les paramètres sélectionnés
     */
    async launchCheckout() {
        // Helper pour récupérer les valeurs
        const getVal = (id) => document.getElementById(id)?.value || '';
        const getNum = (id, def = 0) => parseFloat(document.getElementById(id)?.value) || def;
        const getInt = (id, def = 0) => parseInt(document.getElementById(id)?.value) || def;
        const getChecked = (id) => document.getElementById(id)?.checked || false;
        const getRadio = (name) => document.querySelector(`input[name="${name}"]:checked`)?.value || '';
        
        // ═══════════ ESSENTIELS ═══════════
        const urlMode = getRadio('url-mode');
        let url = urlMode === 'select' ? getVal('checkout-url-select') : getVal('checkout-url-custom').trim();
        let config = getVal('checkout-config');
        const profile = getVal('checkout-profile');
        
        // Auto-détection config
        if (config === 'auto') {
            if (this._detectedConfig) {
                config = this._detectedConfig;
            } else {
                this.showToast('❌ Impossible de détecter la configuration. Sélectionnez manuellement.', 'error');
                return;
            }
        }
        
        // Validation
        if (!url) return this.showToast('⚠️ Veuillez sélectionner ou entrer une URL', 'warning');
        if (!config) return this.showToast('⚠️ Veuillez sélectionner une configuration', 'warning');
        if (!profile) return this.showToast('⚠️ Veuillez sélectionner un profil', 'warning');
        
        // ═══════════ CONSTRUIRE L'OBJET COMPLET ═══════════
        const checkoutData = {
            // Essentiels
            url,
            config,
            profile,
            
            // Ciblage Article
            article: {
                variant: getVal('checkout-variant') || null,
                variant_fallbacks: getVal('checkout-variant-fallback')?.split(',').map(s => s.trim()).filter(s => s) || [],
                quantity: getInt('checkout-quantity', 1),
                sku: getVal('checkout-sku') || null,
                price_min: getNum('checkout-price-min') || null,
                price_max: getNum('checkout-price-max') || null,
                check_stock: getChecked('checkout-check-stock')
            },
            
            // Livraison
            delivery: {
                mode: getRadio('delivery-mode') || 'domicile',
                relais_preference: getVal('checkout-relais') || null,
                alt_address: getVal('checkout-alt-address') || null,
                instructions: getVal('checkout-delivery-instructions') || null,
                slot: getVal('checkout-delivery-slot') || null,
                insurance: getVal('checkout-insurance') || 'none'
            },
            
            // Paiement
            payment: {
                method: getVal('checkout-payment-method') || 'card',
                max_amount: getNum('checkout-max-amount') || null,
                card_fallback: getVal('checkout-card-fallback') || null,
                installments: getInt('checkout-installments', 1),
                promo_code: getVal('checkout-promo-code') || null,
                loyalty: getVal('checkout-loyalty') || 'none'
            },
            
            // Proxy & Sécurité
            proxy: {
                enabled: getChecked('checkout-use-proxy'),
                selection: getVal('checkout-proxy') || 'auto',
                rotate_on_retry: getChecked('checkout-proxy-rotate-retry')
            },
            security: {
                captcha_mode: getVal('checkout-captcha-mode') || 'auto',
                random_delays: getVal('checkout-random-delays') || 'medium',
                user_agent: getVal('checkout-user-agent') || 'auto',
                human_behavior: getChecked('checkout-human-behavior')
            },
            
            // Timing
            timing: {
                launch_mode: getVal('checkout-launch-mode') || 'now',
                delay_minutes: getInt('checkout-delay-minutes', 5),
                schedule_date: getVal('checkout-schedule-date') || null,
                schedule_time: getVal('checkout-schedule-time') || null,
                restock_interval: getInt('checkout-restock-interval', 30),
                timeout: getInt('checkout-timeout', 300),
                phase_timeout: getInt('checkout-phase-timeout', 60)
            },
            
            // Retry
            retry: {
                enabled: getChecked('checkout-auto-retry'),
                max_attempts: getInt('checkout-retry-max', 3),
                delay: getInt('checkout-retry-delay', 10),
                backoff: getVal('checkout-retry-backoff') || 'exponential',
                change_profile: getChecked('checkout-retry-change-profile')
            },
            
            // Session
            session: {
                reuse_cookies: getChecked('checkout-reuse-cookies'),
                save_cookies: getChecked('checkout-save-cookies'),
                incognito: getChecked('checkout-incognito'),
                prefill: getChecked('checkout-prefill-session'),
                fingerprint: getVal('checkout-fingerprint') || 'auto'
            },
            
            // Notifications
            notifications: {
                on_success: getChecked('notify-success'),
                on_failure: getChecked('notify-failure'),
                on_captcha: getChecked('notify-captcha'),
                on_oos: getChecked('notify-oos'),
                channel: getVal('checkout-notify-channel') || 'none',
                webhook_url: getVal('checkout-webhook-url') || null,
                sound: getChecked('notify-sound')
            },
            
            // Logging
            logging: {
                level: getVal('checkout-log-level') || 'normal',
                typing_speed: getVal('checkout-typing-speed') || 'normal',
                screenshots: getChecked('checkout-screenshots'),
                record_video: getChecked('checkout-record-video'),
                har_capture: getChecked('checkout-har-capture'),
                console_logs: getChecked('checkout-console-logs')
            },
            
            // Multi-Instance
            queue: {
                priority: getVal('checkout-priority') || 'normal',
                tag: getVal('checkout-tag') || null,
                site_limit: getInt('checkout-site-limit', 1),
                dependency: getVal('checkout-dependency') || null
            },
            
            // Mode d'exécution
            execution_mode: getVal('checkout-exec-mode') || 'normal'
        };
        
        // ═══════════ LANCER LE CHECKOUT ═══════════
        try {
            this.showToast('⏳ Préparation du checkout...', 'info');
            
            const response = await fetch('/api/checkout/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(checkoutData)
            });
            
            const result = await response.json();
            
            if (result.checkout_id || result.status === 'started') {
                this.showToast('🚀 Checkout lancé avec succès !', 'success');
                if (result.checkout_id) {
                    setTimeout(() => this.showToast(`📋 Session: ${result.checkout_id}`, 'info'), 500);
                }
            } else {
                this.showToast(result.error || 'Erreur lors du lancement', 'error');
            }
        } catch (error) {
            console.error('Erreur launch checkout:', error);
            this.showToast('❌ Erreur de connexion au serveur', 'error');
        }
    }

    /**
     * RENDU: Checkout - Queue
     */
    renderQueueSection(container) {
        if (!container) return;
        if (window.QueueSection) {
            const section = new window.QueueSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Queue non chargé. Activez l\'add-on addon-queue.</p>';
        }
    }

    /**
     * RENDU: Checkout - Scheduler
     */
    renderSchedulerSection(container) {
        if (!container) return;
        if (window.SchedulerSection) {
            const section = new window.SchedulerSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Scheduler non chargé. Activez l\'add-on addon-scheduler.</p>';
        }
    }

    /**
     * RENDU: Checkout - Automation
     */
    renderAutomationSection(container) {
        if (!container) return;
        if (window.AutomationSection) {
            const section = new window.AutomationSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Automation non chargé. Activez l\'add-on addon-automation.</p>';
        }
    }

    /**
     * RENDU: Checkout - Sniper
     */
    renderSniperSection(container) {
        if (!container) return;
        if (window.SniperSection) {
            const section = new window.SniperSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Sniper non chargé. Activez l\'add-on addon-sniper.</p>';
        }
    }

    /**
     * RENDU: Checkout - Arbitrage
     */
    renderArbitrageSection(container) {
        if (!container) return;
        if (window.ArbitrageSection) {
            const section = new window.ArbitrageSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Arbitrage non chargé. Activez l\'add-on addon-arbitrage.</p>';
        }
    }

    /**
     * RENDU: System - Instances
     */
    renderInstancesSection(container) {
        if (!container) return;
        if (window.InstancesSection) {
            const section = new window.InstancesSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Instances non chargé</p>';
        }
    }

    /**
     * RENDU: System - Workspaces
     */
    renderWorkspacesSection(container) {
        if (!container) return;
        if (window.WorkspacesSection) {
            const section = new window.WorkspacesSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Workspaces non chargé</p>';
        }
    }

    /**
     * RENDU: System - Activity
     */
    renderActivitySection(container) {
        if (!container) return;
        if (window.ActivitySection) {
            const section = new window.ActivitySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Activity non chargé</p>';
        }
    }

    /**
     * RENDU: System - Infrastructure (DB, DevOps, Monitoring, Packaging)
     */
    renderInfraSection(container) {
        if (!container) return;
        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 1rem;">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🗄️ Database</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Gestion base de données</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openDatabaseSection()">Gérer DB</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🚀 DevOps</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">CI/CD et déploiement</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openDevOpsSection()">Ouvrir DevOps</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📊 Monitoring</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Surveillance système</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openMonitoringSection()">Voir Monitoring</button>
                    </div>
                </div>
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📦 Packaging</div>
                    </div>
                    <div class="card-body">
                        <p class="text-muted mb-2">Build et packaging</p>
                        <button class="btn btn-primary btn-small" onclick="window.dashboardApp.openPackagingSection()">Ouvrir Packaging</button>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * RENDU: System - Orchestration
     */
    renderOrchestrationSection(container) {
        if (!container) return;
        if (window.OrchestrationSection) {
            const section = new window.OrchestrationSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Orchestration non chargé. Activez l\'add-on addon-orchestration.</p>';
        }
    }

    /* ========================================
       ADDITIONAL SUB-TAB RENDERERS
       ======================================== */

    // ========== DASHBOARD SUB-TABS ==========

    renderRealtimeSection(container) {
        if (!container) return;
        if (window.RealtimeSection) {
            const section = new window.RealtimeSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Realtime non chargé</p>';
        }
    }

    renderPerformanceSection(container) {
        if (!container) return;
        if (window.PerformanceSection) {
            const section = new window.PerformanceSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Performance non chargé</p>';
        }
    }

    renderKpisSection(container) {
        if (!container) return;
        if (window.KpisSection) {
            const section = new window.KpisSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module KPIs non chargé</p>';
        }
    }

    renderExportsSection(container) {
        if (!container) return;
        if (window.ExportsSection) {
            const section = new window.ExportsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Exports non chargé</p>';
        }
    }

    renderAlertsSection(container) {
        if (!container) return;
        if (window.AlertsSection) {
            const section = new window.AlertsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Alerts non chargé</p>';
        }
    }

    // ========== CHECKOUT SUB-TABS ==========

    renderBatchSection(container) {
        if (!container) return;
        if (window.BatchSection) {
            const section = new window.BatchSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Batch non chargé. Activez l\'add-on addon-batch.</p>';
        }
    }

    renderPrioritiesSection(container) {
        if (!container) return;
        if (window.PrioritiesSection) {
            const section = new window.PrioritiesSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Priorities non chargé. Activez l\'add-on addon-priorities.</p>';
        }
    }

    renderTemplatesSection(container) {
        if (!container) return;
        if (window.TemplatesSection) {
            const section = new window.TemplatesSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Templates non chargé. Activez l\'add-on addon-templates.</p>';
        }
    }

    renderRetrySection(container) {
        if (!container) return;
        if (window.RetrySection) {
            const section = new window.RetrySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Retry non chargé. Activez l\'add-on addon-retry.</p>';
        }
    }

    renderCheckoutErrorsSection(container) {
        if (!container) return;
        if (window.CheckoutErrorsSection) {
            const section = new window.CheckoutErrorsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Checkout Errors non chargé. Activez l\'add-on addon-checkout-errors.</p>';
        }
    }

    renderCheckoutHistorySection(container) {
        if (!container) return;
        if (window.CheckoutHistorySection) {
            const section = new window.CheckoutHistorySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Checkout History non chargé. Activez l\'add-on addon-checkout-history.</p>';
        }
    }

    renderCheckoutStatsSection(container) {
        if (!container) return;
        if (window.CheckoutStatsSection) {
            const section = new window.CheckoutStatsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Checkout Stats non chargé. Activez l\'add-on addon-checkout-stats.</p>';
        }
    }

    // ========== SITES-CONFIG SUB-TABS ==========

    renderSitesTemplatesSection(container) {
        if (!container) return;
        if (window.TemplatesSection) {
            const section = new window.TemplatesSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Templates non chargé. Activez l\'add-on addon-templates.</p>';
        }
    }

    renderVisualEditorSection(container) {
        if (!container) return;
        if (window.VisualEditorSection) {
            const section = new window.VisualEditorSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Visual Editor non chargé</p>';
        }
    }

    renderSelectorsSection(container) {
        if (!container) return;
        if (window.SelectorsSection) {
            const section = new window.SelectorsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Selectors non chargé. Activez l\'add-on addon-selectors.</p>';
        }
    }

    renderValidationSection(container) {
        if (!container) return;
        if (window.ValidationSection) {
            const section = new window.ValidationSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Validation non chargé</p>';
        }
    }

    renderImportExportSection(container) {
        if (!container) return;
        if (window.ImportExportSection) {
            const section = new window.ImportExportSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Import/Export non chargé</p>';
        }
    }

    renderBackupSection(container) {
        if (!container) return;
        if (window.BackupSection) {
            const section = new window.BackupSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Backup non chargé</p>';
        }
    }

    renderSitesHistorySection(container) {
        if (!container) return;
        if (window.SitesHistorySection) {
            const section = new window.SitesHistorySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Sites History non chargé</p>';
        }
    }

    // ========== SYSTEM SUB-TABS ==========

    renderProcessesSection(container) {
        if (!container) return;
        if (window.SystemProcessesSection) {
            const section = new window.SystemProcessesSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Processes non chargé</p>';
        }
    }

    renderMonitoringSection(container) {
        if (!container) return;
        if (window.MonitoringSection) {
            const section = new window.MonitoringSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Monitoring non chargé</p>';
        }
    }

    renderSystemPerformanceSection(container) {
        if (!container) return;
        if (window.SystemPerformanceSection) {
            const section = new window.SystemPerformanceSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Performance non chargé</p>';
        }
    }

    renderSystemHealthSection(container) {
        if (!container) return;
        if (window.SystemHealthSection) {
            const section = new window.SystemHealthSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Health non chargé</p>';
        }
    }

    renderSystemConfigSection(container) {
        if (!container) return;
        if (window.SystemConfigSection) {
            const section = new window.SystemConfigSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Config non chargé</p>';
        }
    }

    renderSystemLogsSection(container) {
        if (!container) return;
        if (window.SystemLogsSection) {
            const section = new window.SystemLogsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Logs non chargé</p>';
        }
    }

    renderSystemUpdatesSection(container) {
        if (!container) return;
        // Le contenu HTML est déjà dans le template, on initialise juste le module
        if (!window.systemUpdates && window.SystemUpdatesSection) {
            window.systemUpdates = new window.SystemUpdatesSection(container);
            window.systemUpdates.init();
        }
    }

    renderBrowsersSection(container) {
        if (!container) return;
        const SectionClass = SectionBase._registry.get('browsers') || window.BrowsersSection;
        if (SectionClass) {
            const section = new SectionClass(container);
            if (typeof section.init === 'function') section.init();
        } else {
            container.innerHTML = '<p class="text-muted">Module Navigateurs non chargé</p>';
        }
    }

    // ========== SERVICES SUB-TABS ==========

    renderRotationSection(container) {
        if (!container) return;
        if (window.RotationSection) {
            const section = new window.RotationSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Rotation non chargé</p>';
        }
    }

    renderConnectivitySection(container) {
        if (!container) return;
        if (window.ConnectivitySection) {
            const section = new window.ConnectivitySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Connectivity non chargé</p>';
        }
    }

    renderCaptchaStatsSection(container) {
        if (!container) return;
        if (window.CaptchaStatsSection) {
            const section = new window.CaptchaStatsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Captcha Stats non chargé</p>';
        }
    }

    renderApiKeysSection(container) {
        if (!container) return;
        if (window.ApiKeysSection) {
            const section = new window.ApiKeysSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module API Keys non chargé</p>';
        }
    }

    renderCreditsSection(container) {
        if (!container) return;
        if (window.CreditsSection) {
            const section = new window.CreditsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Credits non chargé</p>';
        }
    }

    renderUsageSection(container) {
        if (!container) return;
        if (window.UsageSection) {
            const section = new window.UsageSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Usage non chargé</p>';
        }
    }

    renderWebhooksSection(container) {
        if (!container) return;
        if (window.WebhooksSection) {
            const section = new window.WebhooksSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Webhooks non chargé</p>';
        }
    }

    renderThirdPartySection(container) {
        if (!container) return;
        if (window.ThirdPartySection) {
            const section = new window.ThirdPartySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Third Party non chargé</p>';
        }
    }

    // ========== TESTS-DEBUG SUB-TABS ==========

    renderConsoleSection(container) {
        if (!container) return;
        if (window.ConsoleSection) {
            const section = new window.ConsoleSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Console non chargé. Activez l\'add-on addon-console.</p>';
        }
    }

    renderTestSelectorsSection(container) {
        if (!container) return;
        if (window.TestSelectorsSection) {
            const section = new window.TestSelectorsSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Test Selectors non chargé. Activez l\'add-on addon-selectors.</p>';
        }
    }

    renderDebuggerSection(container) {
        if (!container) return;
        if (window.DebuggerSection) {
            const section = new window.DebuggerSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Debugger non chargé. Activez l\'add-on addon-debugger.</p>';
        }
    }

    renderProfilerSection(container) {
        if (!container) return;
        if (window.ProfilerSection) {
            const section = new window.ProfilerSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Profiler non chargé. Activez l\'add-on addon-profiler.</p>';
        }
    }

    renderReplaySection(container) {
        if (!container) return;
        if (window.ReplaySection) {
            const section = new window.ReplaySection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Replay non chargé. Activez l\'add-on addon-replay.</p>';
        }
    }

    renderScreenshotsDiffSection(container) {
        if (!container) return;
        if (window.ScreenshotsDiffSection) {
            const section = new window.ScreenshotsDiffSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Screenshots Diff non chargé. Activez l\'add-on addon-screenshots-diff.</p>';
        }
    }

    renderFingerprintAnalysisSection(container) {
        if (!container) return;
        if (window.FingerprintAnalysisSection) {
            const section = new window.FingerprintAnalysisSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Fingerprint Analysis non chargé. Activez l\'add-on addon-fingerprint-analysis.</p>';
        }
    }

    renderAuditSection(container) {
        if (!container) return;
        if (window.AuditSection) {
            const section = new window.AuditSection(container);
            if (typeof section.init === 'function') section.init();
            else if (typeof section.render === 'function') section.render();
        } else {
            container.innerHTML = '<p class="text-muted">Module Audit non chargé. Activez l\'add-on addon-audit.</p>';
        }
    }

    /* ========================================
       END NEW RESTRUCTURED TAB RENDERERS
       ======================================== */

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
     * RENDU: Onglet Profils (restructuré avec sous-tabs)
     */
    renderProfiles() {
        const currentSubTab = this.currentSubTab['profiles'] || 'list';
        this.renderSubSection('profiles', currentSubTab);
    }
    
    /**
     * RENDU: Onglet Profils (ancienne version pour compatibilité)
     */
    _renderProfilesLegacy() {
        // Initialiser ProfilesTab si nécessaire
        if (!this.profilesTab) {
            this.profilesTab = new ProfilesTab(this);
            window.profilesTab = this.profilesTab; // Rendre global pour les onclick
        }
        this.profilesTab.render();
    }

    /**
     * RENDU: Onglet Checkout (restructuré avec sous-tabs)
     */
    renderCheckout() {
        const currentSubTab = this.currentSubTab['checkout'] || 'launch';
        this.renderSubSection('checkout', currentSubTab);
    }
    
    /**
     * RENDU: Onglet Checkout (ancienne version pour compatibilité)
     */
    _renderCheckoutLegacy() {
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
                selectedConfig: null,
                category: 'all' // Nouvelle catégorie
            };
        }

        const state = this.configViewState;
        const configs = this.data.configs || [];

        // Compter les configs par catégorie
        const templateCount = configs.filter(c => c.name.startsWith('_')).length;
        const productionCount = configs.length - templateCount;

        // Catégoriser les sites automatiquement
        const categories = this.categorizeSites(configs);

        const t = (key) => i18n?.t(key) || key;
        
        container.innerHTML = `
            <!-- Categories -->
            <div class="site-categories" style="margin-bottom: 1rem;">
                <span class="site-category-chip ${state.category === 'all' ? 'active' : ''}" onclick="window.dashboardApp.filterByCategory('all')">
                    📦 ${t('category.all')} <span class="count">${configs.length}</span>
                </span>
                ${Object.entries(categories).map(([key, cat]) => `
                    <span class="site-category-chip ${state.category === key ? 'active' : ''}" onclick="window.dashboardApp.filterByCategory('${key}')">
                        ${cat.icon} ${cat.label} <span class="count">${cat.count}</span>
                    </span>
                `).join('')}
            </div>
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
                    <button class="btn btn-success btn-small" onclick="window.dashboardApp.openSiteRecorder()" data-tooltip="${t('system.site_recorder.tooltip')}">
                        🎬 ${t('sites.recorder')}
                    </button>
                    <button class="btn btn-warning btn-small" onclick="window.dashboardApp.openHybridCheckout()" data-tooltip="${t('system.hybrid_checkout.tooltip')}" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); border: none;">
                        🔄 ${t('sites.hybrid')}
                    </button>
                    <button class="btn btn-primary btn-small" onclick="window.dashboardApp.createNewConfig()">
                        ➕ ${t('config.new')}
                    </button>
                    
                    <!-- Vue toggle -->
                    <div class="view-toggle">
                        <button class="btn-icon ${state.viewMode === 'grid' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setConfigsView('grid')" data-tooltip="${t('config.grid_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="1" width="6" height="6" rx="1"/>
                                <rect x="9" y="1" width="6" height="6" rx="1"/>
                                <rect x="1" y="9" width="6" height="6" rx="1"/>
                                <rect x="9" y="9" width="6" height="6" rx="1"/>
                            </svg>
                        </button>
                        <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setConfigsView('list')" data-tooltip="${t('config.list_view')}">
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
                        <button class="btn btn-secondary" onclick="window.dashboardApp.lintCurrentConfig()">🔍 Lint</button>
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

        // Filtre par catégorie
        if (state.category && state.category !== 'all' && this._configCategories) {
            filtered = filtered.filter(c => this._configCategories[c.name] === state.category);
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
    /**
     * Charger les notes de configuration depuis localStorage
     */
    loadConfigNotes() {
        try {
            return JSON.parse(localStorage.getItem('config-notes') || '{}');
        } catch {
            return {};
        }
    }

    /**
     * Sauvegarder une note pour une configuration
     */
    saveConfigNote(configName, note) {
        const notes = this.loadConfigNotes();
        if (note && note.trim()) {
            notes[configName] = note.trim();
        } else {
            delete notes[configName];
        }
        localStorage.setItem('config-notes', JSON.stringify(notes));
    }

    /**
     * Obtenir la note d'une configuration
     */
    getConfigNote(configName) {
        const notes = this.loadConfigNotes();
        return notes[configName] || '';
    }

    /**
     * Afficher le modal d'édition de notes
     */
    editConfigNote(configName) {
        const currentNote = this.getConfigNote(configName);
        const t = (key) => i18n?.t(key) || key;
        
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'config-note-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="window.dashboardApp.closeNoteModal()"></div>
            <div class="modal-content" style="max-width: 500px;">
                <div class="modal-header">
                    <h3>📝 ${t('config.notes')}: ${configName.replace('.json', '')}</h3>
                    <button class="btn-icon" onclick="window.dashboardApp.closeNoteModal()">✕</button>
                </div>
                <div class="modal-body">
                    <textarea id="config-note-textarea" 
                              placeholder="${t('config.notes_placeholder')}"
                              style="width: 100%; height: 150px; padding: 0.75rem; border: 1px solid var(--border-color); border-radius: 6px; resize: vertical; font-family: inherit;">${currentNote}</textarea>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="window.dashboardApp.closeNoteModal()">${t('action.cancel')}</button>
                    <button class="btn btn-primary" onclick="window.dashboardApp.saveNoteFromModal('${configName}')">💾 ${t('action.save')}</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
        document.getElementById('config-note-textarea').focus();
    }

    /**
     * Sauvegarder la note depuis le modal
     */
    saveNoteFromModal(configName) {
        const textarea = document.getElementById('config-note-textarea');
        if (textarea) {
            this.saveConfigNote(configName, textarea.value);
            this.closeNoteModal();
            this.renderSites();
        }
    }

    /**
     * Fermer le modal de notes
     */
    closeNoteModal() {
        const modal = document.getElementById('config-note-modal');
        if (modal) modal.remove();
    }

    renderConfigCard(config, viewMode) {
        const t = (key) => i18n?.t(key) || key;
        const isTemplate = config.name.startsWith('_');
        const displayName = config.name.replace('.json', '');
        const domains = config.domains || [];
        const phases = config.phases_count || 0;
        const sizeKB = config.size ? (config.size / 1024).toFixed(1) : '?';
        const modified = config.modified ? this.formatDate(config.modified) : 'N/A';
        const configNote = this.getConfigNote(config.name);
        const hasNote = configNote.length > 0;

        if (viewMode === 'list') {
            return `
                <div class="config-list-item" data-config="${config.name}">
                    <div class="config-list-icon ${isTemplate ? 'template' : 'production'}">
                        ${isTemplate ? '📋' : '🔧'}
                    </div>
                    <div class="config-list-name">
                        ${displayName}
                        ${hasNote ? `<span class="note-indicator" data-tooltip="${configNote.substring(0, 100)}${configNote.length > 100 ? '...' : ''}">📝</span>` : ''}
                    </div>
                    <div class="config-list-domains">${domains.slice(0, 2).join(', ') || t('config.no_domain')}${domains.length > 2 ? ' (+' + (domains.length - 2) + ')' : ''}</div>
                    <div class="config-list-phases">${phases} ${t('config.phases')}</div>
                    <div class="config-list-size">${sizeKB} KB</div>
                    <div class="config-list-actions">
                        <button class="btn btn-small ${hasNote ? 'btn-warning' : 'btn-secondary'}" onclick="window.dashboardApp.editConfigNote('${config.name}')" data-tooltip="${t('config.notes')}">📝</button>
                        <button class="btn btn-small btn-primary" onclick="window.dashboardApp.editConfig('${config.name}')" data-tooltip="${t('config.edit')}">✏️</button>
                        <button class="btn btn-small btn-secondary" onclick="window.dashboardApp.duplicateConfig('${config.name}')" data-tooltip="${t('config.duplicate')}">📋</button>
                        <button class="btn btn-small btn-danger" onclick="window.dashboardApp.deleteConfig('${config.name}')" data-tooltip="${t('config.delete')}">🗑️</button>
                    </div>
                </div>
            `;
        }

        // Vue grille par défaut
        return `
            <div class="config-card ${isTemplate ? 'template' : 'production'}" data-config="${config.name}">
                <button class="btn-note-card ${hasNote ? 'has-note' : ''}" 
                        onclick="event.stopPropagation(); window.dashboardApp.editConfigNote('${config.name}')"
                        data-tooltip="${hasNote ? configNote.substring(0, 100) + (configNote.length > 100 ? '...' : '') : t('config.add_note')}"
                        style="position: absolute; top: 8px; right: 8px; background: none; border: none; cursor: pointer; font-size: 1rem; color: ${hasNote ? '#f59e0b' : 'var(--text-tertiary)'};">
                    📝
                </button>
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
                    ${hasNote ? `<div class="config-note-preview" style="margin: 0.5rem 0; padding: 0.5rem; background: var(--bg-tertiary); border-radius: 4px; font-size: 0.8rem; color: var(--text-secondary); overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${configNote.substring(0, 50)}${configNote.length > 50 ? '...' : ''}</div>` : ''}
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
                    <button class="btn btn-primary btn-small" onclick="window.dashboardApp.editConfig('${config.name}')" data-tooltip="${t('config.edit')}">
                        ✏️ ${t('config.edit')}
                    </button>
                    <button class="btn btn-secondary btn-small" onclick="window.dashboardApp.duplicateConfig('${config.name}')" data-tooltip="${t('config.duplicate')}">
                        📋 ${t('config.duplicate')}
                    </button>
                    <button class="btn btn-danger btn-small" onclick="window.dashboardApp.deleteConfig('${config.name}')" data-tooltip="${t('config.delete')}">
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

    /**
     * Catégoriser automatiquement les sites selon leur nom/domaine
     */
    categorizeSites(configs) {
        const t = (key) => i18n?.t(key) || key;
        
        const categoryDefs = {
            ecommerce: { 
                icon: '🛒', 
                label: t('category.ecommerce') || 'E-commerce',
                keywords: ['shop', 'store', 'cart', 'amazon', 'ebay', 'etsy', 'shopify', 'woo', 'magento', 'zalando', 'otto', 'asos']
            },
            ticketing: { 
                icon: '🎫', 
                label: t('category.ticketing') || 'Billetterie',
                keywords: ['ticket', 'concert', 'event', 'booking', 'eventim', 'ticketmaster', 'stubhub', 'seats']
            },
            sneakers: { 
                icon: '👟', 
                label: t('category.sneakers') || 'Sneakers',
                keywords: ['snkr', 'sneaker', 'nike', 'adidas', 'footlocker', 'footpatrol', 'shoe', 'yeezy', 'supreme', 'jordans']
            },
            payment: { 
                icon: '💳', 
                label: t('category.payment') || 'Paiement',
                keywords: ['pay', 'payment', 'checkout', 'stripe', 'paypal', 'adyen', 'klarna', 'paytr']
            },
            luxury: { 
                icon: '💎', 
                label: t('category.luxury') || 'Luxe',
                keywords: ['luxury', 'gucci', 'louis', 'vuitton', 'chanel', 'hermes', 'rolex', 'omega']
            },
            tech: { 
                icon: '💻', 
                label: t('category.tech') || 'Tech',
                keywords: ['tech', 'apple', 'samsung', 'microsoft', 'gpu', 'nvidia', 'intel', 'amd', 'electronics']
            }
        };

        const categories = {};
        const configCategories = {}; // Pour stocker la catégorie de chaque config

        for (const [key, def] of Object.entries(categoryDefs)) {
            categories[key] = { ...def, count: 0, configs: [] };
        }
        categories.other = { icon: '📄', label: t('category.other') || 'Autres', count: 0, configs: [] };

        for (const config of configs) {
            const name = config.name.toLowerCase();
            const domains = (config.domains || []).map(d => d.toLowerCase()).join(' ');
            const searchText = name + ' ' + domains;

            let matched = false;
            for (const [key, def] of Object.entries(categoryDefs)) {
                if (def.keywords.some(kw => searchText.includes(kw))) {
                    categories[key].count++;
                    categories[key].configs.push(config.name);
                    configCategories[config.name] = key;
                    matched = true;
                    break;
                }
            }
            if (!matched) {
                categories.other.count++;
                categories.other.configs.push(config.name);
                configCategories[config.name] = 'other';
            }
        }

        // Stocker pour filtrage
        this._siteCategories = categories;
        this._configCategories = configCategories;

        // Retourner seulement les catégories avec au moins 1 config
        return Object.fromEntries(Object.entries(categories).filter(([k, v]) => v.count > 0));
    }

    /**
     * Filtrer par catégorie de site
     */
    filterByCategory(category) {
        this.configViewState.category = category;
        this.renderSites();
    }

    // Filtres et recherche configs
    filterConfigs(filter) {
        this.configViewState.filter = filter;
        const container = document.getElementById('configs-container');
        if (container) {
            container.innerHTML = this.renderConfigsContent(this.data.configs || [], this.configViewState);
        }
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
        
        // Mettre à jour le container directement si possible
        const container = document.getElementById('configs-container');
        if (container) {
            container.className = `configs-container ${mode}-view`;
            container.innerHTML = this.renderConfigsContent(this.data.configs || [], this.configViewState);
        }
        
        // Mettre à jour les boutons actifs
        document.querySelectorAll('.view-toggle .btn-icon').forEach(btn => {
            btn.classList.remove('active');
        });
        const activeBtn = document.querySelector(`.view-toggle .btn-icon[onclick*="'${mode}'"]`);
        if (activeBtn) activeBtn.classList.add('active');
    }

    // Actions sur configs
    async editConfig(name) {
        this.configViewState.selectedConfig = name;
        this.configSearchMatches = [];
        this.configSearchIndex = 0;
        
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
            
            title.textContent = name;
            modal.style.display = 'flex';

            const jsonContent = JSON.stringify(data.content, null, 2);

            // Initialiser Monaco si disponible
            if (window.monaco && !this.configMonacoEditor) {
                this.configMonacoEditor = monaco.editor.create(container, {
                    value: jsonContent,
                    language: 'json',
                    theme: 'vs-dark',
                    automaticLayout: true,
                    minimap: { enabled: true },
                    formatOnPaste: true,
                    tabSize: 2
                });
            } else if (this.configMonacoEditor) {
                this.configMonacoEditor.setValue(jsonContent);
            } else {
                // Fallback textarea stylisé
                container.innerHTML = `<textarea id="config-fallback-editor" 
                    spellcheck="false"
                    onkeyup="window.dashboardApp.updateConfigStats()"
                    onclick="window.dashboardApp.updateConfigStats()"
                    onkeydown="if(event.key==='Tab'){event.preventDefault();document.execCommand('insertText',false,'  ')}"
                >${jsonContent}</textarea>`;
                
                // Init stats
                setTimeout(() => this.updateConfigStats(), 50);
            }

            // Reset
            document.getElementById('config-validation-status').innerHTML = '';
            document.getElementById('config-validation-status').className = 'config-validation-bar';
            const searchInput = document.getElementById('config-search-input');
            if (searchInput) searchInput.value = '';
            const searchCount = document.getElementById('config-search-count');
            if (searchCount) searchCount.textContent = '';
            
        } catch (error) {
            this.showError('Erreur lors du chargement');
        }
    }

    closeConfigEditor() {
        document.getElementById('config-editor-modal').style.display = 'none';
        this.configSearchMatches = [];
        this.configSearchIndex = 0;
    }

    // === Recherche dans l'éditeur ===
    
    searchInConfig(query) {
        const textarea = document.querySelector('#config-editor-container textarea');
        const countEl = document.getElementById('config-search-count');
        
        if (!textarea || !query) {
            if (countEl) countEl.textContent = '';
            this.configSearchMatches = [];
            return;
        }
        
        const content = textarea.value;
        const regex = new RegExp(query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
        const matches = [...content.matchAll(regex)];
        
        this.configSearchMatches = matches;
        this.configSearchIndex = 0;
        
        if (countEl) {
            countEl.textContent = matches.length > 0 ? `${matches.length} résultat${matches.length > 1 ? 's' : ''}` : 'Aucun';
        }
        
        if (matches.length > 0) {
            this.goToConfigMatch(0);
        }
    }
    
    searchNextConfig() {
        if (!this.configSearchMatches || this.configSearchMatches.length === 0) return;
        this.configSearchIndex = (this.configSearchIndex + 1) % this.configSearchMatches.length;
        this.goToConfigMatch(this.configSearchIndex);
    }
    
    searchPrevConfig() {
        if (!this.configSearchMatches || this.configSearchMatches.length === 0) return;
        this.configSearchIndex = (this.configSearchIndex - 1 + this.configSearchMatches.length) % this.configSearchMatches.length;
        this.goToConfigMatch(this.configSearchIndex);
    }
    
    goToConfigMatch(index) {
        const textarea = document.querySelector('#config-editor-container textarea');
        const match = this.configSearchMatches[index];
        
        if (!textarea || !match) return;
        
        textarea.focus();
        textarea.setSelectionRange(match.index, match.index + match[0].length);
        
        // Scroll to selection
        const lineHeight = 22;
        const textBefore = textarea.value.substring(0, match.index);
        const lineNumber = textBefore.split('\n').length;
        textarea.scrollTop = (lineNumber - 5) * lineHeight;
        
        // Update count display
        const countEl = document.getElementById('config-search-count');
        if (countEl && this.configSearchMatches.length > 0) {
            countEl.textContent = `${index + 1}/${this.configSearchMatches.length}`;
        }
    }
    
    foldAllConfig() {
        // Pour un textarea simple, on ne peut pas vraiment fold
        // Mais on peut afficher un message
        this.showSuccess('💡 Utilisez Ctrl+F pour rechercher');
    }
    
    unfoldAllConfig() {
        const textarea = document.querySelector('#config-editor-container textarea');
        if (textarea) {
            textarea.scrollTop = 0;
        }
    }
    
    updateConfigStats() {
        const textarea = document.querySelector('#config-editor-container textarea');
        if (!textarea) return;
        
        const content = textarea.value;
        const cursorPos = textarea.selectionStart;
        const textBefore = content.substring(0, cursorPos);
        const lines = textBefore.split('\n');
        const line = lines.length;
        const col = lines[lines.length - 1].length + 1;
        
        const posEl = document.getElementById('config-cursor-pos');
        const sizeEl = document.getElementById('config-file-size');
        
        if (posEl) posEl.textContent = `Ligne ${line}, Col ${col}`;
        if (sizeEl) sizeEl.textContent = `${content.length.toLocaleString()} caractères`;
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
            // Les phases peuvent être dans phases_order (array) ou injection_phases (object)
            const phasesOrder = parsed.phases_order || [];
            const injectionPhases = parsed.injection_phases || {};
            const phasesCount = phasesOrder.length || Object.keys(injectionPhases).length;
            if (phasesCount === 0) errors.push('phases_order ou injection_phases manquant');
            if (!parsed.domains || !Array.isArray(parsed.domains)) warnings.push('domains manquant');

            if (errors.length > 0) {
                statusDiv.className = 'config-validation-bar error';
                statusDiv.innerHTML = `❌ Erreurs: ${errors.join(', ')}`;
            } else if (warnings.length > 0) {
                statusDiv.className = 'config-validation-bar warning';
                statusDiv.innerHTML = `⚠️ Avertissements: ${warnings.join(', ')}`;
            } else {
                statusDiv.className = 'config-validation-bar success';
                statusDiv.innerHTML = `✅ Configuration valide (${phasesCount} phases, ${parsed.domains?.length || 0} domaines)`;
            }
        } catch (e) {
            statusDiv.className = 'config-validation-bar error';
            statusDiv.innerHTML = `❌ JSON invalide: ${e.message}`;
        }
    }

    lintCurrentConfig() {
        try {
            const content = this.getConfigEditorContent();
            const parsed = JSON.parse(content);
            const configName = this.configViewState.selectedConfig || 'config';
            
            // Ouvrir le modal de lint avec la config actuelle
            this.openSectionModal('🔍 Lint - ' + configName, () => {
                const container = document.getElementById('section-modal-content');
                if (container) {
                    this.renderLintResults(container, parsed, configName);
                }
            });
        } catch (e) {
            this.showError('JSON invalide: ' + e.message);
        }
    }

    renderLintResults(container, config, configName) {
        const results = this.runLintAnalysis(config);
        const score = Math.max(0, 100 - (results.errors.length * 20) - (results.warnings.length * 5) - (results.suggestions.length * 1));
        const scoreClass = score >= 80 ? 'success' : score >= 50 ? 'warning' : 'danger';

        container.innerHTML = `
            <div style="display: flex; flex-direction: column; gap: 1rem;">
                <div style="display: flex; align-items: center; gap: 1rem; padding: 1rem; background: var(--bg-tertiary); border-radius: 8px;">
                    <div style="font-size: 2.5rem; font-weight: bold; color: var(--${scoreClass});">${score}</div>
                    <div>
                        <div style="font-weight: 600;">Score de qualité</div>
                        <div style="font-size: 0.85rem; color: var(--text-secondary);">
                            ${results.errors.length} erreurs, ${results.warnings.length} warnings, ${results.suggestions.length} suggestions
                        </div>
                    </div>
                </div>

                ${results.errors.length > 0 ? `
                <div class="card" style="border-left: 4px solid var(--danger);">
                    <div class="card-header"><div class="card-title">❌ Erreurs (${results.errors.length})</div></div>
                    <div class="card-body">
                        ${results.errors.map(e => `<div style="padding: 0.5rem 0; border-bottom: 1px solid var(--border-color);">
                            <strong>${e.rule}</strong>: ${e.message}
                            ${e.path ? `<br><code style="font-size: 0.8rem; color: var(--text-secondary);">${e.path}</code>` : ''}
                        </div>`).join('')}
                    </div>
                </div>
                ` : ''}

                ${results.warnings.length > 0 ? `
                <div class="card" style="border-left: 4px solid var(--warning);">
                    <div class="card-header"><div class="card-title">⚠️ Warnings (${results.warnings.length})</div></div>
                    <div class="card-body">
                        ${results.warnings.map(w => `<div style="padding: 0.5rem 0; border-bottom: 1px solid var(--border-color);">
                            <strong>${w.rule}</strong>: ${w.message}
                            ${w.path ? `<br><code style="font-size: 0.8rem; color: var(--text-secondary);">${w.path}</code>` : ''}
                        </div>`).join('')}
                    </div>
                </div>
                ` : ''}

                ${results.suggestions.length > 0 ? `
                <div class="card" style="border-left: 4px solid var(--info);">
                    <div class="card-header"><div class="card-title">💡 Suggestions (${results.suggestions.length})</div></div>
                    <div class="card-body">
                        ${results.suggestions.map(s => `<div style="padding: 0.5rem 0; border-bottom: 1px solid var(--border-color);">
                            <strong>${s.rule}</strong>: ${s.message}
                        </div>`).join('')}
                    </div>
                </div>
                ` : ''}

                ${results.errors.length === 0 && results.warnings.length === 0 && results.suggestions.length === 0 ? `
                <div style="text-align: center; padding: 2rem; color: var(--success);">
                    <div style="font-size: 3rem;">✅</div>
                    <div style="font-size: 1.2rem; font-weight: 600;">Configuration parfaite !</div>
                </div>
                ` : ''}
            </div>
        `;
    }

    runLintAnalysis(config) {
        const errors = [];
        const warnings = [];
        const suggestions = [];

        // === ERREURS ===
        // Structure obligatoire
        if (!config.site_name) {
            errors.push({ rule: 'required-field', message: 'site_name est obligatoire', path: 'site_name' });
        }
        
        const phasesOrder = config.phases_order || [];
        const injectionPhases = config.injection_phases || {};
        if (phasesOrder.length === 0 && Object.keys(injectionPhases).length === 0) {
            errors.push({ rule: 'required-field', message: 'phases_order ou injection_phases est obligatoire' });
        }

        // Vérifier que chaque phase dans phases_order existe dans injection_phases
        for (const phase of phasesOrder) {
            if (!injectionPhases[phase]) {
                errors.push({ rule: 'missing-phase', message: `Phase "${phase}" déclarée dans phases_order mais absente de injection_phases`, path: `injection_phases.${phase}` });
            }
        }

        // Vérifier les sélecteurs vides
        for (const [phaseName, phaseData] of Object.entries(injectionPhases)) {
            if (phaseData.selectors) {
                for (const [field, selector] of Object.entries(phaseData.selectors)) {
                    if (!selector || selector.trim() === '') {
                        errors.push({ rule: 'empty-selector', message: `Sélecteur vide pour "${field}"`, path: `injection_phases.${phaseName}.selectors.${field}` });
                    }
                }
            }
        }

        // === WARNINGS ===
        if (!config.domains || !Array.isArray(config.domains) || config.domains.length === 0) {
            warnings.push({ rule: 'missing-domains', message: 'Aucun domaine configuré', path: 'domains' });
        }

        if (!config.site_currency) {
            warnings.push({ rule: 'missing-currency', message: 'Devise non spécifiée (site_currency)', path: 'site_currency' });
        }

        // Vérifier les sélecteurs dupliqués
        const allSelectors = [];
        for (const [phaseName, phaseData] of Object.entries(injectionPhases)) {
            if (phaseData.selectors) {
                for (const [field, selector] of Object.entries(phaseData.selectors)) {
                    if (selector && allSelectors.includes(selector)) {
                        warnings.push({ rule: 'duplicate-selector', message: `Sélecteur dupliqué: "${selector}"`, path: `injection_phases.${phaseName}.selectors.${field}` });
                    }
                    if (selector) allSelectors.push(selector);
                }
            }
        }

        // === SUGGESTIONS ===
        if (!config.site_logo) {
            suggestions.push({ rule: 'missing-logo', message: 'Ajouter un logo pour une meilleure identification visuelle' });
        }

        if (phasesOrder.length > 5) {
            suggestions.push({ rule: 'many-phases', message: `${phasesOrder.length} phases - envisager de simplifier le flux` });
        }

        // Sélecteurs fragiles (trop génériques)
        for (const [phaseName, phaseData] of Object.entries(injectionPhases)) {
            if (phaseData.selectors) {
                for (const [field, selector] of Object.entries(phaseData.selectors)) {
                    if (selector && (selector === 'input' || selector === 'button' || selector === 'div')) {
                        suggestions.push({ rule: 'fragile-selector', message: `Sélecteur trop générique "${selector}" pour "${field}"`, path: `injection_phases.${phaseName}.selectors.${field}` });
                    }
                }
            }
        }

        return { errors, warnings, suggestions };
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
                        phases_order: ["phase_1"],
                        injection_phases: {
                            "phase_1": ""
                        },
                        selectors: {},
                        settings: {},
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

                <!-- Notifications -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🔔 ${t('settings.notifications')}</div>
                    </div>
                    <div class="card-body" id="notifications-settings">
                        <p class="text-muted mb-2">${t('settings.notifications_loading')}</p>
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

                <!-- Changelog -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 ${t('settings.changelog')}</div>
                    </div>
                    <div class="card-body">
                        <button class="btn btn-secondary" onclick="window.dashboardApp.showChangelog()">
                            📰 ${t('settings.view_changelog')}
                        </button>
                        <p class="form-hint">${t('settings.changelog_hint')}</p>
                    </div>
                </div>

                <!-- Tour guidé -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎓 ${t('settings.guided_tour')}</div>
                    </div>
                    <div class="card-body">
                        <button class="btn btn-primary" onclick="window.dashboardApp.restartTour()">
                            🚀 ${t('onboarding.restart')}
                        </button>
                        <p class="form-hint">${t('settings.tour_hint')}</p>
                    </div>
                </div>

                <!-- App Shortcuts (PWA) -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🚀 ${t('settings.app_shortcuts') || 'Raccourcis rapides'}</div>
                    </div>
                    <div class="card-body">
                        <p class="form-hint">${t('settings.shortcuts_hint') || 'Accédez rapidement aux fonctionnalités principales depuis votre écran d\'accueil.'}</p>
                        <div class="app-shortcuts-panel">
                            <div class="app-shortcut" onclick="window.dashboardApp.switchTab('dashboard')">
                                <span class="app-shortcut-icon">📊</span>
                                <span class="app-shortcut-label">Dashboard</span>
                            </div>
                            <div class="app-shortcut" onclick="window.dashboardApp.switchTab('checkout')">
                                <span class="app-shortcut-icon">🛒</span>
                                <span class="app-shortcut-label">Checkout</span>
                            </div>
                            <div class="app-shortcut" onclick="window.dashboardApp.switchTab('profiles')">
                                <span class="app-shortcut-icon">👤</span>
                                <span class="app-shortcut-label">Profils</span>
                            </div>
                            <div class="app-shortcut" onclick="window.dashboardApp.switchTab('sites-config')">
                                <span class="app-shortcut-icon">🌐</span>
                                <span class="app-shortcut-label">Sites</span>
                            </div>
                            <div class="app-shortcut" onclick="window.dashboardApp.showCommandPalette()">
                                <span class="app-shortcut-icon">⌨️</span>
                                <span class="app-shortcut-label">Ctrl+K</span>
                            </div>
                            <div class="app-shortcut" onclick="window.dashboardApp.toggleFullscreen()">
                                <span class="app-shortcut-icon">⛶</span>
                                <span class="app-shortcut-label">Plein écran</span>
                            </div>
                        </div>
                        ${window.navigator?.standalone === undefined ? `
                        <div style="margin-top: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px;">
                            <p style="margin: 0; font-size: 0.85rem;">
                                📱 <strong>${t('settings.install_pwa') || 'Installer l\'app'}</strong><br>
                                <span style="color: var(--text-secondary);">${t('settings.install_pwa_hint') || 'Cliquez sur "Installer" dans votre navigateur pour ajouter le dashboard à votre écran d\'accueil.'}</span>
                            </p>
                        </div>
                        ` : ''}
                    </div>
                </div>
            </div>
        `;

        // Charger la configuration des notifications
        this.loadNotificationsSettings();
    }

    /**
     * Charger et afficher les paramètres de notifications
     */
    async loadNotificationsSettings() {
        const container = document.getElementById('notifications-settings');
        if (!container) return;

        const t = (key) => i18n?.t(key) || key;

        try {
            const response = await fetch('/api/notifications/config');
            const data = await response.json();
            const config = data.config || {};

            container.innerHTML = `
                <div class="form-group">
                    <label>📱 Telegram</label>
                    <div class="input-group">
                        <input type="text" id="notif-telegram-token" class="form-input" 
                               placeholder="Bot Token (ex: 123456:ABC...)" 
                               value="${config.telegram_bot_token || ''}"
                               data-tooltip="${t('settings.telegram_token_hint')}">
                    </div>
                    <div class="input-group mt-1">
                        <input type="text" id="notif-telegram-chat" class="form-input" 
                               placeholder="Chat ID (ex: 123456789)" 
                               value="${config.telegram_chat_id || ''}"
                               data-tooltip="${t('settings.telegram_chat_hint')}">
                    </div>
                    <button class="btn btn-small btn-secondary mt-1" onclick="window.dashboardApp.testTelegram()" data-tooltip="${t('settings.test_connection')}">
                        🧪 Test
                    </button>
                </div>

                <div class="form-group mt-2">
                    <label>💬 Discord</label>
                    <input type="text" id="notif-discord-webhook" class="form-input" 
                           placeholder="Webhook URL (https://discord.com/api/webhooks/...)" 
                           value="${config.discord_webhook || ''}"
                           data-tooltip="${t('settings.discord_webhook_hint')}">
                    <button class="btn btn-small btn-secondary mt-1" onclick="window.dashboardApp.testDiscord()" data-tooltip="${t('settings.test_connection')}">
                        🧪 Test
                    </button>
                </div>

                <div class="form-group mt-2">
                    <label>📧 Email (SMTP)</label>
                    <div class="form-row">
                        <input type="text" id="notif-smtp-host" class="form-input" 
                               placeholder="smtp.gmail.com" value="${config.email_smtp_host || ''}">
                        <input type="number" id="notif-smtp-port" class="form-input" style="width: 100px;"
                               placeholder="587" value="${config.email_smtp_port || 587}">
                    </div>
                    <div class="form-row mt-1">
                        <input type="text" id="notif-smtp-user" class="form-input" 
                               placeholder="user@gmail.com" value="${config.email_smtp_user || ''}">
                        <input type="password" id="notif-smtp-password" class="form-input" 
                               placeholder="••••••••" value="${config.email_smtp_password || ''}">
                    </div>
                    <input type="email" id="notif-email-to" class="form-input mt-1" 
                           placeholder="Destinataire: email@example.com" value="${config.email_to || ''}">
                </div>

                <div class="form-group mt-2">
                    <label class="checkbox-label">
                        <input type="checkbox" id="notif-on-success" ${config.notify_on_success !== false ? 'checked' : ''}>
                        <span>✅ ${t('settings.notify_on_success')}</span>
                    </label>
                </div>
                <div class="form-group">
                    <label class="checkbox-label">
                        <input type="checkbox" id="notif-on-failure" ${config.notify_on_failure !== false ? 'checked' : ''}>
                        <span>❌ ${t('settings.notify_on_failure')}</span>
                    </label>
                </div>

                <div class="form-group mt-3" style="border-top: 1px solid var(--border-color); padding-top: 1rem;">
                    <label>🌙 ${t('settings.quiet_hours')}</label>
                    <div class="form-group">
                        <label class="checkbox-label">
                            <input type="checkbox" id="notif-quiet-enabled" ${config.quiet_hours_enabled ? 'checked' : ''}>
                            <span>${t('settings.quiet_hours_enabled')}</span>
                        </label>
                    </div>
                    <div class="form-row mt-1">
                        <div style="flex: 1;">
                            <label style="font-size: 0.85rem; color: var(--text-secondary);">${t('settings.quiet_hours_start')}</label>
                            <input type="time" id="notif-quiet-start" class="form-input" value="${config.quiet_hours_start || '23:00'}">
                        </div>
                        <div style="flex: 1;">
                            <label style="font-size: 0.85rem; color: var(--text-secondary);">${t('settings.quiet_hours_end')}</label>
                            <input type="time" id="notif-quiet-end" class="form-input" value="${config.quiet_hours_end || '08:00'}">
                        </div>
                    </div>
                    <div class="form-group mt-1">
                        <label class="checkbox-label">
                            <input type="checkbox" id="notif-quiet-bypass" ${config.quiet_hours_bypass_urgent !== false ? 'checked' : ''}>
                            <span>${t('settings.quiet_hours_bypass')}</span>
                        </label>
                    </div>
                </div>

                <button class="btn btn-primary mt-2" onclick="window.dashboardApp.saveNotificationsConfig()">
                    💾 ${t('settings.save_notifications')}
                </button>

                <div class="form-group mt-3" style="border-top: 1px solid var(--border-color); padding-top: 1rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <label>📜 ${t('settings.alert_history')}</label>
                        <button class="btn btn-small btn-secondary" onclick="window.dashboardApp.loadAlertHistory()">🔄 ${t('action.refresh') || 'Actualiser'}</button>
                    </div>
                    <div id="alert-history-container" style="max-height: 300px; overflow-y: auto; margin-top: 0.5rem;">
                        <p style="color: var(--text-secondary); font-size: 0.85rem;">${t('settings.alert_history_hint')}</p>
                    </div>
                    <button class="btn btn-small btn-danger mt-1" onclick="window.dashboardApp.clearAlertHistory()">${t('settings.clear_history')}</button>
                </div>
            `;

            // Charger automatiquement l'historique
            this.loadAlertHistory();
        } catch (e) {
            container.innerHTML = `<p class="text-danger">${t('settings.notifications_error')}</p>`;
        }
    }

    /**
     * Sauvegarder la configuration des notifications
     */
    async saveNotificationsConfig() {
        const config = {
            telegram_bot_token: document.getElementById('notif-telegram-token')?.value.trim() || '',
            telegram_chat_id: document.getElementById('notif-telegram-chat')?.value.trim() || '',
            discord_webhook: document.getElementById('notif-discord-webhook')?.value.trim() || '',
            email_smtp_host: document.getElementById('notif-smtp-host')?.value.trim() || '',
            email_smtp_port: parseInt(document.getElementById('notif-smtp-port')?.value) || 587,
            email_smtp_user: document.getElementById('notif-smtp-user')?.value.trim() || '',
            email_smtp_password: document.getElementById('notif-smtp-password')?.value || '',
            email_to: document.getElementById('notif-email-to')?.value.trim() || '',
            notify_on_success: document.getElementById('notif-on-success')?.checked !== false,
            notify_on_failure: document.getElementById('notif-on-failure')?.checked !== false,
            // Quiet hours
            quiet_hours_enabled: document.getElementById('notif-quiet-enabled')?.checked || false,
            quiet_hours_start: document.getElementById('notif-quiet-start')?.value || '23:00',
            quiet_hours_end: document.getElementById('notif-quiet-end')?.value || '08:00',
            quiet_hours_bypass_urgent: document.getElementById('notif-quiet-bypass')?.checked !== false
        };

        try {
            const response = await fetch('/api/notifications/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });
            const data = await response.json();
            if (data.success) {
                this.showSuccess(i18n?.t('settings.notifications_saved') || 'Configuration sauvegardée');
            } else {
                this.showError(data.error || 'Erreur');
            }
        } catch (e) {
            this.showError('Erreur de connexion');
        }
    }

    /**
     * Charger l'historique des alertes
     */
    async loadAlertHistory() {
        const container = document.getElementById('alert-history-container');
        if (!container) return;

        try {
            const response = await fetch('/api/notifications/history', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ limit: 50 })
            });
            const data = await response.json();
            
            if (data.history && data.history.length > 0) {
                container.innerHTML = `
                    <div class="alert-history-list" style="display: flex; flex-direction: column; gap: 8px;">
                        ${data.history.map(alert => `
                            <div class="alert-history-item" style="display: flex; align-items: center; gap: 8px; padding: 8px; background: var(--bg-secondary); border-radius: 6px; font-size: 0.85rem;">
                                <span style="font-size: 1.2rem;">${this.getChannelIcon(alert.channel)}</span>
                                <span style="color: ${alert.success ? 'var(--success)' : 'var(--danger)'};">${alert.success ? '✓' : '✗'}</span>
                                <span style="flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${alert.title}</span>
                                <span style="color: var(--text-tertiary); font-size: 0.75rem;">${new Date(alert.timestamp).toLocaleString()}</span>
                            </div>
                        `).join('')}
                    </div>
                `;
            } else {
                container.innerHTML = `<p style="color: var(--text-secondary); font-size: 0.85rem; text-align: center; padding: 1rem;">${i18n?.t('settings.no_alerts') || 'Aucune alerte envoyée'}</p>`;
            }
        } catch (e) {
            container.innerHTML = `<p class="text-danger">Erreur de chargement</p>`;
        }
    }

    getChannelIcon(channel) {
        const icons = {
            telegram: '📱',
            discord: '💬',
            email: '📧',
            webhook: '🔗'
        };
        return icons[channel] || '📢';
    }

    /**
     * Effacer l'historique des alertes
     */
    async clearAlertHistory() {
        if (!confirm(i18n?.t('settings.confirm_clear_history') || 'Effacer tout l\'historique des alertes ?')) {
            return;
        }

        try {
            await fetch('/api/notifications/history/clear', { method: 'POST' });
            this.loadAlertHistory();
            this.showSuccess(i18n?.t('settings.history_cleared') || 'Historique effacé');
        } catch (e) {
            this.showError('Erreur');
        }
    }

    /**
     * Tester la connexion Telegram
     */
    async testTelegram() {
        const token = document.getElementById('notif-telegram-token')?.value.trim();
        const chatId = document.getElementById('notif-telegram-chat')?.value.trim();
        
        if (!token || !chatId) {
            this.showError('Token et Chat ID requis');
            return;
        }

        try {
            const response = await fetch('/api/notifications/test', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ channel: 'telegram', token, chat_id: chatId })
            });
            const data = await response.json();
            if (data.success) {
                this.showSuccess('✅ Message Telegram envoyé !');
            } else {
                this.showError(data.error || 'Échec du test');
            }
        } catch (e) {
            this.showError('Erreur de connexion');
        }
    }

    /**
     * Tester la connexion Discord
     */
    async testDiscord() {
        const webhook = document.getElementById('notif-discord-webhook')?.value.trim();
        
        if (!webhook) {
            this.showError('Webhook URL requis');
            return;
        }

        try {
            const response = await fetch('/api/notifications/test', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ channel: 'discord', webhook })
            });
            const data = await response.json();
            if (data.success) {
                this.showSuccess('✅ Message Discord envoyé !');
            } else {
                this.showError(data.error || 'Échec du test');
            }
        } catch (e) {
            this.showError('Erreur de connexion');
        }
    }

    /**
     * Afficher le changelog
     */
    showChangelog() {
        const changelog = `
            <div class="changelog-content">
                <h3>🚀 Version 2.3.0</h3>
                <ul>
                    <li>✨ <strong>Thème Auto</strong> - Suit les préférences système (clair/sombre)</li>
                    <li>📱 <strong>Notifications Telegram/Discord</strong> - Configuration intégrée</li>
                    <li>📋 <strong>Import/Export Profils</strong> - Sauvegardez et restaurez vos profils</li>
                    <li>💡 <strong>Tooltips améliorés</strong> - Aide contextuelle au survol</li>
                    <li>📊 <strong>Sparklines</strong> - Mini-graphiques inline dans les tableaux</li>
                </ul>
                
                <h3>🔧 Version 2.2.0</h3>
                <ul>
                    <li>🔌 WebSocket temps réel pour logs</li>
                    <li>📱 Mode PWA (installation sur écran d'accueil)</li>
                    <li>📄 Export PDF des rapports</li>
                    <li>🎛️ Widgets configurables (drag & drop)</li>
                </ul>
                
                <h3>🎨 Version 2.1.0</h3>
                <ul>
                    <li>Onglet Settings séparé</li>
                    <li>5 thèmes (Light, Dark, Nord, Dracula, Solarized)</li>
                    <li>Internationalisation FR/EN</li>
                </ul>
            </div>
        `;

        // Créer le modal
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'changelog-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="document.getElementById('changelog-modal').remove()"></div>
            <div class="modal-content" style="max-width: 600px;">
                <div class="modal-header">
                    <h3>📋 Changelog</h3>
                    <button class="btn-icon" onclick="document.getElementById('changelog-modal').remove()">✕</button>
                </div>
                <div class="modal-body">
                    ${changelog}
                </div>
                <div class="modal-footer">
                    <button class="btn btn-primary" onclick="document.getElementById('changelog-modal').remove()">Fermer</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        modal.style.display = 'flex';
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
     * RENDU: Onglet System - Phase 12 Multi-Instance & Enterprise (restructuré avec sous-tabs)
     */
    renderSystem() {
        const currentSubTab = this.currentSubTab['system'] || 'instances';
        this.renderSubSection('system', currentSubTab);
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
     * Ouvrir le modal Site Recorder
     */
    openSiteRecorder() {
        // Créer le modal dynamiquement
        let modal = document.getElementById('site-recorder-modal');
        if (!modal) {
            modal = document.createElement('div');
            modal.id = 'site-recorder-modal';
            modal.className = 'modal';
            document.body.appendChild(modal);
        }

        const profiles = this.data.profiles || [];
        const urls = this.data.urls || [];
        const configs = (this.data.configs || []).filter(c => !c.name.startsWith('_'));

        modal.innerHTML = `
            <div class="modal-backdrop" onclick="document.getElementById('site-recorder-modal').style.display='none'"></div>
            <div class="modal-content" style="max-width: 550px;">
                <div class="modal-header" style="background: linear-gradient(135deg, #10b981 0%, #059669 100%); color: white;">
                    <h3 style="color: white;">🎬 Site Recorder</h3>
                    <button class="btn-icon" style="color: white;" onclick="document.getElementById('site-recorder-modal').style.display='none'">✕</button>
                </div>
                <div class="modal-body" style="padding: 1.5rem;">
                    <p style="margin-bottom: 1.5rem; color: var(--text-secondary);">
                        Enregistrez une session de checkout pour créer automatiquement une configuration de site.
                    </p>

                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: block; margin-bottom: 0.5rem; font-weight: 600; color: var(--text-primary);">Profil</label>
                        <select id="recorder-profile" class="form-input" style="width: 100%;">
                            <option value="">— Sélectionner un profil —</option>
                            <option value="__auto__">Auto (générer un profil)</option>
                            ${profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: block; margin-bottom: 0.5rem; font-weight: 600; color: var(--text-primary);">Navigateur</label>
                        <select id="recorder-browser-type" class="form-input" style="width: 100%;">
                            <option value="camoufox">🦊 Camoufox / SwiftFox (recommandé)</option>
                            <option value="chromium">🌐 Chromium Standard</option>
                            <option value="chromium-fp">🎭 fingerprint-chromium</option>
                            <option value="nodriver">🔒 Undetected Chromium</option>
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">
                            <span style="font-weight: 600; color: var(--text-primary);">URL du site</span>
                            <div style="display: flex; gap: 0.25rem;">
                                <button type="button" class="recorder-url-tab active" data-tab="urls" onclick="window.dashboardApp.switchRecorderUrlTab('urls')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--accent-color); color: white; cursor: pointer;">urls.txt</button>
                                <button type="button" class="recorder-url-tab" data-tab="configs" onclick="window.dashboardApp.switchRecorderUrlTab('configs')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--bg-secondary); color: var(--text-secondary); cursor: pointer;">Site Configs</button>
                                <button type="button" class="recorder-url-tab" data-tab="manual" onclick="window.dashboardApp.switchRecorderUrlTab('manual')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--bg-secondary); color: var(--text-secondary); cursor: pointer;">Manuel</button>
                                <button type="button" class="recorder-url-tab" data-tab="auth" onclick="window.dashboardApp.switchRecorderUrlTab('auth')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--bg-secondary); color: var(--text-secondary); cursor: pointer;">Auth Type</button>
                            </div>
                        </label>

                        <!-- Source: urls.txt -->
                        <div id="recorder-src-urls" style="display: block;">
                            <select id="recorder-url-select" class="form-input" style="width: 100%;" onchange="document.getElementById('recorder-url-hidden').value = this.value">
                                <option value="">— Choisir depuis urls.txt (${urls.length}) —</option>
                                ${urls.map(u => {
                                    const display = u.length > 55 ? u.substring(0, 55) + '...' : u;
                                    return `<option value="${u}" title="${u}">${display}</option>`;
                                }).join('')}
                            </select>
                        </div>

                        <!-- Source: Site Configs -->
                        <div id="recorder-src-configs" style="display: none;">
                            <select id="recorder-config-select" class="form-input" style="width: 100%;" onchange="document.getElementById('recorder-url-hidden').value = this.options[this.selectedIndex]?.dataset?.domain || ''">
                                <option value="">— Choisir depuis Site Configs (${configs.length}) —</option>
                                ${configs.map(c => {
                                    const domains = c.domains ? c.domains.join(', ') : c.name;
                                    return `<option value="${c.name}" data-domain="https://${(c.domains && c.domains[0]) || c.name}" title="${domains}">${c.name} — ${domains}</option>`;
                                }).join('')}
                            </select>
                        </div>

                        <!-- Source: Manuel -->
                        <div id="recorder-src-manual" style="display: none;">
                            <div style="display: flex; gap: 0.5rem;">
                                <input type="url" id="recorder-url-manual" class="form-input" style="flex: 1;" placeholder="https://example.com/checkout" oninput="document.getElementById('recorder-url-hidden').value = this.value">
                                <button type="button" class="btn btn-secondary" onclick="window.dashboardApp.addRecorderUrlToList()" title="Ajouter à urls.txt" style="padding: 0.4rem 0.6rem; font-size: 0.8rem; white-space: nowrap;">+ urls.txt</button>
                            </div>
                        </div>

                        <!-- Source: Auth Type -->
                        <div id="recorder-src-auth" style="display: none;">
                            <select id="recorder-auth-select" class="form-input" style="width: 100%;" onchange="document.getElementById('recorder-url-hidden').value = this.value">
                                <option value="">— Chargement... —</option>
                            </select>
                        </div>

                        <input type="hidden" id="recorder-url-hidden" value="">
                    </div>

                </div>
                <div class="modal-footer" style="background: var(--bg-tertiary);">
                    <button class="btn btn-secondary" onclick="document.getElementById('site-recorder-modal').style.display='none'">Annuler</button>
                    <button class="btn btn-success" onclick="window.dashboardApp.launchSiteRecorder()" style="background: linear-gradient(135deg, #10b981 0%, #059669 100%);">
                        🎬 Démarrer l'enregistrement
                    </button>
                </div>
            </div>
        `;

        modal.style.display = 'flex';
    }

    /**
     * Basculer entre les onglets de source URL dans le Site Recorder
     */
    switchRecorderUrlTab(tab) {
        // Masquer toutes les sources
        ['urls', 'configs', 'manual', 'auth'].forEach(t => {
            const el = document.getElementById(`recorder-src-${t}`);
            if (el) el.style.display = 'none';
        });
        // Afficher la source sélectionnée
        const target = document.getElementById(`recorder-src-${tab}`);
        if (target) target.style.display = 'block';

        // Mettre à jour le style des onglets
        document.querySelectorAll('.recorder-url-tab').forEach(btn => {
            if (btn.dataset.tab === tab) {
                btn.style.background = 'var(--accent-color)';
                btn.style.color = 'white';
            } else {
                btn.style.background = 'var(--bg-secondary)';
                btn.style.color = 'var(--text-secondary)';
            }
        });

        // Reset la valeur cachée
        document.getElementById('recorder-url-hidden').value = '';

        // Charger les sites auth si pas encore fait
        if (tab === 'auth' && !this._authSitesLoaded) {
            this.loadAuthSitesSelect();
        }
    }

    /**
     * Charger les sites par type d'auth dans le select du recorder
     */
    async loadAuthSitesSelect() {
        const select = document.getElementById('recorder-auth-select');
        if (!select) return;

        try {
            const resp = await fetch('/api/auth-sites');
            if (!resp.ok) throw new Error('Fetch failed');
            const data = await resp.json();
            const sites = data.sites || [];

            if (sites.length === 0) {
                select.innerHTML = '<option value="">— Aucun site disponible —</option>';
                return;
            }

            // Grouper par auth_type
            const groups = {};
            const labels = {
                zero_dollar: 'Zero Dollar ($0 auth)',
                one_dollar: 'One Dollar ($1 auth)',
                trial: 'Trial (essai gratuit)',
                donation: 'Donation',
                preauth: 'Pre-auth'
            };

            for (const site of sites) {
                const type = site.auth_type || 'other';
                if (!groups[type]) groups[type] = [];
                groups[type].push(site);
            }

            let html = `<option value="">— Sites par Auth Type (${sites.length}) —</option>`;
            for (const [type, list] of Object.entries(groups)) {
                const label = labels[type] || type;
                html += `<optgroup label="${label} (${list.length})">`;
                for (const s of list) {
                    const display = s.name + (s.psp ? ` [${s.psp}]` : '') + (s.currency ? ` ${s.currency}` : '');
                    html += `<option value="${s.url}" title="${s.notes || s.url}">${display}</option>`;
                }
                html += '</optgroup>';
            }

            select.innerHTML = html;
            this._authSitesLoaded = true;
        } catch (e) {
            console.error('[recorder] Erreur chargement auth sites:', e);
            select.innerHTML = '<option value="">— Erreur chargement —</option>';
        }
    }

    /**
     * Ajouter une URL saisie manuellement à urls.txt
     */
    async addRecorderUrlToList() {
        const input = document.getElementById('recorder-url-manual');
        const url = input?.value?.trim();
        if (!url || !url.startsWith('http')) {
            this.showError('Entrez une URL valide');
            return;
        }

        const urls = [...(this.data.urls || [])];
        if (urls.includes(url)) {
            this.showSuccess('URL déjà dans la liste');
            return;
        }

        urls.push(url);
        try {
            const resp = await fetch('/api/urls', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ urls })
            });
            if (resp.ok) {
                this.data.urls = urls;
                this.showSuccess('URL ajoutée à urls.txt');
                // Rafraîchir le select urls.txt
                const select = document.getElementById('recorder-url-select');
                if (select) {
                    const opt = document.createElement('option');
                    opt.value = url;
                    opt.textContent = url.length > 55 ? url.substring(0, 55) + '...' : url;
                    opt.title = url;
                    select.appendChild(opt);
                }
            } else {
                this.showError('Erreur sauvegarde urls.txt');
            }
        } catch (e) {
            console.error('[recorder] Erreur ajout URL:', e);
            this.showError('Erreur sauvegarde');
        }
    }

    /**
     * Sauvegarder les réglages du Hybrid Checkout dans localStorage
     */
    saveHybridSettings() {
        try {
            const activeTab = document.querySelector('.hybrid-url-tab[style*="accent-color"], .hybrid-url-tab.active')?.dataset?.tab || 'urls';
            const settings = {
                profile: document.getElementById('hybrid-profile')?.value || '',
                config: document.getElementById('hybrid-config')?.value || '',
                urlTab: activeTab,
                urlFromUrls: document.getElementById('hybrid-url-select')?.value || '',
                urlFromConfigs: document.getElementById('hybrid-config-select')?.value || '',
                urlManual: document.getElementById('hybrid-url-manual')?.value || '',
                urlFromAuth: document.getElementById('hybrid-auth-select')?.value || '',
                learn: document.getElementById('hybrid-learn')?.checked ?? true,
                preflight: document.getElementById('hybrid-preflight')?.checked ?? true,
            };
            localStorage.setItem('swiftfox_hybrid_settings', JSON.stringify(settings));
        } catch (e) {
            console.warn('[hybrid] Erreur sauvegarde settings:', e);
        }
    }

    /**
     * Restaurer les réglages du Hybrid Checkout depuis localStorage
     */
    restoreHybridSettings() {
        try {
            const raw = localStorage.getItem('swiftfox_hybrid_settings');
            if (!raw) return;
            const s = JSON.parse(raw);

            const setSelect = (id, val) => {
                const el = document.getElementById(id);
                if (!el || !val) return;
                for (const opt of el.options) {
                    if (opt.value === val) { el.value = val; return; }
                }
            };

            setSelect('hybrid-profile', s.profile);
            setSelect('hybrid-config', s.config);

            if (s.urlTab) this.switchHybridUrlTab(s.urlTab);

            setSelect('hybrid-url-select', s.urlFromUrls);
            setSelect('hybrid-config-select', s.urlFromConfigs);
            if (s.urlManual) {
                const manual = document.getElementById('hybrid-url-manual');
                if (manual) manual.value = s.urlManual;
            }

            // Restaurer la valeur hidden en fonction de l'onglet actif
            const hidden = document.getElementById('hybrid-url-hidden');
            if (hidden) {
                if (s.urlTab === 'urls' && s.urlFromUrls) hidden.value = s.urlFromUrls;
                else if (s.urlTab === 'configs') {
                    const sel = document.getElementById('hybrid-config-select');
                    hidden.value = sel?.options[sel.selectedIndex]?.dataset?.domain || '';
                }
                else if (s.urlTab === 'manual' && s.urlManual) hidden.value = s.urlManual;
                else if (s.urlTab === 'auth' && s.urlFromAuth) hidden.value = s.urlFromAuth;
            }

            // Auth tab: restaurer après chargement async
            if (s.urlTab === 'auth' && s.urlFromAuth) {
                const tryRestore = () => {
                    const sel = document.getElementById('hybrid-auth-select');
                    if (sel && sel.options.length > 1) {
                        for (const opt of sel.options) {
                            if (opt.value === s.urlFromAuth) { sel.value = s.urlFromAuth; break; }
                        }
                        if (hidden) hidden.value = sel.value;
                    } else {
                        setTimeout(tryRestore, 300);
                    }
                };
                setTimeout(tryRestore, 300);
            }

            if (typeof s.learn === 'boolean') {
                const el = document.getElementById('hybrid-learn');
                if (el) el.checked = s.learn;
            }
            if (typeof s.preflight === 'boolean') {
                const el = document.getElementById('hybrid-preflight');
                if (el) el.checked = s.preflight;
            }
        } catch (e) {
            console.warn('[hybrid] Erreur restauration settings:', e);
        }
    }

    /**
     * Basculer entre les onglets de source URL dans le Hybrid Checkout
     */
    switchHybridUrlTab(tab) {
        ['urls', 'configs', 'manual', 'auth'].forEach(t => {
            const el = document.getElementById(`hybrid-src-${t}`);
            if (el) el.style.display = 'none';
        });
        const target = document.getElementById(`hybrid-src-${tab}`);
        if (target) target.style.display = 'block';

        document.querySelectorAll('.hybrid-url-tab').forEach(btn => {
            if (btn.dataset.tab === tab) {
                btn.style.background = 'var(--accent-color)';
                btn.style.color = 'white';
            } else {
                btn.style.background = 'var(--bg-secondary)';
                btn.style.color = 'var(--text-secondary)';
            }
        });

        document.getElementById('hybrid-url-hidden').value = '';

        if (tab === 'auth' && !this._hybridAuthSitesLoaded) {
            this.loadHybridAuthSitesSelect();
        }
    }

    /**
     * Charger les sites par type d'auth dans le select du hybrid checkout
     */
    async loadHybridAuthSitesSelect() {
        const select = document.getElementById('hybrid-auth-select');
        if (!select) return;

        try {
            const resp = await fetch('/api/auth-sites');
            if (!resp.ok) throw new Error('Fetch failed');
            const data = await resp.json();
            const sites = data.sites || [];

            if (sites.length === 0) {
                select.innerHTML = '<option value="">— Aucun site disponible —</option>';
                return;
            }

            const groups = {};
            const labels = {
                zero_dollar: 'Zero Dollar ($0 auth)',
                one_dollar: 'One Dollar ($1 auth)',
                trial: 'Trial (essai gratuit)',
                donation: 'Donation',
                preauth: 'Pre-auth'
            };

            for (const site of sites) {
                const type = site.auth_type || 'other';
                if (!groups[type]) groups[type] = [];
                groups[type].push(site);
            }

            let html = `<option value="">— Sites par Auth Type (${sites.length}) —</option>`;
            for (const [type, list] of Object.entries(groups)) {
                const label = labels[type] || type;
                html += `<optgroup label="${label} (${list.length})">`;
                for (const s of list) {
                    const display = s.name + (s.psp ? ` [${s.psp}]` : '') + (s.currency ? ` ${s.currency}` : '');
                    html += `<option value="${s.url}" title="${s.notes || s.url}">${display}</option>`;
                }
                html += '</optgroup>';
            }

            select.innerHTML = html;
            this._hybridAuthSitesLoaded = true;
        } catch (e) {
            console.error('[hybrid] Erreur chargement auth sites:', e);
            select.innerHTML = '<option value="">— Erreur chargement —</option>';
        }
    }

    /**
     * Ajouter une URL saisie manuellement à urls.txt depuis le Hybrid Checkout
     */
    async addHybridUrlToList() {
        const input = document.getElementById('hybrid-url-manual');
        const url = input?.value?.trim();
        if (!url || !url.startsWith('http')) {
            this.showError('Entrez une URL valide');
            return;
        }

        const urls = [...(this.data.urls || [])];
        if (urls.includes(url)) {
            this.showSuccess('URL déjà dans la liste');
            return;
        }

        urls.push(url);
        try {
            const resp = await fetch('/api/urls', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ urls })
            });
            if (resp.ok) {
                this.data.urls = urls;
                this.showSuccess('URL ajoutée à urls.txt');
                const select = document.getElementById('hybrid-url-select');
                if (select) {
                    const opt = document.createElement('option');
                    opt.value = url;
                    opt.textContent = url.length > 55 ? url.substring(0, 55) + '...' : url;
                    opt.title = url;
                    select.appendChild(opt);
                }
            } else {
                this.showError('Erreur sauvegarde urls.txt');
            }
        } catch (e) {
            console.error('[hybrid] Erreur ajout URL:', e);
            this.showError('Erreur sauvegarde');
        }
    }

    /**
     * Ouvrir le modal Hybrid Checkout
     */
    openHybridCheckout() {
        let modal = document.getElementById('hybrid-checkout-modal');
        if (!modal) {
            modal = document.createElement('div');
            modal.id = 'hybrid-checkout-modal';
            modal.className = 'modal';
            document.body.appendChild(modal);
        }
        
        const profiles = this.data.profiles || [];
        const configs = (this.data.configs || []).filter(c => !c.name.startsWith('_'));
        const urls = this.data.urls || [];

        modal.innerHTML = `
            <div class="modal-backdrop" onclick="document.getElementById('hybrid-checkout-modal').style.display='none'"></div>
            <div class="modal-content" style="max-width: 550px;">
                <div class="modal-header" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: white;">
                    <h3 style="color: white;">🔄 Checkout Hybride</h3>
                    <button class="btn-icon" style="color: white;" onclick="document.getElementById('hybrid-checkout-modal').style.display='none'">✕</button>
                </div>
                <div class="modal-body" style="padding: 1.5rem;">
                    <p style="margin-bottom: 1.5rem; color: var(--text-secondary);">
                        Exécutez un checkout tout en améliorant automatiquement la configuration du site.
                    </p>

                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: block; margin-bottom: 0.5rem; font-weight: 600; color: var(--text-primary);">Profil</label>
                        <select id="hybrid-profile" class="form-input" style="width: 100%;">
                            <option value="">— Sélectionner un profil —</option>
                            <option value="__auto__">Auto (générer un profil)</option>
                            ${profiles.map(p => `<option value="${p.name}">${p.name}</option>`).join('')}
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: block; margin-bottom: 0.5rem; font-weight: 600; color: var(--text-primary);">Configuration</label>
                        <select id="hybrid-config" class="form-input" style="width: 100%;">
                            <option value="">— Sélectionner une config —</option>
                            ${configs.map(c => `<option value="${c.name}">${c.name}</option>`).join('')}
                        </select>
                    </div>

                    <div class="form-group" style="margin-bottom: 1rem;">
                        <label style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 0.5rem;">
                            <span style="font-weight: 600; color: var(--text-primary);">URL du site</span>
                            <div style="display: flex; gap: 0.25rem;">
                                <button type="button" class="hybrid-url-tab active" data-tab="urls" onclick="window.dashboardApp.switchHybridUrlTab('urls')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--accent-color); color: white; cursor: pointer;">urls.txt</button>
                                <button type="button" class="hybrid-url-tab" data-tab="configs" onclick="window.dashboardApp.switchHybridUrlTab('configs')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--bg-secondary); color: var(--text-secondary); cursor: pointer;">Site Configs</button>
                                <button type="button" class="hybrid-url-tab" data-tab="manual" onclick="window.dashboardApp.switchHybridUrlTab('manual')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--bg-secondary); color: var(--text-secondary); cursor: pointer;">Manuel</button>
                                <button type="button" class="hybrid-url-tab" data-tab="auth" onclick="window.dashboardApp.switchHybridUrlTab('auth')" style="font-size: 0.7rem; padding: 2px 8px; border-radius: 4px; border: 1px solid var(--border-color); background: var(--bg-secondary); color: var(--text-secondary); cursor: pointer;">Auth Type</button>
                            </div>
                        </label>

                        <!-- Source: urls.txt -->
                        <div id="hybrid-src-urls" style="display: block;">
                            <select id="hybrid-url-select" class="form-input" style="width: 100%;" onchange="document.getElementById('hybrid-url-hidden').value = this.value">
                                <option value="">— Choisir depuis urls.txt (${urls.length}) —</option>
                                ${urls.map(u => {
                                    const display = u.length > 55 ? u.substring(0, 55) + '...' : u;
                                    return `<option value="${u}" title="${u}">${display}</option>`;
                                }).join('')}
                            </select>
                        </div>

                        <!-- Source: Site Configs -->
                        <div id="hybrid-src-configs" style="display: none;">
                            <select id="hybrid-config-select" class="form-input" style="width: 100%;" onchange="document.getElementById('hybrid-url-hidden').value = this.options[this.selectedIndex]?.dataset?.domain || ''">
                                <option value="">— Choisir depuis Site Configs (${configs.length}) —</option>
                                ${configs.map(c => {
                                    const domains = c.domains ? c.domains.join(', ') : c.name;
                                    return `<option value="${c.name}" data-domain="https://${(c.domains && c.domains[0]) || c.name}" title="${domains}">${c.name} — ${domains}</option>`;
                                }).join('')}
                            </select>
                        </div>

                        <!-- Source: Manuel -->
                        <div id="hybrid-src-manual" style="display: none;">
                            <div style="display: flex; gap: 0.5rem;">
                                <input type="url" id="hybrid-url-manual" class="form-input" style="flex: 1;" placeholder="https://example.com/checkout" oninput="document.getElementById('hybrid-url-hidden').value = this.value">
                                <button type="button" class="btn btn-secondary" onclick="window.dashboardApp.addHybridUrlToList()" title="Ajouter à urls.txt" style="padding: 0.4rem 0.6rem; font-size: 0.8rem; white-space: nowrap;">+ urls.txt</button>
                            </div>
                        </div>

                        <!-- Source: Auth Type -->
                        <div id="hybrid-src-auth" style="display: none;">
                            <select id="hybrid-auth-select" class="form-input" style="width: 100%;" onchange="document.getElementById('hybrid-url-hidden').value = this.value">
                                <option value="">— Chargement... —</option>
                            </select>
                        </div>

                        <input type="hidden" id="hybrid-url-hidden" value="">
                    </div>

                    <div style="display: flex; gap: 1rem;">
                        <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer; flex: 1;" title="Quand une étape bloque, le checkout se met en pause et vous laisse cliquer manuellement. Vos actions sont capturées et proposées en fin de session pour enrichir automatiquement le site_config.">
                            <input type="checkbox" id="hybrid-learn" checked style="width: 18px; height: 18px;">
                            <span style="color: var(--text-secondary); font-size: 0.9rem;">Mode apprentissage <small style="color: var(--text-tertiary);">(?)</small></span>
                        </label>
                        <label style="display: flex; align-items: center; gap: 0.5rem; cursor: pointer; flex: 1;" title="Exécute le checkout sans finaliser l'achat. Permet de tester le parcours et valider les sélecteurs sans passer commande réellement.">
                            <input type="checkbox" id="hybrid-preflight" checked style="width: 18px; height: 18px;">
                            <span style="color: var(--text-secondary); font-size: 0.9rem;">Mode pre-flight <small style="color: var(--text-tertiary);">(?)</small></span>
                        </label>
                    </div>
                </div>
                <div class="modal-footer" style="background: var(--bg-tertiary);">
                    <button class="btn btn-secondary" onclick="document.getElementById('hybrid-checkout-modal').style.display='none'">Annuler</button>
                    <button class="btn" onclick="window.dashboardApp.launchHybridCheckout()" style="background: linear-gradient(135deg, #f59e0b 0%, #d97706 100%); color: white; border: none;">
                        🔄 Lancer le checkout
                    </button>
                </div>
            </div>
        `;
        
        modal.style.display = 'flex';
        this.restoreHybridSettings();
    }

    /**
     * Lancer Site Recorder
     */
    async launchSiteRecorder() {
        let profile = document.getElementById('recorder-profile')?.value;
        const browser = document.getElementById('recorder-browser-type')?.value || 'camoufox';
        const url = document.getElementById('recorder-url-hidden')?.value || document.getElementById('recorder-url')?.value;

        if (!profile) {
            this.showError('Sélectionnez un profil');
            return;
        }
        if (!url || !url.startsWith('http')) {
            this.showError('Entrez une URL valide');
            return;
        }

        // Auto-génération de profil
        if (profile === '__auto__') {
            try {
                const ts = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
                const autoName = `Auto_${ts}`;
                const resp = await fetch('/api/profiles/create', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: autoName })
                });
                if (!resp.ok) {
                    const err = await resp.json().catch(() => ({}));
                    this.showError(`Erreur création profil auto: ${err.error || 'Erreur inconnue'}`);
                    return;
                }
                profile = autoName;
                this.showSuccess(`Profil auto créé: ${autoName}`);
            } catch (e) {
                console.error('[recorder] Erreur auto-profil:', e);
                this.showError('Erreur création profil auto');
                return;
            }
        }

        // Fermer la modale
        const modal = document.getElementById('site-recorder-modal');
        if (modal) modal.style.display = 'none';

        this.showSuccess(`🎬 Lancement Site Recorder (${browser})...`);

        try {
            const resp = await fetch('/api/recorder/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ profile, browser, url })
            });
            const data = await resp.json();
            if (data.success) {
                this.showSuccess('Site Recorder ouvert dans un nouveau terminal');
            } else {
                this.showError(data.error || 'Erreur lancement recorder');
            }
        } catch (error) {
            console.error('Erreur launch recorder:', error);
            this.showError('Erreur lancement recorder');
        }
    }

    /**
     * Lancer Hybrid Checkout
     */
    async launchHybridCheckout() {
        let profile = document.getElementById('hybrid-profile')?.value;
        const config = document.getElementById('hybrid-config')?.value;
        const url = document.getElementById('hybrid-url-hidden')?.value;

        if (!profile) {
            this.showError('Sélectionnez un profil');
            return;
        }
        if (!config) {
            this.showError('Sélectionnez une config');
            return;
        }
        if (!url || !url.startsWith('http')) {
            this.showError('Sélectionnez ou entrez une URL valide');
            return;
        }

        // Auto-génération de profil
        if (profile === '__auto__') {
            try {
                const ts = new Date().toISOString().replace(/[-:T]/g, '').slice(0, 14);
                const autoName = `Auto_${ts}`;
                const resp = await fetch('/api/profiles/create', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ name: autoName })
                });
                if (!resp.ok) {
                    const err = await resp.json().catch(() => ({}));
                    this.showError(`Erreur création profil auto: ${err.error || 'Erreur inconnue'}`);
                    return;
                }
                profile = autoName;
                this.showSuccess(`Profil auto créé: ${autoName}`);
            } catch (e) {
                console.error('[hybrid] Erreur auto-profil:', e);
                this.showError('Erreur création profil auto');
                return;
            }
        }

        // Sauvegarder les réglages pour la prochaine ouverture
        this.saveHybridSettings();

        // Fermer la modale
        const modal = document.getElementById('hybrid-checkout-modal');
        if (modal) modal.style.display = 'none';

        this.showSuccess('Lancement Hybrid Checkout...');

        try {
            const resp = await fetch('/api/recorder/hybrid/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ profile, url })
            });
            const data = await resp.json();
            if (data.success) {
                this.showSuccess(`Hybrid Checkout lance (session ${data.session_id})`);
            } else {
                this.showError(data.error || 'Erreur lancement hybrid checkout');
            }
        } catch (error) {
            console.error('Erreur launch hybrid:', error);
            this.showError('Erreur lancement hybrid checkout');
        }
    }

    /**
     * RENDU: Onglet Add-ons - Version améliorée avec catégories et filtres
     */
    renderAddons() {
        const container = document.querySelector('#tab-addons .tab-body');
        if (!container) return;

        const t = (key) => i18n?.t(key) || key;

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
                                onclick="window.dashboardApp.setAddonsView('grid')" data-tooltip="${t('config.grid_view')}">
                            <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor">
                                <rect x="1" y="1" width="6" height="6" rx="1"/>
                                <rect x="9" y="1" width="6" height="6" rx="1"/>
                                <rect x="1" y="9" width="6" height="6" rx="1"/>
                                <rect x="9" y="9" width="6" height="6" rx="1"/>
                            </svg>
                        </button>
                        <button class="btn-icon ${state.viewMode === 'list' ? 'active' : ''}" 
                                onclick="window.dashboardApp.setAddonsView('list')" data-tooltip="${t('config.list_view')}">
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
                
                // Si on désactive un addon parent, désactiver aussi ses sous-addons
                if (!enable) {
                    await this.disableChildAddons(name);
                }
                
                await this.loadAllData();
                
                // Mettre à jour la visibilité des onglets
                this.updateAddonTabsVisibility();
            }
        } catch (error) {
            this.showError('Erreur lors de la modification de l\'add-on');
        }
    }

    /**
     * Désactiver les sous-addons quand le parent est désactivé
     */
    async disableChildAddons(parentName) {
        // Mapping des addons parents vers leurs enfants
        const childAddons = {
            'addon-card-checker': [
                'addon-card-checker-3ds',
                'addon-card-checker-analytics', 
                'addon-card-checker-extended',
                'addon-card-checker-ml',
                'addon-card-checker-security',
                'addon-card-checker-integrations',
                'addon-card-checker-advanced'
            ]
        };
        
        const children = childAddons[parentName] || [];
        
        for (const child of children) {
            try {
                await fetch(`/api/addon/${child}`, {
                    method: 'PUT',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ enabled: false })
                });
            } catch (e) {
                console.warn(`Could not disable child addon ${child}:`, e);
            }
        }
        
        if (children.length > 0) {
            this.showInfo(`${children.length} sous-addon(s) désactivé(s) automatiquement`);
        }
    }

    /**
     * Mettre à jour la visibilité des onglets principaux en fonction des addons activés
     */
    updateAddonTabsVisibility() {
        const addons = this.data.addons || {};
        
        // Mapping addon -> tab navigation selector et section
        const addonTabs = {
            'addon-card-checker': { nav: '[data-tab="card-checker"]', section: '#tab-card-checker' },
            'addon-refund': { nav: '[data-tab="refunds"]', section: '#tab-refunds' }
        };
        
        for (const [addonName, selectors] of Object.entries(addonTabs)) {
            const addonInfo = addons[addonName];
            const isEnabled = addonInfo && addonInfo.enabled;
            
            // Masquer/afficher l'onglet dans la navigation
            const navElement = document.querySelector(selectors.nav);
            if (navElement) {
                if (isEnabled) {
                    navElement.style.display = '';
                    navElement.classList.remove('addon-disabled');
                } else {
                    navElement.style.display = 'none';
                    navElement.classList.add('addon-disabled');
                }
            }
            
            // Masquer/afficher la section de contenu
            const sectionElement = document.querySelector(selectors.section);
            if (sectionElement) {
                if (isEnabled) {
                    sectionElement.classList.remove('addon-disabled');
                } else {
                    sectionElement.classList.add('addon-disabled');
                    // Si l'onglet actuel est celui qui est désactivé, revenir au dashboard
                    const tabName = selectors.nav.replace('[data-tab="', '').replace('"]', '');
                    if (this.currentTab === tabName) {
                        this.switchTab('dashboard');
                    }
                }
            }
        }
        
        // Masquer aussi les éléments dans le menu "Plus" qui dépendent d'addons
        document.querySelectorAll('.nav-dropdown-content a[data-addon]').forEach(link => {
            const requiredAddon = link.getAttribute('data-addon');
            const isEnabled = addons[requiredAddon]?.enabled;
            if (isEnabled) {
                link.style.display = '';
            } else {
                link.style.display = 'none';
            }
        });
    }

    /**
     * Rendu de l'onglet Advanced - DEPRECATED
     * Functionality redistributed to new tabs: Dashboard, Checkout, Sites & Config, System, Services, Tests & Debug
     * Kept for backward compatibility - redirects to Dashboard
     */
    renderAdvanced() {
        // Redirect to new Dashboard tab structure
        console.warn('⚠️ renderAdvanced() is deprecated. Features redistributed to new tabs.');
        this.switchTab('dashboard');
    }

    openDiffSection() {
        this.openSectionModal('📊 Config Diff', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.DiffSection) {
                const section = new window.DiffSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module DiffSection non chargé</p>';
            }
        });
    }

    openTestSelectorsSection() {
        this.openSectionModal('🎯 Test Sélecteurs', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.TestSelectorsSection) {
                const section = new window.TestSelectorsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module TestSelectorsSection non chargé</p>';
            }
        });
    }

    openCaptchaSection() {
        this.openSectionModal('🤖 Stats CAPTCHA', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.CaptchaSection) {
                const section = new window.CaptchaSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module CaptchaSection non chargé</p>';
            }
        });
    }

    openMobileSection() {
        this.openSectionModal('📱 Tests Mobile', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.MobileSection) {
                const section = new window.MobileSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module MobileSection non chargé</p>';
            }
        });
    }

    openVideoSection() {
        this.openSectionModal('🎥 Enregistrement Vidéo', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.VideoSection) {
                const section = new window.VideoSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module VideoSection non chargé</p>';
            }
        });
    }

    openProxySection() {
        this.openSectionModal('🌐 Gestion des Proxies', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ProxySection) {
                const section = new window.ProxySection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ProxySection non chargé</p>';
            }
        });
    }

    openQueueSection() {
        this.openSectionModal('📋 File d\'attente', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.QueueSection) {
                const section = new window.QueueSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module QueueSection non chargé</p>';
            }
        });
    }

    openSchedulerSection() {
        this.openSectionModal('⏰ Planificateur', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.SchedulerSection) {
                const section = new window.SchedulerSection(container);
                if (typeof section.init === 'function') {
                    section.init();
                } else {
                    section.render();
                }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module SchedulerSection non chargé</p>';
            }
        });
    }

    openNotificationsSection() {
        this.openSectionModal('🔔 Notifications', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.NotificationsSection) {
                const section = new window.NotificationsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module NotificationsSection non chargé</p>';
            }
        });
    }

    // ===== PHASE 1-5 NEW SECTIONS =====
    
    openRecorderSection() {
        this.openSectionModal('🎬 Site Recorder', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.RecorderSection) {
                const section = new window.RecorderSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module RecorderSection non chargé. Chargez static/js/sections/recorder.js</p>';
            }
        });
    }

    openFingerprintSection() {
        this.openSectionModal('🔐 Fingerprint Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.FingerprintSection) {
                const section = new window.FingerprintSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module FingerprintSection non chargé. Chargez static/js/sections/fp-config.js</p>';
            }
        });
    }

    openAnalyticsSection() {
        this.openSectionModal('📊 Analytics Dashboard', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.AnalyticsSection) {
                const section = new window.AnalyticsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module AnalyticsSection non chargé. Chargez static/js/sections/analytics.js</p>';
            }
        });
    }

    openErrorsSection() {
        this.openSectionModal('🐛 Error Analysis', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ErrorsSection) {
                const section = new window.ErrorsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ErrorsSection non chargé. Chargez static/js/sections/errors.js</p>';
            }
        });
    }

    openCostTrackingSection() {
        this.openSectionModal('💰 Cost Tracking', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.CostTrackingSection) {
                const section = new window.CostTrackingSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module CostTrackingSection non chargé. Chargez static/js/sections/cost-tracking.js</p>';
            }
        });
    }

    openEmailSection() {
        this.openSectionModal('📧 Email Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.EmailSection) {
                const section = new window.EmailSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module EmailSection non chargé. Chargez static/js/sections/email.js</p>';
            }
        });
    }

    openSMSSection() {
        this.openSectionModal('📱 SMS Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.SMSSection) {
                const section = new window.SMSSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module SMSSection non chargé. Chargez static/js/sections/sms.js</p>';
            }
        });
    }

    openScreenshotsSection() {
        this.openSectionModal('📸 Screenshots Gallery', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ScreenshotsSection) {
                const section = new window.ScreenshotsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ScreenshotsSection non chargé. Chargez static/js/sections/screenshots.js</p>';
            }
        });
    }

    openProfilesManagerSection() {
        this.openSectionModal('👥 Profiles Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ProfilesManagerSection) {
                const section = new window.ProfilesManagerSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ProfilesManagerSection non chargé. Chargez static/js/sections/profiles-manager.js</p>';
            }
        });
    }

    openGamificationSection() {
        this.openSectionModal('🎮 Gamification', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.GamificationSection) {
                const section = new window.GamificationSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module GamificationSection non chargé. Chargez static/js/sections/gamification.js</p>';
            }
        });
    }

    openThemesSection() {
        this.openSectionModal('🎨 Themes Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ThemesSection) {
                const section = new window.ThemesSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ThemesSection non chargé. Chargez static/js/sections/themes.js</p>';
            }
        });
    }

    openBusinessIntelSection() {
        this.openSectionModal('📊 Business Intelligence', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.BusinessIntelSection) {
                const section = new window.BusinessIntelSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module BusinessIntelSection non chargé. Chargez static/js/sections/business-intel.js</p>';
            }
        });
    }

    openAIMLSection() {
        this.openSectionModal('🤖 AI/ML Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.AIMLSection) {
                const section = new window.AIMLSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module AIMLSection non chargé. Chargez static/js/sections/ai-ml.js</p>';
            }
        });
    }

    openDatabaseSection() {
        this.openSectionModal('🗄️ Database Manager', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.DatabaseSection) {
                const section = new window.DatabaseSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module DatabaseSection non chargé. Chargez static/js/sections/database.js</p>';
            }
        });
    }

    openDevOpsSection() {
        this.openSectionModal('🚀 DevOps Dashboard', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.DevOpsSection) {
                const section = new window.DevOpsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module DevOpsSection non chargé. Chargez static/js/sections/devops.js</p>';
            }
        });
    }

    openTestingSection() {
        this.openSectionModal('🧪 Testing Suite', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.TestingSection) {
                const section = new window.TestingSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module TestingSection non chargé. Chargez static/js/sections/testing.js</p>';
            }
        });
    }

    openOrchestrationSection() {
        this.openSectionModal('🔗 Orchestration', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.OrchestrationSection) {
                const section = new window.OrchestrationSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module OrchestrationSection non chargé. Chargez static/js/sections/orchestration.js</p>';
            }
        });
    }

    openArbitrageSection() {
        this.openSectionModal('📈 Arbitrage', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ArbitrageSection) {
                const section = new window.ArbitrageSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ArbitrageSection non chargé.</p>';
            }
        });
    }

    openAuditSection() {
        this.openSectionModal('📋 Audit', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.AuditSection) {
                const section = new window.AuditSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module AuditSection non chargé.</p>';
            }
        });
    }

    openAutocompleteSection() {
        this.openSectionModal('✍️ Autocomplete', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.AutocompleteSection) {
                const section = new window.AutocompleteSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module AutocompleteSection non chargé.</p>';
            }
        });
    }

    openAutomationSection() {
        this.openSectionModal('🤖 Automation', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.AutomationSection) {
                const section = new window.AutomationSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module AutomationSection non chargé.</p>';
            }
        });
    }

    openCookieConsentSection() {
        this.openSectionModal('🍪 Cookie Consent', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.CookieConsentSection) {
                const section = new window.CookieConsentSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                // Contenu par défaut si le module n'est pas chargé
                container.innerHTML = `
                    <div class="cookie-consent-placeholder">
                        <div class="section-intro" style="text-align: center; padding: 2rem;">
                            <div class="intro-icon" style="font-size: 3rem; margin-bottom: 1rem;">🍪</div>
                            <h3>Gestion des Cookies</h3>
                            <p style="color: var(--text-secondary); margin: 1rem 0;">
                                Cette fonctionnalité permet de gérer automatiquement les bannières de consentement cookies sur les sites.
                            </p>
                            <div class="cookie-options" style="display: flex; flex-direction: column; gap: 1rem; max-width: 400px; margin: 1.5rem auto;">
                                <label class="toggle-option" style="display: flex; align-items: center; justify-content: space-between; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <span>Auto-accepter les cookies</span>
                                    <input type="checkbox" id="cookie-auto-accept" checked>
                                </label>
                                <div style="background: var(--bg-secondary); border-radius: 8px; padding: 1rem;">
                                    <label class="toggle-option" style="display: flex; align-items: center; justify-content: space-between;">
                                        <span>Cookies essentiels uniquement (si possible)</span>
                                        <input type="checkbox" id="cookie-essential-only">
                                    </label>
                                    <p style="font-size: 0.75rem; color: var(--text-secondary); margin: 0.5rem 0 0 0; font-style: italic;">
                                        Si le site ne permet pas de choisir, tous les cookies seront acceptés.
                                    </p>
                                </div>
                                <label class="toggle-option" style="display: flex; align-items: center; justify-content: space-between; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                    <span>Détecter les bannières GDPR</span>
                                    <input type="checkbox" id="cookie-gdpr-detect" checked>
                                </label>
                            </div>
                            <button class="btn btn-primary" onclick="window.dashboardApp.showSuccess('Paramètres sauvegardés')">
                                💾 Sauvegarder
                            </button>
                        </div>
                    </div>
                `;
            }
        });
    }

    openMonitoringSection() {
        this.openSectionModal('📊 Monitoring', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.MonitoringSection) {
                const section = new window.MonitoringSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module MonitoringSection non chargé.</p>';
            }
        });
    }

    openPackagingSection() {
        this.openSectionModal('📦 Packaging', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.PackagingSection) {
                const section = new window.PackagingSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module PackagingSection non chargé.</p>';
            }
        });
    }

    openPerformanceSection() {
        this.openSectionModal('⚡ Performance', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.PerformanceSection) {
                const section = new window.PerformanceSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module PerformanceSection non chargé.</p>';
            }
        });
    }

    openReportsSection() {
        this.openSectionModal('📑 Reports', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.ReportsSection) {
                const section = new window.ReportsSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module ReportsSection non chargé.</p>';
            }
        });
    }

    openSecuritySection() {
        this.openSectionModal('🔒 Security', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.SecuritySection) {
                const section = new window.SecuritySection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module SecuritySection non chargé.</p>';
            }
        });
    }

    // Alias for Security modal
    openSecurityModalSection() {
        this.openSecuritySection();
    }

    // Lint modal opener
    openLintModal() {
        this.openSectionModal('🔍 Lint Analysis', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.LintSection) {
                const section = new window.LintSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module LintSection non chargé.</p>';
            }
        });
    }

    openSniperSection() {
        this.openSectionModal('🎯 Sniper', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.SniperSection) {
                const section = new window.SniperSection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module SniperSection non chargé.</p>';
            }
        });
    }

    openTelemetrySection() {
        this.openSectionModal('📡 Telemetry', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.TelemetrySection) {
                const section = new window.TelemetrySection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module TelemetrySection non chargé.</p>';
            }
        });
    }

    openCaptchaProxySection() {
        this.openSectionModal('🔗 Captcha & Proxy', () => {
            const container = document.getElementById('section-modal-content');
            if (container && window.CaptchaProxySection) {
                const section = new window.CaptchaProxySection(container);
                if (typeof section.init === 'function') { section.init(); } else { section.render(); }
            } else if (container) {
                container.innerHTML = '<p class="text-muted">Module CaptchaProxySection non chargé.</p>';
            }
        });
    }

    openSectionModal(title, renderCallback) {
        const modal = document.getElementById('section-modal');
        const titleEl = document.getElementById('section-modal-title');
        const content = document.getElementById('section-modal-content');
        
        if (modal) modal.style.display = 'flex';
        if (titleEl) titleEl.textContent = title;
        if (content) {
            content.innerHTML = '<div class="loading">Chargement...</div>';
            setTimeout(() => {
                if (renderCallback) renderCallback();
            }, 50);
        }
    }

    closeSectionModal() {
        const modal = document.getElementById('section-modal');
        const content = document.getElementById('section-modal-content');
        if (modal) modal.style.display = 'none';
        if (content) content.innerHTML = '';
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

        // Sync native window titlebar (pywebview)
        if (window.pywebview?.api?.set_titlebar_theme) {
            window.pywebview.api.set_titlebar_theme(theme);
        }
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
     * Health check - Connection status indicator
     * Polls /api/health every 5 seconds to detect server disconnection
     */
    startHealthCheck() {
        // Initial check
        this.checkServerHealth();
        
        // Poll every 5 seconds
        this._healthCheckInterval = setInterval(() => {
            this.checkServerHealth();
        }, 5000);
        
        // Make status indicator clickable
        this.setupServerControlMenu();
    }

    setupServerControlMenu() {
        const statusEl = document.getElementById('user-status');
        if (!statusEl) return;
        
        // Make it clickable
        statusEl.style.cursor = 'pointer';
        statusEl.title = 'Cliquer pour gérer le serveur';
        
        // Create dropdown menu
        const menuHtml = `
            <div id="server-control-menu" class="server-control-menu" style="display: none;">
                <button class="server-menu-item" data-action="restart">
                    🔄 Redémarrer le serveur
                </button>
                <button class="server-menu-item server-menu-danger" data-action="shutdown">
                    ⏹️ Arrêter le serveur
                </button>
            </div>
        `;
        
        // Add menu to DOM
        statusEl.style.position = 'relative';
        statusEl.insertAdjacentHTML('afterend', menuHtml);
        
        const menu = document.getElementById('server-control-menu');
        
        // Toggle menu on click
        statusEl.addEventListener('click', (e) => {
            e.stopPropagation();
            const isVisible = menu.style.display !== 'none';
            menu.style.display = isVisible ? 'none' : 'block';
        });
        
        // Close menu when clicking outside
        document.addEventListener('click', () => {
            menu.style.display = 'none';
        });
        
        // Menu actions
        menu.addEventListener('click', async (e) => {
            const action = e.target.dataset.action;
            if (!action) return;
            
            menu.style.display = 'none';
            
            if (action === 'restart') {
                await this.restartServer();
            } else if (action === 'shutdown') {
                await this.shutdownServer();
            }
        });
        
        // Add CSS for menu
        this.addServerControlStyles();
    }

    addServerControlStyles() {
        if (document.getElementById('server-control-styles')) return;
        
        const styles = document.createElement('style');
        styles.id = 'server-control-styles';
        styles.textContent = `
            .server-control-menu {
                position: absolute;
                top: 100%;
                right: 0;
                margin-top: 8px;
                background: var(--bg-card, #1a1a2e);
                border: 1px solid var(--border-color, #333);
                border-radius: 8px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.3);
                z-index: 1000;
                min-width: 200px;
                overflow: hidden;
            }
            .server-menu-item {
                display: block;
                width: 100%;
                padding: 12px 16px;
                text-align: left;
                background: transparent;
                border: none;
                color: var(--text-primary, #fff);
                cursor: pointer;
                font-size: 14px;
                transition: background 0.2s;
            }
            .server-menu-item:hover {
                background: var(--bg-hover, rgba(255,255,255,0.1));
            }
            .server-menu-danger:hover {
                background: rgba(220, 53, 69, 0.2);
                color: #ff6b6b;
            }
            #user-status {
                user-select: none;
            }
        `;
        document.head.appendChild(styles);
    }

    async restartServer() {
        const confirmed = confirm('🔄 Redémarrer le serveur ?\n\nLe dashboard sera temporairement indisponible pendant quelques secondes.');
        if (!confirmed) return;
        
        const statusEl = document.getElementById('user-status');
        if (statusEl) {
            statusEl.textContent = '🔄 Redémarrage...';
            statusEl.style.color = '#ffc107'; // Yellow
        }
        
        try {
            await fetch('/api/server/restart', { method: 'POST' });
        } catch (e) {
            // Expected - server is restarting
        }
        
        // Wait and try to reconnect
        this.waitForServerRestart();
    }

    async shutdownServer() {
        const confirmed = confirm('⏹️ Arrêter le serveur ?\n\n⚠️ Le dashboard sera complètement inaccessible.\nTu devras relancer le serveur manuellement.');
        if (!confirmed) return;
        
        const statusEl = document.getElementById('user-status');
        if (statusEl) {
            statusEl.textContent = '⏹️ Arrêt...';
            statusEl.style.color = '#ffc107';
        }
        
        try {
            await fetch('/api/server/shutdown', { method: 'POST' });
        } catch (e) {
            // Expected - server is shutting down
        }
        
        // Update status after a moment
        setTimeout(() => {
            this.setOfflineStatus(statusEl);
        }, 1000);
    }

    waitForServerRestart() {
        let attempts = 0;
        const maxAttempts = 30; // 30 seconds max
        
        const checkInterval = setInterval(async () => {
            attempts++;
            
            try {
                const response = await fetch('/api/health', { 
                    method: 'GET',
                    cache: 'no-store'
                });
                
                if (response.ok) {
                    clearInterval(checkInterval);
                    const statusEl = document.getElementById('user-status');
                    if (statusEl) {
                        statusEl.textContent = '● En ligne';
                        statusEl.className = 'status-indicator online';
                        statusEl.style.color = '#28a745';
                    }
                    // Reload page to refresh everything
                    window.location.reload();
                }
            } catch (e) {
                // Still restarting
                const statusEl = document.getElementById('user-status');
                if (statusEl) {
                    statusEl.textContent = `🔄 Reconnexion... (${attempts}s)`;
                }
            }
            
            if (attempts >= maxAttempts) {
                clearInterval(checkInterval);
                const statusEl = document.getElementById('user-status');
                this.setOfflineStatus(statusEl);
                alert('❌ Le serveur ne répond pas après 30 secondes.\nVérifie s\'il a bien redémarré.');
            }
        }, 1000);
    }

    async checkServerHealth() {
        const statusEl = document.getElementById('user-status');
        if (!statusEl) return;
        
        // Don't update if restarting
        if (statusEl.textContent.includes('Redémarrage') || statusEl.textContent.includes('Reconnexion')) {
            return;
        }
        
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 3000); // 3s timeout
            
            const response = await fetch('/api/health', {
                method: 'GET',
                signal: controller.signal
            });
            clearTimeout(timeoutId);
            
            if (response.ok) {
                const data = await response.json();
                if (data.status === 'ok') {
                    statusEl.textContent = '● En ligne';
                    statusEl.className = 'status-indicator online';
                    statusEl.style.color = '#28a745'; // Green
                } else {
                    this.setOfflineStatus(statusEl);
                }
            } else {
                this.setOfflineStatus(statusEl);
            }
        } catch (error) {
            // Network error, timeout, or abort = server is down
            this.setOfflineStatus(statusEl);
        }
    }

    setOfflineStatus(statusEl) {
        if (!statusEl) return;
        // Don't override restart status
        if (statusEl.textContent.includes('Redémarrage') || statusEl.textContent.includes('Reconnexion')) {
            return;
        }
        statusEl.textContent = '● Hors ligne';
        statusEl.className = 'status-indicator offline';
        statusEl.style.color = '#dc3545'; // Red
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

    showWarning(message) {
        this.showAlert(message, 'warning');
    }

    showToast(message, type = 'info') {
        this.showAlert(message, type);
    }

    showAlert(message, type) {
        const alert = document.createElement('div');
        alert.className = `alert alert-${type}`;
        const span = document.createElement('span');
        span.textContent = message;
        alert.appendChild(span);
        alert.style.cssText = `position: fixed; top: 20px; right: 20px; z-index: 9999; max-width: 400px; animation: slideIn 0.3s ease;`;
        
        document.body.appendChild(alert);
        
        setTimeout(() => {
            alert.style.animation = 'slideOut 0.3s ease';
            setTimeout(() => alert.remove(), 300);
        }, 3000);
    }

    /**
     * Générer un sparkline SVG à partir de données
     * @param {number[]} data - Tableau de valeurs numériques
     * @param {string} type - 'success', 'danger', 'warning' ou '' (default)
     * @param {number} width - Largeur du SVG (default: 60)
     * @param {number} height - Hauteur du SVG (default: 20)
     * @returns {string} HTML du sparkline
     */
    createSparkline(data, type = '', width = 60, height = 20) {
        if (!data || data.length < 2) {
            return `<span class="sparkline" style="width:${width}px;height:${height}px;">—</span>`;
        }

        const min = Math.min(...data);
        const max = Math.max(...data);
        const range = max - min || 1;
        const padding = 2;
        
        // Normaliser les points
        const points = data.map((val, i) => {
            const x = (i / (data.length - 1)) * (width - padding * 2) + padding;
            const y = height - padding - ((val - min) / range) * (height - padding * 2);
            return `${x},${y}`;
        });

        const pathLine = `M ${points.join(' L ')}`;
        const pathArea = `${pathLine} L ${width - padding},${height - padding} L ${padding},${height - padding} Z`;

        const typeClass = type ? `sparkline-${type}` : '';

        return `
            <span class="sparkline ${typeClass}" style="width:${width}px;height:${height}px;">
                <svg viewBox="0 0 ${width} ${height}" preserveAspectRatio="none">
                    <path class="sparkline-area" d="${pathArea}"></path>
                    <path class="sparkline-line" d="${pathLine}"></path>
                </svg>
            </span>
        `;
    }

    /**
     * Activer/désactiver le mode plein écran sur un élément
     * @param {HTMLElement|string} element - Élément ou sélecteur CSS
     */
    toggleFullscreen(element) {
        const el = typeof element === 'string' ? document.querySelector(element) : element;
        if (!el) return;

        const isFullscreen = el.classList.contains('card-fullscreen');

        if (isFullscreen) {
            // Quitter le fullscreen
            el.classList.remove('card-fullscreen');
            const overlay = document.querySelector('.fullscreen-overlay');
            if (overlay) overlay.remove();
            document.body.style.overflow = '';
        } else {
            // Entrer en fullscreen
            const overlay = document.createElement('div');
            overlay.className = 'fullscreen-overlay';
            overlay.onclick = () => this.toggleFullscreen(el);
            document.body.appendChild(overlay);
            
            el.classList.add('card-fullscreen');
            document.body.style.overflow = 'hidden';
        }

        // Mettre à jour le bouton
        const btn = el.querySelector('.fullscreen-btn');
        if (btn) {
            btn.textContent = isFullscreen ? '⛶' : '✕';
            btn.title = isFullscreen ? 'Plein écran' : 'Fermer';
        }
    }

    /**
     * Ajouter un bouton fullscreen à un élément card
     * @param {HTMLElement} cardElement - Élément card
     */
    addFullscreenButton(cardElement) {
        if (!cardElement || cardElement.querySelector('.fullscreen-btn')) return;

        const btn = document.createElement('button');
        btn.className = 'fullscreen-btn';
        btn.textContent = '⛶';
        btn.title = 'Plein écran';
        btn.onclick = (e) => {
            e.stopPropagation();
            this.toggleFullscreen(cardElement);
        };

        const header = cardElement.querySelector('.card-header');
        if (header) {
            header.style.position = 'relative';
            header.appendChild(btn);
        } else {
            cardElement.style.position = 'relative';
            cardElement.appendChild(btn);
        }
    }

    /**
     * Ajoute un bouton d'export PNG à un élément graphique
     * @param {HTMLElement} element - Élément contenant un graphique
     * @param {string} filename - Nom du fichier (sans extension)
     */
    addExportButton(element, filename = 'graph') {
        if (!element || element.querySelector('.export-png-btn')) return;

        const btn = document.createElement('button');
        btn.className = 'export-png-btn';
        btn.innerHTML = '📷';
        btn.title = i18n?.t('action.export_png') || 'Exporter en PNG';
        btn.style.cssText = 'position: absolute; top: 8px; right: 40px; background: var(--bg-secondary); border: 1px solid var(--border-color); border-radius: 4px; padding: 4px 8px; cursor: pointer; font-size: 0.9rem; opacity: 0.7; transition: opacity 0.2s;';
        btn.onmouseenter = () => btn.style.opacity = '1';
        btn.onmouseleave = () => btn.style.opacity = '0.7';
        btn.onclick = (e) => {
            e.stopPropagation();
            this.exportElementToPNG(element, filename);
        };

        element.style.position = 'relative';
        element.appendChild(btn);
    }

    /**
     * Export un élément HTML en image PNG
     * Utilise SVG serialization pour les graphiques SVG, sinon capture HTML via Canvas
     * @param {HTMLElement} element - Élément à exporter
     * @param {string} filename - Nom du fichier (sans extension)
     */
    async exportElementToPNG(element, filename = 'export') {
        if (!element) return;

        try {
            // Chercher un SVG dans l'élément
            const svg = element.querySelector('svg');
            
            if (svg) {
                // Export SVG vers PNG
                await this.svgToPNG(svg, filename);
            } else {
                // Fallback: capture l'élément entier via canvas (nécessite html2canvas)
                if (typeof html2canvas !== 'undefined') {
                    const canvas = await html2canvas(element, {
                        backgroundColor: getComputedStyle(document.body).getPropertyValue('--bg-primary') || '#ffffff',
                        scale: 2
                    });
                    this.downloadCanvas(canvas, filename);
                } else {
                    // Fallback simple: capture le contenu comme texte/image
                    this.showWarning(i18n?.t('action.export_not_available') || 'Export PNG non disponible pour cet élément');
                }
            }
        } catch (error) {
            console.error('Export PNG error:', error);
            this.showError(i18n?.t('action.export_error') || 'Erreur lors de l\'export');
        }
    }

    /**
     * Convertit un SVG en PNG et le télécharge
     * @param {SVGElement} svgElement - Élément SVG
     * @param {string} filename - Nom du fichier
     */
    async svgToPNG(svgElement, filename) {
        // Clone le SVG pour le modifier sans affecter l'original
        const svgClone = svgElement.cloneNode(true);
        
        // S'assurer que le SVG a des dimensions
        const bbox = svgElement.getBBox ? svgElement.getBBox() : { width: svgElement.clientWidth, height: svgElement.clientHeight };
        const width = parseInt(svgElement.getAttribute('width')) || bbox.width || 400;
        const height = parseInt(svgElement.getAttribute('height')) || bbox.height || 300;
        
        svgClone.setAttribute('width', width);
        svgClone.setAttribute('height', height);
        
        // Ajouter le style inline pour l'export
        const styles = getComputedStyle(svgElement);
        svgClone.style.backgroundColor = styles.backgroundColor || 'transparent';
        
        // Serialiser le SVG
        const serializer = new XMLSerializer();
        let svgString = serializer.serializeToString(svgClone);
        
        // Encoder en base64
        const svgBase64 = btoa(unescape(encodeURIComponent(svgString)));
        const imgSrc = `data:image/svg+xml;base64,${svgBase64}`;
        
        // Créer un canvas et dessiner l'image
        const canvas = document.createElement('canvas');
        canvas.width = width * 2; // Retina
        canvas.height = height * 2;
        const ctx = canvas.getContext('2d');
        ctx.scale(2, 2);
        
        const img = new Image();
        img.onload = () => {
            // Fond
            ctx.fillStyle = getComputedStyle(document.body).getPropertyValue('--bg-primary') || '#ffffff';
            ctx.fillRect(0, 0, width, height);
            
            // Dessiner l'image
            ctx.drawImage(img, 0, 0, width, height);
            
            // Télécharger
            this.downloadCanvas(canvas, filename);
        };
        img.onerror = () => {
            this.showError(i18n?.t('action.export_error') || 'Erreur lors de l\'export');
        };
        img.src = imgSrc;
    }

    /**
     * Télécharge un canvas comme image PNG
     * @param {HTMLCanvasElement} canvas 
     * @param {string} filename 
     */
    downloadCanvas(canvas, filename) {
        const link = document.createElement('a');
        link.download = `${filename}_${new Date().toISOString().slice(0, 10)}.png`;
        link.href = canvas.toDataURL('image/png');
        link.click();
        
        this.showSuccess(i18n?.t('action.exported') || 'Image exportée');
    }

    /**
     * Exporter les statistiques du dashboard en PNG
     */
    exportDashboardStats() {
        const statsSection = document.querySelector('.stats-grid, .dashboard-stats, #stats-container');
        if (statsSection) {
            this.exportElementToPNG(statsSection, 'dashboard-stats');
        } else {
            this.showWarning(i18n?.t('action.no_stats') || 'Aucune statistique à exporter');
        }
    }

    /**
     * Exporter un canvas Chart.js en PNG
     * @param {string} canvasId - ID du canvas
     * @param {string} filename - Nom du fichier
     */
    exportChartToPNG(canvasId, filename) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) {
            this.showWarning(i18n?.t('action.no_stats') || 'Graphique non trouvé');
            return;
        }

        try {
            // Créer un canvas temporaire avec fond blanc
            const tempCanvas = document.createElement('canvas');
            const ctx = tempCanvas.getContext('2d');
            tempCanvas.width = canvas.width;
            tempCanvas.height = canvas.height;
            
            // Remplir avec le fond du thème
            const bgColor = getComputedStyle(document.body).getPropertyValue('--bg-primary')?.trim() || '#ffffff';
            ctx.fillStyle = bgColor;
            ctx.fillRect(0, 0, tempCanvas.width, tempCanvas.height);
            
            // Dessiner le graphique original
            ctx.drawImage(canvas, 0, 0);
            
            // Télécharger
            this.downloadCanvas(tempCanvas, filename);
        } catch (error) {
            console.error('Export chart error:', error);
            this.showError(i18n?.t('action.export_error') || 'Erreur lors de l\'export');
        }
    }
}

// Initialiser l'app au chargement du DOM
document.addEventListener('DOMContentLoaded', () => {
    window.dashboardApp = new DashboardApp();
});

/**
 * Fonction globale pour basculer entre les sous-onglets (Phase 12)
 * Utilisée dans l'onglet System pour naviguer entre Instances, Workspaces et Activity
 */
function switchSubTab(subTabName) {
    // Mettre à jour les boutons de sous-onglet
    document.querySelectorAll('.sub-tab').forEach(tab => {
        if (tab.dataset.subtab === subTabName) {
            tab.classList.add('active');
        } else {
            tab.classList.remove('active');
        }
    });
    
    // Afficher/masquer les contenus
    const sections = ['instances', 'workspaces', 'activity'];
    sections.forEach(section => {
        const element = document.getElementById(`${section}-section`);
        if (element) {
            if (section === subTabName) {
                element.classList.remove('hidden');
                element.classList.add('active');
            } else {
                element.classList.add('hidden');
                element.classList.remove('active');
            }
        }
    });
    
    // Initialiser la section si nécessaire
    switch(subTabName) {
        case 'instances':
            if (window.InstancesSection) {
                window.InstancesSection.loadInstances();
            }
            break;
        case 'workspaces':
            if (window.WorkspacesSection) {
                window.WorkspacesSection.loadWorkspaces();
            }
            break;
        case 'activity':
            if (window.ActivitySection) {
                window.ActivitySection.loadActivities();
            }
            break;
    }
    
    console.log(`📑 Switched to sub-tab: ${subTabName}`);
}

// Exposer globalement
window.switchSubTab = switchSubTab;
