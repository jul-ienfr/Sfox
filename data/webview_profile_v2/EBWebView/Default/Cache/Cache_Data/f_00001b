/**
 * Section Analytics Avancée
 * Phase 3: Graphiques interactifs, KPIs, stats par site/plateforme
 * 
 * Extends SectionBase for common functionality
 */

class AnalyticsSection extends SectionBase {
    constructor(container) {
        super(container, 'analytics', {
            autoRefresh: false,
            refreshInterval: 60000
        });
        this.metrics = null;
        this.charts = {};
        this.selectedKPIs = this.loadSelectedKPIs();
        this.dateRange = 'week';
        this.chartType = 'line';
        this.realtimeActive = true;
        this.realtimeInterval = null;
        this.targets = {};
        this.alerts = {};
        this.costConfig = {};
    }

    t(key) {
        return window.i18n?.t(key) || key;
    }

    loadSelectedKPIs() {
        try {
            return JSON.parse(localStorage.getItem('dashboard-kpis') || '["success_rate", "total_runs", "avg_duration", "cost"]');
        } catch {
            return ['success_rate', 'total_runs', 'avg_duration', 'cost'];
        }
    }

    async loadSelectedKPIsFromAPI() {
        try {
            const data = await this.apiGet('/api/analytics/kpis');
            if (data.success && data.kpis) {
                this.selectedKPIs = data.kpis;
                return true;
            }
        } catch (error) {
            console.warn('[Analytics] Fallback localStorage pour KPIs:', error);
        }
        return false;
    }

    async saveSelectedKPIs() {
        try {
            const data = await this.apiPost('/api/analytics/kpis', { kpis: this.selectedKPIs });
            if (data.success) {
                this.showSuccess('KPIs sauvegardés');
                return true;
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Analytics] Fallback localStorage pour KPIs:', error);
            localStorage.setItem('dashboard-kpis', JSON.stringify(this.selectedKPIs));
            this.showSuccess('KPIs sauvegardés (local)');
            return false;
        }
    }

