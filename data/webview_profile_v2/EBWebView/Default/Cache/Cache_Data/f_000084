/**
 * Services Manager - Section principale pour l'onglet Services redesigné
 * Gère toutes les sous-sections: API Keys, Credits, Usage, Webhooks, etc.
 */

class ServicesManager {
    constructor() {
        this.initialized = false;
        this.data = {
            apiKeys: [],
            credits: {},
            usage: [],
            webhooks: [],
            integrations: [],
            connectivity: {}
        };
        this.activeSubtab = 'proxies';
        
        // Bind methods
        this.init = this.init.bind(this);
        this.loadOverviewData = this.loadOverviewData.bind(this);
    }

    /**
     * Initialisation du manager
     */
    async init() {
        if (this.initialized) return;
        
        console.log('[ServicesManager] Initializing...');
        
        // Setup des event listeners pour les sous-onglets
        this.setupSubtabListeners();
        
        // Charger les données d'overview
        await this.loadOverviewData();
        
        // Initialiser les sections qui ne sont pas gérées par des addons
        this.initSections();
        
        this.initialized = true;
        console.log('[ServicesManager] Initialized');
    }

    /**
     * Configure les listeners pour les sous-onglets
     */
    setupSubtabListeners() {
        document.querySelectorAll('.services-subtabs .sub-tab').forEach(tab => {
            tab.addEventListener('click', (e) => {
                const subtab = e.currentTarget.dataset.subtab;
                this.switchSubtab(subtab);
            });
        });
        
        // Clic sur les cartes stats pour navigation rapide
        document.querySelectorAll('.service-stat-card').forEach(card => {
            card.addEventListener('click', () => {
                const service = card.dataset.service;
                const mapping = {
                    'proxies': 'proxies',
                    'captcha': 'captcha',
                    'apis': 'api-keys',
                    'webhooks': 'webhooks'
                };
                if (mapping[service]) {
                    this.switchSubtab(mapping[service]);
                }
            });
        });
    }

    /**
     * Change de sous-onglet
     */
    switchSubtab(subtab) {
        // Update tabs
        document.querySelectorAll('.services-subtabs .sub-tab').forEach(t => {
            t.classList.toggle('active', t.dataset.subtab === subtab);
        });
        
        // Update content
        document.querySelectorAll('#tab-services .sub-content').forEach(c => {
            c.classList.add('hidden');
        });
        
        const content = document.getElementById(`services-${subtab}`);
        if (content) {
            content.classList.remove('hidden');
            this.loadSubtabContent(subtab);
        }
        
        this.activeSubtab = subtab;
    }

    /**
     * Charge le contenu d'un sous-onglet
     */
    async loadSubtabContent(subtab) {
        const container = document.getElementById(`services-${subtab}`);
        if (!container) return;
        
        // Sections gérées par des addons externes
        const addonSections = ['proxies', 'captcha'];
        if (addonSections.includes(subtab)) return;
        
        // Afficher loading si vide
        if (!container.innerHTML.trim() || container.querySelector('.loading-placeholder')) {
            container.innerHTML = '<div class="loading-placeholder"><div class="loading"></div><p>Chargement...</p></div>';
        }
        
        // Charger le contenu approprié
        switch (subtab) {
            case 'rotation':
                await this.renderRotationSection(container);
                break;
            case 'connectivity':
                await this.renderConnectivitySection(container);
                break;
            case 'captcha-stats':
                await this.renderCaptchaStats(container);
                break;
            case 'api-keys':
                await this.renderApiKeysSection(container);
                break;
            case 'credits':
                await this.renderCreditsSection(container);
                break;
            case 'usage':
                await this.renderUsageSection(container);
                break;
            case 'webhooks':
                await this.renderWebhooksSection(container);
                break;
            case 'communications':
                await this.renderCommunicationsSection(container);
                break;
            case 'third-party':
                await this.renderThirdPartySection(container);
                break;
        }
    }

    /**
     * Charge les données d'overview pour les stats cards
     */
    async loadOverviewData() {
        try {
            // Charger les données en parallèle
            const [proxies, captcha, apiKeys, webhooks] = await Promise.allSettled([
                this.apiGet('/api/proxy/list'),
                this.apiGet('/api/captcha/stats'),
                this.apiGet('/api/services/api-keys'),
                this.apiGet('/api/services/webhooks')
            ]);
            
            // Proxies
            if (proxies.status === 'fulfilled') {
                const count = (proxies.value.proxies || []).filter(p => p.active || p.status === 'active').length;
                this.updateStat('proxies-count', count);
                this.updateStatStatus('proxies', count > 0 ? 'healthy' : 'inactive');
            }
            
            // CAPTCHA
            if (captcha.status === 'fulfilled') {
                const balance = captcha.value.balance || captcha.value.cost_estimate || 0;
                this.updateStat('captcha-balance', `$${balance.toFixed(2)}`);
                this.updateStatStatus('captcha', balance > 5 ? 'healthy' : balance > 0 ? 'warning' : 'error');
            }
            
            // API Keys
            if (apiKeys.status === 'fulfilled') {
                const keys = apiKeys.value.keys || [];
                this.data.apiKeys = keys;
                const validCount = keys.filter(k => k.valid).length;
                this.updateStat('apis-count', keys.length);
                this.updateStatStatus('apis', validCount === keys.length ? 'healthy' : 'warning');
            }
            
            // Webhooks
            if (webhooks.status === 'fulfilled') {
                const hooks = webhooks.value.webhooks || [];
                this.data.webhooks = hooks;
                const activeCount = hooks.filter(w => w.active).length;
                this.updateStat('webhooks-count', hooks.length);
                this.updateStatStatus('webhooks', activeCount > 0 ? 'healthy' : 'inactive');
            }
        } catch (error) {
            console.error('[ServicesManager] Error loading overview:', error);
        }
    }

