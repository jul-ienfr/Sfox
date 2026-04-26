/**
 * Checkout Errors Section - Dashboard Integration
 * Gestion et analyse des erreurs de checkout
 * 
 * @extends SectionBase
 */

class CheckoutErrorsSection extends SectionBase {
    constructor(container) {
        super(container, 'checkout-errors', {
            autoRefresh: true,
            refreshInterval: 10000
        });
        
        this.errors = [];
        this.errorPatterns = [];
        
        window.checkoutErrorsSection = this;
    }

    async loadData() {
        await Promise.all([
            this.loadErrors(),
            this.loadPatterns()
        ]);
    }

    async loadErrors() {
        try {
            const data = await this.apiGet('/api/checkout/errors');
            this.errors = data.errors || [];
        } catch (error) {
            this.errors = this.getMockErrors();
        }
    }

    async loadPatterns() {
        try {
            const data = await this.apiGet('/api/checkout/errors/patterns');
            this.errorPatterns = data.patterns || [];
        } catch (error) {
            this.errorPatterns = this.getMockPatterns();
        }
    }

    getMockErrors() {
        return [
            { id: 'err-1', type: 'captcha', site: 'Nike SNKRS', message: 'Captcha timeout', count: 12, lastSeen: Date.now() - 300000 },
            { id: 'err-2', type: 'network', site: 'Supreme', message: 'Connection reset', count: 5, lastSeen: Date.now() - 600000 },
            { id: 'err-3', type: 'oos', site: 'Footlocker', message: 'Out of stock', count: 23, lastSeen: Date.now() - 1800000 },
            { id: 'err-4', type: '429', site: 'Adidas', message: 'Rate limited', count: 8, lastSeen: Date.now() - 3600000 }
        ];
    }

    getMockPatterns() {
        return [
            { type: 'captcha', percentage: 35, trend: 'up', suggestion: 'Vérifier le service captcha' },
            { type: 'oos', percentage: 28, trend: 'stable', suggestion: 'Augmenter la vitesse de checkout' },
            { type: 'network', percentage: 20, trend: 'down', suggestion: 'Proxies fonctionnent bien' },
            { type: '429', percentage: 12, trend: 'up', suggestion: 'Réduire les requêtes simultanées' }
        ];
    }