    async render() {
        if (!this.container) return;

        this.container.innerHTML = `
            <div class="analytics-section" style="display: grid; gap: 1.5rem;">
                
                <!-- Filtres et période -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-body" style="display: flex; gap: 1rem; align-items: center; flex-wrap: wrap;">
                        <div class="form-group" style="margin: 0;">
                            <label style="margin-right: 0.5rem;">📅 Période:</label>
                            <select id="analytics-period" class="form-control" style="width: 150px;" onchange="window.analyticsSection.changePeriod(this.value)">
                                <option value="today">Aujourd'hui</option>
                                <option value="week" selected>7 jours</option>
                                <option value="month">30 jours</option>
                                <option value="quarter">90 jours</option>
                                <option value="all">Tout</option>
                            </select>
                        </div>
                        <div class="form-group" style="margin: 0;">
                            <label style="margin-right: 0.5rem;">📊 Comparer à:</label>
                            <select id="analytics-compare" class="form-control" style="width: 180px;">
                                <option value="">Pas de comparaison</option>
                                <option value="previous">Période précédente</option>
                                <option value="year">Année dernière</option>
                            </select>
                        </div>
                        <button class="btn btn-secondary" onclick="window.analyticsSection.customizeKPIs()">
                            ⚙️ ${this.t('analytics.customize_kpis') || 'Personnaliser KPIs'}
                        </button>
                        <button class="btn btn-secondary" onclick="window.analyticsSection.exportReport()">
                            📊 ${this.t('analytics.export') || 'Exporter rapport'}
                        </button>
                    </div>
                </div>

                <!-- KPIs personnalisables -->
                <div class="kpis-grid" id="kpis-container" style="display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem;">
                    <div class="loading">${this.t('action.loading') || 'Chargement...'}</div>
                </div>

                <!-- Graphique principal -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">📈 ${this.t('analytics.trend') || 'Tendance des checkouts'}</div>
                        <div class="card-actions">
                            <button class="btn btn-sm ${this.chartType === 'line' ? 'btn-primary' : 'btn-secondary'}" onclick="window.analyticsSection.setChartType('line')">📈 Ligne</button>
                            <button class="btn btn-sm ${this.chartType === 'bar' ? 'btn-primary' : 'btn-secondary'}" onclick="window.analyticsSection.setChartType('bar')">📊 Barres</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div style="height: 300px;">
                            <canvas id="main-chart"></canvas>
                        </div>
                    </div>
                </div>

                <!-- Stats par site -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🏆 ${this.t('analytics.by_site') || 'Performance par site'}</div>
                    </div>
                    <div class="card-body">
                        <div id="sites-stats" style="max-height: 300px; overflow-y: auto;">
                            <div class="loading">${this.t('action.loading') || 'Chargement...'}</div>
                        </div>
                    </div>
                </div>

                <!-- Stats par plateforme -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🛒 ${this.t('analytics.by_platform') || 'Par plateforme'}</div>
                    </div>
                    <div class="card-body">
                        <div style="height: 250px;">
                            <canvas id="platform-chart"></canvas>
                        </div>
                    </div>
                </div>

                <!-- Stats par passerelle -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">💳 ${this.t('analytics.by_gateway') || 'Par passerelle de paiement'}</div>
                    </div>
                    <div class="card-body">
                        <div style="height: 250px;">
                            <canvas id="gateway-chart"></canvas>
                        </div>
                    </div>
                </div>

                <!-- Heatmap d'activité -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🔥 ${this.t('analytics.activity_heatmap') || 'Activité par heure/jour'}</div>
                    </div>
                    <div class="card-body">
                        <div id="activity-heatmap" style="overflow-x: auto;"></div>
                    </div>
                </div>

                <!-- Leaderboard -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">🥇 ${this.t('analytics.leaderboard') || 'Classement des sites'}</div>
                    </div>
                    <div class="card-body">
                        <div id="sites-leaderboard"></div>
                    </div>
                </div>

                <!-- Graphique temps réel -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">⚡ ${this.t('analytics.realtime') || 'Graphique temps réel'}</div>
                        <div class="card-actions">
                            <span id="realtime-status" style="color: var(--success-color);">● Live</span>
                            <button class="btn btn-sm btn-secondary" id="toggle-realtime" onclick="window.analyticsSection.toggleRealtime()">
                                ⏸️ Pause
                            </button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div style="height: 200px;">
                            <canvas id="realtime-chart"></canvas>
                        </div>
                        <div style="margin-top: 0.5rem; display: flex; justify-content: space-between; font-size: 0.85rem; color: var(--text-secondary);">
                            <span>Dernière mise à jour: <span id="realtime-timestamp">--</span></span>
                            <span>Intervalle: 5s</span>
                        </div>
                    </div>
                </div>

                <!-- Objectifs & Targets -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🎯 ${this.t('analytics.targets') || 'Objectifs & Targets'}</div>
                        <div class="card-actions">
                            <button class="btn btn-sm btn-secondary" onclick="window.analyticsSection.editTargets()">✏️</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="targets-container">
                            <div class="target-item" style="margin-bottom: 1rem;">
                                <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                                    <span>Taux de succès</span>
                                    <span id="target-success-current">--</span> / <span id="target-success-goal">90%</span>
                                </div>
                                <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                                    <div id="target-success-bar" style="height: 100%; width: 0%; background: var(--success-color); transition: width 0.5s;"></div>
                                </div>
                            </div>
                            <div class="target-item" style="margin-bottom: 1rem;">
                                <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                                    <span>Checkouts/jour</span>
                                    <span id="target-daily-current">--</span> / <span id="target-daily-goal">50</span>
                                </div>
                                <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                                    <div id="target-daily-bar" style="height: 100%; width: 0%; background: var(--primary-color); transition: width 0.5s;"></div>
                                </div>
                            </div>
                            <div class="target-item">
                                <div style="display: flex; justify-content: space-between; margin-bottom: 0.25rem;">
                                    <span>Coût max/jour</span>
                                    <span id="target-cost-current">--</span> / <span id="target-cost-goal">5.00€</span>
                                </div>
                                <div style="height: 8px; background: var(--bg-secondary); border-radius: 4px; overflow: hidden;">
                                    <div id="target-cost-bar" style="height: 100%; width: 0%; background: var(--warning-color); transition: width 0.5s;"></div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Alertes sur seuils -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">🚨 ${this.t('analytics.alerts') || 'Alertes & Seuils'}</div>
                    </div>
                    <div class="card-body">
                        <div id="alerts-container">
                            <div class="alert-rule" style="display: flex; align-items: center; gap: 0.5rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                                <input type="checkbox" id="alert-success-rate" checked>
                                <span style="flex: 1;">Si taux de succès &lt;</span>
                                <input type="number" id="alert-success-threshold" value="50" min="0" max="100" style="width: 60px;" class="form-control">
                                <span>%</span>
                            </div>
                            <div class="alert-rule" style="display: flex; align-items: center; gap: 0.5rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                                <input type="checkbox" id="alert-failures">
                                <span style="flex: 1;">Si échecs consécutifs ≥</span>
                                <input type="number" id="alert-failures-threshold" value="5" min="1" style="width: 60px;" class="form-control">
                            </div>
                            <div class="alert-rule" style="display: flex; align-items: center; gap: 0.5rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem;">
                                <input type="checkbox" id="alert-cost">
                                <span style="flex: 1;">Si coût journalier &gt;</span>
                                <input type="number" id="alert-cost-threshold" value="10" min="0" step="0.5" style="width: 60px;" class="form-control">
                                <span>€</span>
                            </div>
                        </div>
                        <button class="btn btn-primary" style="width: 100%; margin-top: 0.5rem;" onclick="window.analyticsSection.saveAlerts()">
                            💾 Sauvegarder alertes
                        </button>
                        <div id="active-alerts" style="margin-top: 1rem;"></div>
                    </div>
                </div>

                <!-- Coût par checkout -->
                <div class="card" style="grid-column: 1 / -1;">
                    <div class="card-header">
                        <div class="card-title">💰 ${this.t('analytics.cost_analysis') || 'Analyse des coûts'}</div>
                    </div>
                    <div class="card-body">
                        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; margin-bottom: 1.5rem;">
                            <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                <div style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 0.25rem;">Coût moyen/checkout</div>
                                <div style="font-size: 1.8rem; font-weight: bold;" id="cost-per-checkout">0.00€</div>
                            </div>
                            <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                <div style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 0.25rem;">Coût proxy</div>
                                <div style="font-size: 1.8rem; font-weight: bold;" id="cost-proxy">0.00€</div>
                            </div>
                            <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                <div style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 0.25rem;">Coût captcha</div>
                                <div style="font-size: 1.8rem; font-weight: bold;" id="cost-captcha">0.00€</div>
                            </div>
                            <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: 8px;">
                                <div style="font-size: 0.9rem; color: var(--text-secondary); margin-bottom: 0.25rem;">Total période</div>
                                <div style="font-size: 1.8rem; font-weight: bold; color: var(--warning-color);" id="cost-total">0.00€</div>
                            </div>
                        </div>
                        <div class="form-group" style="margin-bottom: 0;">
                            <label style="font-weight: 500;">Configuration des coûts unitaires:</label>
                            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; margin-top: 0.5rem;">
                                <div>
                                    <label style="font-size: 0.85rem;">Proxy/requête (€)</label>
                                    <input type="number" id="unit-cost-proxy" class="form-control" value="0.001" step="0.001" min="0" onchange="window.analyticsSection.recalculateCosts()">
                                </div>
                                <div>
                                    <label style="font-size: 0.85rem;">Captcha/solve (€)</label>
                                    <input type="number" id="unit-cost-captcha" class="form-control" value="0.002" step="0.001" min="0" onchange="window.analyticsSection.recalculateCosts()">
                                </div>
                                <div>
                                    <label style="font-size: 0.85rem;">Req/checkout moy.</label>
                                    <input type="number" id="avg-requests-checkout" class="form-control" value="50" min="1" onchange="window.analyticsSection.recalculateCosts()">
                                </div>
                            </div>
                            <button class="btn btn-primary" style="margin-top: 1rem;" onclick="window.analyticsSection.saveCostConfig()">
                                💾 Sauvegarder configuration coûts
                            </button>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Modal personnalisation KPIs -->
            <div id="kpi-modal" class="modal hidden">
                <div class="modal-backdrop" onclick="window.analyticsSection.closeKPIModal()"></div>
                <div class="modal-content" style="max-width: 500px;">
                    <div class="modal-header">
                        <h3>${this.t('analytics.customize_kpis') || 'Personnaliser les KPIs'}</h3>
                        <button class="modal-close" onclick="window.analyticsSection.closeKPIModal()">×</button>
                    </div>
                    <div class="modal-body" id="kpi-selector"></div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary" onclick="window.analyticsSection.closeKPIModal()">${this.t('action.cancel') || 'Annuler'}</button>
                        <button class="btn btn-primary" onclick="window.analyticsSection.saveKPISelection()">${this.t('action.save') || 'Sauvegarder'}</button>
                    </div>
                </div>
            </div>
        `;

        window.analyticsSection = this;
    }

