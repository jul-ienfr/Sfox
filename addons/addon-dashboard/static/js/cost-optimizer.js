/**
 * Cost Optimizer - JavaScript
 */

class CostOptimizer {
    constructor() {
        this.charts = {};
        this.init();
    }

    async init() {
        console.log('💰 Initializing Cost Optimizer');
        await this.loadData();
        this.initCharts();
        this.setupEventListeners();
    }

    async loadData() {
        try {
            const response = await fetch('/api/improvements/cost/analysis');
            const result = await response.json();
            if (result.success) {
                this.updateOverview(result.data);
            }
        } catch (error) {
            console.error('Error loading cost data:', error);
        }
    }

    updateOverview(data) {
        document.getElementById('total-cost').textContent = `$${(data.total_cost || 0).toFixed(2)}`;
        document.getElementById('daily-cost').textContent = `$${(data.daily_cost || 0).toFixed(2)}`;
        document.getElementById('potential-savings').textContent = `$${(data.savings || 0).toFixed(2)}`;
        document.getElementById('roi-value').textContent = data.roi ? `${(data.roi * 100).toFixed(1)}%` : '--';
    }

    initCharts() {
        // Cost trends chart
        const trendsCtx = document.getElementById('cost-trends-chart');
        if (trendsCtx) {
            this.charts.trends = new Chart(trendsCtx, {
                type: 'line',
                data: {
                    labels: this.generateDates(30),
                    datasets: [{
                        label: 'Coût quotidien',
                        data: this.generateRandomData(30, 50, 150),
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        tension: 0.4,
                        fill: true
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false
                }
            });
        }

        // Cost breakdown chart
        const breakdownCtx = document.getElementById('cost-breakdown-chart');
        if (breakdownCtx) {
            this.charts.breakdown = new Chart(breakdownCtx, {
                type: 'doughnut',
                data: {
                    labels: ['Proxies', 'Serveurs', 'Stockage', 'Bande passante', 'Autres'],
                    datasets: [{
                        data: [450, 320, 180, 150, 100],
                        backgroundColor: ['#6366f1', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981']
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false
                }
            });
        }
    }

    setupEventListeners() {
        document.getElementById('refresh-btn')?.addEventListener('click', () => this.loadData());
        document.getElementById('optimize-btn')?.addEventListener('click', () => this.optimize());
    }

    async optimize() {
        console.log('Optimizing costs...');
        alert('Optimisation en cours...');
    }

    generateDates(days) {
        return Array.from({ length: days }, (_, i) => {
            const date = new Date();
            date.setDate(date.getDate() - (days - i - 1));
            return date.toLocaleDateString('fr-FR', { month: 'short', day: 'numeric' });
        });
    }

    generateRandomData(count, min, max) {
        return Array.from({ length: count }, () =>
            Math.floor(Math.random() * (max - min + 1)) + min
        );
    }
}

document.addEventListener('DOMContentLoaded', () => {
    window.costOptimizer = new CostOptimizer();
});
