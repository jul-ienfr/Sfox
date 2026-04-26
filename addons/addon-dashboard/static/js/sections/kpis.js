/**
 * KPIs Section - Indicateurs clés de performance
 * KPIs personnalisables et suivi d'objectifs
 */

class KpisSection extends SectionBase {
    constructor(container) {
        super(container, 'kpis', {
            autoRefresh: false,
            refreshInterval: 60000
        });
        
        this.kpis = [];
        this.targets = {};
    }

    async loadData() {
        try {
            const [metricsRes, statusRes] = await Promise.all([
                this.apiGet('/api/performance/metrics'),
                this.apiGet('/api/status')
            ]);
            
            this.buildKpis(metricsRes, statusRes);
        } catch (error) {
            console.warn('Impossible de charger les KPIs:', error);
            this.buildDefaultKpis();
        }
    }

    buildKpis(metrics, status) {
        const runs = metrics?.runs || [];
        const totalRuns = runs.length;
        const successRuns = runs.filter(r => r.status === 'success').length;
        const failedRuns = runs.filter(r => r.status === 'failed').length;
        const successRate = totalRuns > 0 ? ((successRuns / totalRuns) * 100) : 0;
        
        const avgTime = runs.length > 0 
            ? runs.reduce((sum, r) => sum + (r.duration || 0), 0) / runs.length 
            : 0;

        this.kpis = [
            {
                id: 'success-rate',
                label: 'Taux de succès',
                value: successRate.toFixed(1),
                unit: '%',
                target: 85,
                icon: '🎯',
                trend: successRate >= 85 ? 'up' : 'down',
                color: successRate >= 85 ? '#27ae60' : (successRate >= 60 ? '#f39c12' : '#e74c3c')
            },
            {
                id: 'total-checkouts',
                label: 'Total Checkouts',
                value: totalRuns,
                unit: '',
                target: 100,
                icon: '🛒',
                trend: 'neutral',
                color: '#3498db'
            },
            {
                id: 'avg-time',
                label: 'Temps moyen',
                value: avgTime.toFixed(1),
                unit: 's',
                target: 30,
                icon: '⏱️',
                trend: avgTime <= 30 ? 'up' : 'down',
                color: avgTime <= 30 ? '#27ae60' : '#e74c3c'
            },
            {
                id: 'failure-rate',
                label: 'Taux d\'échec',
                value: totalRuns > 0 ? ((failedRuns / totalRuns) * 100).toFixed(1) : '0',
                unit: '%',
                target: 15,
                icon: '❌',
                trend: (totalRuns > 0 && (failedRuns / totalRuns * 100) <= 15) ? 'up' : 'down',
                color: (totalRuns > 0 && (failedRuns / totalRuns * 100) <= 15) ? '#27ae60' : '#e74c3c'
            },
            {
                id: 'active-sites',
                label: 'Sites actifs',
                value: status?.active_sites || 0,
                unit: '',
                target: 5,
                icon: '🌐',
                trend: 'neutral',
                color: '#9b59b6'
            },
            {
                id: 'uptime',
                label: 'Disponibilité',
                value: status?.uptime_percent || 99.9,
                unit: '%',
                target: 99.5,
                icon: '🟢',
                trend: 'up',
                color: '#27ae60'
            }
        ];
    }

    buildDefaultKpis() {
        this.kpis = [
            { id: 'success-rate', label: 'Taux de succès', value: '--', unit: '%', target: 85, icon: '🎯', trend: 'neutral', color: '#95a5a6' },
            { id: 'total-checkouts', label: 'Total Checkouts', value: '--', unit: '', target: 100, icon: '🛒', trend: 'neutral', color: '#95a5a6' },
            { id: 'avg-time', label: 'Temps moyen', value: '--', unit: 's', target: 30, icon: '⏱️', trend: 'neutral', color: '#95a5a6' },
            { id: 'failure-rate', label: 'Taux d\'échec', value: '--', unit: '%', target: 15, icon: '❌', trend: 'neutral', color: '#95a5a6' },
            { id: 'active-sites', label: 'Sites actifs', value: '--', unit: '', target: 5, icon: '🌐', trend: 'neutral', color: '#95a5a6' },
            { id: 'uptime', label: 'Disponibilité', value: '--', unit: '%', target: 99.5, icon: '🟢', trend: 'neutral', color: '#95a5a6' }
        ];
    }

    renderContent() {
        return `
            <div class="kpis-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🎯 KPIs personnalisables</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="refresh-kpis">
                                <i class="icon-refresh"></i> Rafraîchir
                            </button>
                        </div>
                    </div>

                    <div class="kpis-grid" id="kpis-grid">
                        ${this.renderKpiCards()}
                    </div>

                    <!-- Objectifs -->
                    <div class="kpis-targets">
                        <h4>📊 Objectifs vs Réalité</h4>
                        <div class="targets-list" id="targets-list">
                            ${this.renderTargets()}
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    renderKpiCards() {
        return this.kpis.map(kpi => `
            <div class="kpi-card" data-kpi="${kpi.id}">
                <div class="kpi-icon">${kpi.icon}</div>
                <div class="kpi-content">
                    <div class="kpi-label">${kpi.label}</div>
                    <div class="kpi-value" style="color: ${kpi.color}">
                        ${kpi.value}${kpi.unit}
                    </div>
                    <div class="kpi-trend ${kpi.trend}">
                        ${kpi.trend === 'up' ? '↑' : kpi.trend === 'down' ? '↓' : '→'}
                        <span>Objectif: ${kpi.target}${kpi.unit}</span>
                    </div>
                </div>
                <div class="kpi-progress">
                    <div class="kpi-progress-bar" style="width: ${this.getProgressPercent(kpi)}%; background: ${kpi.color}"></div>
                </div>
            </div>
        `).join('');
    }

    renderTargets() {
        return this.kpis.map(kpi => {
            const progress = this.getProgressPercent(kpi);
            const status = progress >= 100 ? 'achieved' : (progress >= 70 ? 'progress' : 'behind');
            return `
                <div class="target-row">
                    <span class="target-label">${kpi.icon} ${kpi.label}</span>
                    <div class="target-bar-container">
                        <div class="target-bar" style="width: ${Math.min(100, progress)}%; background: ${kpi.color}"></div>
                    </div>
                    <span class="target-value ${status}">${kpi.value}${kpi.unit} / ${kpi.target}${kpi.unit}</span>
                </div>
            `;
        }).join('');
    }

    getProgressPercent(kpi) {
        const val = parseFloat(kpi.value);
        if (isNaN(val) || !kpi.target) return 0;
        // Pour le taux d'échec, inverser la logique
        if (kpi.id === 'failure-rate') {
            return Math.min(100, ((kpi.target - val) / kpi.target) * 100);
        }
        return Math.min(100, (val / kpi.target) * 100);
    }

    setupEventListeners() {
        const refreshBtn = document.getElementById('refresh-kpis');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => {
                this.refresh();
            });
        }
    }

    async onRefresh() {
        await this.loadData();
        const grid = document.getElementById('kpis-grid');
        if (grid) grid.innerHTML = this.renderKpiCards();
        const targets = document.getElementById('targets-list');
        if (targets) targets.innerHTML = this.renderTargets();
    }
}

SectionBase.register('kpis', KpisSection);
window.KpisSection = KpisSection;
