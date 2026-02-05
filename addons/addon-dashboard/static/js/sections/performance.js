/**
 * Performance Monitor Section - Dashboard Integration
 * Surveillance des performances: temps de réponse,成功率, bottlenecks
 */

export class PerformanceSection {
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
        await this.loadBenchmarks();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="performance-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>⚡ Performance Monitor</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="run-benchmark">
                                <i class="icon-speed"></i> Nouveau Benchmark
                            </button>
                            <button class="btn-primary" id="toggle-monitoring">
                                <i class="icon-power"></i> <span id="monitoring-status">Désactivé</span>
                            </button>
                        </div>
                    </div>

                    <!-- Performance Overview -->
                    <div class="performance-grid">
                        <div class="perf-card response-time">
                            <div class="perf-icon">⏱️</div>
                            <div class="perf-content">
                                <div class="perf-label">Temps de Réponse</div>
                                <div class="perf-value" id="response-time">-- ms</div>
                                <div class="perf-trend" id="response-trend">--</div>
                            </div>
                        </div>

                        <div class="perf-card success-rate">
                            <div class="perf-icon">✅</div>
                            <div class="perf-content">
                                <div class="perf-label">Taux de Succès</div>
                                <div class="perf-value" id="success-rate">--%</div>
                                <div class="perf-trend" id="success-trend">--</div>
                            </div>
                        </div>

                        <div class="perf-card throughput">
                            <div class="perf-icon">🚀</div>
                            <div class="perf-content">
                                <div class="perf-label">Débit</div>
                                <div class="perf-value" id="throughput">-- op/min</div>
                                <div class="perf-trend" id="throughput-trend">--</div>
                            </div>
                        </div>

                        <div class="perf-card errors">
                            <div class="perf-icon">❌</div>
                            <div class="perf-content">
                                <div class="perf-label">Erreurs</div>
                                <div class="perf-value" id="error-count">--</div>
                                <div class="perf-trend" id="error-trend">--</div>
                            </div>
                        </div>
                    </div>

                    <!-- Performance Charts -->
                    <div class="charts-container">
                        <div class="chart-wrapper">
                            <div class="subsection-header">
                                <h4>📈 Temps de Réponse (60s)</h4>
                            </div>
                            <canvas id="response-chart" width="800" height="200"></canvas>
                        </div>

                        <div class="chart-wrapper">
                            <div class="subsection-header">
                                <h4>📊 Distribution des Temps</h4>
                            </div>
                            <div class="distribution-chart" id="distribution-chart">
                                <div class="dist-bar-container">
                                    <div class="dist-bar" data-range="0-100" style="width: 0%">
                                        <span class="dist-label">0-100ms</span>
                                        <span class="dist-value">0%</span>
                                    </div>
                                    <div class="dist-bar" data-range="100-500" style="width: 0%">
                                        <span class="dist-label">100-500ms</span>
                                        <span class="dist-value">0%</span>
                                    </div>
                                    <div class="dist-bar" data-range="500-1000" style="width: 0%">
                                        <span class="dist-label">500ms-1s</span>
                                        <span class="dist-value">0%</span>
                                    </div>
                                    <div class="dist-bar" data-range="1000+" style="width: 0%">
                                        <span class="dist-label">>1s</span>
                                        <span class="dist-value">0%</span>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>

                    <!-- Configuration -->
                    <div class="config-panel">
                        <div class="subsection-header">
                            <h4>⚙️ Configuration</h4>
                        </div>
                        <form id="performance-form" class="form-grid">
                            <div class="form-group">
                                <label>Intervalle de mesure (ms)</label>
                                <input type="number" name="measure_interval" value="1000" min="100" max="60000">
                            </div>

                            <div class="form-group">
                                <label>Seuil alerte lente (ms)</label>
                                <input type="number" name="slow_threshold" value="3000" min="500" max="30000">
                            </div>

                            <div class="form-group">
                                <label>Seuil alerte succès (%)</label>
                                <input type="number" name="success_threshold" value="90" min="1" max="100">
                            </div>

                            <div class="form-group">
                                <label>Historique (points)</label>
                                <input type="number" name="history_size" value="60" min="10" max="1000">
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_profiling" checked>
                                    Profiling automatique
                                </label>
                            </div>

                            <div class="form-group">
                                <label>
                                    <input type="checkbox" name="enable_alerts" checked>
                                    Alertes performance
                                </label>
                            </div>

