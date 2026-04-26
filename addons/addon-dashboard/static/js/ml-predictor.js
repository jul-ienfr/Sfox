/**
 * ML Predictor - JavaScript
 * Interface ML pour prédictions
 */

class MLPredictor {
    constructor() {
        this.stats = {};
        this.charts = {};

        this.init();
    }

    async init() {
        console.log('🤖 Initializing ML Predictor');

        await this.loadStats();
        this.initCharts();
        this.setupEventListeners();

        console.log('✅ ML Predictor initialized');
    }

    async loadStats() {
        try {
            const response = await fetch('/api/improvements/ml/stats');
            const result = await response.json();

            if (result.success) {
                this.stats = result.data;
                this.updateStats();
            }
        } catch (error) {
            console.error('Error loading ML stats:', error);
        }
    }

    updateStats() {
        document.getElementById('ml-accuracy').textContent =
            this.stats.accuracy ? `${(this.stats.accuracy * 100).toFixed(2)}%` : '--';
        document.getElementById('total-predictions').textContent = this.stats.total_predictions || 0;
        document.getElementById('training-samples').textContent = this.stats.training_samples || 0;
        document.getElementById('model-version').textContent = this.stats.model_version || '--';
    }

    initCharts() {
        // Performance chart
        const perfCtx = document.getElementById('model-performance-chart');
        if (perfCtx) {
            this.charts.performance = new Chart(perfCtx, {
                type: 'line',
                data: {
                    labels: ['V1', 'V2', 'V3', 'V4', 'V5'],
                    datasets: [{
                        label: 'Précision',
                        data: [0.75, 0.82, 0.87, 0.91, 0.94],
                        borderColor: '#6366f1',
                        backgroundColor: 'rgba(99, 102, 241, 0.1)',
                        tension: 0.4
                    }, {
                        label: 'F1-Score',
                        data: [0.72, 0.79, 0.85, 0.89, 0.92],
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        tension: 0.4
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    scales: {
                        y: {
                            beginAtZero: true,
                            max: 1
                        }
                    }
                }
            });
        }

        // Feature importance chart
        const featCtx = document.getElementById('feature-importance-chart');
        if (featCtx) {
            this.charts.features = new Chart(featCtx, {
                type: 'bar',
                data: {
                    labels: ['BIN', 'Pays', 'Type Carte', 'Site', 'Heure'],
                    datasets: [{
                        label: 'Importance',
                        data: [0.35, 0.25, 0.20, 0.15, 0.05],
                        backgroundColor: '#6366f1'
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    indexAxis: 'y',
                    scales: {
                        x: {
                            beginAtZero: true,
                            max: 1
                        }
                    }
                }
            });
        }
    }

    setupEventListeners() {
        // Prediction form
        document.getElementById('prediction-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.makePrediction();
        });

        // Train model button
        document.getElementById('train-model-btn')?.addEventListener('click', () => {
            this.showTrainModal();
        });

        // Refresh button
        document.getElementById('refresh-btn')?.addEventListener('click', () => {
            this.loadStats();
            this.loadInsights();
        });
    }

    async makePrediction() {
        const cardData = {
            bin: document.getElementById('pred-bin').value,
            country: document.getElementById('pred-country').value,
            card_type: document.getElementById('pred-card-type').value,
            site: document.getElementById('pred-site').value
        };

        try {
            const response = await fetch('/api/improvements/ml/predict', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(cardData)
            });

            const result = await response.json();

            if (result.success) {
                this.displayPrediction(result.data);
            } else {
                this.showNotification(`Erreur: ${result.error}`, 'error');
            }
        } catch (error) {
            console.error('Error making prediction:', error);
            this.showNotification('Erreur lors de la prédiction', 'error');
        }
    }

    displayPrediction(prediction) {
        const resultDiv = document.getElementById('prediction-result');
        resultDiv.style.display = 'block';

        document.getElementById('pred-probability').textContent =
            `${(prediction.probability * 100).toFixed(1)}%`;
        document.getElementById('pred-confidence').textContent =
            `${(prediction.confidence * 100).toFixed(1)}%`;
        document.getElementById('pred-recommendation').textContent = prediction.recommendation;

        // Update gauge chart
        this.updateGauge(prediction.probability);
    }

    updateGauge(value) {
        const gaugeCtx = document.getElementById('prediction-gauge');
        if (!gaugeCtx) return;

        if (this.charts.gauge) {
            this.charts.gauge.destroy();
        }

        this.charts.gauge = new Chart(gaugeCtx, {
            type: 'doughnut',
            data: {
                datasets: [{
                    data: [value * 100, (1 - value) * 100],
                    backgroundColor: [
                        value > 0.7 ? '#10b981' : value > 0.4 ? '#f59e0b' : '#ef4444',
                        '#e5e7eb'
                    ],
                    borderWidth: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                circumference: 180,
                rotation: 270,
                cutout: '75%',
                plugins: {
                    legend: { display: false },
                    tooltip: { enabled: false }
                }
            }
        });
    }

    async loadInsights() {
        try {
            const response = await fetch('/api/improvements/ml/insights');
            const result = await response.json();

            if (result.success) {
                this.displayInsights(result.data);
            }
        } catch (error) {
            console.error('Error loading insights:', error);
        }
    }

    displayInsights(insights) {
        const insightsDiv = document.getElementById('ml-insights');
        insightsDiv.innerHTML = insights.map(insight => `
            <div class="insight-item">
                <div class="insight-icon">${insight.icon || '💡'}</div>
                <div class="insight-content">
                    <div class="insight-title">${insight.title}</div>
                    <div class="insight-description">${insight.description}</div>
                </div>
            </div>
        `).join('');
    }

    showTrainModal() {
        // TODO: Implement training modal
        console.log('Train model clicked');
    }

    showNotification(message, type) {
        console.log(`[${type}] ${message}`);
        alert(message);
    }
}

// Initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.mlPredictor = new MLPredictor();
});
