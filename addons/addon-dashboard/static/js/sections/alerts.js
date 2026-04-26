/**
 * Alerts Section - Alertes et notifications
 * Gestion des alertes système et notifications
 */

class AlertsSection extends SectionBase {
    constructor(container) {
        super(container, 'alerts', {
            autoRefresh: true,
            refreshInterval: 10000
        });
        
        this.alerts = [];
        this.rules = [];
    }

    async loadData() {
        try {
            // Charger les alertes actives
            const [statusRes, metricsRes] = await Promise.all([
                this.apiGet('/api/status'),
                this.apiGet('/api/performance/metrics')
            ]);
            
            this.generateAlerts(statusRes, metricsRes);
        } catch (error) {
            console.warn('Impossible de charger les alertes:', error);
            this.alerts = [];
        }
    }

    generateAlerts(status, metrics) {
        this.alerts = [];
        const now = Date.now();
        
        // Alertes basées sur le système
        if (status?.cpu_percent > 90) {
            this.alerts.push({
                id: `cpu-${now}`,
                type: 'critical',
                icon: '🚨',
                title: 'CPU élevé',
                message: `Utilisation CPU à ${status.cpu_percent.toFixed(1)}%`,
                timestamp: new Date().toISOString(),
                acknowledged: false
            });
        }
        
        if (status?.memory_percent > 85) {
            this.alerts.push({
                id: `mem-${now}`,
                type: 'warning',
                icon: '⚠️',
                title: 'Mémoire élevée',
                message: `Utilisation mémoire à ${status.memory_percent.toFixed(1)}%`,
                timestamp: new Date().toISOString(),
                acknowledged: false
            });
        }
        
        // Alertes basées sur les métriques
        const runs = metrics?.runs || [];
        const recentFailures = runs.filter(r => r.status === 'failed' && Date.now() - new Date(r.timestamp).getTime() < 3600000);
        
        if (recentFailures.length > 5) {
            this.alerts.push({
                id: `failures-${now}`,
                type: 'warning',
                icon: '⚠️',
                title: 'Échecs multiples',
                message: `${recentFailures.length} échecs dans la dernière heure`,
                timestamp: new Date().toISOString(),
                acknowledged: false
            });
        }
        
        // Alertes info
        if (this.alerts.length === 0) {
            this.alerts.push({
                id: `ok-${now}`,
                type: 'info',
                icon: '✅',
                title: 'Système OK',
                message: 'Tout fonctionne normalement',
                timestamp: new Date().toISOString(),
                acknowledged: false
            });
        }
    }

    renderContent() {
        return `
            <div class="alerts-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🔔 Alertes et notifications</h3>
                        <div class="header-actions">
                            <span class="alert-count">${this.getActiveAlertsCount()} active(s)</span>
                            <button class="btn-secondary" id="refresh-alerts">
                                <i class="icon-refresh"></i> Rafraîchir
                            </button>
                            <button class="btn-primary" id="clear-all-alerts">
                                Tout effacer
                            </button>
                        </div>
                    </div>

                    <!-- Statistiques des alertes -->
                    <div class="alerts-stats">
                        <div class="stat-item critical">
                            <div class="stat-icon">🚨</div>
                            <div class="stat-content">
                                <div class="stat-label">Critiques</div>
                                <div class="stat-value">${this.getAlertsByType('critical').length}</div>
                            </div>
                        </div>
                        <div class="stat-item warning">
                            <div class="stat-icon">⚠️</div>
                            <div class="stat-content">
                                <div class="stat-label">Avertissements</div>
                                <div class="stat-value">${this.getAlertsByType('warning').length}</div>
                            </div>
                        </div>
                        <div class="stat-item info">
                            <div class="stat-icon">ℹ️</div>
                            <div class="stat-content">
                                <div class="stat-label">Informations</div>
                                <div class="stat-value">${this.getAlertsByType('info').length}</div>
                            </div>
                        </div>
                    </div>

                    <!-- Liste des alertes -->
                    <div class="alerts-list" id="alerts-list">
                        ${this.renderAlertsList()}
                    </div>

                    <!-- Configuration des règles d'alerte -->
                    <div class="alerts-rules">
                        <h4>⚙️ Règles d'alerte</h4>
                        <div class="rules-list">
                            ${this.renderRules()}
                        </div>
                        <button class="btn-secondary" id="add-rule">
                            ➕ Ajouter une règle
                        </button>
                    </div>
                </div>
            </div>
        `;
    }

