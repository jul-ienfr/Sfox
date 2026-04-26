/**
 * Section System Monitoring - Surveillance ressources en temps réel
 * CPU, RAM, Disque, Réseau
 */

class SystemMonitoringSection extends SectionBase {
    constructor(container) {
        super(container, 'system-monitoring', {
            autoRefresh: false
        });
        this.isRunning = false;
        this.intervalId = null;
        this.refreshInterval = 5000;
        this.chart = null;
        this.history = {
            cpu: [],
            ram: [],
            labels: []
        };
        this.maxHistoryPoints = 60;
    }

    async init() {
        this.setupControls();
        this.initChart();
        await this.fetchMetrics();
    }

    setupControls() {
        const toggleBtn = document.getElementById('monitoring-toggle');
        const intervalSelect = document.getElementById('monitoring-interval');

        if (toggleBtn) {
            toggleBtn.addEventListener('click', () => this.toggleMonitoring());
        }

        if (intervalSelect) {
            intervalSelect.addEventListener('change', (e) => {
                this.refreshInterval = parseInt(e.target.value);
                if (this.isRunning) {
                    this.stopMonitoring();
                    this.startMonitoring();
                }
            });
        }
    }

    initChart() {
        const canvas = document.getElementById('system-resources-chart');
        if (!canvas || typeof Chart === 'undefined') return;

        const ctx = canvas.getContext('2d');
        
        this.chart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: [],
                datasets: [
                    {
                        label: 'CPU %',
                        data: [],
                        borderColor: '#3b82f6',
                        backgroundColor: 'rgba(59, 130, 246, 0.1)',
                        tension: 0.4,
                        fill: true
                    },
                    {
                        label: 'RAM %',
                        data: [],
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        tension: 0.4,
                        fill: true
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: {
                    duration: 300
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100,
                        grid: {
                            color: 'rgba(128, 128, 128, 0.1)'
                        }
                    },
                    x: {
                        grid: {
                            display: false
                        }
                    }
                },
                plugins: {
                    legend: {
                        position: 'bottom'
                    }
                }
            }
        });
    }

    toggleMonitoring() {
        if (this.isRunning) {
            this.stopMonitoring();
        } else {
            this.startMonitoring();
        }
    }

    startMonitoring() {
        this.isRunning = true;
        const btn = document.getElementById('monitoring-toggle');
        if (btn) {
            btn.innerHTML = '⏸️ Pause';
            btn.classList.remove('btn-primary');
            btn.classList.add('btn-warning');
        }

        this.fetchMetrics();
        this.intervalId = setInterval(() => this.fetchMetrics(), this.refreshInterval);
    }

    stopMonitoring() {
        this.isRunning = false;
        const btn = document.getElementById('monitoring-toggle');
        if (btn) {
            btn.innerHTML = '▶️ Démarrer';
            btn.classList.remove('btn-warning');
            btn.classList.add('btn-primary');
        }

        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
    }

    async fetchMetrics() {
        try {
            // Simuler des métriques (à remplacer par un vrai endpoint API)
            const metrics = await this.getSystemMetrics();
            this.updateDisplay(metrics);
            this.updateChart(metrics);
        } catch (error) {
            console.error('Erreur récupération métriques:', error);
        }
    }

    async getSystemMetrics() {
        // Essayer de récupérer depuis l'API
        try {
            const response = await fetch('/api/system/metrics');
            if (response.ok) {
                return await response.json();
            }
        } catch (e) {
            // API non disponible, utiliser des valeurs simulées
        }

        // Valeurs simulées pour la démo
        return {
            cpu: {
                percent: Math.random() * 40 + 20,
                cores: navigator.hardwareConcurrency || 4,
                freq: 3.2
            },
            ram: {
                used: 8.5 + Math.random() * 2,
                total: 16,
                available: 7.5 - Math.random() * 2,
                cached: 2.1
            },
            disk: {
                used: 245,
                total: 500,
                free: 255,
                io: Math.random() * 100
            },
            network: {
                upload: (Math.random() * 10).toFixed(1) + ' MB/s',
                download: (Math.random() * 50).toFixed(1) + ' MB/s',
                connections: Math.floor(Math.random() * 50 + 10),
                latency: Math.floor(Math.random() * 30 + 5)
            }
        };
    }

    updateDisplay(metrics) {
        // CPU
        this.updateElement('cpu-percent', Math.round(metrics.cpu.percent));
        this.updateElement('cpu-cores', metrics.cpu.cores);
        this.updateElement('cpu-freq', metrics.cpu.freq.toFixed(1));
        this.updateBar('cpu-bar', metrics.cpu.percent);

        // RAM
        this.updateElement('ram-used', metrics.ram.used.toFixed(1));
        this.updateElement('ram-total', metrics.ram.total);
        this.updateElement('ram-available', metrics.ram.available.toFixed(1));
        this.updateElement('ram-cached', metrics.ram.cached.toFixed(1));
        this.updateBar('ram-bar', (metrics.ram.used / metrics.ram.total) * 100);

        // Disque
        this.updateElement('disk-used', metrics.disk.used);
        this.updateElement('disk-total', metrics.disk.total);
        this.updateElement('disk-free', metrics.disk.free);
        this.updateElement('disk-io', metrics.disk.io.toFixed(1));
        this.updateBar('disk-bar', (metrics.disk.used / metrics.disk.total) * 100);

        // Réseau
        this.updateElement('net-upload', metrics.network.upload);
        this.updateElement('net-download', metrics.network.download);
        this.updateElement('net-connections', metrics.network.connections);
        this.updateElement('net-latency', metrics.network.latency);
    }

    updateElement(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    }

    updateBar(id, percent) {
        const bar = document.getElementById(id);
        if (bar) {
            bar.style.width = Math.min(100, percent) + '%';
            
            // Couleur selon le niveau
            if (percent > 90) {
                bar.style.background = 'linear-gradient(90deg, #ef4444, #dc2626)';
            } else if (percent > 70) {
                bar.style.background = 'linear-gradient(90deg, #f59e0b, #d97706)';
            }
        }
    }

    updateChart(metrics) {
        if (!this.chart) return;

        const now = new Date().toLocaleTimeString('fr-FR', { 
            hour: '2-digit', 
            minute: '2-digit',
            second: '2-digit'
        });

        this.history.labels.push(now);
        this.history.cpu.push(metrics.cpu.percent);
        this.history.ram.push((metrics.ram.used / metrics.ram.total) * 100);

        // Limiter l'historique
        if (this.history.labels.length > this.maxHistoryPoints) {
            this.history.labels.shift();
            this.history.cpu.shift();
            this.history.ram.shift();
        }

        this.chart.data.labels = this.history.labels;
        this.chart.data.datasets[0].data = this.history.cpu;
        this.chart.data.datasets[1].data = this.history.ram;
        this.chart.update('none');
    }

    destroy() {
        this.stopMonitoring();
        if (this.chart) {
            this.chart.destroy();
            this.chart = null;
        }
    }
}

// Initialisation automatique
window.systemMonitoring = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('system-monitoring');
    if (container) {
        window.systemMonitoring = new SystemMonitoringSection(container);
    }
});

// Export pour usage externe
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SystemMonitoringSection;
}
