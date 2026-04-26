/**
 * Debug Panel Component
 * Logs en temps réel, timings par opération, toggle mode debug
 *
 * @class DebugPanel
 */
class DebugPanel {
    constructor(options = {}) {
        this.cardChecker = options.cardChecker || null;
        this.logs = [];
        this.timings = {};
        this.debugMode = false;
        this.maxLogs = 500;
        this.autoScroll = true;

        // WebSocket connection for real-time logs
        this.ws = null;
    }

    /**
     * Show debug panel modal
     */
    showModal() {
        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-debug-modal';
        modal.id = 'cc-debug-modal';
        modal.innerHTML = `
            <div class="modal-content cc-modal-large cc-debug-content">
                <div class="modal-header">
                    <h3>🐛 Panneau de débogage</h3>
                    <div class="cc-debug-controls">
                        <label class="cc-switch">
                            <input type="checkbox" id="cc-debug-toggle" ${this.debugMode ? 'checked' : ''}>
                            <span class="cc-slider"></span>
                        </label>
                        <span class="cc-debug-label">Mode debug</span>
                    </div>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body cc-debug-body">
                    <!-- Tabs -->
                    <div class="cc-debug-tabs">
                        <button class="cc-debug-tab cc-active" data-tab="logs">Logs</button>
                        <button class="cc-debug-tab" data-tab="timings">Timings</button>
                        <button class="cc-debug-tab" data-tab="operations">Opérations</button>
                        <button class="cc-debug-tab" data-tab="memory">Mémoire</button>
                    </div>

                    <!-- Logs Tab -->
                    <div class="cc-debug-tab-content cc-active" id="cc-tab-logs">
                        <div class="cc-logs-toolbar">
                            <select id="cc-log-level-filter" class="cc-select cc-sm">
                                <option value="all">Tous les niveaux</option>
                                <option value="debug">Debug</option>
                                <option value="info">Info</option>
                                <option value="warning">Warning</option>
                                <option value="error">Error</option>
                            </select>
                            <button class="btn btn-sm btn-cc-secondary" id="cc-logs-clear-btn">
                                🗑️ Vider
                            </button>
                            <button class="btn btn-sm btn-cc-secondary" id="cc-logs-export-btn">
                                📥 Exporter
                            </button>
                            <label class="cc-option-checkbox">
                                <input type="checkbox" id="cc-logs-autoscroll" ${this.autoScroll ? 'checked' : ''}>
                                <span>Auto-scroll</span>
                            </label>
                        </div>
                        <div class="cc-logs-container" id="cc-logs-container">
                            <div class="cc-logs-list" id="cc-logs-list">
                                ${this._renderLogs()}
                            </div>
                        </div>
                    </div>

                    <!-- Timings Tab -->
                    <div class="cc-debug-tab-content" id="cc-tab-timings">
                        <div class="cc-timings-summary" id="cc-timings-summary">
                            ${this._renderTimingsSummary()}
                        </div>
                        <div class="cc-timings-chart">
                            <canvas id="cc-timings-chart"></canvas>
                        </div>
                    </div>

                    <!-- Operations Tab -->
                    <div class="cc-debug-tab-content" id="cc-tab-operations">
                        <div class="cc-operations-list" id="cc-operations-list">
                            ${this._renderOperations()}
                        </div>
                    </div>

                    <!-- Memory Tab -->
                    <div class="cc-debug-tab-content" id="cc-tab-memory">
                        <div class="cc-memory-stats" id="cc-memory-stats">
                            ${this._renderMemoryStats()}
                        </div>
                        <button class="btn btn-cc-secondary" id="cc-memory-refresh-btn">
                            🔄 Actualiser
                        </button>
                        <div class="cc-memory-chart">
                            <canvas id="cc-memory-chart"></canvas>
                        </div>
                    </div>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this._setupDebugPanelEvents(modal);

        // Connect to debug WebSocket
        this._connectDebugWS();

        // Start memory monitoring
        this._startMemoryMonitor();
    }

    /**
     * Setup debug panel event listeners
     * @private
     */
    _setupDebugPanelEvents(modal) {
        // Debug mode toggle
        modal.querySelector('#cc-debug-toggle').addEventListener('change', (e) => {
            this.debugMode = e.target.checked;
            this._toggleDebugMode(this.debugMode);
        });

        // Tab switching
        modal.querySelectorAll('.cc-debug-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                modal.querySelectorAll('.cc-debug-tab').forEach(t => t.classList.remove('cc-active'));
                modal.querySelectorAll('.cc-debug-tab-content').forEach(c => c.classList.remove('cc-active'));

                tab.classList.add('cc-active');
                document.getElementById(`cc-tab-${tab.dataset.tab}`).classList.add('cc-active');
            });
        });

        // Log level filter
        modal.querySelector('#cc-log-level-filter').addEventListener('change', (e) => {
            this._renderLogs(e.target.value);
        });

        // Clear logs button
        modal.querySelector('#cc-logs-clear-btn').addEventListener('click', () => {
            this.logs = [];
            this._renderLogs();
        });

        // Export logs button
        modal.querySelector('#cc-logs-export-btn').addEventListener('click', () => {
            this._exportLogs();
        });

        // Auto-scroll toggle
        modal.querySelector('#cc-logs-autoscroll').addEventListener('change', (e) => {
            this.autoScroll = e.target.checked;
        });

        // Memory refresh button
        modal.querySelector('#cc-memory-refresh-btn').addEventListener('click', () => {
            this._renderMemoryStats();
        });
    }

    /**
     * Connect to debug WebSocket
     * @private
     */
    _connectDebugWS() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const host = window.location.host;
        const wsUrl = `${protocol}//${host}/ws/card-checker/debug`;

        try {
            this.ws = new WebSocket(wsUrl);

            this.ws.onopen = () => {
                console.log('[DebugPanel] Debug WebSocket connected');
            };

            this.ws.onmessage = (event) => {
                try {
                    const data = JSON.parse(event.data);
                    this._handleDebugMessage(data);
                } catch (error) {
                    console.error('[DebugPanel] Error parsing debug message:', error);
                }
            };

            this.ws.onerror = (error) => {
                console.error('[DebugPanel] Debug WebSocket error:', error);
            };

            this.ws.onclose = () => {
                console.log('[DebugPanel] Debug WebSocket closed');
                // Auto-reconnect after 5 seconds
                setTimeout(() => {
                    if (document.getElementById('cc-debug-modal')) {
                        this._connectDebugWS();
                    }
                }, 5000);
            };
        } catch (error) {
            console.error('[DebugPanel] Failed to connect debug WebSocket:', error);
        }
    }

