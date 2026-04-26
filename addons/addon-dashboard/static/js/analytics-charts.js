/**
 * Analytics Charts - JavaScript
 * Visualisations avancées pour l'analytics
 */

class AnalyticsCharts {
    constructor() {
        this.charts = {};
        this.data = {};
        this.timeRange = '30d';

        this.init();
    }

    async init() {
        console.log('📊 Initializing Analytics Charts');

        await this.loadData();
        this.initCharts();
        this.setupEventListeners();

        console.log('✅ Analytics Charts initialized');
    }

    async loadData() {
        try {
            const response = await fetch(`/api/improvements/analytics/dashboard?period=${this.timeRange}`);
            const result = await response.json();

            if (result.success) {
                this.data = result.data;
                this.updateKPIs();
                this.updateCharts();
                this.loadInsights();
            }
        } catch (error) {
            console.error('Error loading analytics data:', error);
        }
    }

    updateKPIs() {
        if (!this.data.kpis) return;

        document.getElementById('kpi-success-rate').textContent =
            this.data.kpis.success_rate ? `${(this.data.kpis.success_rate * 100).toFixed(1)}%` : '--';
        document.getElementById('kpi-avg-speed').textContent =
            this.data.kpis.avg_speed ? `${this.data.kpis.avg_speed.toFixed(0)}ms` : '--';
        document.getElementById('kpi-total-tests').textContent =
            this.data.kpis.total_tests?.toLocaleString() || '0';
        document.getElementById('kpi-active-sites').textContent =
            this.data.kpis.active_sites || '0';
    }

    initCharts() {
        this.initHeatmap();
        this.initSuccessTrends();
        this.initBINPerformance();
        this.initSiteDistribution();
        this.initTimeDistribution();
        this.initFailureAnalysis();
    }

