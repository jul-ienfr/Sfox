/**
 * Retry Auto Section - Dashboard Integration
 * Gestion des retry automatiques
 * 
 * @extends SectionBase
 */

class RetrySection extends SectionBase {
    constructor(container) {
        super(container, 'retry', {
            autoRefresh: true,
            refreshInterval: 5000
        });
        
        this.retryQueue = [];
        this.config = {
            enabled: true,
            maxAttempts: 3,
            delayMs: 5000,
            exponentialBackoff: true,
            backoffMultiplier: 2,
            maxDelayMs: 60000,
            retryOnErrors: ['timeout', 'network', 'captcha', '503', '429']
        };
        
        window.retrySection = this;
    }

    async loadData() {
        await Promise.all([
            this.loadConfig(),
            this.loadRetryQueue()
        ]);
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/retry/config');
            this.config = { ...this.config, ...data.config };
        } catch (error) {
            console.warn('Config retry par défaut utilisée');
        }
    }

    async loadRetryQueue() {
        try {
            const data = await this.apiGet('/api/retry/queue');
            this.retryQueue = data.queue || [];
        } catch (error) {
            this.retryQueue = [];
        }
    }

    render() {
        const html = `
            <div class="retry-section">
                <!-- Stats rapides -->
                <div class="section-header-bar">
                    <div class="header-stats">
                        <div class="stat-item ${this.config.enabled ? 'stat-active' : ''}">
                            <span class="stat-icon">🔄</span>
                            <span class="stat-value">${this.config.enabled ? 'Actif' : 'Inactif'}</span>
                            <span class="stat-label">Statut</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-icon">⏳</span>
                            <span class="stat-value">${this.retryQueue.length}</span>
                            <span class="stat-label">En attente</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-icon">🔁</span>
                            <span class="stat-value">${this.config.maxAttempts}</span>
                            <span class="stat-label">Essais max</span>
                        </div>
                    </div>
                    <div class="header-actions">
                        <button class="btn ${this.config.enabled ? 'btn-warning' : 'btn-success'}" 
                                onclick="retrySection.toggleEnabled()">
                            ${this.config.enabled ? '⏸️ Désactiver' : '▶️ Activer'}
                        </button>
                    </div>
                </div>

                <!-- Configuration -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">⚙️ Configuration Retry</div>
                    </div>
                    <div class="card-body">
                        <div class="form-row">
                            <div class="form-group">
                                <label>Nombre max de tentatives</label>
                                <input type="number" id="retry-max-attempts" value="${this.config.maxAttempts}" 
                                       min="1" max="10" class="form-control" onchange="retrySection.updateConfig()">
                            </div>
                            <div class="form-group">
                                <label>Délai initial (ms)</label>
                                <input type="number" id="retry-delay" value="${this.config.delayMs}" 
                                       min="1000" step="1000" class="form-control" onchange="retrySection.updateConfig()">
                            </div>
                            <div class="form-group">
                                <label>Délai maximum (ms)</label>
                                <input type="number" id="retry-max-delay" value="${this.config.maxDelayMs}" 
                                       min="5000" step="5000" class="form-control" onchange="retrySection.updateConfig()">
                            </div>
                        </div>
                        <div class="form-row">
                            <div class="form-group">
                                <label class="toggle-label">
                                    <input type="checkbox" id="retry-exponential" 
                                           ${this.config.exponentialBackoff ? 'checked' : ''} 
                                           onchange="retrySection.updateConfig()">
                                    <span>Backoff exponentiel</span>
                                </label>
                            </div>
                            <div class="form-group">
                                <label>Multiplicateur backoff</label>
                                <input type="number" id="retry-multiplier" value="${this.config.backoffMultiplier}" 
                                       min="1" max="5" step="0.5" class="form-control" 
                                       ${!this.config.exponentialBackoff ? 'disabled' : ''}
                                       onchange="retrySection.updateConfig()">
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Erreurs à retrier -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">🎯 Erreurs à Retrier</div>
                    </div>
                    <div class="card-body">
                        <div class="error-types-grid">
                            ${this.renderErrorTypes()}
                        </div>
                    </div>
                </div>

                <!-- Queue actuelle -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 File de Retry</div>
                        <div class="header-actions">
                            <button class="btn btn-sm btn-secondary" onclick="retrySection.refresh()">🔄</button>
                            <button class="btn btn-sm btn-danger" onclick="retrySection.clearQueue()">🗑️ Vider</button>
                        </div>
                    </div>
                    <div class="card-body">
                        ${this.renderRetryQueue()}
                    </div>
                </div>
            </div>
        `;

        this.container.innerHTML = html;
    }

    renderErrorTypes() {
        const allTypes = ['timeout', 'network', 'captcha', '503', '429', '500', 'payment', 'oos'];
        const labels = {
            'timeout': '⏱️ Timeout',
            'network': '🌐 Réseau',
            'captcha': '🤖 Captcha',
            '503': '503 Service',
            '429': '429 Rate Limit',
            '500': '500 Serveur',
            'payment': '💳 Paiement',
            'oos': '📦 Stock'
        };

        return allTypes.map(type => `
            <label class="error-type-toggle ${this.config.retryOnErrors.includes(type) ? 'active' : ''}">
                <input type="checkbox" 
                       ${this.config.retryOnErrors.includes(type) ? 'checked' : ''} 
                       onchange="retrySection.toggleErrorType('${type}')">
                <span>${labels[type] || type}</span>
            </label>
        `).join('');
    }

    renderRetryQueue() {
        if (this.retryQueue.length === 0) {
            return `
                <div class="empty-state small">
                    <span class="empty-icon">✅</span>
                    <p>Aucun retry en attente</p>
                </div>
            `;
        }

        return `
            <div class="retry-list">
                ${this.retryQueue.map(item => `
                    <div class="retry-item">
                        <div class="retry-info">
                            <span class="retry-profile">${item.profile}</span>
                            <span class="retry-site">${item.site}</span>
                        </div>
                        <div class="retry-meta">
                            <span class="retry-attempt">Tentative ${item.attempt}/${this.config.maxAttempts}</span>
                            <span class="retry-error badge badge-danger">${item.error}</span>
                        </div>
                        <div class="retry-countdown">
                            <span class="countdown-timer">${this.formatDelay(item.nextRetry)}</span>
                        </div>
                        <button class="btn btn-sm btn-primary" onclick="retrySection.retryNow('${item.id}')">⚡ Now</button>
                        <button class="btn btn-sm btn-danger" onclick="retrySection.cancelRetry('${item.id}')">✕</button>
                    </div>
                `).join('')}
            </div>
        `;
    }

    formatDelay(timestamp) {
        const diff = timestamp - Date.now();
        if (diff <= 0) return 'Imminent';
        const secs = Math.ceil(diff / 1000);
        if (secs < 60) return `${secs}s`;
        return `${Math.floor(secs / 60)}m ${secs % 60}s`;
    }

    toggleEnabled() {
        this.config.enabled = !this.config.enabled;
        this.saveConfig();
        this.render();
    }

    toggleErrorType(type) {
        const idx = this.config.retryOnErrors.indexOf(type);
        if (idx >= 0) {
            this.config.retryOnErrors.splice(idx, 1);
        } else {
            this.config.retryOnErrors.push(type);
        }
        this.saveConfig();
        this.render();
    }

    updateConfig() {
        this.config.maxAttempts = parseInt(document.getElementById('retry-max-attempts')?.value || '3');
        this.config.delayMs = parseInt(document.getElementById('retry-delay')?.value || '5000');
        this.config.maxDelayMs = parseInt(document.getElementById('retry-max-delay')?.value || '60000');
        this.config.exponentialBackoff = document.getElementById('retry-exponential')?.checked || false;
        this.config.backoffMultiplier = parseFloat(document.getElementById('retry-multiplier')?.value || '2');
        this.saveConfig();
    }

    async saveConfig() {
        try {
            await this.apiPost('/api/retry/config', this.config);
            this.showToast('Configuration sauvegardée', 'success');
        } catch (error) {
            this.showToast('Erreur sauvegarde: ' + error.message, 'error');
        }
    }

    async retryNow(id) {
        try {
            await this.apiPost(`/api/retry/${id}/now`);
            await this.refresh();
            this.showToast('Retry lancé', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async cancelRetry(id) {
        try {
            await this.apiDelete(`/api/retry/${id}`);
            await this.refresh();
            this.showToast('Retry annulé', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async clearQueue() {
        if (!confirm('Vider toute la file de retry ?')) return;
        try {
            await this.apiDelete('/api/retry/queue');
            await this.refresh();
            this.showToast('File vidée', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async refresh() {
        await this.loadData();
        this.render();
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('retry', RetrySection);
}