    /**
     * Handle debug message from WebSocket
     * @private
     */
    _handleDebugMessage(data) {
        switch (data.type) {
            case 'log':
                this._addLog(data);
                break;
            case 'timing':
                this._updateTiming(data.operation, data.duration_ms, data.details);
                break;
            case 'operation':
                this._updateOperation(data);
                break;
            case 'memory':
                this._updateMemoryStats(data);
                break;
        }
    }

    /**
     * Add log entry
     * @private
     */
    _addLog(logData) {
        this.logs.push({
            timestamp: logData.timestamp || Date.now(),
            level: logData.level || 'info',
            message: logData.message || '',
            context: logData.context || {},
            source: logData.source || 'system'
        });

        // Limit log size
        if (this.logs.length > this.maxLogs) {
            this.logs.shift();
        }

        // Update UI if visible
        const logsList = document.getElementById('cc-logs-list');
        if (logsList) {
            const filter = document.getElementById('cc-log-level-filter')?.value || 'all';
            this._renderLogs(filter);
        }
    }

    /**
     * Render logs list
     * @private
     */
    _renderLogs(levelFilter = 'all') {
        const logsList = document.getElementById('cc-logs-list');
        if (!logsList) return;

        const filteredLogs = levelFilter === 'all'
            ? this.logs
            : this.logs.filter(l => l.level === levelFilter);

        logsList.innerHTML = filteredLogs.map(log => `
            <div class="cc-log-entry cc-log-${log.level}">
                <span class="cc-log-time">${this._formatLogTime(log.timestamp)}</span>
                <span class="cc-log-level cc-badge cc-badge-${log.level}">${log.level.toUpperCase()}</span>
                <span class="cc-log-source">${this._escapeHtml(log.source)}</span>
                <span class="cc-log-message">${this._escapeHtml(log.message)}</span>
                ${Object.keys(log.context).length > 0 ? `
                <details class="cc-log-context">
                    <summary>Contexte</summary>
                    <pre class="cc-log-context-json">${JSON.stringify(log.context, null, 2)}</pre>
                </details>
                ` : ''}
            </div>
        `).join('');

        // Auto-scroll if enabled
        if (this.autoScroll) {
            const container = document.getElementById('cc-logs-container');
            if (container) {
                container.scrollTop = container.scrollHeight;
            }
        }
    }

