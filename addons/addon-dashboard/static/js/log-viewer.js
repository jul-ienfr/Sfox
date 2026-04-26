/**
 * Log Viewer Component
 * Visionneuse de logs en temps réel avec filtrage
 */

class LogViewer {
    constructor() {
        this.logs = [];
        this.filters = {
            level: '',
            source: '',
            search: ''
        };
        this.autoRefresh = true;
        this.refreshInterval = null;
        this.refreshRate = 5000; // 5 secondes
        this._eventSource = null;
        this._sseActive = false;
        this._sseRetryCount = 0;
        this._sseReconnectTimer = null;
    }

    async init() {
        this.createViewerUI();
        await this.loadLogs();
        this.setupEventListeners();
        this._initSSE();
    }

    _initSSE() {
        if (typeof EventSource === 'undefined') {
            this.startAutoRefresh();
            return;
        }
        const MAX_RETRIES = 5;
        if (this._sseRetryCount >= MAX_RETRIES) {
            console.warn(`SSE: Max retries (${MAX_RETRIES}) reached, using polling`);
            this._sseRetryCount = 0;
            this.startAutoRefresh();
            return;
        }
        const levelFilter = this.filters.level || '';
        const url = levelFilter
            ? `/api/logs/stream?level=${encodeURIComponent(levelFilter)}`
            : '/api/logs/stream';
        try {
            this._closeSSE();
            const es = new EventSource(url);
            es.addEventListener('log', (event) => {
                let entry;
                try {
                    entry = JSON.parse(event.data);
                } catch (parseErr) {
                    console.warn('SSE: Failed to parse event data');
                    return;
                }
                if (entry.error) {
                    console.error('SSE server error:', entry.error);
                    return;
                }
                if (!entry.level || !entry.message) return;
                if (this._matchesLocalFilters(entry)) {
                    this.logs.unshift(entry);
                    if (this.logs.length > 500) this.logs.length = 500;
                    this.renderLogs();
                    this.renderStats();
                }
            });
            es.onmessage = (event) => {
                let entry;
                try {
                    entry = JSON.parse(event.data);
                } catch (_) { return; }
                if (!entry || entry.error || !entry.level || !entry.message) return;
                if (this._matchesLocalFilters(entry)) {
                    this.logs.unshift(entry);
                    if (this.logs.length > 500) this.logs.length = 500;
                    this.renderLogs();
                    this.renderStats();
                }
            };
            es.addEventListener('error', (event) => {
                if (event.data) {
                    try {
                        const err = JSON.parse(event.data);
                        console.error('SSE stream error:', err.error || err);
                    } catch (_) {}
                }
            });
            es.onopen = () => {
                this._sseActive = true;
                this._sseRetryCount = 0;
                this.stopAutoRefresh();
            };
            es.onerror = () => {
                this._sseActive = false;
                es.close();
                this._eventSource = null;
                this._sseRetryCount++;
                const delay = Math.min(1000 * Math.pow(2, this._sseRetryCount), 30000);
                console.warn(`SSE connection failed (attempt ${this._sseRetryCount}/5), retrying in ${delay}ms`);
                this.startAutoRefresh();
                this._sseReconnectTimer = setTimeout(() => this._initSSE(), delay);
            };
            this._eventSource = es;
        } catch (_) {
            this.startAutoRefresh();
        }
    }

    _closeSSE() {
        if (this._sseReconnectTimer) {
            clearTimeout(this._sseReconnectTimer);
            this._sseReconnectTimer = null;
        }
        if (this._eventSource) {
            this._eventSource.onmessage = null;
            this._eventSource.onerror = null;
            this._eventSource.onopen = null;
            this._eventSource.close();
            this._eventSource = null;
            this._sseActive = false;
        }
    }

    _matchesLocalFilters(entry) {
        const { source, search } = this.filters;
        if (source && (entry.source || '').toLowerCase() !== source.toLowerCase()) return false;
        if (search && !(entry.message || '').toLowerCase().includes(search.toLowerCase())) return false;
        return true;
    }