    initHeatmap() {
        const ctx = document.getElementById('heatmap-chart');
        if (!ctx) return;

        // Generate sample heatmap data
        const data = this.generateHeatmapData();

        this.charts.heatmap = new Chart(ctx, {
            type: 'matrix',
            data: {
                datasets: [{
                    label: 'Taux de succès',
                    data: data,
                    backgroundColor(context) {
                        const value = context.dataset.data[context.dataIndex].v;
                        const alpha = value / 100;
                        return `rgba(16, 185, 129, ${alpha})`;
                    },
                    borderWidth: 1,
                    borderColor: '#fff',
                    width: ({ chart }) => (chart.chartArea || {}).width / 10 - 1,
                    height: ({ chart }) => (chart.chartArea || {}).height / 5 - 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: {
                        callbacks: {
                            title() {
                                return '';
                            },
                            label(context) {
                                const v = context.dataset.data[context.dataIndex];
                                return `${v.x} × ${v.y}: ${v.v}%`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        type: 'category',
                        labels: ['Site1', 'Site2', 'Site3', 'Site4', 'Site5'],
                        ticks: {
                            display: true
                        }
                    },
                    y: {
                        type: 'category',
                        labels: ['BIN1', 'BIN2', 'BIN3', 'BIN4', 'BIN5', 'BIN6', 'BIN7', 'BIN8', 'BIN9', 'BIN10'],
                        offset: true,
                        ticks: {
                            display: true
                        }
                    }
                }
            }
        });
    }

    initSuccessTrends() {
        const ctx = document.getElementById('success-trends-chart');
        if (!ctx) return;

        this.charts.successTrends = new Chart(ctx, {
            type: 'line',
            data: {
                labels: this.generateTimeLabels(),
                datasets: [{
                    label: 'Taux de succès',
                    data: this.generateRandomData(30, 60, 95),
                    borderColor: '#10b981',
                    backgroundColor: 'rgba(16, 185, 129, 0.1)',
                    tension: 0.4,
                    fill: true
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: true }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100
                    }
                }
            }
        });
    }

    initBINPerformance() {
        const ctx = document.getElementById('bin-performance-chart');
        if (!ctx) return;

        this.charts.binPerformance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['424242', '411111', '522222', '433333', '444444'],
                datasets: [{
                    label: 'Succès',
                    data: [450, 380, 320, 280, 250],
                    backgroundColor: '#10b981'
                }, {
                    label: 'Échecs',
                    data: [50, 70, 80, 90, 100],
                    backgroundColor: '#ef4444'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'top' }
                },
                scales: {
                    x: { stacked: true },
                    y: { stacked: true }
                }
            }
        });
    }

    initSiteDistribution() {
        const ctx = document.getElementById('site-distribution-chart');
        if (!ctx) return;

        this.charts.siteDistribution = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Site A', 'Site B', 'Site C', 'Site D', 'Autres'],
                datasets: [{
                    data: [300, 250, 200, 150, 100],
                    backgroundColor: [
                        '#6366f1', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981'
                    ]
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'bottom' }
                }
            }
        });
    }

    initTimeDistribution() {
        const ctx = document.getElementById('time-distribution-chart');
        if (!ctx) return;

        this.charts.timeDistribution = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['0-4h', '4-8h', '8-12h', '12-16h', '16-20h', '20-24h'],
                datasets: [{
                    label: 'Tests',
                    data: [120, 85, 200, 180, 220, 150],
                    backgroundColor: '#6366f1'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }

    initFailureAnalysis() {
        const ctx = document.getElementById('failure-analysis-chart');
        if (!ctx) return;

        this.charts.failureAnalysis = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: ['Timeout', 'Declined', '3DS Failed', 'Invalid Card', 'Network Error', 'Other'],
                datasets: [{
                    label: 'Nombre d\'échecs',
                    data: [45, 38, 25, 15, 12, 8],
                    backgroundColor: '#ef4444'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: 'y',
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }

    updateCharts() {
        // Update charts with real data when available
        Object.values(this.charts).forEach(chart => {
            if (chart) chart.update();
        });
    }

    setupEventListeners() {
        // Time range selector
        document.getElementById('time-range')?.addEventListener('change', (e) => {
            this.timeRange = e.target.value;
            this.loadData();
        });

        // Refresh button
        document.getElementById('refresh-btn')?.addEventListener('click', () => {
            this.loadData();
        });

        // Export button
        document.getElementById('export-report-btn')?.addEventListener('click', () => {
            this.exportReport();
        });

        // Heatmap metric selector
        document.getElementById('heatmap-metric')?.addEventListener('change', (e) => {
            this.updateHeatmapMetric(e.target.value);
        });
    }

    async loadInsights() {
        try {
            const response = await fetch('/api/improvements/analytics/trends?period=' + this.timeRange);
            const result = await response.json();

            if (result.success && result.data.insights) {
                this.displayInsights(result.data.insights);
                this.displayRecommendations(result.data.recommendations);
            }
        } catch (error) {
            console.error('Error loading insights:', error);
        }
    }

    displayInsights(insights) {
        const list = document.getElementById('insights-list');
        if (!list) return;

        list.innerHTML = insights.map(insight => `
            <div class="insight-item">
                <div class="insight-icon">${insight.icon || '💡'}</div>
                <div class="insight-content">
                    <div class="insight-title">${insight.title}</div>
                    <div class="insight-value">${insight.value}</div>
                </div>
            </div>
        `).join('');
    }

    displayRecommendations(recommendations) {
        const list = document.getElementById('recommendations-list');
        if (!list) return;

        list.innerHTML = recommendations.map(rec => `
            <div class="recommendation-item">
                <div class="recommendation-priority ${rec.priority}">${rec.priority}</div>
                <div class="recommendation-content">
                    <div class="recommendation-title">${rec.title}</div>
                    <div class="recommendation-description">${rec.description}</div>
                    <div class="recommendation-impact">Impact: ${rec.impact}</div>
                </div>
            </div>
        `).join('');
    }

    // Utility methods
    generateHeatmapData() {
        const data = [];
        for (let y = 0; y < 10; y++) {
            for (let x = 0; x < 5; x++) {
                data.push({
                    x: `Site${x + 1}`,
                    y: `BIN${y + 1}`,
                    v: Math.floor(Math.random() * 100)
                });
            }
        }
        return data;
    }

    generateTimeLabels() {
        const labels = [];
        const days = parseInt(this.timeRange);
        for (let i = days; i >= 0; i--) {
            const date = new Date();
            date.setDate(date.getDate() - i);
            labels.push(date.toLocaleDateString('fr-FR', { month: 'short', day: 'numeric' }));
        }
        return labels;
    }

    generateRandomData(count, min, max) {
        return Array.from({ length: count }, () =>
            Math.floor(Math.random() * (max - min + 1)) + min
        );
    }

    updateHeatmapMetric(metric) {
        // TODO: Update heatmap with different metric
        console.log('Heatmap metric changed to:', metric);
    }

    exportReport() {
        // TODO: Implement report export
        console.log('Export report clicked');
        alert('Export en cours de développement');
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.analyticsCharts = new AnalyticsCharts();
});