    /**
     * Render timings summary
     * @private
     */
    _renderTimingsSummary() {
        const operations = Object.entries(this.timings);
        if (operations.length === 0) {
            return '<p class="cc-empty-state">Aucune donnée de timing disponible</p>';
        }

        return `
            <table class="cc-timings-table">
                <thead>
                    <tr>
                        <th>Opération</th>
                        <th>Appels</th>
                        <th>Total</th>
                        <th>Moyenne</th>
                        <th>Min</th>
                        <th>Max</th>
                    </tr>
                </thead>
                <tbody>
                    ${operations.map(([op, data]) => `
                        <tr>
                            <td>${this._escapeHtml(op)}</td>
                            <td>${data.count || 1}</td>
                            <td>${(data.total_ms / 1000).toFixed(2)}s</td>
                            <td>${(data.avg_ms / 1000).toFixed(3)}s</td>
                            <td>${(data.min_ms / 1000).toFixed(3)}s</td>
                            <td>${(data.max_ms / 1000).toFixed(3)}s</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    /**
     * Update timing data
     * @private
     */
    _updateTiming(operation, durationMs, details = {}) {
        if (!this.timings[operation]) {
            this.timings[operation] = {
                count: 0,
                total_ms: 0,
                min_ms: Infinity,
                max_ms: 0,
                samples: []
            };
        }

        const timing = this.timings[operation];
        timing.count++;
        timing.total_ms += durationMs;
        timing.min_ms = Math.min(timing.min_ms, durationMs);
        timing.max_ms = Math.max(timing.max_ms, durationMs);
        timing.avg_ms = timing.total_ms / timing.count;

        // Keep last 100 samples
        timing.samples.push({ timestamp: Date.now(), duration_ms: durationMs, details });
        if (timing.samples.length > 100) {
            timing.samples.shift();
        }

        // Update UI if visible
        const summary = document.getElementById('cc-timings-summary');
        if (summary) {
            summary.innerHTML = this._renderTimingsSummary();
        }
    }

    /**
     * Render operations list
     * @private
     */
    _renderOperations() {
        // Get recent operations from timings
        const recentOps = [];
        Object.entries(this.timings).forEach(([op, data]) => {
            if (data.samples && data.samples.length > 0) {
                const latest = data.samples[data.samples.length - 1];
                recentOps.push({
                    name: op,
                    ...latest,
                    count: data.count,
                    avg_ms: data.avg_ms
                });
            }
        });

        if (recentOps.length === 0) {
            return '<p class="cc-empty-state">Aucune opération récente</p>';
        }

        // Sort by most recent
        recentOps.sort((a, b) => b.timestamp - a.timestamp);

        return `
            <div class="cc-operations-grid">
                ${recentOps.map(op => `
                    <div class="cc-operation-card">
                        <div class="cc-op-name">${this._escapeHtml(op.name)}</div>
                        <div class="cc-op-stats">
                            <span class="cc-op-stat">
                                <span class="cc-op-label">Dernier:</span>
                                <span class="cc-op-value">${(op.duration_ms / 1000).toFixed(3)}s</span>
                            </span>
                            <span class="cc-op-stat">
                                <span class="cc-op-label">Moyenne:</span>
                                <span class="cc-op-value">${(op.avg_ms / 1000).toFixed(3)}s</span>
                            </span>
                            <span class="cc-op-stat">
                                <span class="cc-op-label">Appels:</span>
                                <span class="cc-op-value">${op.count}</span>
                            </span>
                        </div>
                        <div class="cc-op-time">${this._formatLogTime(op.timestamp)}</div>
                    </div>
                `).join('')}
            </div>
        `;
    }

    /**
     * Render memory stats
     * @private
     */
    _renderMemoryStats() {
        const memory = performance.memory || {};
        const usedMB = memory.usedJSHeapSize ? (memory.usedJSHeapSize / 1048576).toFixed(2) : 'N/A';
        const totalMB = memory.totalJSHeapSize ? (memory.totalJSHeapSize / 1048576).toFixed(2) : 'N/A';
        const limitMB = memory.jsHeapSizeLimit ? (memory.jsHeapSizeLimit / 1048576).toFixed(2) : 'N/A';

        return `
            <div class="cc-memory-cards">
                <div class="cc-memory-card">
                    <div class="cc-memory-label">Utilisé</div>
                    <div class="cc-memory-value">${usedMB} MB</div>
                </div>
                <div class="cc-memory-card">
                    <div class="cc-memory-label">Total alloué</div>
                    <div class="cc-memory-value">${totalMB} MB</div>
                </div>
                <div class="cc-memory-card">
                    <div class="cc-memory-label">Limite</div>
                    <div class="cc-memory-value">${limitMB} MB</div>
                </div>
            </div>
        `;
    }

    /**
     * Update operation status
     * @private
     */
    _updateOperation(opData) {
        const opsList = document.getElementById('cc-operations-list');
        if (opsList) {
            opsList.innerHTML = this._renderOperations();
        }
    }

    /**
     * Update memory stats
     * @private
     */
    _updateMemoryStats(memoryData) {
        const statsEl = document.getElementById('cc-memory-stats');
        if (statsEl) {
            statsEl.innerHTML = this._renderMemoryStats();
        }
    }

    /**
     * Toggle debug mode
     * @private
     */
    async _toggleDebugMode(enabled) {
        try {
            const response = await fetch('/api/card-checker/debug', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled })
            });