    updateStat(id, value) {
        const el = document.getElementById(`svc-${id}`);
        if (el) el.textContent = value;
    }

    updateStatStatus(service, status) {
        const el = document.getElementById(`svc-${service}-status`);
        if (el) {
            el.className = `service-stat-status ${status}`;
        }
    }

    /**
     * Initialise les sections au démarrage
     */
    initSections() {
        // Pre-render les sections vides avec placeholder
        const sections = ['rotation', 'connectivity', 'captcha-stats', 'api-keys', 'credits', 'usage', 'webhooks', 'communications', 'third-party'];
        sections.forEach(section => {
            const container = document.getElementById(`services-${section}`);
            if (container && !container.innerHTML.trim()) {
                container.innerHTML = '<div class="loading-placeholder"><p style="color: var(--text-secondary);">Cliquez pour charger...</p></div>';
            }
        });
    }

    // =====================================================
    // SECTIONS RENDERERS
    // =====================================================

    /**
     * Section Rotation de Proxies
     */
    async renderRotationSection(container) {
        let config = {};
        try {
            config = await this.apiGet('/api/proxy/rotation-config');
        } catch (e) {}

        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🔄 Configuration de la Rotation des Proxies</div>
                </div>
                <div class="card-body">
                    <div class="rotation-config-section">
                        <div>
                            <h4 style="margin-bottom: 1rem;">Mode de Rotation</h4>
                            <div style="display: grid; gap: 0.75rem;">
                                ${this.renderRotationModes(config.mode || 'sequential')}
                            </div>
                        </div>
                        <div>
                            <h4 style="margin-bottom: 1rem;">Paramètres</h4>
                            <div class="form-group">
                                <label>Rotation après (requêtes)</label>
                                <input type="number" id="rotation-after" class="form-control" value="${config.rotate_after || 10}" min="1">
                            </div>
                            <div class="form-group">
                                <label>Timeout (secondes)</label>
                                <input type="number" id="rotation-timeout" class="form-control" value="${config.timeout || 10}" min="1">
                            </div>
                            <div class="form-group">
                                <label>Retries max</label>
                                <input type="number" id="rotation-retries" class="form-control" value="${config.max_retries || 3}" min="1" max="10">
                            </div>
                            <div class="form-group">
                                <label><input type="checkbox" id="rotation-auto-remove" ${config.auto_remove_dead ? 'checked' : ''}> Supprimer les proxies morts automatiquement</label>
                            </div>
                            <div class="form-group">
                                <label><input type="checkbox" id="rotation-sticky" ${config.enable_sticky_sessions ? 'checked' : ''}> Sessions persistantes (sticky)</label>
                            </div>
                            <button class="btn btn-primary" id="save-rotation-config">💾 Sauvegarder</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Event handlers
        container.querySelector('#save-rotation-config')?.addEventListener('click', () => this.saveRotationConfig());
        container.querySelectorAll('.rotation-mode-card').forEach(card => {
            card.addEventListener('click', () => {
                container.querySelectorAll('.rotation-mode-card').forEach(c => c.classList.remove('selected'));
                card.classList.add('selected');
            });
        });
    }

    renderRotationModes(currentMode) {
        const modes = [
            { id: 'sequential', icon: '➡️', name: 'Séquentiel', desc: 'Utilise les proxies dans l\'ordre' },
            { id: 'random', icon: '🎲', name: 'Aléatoire', desc: 'Sélection aléatoire à chaque requête' },
            { id: 'round-robin', icon: '🔁', name: 'Round Robin', desc: 'Distribution équilibrée' },
            { id: 'least-used', icon: '📊', name: 'Moins Utilisé', desc: 'Priorise les proxies les moins utilisés' }
        ];
        
        return modes.map(m => `
            <div class="rotation-mode-card ${m.id === currentMode ? 'selected' : ''}" data-mode="${m.id}">
                <div class="rotation-mode-icon">${m.icon}</div>
                <div class="rotation-mode-name">${m.name}</div>
                <div class="rotation-mode-desc">${m.desc}</div>
            </div>
        `).join('');
    }

