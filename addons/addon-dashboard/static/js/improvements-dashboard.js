/**
 * Improvements Dashboard - Main JavaScript
 * Gère le dashboard principal des 15 améliorations
 */

class ImprovementsDashboard {
    constructor() {
        this.ws = null;
        this.refreshInterval = null;
        this.stats = {};

        this.init();
    }

    async init() {
        console.log('🚀 Initializing Improvements Dashboard');

        // Initialize WebSocket
        this.initWebSocket();

        // Load initial data
        await this.loadGlobalStats();

        // Setup event listeners
        this.setupEventListeners();

        // Start auto-refresh
        this.startAutoRefresh();

        console.log('✅ Improvements Dashboard initialized');
    }

    initWebSocket() {
        // Connect to WebSocket for real-time updates
        const wsUrl = `ws://${window.location.host}/api/ws`;

        try {
            this.ws = new WebSocket(wsUrl);

            this.ws.onopen = () => {
                console.log('✅ WebSocket connected');
                document.getElementById('ws-status').textContent = '🟢 Connecté';
                document.getElementById('ws-status').classList.add('connected');
            };

            this.ws.onmessage = (event) => {
                const data = JSON.parse(event.data);
                this.handleWebSocketMessage(data);
            };

            this.ws.onerror = (error) => {
                console.error('❌ WebSocket error:', error);
                document.getElementById('ws-status').textContent = '🔴 Erreur';
            };

            this.ws.onclose = () => {
                console.log('🔌 WebSocket disconnected');
                document.getElementById('ws-status').textContent = '🔴 Déconnecté';
                document.getElementById('ws-status').classList.remove('connected');

                // Reconnect after 5 seconds
                setTimeout(() => this.initWebSocket(), 5000);
            };
        } catch (error) {
            console.error('Failed to initialize WebSocket:', error);
        }
    }

    handleWebSocketMessage(data) {
        // Handle different message types
        switch (data.type) {
            case 'stats_update':
                this.updateStats(data.stats);
                break;
            case 'module_status':
                this.updateModuleStatus(data.module, data.status);
                break;
            case 'activity':
                this.addActivityItem(data.activity);
                break;
            default:
                console.log('Unknown WebSocket message:', data);
        }
    }

    async loadGlobalStats() {
        try {
            const response = await fetch('/api/improvements/stats');
            const result = await response.json();

            if (result.success) {
                this.stats = result.data;
                this.updateDashboard();
            } else {
                console.error('Failed to load stats:', result.error);
                this.showError('Échec du chargement des statistiques');
            }
        } catch (error) {
            console.error('Error loading stats:', error);
            this.showError('Erreur de connexion au serveur');
        }
    }

    updateDashboard() {
        // Update KPIs
        this.updateKPIs();

        // Update module cards
        this.updateModuleCards();

        // Update module count
        this.updateModuleCount();

        // Update status badges
        this.updateStatusBadges();
    }

    updateKPIs() {
        const stats = this.stats;

        // Proxies
        if (stats.proxy) {
            document.getElementById('kpi-proxies').textContent = stats.proxy.active || '0';
            document.getElementById('kpi-proxies-trend').textContent = this.formatTrend(stats.proxy.trend);
        }

        // ML Accuracy
        if (stats.ml) {
            document.getElementById('kpi-ml-accuracy').textContent =
                stats.ml.accuracy ? `${(stats.ml.accuracy * 100).toFixed(1)}%` : '--';
            document.getElementById('kpi-ml-trend').textContent = this.formatTrend(stats.ml.trend);
        }

        // Parallel Tests
        if (stats.parallel) {
            document.getElementById('kpi-parallel').textContent = stats.parallel.active_sites || '0';
            document.getElementById('kpi-parallel-trend').textContent = this.formatTrend(stats.parallel.trend);
        }

        // Savings
        if (stats.cost) {
            document.getElementById('kpi-savings').textContent =
                stats.cost.savings ? `$${stats.cost.savings.toFixed(2)}` : '$0';
            document.getElementById('kpi-savings-trend').textContent = this.formatTrend(stats.cost.trend);
        }

        // Threats
        if (stats.threats) {
            const totalThreats = (stats.threats.critical || 0) +
                               (stats.threats.warning || 0) +
                               (stats.threats.info || 0);
            document.getElementById('kpi-threats').textContent = totalThreats;
            document.getElementById('kpi-threats-trend').textContent = this.formatTrend(stats.threats.trend);
        }

        // Healings
        if (stats.healing) {
            document.getElementById('kpi-healings').textContent = stats.healing.total || '0';
            document.getElementById('kpi-healings-trend').textContent = this.formatTrend(stats.healing.trend);
        }
    }

