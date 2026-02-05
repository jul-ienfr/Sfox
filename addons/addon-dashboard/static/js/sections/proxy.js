/**
 * Proxy Management Section - Dashboard Integration
 * Gestion des proxies, rotation et validation
 */

export class ProxySection {
    constructor(container) {
        this.container = container;
        this.proxies = [];
        this.stats = {};
    }

    async init() {
        await this.render();
        await this.loadProxies();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="proxy-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🌐 Gestion des Proxies</h3>
                        <div class="header-actions">
                            <button class="btn-primary" id="add-proxy">
                                <i class="icon-plus"></i> Ajouter Proxy
                            </button>
                            <button class="btn-secondary" id="import-proxies">
                                <i class="icon-upload"></i> Importer Liste
                            </button>
                            <button class="btn-secondary" id="test-all-proxies">
                                <i class="icon-test"></i> Tester Tous
                            </button>
                        </div>
                    </div>

                    <!-- Stats -->
                    <div class="proxy-stats">
                        <div class="stat-card">
                            <div class="stat-icon">📊</div>
                            <div class="stat-content">
                                <div class="stat-label">Total</div>
                                <div class="stat-value" id="proxy-total">0</div>
                            </div>
                        </div>
                        <div class="stat-card active">
                            <div class="stat-icon">✅</div>
                            <div class="stat-content">
                                <div class="stat-label">Actifs</div>
                                <div class="stat-value" id="proxy-active">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">❌</div>
                            <div class="stat-content">
                                <div class="stat-label">Inactifs</div>
                                <div class="stat-value" id="proxy-inactive">0</div>
                            </div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-icon">⚡</div>
                            <div class="stat-content">
                                <div class="stat-label">Latence Moy.</div>
                                <div class="stat-value" id="proxy-latency">0ms</div>
                            </div>
                        </div>
                    </div>

                    <!-- Filters -->
                    <div class="proxy-filters">
                        <input type="text" id="proxy-search" placeholder="🔍 Rechercher..." class="search-input">
                        <select id="proxy-filter-status" class="filter-select">
                            <option value="all">Tous les statuts</option>
                            <option value="active">Actifs</option>
                            <option value="inactive">Inactifs</option>
                            <option value="testing">En test</option>
                        </select>
                        <select id="proxy-filter-type" class="filter-select">
                            <option value="all">Tous les types</option>
                            <option value="http">HTTP</option>
                            <option value="https">HTTPS</option>
                            <option value="socks4">SOCKS4</option>
                            <option value="socks5">SOCKS5</option>
                        </select>
                        <select id="proxy-filter-country" class="filter-select">
                            <option value="all">Tous les pays</option>
                            <option value="FR">France</option>
                            <option value="US">USA</option>
                            <option value="GB">UK</option>
                            <option value="DE">Allemagne</option>
                        </select>
                    </div>

                    <!-- Proxy List -->
                    <div id="proxies-list" class="proxies-list">
                        <div class="loading">Chargement des proxies...</div>
                    </div>
                </div>

                <!-- Rotation Configuration -->
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔄 Configuration Rotation</h3>
                    </div>
                    <form id="rotation-form" class="form-grid">
                        <div class="form-group">
                            <label>Mode de Rotation</label>
                            <select name="rotation_mode">
                                <option value="sequential">Séquentiel</option>
                                <option value="random">Aléatoire</option>
                                <option value="round-robin">Round Robin</option>
                                <option value="least-used">Moins Utilisé</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label>Changer après (requêtes)</label>
                            <input type="number" name="rotate_after" value="10" min="1">
                        </div>

                        <div class="form-group">
                            <label>Timeout (secondes)</label>
                            <input type="number" name="timeout" value="10" min="1">
                        </div>

                        <div class="form-group">
                            <label>Retries Max</label>
                            <input type="number" name="max_retries" value="3" min="1">
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="auto_remove_dead" checked>
                                Supprimer automatiquement les proxies morts
                            </label>
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="enable_sticky_sessions" checked>
                                Sessions persistantes (sticky sessions)
                            </label>
                        </div>

                        <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                    </form>
                </div>
            </div>
        `;
    }

    async loadProxies() {
        try {
            const response = await fetch('/api/proxy/list');
            const data = await response.json();
            this.proxies = data.proxies || [];
            this.renderProxies();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement proxies:', error);
            this.showError('Impossible de charger les proxies');
        }
    }

    renderProxies(filter = {}) {
        const list = document.getElementById('proxies-list');
        let filtered = this.proxies;

        // Apply filters
        if (filter.status && filter.status !== 'all') {
            filtered = filtered.filter(p => p.status === filter.status);
        }
        if (filter.type && filter.type !== 'all') {
            filtered = filtered.filter(p => p.type === filter.type);
        }
        if (filter.country && filter.country !== 'all') {
            filtered = filtered.filter(p => p.country === filter.country);
        }
        if (filter.search) {
            const search = filter.search.toLowerCase();
            filtered = filtered.filter(p => 
                p.host.toLowerCase().includes(search) ||
                p.country?.toLowerCase().includes(search)
            );
        }

        if (filtered.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun proxy trouvé</div>';
            return;
        }

        list.innerHTML = filtered.map(proxy => `
            <div class="proxy-item ${proxy.status}" data-id="${proxy.id}">
                <div class="proxy-status">
                    ${this.getStatusIcon(proxy.status)}
                </div>
                <div class="proxy-info">
                    <div class="proxy-header">
                        <span class="proxy-host">${proxy.host}:${proxy.port}</span>
                        <span class="proxy-type badge">${proxy.type}</span>
                        ${proxy.country ? `<span class="proxy-country">🌍 ${proxy.country}</span>` : ''}
                    </div>
                    <div class="proxy-details">
                        ${proxy.latency ? `<span>⚡ ${proxy.latency}ms</span>` : ''}
                        ${proxy.last_used ? `<span>🕐 Utilisé ${this.timeAgo(proxy.last_used)}</span>` : ''}
                        ${proxy.success_rate !== undefined ? `<span>📊 ${proxy.success_rate}% succès</span>` : ''}
                    </div>
                    ${proxy.auth ? '<div class="proxy-auth">🔐 Authentification requise</div>' : ''}
                </div>
                <div class="proxy-actions">
                    <button class="btn-icon" data-action="test" title="Tester">
                        <i class="icon-test">🧪</i>
                    </button>
                    <button class="btn-icon" data-action="edit" title="Modifier">
                        <i class="icon-edit">✏️</i>
                    </button>
                    <button class="btn-icon" data-action="delete" title="Supprimer">
                        <i class="icon-trash">🗑️</i>
                    </button>
                </div>
            </div>
        `).join('');
    }

    getStatusIcon(status) {
        const icons = {
            active: '✅',
            inactive: '❌',
            testing: '🔄',
            unknown: '❓'
        };
        return icons[status] || '❓';
    }

    timeAgo(timestamp) {
        const seconds = Math.floor((new Date() - new Date(timestamp)) / 1000);
        if (seconds < 60) return 'à l\'instant';
        if (seconds < 3600) return `il y a ${Math.floor(seconds / 60)}min`;
        if (seconds < 86400) return `il y a ${Math.floor(seconds / 3600)}h`;
        return `il y a ${Math.floor(seconds / 86400)}j`;
    }

    updateStats() {
        const total = this.proxies.length;
        const active = this.proxies.filter(p => p.status === 'active').length;
        const inactive = this.proxies.filter(p => p.status === 'inactive').length;
        const avgLatency = this.proxies
            .filter(p => p.latency)
            .reduce((sum, p) => sum + p.latency, 0) / total || 0;

        document.getElementById('proxy-total').textContent = total;
        document.getElementById('proxy-active').textContent = active;
        document.getElementById('proxy-inactive').textContent = inactive;
        document.getElementById('proxy-latency').textContent = Math.round(avgLatency) + 'ms';
    }

    setupEventListeners() {
        // Add proxy
        document.getElementById('add-proxy')?.addEventListener('click', () => {
            this.showAddModal();
        });

        // Import proxies
        document.getElementById('import-proxies')?.addEventListener('click', () => {
            this.showImportModal();
        });

        // Test all
        document.getElementById('test-all-proxies')?.addEventListener('click', () => {
            this.testAllProxies();
        });

        // Search and filters
        document.getElementById('proxy-search')?.addEventListener('input', (e) => {
            this.applyFilters();
        });

        ['proxy-filter-status', 'proxy-filter-type', 'proxy-filter-country'].forEach(id => {
            document.getElementById(id)?.addEventListener('change', () => {
                this.applyFilters();
            });
        });

        // Proxy actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (action) {
                const item = action.closest('.proxy-item');
                const proxyId = item?.dataset.id;
                
                switch (action.dataset.action) {
                    case 'test':
                        this.testProxy(proxyId);
                        break;
                    case 'edit':
                        this.editProxy(proxyId);
                        break;
                    case 'delete':
                        this.deleteProxy(proxyId);
                        break;
                }
            }
        });

        // Rotation form
        document.getElementById('rotation-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveRotationConfig();
        });
    }

    applyFilters() {
        const filters = {
            search: document.getElementById('proxy-search')?.value,
            status: document.getElementById('proxy-filter-status')?.value,
            type: document.getElementById('proxy-filter-type')?.value,
            country: document.getElementById('proxy-filter-country')?.value
        };
        this.renderProxies(filters);
    }

    async testProxy(id) {
        try {
            const response = await fetch(`/api/proxy/test/${id}`, { method: 'POST' });
            const data = await response.json();
            this.showToast(data.success ? 'Proxy opérationnel' : 'Proxy inactif', data.success ? 'success' : 'error');
            await this.loadProxies();
        } catch (error) {
            console.error('Erreur test proxy:', error);
        }
    }

    async testAllProxies() {
        if (!confirm('Tester tous les proxies ? Cela peut prendre du temps.')) return;
        
        try {
            const response = await fetch('/api/proxy/test-all', { method: 'POST' });
            this.showToast('Test de tous les proxies lancé', 'info');
            // Refresh après quelques secondes
            setTimeout(() => this.loadProxies(), 5000);
        } catch (error) {
            console.error('Erreur test tous proxies:', error);
        }
    }

    async deleteProxy(id) {
        if (!confirm('Supprimer ce proxy ?')) return;
        
        try {
            await fetch(`/api/proxy/${id}`, { method: 'DELETE' });
            await this.loadProxies();
        } catch (error) {
            console.error('Erreur suppression proxy:', error);
        }
    }

    async saveRotationConfig() {
        const form = document.getElementById('rotation-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);
        
        try {
            const response = await fetch('/api/proxy/rotation-config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });
            
            if (response.ok) {
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
        }
    }

    showAddModal() {
        console.log('Modal ajout proxy à implémenter');
    }

    showImportModal() {
        console.log('Modal import proxies à implémenter');
    }

    editProxy(id) {
        console.log('Édition proxy:', id);
    }

    showError(message) {
        const list = document.getElementById('proxies-list');
        if (list) {
            list.innerHTML = `<div class="error-state">${message}</div>`;
        }
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        // Cleanup
    }
}

window.ProxySection = ProxySection;
