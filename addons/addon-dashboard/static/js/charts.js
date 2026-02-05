/**
 * Charts Component
 * Graphiques pour Analytics avec Chart.js
 */

class ChartsManager {
    constructor() {
        this.charts = new Map();
        this.chartColors = {
            success: '#10b981',
            failure: '#ef4444',
            running: '#3b82f6',
            pending: '#f59e0b',
            primary: '#6366f1',
            secondary: '#8b5cf6'
        };
    }

    /**
     * Créer un graphique de ligne pour l'évolution des runs
     */
    createRunsChart(canvasId, data) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        // Détruire l'ancien graphique si existe
        if (this.charts.has(canvasId)) {
            this.charts.get(canvasId).destroy();
        }

        const ctx = canvas.getContext('2d');
        
        // Préparer les données
        const labels = data.map(run => {
            const date = new Date(run.started_at);
            return date.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit' });
        });
        
        const successData = data.map(run => run.status === 'success' ? 1 : 0);
        const failureData = data.map(run => run.status === 'failure' ? 1 : 0);

        const chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Succès',
                        data: successData,
                        borderColor: this.chartColors.success,
                        backgroundColor: this.chartColors.success + '20',
                        fill: true,
                        tension: 0.4
                    },
                    {
                        label: 'Échecs',
                        data: failureData,
                        borderColor: this.chartColors.failure,
                        backgroundColor: this.chartColors.failure + '20',
                        fill: true,
                        tension: 0.4
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            color: '#6b7280'
                        }
                    },
                    tooltip: {
                        mode: 'index',
                        intersect: false
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            color: '#6b7280'
                        },
                        grid: {
                            color: '#e5e7eb'
                        }
                    },
                    x: {
                        ticks: {
                            color: '#6b7280'
                        },
                        grid: {
                            display: false
                        }
                    }
                }
            }
        });

        this.charts.set(canvasId, chart);
        return chart;
    }

    /**
     * Créer un graphique circulaire pour la répartition des statuts
     */
    createStatusChart(canvasId, stats) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        if (this.charts.has(canvasId)) {
            this.charts.get(canvasId).destroy();
        }

        const ctx = canvas.getContext('2d');
        
        const data = {
            labels: ['Succès', 'Échecs', 'En cours', 'En attente'],
            datasets: [{
                data: [
                    stats.success_count || 0,
                    stats.failure_count || 0,
                    stats.running_count || 0,
                    stats.pending_count || 0
                ],
                backgroundColor: [
                    this.chartColors.success,
                    this.chartColors.failure,
                    this.chartColors.running,
                    this.chartColors.pending
                ],
                borderWidth: 0
            }]
        };

        const chart = new Chart(ctx, {
            type: 'doughnut',
            data: data,
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'bottom',
                        labels: {
                            color: '#6b7280',
                            padding: 15
                        }
                    }
                },
                cutout: '60%'
            }
        });

        this.charts.set(canvasId, chart);
        return chart;
    }

    /**
     * Créer un graphique à barres pour les runs par profil
     */
    createProfileChart(canvasId, runs) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        if (this.charts.has(canvasId)) {
            this.charts.get(canvasId).destroy();
        }

        const ctx = canvas.getContext('2d');
        
        // Grouper par profil
        const profileCounts = {};
        runs.forEach(run => {
            const profile = run.profile || 'Inconnu';
            if (!profileCounts[profile]) {
                profileCounts[profile] = { success: 0, failure: 0 };
            }
            if (run.status === 'success') {
                profileCounts[profile].success++;
            } else if (run.status === 'failure') {
                profileCounts[profile].failure++;
            }
        });

        const labels = Object.keys(profileCounts);
        const successData = labels.map(p => profileCounts[p].success);
        const failureData = labels.map(p => profileCounts[p].failure);

        const chart = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Succès',
                        data: successData,
                        backgroundColor: this.chartColors.success
                    },
                    {
                        label: 'Échecs',
                        data: failureData,
                        backgroundColor: this.chartColors.failure
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            color: '#6b7280'
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            color: '#6b7280'
                        },
                        grid: {
                            color: '#e5e7eb'
                        }
                    },
                    x: {
                        ticks: {
                            color: '#6b7280'
                        },
                        grid: {
                            display: false
                        }
                    }
                }
            }
        });

        this.charts.set(canvasId, chart);
        return chart;
    }

    /**
     * Créer un graphique de tendance temporelle
     */
    createTrendChart(canvasId, runs) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        if (this.charts.has(canvasId)) {
            this.charts.get(canvasId).destroy();
        }

        const ctx = canvas.getContext('2d');
        
        // Grouper par jour
        const dailyStats = {};
        runs.forEach(run => {
            const date = new Date(run.started_at);
            const day = date.toLocaleDateString('fr-FR');
            if (!dailyStats[day]) {
                dailyStats[day] = { success: 0, failure: 0, total: 0 };
            }
            dailyStats[day].total++;
            if (run.status === 'success') {
                dailyStats[day].success++;
            } else if (run.status === 'failure') {
                dailyStats[day].failure++;
            }
        });

        const labels = Object.keys(dailyStats).sort();
        const successRate = labels.map(day => {
            const stats = dailyStats[day];
            return stats.total > 0 ? (stats.success / stats.total * 100).toFixed(1) : 0;
        });

        const chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Taux de réussite (%)',
                    data: successRate,
                    borderColor: this.chartColors.primary,
                    backgroundColor: this.chartColors.primary + '20',
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            color: '#6b7280'
                        }
                    }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: {
                            color: '#6b7280',
                            callback: value => value + '%'
                        },
                        grid: {
                            color: '#e5e7eb'
                        }
                    },
                    x: {
                        ticks: {
                            color: '#6b7280'
                        },
                        grid: {
                            display: false
                        }
                    }
                }
            }
        });

        this.charts.set(canvasId, chart);
        return chart;
    }

    /**
     * Détruire tous les graphiques
     */
    destroyAll() {
        this.charts.forEach(chart => chart.destroy());
        this.charts.clear();
    }

    /**
     * Mettre à jour les couleurs pour le thème dark
     */
    updateTheme(isDark) {
        const textColor = isDark ? '#9ca3af' : '#6b7280';
        const gridColor = isDark ? '#374151' : '#e5e7eb';

        this.charts.forEach(chart => {
            if (chart.options.scales.y) {
                chart.options.scales.y.ticks.color = textColor;
                chart.options.scales.y.grid.color = gridColor;
            }
            if (chart.options.scales.x) {
                chart.options.scales.x.ticks.color = textColor;
            }
            if (chart.options.plugins.legend) {
                chart.options.plugins.legend.labels.color = textColor;
            }
            chart.update();
        });
    }
}

// Export global
window.ChartsManager = ChartsManager;