    updateModuleCards() {
        const modules = [
            { id: 'proxy', stats: this.stats.proxy, fields: ['total', 'active', 'health'] },
            { id: 'ml', stats: this.stats.ml, fields: ['models', 'accuracy', 'predictions'] },
            { id: 'database', stats: this.stats.database, fields: ['tables', 'size', 'queries'] },
            { id: 'orchestrator', stats: this.stats.orchestrator, fields: ['campaigns', 'running', 'success'] },
            { id: 'parallel', stats: this.stats.parallel, fields: ['sites', 'workers', 'speed'] },
            { id: 'cost', stats: this.stats.cost, fields: ['daily', 'savings', 'roi'] },
            { id: 'bin', stats: this.stats.bin, fields: ['total', 'analyzed', 'score'] },
            { id: 'healing', stats: this.stats.healing, fields: ['detections', 'resolved', 'rate'] },
            { id: 'analytics', stats: this.stats.analytics, fields: ['metrics', 'reports', 'insights'] },
            { id: 'sessions', stats: this.stats.sessions, fields: ['pool', 'active', 'available'] },
            { id: 'threat', stats: this.stats.threats, fields: ['alerts', 'critical', 'score'] },
            { id: 'scaling', stats: this.stats.scaling, fields: ['instances', 'cpu', 'ram'] },
            { id: 'threeds', stats: this.stats.threeds, fields: ['challenges', 'solved', 'rate'] }
        ];

        modules.forEach(module => {
            if (module.stats) {
                module.fields.forEach(field => {
                    const element = document.getElementById(`${module.id}-${field}`);
                    if (element && module.stats[field] !== undefined) {
                        element.textContent = this.formatValue(module.stats[field], field);
                    }
                });
            }
        });
    }

    updateModuleCount() {
        const activeModules = Object.keys(this.stats).filter(key =>
            this.stats[key] && this.stats[key].status === 'active'
        ).length;

        document.getElementById('modules-count').textContent = `${activeModules}/15`;
    }

    updateStatusBadges() {
        const statusMap = {
            'proxy': this.stats.proxy?.status,
            'ml': this.stats.ml?.status,
            'sessions': this.stats.sessions?.status,
            'scaling': this.stats.scaling?.status,
            'bin': this.stats.bin?.status,
            'threat': this.stats.threats?.status,
            'orchestrator': this.stats.orchestrator?.status,
            'parallel': this.stats.parallel?.status,
            'threeds': this.stats.threeds?.status,
            'analytics': this.stats.analytics?.status,
            'cost': this.stats.cost?.status,
            'healing': this.stats.healing?.status,
            'database': this.stats.database?.status
        };

        Object.entries(statusMap).forEach(([module, status]) => {
            const badge = document.getElementById(`${module}-status`);
            if (badge) {
                badge.className = `nav-badge ${status || 'inactive'}`;
                badge.textContent = '●';
            }
        });
    }

    updateStats(newStats) {
        this.stats = { ...this.stats, ...newStats };
        this.updateDashboard();
    }

    updateModuleStatus(module, status) {
        if (this.stats[module]) {
            this.stats[module].status = status;
            this.updateStatusBadges();
        }
    }

    addActivityItem(activity) {
        const timeline = document.getElementById('activity-timeline');
        if (!timeline) return;

        const item = document.createElement('div');
        item.className = 'activity-item';
        item.innerHTML = `
            <div class="activity-icon">${activity.icon || '📌'}</div>
            <div class="activity-content">
                <div class="activity-title">${activity.title}</div>
                <div class="activity-description">${activity.description}</div>
                <div class="activity-time">${this.formatTime(activity.timestamp)}</div>
            </div>
        `;

        timeline.insertBefore(item, timeline.firstChild);

        // Keep only last 10 items
        while (timeline.children.length > 10) {
            timeline.removeChild(timeline.lastChild);
        }
    }

    setupEventListeners() {
        // Refresh button
        const refreshBtn = document.getElementById('refresh-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadGlobalStats());
        }

        // Settings button
        const settingsBtn = document.getElementById('settings-btn');
        if (settingsBtn) {
            settingsBtn.addEventListener('click', () => this.showSettings());
        }
    }

    startAutoRefresh() {
        // Refresh every 10 seconds
        this.refreshInterval = setInterval(() => {
            this.loadGlobalStats();
        }, 10000);
    }

    stopAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
    }

    // Utility methods
    formatValue(value, field) {
        if (value === null || value === undefined) return '--';

        // Format based on field type
        if (field.includes('rate') || field.includes('health') || field.includes('accuracy')) {
            return typeof value === 'number' ? `${(value * 100).toFixed(1)}%` : value;
        } else if (field.includes('size')) {
            return this.formatBytes(value);
        } else if (field.includes('speed')) {
            return `${value} t/s`;
        } else if (field.includes('cpu') || field.includes('ram')) {
            return `${value}%`;
        }

        return value;
    }

    formatBytes(bytes) {
        if (bytes === 0) return '0 B';
        const k = 1024;
        const sizes = ['B', 'KB', 'MB', 'GB'];
        const i = Math.floor(Math.log(bytes) / Math.log(k));
        return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
    }

    formatTrend(trend) {
        if (!trend) return '';
        const arrow = trend > 0 ? '↑' : '↓';
        const color = trend > 0 ? 'positive' : 'negative';
        return `<span class="trend ${color}">${arrow} ${Math.abs(trend)}%</span>`;
    }

    formatTime(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diff = Math.floor((now - date) / 1000);

        if (diff < 60) return 'À l\'instant';
        if (diff < 3600) return `Il y a ${Math.floor(diff / 60)} min`;
        if (diff < 86400) return `Il y a ${Math.floor(diff / 3600)} h`;
        return date.toLocaleDateString('fr-FR');
    }

    showSettings() {
        // TODO: Implement settings modal
        console.log('Settings clicked');
    }

    showError(message) {
        // TODO: Implement error notification
        console.error(message);
    }
}

// Initialize dashboard when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    window.improvementsDashboard = new ImprovementsDashboard();
});
