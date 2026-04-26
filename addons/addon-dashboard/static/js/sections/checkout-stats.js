/**
 * Checkout Stats Section - Dashboard Integration
 * Statistiques par site
 * 
 * @extends SectionBase
 */

class CheckoutStatsSection extends SectionBase {
    constructor(container) {
        super(container, 'checkout-stats', {
            autoRefresh: false
        });
        
        this.stats = [];
        this.timeRange = '7d';
        this.chartInstance = null;
        
        window.checkoutStatsSection = this;
    }

    async loadData() {
        await this.loadStats();
    }

    async loadStats() {
        try {
            const data = await this.apiGet(`/api/checkout/stats?range=${this.timeRange}`);
            this.stats = data.stats || [];
        } catch (error) {
            this.stats = this.getMockStats();
        }
    }

    getMockStats() {
        return [
            { site: 'Nike SNKRS', total: 156, success: 42, failed: 114, carted: 89, successRate: 27, avgTime: 3.2, revenue: 7559.58 },
            { site: 'Supreme', total: 89, success: 12, failed: 77, carted: 45, successRate: 13, avgTime: 2.8, revenue: 1440 },
            { site: 'Footlocker', total: 234, success: 98, failed: 136, carted: 178, successRate: 42, avgTime: 4.1, revenue: 11662.02 },
            { site: 'Adidas', total: 67, success: 23, failed: 44, carted: 56, successRate: 34, avgTime: 3.8, revenue: 4599.77 },
            { site: 'End Clothing', total: 45, success: 18, failed: 27, carted: 32, successRate: 40, avgTime: 5.2, revenue: 3239.82 }
        ];
    }

    render() {
        const totals = this.calculateTotals();
        
        const html = `
            <div class="stats-section">
                <!-- Time Range Selector -->
                <div class="section-header-bar">
                    <h3>📊 Statistiques par Site</h3>
                    <div class="time-range-selector">
                        <button class="range-btn ${this.timeRange === '24h' ? 'active' : ''}" 
                                onclick="checkoutStatsSection.setTimeRange('24h')">24h</button>
                        <button class="range-btn ${this.timeRange === '7d' ? 'active' : ''}" 
                                onclick="checkoutStatsSection.setTimeRange('7d')">7j</button>
                        <button class="range-btn ${this.timeRange === '30d' ? 'active' : ''}" 
                                onclick="checkoutStatsSection.setTimeRange('30d')">30j</button>
                        <button class="range-btn ${this.timeRange === 'all' ? 'active' : ''}" 
                                onclick="checkoutStatsSection.setTimeRange('all')">Tout</button>
                    </div>
                </div>

                <!-- Global Stats -->
                <div class="global-stats-grid">
                    <div class="global-stat">
                        <span class="global-stat-value">${totals.total}</span>
                        <span class="global-stat-label">Checkouts Total</span>
                    </div>
                    <div class="global-stat success">
                        <span class="global-stat-value">${totals.success}</span>
                        <span class="global-stat-label">Succès</span>
                    </div>
                    <div class="global-stat">
                        <span class="global-stat-value">${totals.successRate}%</span>
                        <span class="global-stat-label">Taux Global</span>
                    </div>
                    <div class="global-stat revenue">
                        <span class="global-stat-value">${totals.revenue.toFixed(0)}€</span>
                        <span class="global-stat-label">Revenus</span>
                    </div>
                </div>

                <!-- Chart -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">📈 Performance par Site</div>
                    </div>
                    <div class="card-body">
                        <div class="chart-container" style="height: 300px;">
                            <canvas id="site-performance-chart"></canvas>
                        </div>
                    </div>
                </div>

                <!-- Table détaillée -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Détails par Site</div>
                        <button class="btn btn-sm btn-secondary" onclick="checkoutStatsSection.exportStats()">
                            📥 Export
                        </button>
                    </div>
                    <div class="card-body p-0">
                        ${this.renderStatsTable()}
                    </div>
                </div>

                <!-- Top Performers -->
                <div class="stats-insights mt-2">
                    <div class="insight-card best">
                        <span class="insight-icon">🏆</span>
                        <div class="insight-content">
                            <span class="insight-label">Meilleur Taux</span>
                            <span class="insight-value">${this.getBestSite('successRate')}</span>
                        </div>
                    </div>
                    <div class="insight-card fastest">
                        <span class="insight-icon">⚡</span>
                        <div class="insight-content">
                            <span class="insight-label">Plus Rapide</span>
                            <span class="insight-value">${this.getBestSite('avgTime', true)}</span>
                        </div>
                    </div>
                    <div class="insight-card revenue">
                        <span class="insight-icon">💰</span>
                        <div class="insight-content">
                            <span class="insight-label">Plus Rentable</span>
                            <span class="insight-value">${this.getBestSite('revenue')}</span>
                        </div>
                    </div>
                </div>
            </div>
        `;

        this.container.innerHTML = html;
        this.initChart();
    }