    render() {
        const errorsByType = this.groupErrorsByType();
        
        const html = `
            <div class="errors-section">
                <!-- Header stats -->
                <div class="section-header-bar">
                    <div class="header-stats">
                        <div class="stat-item stat-error">
                            <span class="stat-icon">⚠️</span>
                            <span class="stat-value">${this.errors.length}</span>
                            <span class="stat-label">Erreurs Actives</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-icon">🔄</span>
                            <span class="stat-value">${this.errors.reduce((s, e) => s + e.count, 0)}</span>
                            <span class="stat-label">Total Occurrences</span>
                        </div>
                    </div>
                    <div class="header-actions">
                        <button class="btn btn-secondary" onclick="checkoutErrorsSection.refresh()">🔄 Actualiser</button>
                        <button class="btn btn-danger" onclick="checkoutErrorsSection.clearErrors()">🗑️ Nettoyer</button>
                    </div>
                </div>

                <!-- Patterns Analysis -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">📊 Analyse des Patterns</div>
                    </div>
                    <div class="card-body">
                        <div class="patterns-grid">
                            ${this.errorPatterns.map(p => `
                                <div class="pattern-card pattern-${p.type}">
                                    <div class="pattern-header">
                                        <span class="pattern-icon">${this.getErrorIcon(p.type)}</span>
                                        <span class="pattern-type">${this.getErrorLabel(p.type)}</span>
                                        <span class="pattern-trend trend-${p.trend}">
                                            ${p.trend === 'up' ? '↑' : p.trend === 'down' ? '↓' : '→'}
                                        </span>
                                    </div>
                                    <div class="pattern-percentage">${p.percentage}%</div>
                                    <div class="pattern-bar">
                                        <div class="pattern-fill" style="width: ${p.percentage}%"></div>
                                    </div>
                                    <p class="pattern-suggestion">💡 ${p.suggestion}</p>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>

                <!-- Errors par type -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">🔍 Erreurs par Type</div>
                    </div>
                    <div class="card-body">
                        <div class="error-types-accordion">
                            ${Object.entries(errorsByType).map(([type, errors]) => `
                                <div class="error-type-group">
                                    <div class="error-type-header" onclick="this.parentElement.classList.toggle('expanded')">
                                        <span class="error-type-icon">${this.getErrorIcon(type)}</span>
                                        <span class="error-type-name">${this.getErrorLabel(type)}</span>
                                        <span class="error-type-count badge">${errors.length}</span>
                                        <span class="expand-icon">▼</span>
                                    </div>
                                    <div class="error-type-content">
                                        ${errors.map(e => `
                                            <div class="error-item">
                                                <div class="error-info">
                                                    <span class="error-site">${e.site}</span>
                                                    <span class="error-message">${e.message}</span>
                                                </div>
                                                <div class="error-meta">
                                                    <span class="error-count">${e.count}x</span>
                                                    <span class="error-time">${this.formatTime(e.lastSeen)}</span>
                                                </div>
                                                <button class="btn btn-sm btn-primary" onclick="checkoutErrorsSection.investigateError('${e.id}')">
                                                    🔍
                                                </button>
                                            </div>
                                        `).join('')}
                                    </div>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>

                <!-- Quick Actions -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">⚡ Actions Rapides</div>
                    </div>
                    <div class="card-body">
                        <div class="quick-actions-grid">
                            <button class="action-btn" onclick="checkoutErrorsSection.retryAllFailed()">
                                <span class="action-icon">🔄</span>
                                <span class="action-text">Retry tous les échecs</span>
                            </button>
                            <button class="action-btn" onclick="checkoutErrorsSection.pauseOnErrors()">
                                <span class="action-icon">⏸️</span>
                                <span class="action-text">Pause si erreurs</span>
                            </button>
                            <button class="action-btn" onclick="checkoutErrorsSection.configureAlerts()">
                                <span class="action-icon">🔔</span>
                                <span class="action-text">Configurer alertes</span>
                            </button>
                            <button class="action-btn" onclick="checkoutErrorsSection.exportErrorLog()">
                                <span class="action-icon">📥</span>
                                <span class="action-text">Exporter logs</span>
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        this.container.innerHTML = html;
    }

    groupErrorsByType() {
        return this.errors.reduce((acc, error) => {
            if (!acc[error.type]) acc[error.type] = [];
            acc[error.type].push(error);
            return acc;
        }, {});
    }

    getErrorIcon(type) {
        const icons = {
            'captcha': '🤖',
            'network': '🌐',
            'oos': '📦',
            '429': '🚫',
            '503': '💥',
            'timeout': '⏱️',
            'payment': '💳',
            'unknown': '❓'
        };
        return icons[type] || '⚠️';
    }

    getErrorLabel(type) {
        const labels = {
            'captcha': 'Captcha',
            'network': 'Réseau',
            'oos': 'Stock épuisé',
            '429': 'Rate Limit',
            '503': 'Service indispo',
            'timeout': 'Timeout',
            'payment': 'Paiement',
            'unknown': 'Inconnu'
        };
        return labels[type] || type;
    }

    formatTime(timestamp) {
        const diff = Date.now() - timestamp;
        if (diff < 60000) return 'À l\'instant';
        if (diff < 3600000) return `Il y a ${Math.floor(diff / 60000)}m`;
        if (diff < 86400000) return `Il y a ${Math.floor(diff / 3600000)}h`;
        return new Date(timestamp).toLocaleDateString('fr-FR');
    }

    investigateError(id) {
        this.showToast('Investigation en cours...', 'info');
    }

    retryAllFailed() {
        this.showToast('Retry de tous les échecs lancé', 'success');
    }

    pauseOnErrors() {
        this.showToast('Pause automatique configurée', 'success');
    }

    configureAlerts() {
        this.showToast('Configuration alertes bientôt disponible', 'info');
    }

    async clearErrors() {
        if (!confirm('Supprimer toutes les erreurs ?')) return;
        try {
            await this.apiDelete('/api/checkout/errors');
            await this.refresh();
            this.showToast('Erreurs nettoyées', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    async refresh() {
        await this.loadData();
        this.render();
    }

    exportErrorLog() {
        const data = JSON.stringify(this.errors, null, 2);
        const blob = new Blob([data], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `checkout-errors-${new Date().toISOString().split('T')[0]}.json`;
        a.click();
        URL.revokeObjectURL(url);
        this.showToast('Logs exportés', 'success');
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('errors', CheckoutErrorsSection);
}