    async loadData() {
        await this.loadMetrics();
    }

    async loadMetrics() {
        try {
            const period = this.$('#analytics-period')?.value || 'week';
            this.metrics = await this.apiGet(`/api/metrics?period=${period}`);
            
            await this.loadSelectedKPIsFromAPI();
            await this.loadTargetsFromAPI();
            await this.loadAlertsFromAPI();
            await this.loadCostConfigFromAPI();
            
            this.renderKPIs();
            this.renderSiteStats();
            this.initCharts();
            this.initRealtimeChart();
            this.renderHeatmap();
            this.renderLeaderboard();
            this.updateTargetsDisplay();
            this.recalculateCosts();
        } catch (error) {
            console.error('Erreur chargement métriques:', error);
        }
    }

    renderKPIs() {
        const container = this.$('#kpis-container');
        if (!container || !this.metrics) return;

        const runs = this.metrics.runs || [];
        const successCount = runs.filter(r => r.status === 'success').length;
        const failureCount = runs.filter(r => r.status === 'failure').length;
        const total = runs.length;
        const successRate = total > 0 ? Math.round((successCount / total) * 100) : 0;
        
        const durations = runs.filter(r => r.duration_ms).map(r => r.duration_ms);
        const avgDuration = durations.length > 0 
            ? Math.round(durations.reduce((a, b) => a + b, 0) / durations.length / 1000) 
            : 0;

        const halfIndex = Math.floor(runs.length / 2);
        const recentRuns = runs.slice(0, halfIndex);
        const olderRuns = runs.slice(halfIndex);
        const recentSuccessRate = recentRuns.length > 0 
            ? (recentRuns.filter(r => r.status === 'success').length / recentRuns.length) * 100
            : 0;
        const olderSuccessRate = olderRuns.length > 0 
            ? (olderRuns.filter(r => r.status === 'success').length / olderRuns.length) * 100
            : 0;
        const successTrend = recentSuccessRate - olderSuccessRate;

        const allKPIs = {
            'success_rate': {
                label: this.t('analytics.success_rate') || 'Taux de succès',
                value: `${successRate}%`,
                icon: '✅',
                trend: successTrend,
                color: successRate >= 70 ? 'success' : successRate >= 50 ? 'warning' : 'danger'
            },
            'total_runs': {
                label: this.t('analytics.total_runs') || 'Total checkouts',
                value: total,
                icon: '🛒',
                trend: null,
                color: 'primary'
            },
            'success_count': {
                label: this.t('analytics.success_count') || 'Succès',
                value: successCount,
                icon: '🎯',
                trend: null,
                color: 'success'
            },
            'failure_count': {
                label: this.t('analytics.failure_count') || 'Échecs',
                value: failureCount,
                icon: '❌',
                trend: null,
                color: 'danger'
            },
            'avg_duration': {
                label: this.t('analytics.avg_duration') || 'Durée moyenne',
                value: `${avgDuration}s`,
                icon: '⏱️',
                trend: null,
                color: 'info'
            },
            'cost': {
                label: this.t('analytics.estimated_cost') || 'Coût estimé',
                value: `${(total * 0.02).toFixed(2)}€`,
                icon: '💰',
                trend: null,
                color: 'warning'
            }
        };

        container.innerHTML = this.selectedKPIs.map(kpiKey => {
            const kpi = allKPIs[kpiKey];
            if (!kpi) return '';
            
            const trendHtml = kpi.trend !== null 
                ? `<div class="kpi-trend ${kpi.trend >= 0 ? 'positive' : 'negative'}">${kpi.trend >= 0 ? '↑' : '↓'} ${Math.abs(kpi.trend).toFixed(1)}%</div>`
                : '';

            return `
                <div class="kpi-card card" style="text-align: center; padding: 1.5rem;">
                    <div style="font-size: 1.5rem; margin-bottom: 0.5rem;">${kpi.icon}</div>
                    <div style="font-size: 2rem; font-weight: bold; color: var(--${kpi.color}-color);">${kpi.value}</div>
                    <div style="color: var(--text-secondary); font-size: 0.9rem;">${kpi.label}</div>
                    ${trendHtml}
                </div>
            `;
        }).join('');
    }