    async saveRotationConfig() {
        const config = {
            mode: document.querySelector('.rotation-mode-card.selected')?.dataset.mode || 'sequential',
            rotate_after: parseInt(document.getElementById('rotation-after')?.value) || 10,
            timeout: parseInt(document.getElementById('rotation-timeout')?.value) || 10,
            max_retries: parseInt(document.getElementById('rotation-retries')?.value) || 3,
            auto_remove_dead: document.getElementById('rotation-auto-remove')?.checked,
            enable_sticky_sessions: document.getElementById('rotation-sticky')?.checked
        };
        
        try {
            await this.apiPost('/api/proxy/rotation-config', config);
            this.showSuccess('Configuration de rotation sauvegardée');
        } catch (e) {
            this.showError('Erreur lors de la sauvegarde');
        }
    }

    /**
     * Section Tests de Connectivité
     */
    async renderConnectivitySection(container) {
        container.innerHTML = `
            <div class="connectivity-section">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📡 Tests de Connectivité</div>
                        <button class="btn btn-primary" id="run-all-tests">🧪 Lancer tous les tests</button>
                    </div>
                    <div class="card-body">
                        <div class="connectivity-tests-grid" id="connectivity-tests">
                            ${this.renderConnectivityTests()}
                        </div>
                    </div>
                </div>
                
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Historique des tests</div>
                    </div>
                    <div class="card-body">
                        <div id="connectivity-history" style="max-height: 300px; overflow-y: auto;">
                            <p style="text-align: center; color: var(--text-secondary);">Aucun test effectué</p>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        container.querySelector('#run-all-tests')?.addEventListener('click', () => this.runAllConnectivityTests());
        container.querySelectorAll('[data-test-service]').forEach(btn => {
            btn.addEventListener('click', (e) => this.runConnectivityTest(e.target.dataset.testService));
        });
    }

    renderConnectivityTests() {
        const tests = [
            { id: 'proxy', icon: '🌐', name: 'Proxies', desc: 'Tester tous les proxies configurés' },
            { id: 'captcha', icon: '🤖', name: 'Services CAPTCHA', desc: 'Vérifier les API CAPTCHA' },
            { id: 'api', icon: '🔑', name: 'APIs Externes', desc: 'Tester les clés API' },
            { id: 'webhook', icon: '🔗', name: 'Webhooks', desc: 'Envoyer des pings de test' },
            { id: 'dns', icon: '📡', name: 'Résolution DNS', desc: 'Vérifier la résolution des domaines' },
            { id: 'ssl', icon: '🔒', name: 'Certificats SSL', desc: 'Valider les certificats' }
        ];
        
        return tests.map(t => `
            <div class="connectivity-test-card" data-test="${t.id}">
                <div class="connectivity-test-header">
                    <div class="connectivity-test-name">
                        <span>${t.icon}</span> ${t.name}
                    </div>
                    <div class="connectivity-test-result" id="test-result-${t.id}">—</div>
                </div>
                <div class="connectivity-test-details">
                    <p style="margin-bottom: 0.75rem;">${t.desc}</p>
                    <button class="btn btn-secondary btn-small" data-test-service="${t.id}">Tester</button>
                </div>
            </div>
        `).join('');
    }

    async runConnectivityTest(service) {
        const resultEl = document.getElementById(`test-result-${service}`);
        if (resultEl) {
            resultEl.className = 'connectivity-test-result testing';
            resultEl.innerHTML = '⏳ Test...';
        }
        
        try {
            const result = await this.apiPost('/api/services/connectivity-test', { service });
            if (resultEl) {
                resultEl.className = `connectivity-test-result ${result.success ? 'success' : 'error'}`;
                resultEl.innerHTML = result.success ? `✅ ${result.latency || 0}ms` : `❌ ${result.error || 'Échec'}`;
            }
        } catch (e) {
            if (resultEl) {
                resultEl.className = 'connectivity-test-result error';
                resultEl.innerHTML = '❌ Erreur';
            }
        }
    }

    async runAllConnectivityTests() {
        const services = ['proxy', 'captcha', 'api', 'webhook', 'dns', 'ssl'];
        for (const svc of services) {
            await this.runConnectivityTest(svc);
            await new Promise(r => setTimeout(r, 500)); // Pause entre les tests
        }
        this.showSuccess('Tous les tests terminés');
    }

    /**
     * Section Stats CAPTCHA détaillées
     */
    async renderCaptchaStats(container) {
        let stats = {};
        try {
            stats = await this.apiGet('/api/captcha/stats');
        } catch (e) {}
        
        const byType = stats.by_type || {};
        const history = stats.recent_history || [];
        
        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 Statistiques CAPTCHA Détaillées</div>
                    <button class="btn btn-secondary" onclick="window.servicesManager.renderCaptchaStats(this.closest('.sub-content'))">🔄 Actualiser</button>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; margin-bottom: 1.5rem;">
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 2rem; font-weight: bold; color: #10b981;">${stats.total_solved || 0}</div>
                            <div style="color: var(--text-secondary);">Résolus</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 2rem; font-weight: bold; color: #ef4444;">${stats.total_failed || 0}</div>
                            <div style="color: var(--text-secondary);">Échecs</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 2rem; font-weight: bold;">${(stats.success_rate || 0).toFixed(1)}%</div>
                            <div style="color: var(--text-secondary);">Taux succès</div>
                        </div>
                        <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                            <div style="font-size: 2rem; font-weight: bold;">${(stats.avg_solve_time || 0).toFixed(1)}s</div>
                            <div style="color: var(--text-secondary);">Temps moyen</div>
                        </div>
                    </div>
                    
                    <h4 style="margin: 1.5rem 0 1rem;">Par type de CAPTCHA</h4>
                    <div style="display: grid; gap: 0.5rem;">
                        ${Object.entries(byType).map(([type, data]) => {
                            const rate = data.attempts > 0 ? ((data.success / data.attempts) * 100).toFixed(1) : 0;
                            return `
                                <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; background: var(--bg-secondary); border-radius: 6px;">
                                    <span style="font-weight: 500;">${this.formatCaptchaType(type)}</span>
                                    <div style="display: flex; align-items: center; gap: 1rem;">
                                        <span>${data.attempts || 0} tentatives</span>
                                        <div style="width: 100px; height: 6px; background: var(--border-color); border-radius: 3px;">
                                            <div style="width: ${rate}%; height: 100%; background: ${rate >= 80 ? '#10b981' : rate >= 50 ? '#f59e0b' : '#ef4444'}; border-radius: 3px;"></div>
                                        </div>
                                        <span style="font-weight: 600;">${rate}%</span>
                                    </div>
                                </div>
                            `;
                        }).join('') || '<p style="text-align: center; color: var(--text-secondary);">Aucune donnée</p>'}
                    </div>
                </div>
            </div>
        `;
    }