    createViewerUI() {
        const container = document.getElementById('tab-logs');
        if (!container) {
            // Créer l'onglet logs s'il n'existe pas
            this.createLogsTab();
            return;
        }

        container.innerHTML = `
            <div class="tab-header">
                <h2>Logs Système</h2>
                <p>Visualisation des logs en temps réel</p>
            </div>
            <div class="tab-body">
                <div class="log-viewer-container">
                    <div class="log-viewer-toolbar">
                        <div class="log-filters">
                            <select id="filter-level" class="form-select">
                                <option value="">Tous les niveaux</option>
                                <option value="debug">DEBUG</option>
                                <option value="info">INFO</option>
                                <option value="warning">WARNING</option>
                                <option value="error">ERROR</option>
                            </select>
                            <select id="filter-source" class="form-select">
                                <option value="">Toutes les sources</option>
                                <option value="dashboard">Dashboard</option>
                                <option value="checkout">Checkout</option>
                                <option value="system">System</option>
                            </select>
                            <input type="text" id="filter-search" class="form-input"
                                   placeholder="Rechercher..." />
                            <button id="btn-apply-filter" class="btn btn-secondary">
                                🔍 Filtrer
                            </button>
                            <button id="btn-clear-filter" class="btn btn-secondary">
                                ✗ Reset
                            </button>
                        </div>
                        <div class="log-actions">
                            <button id="btn-refresh" class="btn btn-secondary">
                                🔄 Actualiser
                            </button>
                            <button id="btn-export-json" class="btn btn-secondary">
                                📥 Export JSON
                            </button>
                            <button id="btn-export-csv" class="btn btn-secondary">
                                📥 Export CSV
                            </button>
                            <button id="btn-clear-logs" class="btn btn-danger">
                                🗑️ Vider
                            </button>
                        </div>
                    </div>
                    <div class="log-stats" id="log-stats"></div>
                    <div class="log-list" id="log-list"></div>
                </div>
            </div>
        `;
    }

    createLogsTab() {
        // Créer l'onglet logs dans la navigation
        const nav = document.querySelector('.dashboard-nav');
        if (!nav) return;

        const logsTab = document.createElement('a');
        logsTab.href = '#logs';
        logsTab.className = 'nav-tab';
        logsTab.dataset.tab = 'logs';
        logsTab.innerHTML = `
            <span class="tab-icon">📋</span>
            <span class="tab-label">Logs</span>
        `;
        nav.appendChild(logsTab);

        // Créer le contenu de l'onglet
        const main = document.querySelector('.dashboard-content');
        if (!main) return;

        const logsSection = document.createElement('section');
        logsSection.id = 'tab-logs';
        logsSection.className = 'tab-content';
        main.appendChild(logsSection);

        this.createViewerUI();
    }

