/**
 * Monitoring System Section - Dashboard Integration
 * Surveillance système: CPU, mémoire, réseau, disque
 */

export class MonitoringSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.metrics = {};
        this.history = [];
        this.refreshInterval = null;
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadMetrics();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="monitoring-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📊 Monitoring Système</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="refresh-metrics">
                                <i class="icon-refresh"></i> Rafraîchir
                            </button>
                            <button class="btn-primary" id="toggle-monitoring">
                                <i class="icon-power"></i> <span id="monitoring-status">Désactivé</span>
                            </button>
                        </div>
                    </div>

                    <!-- Real-time Metrics -->
                    <div class="monitoring-grid">
                        <div class="metric-card cpu">
                            <div class="metric-icon">💻</div>
                            <div class="metric-content">
                                <div class="metric-label">CPU</div>
                                <div class="metric-value" id="cpu-value">--%</div>
                                <div class="metric-bar">
                                    <div class="metric-fill" id="cpu-bar"></div>
                                </div>
                            </div>
                        </div>

                        <div class="metric-card memory">
                            <div class="metric-icon">🧠</div>
                            <div class="metric-content">
                                <div class="metric-label">Mémoire</div>
                                <div class="metric-value" id="memory-value">-- / --</div>
                                <div class="metric-bar">
                                    <div class="metric-fill" id="memory-bar"></div>
                                </div>
                            </div>
                        </div>

                        <div class="metric-card disk">
                            <div class="metric-icon">💾</div>
                            <div class="metric-content">
                                <div class="metric-label">Disque</div>
                                <div class="metric-value" id="disk-value">-- / --</div>
                                <div class="metric-bar">
                                    <div class="metric-fill" id="disk-bar"></div>
                                </div>
                            </div>
                        </div>

                        <div class="metric-card network">
                            <div class="metric-icon">🌐</div>
                            <div class="metric-content">
                                <div class="metric-label">Réseau</div>
                                <div class="metric-value" id="network-value">↓-- ↑--</div>
                            </div>
                        </div>
                    </div>

                    <!-- History Chart -->
                    <div class="chart-container">
                        <div class="subsection-header">
                            <h4>📈 Historique (60s)</h4>
                            <select id="chart-metric" class="chart-select">
                                <option value="cpu">CPU</option>
                                <option value="memory">Mémoire</option>
                                <option value="network">Réseau</option>
                            </select>
                        </div>
                        <canvas id="metrics-chart" width="800" height="200"></canvas>
                    </div>

                    <!-- Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration</h4>
                        </div>
                        <form id="monitoring-form" class="form-grid">
                            <div class="form-group">
                                <label>Intervalle de rafraîchissement (secondes)</label>
                                <input type="number" name="refresh_interval" value="5" min="1" max="60">
                            </div>

                            <div class="form-group">
                                <label>Seuil alerte CPU (%)</label>
                                <input type="number" name="cpu_threshold" value="80" min="1" max="100">
                            </div>

                            <div class="form-group">
                                <label>Seuil alerte Mémoire (%)</label>
                                <input type="number" name="memory_threshold" value="85" min="1" max="100">
                            </div>

                            <div class="form-group">
                                <label>Seuil alerte Disque (%)</label>
                                <input type="number" name="disk_threshold" value="90" min="1" max="100">
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_notifications" checked>
                                    Activer les notifications
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_logging" checked>
                                    Activer le logging
                                </label>
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                        </form>
                    </div>

                    <!-- Processes List -->
                    <div class="processes-panel">
                        <div class="subsection-header">
                            <h4>🔧 Processus Camoufox</h4>
                            <button class="btn-secondary" id="refresh-processes">🔄</button>
                        </div>
                        <div class="processes-list" id="processes-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Alerts History -->
                    <div class="alerts-panel">
                        <div class="subsection-header">
                            <h4>🚨 Historique des Alertes</h4>
                            <button class="btn-secondary" id="clear-alerts">🗑️ Vider</button>
                        </div>
                        <div class="alerts-list" id="alerts-list">
                            <div class="empty-state">Aucune alerte</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/monitoring/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
        } catch (error) {
            console.error('Erreur chargement config monitoring:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('monitoring-form');
        Object.keys(this.config).forEach(key => {
            const field = form.elements[key];
            if (field) {
                if (field.type === 'checkbox') {
                    field.checked = this.config[key];
                } else {
                    field.value = this.config[key];
                }
            }
        });
    }

    async loadMetrics() {
        try {
            const response = await fetch('/api/monitoring/metrics');
            const data = await response.json();
            this.metrics = data.metrics || {};
            this.updateMetricsDisplay();
            this.addToHistory();
        } catch (error) {
            console.error('Erreur chargement métriques:', error);
        }
    }

    updateMetricsDisplay() {
        // CPU
        if (this.metrics.cpu) {
            document.getElementById('cpu-value').textContent = this.metrics.cpu.percent + '%';
            document.getElementById('cpu-bar').style.width = this.metrics.cpu.percent + '%';
            document.getElementById('cpu-bar').className = 'metric-fill ' + this.getThresholdClass(this.metrics.cpu.percent, this.config.cpu_threshold || 80);
        }

        // Memory
        if (this.metrics.memory) {
            const usedGB = (this.metrics.memory.used / 1024 / 1024 / 1024).toFixed(1);
            const totalGB = (this.metrics.memory.total / 1024 / 1024 / 1024).toFixed(1);
            document.getElementById('memory-value').textContent = `${usedGB} GB / ${totalGB} GB`;
            document.getElementById('memory-bar').style.width = this.metrics.memory.percent + '%';
            document.getElementById('memory-bar').className = 'metric-fill ' + this.getThresholdClass(this.metrics.memory.percent, this.config.memory_threshold || 85);
        }

        // Disk
        if (this.metrics.disk) {
            const usedGB = (this.metrics.disk.used / 1024 / 1024 / 1024).toFixed(1);
            const totalGB = (this.metrics.disk.total / 1024 / 1024 / 1024).toFixed(1);
            document.getElementById('disk-value').textContent = `${usedGB} GB / ${totalGB} GB`;
            document.getElementById('disk-bar').style.width = this.metrics.disk.percent + '%';
            document.getElementById('disk-bar').className = 'metric-fill ' + this.getThresholdClass(this.metrics.disk.percent, this.config.disk_threshold || 90);
        }

        // Network
        if (this.metrics.network) {
            const downloadSpeed = this.formatBytes(this.metrics.network.download_speed) + '/s';
            const uploadSpeed = this.formatBytes(this.metrics.network.upload_speed) + '/s';
            document.getElementById('network-value').textContent = `↓${downloadSpeed} ↑${uploadSpeed}`;
        }
    }

    getThresholdClass(value, threshold) {
        if (value >= threshold) return 'critical';
        if (value >= threshold * 0.8) return 'warning';
        return 'ok';
    }

    formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i];
    }

    addToHistory() {
        const timestamp = Date.now();
        this.history.push({
            timestamp,
            cpu: this.metrics.cpu?.percent || 0,
            memory: this.metrics.memory?.percent || 0,
            networkDown: this.metrics.network?.download_speed || 0,
            networkUp: this.metrics.network?.upload_speed || 0
        });

        // Keep only last 60 data points (60s if refresh every 1s)
        if (this.history.length > 60) {
            this.history.shift();
        }

        this.updateChart();
    }

    updateChart() {
        const canvas = document.getElementById('metrics-chart');
        const ctx = canvas?.getContext('2d');
        if (!ctx) return;

        const metricType = document.getElementById('chart-metric')?.value || 'cpu';
        
        // Clear canvas
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        // Draw grid
        ctx.strokeStyle = '#e0e0e0';
        ctx.lineWidth = 1;
        for (let i = 0; i <= 4; i++) {
            const y = (canvas.height / 4) * i;
            ctx.beginPath();
            ctx.moveTo(0, y);
            ctx.lineTo(canvas.width, y);
            ctx.stroke();
        }

        // Get data for selected metric
        let data = this.history.map(h => h.cpu);
        let maxValue = 100;

        if (metricType === 'memory') {
            data = this.history.map(h => h.memory);
            maxValue = 100;
        } else if (metricType === 'network') {
            data = this.history.map(h => h.networkDown);
            maxValue = Math.max(...data, 1);
        }

        // Draw chart
        if (data.length > 1) {
            ctx.strokeStyle = '#4CAF50';
            ctx.lineWidth = 2;
            ctx.beginPath();
            
            const stepX = canvas.width / (data.length - 1);
            data.forEach((value, index) => {
                const x = index * stepX;
                const y = canvas.height - (value / maxValue) * canvas.height;
                if (index === 0) {
                    ctx.moveTo(x, y);
                } else {
                    ctx.lineTo(x, y);
                }
            });
            ctx.stroke();
        }
    }

    async loadProcesses() {
        try {
            const response = await fetch('/api/monitoring/processes');
            const data = await response.json();
            this.renderProcesses(data.processes || []);
        } catch (error) {
            console.error('Erreur chargement processus:', error);
        }
    }

    renderProcesses(processes) {
        const list = document.getElementById('processes-list');
        
        if (processes.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun processus actif</div>';
            return;
        }

        list.innerHTML = processes.map(proc => `
            <div class="process-item">
                <div class="process-info">
                    <div class="process-name">${proc.name}</div>
                    <div class="process-pid">PID: ${proc.pid}</div>
                </div>
                <div class="process-resources">
                    <span class="process-cpu">CPU: ${proc.cpu}%</span>
                    <span class="process-memory">Mem: ${proc.memory} MB</span>
                </div>
                <div class="process-actions">
                    <button class="btn-danger btn-sm" data-action="kill" data-pid="${proc.pid}">
                        ⏹️ Arrêter
                    </button>
                </div>
            </div>
        `).join('');
    }

    async loadAlerts() {
        try {
            const response = await fetch('/api/monitoring/alerts');
            const data = await response.json();
            this.renderAlerts(data.alerts || []);
        } catch (error) {
            console.error('Erreur chargement alertes:', error);
        }
    }

    renderAlerts(alerts) {
        const list = document.getElementById('alerts-list');
        
        if (alerts.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune alerte</div>';
            return;
        }

        list.innerHTML = alerts.map(alert => `
            <div class="alert-item ${alert.severity}">
                <div class="alert-icon">${alert.severity === 'critical' ? '🔴' : '🟡'}</div>
                <div class="alert-content">
                    <div class="alert-message">${alert.message}</div>
                    <div class="alert-time">${new Date(alert.timestamp).toLocaleString('fr-FR')}</div>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Toggle monitoring
        document.getElementById('toggle-monitoring')?.addEventListener('click', () => {
            this.toggleMonitoring();
        });

        // Refresh metrics
        document.getElementById('refresh-metrics')?.addEventListener('click', () => {
            this.loadMetrics();
        });

        // Refresh processes
        document.getElementById('refresh-processes')?.addEventListener('click', () => {
            this.loadProcesses();
        });

        // Save config
        document.getElementById('monitoring-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Chart metric change
        document.getElementById('chart-metric')?.addEventListener('change', () => {
            this.updateChart();
        });

        // Clear alerts
        document.getElementById('clear-alerts')?.addEventListener('click', () => {
            this.clearAlerts();
        });

        // Kill process
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action="kill"]');
            if (action) {
                const pid = action.dataset.pid;
                this.killProcess(pid);
            }
        });
    }

    async toggleMonitoring() {
        const btn = document.getElementById('toggle-monitoring');
        const status = document.getElementById('monitoring-status');
        const isActive = status.textContent === 'Activé';

        try {
            const response = await fetch('/api/monitoring/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                status.textContent = isActive ? 'Désactivé' : 'Activé';
                this.showToast(`Monitoring ${isActive ? 'désactivé' : 'activé'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle monitoring:', error);
            this.showToast('Erreur lors du changement d\'état', 'error');
        }
    }

    async saveConfig() {
        const form = document.getElementById('monitoring-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        try {
            const response = await fetch('/api/monitoring/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });

            if (response.ok) {
                this.config = config;
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async killProcess(pid) {
        if (!confirm(`Terminer le processus ${pid} ?`)) return;

        try {
            const response = await fetch(`/api/monitoring/processes/${pid}/kill`, {
                method: 'POST'
            });

            if (response.ok) {
                this.showToast('Processus terminé', 'success');
                await this.loadProcesses();
            }
        } catch (error) {
            console.error('Erreur kill process:', error);
            this.showToast('Erreur terminaison processus', 'error');
        }
    }

    async clearAlerts() {
        try {
            const response = await fetch('/api/monitoring/alerts/clear', {
                method: 'POST'
            });

            if (response.ok) {
                this.renderAlerts([]);
                this.showToast('Alertes vidées', 'success');
            }
        } catch (error) {
            console.error('Erreur clear alerts:', error);
        }
    }

    startAutoRefresh() {
        const interval = (this.config.refresh_interval || 5) * 1000;
        this.refreshInterval = setInterval(() => {
            this.loadMetrics();
        }, interval);

        // Also load processes and alerts periodically (less frequent)
        setInterval(() => {
            this.loadProcesses();
            this.loadAlerts();
        }, 15000);
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

window.MonitoringSection = MonitoringSection;