    formatCaptchaType(type) {
        const names = {
            'recaptcha_v2': 'reCAPTCHA v2',
            'recaptcha_v3': 'reCAPTCHA v3',
            'hcaptcha': 'hCaptcha',
            'turnstile': 'Cloudflare Turnstile',
            'funcaptcha': 'FunCaptcha',
            'image': 'Image CAPTCHA'
        };
        return names[type] || type;
    }

    /**
     * Section Gestion des API Keys
     */
    async renderApiKeysSection(container) {
        let keys = [];
        try {
            const data = await this.apiGet('/api/services/api-keys');
            keys = data.keys || [];
        } catch (e) {}
        
        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🔑 Gestion des Clés API</div>
                    <button class="btn btn-primary" id="add-api-key">+ Ajouter une clé</button>
                </div>
                <div class="card-body">
                    <div class="api-keys-section" id="api-keys-list">
                        ${keys.length === 0 ? 
                            '<p style="text-align: center; color: var(--text-secondary); padding: 2rem;">Aucune clé API configurée</p>' :
                            keys.map(key => this.renderApiKeyCard(key)).join('')
                        }
                    </div>
                </div>
            </div>
            
            <div class="card" style="margin-top: 1rem;">
                <div class="card-header">
                    <div class="card-title">📋 Services supportés</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                        ${this.renderSupportedServices()}
                    </div>
                </div>
            </div>
        `;
        
        container.querySelector('#add-api-key')?.addEventListener('click', () => this.showAddApiKeyModal());
    }

    renderApiKeyCard(key) {
        const statusClass = key.valid ? 'valid' : 'invalid';
        const masked = key.key ? `${key.key.slice(0, 4)}${'•'.repeat(20)}${key.key.slice(-4)}` : '••••••••';
        
        return `
            <div class="api-key-card ${statusClass}" data-key-id="${key.id}">
                <div class="api-key-icon">${this.getServiceIcon(key.service)}</div>
                <div class="api-key-info">
                    <div class="api-key-name">${this.escapeHtml(key.service)}</div>
                    <div class="api-key-value">${masked}</div>
                    <div class="api-key-meta">
                        <span>${key.valid ? '✅ Valide' : '❌ Invalide'}</span>
                        ${key.balance !== undefined ? `<span>💰 $${key.balance.toFixed(2)}</span>` : ''}
                        ${key.last_used ? `<span>🕐 ${this.timeAgo(key.last_used)}</span>` : ''}
                    </div>
                </div>
                <div class="api-key-actions">
                    <button class="btn btn-secondary btn-small" data-test-key="${key.id}">🧪 Test</button>
                    <button class="btn btn-secondary btn-small" data-edit-key="${key.id}">✏️</button>
                    <button class="btn btn-danger btn-small" data-delete-key="${key.id}">🗑️</button>
                </div>
            </div>
        `;
    }

    renderSupportedServices() {
        const services = [
            { id: '2captcha', icon: '🔓', name: '2Captcha' },
            { id: 'anticaptcha', icon: '🛡️', name: 'Anti-Captcha' },
            { id: 'capmonster', icon: '👾', name: 'CapMonster' },
            { id: 'capsolver', icon: '🧩', name: 'Capsolver' },
            { id: 'openai', icon: '🤖', name: 'OpenAI' },
            { id: 'discord', icon: '💬', name: 'Discord Webhook' },
            { id: 'telegram', icon: '📱', name: 'Telegram Bot' },
            { id: 'sendgrid', icon: '📧', name: 'SendGrid' }
        ];
        
        return services.map(s => `
            <div style="display: flex; align-items: center; gap: 0.75rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px;">
                <span style="font-size: 1.25rem;">${s.icon}</span>
                <span>${s.name}</span>
            </div>
        `).join('');
    }

    getServiceIcon(service) {
        const icons = {
            '2captcha': '🔓',
            'anticaptcha': '🛡️',
            'capmonster': '👾',
            'capsolver': '🧩',
            'openai': '🤖',
            'discord': '💬',
            'telegram': '📱',
            'sendgrid': '📧',
            'mailgun': '📮',
            'twilio': '📞'
        };
        return icons[service?.toLowerCase()] || '🔑';
    }

    /**
     * Section Crédits & Balance
     */
    async renderCreditsSection(container) {
        let credits = {};
        try {
            credits = await this.apiGet('/api/services/credits');
        } catch (e) {}
        
        const services = credits.services || [];
        
        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">💰 Soldes & Crédits des Services</div>
                    <button class="btn btn-secondary" onclick="window.servicesManager.renderCreditsSection(this.closest('.sub-content'))">🔄 Actualiser</button>
                </div>
                <div class="card-body">
                    <div class="credits-grid">
                        ${services.length === 0 ? this.renderDefaultCredits() : services.map(s => this.renderCreditCard(s)).join('')}
                    </div>
                </div>
            </div>
            
            <div class="card" style="margin-top: 1rem;">
                <div class="card-header">
                    <div class="card-title">📈 Évolution des dépenses</div>
                </div>
                <div class="card-body">
                    <canvas id="credits-chart" height="200"></canvas>
                </div>
            </div>
        `;
        
        this.initCreditsChart();
    }