    setupEventListeners() {
        document.getElementById('btn-apply-filter')?.addEventListener('click', () => this.applyFilters());
        document.getElementById('btn-clear-filter')?.addEventListener('click', () => this.clearFilters());
        document.getElementById('btn-refresh')?.addEventListener('click', () => this.loadLogs());
        document.getElementById('btn-export-json')?.addEventListener('click', () => this.exportLogs('json'));
        document.getElementById('btn-export-csv')?.addEventListener('click', () => this.exportLogs('csv'));
        document.getElementById('btn-clear-logs')?.addEventListener('click', () => this.clearLogs());

        // Auto-refresh toggle
        document.getElementById('filter-level')?.addEventListener('change', () => this.applyFilters());
        document.getElementById('filter-source')?.addEventListener('change', () => this.applyFilters());
        document.getElementById('filter-search')?.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') this.applyFilters();
        });
    }

    async loadLogs() {
        try {
            const response = await fetch('/api/logs/list?limit=100');
            const data = await response.json();

            this.logs = data.logs || [];
            this.renderLogs();
            this.renderStats();
        } catch (error) {
            console.error('Error loading logs:', error);
        }
    }

    async applyFilters() {
        const level = document.getElementById('filter-level')?.value || '';
        const source = document.getElementById('filter-source')?.value || '';
        const search = document.getElementById('filter-search')?.value || '';

        this.filters = { level, source, search };

        try {
            const response = await fetch('/api/logs/filter', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    level: level || null,
                    source: source || null,
                    search: search || null,
                    limit: 100
                })
            });

            const data = await response.json();
            this.logs = data.logs || [];
            this.renderLogs();
            this.renderStats();
        } catch (error) {
            console.error('Error filtering logs:', error);
        }
        // Reconnect SSE with updated level filter
        this._sseRetryCount = 0;
        this._initSSE();
    }

    clearFilters() {
        document.getElementById('filter-level').value = '';
        document.getElementById('filter-source').value = '';
        document.getElementById('filter-search').value = '';
        this.filters = { level: '', source: '', search: '' };
        this.loadLogs();
        this._sseRetryCount = 0;
        this._initSSE();
    }

    renderLogs() {
        const container = document.getElementById('log-list');
        if (!container) return;

        if (this.logs.length === 0) {
            container.innerHTML = `
                <div class="log-empty">
                    <p>Aucun log à afficher</p>
                </div>
            `;
            return;
        }

        container.innerHTML = this.logs.map(log => this.renderLogEntry(log)).join('');
    }

    renderLogEntry(log) {
        const safeLevel = this.escapeHtml(log.level || 'unknown');
        const levelClass = `log-level-${safeLevel.toLowerCase().replace(/[^a-z]/g, '')}`;
        const timestamp = new Date(log.timestamp).toLocaleTimeString('fr-FR');

        return `
            <div class="log-entry ${levelClass}">
                <div class="log-header">
                    <span class="log-timestamp">${this.escapeHtml(timestamp)}</span>
                    <span class="log-level">${safeLevel.toUpperCase()}</span>
                    <span class="log-source">${this.escapeHtml(log.source || '')}</span>
                </div>
                <div class="log-message">${this.escapeHtml(log.message || '')}</div>
                ${log.metadata && Object.keys(log.metadata).length > 0 ? `
                    <div class="log-metadata">
                        <pre>${this.escapeHtml(JSON.stringify(log.metadata, null, 2))}</pre>
                    </div>
                ` : ''}
            </div>
        `;
    }

    renderStats() {
        const container = document.getElementById('log-stats');
        if (!container) return;

        const byLevel = {};
        const bySource = {};

        this.logs.forEach(log => {
            byLevel[log.level] = (byLevel[log.level] || 0) + 1;
            bySource[log.source] = (bySource[log.source] || 0) + 1;
        });

        container.innerHTML = `
            <div class="stat-group">
                <div class="stat-item">
                    <span class="stat-label">Total:</span>
                    <span class="stat-value">${this.logs.length}</span>
                </div>
                ${Object.entries(byLevel).map(([level, count]) => `
                    <div class="stat-item">
                        <span class="stat-label">${this.escapeHtml(level.toUpperCase())}:</span>
                        <span class="stat-value log-level-${this.escapeHtml(level)}">${count}</span>
                    </div>
                `).join('')}
            </div>
        `;
    }

    async clearLogs() {
        if (!confirm('Voulez-vous vraiment vider tous les logs ?')) {
            return;
        }

        try {
            const response = await fetch('/api/logs/clear', { method: 'POST' });
            const result = await response.json();

            if (result.success) {
                this.logs = [];
                this.renderLogs();
                this.renderStats();
            }
        } catch (error) {
            console.error('Error clearing logs:', error);
        }
    }

    async exportLogs(format) {
        try {
            const response = await fetch(`/api/logs/export?format=${format}`);
            const data = await response.json();

            if (data.success) {
                const blob = new Blob([format === 'json' ? JSON.stringify(data.data, null, 2) : data.data], {
                    type: format === 'json' ? 'application/json' : 'text/csv'
                });

                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `logs_${new Date().toISOString()}.${format}`;
                a.click();
                URL.revokeObjectURL(url);
            }
        } catch (error) {
            console.error('Error exporting logs:', error);
        }
    }

    startAutoRefresh() {
        if (this._sseActive) return; // SSE active — no polling needed
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }

        this.refreshInterval = setInterval(() => {
            if (this.autoRefresh && !this._sseActive) {
                this.loadLogs();
            }
        }, this.refreshRate);
    }

    stopAutoRefresh() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
            this.refreshInterval = null;
        }
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
}

// Export global
window.LogViewer = LogViewer;
