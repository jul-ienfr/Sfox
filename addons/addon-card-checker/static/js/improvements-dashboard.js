/**
 * Improvements Dashboard - Frontend Controller
 *
 * Manages the 15 improvements dashboard interface
 *
 * Module: improvements-dashboard.js
 */

const ImprovementsDashboard = {
    // Configuration
    config: {
        refreshInterval: 5000,  // 5 seconds
        apiBase: '/api/improvements'
    },

    // State
    state: {
        activeTab: 'overview',
        refreshTimers: {},
        charts: {}
    },

    // ===== INITIALIZATION =====

    init() {
        console.log('[Improvements] Initializing dashboard...');

        // Setup tab change handlers
        this.setupTabHandlers();

        // Load initial data
        this.loadGlobalStats();

        // Start auto-refresh
        this.startAutoRefresh();

        // Setup WebSocket for real-time updates
        this.initWebSocket();

        console.log('[Improvements] Dashboard initialized');
    },

    setupTabHandlers() {
        const tabs = document.querySelectorAll('#improvementsTabs .nav-link');
        tabs.forEach(tab => {
            tab.addEventListener('shown.bs.tab', (e) => {
                const tabId = e.target.getAttribute('href').replace('#tab-', '');
                this.state.activeTab = tabId;
                this.onTabChanged(tabId);
            });
        });
    },

    onTabChanged(tabId) {
        console.log(`[Improvements] Tab changed to: ${tabId}`);

        // Load data for the active tab
        switch(tabId) {
            case 'overview':
                this.loadGlobalStats();
                break;
            case 'proxy':
                this.proxy.load();
                break;
            case 'ml':
                this.ml.load();
                break;
            case 'cost':
                this.cost.load();
                break;
            case 'bin':
                this.bin.load();
                break;
            case 'analytics':
                this.analytics.load();
                break;
            case 'threat':
                this.threat.load();
                break;
            case 'scaling':
                this.scaling.load();
                break;
            case '3ds':
                this.threeds.load();
                break;
            case 'more':
                this.more.load();
                break;
        }
    },

    startAutoRefresh() {
        // Refresh active tab every 5 seconds
        this.state.refreshTimers.main = setInterval(() => {
            this.onTabChanged(this.state.activeTab);
        }, this.config.refreshInterval);
    },

    stopAutoRefresh() {
        for (const timer in this.state.refreshTimers) {
            clearInterval(this.state.refreshTimers[timer]);
        }
        this.state.refreshTimers = {};
    },

    // ===== GLOBAL STATS =====

    async loadGlobalStats() {
        try {
            const response = await fetch(`${this.config.apiBase}/dashboard/stats`);
            const data = await response.json();

            // Update overview stats
            if (data.system_health_score !== undefined) {
                document.getElementById('global-health-score').textContent =
                    `${Math.round(data.system_health_score)}%`;
            }

            if (data.total_cost_today !== undefined) {
                document.getElementById('global-cost-today').textContent =
                    `$${data.total_cost_today.toFixed(2)}`;
            }

            if (data.threat_level) {
                const threatEl = document.getElementById('global-threat-level');
                threatEl.textContent = data.threat_level;
                threatEl.className = 'stat-value threat-' + data.threat_level.toLowerCase();
            }

            if (data.worker_pool_size !== undefined) {
                document.getElementById('global-workers').textContent = data.worker_pool_size;
            }

            // Update active modules list
            if (data.active_modules) {
                this.renderActiveModules(data.active_modules);
            }

        } catch (error) {
            console.error('[Improvements] Error loading global stats:', error);
        }
    },

    renderActiveModules(modules) {
        const container = document.getElementById('active-modules-list');
        if (!container) return;

        container.innerHTML = modules.map(module => `
            <div class="module-badge">
                <i class="fas fa-check-circle text-success"></i>
                <strong>${this.formatModuleName(module)}</strong>
            </div>
        `).join('');
    },

    formatModuleName(module) {
        const names = {
            'proxy': 'Proxy Rotation',
            'ml': 'ML Predictor',
            'cost': 'Cost Optimizer',
            'bin': 'BIN Intelligence',
            'threat': 'Threat Intelligence',
            'scaling': 'Auto-Scaling',
            '3ds': '3DS Solver',
            'analytics': 'Analytics',
            'session_pool': 'Session Pool',
            'healing': 'Auto-Healing',
            'fingerprint': 'Fingerprint',
            'database': 'Database',
            'orchestrator': 'Orchestrator',
            'multisite': 'Multi-Site'
        };
        return names[module] || module;
    },

    // ===== PROXY MANAGER =====

    proxy: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/proxy/stats`);
                const data = await response.json();

                // Update stats
                document.getElementById('proxy-total').textContent = data.total_proxies || 0;
                document.getElementById('proxy-active').textContent = data.active_proxies || 0;
                document.getElementById('proxy-blacklisted').textContent = data.blacklisted || 0;
                document.getElementById('proxy-rotations').textContent = data.total_rotations || 0;

                // Render proxy table
                this.renderTable(data.proxies || []);

            } catch (error) {
                console.error('[Proxy] Error loading stats:', error);
            }
        },

        renderTable(proxies) {
            const tbody = document.getElementById('proxy-list-tbody');
            if (!tbody) return;

            if (proxies.length === 0) {
                tbody.innerHTML = '<tr><td colspan="6" class="text-center">No proxies configured</td></tr>';
                return;
            }

            tbody.innerHTML = proxies.map(proxy => `
                <tr>
                    <td><code>${proxy.url}</code></td>
                    <td><span class="badge badge-info">${proxy.type}</span></td>
                    <td>
                        <div class="progress" style="height: 20px;">
                            <div class="progress-bar bg-${proxy.health > 70 ? 'success' : proxy.health > 40 ? 'warning' : 'danger'}"
                                 style="width: ${proxy.health}%">
                                ${proxy.health}%
                            </div>
                        </div>
                    </td>
                    <td>${(proxy.success_rate * 100).toFixed(1)}%</td>
                    <td>${proxy.total_uses}</td>
                    <td>
                        <button class="btn btn-sm btn-danger" onclick="ImprovementsDashboard.proxy.blacklist('${proxy.url}')">
                            <i class="fas fa-ban"></i>
                        </button>
                    </td>
                </tr>
            `).join('');
        },

        async rotate() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/proxy/rotate`, {
                    method: 'POST'
                });
                const data = await response.json();

                if (data.success) {
                    toastr.success(`Rotated to: ${data.proxy}`);
                    this.load();
                } else {
                    toastr.error(data.error || 'Failed to rotate proxy');
                }
            } catch (error) {
                console.error('[Proxy] Error rotating:', error);
                toastr.error('Error rotating proxy');
            }
        },

        async blacklist(proxyUrl) {
            if (!confirm(`Blacklist proxy: ${proxyUrl}?`)) return;

            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/proxy/blacklist`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({proxy_url: proxyUrl, reason: 'Manual blacklist from dashboard'})
                });
                const data = await response.json();

                if (data.success) {
                    toastr.success('Proxy blacklisted');
                    this.load();
                } else {
                    toastr.error(data.error || 'Failed to blacklist');
                }
            } catch (error) {
                console.error('[Proxy] Error blacklisting:', error);
                toastr.error('Error blacklisting proxy');
            }
        }
    },

    // ===== ML PREDICTOR =====

    ml: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/ml/stats`);
                const data = await response.json();

                // Update stats
                const trainedEl = document.getElementById('ml-trained');
                if (trainedEl) {
                    trainedEl.innerHTML = data.model_trained ?
                        '<span class="badge badge-success">Trained</span>' :
                        '<span class="badge badge-warning">Not Trained</span>';
                }

                document.getElementById('ml-samples').textContent = data.training_samples || 0;
                document.getElementById('ml-predictions').textContent = data.total_predictions || 0;
                document.getElementById('ml-confidence').textContent =
                    `${Math.round((data.avg_confidence || 0) * 100)}%`;

            } catch (error) {
                console.error('[ML] Error loading stats:', error);
            }
        },

        async train() {
            if (!confirm('Train ML model? This may take a few moments.')) return;

            try {
                toastr.info('Training model...');

                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/ml/train`, {
                    method: 'POST'
                });
                const data = await response.json();

                if (data.success) {
                    toastr.success(`Model trained with ${data.training_samples} samples`);
                    this.load();
                } else {
                    toastr.error('Failed to train model');
                }
            } catch (error) {
                console.error('[ML] Error training:', error);
                toastr.error('Error training model');
            }
        }
    },

    // ===== COST OPTIMIZER =====

    cost: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/cost/stats`);
                const data = await response.json();

                // Update stats
                document.getElementById('cost-total').textContent = `$${data.total_cost.toFixed(2)}`;
                document.getElementById('cost-daily').textContent = `$${data.daily_cost.toFixed(2)}`;
                document.getElementById('cost-monthly').textContent = `$${data.monthly_cost.toFixed(2)}`;

                // Update budget fields
                if (data.budget) {
                    document.getElementById('budget-daily').value = data.budget.daily_limit;
                    document.getElementById('budget-weekly').value = data.budget.weekly_limit;
                    document.getElementById('budget-monthly').value = data.budget.monthly_limit;
                }

                // Render cost breakdown chart
                this.renderCostChart(data.cost_breakdown);

                // Render recommendations
                this.renderRecommendations(data.recommendations || []);

            } catch (error) {
                console.error('[Cost] Error loading stats:', error);
            }
        },

        renderCostChart(breakdown) {
            const ctx = document.getElementById('cost-breakdown-chart');
            if (!ctx) return;

            // Destroy existing chart if any
            if (ImprovementsDashboard.state.charts.cost) {
                ImprovementsDashboard.state.charts.cost.destroy();
            }

            // Create new chart
            ImprovementsDashboard.state.charts.cost = new Chart(ctx, {
                type: 'doughnut',
                data: {
                    labels: Object.keys(breakdown),
                    datasets: [{
                        data: Object.values(breakdown),
                        backgroundColor: [
                            '#007bff', '#28a745', '#ffc107', '#dc3545', '#17a2b8'
                        ]
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom'
                        }
                    }
                }
            });
        },

        renderRecommendations(recommendations) {
            const container = document.getElementById('cost-recommendations');
            if (!container) return;

            if (recommendations.length === 0) {
                container.innerHTML = '<p class="text-muted">No recommendations at this time</p>';
                return;
            }

            container.innerHTML = '<ul class="list-group">' +
                recommendations.map(rec => `
                    <li class="list-group-item">
                        <i class="fas fa-lightbulb text-warning"></i>
                        ${rec}
                    </li>
                `).join('') +
                '</ul>';
        },

        async saveBudget() {
            const daily = parseFloat(document.getElementById('budget-daily').value);
            const weekly = parseFloat(document.getElementById('budget-weekly').value);
            const monthly = parseFloat(document.getElementById('budget-monthly').value);

            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/cost/budget`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({daily, weekly, monthly})
                });
                const data = await response.json();

                if (data.success) {
                    toastr.success('Budget updated');
                } else {
                    toastr.error('Failed to update budget');
                }
            } catch (error) {
                console.error('[Cost] Error saving budget:', error);
                toastr.error('Error saving budget');
            }
        }
    },

    // ===== BIN INTELLIGENCE =====

    bin: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/bin/stats`);
                const data = await response.json();

                // Update stats
                document.getElementById('bin-total').textContent = data.total_bins || 0;
                document.getElementById('bin-with-data').textContent = data.bins_with_data || 0;
                document.getElementById('bin-tests').textContent = data.total_tests || 0;

                // Render top BINs table
                this.renderTopBINs(data.top_bins || []);

            } catch (error) {
                console.error('[BIN] Error loading stats:', error);
            }
        },

        renderTopBINs(bins) {
            const tbody = document.getElementById('bin-top-tbody');
            if (!tbody) return;

            if (bins.length === 0) {
                tbody.innerHTML = '<tr><td colspan="6" class="text-center">No BIN data available</td></tr>';
                return;
            }

            tbody.innerHTML = bins.map(bin => `
                <tr>
                    <td><code>${bin.bin}</code></td>
                    <td>${bin.bank || 'Unknown'}</td>
                    <td>${bin.country || 'Unknown'}</td>
                    <td>${bin.card_type || 'Unknown'}</td>
                    <td>${(bin.success_rate * 100).toFixed(1)}%</td>
                    <td>${bin.total_tests}</td>
                </tr>
            `).join('');
        },

        async search() {
            const input = document.getElementById('bin-search-input');
            const bin = input.value.trim();

            if (!bin || bin.length !== 6) {
                toastr.warning('Please enter a valid 6-digit BIN');
                return;
            }

            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/bin/search?bin=${bin}`);
                const data = await response.json();

                if (data.error) {
                    toastr.error(data.error);
                    return;
                }

                // Display result
                this.displaySearchResult(data);

            } catch (error) {
                console.error('[BIN] Error searching:', error);
                toastr.error('Error searching BIN');
            }
        },

        displaySearchResult(data) {
            const container = document.getElementById('bin-search-result');
            if (!container) return;

            container.innerHTML = `
                <div class="card">
                    <div class="card-body">
                        <h6>BIN: ${data.bin}</h6>
                        <p><strong>Bank:</strong> ${data.bank || 'Unknown'}</p>
                        <p><strong>Country:</strong> ${data.country || 'Unknown'}</p>
                        <p><strong>Type:</strong> ${data.card_type || 'Unknown'}</p>
                        <p><strong>Brand:</strong> ${data.brand || 'Unknown'}</p>
                        <hr>
                        <h6>Statistics</h6>
                        <p><strong>Total Tests:</strong> ${data.stats.total_tests}</p>
                        <p><strong>Success Rate:</strong> ${(data.stats.success_rate * 100).toFixed(1)}%</p>
                    </div>
                </div>
            `;
        }
    },

    // ===== ANALYTICS =====

    analytics: {
        async load() {
            try {
                // Load heatmap
                const heatmapResponse = await fetch(`${ImprovementsDashboard.config.apiBase}/analytics/heatmap`);
                const heatmapData = await heatmapResponse.json();
                // TODO: Render heatmap

                // Load trends
                const trendsResponse = await fetch(`${ImprovementsDashboard.config.apiBase}/analytics/trends`);
                const trendsData = await trendsResponse.json();
                this.renderTrendsChart(trendsData);

            } catch (error) {
                console.error('[Analytics] Error loading:', error);
            }
        },

        renderTrendsChart(data) {
            const ctx = document.getElementById('analytics-trends-chart');
            if (!ctx) return;

            // Destroy existing chart
            if (ImprovementsDashboard.state.charts.trends) {
                ImprovementsDashboard.state.charts.trends.destroy();
            }

            // Create new chart
            ImprovementsDashboard.state.charts.trends = new Chart(ctx, {
                type: 'line',
                data: {
                    labels: data.labels || [],
                    datasets: [{
                        label: 'Success Rate',
                        data: data.success_rate_trend || [],
                        borderColor: '#28a745',
                        fill: false
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false
                }
            });
        }
    },

    // ===== THREAT INTELLIGENCE =====

    threat: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/threat/score`);
                const data = await response.json();

                // Update stats
                document.getElementById('threat-level-display').textContent = data.current_threat_level || 'LOW';
                document.getElementById('threat-blacklisted-ips').textContent = data.blacklisted_ips || 0;
                document.getElementById('threat-alerts').textContent = data.total_alerts || 0;

                // Render patterns
                this.renderPatterns(data.recent_patterns || []);

            } catch (error) {
                console.error('[Threat] Error loading:', error);
            }
        },

        renderPatterns(patterns) {
            const container = document.getElementById('threat-patterns');
            if (!container) return;

            if (patterns.length === 0) {
                container.innerHTML = '<p class="text-muted">No patterns detected</p>';
                return;
            }

            container.innerHTML = '<ul class="list-group">' +
                patterns.map(pattern => `
                    <li class="list-group-item">
                        <i class="fas fa-exclamation-triangle text-warning"></i>
                        ${pattern}
                    </li>
                `).join('') +
                '</ul>';
        }
    },

    // ===== SCALING =====

    scaling: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/scaling/status`);
                const data = await response.json();

                // Update stats
                document.getElementById('scaling-current-workers').textContent = data.current_workers || 0;
                document.getElementById('scaling-queue-size').textContent = data.queue_size || 0;
                document.getElementById('scaling-policy').textContent = data.scaling_policy || 'moderate';
                document.getElementById('scaling-load').textContent = `${Math.round(data.current_load || 0)}%`;

                // Update policy select
                document.getElementById('scaling-policy-select').value = data.scaling_policy || 'moderate';

            } catch (error) {
                console.error('[Scaling] Error loading:', error);
            }
        },

        async savePolicy() {
            const policy = document.getElementById('scaling-policy-select').value;

            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/scaling/policy`, {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({policy})
                });
                const data = await response.json();

                if (data.success) {
                    toastr.success('Scaling policy updated');
                } else {
                    toastr.error('Failed to update policy');
                }
            } catch (error) {
                console.error('[Scaling] Error saving policy:', error);
                toastr.error('Error saving policy');
            }
        }
    },

    // ===== 3DS SOLVER =====

    threeds: {
        async load() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/3ds/stats`);
                const data = await response.json();

                // Update stats
                document.getElementById('3ds-total').textContent = data.total_challenges || 0;
                document.getElementById('3ds-solved').textContent = data.solved_challenges || 0;
                document.getElementById('3ds-success-rate').textContent =
                    `${Math.round((data.success_rate || 0) * 100)}%`;
                document.getElementById('3ds-avg-time').textContent =
                    `${Math.round(data.avg_solve_time || 0)}s`;

            } catch (error) {
                console.error('[3DS] Error loading:', error);
            }
        }
    },

    // ===== MORE TAB (Other modules) =====

    more: {
        async load() {
            // Load all remaining module stats
            this.loadSessions();
            this.loadHealing();
            this.loadFingerprint();
            this.loadDatabase();
            this.loadOrchestrator();
            this.loadMultisite();
        },

        async loadSessions() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/sessions/pool`);
                const data = await response.json();

                const container = document.getElementById('sessions-mini-stats');
                if (container) {
                    container.innerHTML = `
                        <p><strong>Total Sessions:</strong> ${data.total_sessions || 0}</p>
                        <p><strong>Active:</strong> ${data.active_sessions || 0}</p>
                        <p><strong>Hit Rate:</strong> ${(data.hit_rate * 100).toFixed(1)}%</p>
                    `;
                }
            } catch (error) {
                console.error('[Sessions] Error loading:', error);
            }
        },

        async loadHealing() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/healing/health`);
                const data = await response.json();

                const container = document.getElementById('healing-mini-stats');
                if (container) {
                    container.innerHTML = `
                        <p><strong>Health Score:</strong> ${Math.round(data.system_health_score || 0)}%</p>
                        <p><strong>Issues Detected:</strong> ${data.issues_detected || 0}</p>
                        <p><strong>Issues Fixed:</strong> ${data.issues_fixed || 0}</p>
                    `;
                }
            } catch (error) {
                console.error('[Healing] Error loading:', error);
            }
        },

        async loadFingerprint() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/fingerprint/status`);
                const data = await response.json();

                const container = document.getElementById('fingerprint-mini-stats');
                if (container) {
                    container.innerHTML = `
                        <p><strong>Randomizations:</strong> ${data.total_randomizations || 0}</p>
                        <p><strong>Detection Avoidance:</strong> ${Math.round((data.detection_avoidance_rate || 0) * 100)}%</p>
                    `;
                }
            } catch (error) {
                console.error('[Fingerprint] Error loading:', error);
            }
        },

        async loadDatabase() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/database/stats`);
                const data = await response.json();

                const container = document.getElementById('database-mini-stats');
                if (container) {
                    container.innerHTML = `
                        <p><strong>Type:</strong> ${data.database_type || 'Unknown'}</p>
                        <p><strong>Total Records:</strong> ${data.total_records || 0}</p>
                        <p><strong>Avg Query Time:</strong> ${data.avg_query_time || 0}ms</p>
                    `;
                }
            } catch (error) {
                console.error('[Database] Error loading:', error);
            }
        },

        async loadOrchestrator() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/orchestrator/queue`);
                const data = await response.json();

                const container = document.getElementById('orchestrator-mini-stats');
                if (container) {
                    container.innerHTML = `
                        <p><strong>Queue Size:</strong> ${data.queue_size || 0}</p>
                        <p><strong>Scheduled:</strong> ${data.scheduled_tests || 0}</p>
                        <p><strong>Completed:</strong> ${data.completed_tests || 0}</p>
                    `;
                }
            } catch (error) {
                console.error('[Orchestrator] Error loading:', error);
            }
        },

        async loadMultisite() {
            try {
                const response = await fetch(`${ImprovementsDashboard.config.apiBase}/multisite/status`);
                const data = await response.json();

                const container = document.getElementById('multisite-mini-stats');
                if (container) {
                    container.innerHTML = `
                        <p><strong>Active Sites:</strong> ${data.active_sites || 0}</p>
                        <p><strong>Strategy:</strong> ${data.current_strategy || 'N/A'}</p>
                        <p><strong>Speedup:</strong> ${data.speedup_factor || 1.0}x</p>
                    `;
                }
            } catch (error) {
                console.error('[Multisite] Error loading:', error);
            }
        }
    },

    // ===== WEBSOCKET =====

    initWebSocket() {
        // TODO: Implement WebSocket connection for real-time updates
        console.log('[Improvements] WebSocket initialization (placeholder)');
    },

    // ===== UTILITY =====

    toggleAll() {
        console.log('[Improvements] Toggle all panels');
        // TODO: Implement toggle functionality
    }
};

// Auto-initialize when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
    // Check if improvements section exists
    if (document.querySelector('.cc-improvements-container')) {
        ImprovementsDashboard.init();
    }
});