                            <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                        </form>
                    </div>

                    <!-- Bottlenecks Detection -->
                    <div class="bottlenecks-panel">
                        <div class="subsection-header">
                            <h4>🔍 Goulots d'Étranglement</h4>
                            <button class="btn-secondary" id="analyze-bottlenecks">🔬 Analyser</button>
                        </div>
                        <div class="bottlenecks-list" id="bottlenecks-list">
                            <div class="empty-state">Cliquez sur analyser pour détecter les goulots</div>
                        </div>
                    </div>

                    <!-- Benchmarks -->
                    <div class="benchmarks-panel">
                        <div class="subsection-header">
                            <h4>🏆 Benchmarks</h4>
                            <button class="btn-secondary" id="refresh-benchmarks">🔄</button>
                        </div>
                        <div class="benchmarks-list" id="benchmarks-list">
                            <div class="loading">Chargement...</div>
                        </div>
                    </div>

                    <!-- Performance Tips -->
                    <div class="tips-panel">
                        <div class="subsection-header">
                            <h4>💡 Recommandations</h4>
                        </div>
                        <div class="tips-list" id="tips-list">
                            <div class="empty-state">Aucune recommandation pour le moment</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/performance/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
            this.updateMonitoringStatus();
        } catch (error) {
            console.error('Erreur chargement config performance:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('performance-form');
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

    updateMonitoringStatus() {
        const status = document.getElementById('monitoring-status');
        if (status) {
            status.textContent = this.config.active ? 'Activé' : 'Désactivé';
        }
    }

    async loadMetrics() {
        try {
            const response = await fetch('/api/performance/metrics');
            const data = await response.json();
            this.metrics = data.metrics || {};
            this.updateMetricsDisplay();
            this.addToHistory();
        } catch (error) {
            console.error('Erreur chargement métriques:', error);
        }
    }

    updateMetricsDisplay() {
        // Response time
        if (this.metrics.response_time !== undefined) {
            const responseTime = Math.round(this.metrics.response_time);
            document.getElementById('response-time').textContent = responseTime + ' ms';
            document.getElementById('response-time').className = 'perf-value ' + 
                this.getResponseClass(responseTime, this.config.slow_threshold || 3000);
        }

        // Success rate
        if (this.metrics.success_rate !== undefined) {
            const rate = Math.round(this.metrics.success_rate);
            document.getElementById('success-rate').textContent = rate + '%';
            document.getElementById('success-rate').className = 'perf-value ' + 
                this.getSuccessClass(rate, this.config.success_threshold || 90);
        }

        // Throughput
        if (this.metrics.throughput !== undefined) {
            document.getElementById('throughput').textContent = this.metrics.throughput + ' op/min';
        }

        // Errors
        if (this.metrics.error_count !== undefined) {
            document.getElementById('error-count').textContent = this.metrics.error_count;
            document.getElementById('error-count').className = 'perf-value ' + 
                (this.metrics.error_count > 0 ? 'warning' : '');
        }

        // Update trends
        this.updateTrends();
    }

    getResponseClass(value, threshold) {
        if (value >= threshold * 2) return 'critical';
        if (value >= threshold) return 'warning';
        return 'ok';
    }

    getSuccessClass(value, threshold) {
        if (value < threshold * 0.5) return 'critical';
        if (value < threshold) return 'warning';
        return 'ok';
    }

    updateTrends() {
        if (this.history.length < 2) return;

        const last = this.history[this.history.length - 1];
        const prev = this.history[this.history.length - 2];

        // Response time trend
        const respTrend = this.calcTrend(prev.response_time, last.response_time);
        document.getElementById('response-trend').innerHTML = this.formatTrend(respTrend);

        // Success rate trend
        const successTrend = this.calcTrend(prev.success_rate, last.success_rate);
        document.getElementById('success-trend').innerHTML = this.formatTrend(successTrend, true);
    }

    calcTrend(prev, current) {
        if (prev === undefined || current === undefined) return null;
        const change = ((current - prev) / prev) * 100;
        return Math.round(change * 10) / 10;
    }

    formatTrend(value, higherIsBetter = false) {
        if (value === null) return '--';
        const isGood = higherIsBetter ? value > 0 : value < 0;
        const icon = value > 0 ? '📈' : value < 0 ? '📉' : '➡️';
        const className = isGood ? 'trend-good' : !isGood && value !== 0 ? 'trend-bad' : 'trend-neutral';
        return `<span class="${className}">${icon} ${value > 0 ? '+' : ''}${value}%</span>`;
    }

    addToHistory() {
        const timestamp = Date.now();
        this.history.push({
            timestamp,
            response_time: this.metrics.response_time || 0,
            success_rate: this.metrics.success_rate || 0,
            throughput: this.metrics.throughput || 0,
            error_count: this.metrics.error_count || 0
        });

        const maxSize = this.config.history_size || 60;
        if (this.history.length > maxSize) {
            this.history.shift();
        }

        this.updateChart();
        this.updateDistribution();
    }

    updateChart() {
        const canvas = document.getElementById('response-chart');
        const ctx = canvas?.getContext('2d');
        if (!ctx) return;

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

        if (this.history.length > 1) {
            const data = this.history.map(h => h.response_time);
            const maxVal = Math.max(...data, 100);

            // Draw area fill
            const stepX = canvas.width / (data.length - 1);
            
            ctx.fillStyle = 'rgba(76, 175, 80, 0.1)';
            ctx.beginPath();
            ctx.moveTo(0, canvas.height);
            data.forEach((value, index) => {
                const x = index * stepX;
                const y = canvas.height - (value / maxVal) * canvas.height;
                ctx.lineTo(x, y);
            });
            ctx.lineTo(canvas.width, canvas.height);
            ctx.closePath();
            ctx.fill();

            // Draw line
            ctx.strokeStyle = '#4CAF50';
            ctx.lineWidth = 2;
            ctx.beginPath();
            data.forEach((value, index) => {
                const x = index * stepX;
                const y = canvas.height - (value / maxVal) * canvas.height;
                if (index === 0) {
                    ctx.moveTo(x, y);
                } else {
                    ctx.lineTo(x, y);
                }
            });
            ctx.stroke();
        }
    }

    updateDistribution() {
        const ranges = [
            { min: 0, max: 100, key: '0-100' },
            { min: 100, max: 500, key: '100-500' },
            { min: 500, max: 1000, key: '500-1000' },
            { min: 1000, max: Infinity, key: '1000+' }
        ];

        const distribution = [0, 0, 0, 0];
        this.history.forEach(h => {
            const time = h.response_time;
            ranges.forEach((r, i) => {
                if (time >= r.min && time < r.max) {
                    distribution[i]++;
                }
            });
        });

        const total = this.history.length || 1;
        distribution.forEach((count, i) => {
            const percentage = Math.round((count / total) * 100);
            const bar = document.querySelector(`.dist-bar[data-range="${ranges[i].key}"]`);
            if (bar) {
                bar.style.width = percentage + '%';
                bar.querySelector('.dist-value').textContent = percentage + '%';
            }
        });
    }

    async loadBenchmarks() {
        try {
            const response = await fetch('/api/performance/benchmarks');
            const data = await response.json();
            this.renderBenchmarks(data.benchmarks || []);
        } catch (error) {
            console.error('Erreur chargement benchmarks:', error);
        }
    }

    renderBenchmarks(benchmarks) {
        const list = document.getElementById('benchmarks-list');

        if (benchmarks.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun benchmark disponible</div>';
            return;
        }

        list.innerHTML = benchmarks.map(bm => `
            <div class="benchmark-item">
                <div class="benchmark-info">
                    <div class="benchmark-name">${bm.name}</div>
                    <div class="benchmark-date">${new Date(bm.date).toLocaleString('fr-FR')}</div>
                </div>
                <div class="benchmark-results">
                    <div class="benchmark-result">
                        <span class="result-label">Moyenne:</span>
                        <span class="result-value">${bm.avg_time} ms</span>
                    </div>
                    <div class="benchmark-result">
                        <span class="result-label">Min:</span>
                        <span class="result-value">${bm.min_time} ms</span>
                    </div>
                    <div class="benchmark-result">
                        <span class="result-label">Max:</span>
                        <span class="result-value">${bm.max_time} ms</span>
                    </div>
                    <div class="benchmark-result">
                        <span class="result-label">P95:</span>
                        <span class="result-value">${bm.p95_time} ms</span>
                    </div>
                </div>
                <div class="benchmark-score">
                    <span class="score-badge ${bm.score_class || 'neutral'}">${bm.score || 'N/A'}</span>
                </div>
            </div>
        `).join('');
    }

    async analyzeBottlenecks() {
        try {
            const response = await fetch('/api/performance/analyze', { method: 'POST' });
            const data = await response.json();
            this.renderBottlenecks(data.bottlenecks || []);
            this.renderTips(data.tips || []);
        } catch (error) {
            console.error('Erreur analyse bottlenecks:', error);
        }
    }

    renderBottlenecks(bottlenecks) {
        const list = document.getElementById('bottlenecks-list');

        if (bottlenecks.length === 0) {
            list.innerHTML = '<div class="empty-state">✅ Aucun goulot d\'étranglement détecté</div>';
            return;
        }

        list.innerHTML = bottlenecks.map(bn => `
            <div class="bottleneck-item ${bn.severity}">
                <div class="bn-icon">${bn.severity === 'high' ? '🔴' : bn.severity === 'medium' ? '🟡' : '🟢'}</div>
                <div class="bn-content">
                    <div class="bn-title">${bn.title}</div>
                    <div class="bn-description">${bn.description}</div>
                    <div class="bn-impact">Impact: ${bn.impact}</div>
                </div>
                <div class="bn-actions">
                    ${bn.suggestion ? `<button class="btn-secondary btn-sm" data-suggestion="${bn.suggestion}">💡 Voir solution</button>` : ''}
                </div>
            </div>
        `).join('');
    }

    renderTips(tips) {
        const list = document.getElementById('tips-list');

        if (tips.length === 0) {
            list.innerHTML = '<div class="empty-state">✅ Tout semble optimisé</div>';
            return;
        }

        list.innerHTML = tips.map(tip => `
            <div class="tip-item">
                <div class="tip-icon">💡</div>
                <div class="tip-content">
                    <div class="tip-title">${tip.title}</div>
                    <div class="tip-description">${tip.description}</div>
                </div>
                <div class="tip-priority">
                    <span class="priority-badge ${tip.priority}">${tip.priority}</span>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Toggle monitoring
        document.getElementById('toggle-monitoring')?.addEventListener('click', () => {
            this.toggleMonitoring();
        });

        // Run benchmark
        document.getElementById('run-benchmark')?.addEventListener('click', () => {
            this.runBenchmark();
        });

        // Refresh benchmarks
        document.getElementById('refresh-benchmarks')?.addEventListener('click', () => {
            this.loadBenchmarks();
        });

        // Analyze bottlenecks
        document.getElementById('analyze-bottlenecks')?.addEventListener('click', () => {
            this.analyzeBottlenecks();
        });

        // Save config
        document.getElementById('performance-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });
    }

    async toggleMonitoring() {
        const isActive = this.config.active;

        try {
            const response = await fetch('/api/performance/toggle', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ active: !isActive })
            });

            if (response.ok) {
                this.config.active = !isActive;
                this.updateMonitoringStatus();
                this.showToast(`Monitoring ${isActive ? 'désactivé' : 'activé'}`, 'success');
            }
        } catch (error) {
            console.error('Erreur toggle monitoring:', error);
        }
    }

    async runBenchmark() {
        if (!confirm('Lancer un benchmark complet ? Cela peut prendre quelques minutes.')) return;

        const btn = document.getElementById('run-benchmark');
        btn.disabled = true;
        btn.innerHTML = '<i class="icon-spinner"></i> En cours...';

        try {
            const response = await fetch('/api/performance/benchmark', { method: 'POST' });
            const data = await response.json();
            
            if (response.ok) {
                this.showToast('Benchmark terminé', 'success');
                await this.loadBenchmarks();
            } else {
                this.showToast('Erreur benchmark', 'error');
            }
        } catch (error) {
            console.error('Erreur benchmark:', error);
            this.showToast('Erreur benchmark', 'error');
        } finally {
            btn.disabled = false;
            btn.innerHTML = '<i class="icon-speed"></i> Nouveau Benchmark';
        }
    }

    async saveConfig() {
        const form = document.getElementById('performance-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);

        try {
            const response = await fetch('/api/performance/config', {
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

    startAutoRefresh() {
        const interval = this.config.measure_interval || 1000;
        this.refreshInterval = setInterval(() => {
            this.loadMetrics();
        }, interval);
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

window.PerformanceSection = PerformanceSection;