            if (response.ok) {
                if (this.cardChecker) {
                    this.cardChecker.showInfo(enabled ? 'Mode debug activé' : 'Mode debug désactivé');
                }
            }
        } catch (error) {
            console.error('[DebugPanel] Error toggling debug mode:', error);
        }
    }

    /**
     * Export logs to file
     * @private
     */
    _exportLogs() {
        const logsText = this.logs.map(log =>
            `[${new Date(log.timestamp).toISOString()}] [${log.level.toUpperCase()}] [${log.source}] ${log.message}`
        ).join('\n');

        const blob = new Blob([logsText], { type: 'text/plain' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `card_checker_debug_${Date.now()}.log`;
        a.click();
        URL.revokeObjectURL(url);

        if (this.cardChecker) {
            this.cardChecker.showSuccess('Logs exportés');
        }
    }

    /**
     * Start memory monitoring
     * @private
     */
    _startMemoryMonitor() {
        // Update memory stats every 5 seconds
        this._memoryInterval = setInterval(() => {
            if (document.getElementById('cc-debug-modal')) {
                const statsEl = document.getElementById('cc-memory-stats');
                if (statsEl) {
                    statsEl.innerHTML = this._renderMemoryStats();
                }
            }
        }, 5000);
    }

    /**
     * Format log timestamp
     * @private
     */
    _formatLogTime(timestamp) {
        const date = new Date(timestamp);
        return date.toLocaleTimeString('fr-FR', { hour12: false });
    }

    /**
     * Escape HTML
     * @private
     */
    _escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    /**
     * Cleanup
     */
    destroy() {
        if (this.ws) {
            this.ws.close();
        }
        if (this._memoryInterval) {
            clearInterval(this._memoryInterval);
        }
    }
}

// Export for global use
if (typeof window !== 'undefined') {
    window.DebugPanel = DebugPanel;
}