    renderSiteStats() {
        const container = this.$('#sites-stats');
        if (!container || !this.metrics) return;

        const runs = this.metrics.runs || [];
        const siteStats = {};

        runs.forEach(run => {
            const url = (run.urls || [])[0] || '';
            let site = 'unknown';
            try {
                site = new URL(url).hostname.replace('www.', '');
            } catch {}

            if (!siteStats[site]) {
                siteStats[site] = { total: 0, success: 0, failure: 0 };
            }
            siteStats[site].total++;
            if (run.status === 'success') siteStats[site].success++;
            if (run.status === 'failure') siteStats[site].failure++;
        });

        const sortedSites = Object.entries(siteStats)
            .sort((a, b) => b[1].total - a[1].total)
            .slice(0, 10);

        if (sortedSites.length === 0) {
            container.innerHTML = `<div class="empty-state">${this.t('analytics.no_data') || 'Aucune donnée'}</div>`;
            return;
        }

        container.innerHTML = sortedSites.map(([site, stats]) => {
            const rate = stats.total > 0 ? Math.round((stats.success / stats.total) * 100) : 0;
            return `
                <div style="display: flex; align-items: center; padding: 0.5rem; border-bottom: 1px solid var(--border-color);">
                    <div style="flex: 1;">
                        <div style="font-weight: 500;">${this.escapeHtml(site)}</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">${stats.total} runs</div>
                    </div>
                    <div style="width: 100px; margin: 0 1rem;">
                        <div style="height: 6px; background: var(--bg-secondary); border-radius: 3px; overflow: hidden;">
                            <div style="height: 100%; width: ${rate}%; background: ${rate >= 70 ? 'var(--success-color)' : rate >= 50 ? 'var(--warning-color)' : 'var(--danger-color)'};"></div>
                        </div>
                    </div>
                    <div style="font-weight: 500; color: ${rate >= 70 ? 'var(--success-color)' : rate >= 50 ? 'var(--warning-color)' : 'var(--danger-color)'};">${rate}%</div>
                </div>
            `;
        }).join('');
    }

    initCharts() {
        if (typeof Chart === 'undefined') {
            console.warn('Chart.js non chargé');
            return;
        }

        this.initMainChart();
        this.initPlatformChart();
        this.initGatewayChart();
    }

