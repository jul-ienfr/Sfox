/**
 * Section Business Intelligence
 * Analyses, KPIs, ROI et prévisions
 * @extends SectionBase
 */

class BusinessIntelSection extends SectionBase {
    constructor(container) {
        super(container, 'business-intel', {
            autoRefresh: true,
            refreshInterval: 300000 // 5 minutes
        });
        this.kpis = {};
        this.trends = {};
        this.roiData = {};
        this.forecasts = {};
        this.charts = {};
        this.currentPeriod = '30d';
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadKPIs(),
            this.loadTrends(),
            this.loadROI(),
            this.loadForecasts()
        ]);
    }

    renderContent() {
        return `
            <div class="business-intel-section">
                
                <!-- Header -->
                <div class="bi-header">
                    <h2>📊 Business Intelligence</h2>
                    <div class="bi-actions">
                        <select id="bi-period" class="form-control">
                            <option value="7d">7 jours</option>
                            <option value="30d" selected>30 jours</option>
                            <option value="90d">90 jours</option>
                            <option value="1y">1 an</option>
                        </select>
                        <button class="btn btn-secondary" id="bi-refresh">🔄 Actualiser</button>
                        <button class="btn btn-primary" id="bi-export">📥 Exporter</button>
                    </div>
                </div>

                <!-- KPI Cards -->
                <div class="kpi-grid" id="kpi-grid">
                    <div class="kpi-card">
                        <div class="kpi-icon">💰</div>
                        <div class="kpi-content">
                            <div class="kpi-value" id="kpi-revenue">0€</div>
                            <div class="kpi-label">${this.t('revenue') || 'Revenus'}</div>
                            <div class="kpi-trend" id="kpi-revenue-trend"></div>
                        </div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-icon">🛒</div>
                        <div class="kpi-content">
                            <div class="kpi-value" id="kpi-checkouts">0</div>
                            <div class="kpi-label">${this.t('checkouts') || 'Checkouts'}</div>
                            <div class="kpi-trend" id="kpi-checkouts-trend"></div>
                        </div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-icon">✅</div>
                        <div class="kpi-content">
                            <div class="kpi-value" id="kpi-success-rate">0%</div>
                            <div class="kpi-label">${this.t('successRate') || 'Taux de Succès'}</div>
                            <div class="kpi-trend" id="kpi-success-trend"></div>
                        </div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-icon">📈</div>
                        <div class="kpi-content">
                            <div class="kpi-value" id="kpi-roi">0%</div>
                            <div class="kpi-label">${this.t('roi') || 'ROI'}</div>
                            <div class="kpi-trend" id="kpi-roi-trend"></div>
                        </div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-icon">⏱️</div>
                        <div class="kpi-content">
                            <div class="kpi-value" id="kpi-avg-time">0s</div>
                            <div class="kpi-label">${this.t('avgTime') || 'Temps Moyen'}</div>
                            <div class="kpi-trend" id="kpi-time-trend"></div>
                        </div>
                    </div>
                    <div class="kpi-card">
                        <div class="kpi-icon">💳</div>
                        <div class="kpi-content">
                            <div class="kpi-value" id="kpi-costs">0€</div>
                            <div class="kpi-label">${this.t('costs') || 'Coûts'}</div>
                            <div class="kpi-trend" id="kpi-costs-trend"></div>
                        </div>
                    </div>
                </div>

                <!-- Charts Row -->
                <div class="bi-charts-row">
                    <div class="card chart-card">
                        <div class="card-header">
                            <div class="card-title">📈 Évolution des Revenus</div>
                        </div>
                        <div class="card-body">
                            <canvas id="revenue-chart" height="250"></canvas>
                        </div>
                    </div>
                    <div class="card chart-card">
                        <div class="card-header">
                            <div class="card-title">🎯 Taux de Succès</div>
                        </div>
                        <div class="card-body">
                            <canvas id="success-chart" height="250"></canvas>
                        </div>
                    </div>
                </div>

                <!-- Analysis Grid -->
                <div class="bi-analysis-grid">
                    
                    <!-- Top Sites -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🌐 Top Sites</div>
                        </div>
                        <div class="card-body">
                            <div id="top-sites-list" style="max-height: 300px; overflow-y: auto;">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- ROI by Category -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📊 ROI par Catégorie</div>
                        </div>
                        <div class="card-body">
                            <canvas id="roi-chart" height="200"></canvas>
                        </div>
                    </div>

                    <!-- Forecast -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🔮 Prévisions</div>
                        </div>
                        <div class="card-body">
                            <div id="forecast-content">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Alerts -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">⚠️ Alertes & Insights</div>
                        </div>
                        <div class="card-body">
                            <div id="insights-list" style="max-height: 300px; overflow-y: auto;">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Detailed Stats -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Statistiques Détaillées</div>
                        <div class="card-actions">
                            <select id="stats-groupby" class="form-control">
                                <option value="day">Par jour</option>
                                <option value="week">Par semaine</option>
                                <option value="month">Par mois</option>
                                <option value="site">Par site</option>
                            </select>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="detailed-stats-table" style="overflow-x: auto;">
                            <p class="text-secondary text-center">Chargement...</p>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .business-intel-section { display: flex; flex-direction: column; gap: 1.5rem; }
                .bi-header { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
                .bi-header h2 { margin: 0; }
                .bi-actions { display: flex; gap: 0.5rem; }
                .kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 1rem; }
                .kpi-card { display: flex; align-items: center; gap: 1rem; padding: 1.25rem; background: var(--bg-secondary); border-radius: 12px; transition: transform 0.2s, box-shadow 0.2s; }
                .kpi-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.1); }
                .kpi-icon { font-size: 2rem; }
                .kpi-content { flex: 1; }
                .kpi-value { font-size: 1.5rem; font-weight: bold; }
                .kpi-label { font-size: 0.85rem; color: var(--text-secondary); }
                .kpi-trend { font-size: 0.8rem; margin-top: 0.25rem; }
                .kpi-trend.positive { color: var(--success); }
                .kpi-trend.negative { color: var(--danger); }
                .bi-charts-row { display: grid; grid-template-columns: repeat(auto-fit, minmax(400px, 1fr)); gap: 1rem; }
                .chart-card { min-height: 300px; }
                .bi-analysis-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
                .site-item { display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; border-bottom: 1px solid var(--border); }
                .site-item .site-name { font-weight: 500; }
                .site-item .site-stats { display: flex; gap: 1rem; font-size: 0.85rem; }
                .insight-item { display: flex; align-items: flex-start; gap: 0.75rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                .insight-item.warning { border-left: 3px solid var(--warning); }
                .insight-item.success { border-left: 3px solid var(--success); }
                .insight-item.danger { border-left: 3px solid var(--danger); }
                .insight-icon { font-size: 1.2rem; }
                .insight-content { flex: 1; }
                .forecast-item { padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                .forecast-item .forecast-label { font-size: 0.85rem; color: var(--text-secondary); }
                .forecast-item .forecast-value { font-size: 1.25rem; font-weight: bold; }
                .forecast-item .forecast-confidence { font-size: 0.8rem; color: var(--text-secondary); }
                @media (max-width: 768px) {
                    .bi-charts-row { grid-template-columns: 1fr; }
                    .kpi-grid { grid-template-columns: repeat(2, 1fr); }
                }
            </style>
        `;
    }

    // ========== TRANSLATION ==========

    t(key) {
        return window.i18n?.t(key) || null;
    }

    // ========== API CALLS ==========

    async loadKPIs() {
        try {
            const data = await this.apiGet(`/api/business-intel/kpis?period=${this.currentPeriod}`);
            this.kpis = data || {};
            this.renderKPIs();
        } catch (error) {
            console.error('[BusinessIntel] Erreur chargement KPIs:', error);
        }
    }

    async loadTrends() {
        try {
            const data = await this.apiGet(`/api/business-intel/trends?period=${this.currentPeriod}`);
            this.trends = data || {};
            this.renderTrends();
            this.renderCharts();
        } catch (error) {
            console.error('[BusinessIntel] Erreur chargement trends:', error);
        }
    }

    async loadROI() {
        try {
            const data = await this.apiGet(`/api/business-intel/roi?period=${this.currentPeriod}`);
            this.roiData = data || {};
            this.renderROI();
        } catch (error) {
            console.error('[BusinessIntel] Erreur chargement ROI:', error);
        }
    }

    async loadForecasts() {
        try {
            const data = await this.apiGet('/api/business-intel/forecasts');
            this.forecasts = data || {};
            this.renderForecasts();
        } catch (error) {
            console.error('[BusinessIntel] Erreur chargement prévisions:', error);
        }
    }

    async exportData(format = 'csv') {
        try {
            this.showInfo('Export en cours...');
            const blob = await this.apiGet(`/api/business-intel/export?period=${this.currentPeriod}&format=${format}`, {
                responseType: 'blob'
            });
            
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `business-intel-${this.currentPeriod}.${format}`;
            a.click();
            window.URL.revokeObjectURL(url);
            
            this.showSuccess('Export terminé');
        } catch (error) {
            console.error('[BusinessIntel] Erreur export:', error);
            this.showToastError('Erreur lors de l\'export');
        }
    }

    // ========== RENDERING ==========

    renderKPIs() {
        const kpis = this.kpis;
        
        this.updateKPI('revenue', `${(kpis.revenue || 0).toFixed(2)}€`);
        this.updateKPI('checkouts', kpis.checkouts || 0);
        this.updateKPI('success-rate', `${(kpis.success_rate || 0).toFixed(1)}%`);
        this.updateKPI('roi', `${(kpis.roi || 0).toFixed(1)}%`);
        this.updateKPI('avg-time', `${(kpis.avg_checkout_time || 0).toFixed(1)}s`);
        this.updateKPI('costs', `${(kpis.total_costs || 0).toFixed(2)}€`);
    }

    updateKPI(id, value) {
        const el = this.$(`#kpi-${id}`);
        if (el) el.textContent = value;
    }

    renderTrends() {
        const trends = this.trends;
        
        this.updateTrend('revenue', trends.revenue_trend);
        this.updateTrend('checkouts', trends.checkouts_trend);
        this.updateTrend('success', trends.success_trend);
        this.updateTrend('roi', trends.roi_trend);
        this.updateTrend('time', trends.time_trend, true); // inversed - lower is better
        this.updateTrend('costs', trends.costs_trend, true);
        
        // Top sites
        this.renderTopSites(trends.top_sites || []);
        
        // Insights
        this.renderInsights(trends.insights || []);
    }

    updateTrend(id, value, inversed = false) {
        const el = this.$(`#kpi-${id}-trend`);
        if (!el || value === undefined) return;
        
        const isPositive = inversed ? value < 0 : value > 0;
        const arrow = value > 0 ? '↑' : (value < 0 ? '↓' : '→');
        
        el.textContent = `${arrow} ${Math.abs(value).toFixed(1)}%`;
        el.className = `kpi-trend ${isPositive ? 'positive' : (value !== 0 ? 'negative' : '')}`;
    }

    renderTopSites(sites) {
        const container = this.$('#top-sites-list');
        if (!container) return;
        
        if (sites.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucune donnée</p>';
            return;
        }
        
        container.innerHTML = sites.slice(0, 10).map(site => `
            <div class="site-item">
                <div class="site-name">${this.escapeHtml(site.name)}</div>
                <div class="site-stats">
                    <span title="Checkouts">${site.checkouts} 🛒</span>
                    <span title="Revenus">${(site.revenue || 0).toFixed(2)}€</span>
                    <span title="Taux succès" class="${site.success_rate >= 50 ? 'text-success' : 'text-danger'}">${(site.success_rate || 0).toFixed(0)}%</span>
                </div>
            </div>
        `).join('');
    }

    renderInsights(insights) {
        const container = this.$('#insights-list');
        if (!container) return;
        
        if (insights.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucun insight disponible</p>';
            return;
        }
        
        container.innerHTML = insights.map(insight => `
            <div class="insight-item ${insight.type || 'info'}">
                <div class="insight-icon">${this.getInsightIcon(insight.type)}</div>
                <div class="insight-content">
                    <div class="insight-title" style="font-weight: 500;">${this.escapeHtml(insight.title)}</div>
                    <div class="insight-desc" style="font-size: 0.85rem; color: var(--text-secondary);">${this.escapeHtml(insight.description)}</div>
                </div>
            </div>
        `).join('');
    }

    renderROI() {
        this.renderROIChart();
    }

    renderForecasts() {
        const container = this.$('#forecast-content');
        if (!container) return;
        
        const forecasts = this.forecasts;
        
        if (!forecasts.revenue && !forecasts.checkouts) {
            container.innerHTML = '<p class="text-secondary text-center">Pas assez de données pour les prévisions</p>';
            return;
        }
        
        container.innerHTML = `
            <div class="forecast-item">
                <div class="forecast-label">Revenus projetés (30j)</div>
                <div class="forecast-value">${(forecasts.revenue?.projected || 0).toFixed(2)}€</div>
                <div class="forecast-confidence">Confiance: ${(forecasts.revenue?.confidence || 0).toFixed(0)}%</div>
            </div>
            <div class="forecast-item">
                <div class="forecast-label">Checkouts projetés (30j)</div>
                <div class="forecast-value">${forecasts.checkouts?.projected || 0}</div>
                <div class="forecast-confidence">Confiance: ${(forecasts.checkouts?.confidence || 0).toFixed(0)}%</div>
            </div>
            ${forecasts.trend ? `
                <div class="forecast-item">
                    <div class="forecast-label">Tendance</div>
                    <div class="forecast-value" style="color: ${forecasts.trend > 0 ? 'var(--success)' : 'var(--danger)'};">
                        ${forecasts.trend > 0 ? '📈' : '📉'} ${forecasts.trend > 0 ? 'Croissance' : 'Déclin'}
                    </div>
                </div>
            ` : ''}
        `;
    }

    renderCharts() {
        this.renderRevenueChart();
        this.renderSuccessChart();
    }

    renderRevenueChart() {
        const canvas = this.$('#revenue-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        if (this.charts.revenue) {
            this.charts.revenue.destroy();
        }
        
        const data = this.trends.daily_revenue || [];
        
        this.charts.revenue = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: {
                labels: data.map(d => this.formatDate(d.date, { format: 'short' })),
                datasets: [{
                    label: 'Revenus (€)',
                    data: data.map(d => d.value),
                    borderColor: 'rgb(34, 197, 94)',
                    backgroundColor: 'rgba(34, 197, 94, 0.1)',
                    fill: true,
                    tension: 0.3
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: value => `${value}€`
                        }
                    }
                }
            }
        });
    }

    renderSuccessChart() {
        const canvas = this.$('#success-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        if (this.charts.success) {
            this.charts.success.destroy();
        }
        
        const data = this.trends.daily_success || [];
        
        this.charts.success = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: {
                labels: data.map(d => this.formatDate(d.date, { format: 'short' })),
                datasets: [{
                    label: 'Taux de succès (%)',
                    data: data.map(d => d.value),
                    borderColor: 'rgb(59, 130, 246)',
                    backgroundColor: 'rgba(59, 130, 246, 0.1)',
                    fill: true,
                    tension: 0.3
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            callback: value => `${value}%`
                        }
                    }
                }
            }
        });
    }

    renderROIChart() {
        const canvas = this.$('#roi-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        if (this.charts.roi) {
            this.charts.roi.destroy();
        }
        
        const categories = this.roiData.by_category || {};
        const labels = Object.keys(categories);
        const values = Object.values(categories);
        
        if (labels.length === 0) return;
        
        this.charts.roi = new Chart(canvas.getContext('2d'), {
            type: 'bar',
            data: {
                labels: labels.map(l => this.getCategoryLabel(l)),
                datasets: [{
                    label: 'ROI (%)',
                    data: values,
                    backgroundColor: values.map(v => v >= 0 ? 'rgba(34, 197, 94, 0.7)' : 'rgba(239, 68, 68, 0.7)'),
                    borderRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        ticks: {
                            callback: value => `${value}%`
                        }
                    }
                }
            }
        });
    }

    // ========== HELPERS ==========

    getInsightIcon(type) {
        const icons = {
            'success': '✅',
            'warning': '⚠️',
            'danger': '🚨',
            'info': 'ℹ️',
            'tip': '💡'
        };
        return icons[type] || 'ℹ️';
    }

    getCategoryLabel(category) {
        const labels = {
            'captcha': 'Captcha',
            'proxy': 'Proxy',
            'sms': 'SMS',
            'email': 'Email',
            'card': 'Cards',
            'other': 'Autre'
        };
        return labels[category] || category;
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        this.delegate('change', '#bi-period', () => {
            this.currentPeriod = this.$('#bi-period')?.value || '30d';
            this.loadData();
        });
        
        this.delegate('click', '#bi-refresh', () => this.loadData());
        
        this.delegate('click', '#bi-export', () => this.exportData('csv'));
        
        this.delegate('change', '#stats-groupby', () => {
            // TODO: Implement detailed stats grouping
        });
    }

    onDestroy() {
        Object.values(this.charts).forEach(chart => {
            if (chart) chart.destroy();
        });
        this.charts = {};
    }
}

// Export
window.BusinessIntelSection = BusinessIntelSection;
window.businessIntelSection = null;