    renderAlertsList() {
        if (this.alerts.length === 0) {
            return '<p class="text-muted">Aucune alerte</p>';
        }
        
        return this.alerts.map(alert => `
            <div class="alert-item alert-${alert.type} ${alert.acknowledged ? 'acknowledged' : ''}" data-alert-id="${alert.id}">
                <div class="alert-icon">${alert.icon}</div>
                <div class="alert-content">
                    <div class="alert-header">
                        <span class="alert-title">${alert.title}</span>
                        <span class="alert-time">${this.formatTime(alert.timestamp)}</span>
                    </div>
                    <div class="alert-message">${alert.message}</div>
                </div>
                <div class="alert-actions">
                    ${!alert.acknowledged ? `
                        <button class="btn-icon ack-alert" data-alert-id="${alert.id}" title="Marquer comme lu">
                            ✓
                        </button>
                    ` : ''}
                    <button class="btn-icon dismiss-alert" data-alert-id="${alert.id}" title="Supprimer">
                        ✕
                    </button>
                </div>
            </div>
        `).join('');
    }

    renderRules() {
        const defaultRules = [
            { name: 'CPU > 90%', condition: 'cpu > 90', severity: 'critical', enabled: true },
            { name: 'Mémoire > 85%', condition: 'memory > 85', severity: 'warning', enabled: true },
            { name: 'Échecs > 5/h', condition: 'failures > 5', severity: 'warning', enabled: true },
            { name: 'Temps réponse > 30s', condition: 'response_time > 30', severity: 'warning', enabled: false }
        ];
        
        return defaultRules.map((rule, index) => `
            <div class="rule-item">
                <label class="rule-toggle">
                    <input type="checkbox" ${rule.enabled ? 'checked' : ''} data-rule-index="${index}">
                    <span class="rule-name">${rule.name}</span>
                </label>
                <span class="rule-severity ${rule.severity}">${rule.severity}</span>
            </div>
        `).join('');
    }

    getActiveAlertsCount() {
        return this.alerts.filter(a => !a.acknowledged).length;
    }

    getAlertsByType(type) {
        return this.alerts.filter(a => a.type === type);
    }

    formatTime(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diff = now - date;
        
        if (diff < 60000) return 'À l\'instant';
        if (diff < 3600000) return `il y a ${Math.floor(diff / 60000)} min`;
        if (diff < 86400000) return `il y a ${Math.floor(diff / 3600000)} h`;
        return date.toLocaleString();
    }

    setupEventListeners() {
        const refreshBtn = document.getElementById('refresh-alerts');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => {
                this.refresh();
            });
        }
        
        const clearBtn = document.getElementById('clear-all-alerts');
        if (clearBtn) {
            clearBtn.addEventListener('click', () => {
                this.clearAllAlerts();
            });
        }
        
        const addRuleBtn = document.getElementById('add-rule');
        if (addRuleBtn) {
            addRuleBtn.addEventListener('click', () => {
                this.showToast('Fonctionnalité de règles personnalisées à venir', 'info');
            });
        }
        
        // Event delegation pour ack et dismiss
        this.container.addEventListener('click', (e) => {
            if (e.target.classList.contains('ack-alert')) {
                const alertId = e.target.dataset.alertId;
                this.acknowledgeAlert(alertId);
            } else if (e.target.classList.contains('dismiss-alert')) {
                const alertId = e.target.dataset.alertId;
                this.dismissAlert(alertId);
            }
        });
    }

    acknowledgeAlert(alertId) {
        const alert = this.alerts.find(a => a.id === alertId);
        if (alert) {
            alert.acknowledged = true;
            this.updateAlertsUI();
        }
    }

    dismissAlert(alertId) {
        this.alerts = this.alerts.filter(a => a.id !== alertId);
        this.updateAlertsUI();
    }

    clearAllAlerts() {
        this.alerts = [];
        this.updateAlertsUI();
        this.showToast('Toutes les alertes ont été effacées', 'success');
    }

    updateAlertsUI() {
        const list = document.getElementById('alerts-list');
        if (list) list.innerHTML = this.renderAlertsList();
    }

    async onRefresh() {
        await this.loadData();
        this.updateAlertsUI();
    }
}

SectionBase.register('alerts', AlertsSection);
window.AlertsSection = AlertsSection;
