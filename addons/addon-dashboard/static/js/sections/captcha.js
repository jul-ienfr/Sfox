/**
 * Section CAPTCHA - Addon CAPTCHA Stats
 * Statistiques de résolution de CAPTCHA avec données dynamiques
 * 
 * Hérite de SectionBase pour les fonctionnalités communes
 */

class CaptchaSection extends SectionBase {
    constructor(container) {
        super(container, 'captcha', {
            autoRefresh: false
        });
        this.stats = null;
        this.config = null;
        window.captchaSection = this;
    }

    /**
     * Initialisation de la section
     */
    async init() {
        await this.render();
    }

    /**
     * Rendu principal
     */
    async render() {
        if (!this.container) return;

        // Afficher loading
        this.showLoading('Chargement des statistiques CAPTCHA...');

        // Charger les données
        await this.loadData();

        // Rendre avec les vraies données
        this.renderContent();
    }

    /**
     * Charge les données depuis l'API
     */
    async loadData() {
        await Promise.all([
            this.loadStats(),
            this.loadConfig()
        ]);
    }

    async loadStats() {
        try {
            this.stats = await this.apiGet('/api/captcha/stats');
        } catch (error) {
            console.warn('[CaptchaSection] Erreur chargement stats:', error);
            this.stats = this.getDefaultStats();
        }
    }

    async loadConfig() {
        try {
            this.config = await this.apiGet('/api/captcha/config');
        } catch (error) {
            console.warn('[CaptchaSection] Erreur chargement config:', error);
            this.config = {};
        }
    }