    renderDefaultCredits() {
        const defaults = [
            { service: '2Captcha', icon: '🔓', balance: 0, limit: 50 },
            { service: 'CapMonster', icon: '👾', balance: 0, limit: 100 },
            { service: 'Proxy Provider', icon: '🌐', balance: 0, limit: 100 }
        ];
        return defaults.map(d => this.renderCreditCard(d)).join('');
    }

    renderCreditCard(service) {
        const percentage = service.limit > 0 ? (service.balance / service.limit) * 100 : 0;
        const barClass = percentage < 20 ? 'low' : percentage < 50 ? 'medium' : '';
        
        return `
            <div class="credit-card">
                <div class="credit-card-header">
                    <div class="credit-service">
                        <div class="credit-service-icon">${service.icon || '💰'}</div>
                        <div class="credit-service-name">${this.escapeHtml(service.service)}</div>
                    </div>
                </div>
                <div class="credit-amount">$${(service.balance || 0).toFixed(2)}</div>
                <div class="credit-progress">
                    <div class="credit-progress-bar ${barClass}" style="width: ${Math.min(100, percentage)}%"></div>
                </div>
                <div class="credit-stats">
                    <span>Min: $5.00</span>
                    <span>Limite: $${(service.limit || 100).toFixed(2)}</span>
                </div>
            </div>
        `;
    }