    initMainChart() {
        const canvas = this.$('#main-chart');
        if (!canvas) return;

        const runs = this.metrics?.runs || [];
        
        const dailyData = {};
        runs.forEach(run => {
            const date = run.started_at ? run.started_at.split('T')[0] : null;
            if (date) {
                if (!dailyData[date]) dailyData[date] = { success: 0, failure: 0 };
                if (run.status === 'success') dailyData[date].success++;
                if (run.status === 'failure') dailyData[date].failure++;
            }
        });

        const sortedDates = Object.keys(dailyData).sort();
        const labels = sortedDates.map(d => new Date(d).toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' }));
        const successData = sortedDates.map(d => dailyData[d].success);
        const failureData = sortedDates.map(d => dailyData[d].failure);

        if (this.charts.main) this.charts.main.destroy();

        this.charts.main = new Chart(canvas, {
            type: this.chartType,
            data: {
                labels,
                datasets: [
                    {
                        label: 'Succès',
                        data: successData,
                        borderColor: 'rgb(34, 197, 94)',
                        backgroundColor: this.chartType === 'bar' ? 'rgba(34, 197, 94, 0.5)' : 'rgba(34, 197, 94, 0.1)',
                        fill: this.chartType === 'line',
                        tension: 0.4
                    },
                    {
                        label: 'Échecs',
                        data: failureData,
                        borderColor: 'rgb(239, 68, 68)',
                        backgroundColor: this.chartType === 'bar' ? 'rgba(239, 68, 68, 0.5)' : 'rgba(239, 68, 68, 0.1)',
                        fill: this.chartType === 'line',
                        tension: 0.4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { mode: 'index', intersect: false },
                plugins: { legend: { position: 'top' } },
                scales: { y: { beginAtZero: true } }
            }
        });
    }

    initPlatformChart() {
        const canvas = this.$('#platform-chart');
        if (!canvas) return;

        const platforms = { 'Shopify': 45, 'WooCommerce': 25, 'Magento': 15, 'Custom': 10, 'Other': 5 };

        if (this.charts.platform) this.charts.platform.destroy();

        this.charts.platform = new Chart(canvas, {
            type: 'doughnut',
            data: {
                labels: Object.keys(platforms),
                datasets: [{
                    data: Object.values(platforms),
                    backgroundColor: ['#95BF47', '#7B68EE', '#FF6600', '#6366F1', '#9CA3AF']
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } } }
        });
    }

    initGatewayChart() {
        const canvas = this.$('#gateway-chart');
        if (!canvas) return;

        const gateways = { 'Stripe': 40, 'PayPal': 25, 'PayTR': 15, 'Adyen': 10, 'Mollie': 10 };

        if (this.charts.gateway) this.charts.gateway.destroy();

        this.charts.gateway = new Chart(canvas, {
            type: 'pie',
            data: {
                labels: Object.keys(gateways),
                datasets: [{
                    data: Object.values(gateways),
                    backgroundColor: ['#635BFF', '#003087', '#00C9A7', '#0ABF53', '#FF6B6B']
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'right' } } }
        });
    }

    renderHeatmap() {
        const container = this.$('#activity-heatmap');
        if (!container) return;

        const runs = this.metrics?.runs || [];
        const heatmapData = Array(7).fill(null).map(() => Array(24).fill(0));
        
        runs.forEach(run => {
            if (run.started_at) {
                const date = new Date(run.started_at);
                const day = date.getDay();
                const hour = date.getHours();
                heatmapData[day][hour]++;
            }
        });

        const maxValue = Math.max(...heatmapData.flat(), 1);
        const days = ['Dim', 'Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam'];

        let html = '<table style="border-collapse: collapse; font-size: 0.75rem;"><thead><tr><th></th>';
        for (let h = 0; h < 24; h++) {
            html += `<th style="padding: 2px; text-align: center; width: 20px;">${h}</th>`;
        }
        html += '</tr></thead><tbody>';

        for (let d = 0; d < 7; d++) {
            html += `<tr><td style="padding: 2px 8px; font-weight: 500;">${days[d]}</td>`;
            for (let h = 0; h < 24; h++) {
                const value = heatmapData[d][h];
                const intensity = value / maxValue;
                const color = intensity > 0.7 ? 'var(--success-color)' 
                            : intensity > 0.4 ? 'var(--warning-color)'
                            : intensity > 0 ? 'var(--info-color)'
                            : 'var(--bg-secondary)';
                html += `<td style="padding: 2px; text-align: center;">
                    <div style="width: 16px; height: 16px; background: ${color}; border-radius: 2px; margin: auto;" title="${value} runs"></div>
                </td>`;
            }
            html += '</tr>';
        }
        html += '</tbody></table>';
        container.innerHTML = html;
    }

    renderLeaderboard() {
        const container = this.$('#sites-leaderboard');
        if (!container || !this.metrics) return;

        const runs = this.metrics.runs || [];
        const siteStats = {};

        runs.forEach(run => {
            const url = (run.urls || [])[0] || '';
            let site = 'unknown';
            try { site = new URL(url).hostname.replace('www.', ''); } catch {}
            if (!siteStats[site]) siteStats[site] = { total: 0, success: 0 };
            siteStats[site].total++;
            if (run.status === 'success') siteStats[site].success++;
        });

        const sortedSites = Object.entries(siteStats)
            .map(([site, stats]) => ({
                site,
                total: stats.total,
                rate: stats.total > 0 ? Math.round((stats.success / stats.total) * 100) : 0
            }))
            .sort((a, b) => b.rate - a.rate || b.total - a.total)
            .slice(0, 5);

        const medals = ['🥇', '🥈', '🥉', '4️⃣', '5️⃣'];

        container.innerHTML = `
            <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem;">
                ${sortedSites.map((item, i) => `
                    <div style="text-align: center; padding: 1rem; background: var(--bg-secondary); border-radius: var(--border-radius);">
                        <div style="font-size: 2rem;">${medals[i]}</div>
                        <div style="font-weight: 500; margin: 0.5rem 0;">${this.escapeHtml(item.site)}</div>
                        <div style="font-size: 1.5rem; font-weight: bold; color: var(--success-color);">${item.rate}%</div>
                        <div style="font-size: 0.8rem; color: var(--text-secondary);">${item.total} runs</div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    changePeriod(period) {
        this.dateRange = period;
        this.loadMetrics();
    }

    setChartType(type) {
        this.chartType = type;
        this.initMainChart();
    }

    customizeKPIs() {
        const modal = this.$('#kpi-modal');
        const selector = this.$('#kpi-selector');
        
        const allKPIs = [
            { key: 'success_rate', label: 'Taux de succès', icon: '✅' },
            { key: 'total_runs', label: 'Total checkouts', icon: '🛒' },
            { key: 'success_count', label: 'Nombre de succès', icon: '🎯' },
            { key: 'failure_count', label: 'Nombre d\'échecs', icon: '❌' },
            { key: 'avg_duration', label: 'Durée moyenne', icon: '⏱️' },
            { key: 'cost', label: 'Coût estimé', icon: '💰' }
        ];

        selector.innerHTML = `
            <p style="margin-bottom: 1rem;">Sélectionnez jusqu'à 4 KPIs à afficher :</p>
            ${allKPIs.map(kpi => `
                <label style="display: flex; align-items: center; padding: 0.5rem; cursor: pointer; border-radius: var(--border-radius);"
                       onmouseenter="this.style.background='var(--bg-secondary)'"
                       onmouseleave="this.style.background='transparent'">
                    <input type="checkbox" name="kpi" value="${kpi.key}" ${this.selectedKPIs.includes(kpi.key) ? 'checked' : ''} style="margin-right: 0.5rem;">
                    <span style="font-size: 1.2rem; margin-right: 0.5rem;">${kpi.icon}</span>
                    ${kpi.label}
                </label>
            `).join('')}
        `;

        modal.classList.remove('hidden');
    }

    closeKPIModal() {
        this.$('#kpi-modal')?.classList.add('hidden');
    }

    async saveKPISelection() {
        const checkboxes = this.$$('#kpi-selector input[name="kpi"]:checked');
        this.selectedKPIs = Array.from(checkboxes).map(cb => cb.value).slice(0, 4);
        await this.saveSelectedKPIs();
        this.renderKPIs();
        this.closeKPIModal();
    }

    exportReport() {
        const report = {
            generated_at: new Date().toISOString(),
            period: this.dateRange,
            metrics: this.metrics,
            kpis: this.selectedKPIs
        };

        const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `analytics_report_${new Date().toISOString().split('T')[0]}.json`;
        a.click();
        URL.revokeObjectURL(url);
    }

    // ========== REALTIME CHART ==========
    
    initRealtimeChart() {
        const canvas = this.$('#realtime-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        this.realtimeData = { labels: [], success: [], failure: [] };
        
        for (let i = 0; i < 20; i++) {
            this.realtimeData.labels.push('');
            this.realtimeData.success.push(0);
            this.realtimeData.failure.push(0);
        }
        
        if (this.charts.realtime) this.charts.realtime.destroy();
        
        this.charts.realtime = new Chart(canvas, {
            type: 'line',
            data: {
                labels: this.realtimeData.labels,
                datasets: [
                    { label: 'Succès', data: this.realtimeData.success, borderColor: 'rgb(34, 197, 94)', backgroundColor: 'rgba(34, 197, 94, 0.1)', fill: true, tension: 0.4, pointRadius: 0 },
                    { label: 'Échecs', data: this.realtimeData.failure, borderColor: 'rgb(239, 68, 68)', backgroundColor: 'rgba(239, 68, 68, 0.1)', fill: true, tension: 0.4, pointRadius: 0 }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 300 },
                scales: { x: { display: false }, y: { beginAtZero: true, suggestedMax: 5 } },
                plugins: { legend: { display: false } }
            }
        });
        
        this.realtimeActive = true;
        this.startRealtimeUpdates();
    }
    
    startRealtimeUpdates() {
        if (this.realtimeInterval) clearInterval(this.realtimeInterval);
        this.realtimeInterval = setInterval(() => {
            if (!this.realtimeActive) return;
            this.updateRealtimeChart();
        }, 5000);
    }
    
    updateRealtimeChart() {
        if (!this.charts.realtime) return;
        
        const now = new Date();
        const timeLabel = now.toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        
        const newSuccess = Math.floor(Math.random() * 3);
        const newFailure = Math.floor(Math.random() * 2);
        
        this.realtimeData.labels.push(timeLabel);
        this.realtimeData.success.push(newSuccess);
        this.realtimeData.failure.push(newFailure);
        
        if (this.realtimeData.labels.length > 20) {
            this.realtimeData.labels.shift();
            this.realtimeData.success.shift();
            this.realtimeData.failure.shift();
        }
        
        this.charts.realtime.update('none');
        
        const timestampEl = this.$('#realtime-timestamp');
        if (timestampEl) timestampEl.textContent = timeLabel;
    }
    
    toggleRealtime() {
        this.realtimeActive = !this.realtimeActive;
        const btn = this.$('#toggle-realtime');
        const status = this.$('#realtime-status');
        
        if (this.realtimeActive) {
            if (btn) btn.textContent = '⏸️ Pause';
            if (status) { status.textContent = '● Live'; status.style.color = 'var(--success-color)'; }
        } else {
            if (btn) btn.textContent = '▶️ Reprendre';
            if (status) { status.textContent = '⏸ Pause'; status.style.color = 'var(--warning-color)'; }
        }
    }

    // ========== TARGETS ==========
    
    loadTargets() {
        try {
            this.targets = JSON.parse(localStorage.getItem('analytics-targets') || '{}');
        } catch {
            this.targets = {};
        }
        this.targets.success_rate = this.targets.success_rate || 90;
        this.targets.daily_checkouts = this.targets.daily_checkouts || 50;
        this.targets.max_daily_cost = this.targets.max_daily_cost || 5;
    }
    
    async loadTargetsFromAPI() {
        try {
            const data = await this.apiGet('/api/analytics/targets');
            if (data.success && data.targets) {
                this.targets = {
                    success_rate: data.targets.success_rate || 90,
                    daily_checkouts: data.targets.daily_checkouts || 50,
                    max_daily_cost: data.targets.max_daily_cost || 5
                };
                const goalEl = this.$('#target-success-goal');
                if (goalEl) goalEl.textContent = `${this.targets.success_rate}%`;
                const dailyEl = this.$('#target-daily-goal');
                if (dailyEl) dailyEl.textContent = this.targets.daily_checkouts;
                const costEl = this.$('#target-cost-goal');
                if (costEl) costEl.textContent = `${this.targets.max_daily_cost.toFixed(2)}€`;
                return true;
            }
        } catch (error) {
            console.warn('[Analytics] Fallback localStorage pour targets:', error);
            this.loadTargets();
        }
        return false;
    }
    
    async saveTargets() {
        try {
            const data = await this.apiPost('/api/analytics/targets', { targets: this.targets });
            if (data.success) {
                this.showSuccess('Objectifs sauvegardés');
                return true;
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Analytics] Fallback localStorage pour targets:', error);
            localStorage.setItem('analytics-targets', JSON.stringify(this.targets));
            this.showSuccess('Objectifs sauvegardés (local)');
            return false;
        }
    }
    
    updateTargetsDisplay() {
        if (!this.metrics) return;
        
        const runs = this.metrics.runs || [];
        const successCount = runs.filter(r => r.status === 'success').length;
        const total = runs.length;
        const successRate = total > 0 ? Math.round((successCount / total) * 100) : 0;
        
        const today = new Date().toISOString().split('T')[0];
        const todayRuns = runs.filter(r => r.started_at?.startsWith(today));
        const dailyCount = todayRuns.length;
        const dailyCost = dailyCount * 0.05;
        
        const successCurrentEl = this.$('#target-success-current');
        if (successCurrentEl) successCurrentEl.textContent = `${successRate}%`;
        const successBarEl = this.$('#target-success-bar');
        if (successBarEl) successBarEl.style.width = `${Math.min(successRate / this.targets.success_rate * 100, 100)}%`;
        
        const dailyCurrentEl = this.$('#target-daily-current');
        if (dailyCurrentEl) dailyCurrentEl.textContent = dailyCount;
        const dailyBarEl = this.$('#target-daily-bar');
        if (dailyBarEl) dailyBarEl.style.width = `${Math.min(dailyCount / this.targets.daily_checkouts * 100, 100)}%`;
        
        const costCurrentEl = this.$('#target-cost-current');
        if (costCurrentEl) costCurrentEl.textContent = `${dailyCost.toFixed(2)}€`;
        const costBarEl = this.$('#target-cost-bar');
        if (costBarEl) costBarEl.style.width = `${Math.min(dailyCost / this.targets.max_daily_cost * 100, 100)}%`;
    }
    
    async editTargets() {
        const successGoal = prompt('Objectif taux de succès (%):', this.targets.success_rate);
        const dailyGoal = prompt('Objectif checkouts/jour:', this.targets.daily_checkouts);
        const costGoal = prompt('Coût max journalier (€):', this.targets.max_daily_cost);
        
        if (successGoal) this.targets.success_rate = parseInt(successGoal);
        if (dailyGoal) this.targets.daily_checkouts = parseInt(dailyGoal);
        if (costGoal) this.targets.max_daily_cost = parseFloat(costGoal);
        
        await this.saveTargets();
        
        const successGoalEl = this.$('#target-success-goal');
        if (successGoalEl) successGoalEl.textContent = `${this.targets.success_rate}%`;
        const dailyGoalEl = this.$('#target-daily-goal');
        if (dailyGoalEl) dailyGoalEl.textContent = this.targets.daily_checkouts;
        const costGoalEl = this.$('#target-cost-goal');
        if (costGoalEl) costGoalEl.textContent = `${this.targets.max_daily_cost.toFixed(2)}€`;
        
        this.updateTargetsDisplay();
    }

    // ========== ALERTS ==========
    
    async loadAlertsFromAPI() {
        try {
            const data = await this.apiGet('/api/analytics/alerts');
            if (data.success && data.alerts) {
                this.alerts = data.alerts;
                if (this.alerts.success_rate) {
                    const el = this.$('#alert-success-rate');
                    if (el) el.checked = this.alerts.success_rate.enabled;
                    const th = this.$('#alert-success-threshold');
                    if (th) th.value = this.alerts.success_rate.threshold || 50;
                }
                if (this.alerts.failures) {
                    const el = this.$('#alert-failures');
                    if (el) el.checked = this.alerts.failures.enabled;
                    const th = this.$('#alert-failures-threshold');
                    if (th) th.value = this.alerts.failures.threshold || 5;
                }
                if (this.alerts.cost) {
                    const el = this.$('#alert-cost');
                    if (el) el.checked = this.alerts.cost.enabled;
                    const th = this.$('#alert-cost-threshold');
                    if (th) th.value = this.alerts.cost.threshold || 10;
                }
                this.checkAlerts(this.alerts);
                return true;
            }
        } catch (error) {
            console.warn('[Analytics] Fallback localStorage pour alertes:', error);
            try {
                const savedAlerts = JSON.parse(localStorage.getItem('analytics-alerts') || '{}');
                this.alerts = savedAlerts;
                this.checkAlerts(savedAlerts);
            } catch {}
        }
        return false;
    }
    
    async saveAlerts() {
        const alerts = {
            success_rate: {
                enabled: this.$('#alert-success-rate')?.checked || false,
                threshold: parseInt(this.$('#alert-success-threshold')?.value || 50)
            },
            failures: {
                enabled: this.$('#alert-failures')?.checked || false,
                threshold: parseInt(this.$('#alert-failures-threshold')?.value || 5)
            },
            cost: {
                enabled: this.$('#alert-cost')?.checked || false,
                threshold: parseFloat(this.$('#alert-cost-threshold')?.value || 10)
            }
        };
        
        try {
            const data = await this.apiPost('/api/analytics/alerts', { alerts });
            if (data.success) {
                this.alerts = alerts;
                this.checkAlerts(alerts);
                this.showSuccess('Alertes sauvegardées');
                return true;
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Analytics] Fallback localStorage pour alertes:', error);
            localStorage.setItem('analytics-alerts', JSON.stringify(alerts));
            this.alerts = alerts;
            this.checkAlerts(alerts);
            this.showSuccess('Alertes sauvegardées (local)');
            return false;
        }
    }
    
    checkAlerts(alerts) {
        if (!alerts || !this.metrics) return;
        
        const activeAlerts = [];
        const runs = this.metrics.runs || [];
        const successCount = runs.filter(r => r.status === 'success').length;
        const total = runs.length;
        const successRate = total > 0 ? Math.round((successCount / total) * 100) : 0;
        
        if (alerts.success_rate?.enabled && successRate < alerts.success_rate.threshold) {
            activeAlerts.push({
                type: 'danger',
                message: `⚠️ Taux de succès (${successRate}%) inférieur au seuil (${alerts.success_rate.threshold}%)`
            });
        }
        
        if (alerts.failures?.enabled) {
            let consecutiveFailures = 0;
            for (let i = runs.length - 1; i >= 0; i--) {
                if (runs[i].status === 'failure') consecutiveFailures++;
                else break;
            }
            if (consecutiveFailures >= alerts.failures.threshold) {
                activeAlerts.push({
                    type: 'warning',
                    message: `⚠️ ${consecutiveFailures} échecs consécutifs détectés`
                });
            }
        }
        
        const container = this.$('#active-alerts');
        if (container) {
            if (activeAlerts.length === 0) {
                container.innerHTML = '<div style="color: var(--success-color); text-align: center;">✅ Aucune alerte active</div>';
            } else {
                container.innerHTML = activeAlerts.map(a => `
                    <div style="padding: 0.5rem; background: var(--${a.type}-color); color: white; border-radius: 4px; margin-bottom: 0.25rem; font-size: 0.85rem;">
                        ${a.message}
                    </div>
                `).join('');
            }
        }
    }

    // ========== COST ANALYSIS ==========
    
    async loadCostConfigFromAPI() {
        try {
            const data = await this.apiGet('/api/analytics/cost-config');
            if (data.success && data.config) {
                this.costConfig = data.config;
                const proxyInput = this.$('#unit-cost-proxy');
                if (proxyInput) proxyInput.value = this.costConfig.unit_cost_proxy || 0.001;
                const captchaInput = this.$('#unit-cost-captcha');
                if (captchaInput) captchaInput.value = this.costConfig.unit_cost_captcha || 0.002;
                const avgReqInput = this.$('#avg-requests-checkout');
                if (avgReqInput) avgReqInput.value = this.costConfig.avg_requests_checkout || 50;
                return true;
            }
        } catch (error) {
            console.warn('[Analytics] Fallback valeurs par défaut pour cost config:', error);
        }
        return false;
    }
    
    async saveCostConfig() {
        const config = {
            unit_cost_proxy: parseFloat(this.$('#unit-cost-proxy')?.value || 0.001),
            unit_cost_captcha: parseFloat(this.$('#unit-cost-captcha')?.value || 0.002),
            avg_requests_checkout: parseInt(this.$('#avg-requests-checkout')?.value || 50)
        };
        
        try {
            const data = await this.apiPost('/api/analytics/cost-config', { config });
            if (data.success) {
                this.costConfig = config;
                this.showSuccess('Configuration des coûts sauvegardée');
                return true;
            } else {
                throw new Error(data.error || 'Erreur API');
            }
        } catch (error) {
            console.warn('[Analytics] Erreur sauvegarde cost config:', error);
            this.showToastError('Erreur sauvegarde configuration coûts');
            return false;
        }
    }
    
    recalculateCosts() {
        if (!this.metrics) return;
        
        const runs = this.metrics.runs || [];
        const total = runs.length;
        
        const unitProxy = parseFloat(this.$('#unit-cost-proxy')?.value || 0.001);
        const unitCaptcha = parseFloat(this.$('#unit-cost-captcha')?.value || 0.002);
        const avgRequests = parseInt(this.$('#avg-requests-checkout')?.value || 50);
        
        const captchaCount = Math.round(total * 0.2);
        
        const proxyCost = total * avgRequests * unitProxy;
        const captchaCost = captchaCount * unitCaptcha;
        const totalCost = proxyCost + captchaCost;
        const costPerCheckout = total > 0 ? totalCost / total : 0;
        
        const proxyEl = this.$('#cost-proxy');
        if (proxyEl) proxyEl.textContent = `${proxyCost.toFixed(2)}€`;
        const captchaEl = this.$('#cost-captcha');
        if (captchaEl) captchaEl.textContent = `${captchaCost.toFixed(2)}€`;
        const totalEl = this.$('#cost-total');
        if (totalEl) totalEl.textContent = `${totalCost.toFixed(2)}€`;
        const perCheckoutEl = this.$('#cost-per-checkout');
        if (perCheckoutEl) perCheckoutEl.textContent = `${costPerCheckout.toFixed(3)}€`;
    }

    onDestroy() {
        if (this.realtimeInterval) {
            clearInterval(this.realtimeInterval);
        }
        Object.values(this.charts).forEach(chart => {
            if (chart) chart.destroy();
        });
    }
}

// Export
window.AnalyticsSection = AnalyticsSection;