    calculateTotals() {
        return {
            total: this.stats.reduce((sum, s) => sum + s.total, 0),
            success: this.stats.reduce((sum, s) => sum + s.success, 0),
            failed: this.stats.reduce((sum, s) => sum + s.failed, 0),
            revenue: this.stats.reduce((sum, s) => sum + s.revenue, 0),
            successRate: this.stats.length > 0 
                ? Math.round(this.stats.reduce((sum, s) => sum + s.successRate, 0) / this.stats.length)
                : 0
        };
    }

    getBestSite(metric, lowest = false) {
        if (this.stats.length === 0) return '-';
        const sorted = [...this.stats].sort((a, b) => lowest ? a[metric] - b[metric] : b[metric] - a[metric]);
        return sorted[0]?.site || '-';
    }

    renderStatsTable() {
        if (this.stats.length === 0) {
            return `
                <div class="empty-state">
                    <span class="empty-icon">📊</span>
                    <p>Aucune statistique disponible</p>
                </div>
            `;
        }

        return `
            <table class="data-table stats-table">
                <thead>
                    <tr>
                        <th>Site</th>
                        <th>Total</th>
                        <th>Succès</th>
                        <th>Échecs</th>
                        <th>Carted</th>
                        <th>Taux %</th>
                        <th>Temps Moy.</th>
                        <th>Revenus</th>
                    </tr>
                </thead>
                <tbody>
                    ${this.stats.map(s => `
                        <tr>
                            <td><strong>${s.site}</strong></td>
                            <td>${s.total}</td>
                            <td class="text-success">${s.success}</td>
                            <td class="text-danger">${s.failed}</td>
                            <td class="text-warning">${s.carted}</td>
                            <td>
                                <div class="rate-bar">
                                    <div class="rate-fill" style="width: ${s.successRate}%; background: ${this.getRateColor(s.successRate)}"></div>
                                    <span class="rate-text">${s.successRate}%</span>
                                </div>
                            </td>
                            <td>${s.avgTime}s</td>
                            <td class="text-success">${s.revenue.toFixed(2)}€</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    getRateColor(rate) {
        if (rate >= 50) return '#10b981';
        if (rate >= 30) return '#f59e0b';
        return '#ef4444';
    }

    initChart() {
        const ctx = document.getElementById('site-performance-chart');
        if (!ctx || typeof Chart === 'undefined') return;

        if (this.chartInstance) {
            this.chartInstance.destroy();
        }

        this.chartInstance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: this.stats.map(s => s.site),
                datasets: [
                    {
                        label: 'Succès',
                        data: this.stats.map(s => s.success),
                        backgroundColor: 'rgba(16, 185, 129, 0.8)',
                        borderRadius: 4
                    },
                    {
                        label: 'Échecs',
                        data: this.stats.map(s => s.failed),
                        backgroundColor: 'rgba(239, 68, 68, 0.8)',
                        borderRadius: 4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top'
                    }
                },
                scales: {
                    x: {
                        stacked: true
                    },
                    y: {
                        stacked: true,
                        beginAtZero: true
                    }
                }
            }
        });
    }

    setTimeRange(range) {
        this.timeRange = range;
        this.refresh();
    }

    exportStats() {
        const data = JSON.stringify(this.stats, null, 2);
        const blob = new Blob([data], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `checkout-stats-${this.timeRange}.json`;
        a.click();
        URL.revokeObjectURL(url);
        this.showToast('Stats exportées', 'success');
    }

    onDestroy() {
        if (this.chartInstance) {
            this.chartInstance.destroy();
            this.chartInstance = null;
        }
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('stats', CheckoutStatsSection);
}
