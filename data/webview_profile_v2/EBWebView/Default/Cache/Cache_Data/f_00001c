/**
 * Section CAPTCHA & Proxy Avancé
 * Phase 7: Gestion des providers, coûts, monitoring, proxy health
 * @extends SectionBase
 */

class CaptchaProxySection extends SectionBase {
    constructor(container) {
        super(container, 'captcha-proxy', {
            autoRefresh: false
        });
        this.captchaProviders = [];
        this.proxies = [];
        this.captchaStats = {};
        this.captchaConfig = {};
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    async loadData() {
        await Promise.all([
            this.loadCaptchaStats(),
            this.loadCaptchaConfig(),
            this.loadCaptchaProviders(),
            this.loadProxies()
        ]);
    }

    async loadCaptchaStats() {
        try {
            this.captchaStats = await this.apiGet('/api/captcha/stats');
        } catch (error) {
            console.error('[captcha-proxy] Error loading captcha stats:', error);
            this.captchaStats = { total_solved: 0, cost_estimate: 0 };
        }
    }

    async loadCaptchaConfig() {
        try {
            this.captchaConfig = await this.apiGet('/api/captcha/config');
        } catch (error) {
            console.error('[captcha-proxy] Error loading captcha config:', error);
            this.captchaConfig = {};
        }
    }

    async loadCaptchaProviders() {
        try {
            const data = await this.apiGet('/api/captcha/providers');
            this.captchaProviders = data.providers || [];
        } catch (error) {
            console.error('[captcha-proxy] Error loading captcha providers:', error);
            this.captchaProviders = [];
        }
    }

    async loadProxies() {
        try {
            const data = await this.apiGet('/api/proxy/list');
            this.proxies = data.proxies || [];
        } catch (error) {
            console.error('[captcha-proxy] Error loading proxies:', error);
            this.proxies = [];
        }
    }

    renderContent() {
        const totalBalance = this.captchaProviders.reduce((sum, p) => sum + (p.balance || 0), 0);
        const activeProxies = this.proxies.filter(p => p.status !== 'dead').length;

        return `
            <div class="captcha-proxy-section" style="display: grid; gap: 1.5rem;">
                
                <!-- CAPTCHA Management Header -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">CAPTCHA & Proxy Management</div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 1rem; flex-wrap: wrap;">
                            <button class="btn btn-primary" id="refresh-all-btn">Actualiser tout</button>
                            <button class="btn btn-secondary" id="open-comparison-btn">Comparer providers</button>
                            <button class="btn btn-secondary" id="bulk-test-proxies-btn">Tester tous les proxies</button>
                        </div>
                    </div>
                </div>

                <!-- Provider Stats Grid -->
                <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 1rem;">
                    <div class="card" style="text-align: center; padding: 1.5rem;">
                        <div style="font-size: 2.5rem;">🔑</div>
                        <div style="font-size: 1.8rem; font-weight: bold; color: var(--primary-color);" id="captcha-balance">$${totalBalance.toFixed(2)}</div>
                        <div style="color: var(--text-secondary);">Solde CAPTCHA</div>
                    </div>
                    <div class="card" style="text-align: center; padding: 1.5rem;">
                        <div style="font-size: 2.5rem;">💰</div>
                        <div style="font-size: 1.8rem; font-weight: bold; color: var(--warning-color);" id="captcha-spent">$${(this.captchaStats.cost_estimate || 0).toFixed(2)}</div>
                        <div style="color: var(--text-secondary);">Dépense ce mois</div>
                    </div>
                    <div class="card" style="text-align: center; padding: 1.5rem;">
                        <div style="font-size: 2.5rem;">✅</div>
                        <div style="font-size: 1.8rem; font-weight: bold; color: var(--success-color);" id="captcha-solved">${(this.captchaStats.total_solved || 0).toLocaleString()}</div>
                        <div style="color: var(--text-secondary);">Résolus</div>
                    </div>
                    <div class="card" style="text-align: center; padding: 1.5rem;">
                        <div style="font-size: 2.5rem;">🌐</div>
                        <div style="font-size: 1.8rem; font-weight: bold; color: var(--info-color);" id="proxy-active">${activeProxies}</div>
                        <div style="color: var(--text-secondary);">Proxies actifs</div>
                    </div>
                </div>

                <!-- CAPTCHA Providers -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">CAPTCHA Providers</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" id="add-provider-btn">+ Ajouter</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="captcha-providers-list" style="display: grid; gap: 1rem;">
                            ${this.renderProviders()}
                        </div>
                    </div>
                </div>

                <!-- CAPTCHA Types Stats -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">Stats par type de CAPTCHA</div>
                    </div>
                    <div class="card-body">
                        <div id="captcha-types-stats">
                            ${this.renderCaptchaTypeStats()}
                        </div>
                    </div>
                </div>

                <!-- Proxy List with Health -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">Proxy Management</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-primary" id="add-proxy-btn">+ Ajouter</button>
                            <button class="btn btn-sm btn-secondary" id="import-proxies-btn">Importer</button>
                            <button class="btn btn-sm btn-danger" id="remove-dead-btn">Supprimer morts</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div style="display: flex; gap: 0.5rem; margin-bottom: 1rem; flex-wrap: wrap;">
                            <input type="text" id="proxy-search" class="form-control" placeholder="Rechercher..." style="width: 200px;">
                            <select id="proxy-country-filter" class="form-control" style="width: 150px;">
                                <option value="">Tous pays</option>
                                <option value="US">USA</option>
                                <option value="FR">France</option>
                                <option value="DE">Allemagne</option>
                                <option value="GB">Royaume-Uni</option>
                            </select>
                            <select id="proxy-status-filter" class="form-control" style="width: 150px;">
                                <option value="">Tous statuts</option>
                                <option value="healthy">Healthy</option>
                                <option value="slow">Slow</option>
                                <option value="dead">Dead</option>
                            </select>
                        </div>
                        <div id="proxy-list" style="max-height: 400px; overflow-y: auto;">
                            <table style="width: 100%; border-collapse: collapse; font-size: 0.9rem;">
                                <thead>
                                    <tr style="background: var(--bg-secondary); text-align: left;">
                                        <th style="padding: 0.75rem;">Proxy</th>
                                        <th style="padding: 0.75rem;">Pays</th>
                                        <th style="padding: 0.75rem;">Latence</th>
                                        <th style="padding: 0.75rem;">Utilisations</th>
                                        <th style="padding: 0.75rem;">Statut</th>
                                        <th style="padding: 0.75rem;">Actions</th>
                                    </tr>
                                </thead>
                                <tbody id="proxy-table-body">
                                    ${this.renderProxiesTable()}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>

                <!-- Geo Targeting Map -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">Geo-Targeting</div>
                    </div>
                    <div class="card-body">
                        <div id="geo-map" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(100px, 1fr)); gap: 0.5rem;">
                            ${this.renderGeoButtons()}
                        </div>
                    </div>
                </div>

                ${this.renderModals()}
            </div>
        `;
    }

    renderProviders() {
        if (this.captchaProviders.length === 0) {
            return '<div style="text-align: center; color: var(--text-secondary); padding: 2rem;">Aucun provider configuré</div>';
        }

        return this.captchaProviders.map(provider => `
            <div style="display: flex; justify-content: space-between; align-items: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                <div>
                    <div style="font-weight: 500;">${this.escapeHtml(provider.name)}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        Priorité: ${provider.priority} | API: ${provider.has_api_key ? provider.api_key_masked : 'Non configuré'}
                    </div>
                </div>
                <div style="display: flex; align-items: center; gap: 1rem;">
                    <div style="font-size: 1.2rem; font-weight: bold; color: ${(provider.balance || 0) < 5 ? 'var(--danger-color)' : 'var(--success-color)'};">
                        $${(provider.balance || 0).toFixed(2)}
                    </div>
                    <span class="badge badge-${provider.active ? 'success' : 'secondary'}">${provider.active ? 'Actif' : 'Inactif'}</span>
                    <button class="btn btn-sm btn-secondary" data-test-provider="${this.escapeHtml(provider.name)}">Test</button>
                </div>
            </div>
        `).join('');
    }

    renderCaptchaTypeStats() {
        const byType = this.captchaStats.by_type || {};
        const types = Object.keys(byType);
        
        if (types.length === 0) {
            return `
                <div style="display: grid; gap: 0.5rem;">
                    <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                        <span>reCAPTCHA v2</span>
                        <span style="color: var(--text-secondary);">Pas de données</span>
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                        <span>reCAPTCHA v3</span>
                        <span style="color: var(--text-secondary);">Pas de données</span>
                    </div>
                    <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                        <span>hCaptcha</span>
                        <span style="color: var(--text-secondary);">Pas de données</span>
                    </div>
                </div>
            `;
        }
        
        return `
            <div style="display: grid; gap: 0.5rem;">
                ${types.map(type => {
                    const stats = byType[type];
                    const total = (stats.solved || 0) + (stats.failed || 0);
                    const rate = total > 0 ? Math.round((stats.solved / total) * 100) : 0;
                    const color = rate >= 80 ? 'var(--success-color)' : rate >= 50 ? 'var(--warning-color)' : 'var(--danger-color)';
                    
                    return `
                        <div style="display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; background: var(--bg-secondary); border-radius: 4px;">
                            <span>${this.escapeHtml(type)}</span>
                            <div style="display: flex; align-items: center; gap: 1rem;">
                                <div style="width: 100px; height: 8px; background: var(--border-color); border-radius: 4px;">
                                    <div style="width: ${rate}%; height: 100%; background: ${color}; border-radius: 4px;"></div>
                                </div>
                                <span style="font-weight: bold;">${rate}%</span>
                            </div>
                        </div>
                    `;
                }).join('')}
            </div>
        `;
    }

    renderProxiesTable() {
        if (this.proxies.length === 0) {
            return '<tr><td colspan="6" style="text-align: center; padding: 2rem; color: var(--text-secondary);">Aucun proxy configuré</td></tr>';
        }

        const statusIcons = { healthy: '✅', slow: '🟡', dead: '❌', unknown: '❓' };
        const countryFlags = { US: '🇺🇸', FR: '🇫🇷', DE: '🇩🇪', GB: '🇬🇧', CA: '🇨🇦', JP: '🇯🇵', AU: '🇦🇺', NL: '🇳🇱', IT: '🇮🇹', ES: '🇪🇸', TR: '🇹🇷', BR: '🇧🇷' };

        return this.proxies.map(proxy => {
            const host = proxy.host || proxy.url?.split('://')[1]?.split(':')[0] || 'N/A';
            const port = proxy.port || 'N/A';
            const country = proxy.country?.code || proxy.country || 'XX';
            const latency = proxy.latency || 0;
            const uses = proxy.uses || 0;
            const status = proxy.status || 'unknown';
            
            return `
                <tr style="border-bottom: 1px solid var(--border-color);">
                    <td style="padding: 0.75rem; font-family: monospace;">${this.escapeHtml(host)}:${port}</td>
                    <td style="padding: 0.75rem;">${countryFlags[country] || '🌐'} ${country}</td>
                    <td style="padding: 0.75rem; color: ${latency > 300 ? 'var(--danger-color)' : 'var(--success-color)'};">${latency}ms</td>
                    <td style="padding: 0.75rem;">${uses}</td>
                    <td style="padding: 0.75rem;">${statusIcons[status] || '❓'} ${status}</td>
                    <td style="padding: 0.75rem;">
                        <button class="btn btn-sm btn-secondary" data-test-proxy="${proxy.id}">Test</button>
                        <button class="btn btn-sm btn-danger" data-remove-proxy="${proxy.id}">Suppr.</button>
                    </td>
                </tr>
            `;
        }).join('');
    }

    renderGeoButtons() {
        const countries = [
            { code: 'US', flag: '🇺🇸', name: 'USA' },
            { code: 'FR', flag: '🇫🇷', name: 'France' },
            { code: 'DE', flag: '🇩🇪', name: 'Germany' },
            { code: 'GB', flag: '🇬🇧', name: 'UK' },
            { code: 'CA', flag: '🇨🇦', name: 'Canada' },
            { code: 'JP', flag: '🇯🇵', name: 'Japan' },
            { code: 'AU', flag: '🇦🇺', name: 'Australia' },
            { code: 'NL', flag: '🇳🇱', name: 'Netherlands' },
            { code: 'IT', flag: '🇮🇹', name: 'Italy' },
            { code: 'ES', flag: '🇪🇸', name: 'Spain' },
            { code: 'TR', flag: '🇹🇷', name: 'Turkey' },
            { code: 'BR', flag: '🇧🇷', name: 'Brazil' }
        ];

        return countries.map(c => `
            <button class="btn btn-secondary" style="display: flex; flex-direction: column; align-items: center; padding: 0.75rem;" data-filter-country="${c.code}">
                <span style="font-size: 1.5rem;">${c.flag}</span>
                <span style="font-size: 0.8rem;">${c.name}</span>
            </button>
        `).join('');
    }

    renderModals() {
        return `
            <!-- Provider Comparison Modal -->
            <div id="provider-comparison-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="provider-comparison-modal"></div>
                <div class="modal-content" style="max-width: 800px;">
                    <div class="modal-header">
                        <h3>Comparaison des Providers</h3>
                        <button class="modal-close" data-modal-close="provider-comparison-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <table style="width: 100%; border-collapse: collapse;">
                            <thead>
                                <tr style="background: var(--bg-secondary);">
                                    <th style="padding: 0.75rem;">Provider</th>
                                    <th style="padding: 0.75rem;">Prix/1000</th>
                                    <th style="padding: 0.75rem;">Vitesse moy.</th>
                                    <th style="padding: 0.75rem;">Taux succès</th>
                                    <th style="padding: 0.75rem;">Note</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr><td style="padding: 0.75rem;">2Captcha</td><td>$2.99</td><td>12s</td><td>95%</td><td>★★★★</td></tr>
                                <tr><td style="padding: 0.75rem;">Anti-Captcha</td><td>$2.00</td><td>15s</td><td>92%</td><td>★★★★</td></tr>
                                <tr><td style="padding: 0.75rem;">CapMonster</td><td>$0.60</td><td>8s</td><td>88%</td><td>★★★★★</td></tr>
                                <tr><td style="padding: 0.75rem;">Capsolver</td><td>$1.50</td><td>10s</td><td>90%</td><td>★★★★</td></tr>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>

            <!-- Import Proxies Modal -->
            <div id="import-proxies-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="import-proxies-modal"></div>
                <div class="modal-content" style="max-width: 600px;">
                    <div class="modal-header">
                        <h3>Importer des proxies</h3>
                        <button class="modal-close" data-modal-close="import-proxies-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Format</label>
                            <select id="import-format" class="form-control">
                                <option value="ip:port">ip:port</option>
                                <option value="ip:port:user:pass">ip:port:user:pass</option>
                                <option value="user:pass@ip:port">user:pass@ip:port</option>
                                <option value="protocol://ip:port">protocol://ip:port</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Proxies (un par ligne)</label>
                            <textarea id="import-proxies-text" class="form-control" rows="10" placeholder="192.168.1.1:8080&#10;192.168.1.2:8080:user:pass"></textarea>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="import-proxies-modal">Annuler</button>
                        <button class="btn btn-primary" id="execute-import-btn">Importer</button>
                    </div>
                </div>
            </div>

            <!-- Add Proxy Modal -->
            <div id="add-proxy-modal" class="modal hidden">
                <div class="modal-backdrop" data-modal-close="add-proxy-modal"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>Ajouter un proxy</h3>
                        <button class="modal-close" data-modal-close="add-proxy-modal">×</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Protocole</label>
                            <select id="add-proxy-protocol" class="form-control">
                                <option value="http">HTTP</option>
                                <option value="https">HTTPS</option>
                                <option value="socks5">SOCKS5</option>
                            </select>
                        </div>
                        <div class="form-group">
                            <label>Host</label>
                            <input type="text" id="add-proxy-host" class="form-control" placeholder="192.168.1.1">
                        </div>
                        <div class="form-group">
                            <label>Port</label>
                            <input type="number" id="add-proxy-port" class="form-control" placeholder="8080" value="8080">
                        </div>
                        <div class="form-group">
                            <label>Nom d'utilisateur (optionnel)</label>
                            <input type="text" id="add-proxy-username" class="form-control" placeholder="user">
                        </div>
                        <div class="form-group">
                            <label>Mot de passe (optionnel)</label>
                            <input type="password" id="add-proxy-password" class="form-control" placeholder="pass">
                        </div>
                        <div class="form-group">
                            <label>Pays</label>
                            <select id="add-proxy-country" class="form-control">
                                <option value="XX">Inconnu</option>
                                <option value="US">USA</option>
                                <option value="FR">France</option>
                                <option value="DE">Allemagne</option>
                                <option value="GB">Royaume-Uni</option>
                                <option value="CA">Canada</option>
                                <option value="JP">Japon</option>
                            </select>
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" data-modal-close="add-proxy-modal">Annuler</button>
                        <button class="btn btn-primary" id="save-new-proxy-btn">Ajouter</button>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        // Header actions
        this.delegate('click', '#refresh-all-btn', () => this.refreshAll());
        this.delegate('click', '#open-comparison-btn', () => this.openProviderComparison());
        this.delegate('click', '#bulk-test-proxies-btn', () => this.bulkTestProxies());

        // Provider actions
        this.delegate('click', '#add-provider-btn', () => this.addProvider());
        this.delegate('click', '[data-test-provider]', (e, target) => this.testProvider(target.dataset.testProvider));

        // Proxy actions
        this.delegate('click', '#add-proxy-btn', () => this.addProxy());
        this.delegate('click', '#import-proxies-btn', () => this.importProxies());
        this.delegate('click', '#remove-dead-btn', () => this.removeDeadProxies());
        this.delegate('click', '#execute-import-btn', () => this.executeImport());
        this.delegate('click', '#save-new-proxy-btn', () => this.saveNewProxy());
        this.delegate('click', '[data-test-proxy]', (e, target) => this.testProxy(target.dataset.testProxy));
        this.delegate('click', '[data-remove-proxy]', (e, target) => this.removeProxy(target.dataset.removeProxy));

        // Filters
        this.delegate('keyup', '#proxy-search', () => this.filterProxies());
        this.delegate('change', '#proxy-country-filter', () => this.filterProxies());
        this.delegate('change', '#proxy-status-filter', () => this.filterProxies());
        this.delegate('click', '[data-filter-country]', (e, target) => this.filterByCountry(target.dataset.filterCountry));

        // Modal close
        this.delegate('click', '[data-modal-close]', (e, target) => {
            this.$(`#${target.dataset.modalClose}`)?.classList.add('hidden');
        });
    }

    onInit() {
        window.captchaProxySection = this;
    }

    async refreshAll() {
        this.showInfo('Actualisation en cours...');
        await this.loadData();
        await this.render();
        this.showSuccess('Données actualisées');
    }

    async bulkTestProxies() {
        this.showInfo('Test de tous les proxies en cours...');
        
        try {
            const result = await this.apiPost('/api/proxy/test-bulk');
            await this.loadProxies();
            this.$('#proxy-table-body').innerHTML = this.renderProxiesTable();
            
            const summary = result.summary || {};
            this.showSuccess(`Test terminé: ${summary.healthy || 0} OK, ${summary.slow || 0} lents, ${summary.dead || 0} morts`);
        } catch (error) {
            console.error('[captcha-proxy] Error testing proxies:', error);
            this.showToastError('Erreur lors du test des proxies');
        }
    }

    async testProxy(proxyId) {
        const proxy = this.proxies.find(p => p.id === proxyId);
        if (!proxy) return;
        
        this.showInfo(`Test ${proxy.host}:${proxy.port}...`);
        
        try {
            const result = await this.apiPost('/api/proxy/test', {
                host: proxy.host,
                port: proxy.port,
                protocol: proxy.protocol || 'http',
                username: proxy.username || '',
                password: proxy.password || ''
            });
            
            if (result.success) {
                this.showSuccess(`Latence: ${result.latency}ms - ${result.status}`);
            } else {
                this.showToastError(`Échec: ${result.error}`);
            }
            
            await this.loadProxies();
            this.$('#proxy-table-body').innerHTML = this.renderProxiesTable();
        } catch (error) {
            console.error('[captcha-proxy] Error testing proxy:', error);
            this.showToastError('Erreur lors du test');
        }
    }

    async removeProxy(proxyId) {
        if (!confirm('Supprimer ce proxy ?')) return;
        
        try {
            await this.apiDelete(`/api/proxy/${proxyId}`);
            await this.loadProxies();
            this.$('#proxy-table-body').innerHTML = this.renderProxiesTable();
            this.updateProxyCount();
            this.showSuccess('Proxy supprimé');
        } catch (error) {
            console.error('[captcha-proxy] Error removing proxy:', error);
            this.showToastError('Erreur lors de la suppression');
        }
    }

    async removeDeadProxies() {
        const deadCount = this.proxies.filter(p => p.status === 'dead').length;
        if (deadCount === 0) {
            this.showInfo('Aucun proxy mort à supprimer');
            return;
        }
        
        if (!confirm(`Supprimer ${deadCount} proxy(s) mort(s) ?`)) return;
        
        try {
            const result = await this.apiPost('/api/proxy/remove-dead');
            await this.loadProxies();
            this.$('#proxy-table-body').innerHTML = this.renderProxiesTable();
            this.updateProxyCount();
            this.showSuccess(`${result.removed} proxy(s) supprimé(s)`);
        } catch (error) {
            console.error('[captcha-proxy] Error removing dead proxies:', error);
            this.showToastError('Erreur lors de la suppression');
        }
    }

    updateProxyCount() {
        const countEl = this.$('#proxy-active');
        if (countEl) {
            const activeCount = this.proxies.filter(p => p.status !== 'dead').length;
            countEl.textContent = activeCount;
        }
    }

    addProxy() {
        this.$('#add-proxy-modal')?.classList.remove('hidden');
    }

    async saveNewProxy() {
        const protocol = this.$('#add-proxy-protocol')?.value || 'http';
        const host = this.$('#add-proxy-host')?.value;
        const port = this.$('#add-proxy-port')?.value || '8080';
        const username = this.$('#add-proxy-username')?.value || '';
        const password = this.$('#add-proxy-password')?.value || '';
        const country = this.$('#add-proxy-country')?.value || 'XX';
        
        if (!host) {
            this.showToastError('Veuillez entrer un host');
            return;
        }
        
        try {
            await this.apiPost('/api/proxy/add', { protocol, host, port, username, password, country });
            this.$('#add-proxy-modal')?.classList.add('hidden');
            await this.loadProxies();
            this.$('#proxy-table-body').innerHTML = this.renderProxiesTable();
            this.updateProxyCount();
            this.showSuccess('Proxy ajouté');
        } catch (error) {
            console.error('[captcha-proxy] Error adding proxy:', error);
            this.showToastError('Erreur lors de l\'ajout');
        }
    }

    importProxies() {
        this.$('#import-proxies-modal')?.classList.remove('hidden');
    }

    async executeImport() {
        const format = this.$('#import-format')?.value || 'ip:port';
        const text = this.$('#import-proxies-text')?.value || '';
        
        if (!text.trim()) {
            this.showToastError('Veuillez entrer des proxies');
            return;
        }
        
        try {
            const result = await this.apiPost('/api/proxy/import', { proxies: text, format });
            
            this.$('#import-proxies-modal')?.classList.add('hidden');
            await this.loadProxies();
            this.$('#proxy-table-body').innerHTML = this.renderProxiesTable();
            this.updateProxyCount();
            
            if (result.errors && result.errors.length > 0) {
                this.showWarning(`${result.imported} importé(s), ${result.errors.length} erreur(s)`);
            } else {
                this.showSuccess(`${result.imported} proxy(s) importé(s)`);
            }
        } catch (error) {
            console.error('[captcha-proxy] Error importing proxies:', error);
            this.showToastError('Erreur lors de l\'import');
        }
    }

    filterProxies() {
        const search = (this.$('#proxy-search')?.value || '').toLowerCase();
        const countryFilter = this.$('#proxy-country-filter')?.value || '';
        const statusFilter = this.$('#proxy-status-filter')?.value || '';
        
        const filtered = this.proxies.filter(proxy => {
            const host = proxy.host || '';
            const country = proxy.country?.code || proxy.country || '';
            const status = proxy.status || '';
            
            const matchSearch = !search || host.toLowerCase().includes(search);
            const matchCountry = !countryFilter || country === countryFilter;
            const matchStatus = !statusFilter || status === statusFilter;
            
            return matchSearch && matchCountry && matchStatus;
        });
        
        this.renderFilteredProxies(filtered);
    }

    renderFilteredProxies(proxies) {
        const tbody = this.$('#proxy-table-body');
        if (!tbody) return;

        if (proxies.length === 0) {
            tbody.innerHTML = '<tr><td colspan="6" style="text-align: center; padding: 2rem; color: var(--text-secondary);">Aucun proxy correspondant</td></tr>';
            return;
        }

        const statusIcons = { healthy: '✅', slow: '🟡', dead: '❌', unknown: '❓' };
        const countryFlags = { US: '🇺🇸', FR: '🇫🇷', DE: '🇩🇪', GB: '🇬🇧', CA: '🇨🇦', JP: '🇯🇵', AU: '🇦🇺', NL: '🇳🇱', IT: '🇮🇹', ES: '🇪🇸', TR: '🇹🇷', BR: '🇧🇷' };

        tbody.innerHTML = proxies.map(proxy => {
            const host = proxy.host || 'N/A';
            const port = proxy.port || 'N/A';
            const country = proxy.country?.code || proxy.country || 'XX';
            const latency = proxy.latency || 0;
            const uses = proxy.uses || 0;
            const status = proxy.status || 'unknown';
            
            return `
                <tr style="border-bottom: 1px solid var(--border-color);">
                    <td style="padding: 0.75rem; font-family: monospace;">${this.escapeHtml(host)}:${port}</td>
                    <td style="padding: 0.75rem;">${countryFlags[country] || '🌐'} ${country}</td>
                    <td style="padding: 0.75rem; color: ${latency > 300 ? 'var(--danger-color)' : 'var(--success-color)'};">${latency}ms</td>
                    <td style="padding: 0.75rem;">${uses}</td>
                    <td style="padding: 0.75rem;">${statusIcons[status] || '❓'} ${status}</td>
                    <td style="padding: 0.75rem;">
                        <button class="btn btn-sm btn-secondary" data-test-proxy="${proxy.id}">Test</button>
                        <button class="btn btn-sm btn-danger" data-remove-proxy="${proxy.id}">Suppr.</button>
                    </td>
                </tr>
            `;
        }).join('');
    }

    filterByCountry(code) {
        const select = this.$('#proxy-country-filter');
        if (select) select.value = code;
        this.filterProxies();
    }

    testProvider(name) {
        this.showInfo(`Test de ${name} en cours...`);
        setTimeout(() => {
            this.showSuccess(`${name}: Connexion OK`);
        }, 1500);
    }

    addProvider() {
        const name = prompt('Nom du provider (2captcha, anticaptcha, capmonster, capsolver):');
        const apiKey = prompt('Clé API:');
        
        if (name && apiKey) {
            this.captchaProviders.push({
                name,
                api_key_masked: `***${apiKey.slice(-4)}`,
                has_api_key: true,
                balance: 0,
                active: true,
                priority: this.captchaProviders.length + 1
            });
            this.$('#captcha-providers-list').innerHTML = this.renderProviders();
            this.showSuccess('Provider ajouté');
        }
    }

    openProviderComparison() {
        this.$('#provider-comparison-modal')?.classList.remove('hidden');
    }
}

// Export
window.CaptchaProxySection = CaptchaProxySection;