    getDefaultStats() {
        return {
            total_solved: 0,
            total_failed: 0,
            success_rate: 0,
            avg_solve_time: 0,
            by_type: {},
            recent_history: [],
            cost_estimate: 0
        };
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    renderContent() {
        const stats = this.stats || this.getDefaultStats();
        const totalAttempts = stats.total_solved + stats.total_failed;
        const successRate = totalAttempts > 0 ? ((stats.total_solved / totalAttempts) * 100).toFixed(1) : 0;
        const rateClass = successRate >= 90 ? 'good' : successRate >= 70 ? 'medium' : 'bad';

        this.container.innerHTML = `
            <!-- Stats Overview -->
            <div class="card">
                <div class="card-header">
                    <div class="card-title">🤖 ${this.t('captcha.stats') || 'Statistiques CAPTCHA'}</div>
                    <button class="btn btn-small btn-secondary" onclick="window.captchaSection.refresh()">
                        🔄 ${this.t('action.refresh') || 'Actualiser'}
                    </button>
                </div>
                <div class="card-body">
                    <div class="captcha-stats-grid">
                        <div class="captcha-stat-card">
                            <div class="captcha-stat-value" style="color: #10b981;">${stats.total_solved}</div>
                            <div class="captcha-stat-label">${this.t('captcha.solved') || 'Résolus'}</div>
                        </div>
                        <div class="captcha-stat-card">
                            <div class="captcha-stat-value" style="color: #ef4444;">${stats.total_failed}</div>
                            <div class="captcha-stat-label">${this.t('captcha.failed') || 'Échecs'}</div>
                        </div>
                        <div class="captcha-stat-card">
                            <div class="captcha-success-rate">
                                <span class="rate ${rateClass}">${successRate}%</span>
                            </div>
                            <div class="captcha-stat-label">${this.t('captcha.success_rate') || 'Taux de succès'}</div>
                        </div>
                        <div class="captcha-stat-card">
                            <div class="captcha-stat-value">${stats.avg_solve_time?.toFixed(1) || '0'}s</div>
                            <div class="captcha-stat-label">${this.t('captcha.avg_time') || 'Temps moyen'}</div>
                        </div>
                        <div class="captcha-stat-card">
                            <div class="captcha-stat-value" style="color: #f59e0b;">$${stats.cost_estimate?.toFixed(2) || '0.00'}</div>
                            <div class="captcha-stat-label">${this.t('captcha.cost') || 'Coût estimé'}</div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Chart: Resolution by type -->
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📊 ${this.t('captcha.by_type') || 'Par type de CAPTCHA'}</div>
                </div>
                <div class="card-body">
                    <canvas id="captcha-type-chart" height="200"></canvas>
                    ${this.renderTypeTable(stats.by_type)}
                </div>
            </div>

            <!-- Recent History -->
            <div class="card">
                <div class="card-header">
                    <div class="card-title">📜 ${this.t('captcha.history') || 'Historique récent'}</div>
                </div>
                <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                    ${this.renderHistory(stats.recent_history)}
                </div>
            </div>

            <!-- Configuration -->
            <div class="card">
                <div class="card-header">
                    <div class="card-title">⚙️ ${this.t('captcha.config') || 'Configuration'}</div>
                </div>
                <div class="card-body">
                    <div class="form-group">
                        <label>${this.t('captcha.provider') || 'Service de résolution'}</label>
                        <select id="captcha-service" class="form-control" onchange="window.captchaSection.updateConfig()">
                            <option value="2captcha" ${this.config?.provider === '2captcha' ? 'selected' : ''}>2Captcha</option>
                            <option value="anticaptcha" ${this.config?.provider === 'anticaptcha' ? 'selected' : ''}>Anti-Captcha</option>
                            <option value="capmonster" ${this.config?.provider === 'capmonster' ? 'selected' : ''}>CapMonster Cloud</option>
                            <option value="manual" ${this.config?.provider === 'manual' ? 'selected' : ''}>Manuel (intervention utilisateur)</option>
                        </select>
                    </div>

                    <div class="form-group">
                        <label>${this.t('captcha.api_key') || 'Clé API'}</label>
                        <div style="display: flex; gap: 8px;">
                            <input type="password" id="captcha-api-key" class="form-control" 
                                   value="${this.config?.api_key ? '••••••••' : ''}"
                                   placeholder="${this.t('captcha.enter_api_key') || 'Entrez votre clé API'}">
                            <button class="btn btn-secondary" onclick="window.captchaSection.testApiKey()">
                                🧪 ${this.t('action.test') || 'Tester'}
                            </button>
                        </div>
                    </div>

                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="captcha-auto-retry" ${this.config?.auto_retry ? 'checked' : ''}>
                            ${this.t('captcha.auto_retry') || 'Réessayer automatiquement en cas d\'échec'}
                        </label>
                    </div>

                    <div class="form-group">
                        <label>${this.t('captcha.max_attempts') || 'Tentatives max'}</label>
                        <input type="number" id="captcha-max-attempts" class="form-control" 
                               value="${this.config?.max_attempts || 3}" min="1" max="10" style="width: 100px;">
                    </div>

                    <button class="btn btn-primary" onclick="window.captchaSection.saveConfig()">
                        💾 ${this.t('action.save') || 'Sauvegarder'}
                    </button>
                </div>
            </div>
        `;

        // Initialiser le graphique
        this.initChart(stats.by_type);
    }

    renderTypeTable(byType) {
        if (!byType || Object.keys(byType).length === 0) {
            return `<p class="text-muted" style="text-align: center; margin-top: 1rem;">
                ${this.t('captcha.no_data') || 'Aucune donnée disponible'}
            </p>`;
        }

        return `
            <table style="width: 100%; margin-top: 1rem;">
                <thead>
                    <tr>
                        <th>Type</th>
                        <th>Tentatives</th>
                        <th>Succès</th>
                        <th>Taux</th>
                        <th>Temps moy.</th>
                    </tr>
                </thead>
                <tbody>
                    ${Object.entries(byType).map(([type, data]) => {
                        const rate = data.attempts > 0 ? ((data.success / data.attempts) * 100).toFixed(1) : 0;
                        const badgeClass = rate >= 90 ? 'badge-success' : rate >= 70 ? 'badge-warning' : 'badge-danger';
                        return `
                            <tr>
                                <td>${this.formatTypeName(type)}</td>
                                <td>${data.attempts || 0}</td>
                                <td>${data.success || 0}</td>
                                <td><span class="badge ${badgeClass}">${rate}%</span></td>
                                <td>${(data.avg_time || 0).toFixed(1)}s</td>
                            </tr>
                        `;
                    }).join('')}
                </tbody>
            </table>
        `;
    }

    formatTypeName(type) {
        const names = {
            'recaptcha_v2': 'reCAPTCHA v2',
            'recaptcha_v3': 'reCAPTCHA v3',
            'hcaptcha': 'hCaptcha',
            'image': 'Image Recognition',
            'turnstile': 'Cloudflare Turnstile',
            'funcaptcha': 'FunCaptcha'
        };
        return names[type] || type;
    }

    renderHistory(history) {
        if (!history || history.length === 0) {
            return `<p class="text-muted" style="text-align: center;">
                ${this.t('captcha.no_history') || 'Aucun historique disponible'}
            </p>`;
        }

        return `
            <div style="display: flex; flex-direction: column; gap: 8px;">
                ${history.slice(0, 20).map(item => `
                    <div style="display: flex; align-items: center; gap: 12px; padding: 8px; background: var(--bg-secondary); border-radius: 6px;">
                        <span style="font-size: 1.2rem;">${item.success ? '✅' : '❌'}</span>
                        <div style="flex: 1;">
                            <div style="font-weight: 500;">${this.formatTypeName(item.type)}</div>
                            <div style="font-size: 0.85rem; color: var(--text-secondary);">
                                ${item.site || 'Unknown site'} • ${item.solve_time?.toFixed(1) || '?'}s
                            </div>
                        </div>
                        <div style="font-size: 0.75rem; color: var(--text-tertiary);">
                            ${this.timeAgo(item.timestamp)}
                        </div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    initChart(byType) {
        const canvas = this.$('#captcha-type-chart');
        if (!canvas || !byType || Object.keys(byType).length === 0) return;

        // Vérifier si Chart.js est disponible
        if (typeof Chart === 'undefined') {
            console.warn('[CaptchaSection] Chart.js non disponible');
            return;
        }

        const labels = Object.keys(byType).map(t => this.formatTypeName(t));
        const successData = Object.values(byType).map(d => d.success || 0);
        const failedData = Object.values(byType).map(d => (d.attempts || 0) - (d.success || 0));

        new Chart(canvas, {
            type: 'bar',
            data: {
                labels,
                datasets: [
                    {
                        label: 'Succès',
                        data: successData,
                        backgroundColor: '#10b981',
                    },
                    {
                        label: 'Échecs',
                        data: failedData,
                        backgroundColor: '#ef4444',
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                    }
                },
                scales: {
                    x: { stacked: true },
                    y: { stacked: true, beginAtZero: true }
                }
            }
        });
    }

    /**
     * Rafraîchit la section (utilise la méthode de base + re-render)
     */
    async refresh() {
        await this.render();
    }

    async testApiKey() {
        const apiKey = this.$('#captcha-api-key')?.value;
        const provider = this.$('#captcha-service')?.value;

        if (!apiKey || apiKey === '••••••••') {
            this.showWarning(this.t('captcha.enter_valid_key') || 'Veuillez entrer une clé API valide');
            return;
        }

        try {
            const result = await this.apiPost('/api/captcha/test-key', { provider, api_key: apiKey });
            
            if (result.valid) {
                this.showSuccess(this.t('captcha.key_valid') || 'Clé API valide! Balance: $' + (result.balance || 0));
            } else {
                this.showToastError(result.error || this.t('captcha.key_invalid') || 'Clé API invalide');
            }
        } catch (error) {
            this.showToastError(this.t('captcha.test_error') || 'Erreur lors du test');
        }
    }

    async saveConfig() {
        const config = {
            provider: this.$('#captcha-service')?.value,
            api_key: this.$('#captcha-api-key')?.value,
            auto_retry: this.$('#captcha-auto-retry')?.checked,
            max_attempts: parseInt(this.$('#captcha-max-attempts')?.value) || 3
        };

        // Ne pas envoyer la clé si c'est juste des points
        if (config.api_key === '••••••••') {
            delete config.api_key;
        }

        try {
            const result = await this.apiPost('/api/captcha/config', config);
            
            if (result.success) {
                this.showSuccess(this.t('captcha.config_saved') || 'Configuration sauvegardée');
                this.config = { ...this.config, ...config };
            } else {
                this.showToastError(result.error || 'Erreur');
            }
        } catch (error) {
            this.showToastError(this.t('captcha.save_error') || 'Erreur lors de la sauvegarde');
        }
    }
}

// Export pour utilisation globale
if (typeof module !== 'undefined' && module.exports) {
    module.exports = CaptchaSection;
}

// Export global et instance
window.CaptchaSection = CaptchaSection;
window.captchaSection = null;

// Initialiser quand le DOM est prêt
document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('#captcha-section');
    if (container) {
        window.captchaSection = new CaptchaSection(container);
    }
});