    initCreditsChart() {
        const canvas = document.getElementById('credits-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        new Chart(canvas, {
            type: 'line',
            data: {
                labels: ['Jan', 'Fév', 'Mar', 'Avr', 'Mai', 'Juin'],
                datasets: [{
                    label: 'Dépenses CAPTCHA',
                    data: [12, 19, 15, 25, 22, 30],
                    borderColor: '#6366f1',
                    tension: 0.3,
                    fill: false
                }, {
                    label: 'Dépenses Proxies',
                    data: [8, 10, 12, 11, 15, 18],
                    borderColor: '#10b981',
                    tension: 0.3,
                    fill: false
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'top' } }
            }
        });
    }

    /**
     * Section Statistiques d'Utilisation
     */
    async renderUsageSection(container) {
        let usage = {};
        try {
            usage = await this.apiGet('/api/services/usage');
        } catch (e) {}
        
        const data = usage.data || [];
        
        container.innerHTML = `
            <div class="usage-section">
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📈 Statistiques d'Utilisation</div>
                        <div class="usage-period-selector">
                            <button class="usage-period-btn active" data-period="day">Jour</button>
                            <button class="usage-period-btn" data-period="week">Semaine</button>
                            <button class="usage-period-btn" data-period="month">Mois</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div class="usage-chart-container">
                            <canvas id="usage-chart" height="250"></canvas>
                        </div>
                    </div>
                </div>
                
                <div class="card" style="margin-top: 1rem;">
                    <div class="card-header">
                        <div class="card-title">📋 Détail par service</div>
                    </div>
                    <div class="card-body">
                        <table class="usage-table">
                            <thead>
                                <tr>
                                    <th>Service</th>
                                    <th>Requêtes</th>
                                    <th>Succès</th>
                                    <th>Échecs</th>
                                    <th>Coût</th>
                                </tr>
                            </thead>
                            <tbody>
                                ${this.renderUsageTableRows(data)}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        `;
        
        this.initUsageChart();
        
        container.querySelectorAll('.usage-period-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                container.querySelectorAll('.usage-period-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                // Reload data for period
            });
        });
    }

    renderUsageTableRows(data) {
        if (!data || data.length === 0) {
            const defaults = [
                { service: 'Proxies', requests: 0, success: 0, failed: 0, cost: 0 },
                { service: 'CAPTCHA', requests: 0, success: 0, failed: 0, cost: 0 },
                { service: 'Webhooks', requests: 0, success: 0, failed: 0, cost: 0 }
            ];
            data = defaults;
        }
        
        return data.map(row => `
            <tr>
                <td><strong>${this.escapeHtml(row.service)}</strong></td>
                <td>${row.requests || 0}</td>
                <td style="color: #10b981;">${row.success || 0}</td>
                <td style="color: #ef4444;">${row.failed || 0}</td>
                <td>$${(row.cost || 0).toFixed(2)}</td>
            </tr>
        `).join('');
    }

    initUsageChart() {
        const canvas = document.getElementById('usage-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        new Chart(canvas, {
            type: 'bar',
            data: {
                labels: ['Proxies', 'CAPTCHA', 'Webhooks', 'Email', 'SMS'],
                datasets: [{
                    label: 'Requêtes réussies',
                    data: [120, 45, 30, 15, 5],
                    backgroundColor: '#10b981'
                }, {
                    label: 'Échecs',
                    data: [10, 5, 2, 1, 0],
                    backgroundColor: '#ef4444'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'top' } },
                scales: { x: { stacked: true }, y: { stacked: true, beginAtZero: true } }
            }
        });
    }

    /**
     * Section Webhooks
     */
    async renderWebhooksSection(container) {
        let webhooks = [];
        try {
            const data = await this.apiGet('/api/services/webhooks');
            webhooks = data.webhooks || [];
        } catch (e) {}
        
        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🔗 Webhooks</div>
                    <button class="btn btn-primary" id="add-webhook">+ Ajouter un webhook</button>
                </div>
                <div class="card-body">
                    <div class="webhooks-section" id="webhooks-list">
                        ${webhooks.length === 0 ?
                            '<p style="text-align: center; color: var(--text-secondary); padding: 2rem;">Aucun webhook configuré</p>' :
                            webhooks.map(w => this.renderWebhookCard(w)).join('')
                        }
                    </div>
                </div>
            </div>
            
            <div class="card" style="margin-top: 1rem;">
                <div class="card-header">
                    <div class="card-title">📋 Événements disponibles</div>
                </div>
                <div class="card-body">
                    <div style="display: flex; flex-wrap: wrap; gap: 0.5rem;">
                        ${this.renderAvailableEvents()}
                    </div>
                </div>
            </div>
        `;
        
        container.querySelector('#add-webhook')?.addEventListener('click', () => this.showAddWebhookModal());
    }

    renderWebhookCard(webhook) {
        const statusClass = webhook.active ? (webhook.last_error ? 'error' : 'active') : 'paused';
        
        return `
            <div class="webhook-card" data-webhook-id="${webhook.id}">
                <div class="webhook-status ${statusClass}"></div>
                <div class="webhook-info">
                    <div class="webhook-name">${this.escapeHtml(webhook.name)}</div>
                    <div class="webhook-url">${this.escapeHtml(webhook.url)}</div>
                    <div class="webhook-events">
                        ${(webhook.events || []).map(e => `<span class="webhook-event-tag">${e}</span>`).join('')}
                    </div>
                    <div class="webhook-stats">
                        <span>📤 ${webhook.deliveries || 0} envois</span>
                        <span>✅ ${webhook.success_rate || 100}% succès</span>
                        ${webhook.last_triggered ? `<span>🕐 ${this.timeAgo(webhook.last_triggered)}</span>` : ''}
                    </div>
                </div>
            </div>
        `;
    }

    renderAvailableEvents() {
        const events = [
            'checkout.success', 'checkout.failed', 'checkout.started',
            'captcha.solved', 'captcha.failed',
            'proxy.dead', 'proxy.rotated',
            'balance.low', 'error.critical'
        ];
        return events.map(e => `<span class="webhook-event-tag" style="cursor: pointer;">${e}</span>`).join('');
    }

    /**
     * Section Communications
     */
    async renderCommunicationsSection(container) {
        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📨 Communications</div>
                </div>
                <div class="card-body">
                    <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem;">
                        <div style="padding: 1.5rem; background: var(--bg-secondary); border-radius: 10px;">
                            <h4 style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 1rem;">📧 Email</h4>
                            <div class="form-group">
                                <label>Service SMTP</label>
                                <select class="form-control">
                                    <option>SendGrid</option>
                                    <option>Mailgun</option>
                                    <option>AWS SES</option>
                                    <option>SMTP personnalisé</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Clé API</label>
                                <input type="password" class="form-control" placeholder="••••••••">
                            </div>
                            <button class="btn btn-secondary btn-small">🧪 Tester</button>
                        </div>
                        
                        <div style="padding: 1.5rem; background: var(--bg-secondary); border-radius: 10px;">
                            <h4 style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 1rem;">📱 SMS</h4>
                            <div class="form-group">
                                <label>Service SMS</label>
                                <select class="form-control">
                                    <option>Twilio</option>
                                    <option>Vonage</option>
                                    <option>MessageBird</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Clé API</label>
                                <input type="password" class="form-control" placeholder="••••••••">
                            </div>
                            <button class="btn btn-secondary btn-small">🧪 Tester</button>
                        </div>
                        
                        <div style="padding: 1.5rem; background: var(--bg-secondary); border-radius: 10px;">
                            <h4 style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 1rem;">💬 Discord</h4>
                            <div class="form-group">
                                <label>Webhook URL</label>
                                <input type="text" class="form-control" placeholder="https://discord.com/api/webhooks/...">
                            </div>
                            <button class="btn btn-secondary btn-small">🧪 Tester</button>
                        </div>
                        
                        <div style="padding: 1.5rem; background: var(--bg-secondary); border-radius: 10px;">
                            <h4 style="display: flex; align-items: center; gap: 0.5rem; margin-bottom: 1rem;">📱 Telegram</h4>
                            <div class="form-group">
                                <label>Bot Token</label>
                                <input type="password" class="form-control" placeholder="••••••••">
                            </div>
                            <div class="form-group">
                                <label>Chat ID</label>
                                <input type="text" class="form-control" placeholder="-100...">
                            </div>
                            <button class="btn btn-secondary btn-small">🧪 Tester</button>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    /**
     * Section Intégrations Tierces
     */
    async renderThirdPartySection(container) {
        let integrations = [];
        try {
            const data = await this.apiGet('/api/services/integrations');
            integrations = data.integrations || [];
        } catch (e) {}
        
        // Default integrations if none configured
        if (integrations.length === 0) {
            integrations = [
                { id: 'stripe', name: 'Stripe', icon: '💳', description: 'Paiements & Checkout', connected: false },
                { id: 'shopify', name: 'Shopify', icon: '🛒', description: 'E-commerce platform', connected: false },
                { id: 'zapier', name: 'Zapier', icon: '⚡', description: 'Automatisations', connected: false },
                { id: 'slack', name: 'Slack', icon: '💬', description: 'Notifications équipe', connected: false },
                { id: 'notion', name: 'Notion', icon: '📝', description: 'Documentation & Suivi', connected: false },
                { id: 'google', name: 'Google Sheets', icon: '📊', description: 'Export des données', connected: false },
                { id: 'airtable', name: 'Airtable', icon: '📋', description: 'Base de données', connected: false },
                { id: 'webhook', name: 'Webhook Custom', icon: '🔗', description: 'Votre propre endpoint', connected: false }
            ];
        }
        
        container.innerHTML = `
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🔌 Intégrations Tierces</div>
                </div>
                <div class="card-body">
                    <div class="integrations-grid">
                        ${integrations.map(i => `
                            <div class="integration-card ${i.connected ? 'connected' : ''}" data-integration="${i.id}">
                                <div class="integration-icon">${i.icon}</div>
                                <div class="integration-name">${this.escapeHtml(i.name)}</div>
                                <div class="integration-description">${this.escapeHtml(i.description)}</div>
                                <div class="integration-status ${i.connected ? 'connected' : 'disconnected'}">
                                    ${i.connected ? '✓ Connecté' : 'Non connecté'}
                                </div>
                                <button class="btn ${i.connected ? 'btn-secondary' : 'btn-primary'} btn-small" style="margin-top: 0.75rem;">
                                    ${i.connected ? 'Configurer' : 'Connecter'}
                                </button>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
    }

    // =====================================================
    // UTILITIES
    // =====================================================

    async apiGet(url) {
        const response = await fetch(url);
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
    }

    async apiPost(url, data) {
        const response = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(data)
        });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json();
    }

    escapeHtml(str) {
        if (!str) return '';
        return String(str).replace(/[&<>"']/g, m => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
        }[m]));
    }

    timeAgo(date) {
        if (!date) return '';
        const seconds = Math.floor((new Date() - new Date(date)) / 1000);
        if (seconds < 60) return 'à l\'instant';
        if (seconds < 3600) return `il y a ${Math.floor(seconds / 60)}m`;
        if (seconds < 86400) return `il y a ${Math.floor(seconds / 3600)}h`;
        return `il y a ${Math.floor(seconds / 86400)}j`;
    }

    showSuccess(msg) {
        if (window.notifications?.success) {
            window.notifications.success('Succès', msg);
        } else {
            console.log('[ServicesManager] Success:', msg);
        }
    }

    showError(msg) {
        if (window.notifications?.error) {
            window.notifications.error('Erreur', msg);
        } else {
            console.error('[ServicesManager] Error:', msg);
        }
    }

    showAddApiKeyModal() {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h3>🔑 Ajouter une Clé API</h3>
                    <button class="modal-close" onclick="this.closest('.modal-overlay').remove()">×</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Service</label>
                        <select id="new-api-service" class="form-control">
                            <option value="">-- Sélectionner --</option>
                            <option value="stripe">Stripe</option>
                            <option value="paypal">PayPal</option>
                            <option value="captcha">CAPTCHA Solver</option>
                            <option value="email">Email Service</option>
                            <option value="sms">SMS Service</option>
                            <option value="other">Autre</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Nom</label>
                        <input type="text" id="new-api-name" class="form-control" placeholder="Mon API Key">
                    </div>
                    <div class="form-group">
                        <label>Clé API</label>
                        <input type="password" id="new-api-key" class="form-control" placeholder="••••••••">
                    </div>
                    <div class="form-group">
                        <label><input type="checkbox" id="new-api-active" checked> Activé</label>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.servicesManager.saveNewApiKey()">Ajouter</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    showAddWebhookModal() {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay';
        modal.innerHTML = `
            <div class="modal-content">
                <div class="modal-header">
                    <h3>🔗 Ajouter un Webhook</h3>
                    <button class="modal-close" onclick="this.closest('.modal-overlay').remove()">×</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Nom</label>
                        <input type="text" id="new-webhook-name" class="form-control" placeholder="Mon Webhook">
                    </div>
                    <div class="form-group">
                        <label>URL</label>
                        <input type="url" id="new-webhook-url" class="form-control" placeholder="https://...">
                    </div>
                    <div class="form-group">
                        <label>Événements (séparés par virgule)</label>
                        <input type="text" id="new-webhook-events" class="form-control" placeholder="checkout.success, card.failed">
                    </div>
                    <div class="form-group">
                        <label><input type="checkbox" id="new-webhook-active" checked> Activé</label>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.servicesManager.saveNewWebhook()">Ajouter</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    async saveNewApiKey() {
        const service = document.getElementById('new-api-service')?.value;
        const name = document.getElementById('new-api-name')?.value;
        const key = document.getElementById('new-api-key')?.value;
        const active = document.getElementById('new-api-active')?.checked;

        if (!service || !name || !key) {
            this.showError('Tous les champs sont requis');
            return;
        }

        try {
            await this.apiPost('/api/services/api-keys', { service, name, key, active });
            this.showSuccess('Clé API ajoutée');
            document.querySelector('.modal-overlay')?.remove();
            await this.loadSubtabContent('api-keys');
        } catch (e) {
            this.showError('Erreur lors de l\'ajout');
        }
    }

    async saveNewWebhook() {
        const name = document.getElementById('new-webhook-name')?.value;
        const url = document.getElementById('new-webhook-url')?.value;
        const events = document.getElementById('new-webhook-events')?.value.split(',').map(e => e.trim());
        const active = document.getElementById('new-webhook-active')?.checked;

        if (!name || !url) {
            this.showError('Nom et URL sont requis');
            return;
        }

        try {
            await this.apiPost('/api/services/webhooks', { name, url, events, active });
            this.showSuccess('Webhook ajouté');
            document.querySelector('.modal-overlay')?.remove();
            await this.loadSubtabContent('webhooks');
        } catch (e) {
            this.showError('Erreur lors de l\'ajout');
        }
    }
}

// Export global
window.ServicesManager = ServicesManager;
window.servicesManager = new ServicesManager();

// Initialize when Services tab is shown
document.addEventListener('DOMContentLoaded', () => {
    // Listen for tab changes
    const observer = new MutationObserver((mutations) => {
        mutations.forEach((mutation) => {
            if (mutation.target.id === 'tab-services' && !mutation.target.classList.contains('hidden')) {
                window.servicesManager.init();
            }
        });
    });
    
    const servicesTab = document.getElementById('tab-services');
    if (servicesTab) {
        observer.observe(servicesTab, { attributes: true, attributeFilter: ['class'] });
        
        // Also init if already visible
        if (servicesTab.classList.contains('active')) {
            window.servicesManager.init();
        }
    }
});
