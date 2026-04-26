/**
 * Realtime Section - Données en temps réel
 * Affichage des métriques live du système
 */

class RealtimeSection extends SectionBase {
    constructor(container) {
        super(container, 'realtime', {
            autoRefresh: true,
            refreshInterval: 3000
        });
        
        this.metrics = {
            cpu: 0,
            memory: 0,
            disk: 0,
            network: { in: 0, out: 0 },
            activeProcesses: 0,
            activeConnections: 0
        };
        this.history = {
            cpu: [],
            memory: [],
            network: []
        };
        this.maxHistoryPoints = 30;
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/system/info');
            if (response) {
                this.metrics.cpu = response.cpu_percent || 0;
                this.metrics.memory = response.memory_percent || 0;
                this.metrics.disk = response.disk_percent || 0;
                this.metrics.activeProcesses = response.processes?.length || 0;
            }
            
            // Mettre à jour l'historique
            this.updateHistory();
        } catch (error) {
            console.warn('Impossible de charger les métriques temps réel:', error);
        }
    }

    updateHistory() {
        // CPU history
        this.history.cpu.push(this.metrics.cpu);
        if (this.history.cpu.length > this.maxHistoryPoints) {
            this.history.cpu.shift();
        }
        
        // Memory history
        this.history.memory.push(this.metrics.memory);
        if (this.history.memory.length > this.maxHistoryPoints) {
            this.history.memory.shift();
        }
        
        // Network history
        this.history.network.push(this.metrics.network.in + this.metrics.network.out);
        if (this.history.network.length > this.maxHistoryPoints) {
            this.history.network.shift();
        }
    }

    renderContent() {
        return `
            <div class="realtime-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>⚡ Données en temps réel</h3>
                        <div class="header-actions">
                            <span class="status-indicator" id="realtime-status">
                                <span class="status-dot"></span>
                                <span class="status-text">En ligne</span>
                            </span>
                            <button class="btn-secondary" id="refresh-realtime">
                                <i class="icon-refresh"></i> Rafraîchir
                            </button>
                        </div>
                    </div>

                    <!-- Métriques principales -->
                    <div class="realtime-grid">
                        <div class="realtime-metric cpu">
                            <div class="metric-icon">💻</div>
                            <div class="metric-content">
                                <div class="metric-label">CPU</div>
                                <div class="metric-value" id="realtime-cpu">--%</div>
                                <div class="metric-chart">
                                    <canvas id="cpu-chart" width="200" height="40"></canvas>
                                </div>
                            </div>
                        </div>

                        <div class="realtime-metric memory">
                            <div class="metric-icon">🧠</div>
                            <div class="metric-content">
                                <div class="metric-label">Mémoire</div>
                                <div class="metric-value" id="realtime-memory">--%</div>
                                <div class="metric-chart">
                                    <canvas id="memory-chart" width="200" height="40"></canvas>
                                </div>
                            </div>
                        </div>

                        <div class="realtime-metric disk">
                            <div class="metric-icon">💾</div>
                            <div class="metric-content">
                                <div class="metric-label">Disque</div>
                                <div class="metric-value" id="realtime-disk">--%</div>
                                <div class="metric-bar">
                                    <div class="metric-fill" id="disk-bar"></div>
                                </div>
                            </div>
                        </div>

                        <div class="realtime-metric network">
                            <div class="metric-icon">🌐</div>
                            <div class="metric-content">
                                <div class="metric-label">Réseau</div>
                                <div class="metric-value" id="realtime-network">-- KB/s</div>
                                <div class="metric-sub">
                                    <span>↓ <span id="network-in">0</span> KB/s</span>
                                    <span>↑ <span id="network-out">0</span> KB/s</span>
                                </div>
                            </div>
                        </div>
                    </div>

                    <!-- Statistiques additionnelles -->
                    <div class="realtime-stats">
                        <div class="stat-item">
                            <div class="stat-label">Processus actifs</div>
                            <div class="stat-value" id="active-processes">--</div>
                        </div>
                        <div class="stat-item">
                            <div class="stat-label">Connexions</div>
                            <div class="stat-value" id="active-connections">--</div>
                        </div>
                        <div class="stat-item">
                            <div class="stat-label">Uptime</div>
                            <div class="stat-value" id="system-uptime">--</div>
                        </div>
                        <div class="stat-item">
                            <div class="stat-label">Dernière mise à jour</div>
                            <div class="stat-value" id="last-update">--</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    setupEventListeners() {
        const refreshBtn = document.getElementById('refresh-realtime');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => {
                this.refresh();
            });
        }
    }

    updateUI() {
        // CPU
        const cpuValue = document.getElementById('realtime-cpu');
        if (cpuValue) {
            cpuValue.textContent = `${this.metrics.cpu.toFixed(1)}%`;
            cpuValue.className = 'metric-value ' + this.getMetricClass(this.metrics.cpu);
        }
        
        // Memory
        const memValue = document.getElementById('realtime-memory');
        if (memValue) {
            memValue.textContent = `${this.metrics.memory.toFixed(1)}%`;
            memValue.className = 'metric-value ' + this.getMetricClass(this.metrics.memory);
        }
        
        // Disk
        const diskValue = document.getElementById('realtime-disk');
        const diskBar = document.getElementById('disk-bar');
        if (diskValue) {
            diskValue.textContent = `${this.metrics.disk.toFixed(1)}%`;
            diskValue.className = 'metric-value ' + this.getMetricClass(this.metrics.disk);
        }
        if (diskBar) {
            diskBar.style.width = `${this.metrics.disk}%`;
            diskBar.className = 'metric-fill ' + this.getMetricClass(this.metrics.disk);
        }
        
        // Network
        const networkValue = document.getElementById('realtime-network');
        const networkIn = document.getElementById('network-in');
        const networkOut = document.getElementById('network-out');
        if (networkValue) {
            const total = this.metrics.network.in + this.metrics.network.out;
            networkValue.textContent = `${total.toFixed(1)} KB/s`;
        }
        if (networkIn) networkIn.textContent = this.metrics.network.in.toFixed(1);
        if (networkOut) networkOut.textContent = this.metrics.network.out.toFixed(1);
        
        // Stats
        const processes = document.getElementById('active-processes');
        if (processes) processes.textContent = this.metrics.activeProcesses;
        
        const connections = document.getElementById('active-connections');
        if (connections) connections.textContent = this.metrics.activeConnections;
        
        const lastUpdate = document.getElementById('last-update');
        if (lastUpdate) {
            lastUpdate.textContent = new Date().toLocaleTimeString();
        }
        
        // Dessiner les mini graphiques
        this.drawMiniChart('cpu-chart', this.history.cpu, '#3498db');
        this.drawMiniChart('memory-chart', this.history.memory, '#e74c3c');
    }

    getMetricClass(value) {
        if (value >= 90) return 'critical';
        if (value >= 75) return 'warning';
        return 'normal';
    }

    drawMiniChart(canvasId, data, color) {
        const canvas = document.getElementById(canvasId);
        if (!canvas || !data.length) return;
        
        const ctx = canvas.getContext('2d');
        const width = canvas.width;
        const height = canvas.height;
        
        ctx.clearRect(0, 0, width, height);
        
        const max = Math.max(...data, 100);
        const step = width / (this.maxHistoryPoints - 1);
        
        ctx.strokeStyle = color;
        ctx.lineWidth = 2;
        ctx.beginPath();
        
        data.forEach((value, index) => {
            const x = index * step;
            const y = height - (value / max * height * 0.8) - (height * 0.1);
            
            if (index === 0) {
                ctx.moveTo(x, y);
            } else {
                ctx.lineTo(x, y);
            }
        });
        
        ctx.stroke();
    }

    async onRefresh() {
        await this.loadData();
        this.updateUI();
    }
}

// Enregistrement de la section
SectionBase.register('realtime', RealtimeSection);

// Export pour l'utilisation globale
window.RealtimeSection = RealtimeSection;
