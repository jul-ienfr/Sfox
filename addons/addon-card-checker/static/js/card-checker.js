/**
 * Card Checker Dashboard Module
 * Frontend for the card-checker addon
 */

const CardChecker = {
    // API base URL
    apiBase: '/api/card-checker',
    
    // State
    state: {
        cards: [],
        results: [],
        currentSession: null,
        statistics: null,
        selectedCards: new Set(),
        filters: {
            status: '',
            type: '',
            bin: ''
        },
        loadedModules: []  // Optional modules currently loaded
    },
    
    // WebSocket connection
    socket: null,
    
    /**
     * Initialize the module
     */
    init() {
        console.log('CardChecker: Initializing...');
        this.bindEvents();
        this.loadDashboardData();
        this.initWebSocket();
    },
    
    /**
     * Bind event handlers
     */
    bindEvents() {
        // Import cards
        const importBtn = document.getElementById('cc-import-btn');
        if (importBtn) {
            importBtn.addEventListener('click', () => this.showImportDialog());
        }
        
        // Start test
        const startTestBtn = document.getElementById('cc-start-test-btn');
        if (startTestBtn) {
            startTestBtn.addEventListener('click', () => this.showStartTestDialog());
        }
        
        // Pause/Resume
        const pauseBtn = document.getElementById('cc-pause-btn');
        if (pauseBtn) {
            pauseBtn.addEventListener('click', () => this.togglePause());
        }
        
        // Cancel
        const cancelBtn = document.getElementById('cc-cancel-btn');
        if (cancelBtn) {
            cancelBtn.addEventListener('click', () => this.cancelSession());
        }
        
        // Filters
        document.querySelectorAll('.cc-filter').forEach(filter => {
            filter.addEventListener('change', (e) => this.applyFilter(e.target.name, e.target.value));
        });
        
        // Select all
        const selectAllCb = document.getElementById('cc-select-all');
        if (selectAllCb) {
            selectAllCb.addEventListener('change', (e) => this.selectAll(e.target.checked));
        }
        
        // Refresh
        const refreshBtn = document.getElementById('cc-refresh-btn');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadDashboardData());
        }
    },
    
    /**
     * Initialize WebSocket for real-time updates
     */
    initWebSocket() {
        if (typeof io !== 'undefined') {
            this.socket = io();
            
            this.socket.on('card_checker_progress', (data) => {
                this.updateSessionProgress(data.session);
            });
            
            this.socket.on('card_checker_result', (result) => {
                this.addResultToTable(result);
            });
        }
    },
    
    /**
     * Load all dashboard data
     */
    async loadDashboardData() {
        try {
            const response = await fetch(`${this.apiBase}/dashboard`);
            const data = await response.json();
            
            this.state.cards = data.cards?.recent || [];
            this.state.statistics = data.results?.statistics;
            this.state.currentSession = data.session;
            
            this.renderCards();
            this.renderStatistics();
            this.renderSession();
            this.renderTimeline(data.results?.timeline || []);
            
        } catch (error) {
            console.error('CardChecker: Failed to load dashboard data', error);
            this.showError('Failed to load data');
        }
    },
    
    /**
     * Render cards table
     */
    renderCards() {
        const tbody = document.getElementById('cc-cards-tbody');
        if (!tbody) return;
        
        const cards = this.filterCards(this.state.cards);
        
        if (cards.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="8" class="text-center py-4 text-muted">
                        No cards found. Import some cards to get started.
                    </td>
                </tr>
            `;
            return;
        }
        
        tbody.innerHTML = cards.map(card => `
            <tr data-card-id="${card.id}">
                <td>
                    <input type="checkbox" class="cc-card-cb" value="${card.id}"
                           ${this.state.selectedCards.has(card.id) ? 'checked' : ''}>
                </td>
                <td>
                    <span class="cc-card-number">${this.maskCardNumber(card.number)}</span>
                </td>
                <td>${card.expiry_month}/${card.expiry_year}</td>
                <td>
                    <span class="badge badge-${this.getCardTypeBadge(card.type)}">${card.type}</span>
                </td>
                <td>${card.bin}</td>
                <td>
                    <span class="badge badge-${this.getStatusBadge(card.status)}">${card.status}</span>
                </td>
                <td>${card.test_count} / ${card.success_count}</td>
                <td>
                    <button class="btn btn-sm btn-outline-primary" onclick="CardChecker.showCardDetails('${card.id}')">
                        <i class="fas fa-eye"></i>
                    </button>
                    <button class="btn btn-sm btn-outline-success" onclick="CardChecker.quickTest('${card.id}')">
                        <i class="fas fa-play"></i>
                    </button>
                    <button class="btn btn-sm btn-outline-danger" onclick="CardChecker.deleteCard('${card.id}')">
                        <i class="fas fa-trash"></i>
                    </button>
                </td>
            </tr>
        `).join('');
        
        // Bind checkbox events
        tbody.querySelectorAll('.cc-card-cb').forEach(cb => {
            cb.addEventListener('change', (e) => {
                if (e.target.checked) {
                    this.state.selectedCards.add(e.target.value);
                } else {
                    this.state.selectedCards.delete(e.target.value);
                }
                this.updateSelectedCount();
            });
        });
    },
    
    /**
     * Render statistics
     */
    renderStatistics() {
        const stats = this.state.statistics;
        if (!stats) return;
        
        // Update stat cards
        this.updateStatCard('cc-stat-total', stats.total_tests || 0);
        this.updateStatCard('cc-stat-success', stats.success_count || 0);
        this.updateStatCard('cc-stat-failed', stats.failed_count || 0);
        this.updateStatCard('cc-stat-rate', `${(stats.success_rate || 0).toFixed(1)}%`);
        
        // Render error distribution chart
        this.renderErrorChart(stats.by_error_code || {});
    },
    
    /**
     * Render current session status
     */
    renderSession() {
        const session = this.state.currentSession;
        const container = document.getElementById('cc-session-status');
        if (!container) return;
        
        if (!session) {
            container.innerHTML = `
                <div class="text-center py-4 text-muted">
                    <i class="fas fa-pause-circle fa-3x mb-3"></i>
                    <p>No active session</p>
                </div>
            `;
            return;
        }
        
        const progress = session.progress_percent || 0;
        
        container.innerHTML = `
            <div class="cc-session-info">
                <div class="d-flex justify-content-between mb-2">
                    <span><strong>Session:</strong> ${session.id}</span>
                    <span class="badge badge-${this.getSessionStatusBadge(session.status)}">${session.status}</span>
                </div>
                
                <div class="progress mb-3">
                    <div class="progress-bar progress-bar-striped ${session.status === 'running' ? 'progress-bar-animated' : ''}" 
                         role="progressbar" style="width: ${progress}%">
                        ${progress.toFixed(1)}%
                    </div>
                </div>
                
                <div class="row text-center">
                    <div class="col">
                        <div class="text-muted small">Total</div>
                        <div class="h5">${session.cards_total}</div>
                    </div>
                    <div class="col">
                        <div class="text-muted small">Tested</div>
                        <div class="h5">${session.cards_tested}</div>
                    </div>
                    <div class="col">
                        <div class="text-muted small">Success</div>
                        <div class="h5 text-success">${session.cards_success}</div>
                    </div>
                    <div class="col">
                        <div class="text-muted small">Failed</div>
                        <div class="h5 text-danger">${session.cards_failed}</div>
                    </div>
                </div>
                
                <div class="mt-3 text-center">
                    <button class="btn btn-sm btn-${session.status === 'paused' ? 'success' : 'warning'}" 
                            onclick="CardChecker.togglePause()">
                        <i class="fas fa-${session.status === 'paused' ? 'play' : 'pause'}"></i>
                        ${session.status === 'paused' ? 'Resume' : 'Pause'}
                    </button>
                    <button class="btn btn-sm btn-danger" onclick="CardChecker.cancelSession()">
                        <i class="fas fa-stop"></i> Cancel
                    </button>
                </div>
            </div>
        `;
    },
    
    /**
     * Render timeline chart
     */
    renderTimeline(timeline) {
        const canvas = document.getElementById('cc-timeline-chart');
        if (!canvas || !window.Chart) return;
        
        const ctx = canvas.getContext('2d');
        
        // Destroy existing chart
        if (this.timelineChart) {
            this.timelineChart.destroy();
        }
        
        this.timelineChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: timeline.map(d => d.date),
                datasets: [
                    {
                        label: 'Success',
                        data: timeline.map(d => d.success),
                        borderColor: '#28a745',
                        backgroundColor: 'rgba(40, 167, 69, 0.1)',
                        fill: true
                    },
                    {
                        label: 'Failed',
                        data: timeline.map(d => d.failed),
                        borderColor: '#dc3545',
                        backgroundColor: 'rgba(220, 53, 69, 0.1)',
                        fill: true
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    },
    
    /**
     * Render error distribution chart
     */
    renderErrorChart(errorData) {
        const canvas = document.getElementById('cc-error-chart');
        if (!canvas || !window.Chart) return;
        
        const ctx = canvas.getContext('2d');
        
        if (this.errorChart) {
            this.errorChart.destroy();
        }
        
        const labels = Object.keys(errorData).slice(0, 10);
        const data = labels.map(k => errorData[k]);
        
        this.errorChart = new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: labels,
                datasets: [{
                    data: data,
                    backgroundColor: [
                        '#dc3545', '#fd7e14', '#ffc107', '#28a745', '#17a2b8',
                        '#6f42c1', '#e83e8c', '#6c757d', '#343a40', '#007bff'
                    ]
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'right'
                    }
                }
            }
        });
    },
    
    // ==================== Actions ====================
    
    /**
     * Import cards from file
     */
    async importCards(file) {
        const formData = new FormData();
        formData.append('file', file);
        
        try {
            const response = await fetch(`${this.apiBase}/cards/import`, {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.showSuccess(`Imported ${result.imported} cards (${result.skipped} skipped)`);
                this.loadDashboardData();
            } else {
                this.showError(result.error || 'Import failed');
            }
        } catch (error) {
            console.error('Import error:', error);
            this.showError('Import failed');
        }
    },
    
    /**
     * Start test session
     */
    async startTest(cardIds, siteConfigs, mode = 'sequential', workers = 3) {
        try {
            const response = await fetch(`${this.apiBase}/tests/start`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    card_ids: cardIds,
                    site_configs: siteConfigs,
                    mode: mode,
                    parallel_workers: workers
                })
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.showSuccess('Test session started');
                this.state.currentSession = result.session;
                this.renderSession();
            } else {
                this.showError(result.error || 'Failed to start test');
            }
        } catch (error) {
            console.error('Start test error:', error);
            this.showError('Failed to start test');
        }
    },
    
    /**
     * Toggle pause/resume
     */
    async togglePause() {
        const session = this.state.currentSession;
        if (!session) return;
        
        const endpoint = session.status === 'paused' ? 'resume' : 'pause';
        
        try {
            await fetch(`${this.apiBase}/tests/${endpoint}`, { method: 'POST' });
            this.loadDashboardData();
        } catch (error) {
            console.error('Pause/resume error:', error);
        }
    },
    
    /**
     * Cancel session
     */
    async cancelSession() {
        if (!confirm('Cancel the current test session?')) return;
        
        try {
            await fetch(`${this.apiBase}/tests/cancel`, { method: 'POST' });
            this.loadDashboardData();
        } catch (error) {
            console.error('Cancel error:', error);
        }
    },
    
    /**
     * Quick test a single card
     */
    async quickTest(cardId) {
        const siteConfig = prompt('Enter site config (e.g., amazon.json):');
        if (!siteConfig) return;
        
        try {
            const response = await fetch(`${this.apiBase}/tests/quick`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    card_id: cardId,
                    site_config: siteConfig
                })
            });
            
            const result = await response.json();
            
            if (result.status === 'success') {
                this.showSuccess('Card test passed!');
            } else {
                this.showError(`Card test failed: ${result.error_message || result.status}`);
            }
            
            this.loadDashboardData();
        } catch (error) {
            console.error('Quick test error:', error);
            this.showError('Quick test failed');
        }
    },
    
    /**
     * Delete a card
     */
    async deleteCard(cardId) {
        if (!confirm('Delete this card?')) return;
        
        try {
            await fetch(`${this.apiBase}/cards/${cardId}`, { method: 'DELETE' });
            this.loadDashboardData();
        } catch (error) {
            console.error('Delete error:', error);
        }
    },
    
    // ==================== Helpers ====================
    
    maskCardNumber(number) {
        if (!number) return '****';
        return '**** **** **** ' + number.slice(-4);
    },
    
    getCardTypeBadge(type) {
        const badges = {
            'visa': 'primary',
            'mastercard': 'warning',
            'amex': 'success',
            'discover': 'info'
        };
        return badges[type] || 'secondary';
    },
    
    getStatusBadge(status) {
        const badges = {
            'pending': 'secondary',
            'success': 'success',
            'failed': 'danger',
            'blocked': 'dark',
            'tested': 'info'
        };
        return badges[status] || 'secondary';
    },
    
    getSessionStatusBadge(status) {
        const badges = {
            'pending': 'secondary',
            'running': 'primary',
            'paused': 'warning',
            'completed': 'success',
            'cancelled': 'danger'
        };
        return badges[status] || 'secondary';
    },
    
    filterCards(cards) {
        return cards.filter(card => {
            if (this.state.filters.status && card.status !== this.state.filters.status) return false;
            if (this.state.filters.type && card.type !== this.state.filters.type) return false;
            if (this.state.filters.bin && !card.bin.startsWith(this.state.filters.bin)) return false;
            return true;
        });
    },
    
    applyFilter(name, value) {
        this.state.filters[name] = value;
        this.renderCards();
    },
    
    selectAll(checked) {
        this.state.selectedCards.clear();
        if (checked) {
            this.state.cards.forEach(card => this.state.selectedCards.add(card.id));
        }
        this.renderCards();
        this.updateSelectedCount();
    },
    
    updateSelectedCount() {
        const counter = document.getElementById('cc-selected-count');
        if (counter) {
            counter.textContent = this.state.selectedCards.size;
        }
    },
    
    updateStatCard(id, value) {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    },
    
    updateSessionProgress(session) {
        this.state.currentSession = session;
        this.renderSession();
    },
    
    addResultToTable(result) {
        // Add to recent results table
        const tbody = document.getElementById('cc-results-tbody');
        if (!tbody) return;
        
        const row = document.createElement('tr');
        row.innerHTML = `
            <td>${this.maskCardNumber(result.card_id)}</td>
            <td>${result.site_name}</td>
            <td><span class="badge badge-${this.getStatusBadge(result.status)}">${result.status}</span></td>
            <td>${result.error_code || '-'}</td>
            <td>${result.duration_ms}ms</td>
        `;
        tbody.insertBefore(row, tbody.firstChild);
    },
    
    showSuccess(message) {
        // Use notification system if available
        if (window.showNotification) {
            window.showNotification(message, 'success');
        } else {
            alert(message);
        }
    },
    
    showError(message) {
        if (window.showNotification) {
            window.showNotification(message, 'error');
        } else {
            alert('Error: ' + message);
        }
    },
    
    showImportDialog() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.csv,.json,.txt';
        input.onchange = (e) => {
            if (e.target.files[0]) {
                this.importCards(e.target.files[0]);
            }
        };
        input.click();
    },
    
    showStartTestDialog() {
        const selectedCards = Array.from(this.state.selectedCards);
        if (selectedCards.length === 0) {
            this.showError('Select at least one card');
            return;
        }
        
        const siteConfigs = prompt('Enter site configs (comma-separated):');
        if (!siteConfigs) return;
        
        const mode = confirm('Use parallel mode?') ? 'parallel' : 'sequential';
        
        this.startTest(selectedCards, siteConfigs.split(',').map(s => s.trim()), mode);
    },
    
    /**
     * Show detailed card view with history and results per site
     */
    async showCardDetails(cardId) {
        try {
            const response = await fetch(`${this.apiBase}/cards/${cardId}/detail`);
            const data = await response.json();
            
            if (response.ok) {
                this.renderCardDetailsModal(data);
            } else {
                this.showError(data.error || 'Failed to load card details');
            }
        } catch (error) {
            console.error('Card details error:', error);
            this.showError('Failed to load card details');
        }
    },
    
    /**
     * Render card details modal
     */
    renderCardDetailsModal(data) {
        const card = data.card;
        const profile = data.profile;
        const resultsBySite = data.results_by_site || {};
        
        // Create modal HTML
        const modalHtml = `
            <div class="modal fade" id="cc-card-details-modal" tabindex="-1">
                <div class="modal-dialog modal-lg">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title">
                                Card Details: ${this.maskCardNumber(card.number)}
                            </h5>
                            <button type="button" class="close" data-dismiss="modal">&times;</button>
                        </div>
                        <div class="modal-body">
                            <div class="row mb-4">
                                <div class="col-md-6">
                                    <h6>Card Information</h6>
                                    <table class="table table-sm">
                                        <tr><td>Type</td><td><span class="badge badge-${this.getCardTypeBadge(card.type)}">${card.type}</span></td></tr>
                                        <tr><td>BIN</td><td>${card.bin}</td></tr>
                                        <tr><td>Expiry</td><td>${card.expiry_month}/${card.expiry_year}</td></tr>
                                        <tr><td>Cardholder</td><td>${card.cardholder_name || '-'}</td></tr>
                                        <tr><td>Status</td><td><span class="badge badge-${this.getStatusBadge(card.status)}">${card.status}</span></td></tr>
                                        <tr><td>Tests</td><td>${card.test_count} (${card.success_count} success)</td></tr>
                                    </table>
                                </div>
                                <div class="col-md-6">
                                    <h6>Profile</h6>
                                    ${profile ? `
                                        <table class="table table-sm">
                                            <tr><td>Name</td><td>${profile.identity?.first_name} ${profile.identity?.last_name}</td></tr>
                                            <tr><td>Email</td><td>${profile.identity?.email || '-'}</td></tr>
                                            <tr><td>Phone</td><td>${profile.identity?.phone || '-'}</td></tr>
                                            <tr><td>City</td><td>${profile.identity?.city || '-'}</td></tr>
                                            <tr><td>Country</td><td>${profile.identity?.country || '-'}</td></tr>
                                        </table>
                                    ` : '<p class="text-muted">No profile generated</p>'}
                                </div>
                            </div>
                            
                            <h6>Results by Site</h6>
                            <div class="table-responsive">
                                <table class="table table-sm">
                                    <thead>
                                        <tr>
                                            <th>Site</th>
                                            <th>Status</th>
                                            <th>Error</th>
                                            <th>Duration</th>
                                            <th>Date</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        ${Object.entries(resultsBySite).map(([site, results]) => 
                                            results.map(r => `
                                                <tr>
                                                    <td>${site}</td>
                                                    <td><span class="badge badge-${this.getStatusBadge(r.status)}">${r.status}</span></td>
                                                    <td>${r.error_code || '-'}</td>
                                                    <td>${r.duration_ms}ms</td>
                                                    <td>${r.tested_at ? new Date(r.tested_at).toLocaleString() : '-'}</td>
                                                </tr>
                                            `).join('')
                                        ).join('')}
                                    </tbody>
                                </table>
                            </div>
                            
                            <div class="text-center mt-3">
                                <span class="badge badge-success">Success: ${data.success_count}</span>
                                <span class="badge badge-danger">Failed: ${data.fail_count}</span>
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" data-dismiss="modal">Close</button>
                            <button type="button" class="btn btn-primary" onclick="CardChecker.quickTest('${card.id}')">
                                Quick Test
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Remove existing modal if any
        const existing = document.getElementById('cc-card-details-modal');
        if (existing) existing.remove();
        
        // Add modal to body
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        // Show modal (using Bootstrap if available, else basic)
        const modal = document.getElementById('cc-card-details-modal');
        if (window.jQuery && jQuery.fn.modal) {
            jQuery(modal).modal('show');
        } else {
            modal.style.display = 'block';
            modal.classList.add('show');
            modal.querySelector('.close').onclick = () => {
                modal.style.display = 'none';
                modal.classList.remove('show');
            };
        }
    },
    
    // ==================== Live Logs ====================
    
    /**
     * Start live logs polling
     */
    startLiveLogs() {
        this.stopLiveLogs();
        
        this.liveLogsInterval = setInterval(() => {
            this.loadLiveLogs();
        }, 2000);
        
        this.loadLiveLogs();
    },
    
    /**
     * Stop live logs polling
     */
    stopLiveLogs() {
        if (this.liveLogsInterval) {
            clearInterval(this.liveLogsInterval);
            this.liveLogsInterval = null;
        }
    },
    
    /**
     * Load live logs
     */
    async loadLiveLogs() {
        try {
            const response = await fetch(`${this.apiBase}/logs/live`);
            const data = await response.json();
            
            if (response.ok) {
                this.renderLiveLogs(data.logs || []);
            }
        } catch (error) {
            console.error('Live logs error:', error);
        }
    },
    
    /**
     * Render live logs
     */
    renderLiveLogs(logs) {
        const container = document.getElementById('cc-live-logs');
        if (!container) return;
        
        container.innerHTML = logs.slice(0, 50).map(log => `
            <div class="cc-log-entry cc-log-${log.level || 'info'}">
                <span class="cc-log-time">${log.timestamp || ''}</span>
                <span class="cc-log-type">[${log.type || 'system'}]</span>
                <span class="cc-log-message">${log.message || ''}</span>
            </div>
        `).join('');
        
        // Auto-scroll to bottom
        container.scrollTop = container.scrollHeight;
    },
    
    // ==================== Export ====================
    
    /**
     * Export results to CSV
     */
    async exportCSV() {
        try {
            const response = await fetch(`${this.apiBase}/export/csv`);
            const blob = await response.blob();
            
            this.downloadBlob(blob, 'card_checker_results.csv');
            this.showSuccess('Export downloaded');
        } catch (error) {
            console.error('Export CSV error:', error);
            this.showError('Export failed');
        }
    },
    
    /**
     * Export results to JSON
     */
    async exportJSON() {
        try {
            const response = await fetch(`${this.apiBase}/export/json?include_cards=true`);
            const data = await response.json();
            
            const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
            this.downloadBlob(blob, 'card_checker_export.json');
            this.showSuccess('Export downloaded');
        } catch (error) {
            console.error('Export JSON error:', error);
            this.showError('Export failed');
        }
    },
    
    /**
     * Export full report
     */
    async exportReport() {
        try {
            const response = await fetch(`${this.apiBase}/export/report`);
            const data = await response.json();
            
            const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
            this.downloadBlob(blob, 'card_checker_report.json');
            this.showSuccess('Report downloaded');
        } catch (error) {
            console.error('Export report error:', error);
            this.showError('Export failed');
        }
    },
    
    /**
     * Export matrix to CSV
     */
    async exportMatrix() {
        try {
            const response = await fetch(`${this.apiBase}/export/matrix`);
            const blob = await response.blob();
            
            this.downloadBlob(blob, 'card_site_matrix.csv');
            this.showSuccess('Matrix downloaded');
        } catch (error) {
            console.error('Export matrix error:', error);
            this.showError('Export failed');
        }
    },
    
    /**
     * Helper to download a blob
     */
    downloadBlob(blob, filename) {
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
    },
    
    /**
     * Show export options dialog
     */
    showExportDialog() {
        const modalHtml = `
            <div class="modal fade" id="cc-export-modal" tabindex="-1">
                <div class="modal-dialog">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title">Export Data</h5>
                            <button type="button" class="close" data-dismiss="modal">&times;</button>
                        </div>
                        <div class="modal-body">
                            <div class="list-group">
                                <button class="list-group-item list-group-item-action" onclick="CardChecker.exportCSV()">
                                    <i class="fas fa-file-csv mr-2"></i>
                                    Export Results (CSV)
                                </button>
                                <button class="list-group-item list-group-item-action" onclick="CardChecker.exportJSON()">
                                    <i class="fas fa-file-code mr-2"></i>
                                    Export All Data (JSON)
                                </button>
                                <button class="list-group-item list-group-item-action" onclick="CardChecker.exportReport()">
                                    <i class="fas fa-chart-bar mr-2"></i>
                                    Export Full Report
                                </button>
                                <button class="list-group-item list-group-item-action" onclick="CardChecker.exportMatrix()">
                                    <i class="fas fa-table mr-2"></i>
                                    Export Card/Site Matrix
                                </button>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Remove existing modal if any
        const existing = document.getElementById('cc-export-modal');
        if (existing) existing.remove();
        
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        const modal = document.getElementById('cc-export-modal');
        if (window.jQuery && jQuery.fn.modal) {
            jQuery(modal).modal('show');
        } else {
            modal.style.display = 'block';
            modal.classList.add('show');
        }
    },
    
    // ==================== Advanced Features (Phase 9) ====================
    
    /**
     * Handle module not loaded response
     */
    handleModuleResponse(response, data) {
        if (response.status === 503) {
            this.showError(`Module non activé: ${data.hint || 'Activez-le dans la config'}`);
            return null;
        }
        return data;
    },
    
    /**
     * Lookup BIN information for a card
     */
    async lookupBIN(cardNumber) {
        try {
            const response = await fetch(`${this.apiBase}/advanced/bin/lookup`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ card_number: cardNumber })
            });
            const data = await response.json();
            return this.handleModuleResponse(response, data);
        } catch (error) {
            console.error('BIN lookup error:', error);
            return null;
        }
    },
    
    /**
     * Get BIN statistics
     */
    async loadBINStatistics() {
        try {
            const response = await fetch(`${this.apiBase}/advanced/bin/statistics`);
            const data = await response.json();
            this.renderBINStatistics(data);
            return data;
        } catch (error) {
            console.error('BIN stats error:', error);
            return null;
        }
    },
    
    /**
     * Render BIN statistics
     */
    renderBINStatistics(stats) {
        const container = document.getElementById('cc-bin-stats');
        if (!container) return;
        
        container.innerHTML = `
            <div class="cc-bin-stats">
                <div class="stat-row">
                    <span class="stat-label">Cache Size</span>
                    <span class="stat-value">${stats.cache_size || 0}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Card Types</span>
                    <div class="stat-breakdown">
                        ${Object.entries(stats.by_type || {}).map(([type, count]) => 
                            `<span class="badge badge-${this.getCardTypeBadge(type)}">${type}: ${count}</span>`
                        ).join(' ')}
                    </div>
                </div>
                <div class="stat-row">
                    <span class="stat-label">Top Countries</span>
                    <div class="stat-breakdown">
                        ${Object.entries(stats.by_country || {}).slice(0, 5).map(([code, count]) => 
                            `<span class="badge badge-secondary">${code}: ${count}</span>`
                        ).join(' ')}
                    </div>
                </div>
            </div>
        `;
    },
    
    /**
     * Filter cards by country
     */
    async filterCardsByCountry(countryCode) {
        try {
            const response = await fetch(`${this.apiBase}/advanced/bin/filter`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ country_code: countryCode })
            });
            const data = await response.json();
            
            if (data.cards) {
                this.state.cards = data.cards;
                this.renderCards();
                this.showSuccess(`Filtered to ${data.count} cards from ${countryCode}`);
            }
        } catch (error) {
            console.error('Filter error:', error);
        }
    },
    
    /**
     * Check 3DS for a site
     */
    async check3DS(siteName) {
        try {
            const response = await fetch(`${this.apiBase}/advanced/3ds/site/${encodeURIComponent(siteName)}`);
            return await response.json();
        } catch (error) {
            console.error('3DS check error:', error);
            return null;
        }
    },
    
    /**
     * Get 3DS-only cards
     */
    async get3DSCards() {
        try {
            const response = await fetch(`${this.apiBase}/advanced/3ds/cards`);
            return await response.json();
        } catch (error) {
            console.error('3DS cards error:', error);
            return { cards: [], count: 0 };
        }
    },
    
    /**
     * Load 3DS statistics
     */
    async load3DSStatistics() {
        try {
            const response = await fetch(`${this.apiBase}/advanced/3ds/statistics`);
            const data = await response.json();
            this.render3DSStatistics(data);
            return data;
        } catch (error) {
            console.error('3DS stats error:', error);
            return null;
        }
    },
    
    /**
     * Render 3DS statistics
     */
    render3DSStatistics(stats) {
        const container = document.getElementById('cc-3ds-stats');
        if (!container) return;
        
        container.innerHTML = `
            <div class="cc-3ds-stats">
                <div class="stat-row">
                    <span class="stat-label">3DS Sites</span>
                    <span class="stat-value">${stats.sites_with_3ds || 0} / ${stats.total_sites || 0}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">3DS-Only Cards</span>
                    <span class="stat-value text-warning">${stats.cards_3ds_only || 0}</span>
                </div>
                <div class="stat-row">
                    <span class="stat-label">By Challenge Type</span>
                    <div class="stat-breakdown">
                        ${Object.entries(stats.by_challenge_type || {}).map(([type, count]) => 
                            `<span class="badge badge-info">${type}: ${count}</span>`
                        ).join(' ')}
                    </div>
                </div>
            </div>
        `;
    },
    
    /**
     * Prioritize cards for smart testing
     */
    async prioritizeCards(cardIds = null) {
        try {
            const response = await fetch(`${this.apiBase}/advanced/smart/prioritize`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ card_ids: cardIds })
            });
            const data = await response.json();
            
            if (data.cards) {
                this.state.cards = data.cards;
                this.renderCards();
                this.showSuccess('Cards prioritized for testing');
            }
            return data;
        } catch (error) {
            console.error('Prioritize error:', error);
            return null;
        }
    },
    
    /**
     * Load success patterns
     */
    async loadSuccessPatterns() {
        try {
            const response = await fetch(`${this.apiBase}/advanced/smart/patterns`);
            const data = await response.json();
            this.renderPatterns(data);
            return data;
        } catch (error) {
            console.error('Patterns error:', error);
            return null;
        }
    },
    
    /**
     * Render success patterns
     */
    renderPatterns(patterns) {
        const container = document.getElementById('cc-patterns');
        if (!container) return;
        
        container.innerHTML = `
            <div class="cc-patterns">
                <div class="pattern-section">
                    <h6>Best Performing BINs</h6>
                    <table class="table table-sm">
                        <thead><tr><th>BIN</th><th>Success Rate</th><th>Tests</th></tr></thead>
                        <tbody>
                            ${(patterns.best_bins || []).slice(0, 5).map(bin => `
                                <tr>
                                    <td>${bin.bin}</td>
                                    <td><span class="text-success">${(bin.success_rate * 100).toFixed(1)}%</span></td>
                                    <td>${bin.total_tests}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
                <div class="pattern-section">
                    <h6>Best Sites</h6>
                    <table class="table table-sm">
                        <thead><tr><th>Site</th><th>Success Rate</th></tr></thead>
                        <tbody>
                            ${Object.entries(patterns.best_sites || {}).slice(0, 5).map(([site, data]) => `
                                <tr>
                                    <td>${site}</td>
                                    <td><span class="text-success">${data.success_rate.toFixed(1)}%</span></td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            </div>
        `;
    },
    
    /**
     * Categorize all cards
     */
    async categorizeCards() {
        try {
            const response = await fetch(`${this.apiBase}/advanced/categorize`);
            const data = await response.json();
            this.renderCategories(data);
            return data;
        } catch (error) {
            console.error('Categorize error:', error);
            return null;
        }
    },
    
    /**
     * Render card categories
     */
    renderCategories(data) {
        const container = document.getElementById('cc-categories');
        if (!container) return;
        
        const categories = data.categories || {};
        const stats = data.statistics?.by_category || {};
        
        container.innerHTML = `
            <div class="cc-categories">
                <div class="category-grid">
                    <div class="category-item cat-live">
                        <i class="fas fa-check-circle"></i>
                        <span class="cat-count">${categories.live?.length || 0}</span>
                        <span class="cat-label">Live</span>
                    </div>
                    <div class="category-item cat-partial">
                        <i class="fas fa-adjust"></i>
                        <span class="cat-count">${categories.partial?.length || 0}</span>
                        <span class="cat-label">Partial</span>
                    </div>
                    <div class="category-item cat-dead">
                        <i class="fas fa-times-circle"></i>
                        <span class="cat-count">${categories.dead?.length || 0}</span>
                        <span class="cat-label">Dead</span>
                    </div>
                    <div class="category-item cat-blocked">
                        <i class="fas fa-ban"></i>
                        <span class="cat-count">${categories.blocked?.length || 0}</span>
                        <span class="cat-label">Blocked</span>
                    </div>
                    <div class="category-item cat-unknown">
                        <i class="fas fa-question-circle"></i>
                        <span class="cat-count">${categories.unknown?.length || 0}</span>
                        <span class="cat-label">Unknown</span>
                    </div>
                </div>
            </div>
        `;
    },
    
    /**
     * Bulk import cards
     */
    async bulkImport(file) {
        const formData = new FormData();
        formData.append('file', file);
        
        try {
            const response = await fetch(`${this.apiBase}/advanced/bulk/import`, {
                method: 'POST',
                body: formData
            });
            
            const result = await response.json();
            
            if (result.success) {
                const stats = result.stats;
                this.showSuccess(`Bulk import: ${stats.imported} imported, ${stats.skipped} skipped (${stats.batches} batches)`);
                this.loadDashboardData();
            } else {
                this.showError(result.error || 'Bulk import failed');
            }
        } catch (error) {
            console.error('Bulk import error:', error);
            this.showError('Bulk import failed');
        }
    },
    
    /**
     * Bulk export cards
     */
    async bulkExport(format = 'csv') {
        try {
            const response = await fetch(`${this.apiBase}/advanced/bulk/export`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ format })
            });
            
            const blob = await response.blob();
            this.downloadBlob(blob, `bulk_export.${format}`);
            this.showSuccess('Bulk export downloaded');
        } catch (error) {
            console.error('Bulk export error:', error);
            this.showError('Bulk export failed');
        }
    },
    
    /**
     * Bulk cleanup dead/blocked cards
     */
    async bulkCleanup(categories = ['dead', 'blocked']) {
        if (!confirm(`Delete all cards in categories: ${categories.join(', ')}?`)) return;
        
        try {
            const response = await fetch(`${this.apiBase}/advanced/bulk/cleanup?confirm=true`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ categories })
            });
            
            const result = await response.json();
            
            if (result.success) {
                this.showSuccess(`Cleaned up ${result.stats.deleted} cards`);
                this.loadDashboardData();
            } else {
                this.showError(result.error || 'Cleanup failed');
            }
        } catch (error) {
            console.error('Cleanup error:', error);
            this.showError('Cleanup failed');
        }
    },
    
    /**
     * Get advanced features status
     */
    async loadAdvancedStatus() {
        try {
            const response = await fetch(`${this.apiBase}/advanced/status`);
            const data = await response.json();
            this.state.loadedModules = data.loaded_modules || [];
            return data;
        } catch (error) {
            console.error('Advanced status error:', error);
            return { loaded_modules: [], modules_status: {} };
        }
    },
    
    /**
     * Check if a module is loaded
     */
    isModuleLoaded(moduleName) {
        return (this.state.loadedModules || []).includes(moduleName);
    },
    
    /**
     * Show advanced features panel
     */
    async showAdvancedPanel() {
        const status = await this.loadAdvancedStatus();
        const modules = status.modules_status || {};
        
        // Helper to check if module is loaded
        const isLoaded = (name) => status.loaded_modules?.includes(name);
        const moduleLabel = (name, label) => {
            const loaded = isLoaded(name);
            return `${label} ${loaded ? '' : '<span class="badge badge-secondary">OFF</span>'}`;
        };
        
        const modalHtml = `
            <div class="modal fade" id="cc-advanced-modal" tabindex="-1">
                <div class="modal-dialog modal-xl">
                    <div class="modal-content">
                        <div class="modal-header">
                            <h5 class="modal-title"><i class="fas fa-cogs"></i> Advanced Features</h5>
                            <button type="button" class="close" data-dismiss="modal">&times;</button>
                        </div>
                        <div class="modal-body">
                            <!-- Modules Status Banner -->
                            <div class="alert alert-info mb-3">
                                <strong>Modules chargés:</strong> 
                                ${status.loaded_modules?.length ? status.loaded_modules.join(', ') : '<em>Aucun module optionnel activé</em>'}
                                <br><small class="text-muted">Activez les modules dans la config: <code>modules.xxx = true</code></small>
                            </div>
                            
                            <ul class="nav nav-tabs nav-tabs-scrollable" role="tablist">
                                <li class="nav-item">
                                    <a class="nav-link active ${isLoaded('bin_checker') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-bin">
                                        BIN Checker ${isLoaded('bin_checker') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('threeds_handler') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-3ds">
                                        3D Secure ${isLoaded('threeds_handler') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('smart_tester') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-smart">
                                        Smart Testing ${isLoaded('smart_tester') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('categorizer') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-category">
                                        Categories ${isLoaded('categorizer') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('bulk_operations') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-bulk">
                                        Bulk Ops ${isLoaded('bulk_operations') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('extended_features') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-extended">
                                        Extended ${isLoaded('extended_features') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('auth_mode') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-auth">
                                        Auth Mode ${isLoaded('auth_mode') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link ${isLoaded('threeds_advanced') ? '' : 'text-muted'}" data-toggle="tab" href="#cc-tab-3ds-adv">
                                        3DS Advanced ${isLoaded('threeds_advanced') ? '' : '<i class="fas fa-lock"></i>'}
                                    </a>
                                </li>
                                <li class="nav-item">
                                    <a class="nav-link" data-toggle="tab" href="#cc-tab-recommendations">
                                        <i class="fas fa-lightbulb text-warning"></i> Recommendations
                                    </a>
                                </li>
                            </ul>
                            
                            <div class="tab-content pt-3">
                                <!-- BIN Tab -->
                                <div class="tab-pane fade show active" id="cc-tab-bin">
                                    <div class="row">
                                        <div class="col-md-6">
                                            <h6>BIN Lookup</h6>
                                            <div class="input-group mb-3">
                                                <input type="text" id="cc-bin-input" class="form-control" placeholder="Enter card number or BIN">
                                                <div class="input-group-append">
                                                    <button class="btn btn-primary" onclick="CardChecker.lookupBINUI()">Lookup</button>
                                                </div>
                                            </div>
                                            <div id="cc-bin-result"></div>
                                        </div>
                                        <div class="col-md-6">
                                            <h6>BIN Statistics</h6>
                                            <div id="cc-bin-stats">Loading...</div>
                                            <button class="btn btn-sm btn-outline-primary mt-2" onclick="CardChecker.loadBINStatistics()">
                                                <i class="fas fa-sync"></i> Refresh
                                            </button>
                                        </div>
                                    </div>
                                    <hr>
                                    <h6>Filter by Country</h6>
                                    <div class="input-group" style="max-width: 300px;">
                                        <input type="text" id="cc-country-filter" class="form-control" placeholder="Country code (e.g., US, FR)">
                                        <div class="input-group-append">
                                            <button class="btn btn-primary" onclick="CardChecker.filterCardsByCountry(document.getElementById('cc-country-filter').value)">Filter</button>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- 3DS Tab -->
                                <div class="tab-pane fade" id="cc-tab-3ds">
                                    <div class="row">
                                        <div class="col-md-6">
                                            <h6>Check Site 3DS</h6>
                                            <div class="input-group mb-3">
                                                <input type="text" id="cc-3ds-site" class="form-control" placeholder="Site name">
                                                <div class="input-group-append">
                                                    <button class="btn btn-primary" onclick="CardChecker.check3DSUI()">Check</button>
                                                </div>
                                            </div>
                                            <div id="cc-3ds-result"></div>
                                        </div>
                                        <div class="col-md-6">
                                            <h6>3DS Statistics</h6>
                                            <div id="cc-3ds-stats">Loading...</div>
                                            <button class="btn btn-sm btn-outline-primary mt-2" onclick="CardChecker.load3DSStatistics()">
                                                <i class="fas fa-sync"></i> Refresh
                                            </button>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- Smart Testing Tab -->
                                <div class="tab-pane fade" id="cc-tab-smart">
                                    <div class="row">
                                        <div class="col-md-12">
                                            <div class="d-flex justify-content-between mb-3">
                                                <h6>Smart Testing</h6>
                                                <div>
                                                    <button class="btn btn-success" onclick="CardChecker.prioritizeCards()">
                                                        <i class="fas fa-sort-amount-up"></i> Prioritize Cards
                                                    </button>
                                                    <button class="btn btn-outline-primary" onclick="CardChecker.loadSuccessPatterns()">
                                                        <i class="fas fa-sync"></i> Load Patterns
                                                    </button>
                                                </div>
                                            </div>
                                            <div id="cc-patterns">
                                                <p class="text-muted">Click "Load Patterns" to see success patterns</p>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- Categories Tab -->
                                <div class="tab-pane fade" id="cc-tab-category">
                                    <div class="d-flex justify-content-between mb-3">
                                        <h6>Card Categories</h6>
                                        <button class="btn btn-primary" onclick="CardChecker.categorizeCards()">
                                            <i class="fas fa-tags"></i> Categorize All
                                        </button>
                                    </div>
                                    <div id="cc-categories">
                                        <p class="text-muted">Click "Categorize All" to analyze cards</p>
                                    </div>
                                </div>
                                
                                <!-- Bulk Operations Tab -->
                                <div class="tab-pane fade" id="cc-tab-bulk">
                                    <div class="row">
                                        <div class="col-md-4">
                                            <h6>Bulk Import</h6>
                                            <p class="text-muted small">Import large card files (10k+)</p>
                                            <button class="btn btn-primary" onclick="CardChecker.showBulkImportDialog()">
                                                <i class="fas fa-upload"></i> Bulk Import
                                            </button>
                                        </div>
                                        <div class="col-md-4">
                                            <h6>Bulk Export</h6>
                                            <p class="text-muted small">Export all cards efficiently</p>
                                            <button class="btn btn-success" onclick="CardChecker.bulkExport('csv')">
                                                <i class="fas fa-file-csv"></i> Export CSV
                                            </button>
                                            <button class="btn btn-success" onclick="CardChecker.bulkExport('json')">
                                                <i class="fas fa-file-code"></i> Export JSON
                                            </button>
                                        </div>
                                        <div class="col-md-4">
                                            <h6>Bulk Cleanup</h6>
                                            <p class="text-muted small">Remove dead/blocked cards</p>
                                            <button class="btn btn-danger" onclick="CardChecker.bulkCleanup(['dead', 'blocked'])">
                                                <i class="fas fa-trash"></i> Clean Dead/Blocked
                                            </button>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- Extended Features Tab (Phase 13) -->
                                <div class="tab-pane fade" id="cc-tab-extended">
                                    <div class="row">
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-database"></i> Extended BIN Database</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <div class="input-group mb-2">
                                                        <input type="text" id="cc-ext-bin-input" class="form-control" placeholder="BIN (6 digits)">
                                                        <div class="input-group-append">
                                                            <button class="btn btn-primary" onclick="CardChecker.lookupExtendedBIN()">Lookup</button>
                                                        </div>
                                                    </div>
                                                    <div id="cc-ext-bin-result"></div>
                                                    <hr>
                                                    <button class="btn btn-sm btn-outline-success" onclick="CardChecker.showBestBINs()">
                                                        <i class="fas fa-star"></i> Best BINs
                                                    </button>
                                                    <button class="btn btn-sm btn-outline-info" onclick="CardChecker.loadExtendedBINStats()">
                                                        <i class="fas fa-chart-bar"></i> Statistics
                                                    </button>
                                                </div>
                                            </div>
                                        </div>
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-chart-line"></i> Site Analysis</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <button class="btn btn-sm btn-outline-primary mb-2" onclick="CardChecker.loadRecommendedSites()">
                                                        <i class="fas fa-thumbs-up"></i> Recommended Sites
                                                    </button>
                                                    <button class="btn btn-sm btn-outline-info mb-2" onclick="CardChecker.loadSiteStats()">
                                                        <i class="fas fa-chart-bar"></i> Statistics
                                                    </button>
                                                    <div id="cc-site-analysis"></div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="row">
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-bell"></i> Webhooks</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <button class="btn btn-sm btn-success mb-2" onclick="CardChecker.showCreateWebhook()">
                                                        <i class="fas fa-plus"></i> Add Webhook
                                                    </button>
                                                    <button class="btn btn-sm btn-outline-primary mb-2" onclick="CardChecker.loadWebhooks()">
                                                        <i class="fas fa-list"></i> List Webhooks
                                                    </button>
                                                    <div id="cc-webhooks-list"></div>
                                                </div>
                                            </div>
                                        </div>
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-clock"></i> Scheduled Tasks</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <button class="btn btn-sm btn-success mb-2" onclick="CardChecker.showCreateTask()">
                                                        <i class="fas fa-plus"></i> Add Task
                                                    </button>
                                                    <button class="btn btn-sm btn-outline-primary mb-2" onclick="CardChecker.loadScheduledTasks()">
                                                        <i class="fas fa-list"></i> List Tasks
                                                    </button>
                                                    <div id="cc-tasks-list"></div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- Auth Mode Tab (Phase 16) -->
                                <div class="tab-pane fade" id="cc-tab-auth">
                                    <div class="row">
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-key"></i> Auth-Only Mode</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <div class="custom-control custom-switch mb-3">
                                                        <input type="checkbox" class="custom-control-input" id="cc-auth-mode-toggle">
                                                        <label class="custom-control-label" for="cc-auth-mode-toggle">
                                                            Enable Auth-Only Mode
                                                        </label>
                                                    </div>
                                                    <p class="text-muted small">
                                                        Auth-only mode verifies cards without completing purchases.
                                                        Uses $0 or $1 auth with immediate void.
                                                    </p>
                                                    <div id="cc-auth-status"></div>
                                                </div>
                                            </div>
                                            <h6><i class="fas fa-chart-pie"></i> Auth Statistics</h6>
                                            <div id="cc-auth-stats">
                                                <button class="btn btn-sm btn-outline-primary" onclick="CardChecker.loadAuthStats()">
                                                    <i class="fas fa-sync"></i> Load Stats
                                                </button>
                                            </div>
                                        </div>
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-store"></i> Auth-Compatible Sites</h6>
                                            <div class="card">
                                                <div class="card-body">
                                                    <button class="btn btn-sm btn-success mb-2" onclick="CardChecker.showAddAuthSite()">
                                                        <i class="fas fa-plus"></i> Add Site
                                                    </button>
                                                    <button class="btn btn-sm btn-outline-primary mb-2" onclick="CardChecker.loadAuthSites()">
                                                        <i class="fas fa-sync"></i> Refresh
                                                    </button>
                                                    <div id="cc-auth-sites" style="max-height: 300px; overflow-y: auto;"></div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- 3DS Advanced Tab (Phase 17) -->
                                <div class="tab-pane fade" id="cc-tab-3ds-adv">
                                    <div class="row">
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-shield-alt"></i> 3DS Prediction</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <div class="input-group mb-2">
                                                        <input type="text" id="cc-3ds-predict-input" class="form-control" placeholder="Card number">
                                                        <div class="input-group-append">
                                                            <button class="btn btn-primary" onclick="CardChecker.predict3DS()">Predict</button>
                                                        </div>
                                                    </div>
                                                    <div id="cc-3ds-prediction"></div>
                                                </div>
                                            </div>
                                            <h6><i class="fas fa-filter"></i> Filter Cards by 3DS</h6>
                                            <div class="btn-group mb-3">
                                                <button class="btn btn-sm btn-outline-success" onclick="CardChecker.get3DSFreeCards()">
                                                    <i class="fas fa-unlock"></i> 3DS-Free Cards
                                                </button>
                                                <button class="btn btn-sm btn-outline-warning" onclick="CardChecker.filter3DSCards(true)">
                                                    <i class="fas fa-lock"></i> 3DS Required Cards
                                                </button>
                                            </div>
                                            <div id="cc-3ds-filtered-cards"></div>
                                        </div>
                                        <div class="col-md-6">
                                            <h6><i class="fas fa-database"></i> BIN 3DS Profiles</h6>
                                            <div class="card mb-3">
                                                <div class="card-body">
                                                    <div class="input-group mb-2">
                                                        <input type="text" id="cc-bin-3ds-input" class="form-control" placeholder="BIN (6 digits)">
                                                        <div class="input-group-append">
                                                            <button class="btn btn-info" onclick="CardChecker.getBIN3DSProfile()">Get Profile</button>
                                                        </div>
                                                    </div>
                                                    <div id="cc-bin-3ds-profile"></div>
                                                </div>
                                            </div>
                                            <h6><i class="fas fa-chart-bar"></i> 3DS Statistics</h6>
                                            <div id="cc-3ds-adv-stats">
                                                <button class="btn btn-sm btn-outline-primary" onclick="CardChecker.load3DSAdvStats()">
                                                    <i class="fas fa-sync"></i> Load Stats
                                                </button>
                                            </div>
                                        </div>
                                    </div>
                                    <hr>
                                    <h6><i class="fas fa-info-circle"></i> 3DS Information</h6>
                                    <div class="row">
                                        <div class="col-md-4">
                                            <strong>Versions:</strong>
                                            <ul class="small">
                                                <li>1.0 - Legacy (redirect)</li>
                                                <li>2.0/2.1 - Modern (iframe/frictionless)</li>
                                                <li>2.2 - Latest with SCA exemptions</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-4">
                                            <strong>Flows:</strong>
                                            <ul class="small">
                                                <li><span class="badge badge-success">Frictionless</span> - No user interaction</li>
                                                <li><span class="badge badge-warning">Challenge</span> - OTP/biometric required</li>
                                                <li><span class="badge badge-info">Exemption</span> - SCA bypass</li>
                                            </ul>
                                        </div>
                                        <div class="col-md-4">
                                            <strong>OTP Types:</strong>
                                            <ul class="small">
                                                <li>SMS / Email code</li>
                                                <li>App notification / approval</li>
                                                <li>Biometric (fingerprint/face)</li>
                                            </ul>
                                        </div>
                                    </div>
                                </div>
                                
                                <!-- Recommendations Tab (Phase 25) -->
                                <div class="tab-pane fade" id="cc-tab-recommendations">
                                    <div class="row mb-3">
                                        <div class="col-12">
                                            <div class="d-flex justify-content-between align-items-center">
                                                <h5><i class="fas fa-lightbulb text-warning"></i> Smart Recommendations</h5>
                                                <button class="btn btn-primary btn-sm" onclick="CardChecker.loadRecommendations()">
                                                    <i class="fas fa-sync"></i> Refresh All
                                                </button>
                                            </div>
                                            <p class="text-muted small">Intelligent analysis of which BINs work best on which sites, based on your test history.</p>
                                        </div>
                                    </div>
                                    
                                    <!-- Overview Cards -->
                                    <div class="row mb-3" id="cc-recommendations-overview">
                                        <div class="col-md-3">
                                            <div class="card bg-success text-white">
                                                <div class="card-body text-center">
                                                    <h4 id="cc-rec-top-bin">-</h4>
                                                    <small>Best BIN</small>
                                                </div>
                                            </div>
                                        </div>
                                        <div class="col-md-3">
                                            <div class="card bg-info text-white">
                                                <div class="card-body text-center">
                                                    <h4 id="cc-rec-top-site">-</h4>
                                                    <small>Best Site</small>
                                                </div>
                                            </div>
                                        </div>
                                        <div class="col-md-3">
                                            <div class="card bg-warning">
                                                <div class="card-body text-center">
                                                    <h4 id="cc-rec-2d-rate">-</h4>
                                                    <small>2D Success Rate</small>
                                                </div>
                                            </div>
                                        </div>
                                        <div class="col-md-3">
                                            <div class="card bg-secondary text-white">
                                                <div class="card-body text-center">
                                                    <h4 id="cc-rec-untested">-</h4>
                                                    <small>Cards to Test</small>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <div class="row">
                                        <!-- Top BINs -->
                                        <div class="col-md-6">
                                            <div class="card mb-3">
                                                <div class="card-header bg-success text-white">
                                                    <i class="fas fa-trophy"></i> Top Performing BINs
                                                </div>
                                                <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                                                    <div id="cc-rec-top-bins">
                                                        <p class="text-muted">Click Refresh to load...</p>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                        
                                        <!-- Top Sites -->
                                        <div class="col-md-6">
                                            <div class="card mb-3">
                                                <div class="card-header bg-info text-white">
                                                    <i class="fas fa-store"></i> Top Performing Sites
                                                </div>
                                                <div class="card-body" style="max-height: 300px; overflow-y: auto;">
                                                    <div id="cc-rec-top-sites">
                                                        <p class="text-muted">Click Refresh to load...</p>
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <div class="row">
                                        <!-- BIN Lookup -->
                                        <div class="col-md-6">
                                            <div class="card mb-3">
                                                <div class="card-header">
                                                    <i class="fas fa-search"></i> Find Best Sites for a BIN
                                                </div>
                                                <div class="card-body">
                                                    <div class="input-group mb-2">
                                                        <input type="text" id="cc-rec-bin-input" class="form-control" placeholder="Enter BIN (6 digits)">
                                                        <div class="input-group-append">
                                                            <button class="btn btn-primary" onclick="CardChecker.findBestSitesForBin()">
                                                                <i class="fas fa-search"></i> Find
                                                            </button>
                                                        </div>
                                                    </div>
                                                    <div id="cc-rec-bin-results" style="max-height: 250px; overflow-y: auto;"></div>
                                                </div>
                                            </div>
                                        </div>
                                        
                                        <!-- Site Lookup -->
                                        <div class="col-md-6">
                                            <div class="card mb-3">
                                                <div class="card-header">
                                                    <i class="fas fa-search"></i> Find Best BINs for a Site
                                                </div>
                                                <div class="card-body">
                                                    <div class="input-group mb-2">
                                                        <input type="text" id="cc-rec-site-input" class="form-control" placeholder="Enter site name">
                                                        <div class="input-group-append">
                                                            <button class="btn btn-primary" onclick="CardChecker.findBestBinsForSite()">
                                                                <i class="fas fa-search"></i> Find
                                                            </button>
                                                        </div>
                                                    </div>
                                                    <div id="cc-rec-site-results" style="max-height: 250px; overflow-y: auto;"></div>
                                                </div>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- BIN×Site Matrix -->
                                    <div class="card">
                                        <div class="card-header d-flex justify-content-between align-items-center">
                                            <span><i class="fas fa-th"></i> BIN × Site Matrix</span>
                                            <button class="btn btn-sm btn-outline-primary" onclick="CardChecker.loadBinSiteMatrix()">
                                                <i class="fas fa-sync"></i> Load Matrix
                                            </button>
                                        </div>
                                        <div class="card-body">
                                            <div id="cc-rec-matrix" style="max-height: 400px; overflow: auto;">
                                                <p class="text-muted">Shows which BINs perform best on each site. Click Load Matrix to analyze.</p>
                                            </div>
                                        </div>
                                    </div>
                                    
                                    <!-- AI Recommendations -->
                                    <div class="card mt-3">
                                        <div class="card-header bg-warning">
                                            <i class="fas fa-robot"></i> AI Recommendations
                                        </div>
                                        <div class="card-body">
                                            <div id="cc-rec-ai-suggestions">
                                                <ul class="list-group list-group-flush" id="cc-rec-suggestions-list">
                                                    <li class="list-group-item text-muted">Loading recommendations...</li>
                                                </ul>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        const existing = document.getElementById('cc-advanced-modal');
        if (existing) existing.remove();
        
        document.body.insertAdjacentHTML('beforeend', modalHtml);
        
        const modal = document.getElementById('cc-advanced-modal');
        if (window.jQuery && jQuery.fn.modal) {
            jQuery(modal).modal('show');
        } else {
            modal.style.display = 'block';
            modal.classList.add('show');
        }
        
        // Load initial data
        this.loadBINStatistics();
        this.load3DSStatistics();
        
        // Bind auth mode toggle
        const authToggle = document.getElementById('cc-auth-mode-toggle');
        if (authToggle) {
            authToggle.addEventListener('change', (e) => this.setAuthMode(e.target.checked));
            // Load current status
            this.loadAuthStatus();
        }
    },
    
    /**
     * Lookup BIN from UI
     */
    async lookupBINUI() {
        const input = document.getElementById('cc-bin-input');
        const resultDiv = document.getElementById('cc-bin-result');
        
        if (!input.value) {
            resultDiv.innerHTML = '<p class="text-danger">Enter a card number</p>';
            return;
        }
        
        resultDiv.innerHTML = '<p class="text-muted">Looking up...</p>';
        
        const info = await this.lookupBIN(input.value);
        
        if (info) {
            resultDiv.innerHTML = `
                <div class="card">
                    <div class="card-body">
                        <table class="table table-sm mb-0">
                            <tr><td><strong>BIN</strong></td><td>${info.bin}</td></tr>
                            <tr><td><strong>Type</strong></td><td><span class="badge badge-${this.getCardTypeBadge(info.card_type)}">${info.card_type}</span></td></tr>
                            <tr><td><strong>Category</strong></td><td>${info.card_category}</td></tr>
                            <tr><td><strong>Country</strong></td><td>${info.country || '-'} (${info.country_code || '-'})</td></tr>
                            <tr><td><strong>Bank</strong></td><td>${info.bank_name || '-'}</td></tr>
                            <tr><td><strong>Prepaid</strong></td><td>${info.is_prepaid ? 'Yes' : 'No'}</td></tr>
                            <tr><td><strong>Confidence</strong></td><td>${(info.confidence * 100).toFixed(0)}%</td></tr>
                        </table>
                    </div>
                </div>
            `;
        } else {
            resultDiv.innerHTML = '<p class="text-danger">Lookup failed</p>';
        }
    },
    
    /**
     * Check 3DS from UI
     */
    async check3DSUI() {
        const input = document.getElementById('cc-3ds-site');
        const resultDiv = document.getElementById('cc-3ds-result');
        
        if (!input.value) {
            resultDiv.innerHTML = '<p class="text-danger">Enter a site name</p>';
            return;
        }
        
        resultDiv.innerHTML = '<p class="text-muted">Checking...</p>';
        
        const info = await this.check3DS(input.value);
        
        if (info) {
            resultDiv.innerHTML = `
                <div class="card">
                    <div class="card-body">
                        <p>
                            <strong>3DS Required:</strong> 
                            <span class="badge badge-${info.requires_3ds ? 'warning' : 'success'}">
                                ${info.requires_3ds ? 'Yes' : 'No'}
                            </span>
                        </p>
                        ${info.info ? `
                            <table class="table table-sm mb-0">
                                <tr><td>Version</td><td>${info.info.version || '-'}</td></tr>
                                <tr><td>Challenge</td><td>${info.info.challenge_type || '-'}</td></tr>
                            </table>
                        ` : ''}
                    </div>
                </div>
            `;
        } else {
            resultDiv.innerHTML = '<p class="text-danger">Check failed</p>';
        }
    },
    
    /**
     * Show bulk import dialog
     */
    showBulkImportDialog() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.csv,.json,.txt';
        input.onchange = (e) => {
            if (e.target.files[0]) {
                this.bulkImport(e.target.files[0]);
            }
        };
        input.click();
    },
    
    /**
     * Get category badge class
     */
    getCategoryBadge(category) {
        const badges = {
            'live': 'success',
            'partial': 'warning',
            'dead': 'danger',
            'blocked': 'dark',
            'unknown': 'secondary'
        };
        return badges[category] || 'secondary';
    },
    
    // ==================== Phase 13: Extended Features ====================
    
    /**
     * Lookup BIN in extended database
     */
    async lookupExtendedBIN() {
        const input = document.getElementById('cc-ext-bin-input');
        const resultDiv = document.getElementById('cc-ext-bin-result');
        
        if (!input.value) {
            resultDiv.innerHTML = '<p class="text-danger small">Enter a BIN</p>';
            return;
        }
        
        try {
            const response = await fetch(`${this.apiBase}/extended/bin-db/lookup`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ bin: input.value })
            });
            const data = await response.json();
            
            if (data.error) {
                resultDiv.innerHTML = `<p class="text-danger small">${data.error}</p>`;
                return;
            }
            
            if (!data.found && data.found === false) {
                resultDiv.innerHTML = '<p class="text-muted small">BIN not found in database</p>';
                return;
            }
            
            resultDiv.innerHTML = `
                <table class="table table-sm small">
                    <tr><td>Bank</td><td>${data.bank_name || '-'}</td></tr>
                    <tr><td>Country</td><td>${data.country || '-'} (${data.country_code || '-'})</td></tr>
                    <tr><td>Brand</td><td>${data.card_brand || '-'}</td></tr>
                    <tr><td>Type</td><td>${data.card_type || '-'}</td></tr>
                    <tr><td>Level</td><td>${data.card_level || '-'}</td></tr>
                    <tr><td>Prepaid</td><td>${data.is_prepaid ? 'Yes' : 'No'}</td></tr>
                    <tr><td>3DS Likely</td><td>${data.three_ds_likely ? 'Yes' : 'No'}</td></tr>
                    <tr><td>Quality</td><td>${(data.quality_score || 0).toFixed(0)}%</td></tr>
                    <tr><td>Success Rate</td><td>${(data.success_rate || 0).toFixed(1)}%</td></tr>
                    <tr><td>Blacklisted</td><td>${data.is_blacklisted ? '<span class="badge badge-danger">Yes</span>' : 'No'}</td></tr>
                </table>
            `;
        } catch (error) {
            resultDiv.innerHTML = `<p class="text-danger small">Error: ${error.message}</p>`;
        }
    },
    
    /**
     * Show best BINs
     */
    async showBestBINs() {
        try {
            const response = await fetch(`${this.apiBase}/extended/bin-db/best?limit=10`);
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            const resultDiv = document.getElementById('cc-ext-bin-result');
            if (data.bins && data.bins.length > 0) {
                resultDiv.innerHTML = `
                    <h6 class="small">Top Performing BINs</h6>
                    <table class="table table-sm small">
                        <thead><tr><th>BIN</th><th>Success</th><th>Tests</th></tr></thead>
                        <tbody>
                            ${data.bins.map(b => `
                                <tr>
                                    <td>${b.bin}</td>
                                    <td>${(b.success_rate || 0).toFixed(1)}%</td>
                                    <td>${b.test_count}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
            } else {
                resultDiv.innerHTML = '<p class="text-muted small">No BINs with enough tests yet</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load extended BIN statistics
     */
    async loadExtendedBINStats() {
        try {
            const response = await fetch(`${this.apiBase}/extended/bin-db/statistics`);
            const data = await response.json();
            
            const resultDiv = document.getElementById('cc-ext-bin-result');
            resultDiv.innerHTML = `
                <table class="table table-sm small">
                    <tr><td>Total BINs</td><td>${data.total_bins}</td></tr>
                    <tr><td>Tested</td><td>${data.tested_bins}</td></tr>
                    <tr><td>Blacklisted</td><td>${data.blacklisted}</td></tr>
                    <tr><td>Avg Success</td><td>${(data.avg_success_rate || 0).toFixed(1)}%</td></tr>
                </table>
            `;
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load recommended sites
     */
    async loadRecommendedSites() {
        try {
            const response = await fetch(`${this.apiBase}/extended/site/recommended?limit=10`);
            const data = await response.json();
            
            const resultDiv = document.getElementById('cc-site-analysis');
            if (data.sites && data.sites.length > 0) {
                resultDiv.innerHTML = `
                    <table class="table table-sm small">
                        <thead><tr><th>Site</th><th>Success</th><th>PSP</th></tr></thead>
                        <tbody>
                            ${data.sites.map(s => `
                                <tr>
                                    <td>${s.site_name}</td>
                                    <td>${(s.success_rate || 0).toFixed(1)}%</td>
                                    <td>${s.psp || '-'}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
            } else {
                resultDiv.innerHTML = '<p class="text-muted small">No site data yet</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load site statistics
     */
    async loadSiteStats() {
        try {
            const response = await fetch(`${this.apiBase}/extended/site/statistics`);
            const data = await response.json();
            
            const resultDiv = document.getElementById('cc-site-analysis');
            resultDiv.innerHTML = `
                <table class="table table-sm small">
                    <tr><td>Total Sites</td><td>${data.total_sites}</td></tr>
                    <tr><td>Tested</td><td>${data.sites_with_tests}</td></tr>
                    <tr><td>Avg Success</td><td>${(data.avg_success_rate || 0).toFixed(1)}%</td></tr>
                </table>
                <p class="small"><strong>Easiest:</strong> ${(data.easiest_sites || []).join(', ') || '-'}</p>
                <p class="small"><strong>Hardest:</strong> ${(data.hardest_sites || []).join(', ') || '-'}</p>
            `;
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Show create webhook dialog
     */
    showCreateWebhook() {
        const url = prompt('Webhook URL:');
        if (!url) return;
        
        this.createWebhook(url, ['card_success', 'card_fail', 'session_complete']);
    },
    
    /**
     * Create webhook
     */
    async createWebhook(url, events) {
        try {
            const response = await fetch(`${this.apiBase}/extended/webhooks`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ url, events })
            });
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            this.showSuccess('Webhook created!');
            this.loadWebhooks();
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load webhooks
     */
    async loadWebhooks() {
        try {
            const response = await fetch(`${this.apiBase}/extended/webhooks`);
            const data = await response.json();
            
            const listDiv = document.getElementById('cc-webhooks-list');
            if (data.webhooks && data.webhooks.length > 0) {
                listDiv.innerHTML = `
                    <ul class="list-group small">
                        ${data.webhooks.map(w => `
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                <span class="text-truncate" style="max-width: 200px;">${w.url}</span>
                                <button class="btn btn-sm btn-outline-danger" onclick="CardChecker.deleteWebhook('${w.id}')">
                                    <i class="fas fa-trash"></i>
                                </button>
                            </li>
                        `).join('')}
                    </ul>
                `;
            } else {
                listDiv.innerHTML = '<p class="text-muted small">No webhooks configured</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Delete webhook
     */
    async deleteWebhook(webhookId) {
        if (!confirm('Delete this webhook?')) return;
        
        try {
            await fetch(`${this.apiBase}/extended/webhooks/${webhookId}`, { method: 'DELETE' });
            this.loadWebhooks();
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Show create task dialog
     */
    showCreateTask() {
        const name = prompt('Task name:');
        if (!name) return;
        
        const taskType = prompt('Task type (test_session, retest_failed, cleanup):') || 'test_session';
        
        this.createScheduledTask(name, taskType);
    },
    
    /**
     * Create scheduled task
     */
    async createScheduledTask(name, taskType) {
        try {
            const response = await fetch(`${this.apiBase}/extended/schedule`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, task_type: taskType, schedule: 'daily' })
            });
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            this.showSuccess('Task created!');
            this.loadScheduledTasks();
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load scheduled tasks
     */
    async loadScheduledTasks() {
        try {
            const response = await fetch(`${this.apiBase}/extended/schedule`);
            const data = await response.json();
            
            const listDiv = document.getElementById('cc-tasks-list');
            if (data.tasks && data.tasks.length > 0) {
                listDiv.innerHTML = `
                    <ul class="list-group small">
                        ${data.tasks.map(t => `
                            <li class="list-group-item d-flex justify-content-between align-items-center">
                                <div>
                                    <strong>${t.name}</strong>
                                    <span class="badge badge-${t.enabled ? 'success' : 'secondary'}">${t.enabled ? 'Active' : 'Disabled'}</span>
                                    <br><small class="text-muted">${t.task_type} - ${t.cron}</small>
                                </div>
                                <button class="btn btn-sm btn-outline-danger" onclick="CardChecker.deleteTask('${t.id}')">
                                    <i class="fas fa-trash"></i>
                                </button>
                            </li>
                        `).join('')}
                    </ul>
                `;
            } else {
                listDiv.innerHTML = '<p class="text-muted small">No scheduled tasks</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Delete task
     */
    async deleteTask(taskId) {
        if (!confirm('Delete this task?')) return;
        
        try {
            await fetch(`${this.apiBase}/extended/schedule/${taskId}`, { method: 'DELETE' });
            this.loadScheduledTasks();
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    // ==================== Phase 16: Auth Mode ====================
    
    /**
     * Load auth mode status
     */
    async loadAuthStatus() {
        try {
            const response = await fetch(`${this.apiBase}/auth/mode`);
            const data = await response.json();
            
            if (data.error) return;
            
            const toggle = document.getElementById('cc-auth-mode-toggle');
            if (toggle) {
                toggle.checked = data.auth_only_mode || false;
            }
            
            const statusDiv = document.getElementById('cc-auth-status');
            if (statusDiv) {
                statusDiv.innerHTML = `
                    <span class="badge badge-${data.auth_only_mode ? 'success' : 'secondary'}">
                        ${data.auth_only_mode ? 'Enabled' : 'Disabled'}
                    </span>
                `;
            }
        } catch (error) {
            console.error('Auth status error:', error);
        }
    },
    
    /**
     * Set auth mode
     */
    async setAuthMode(enabled) {
        try {
            const response = await fetch(`${this.apiBase}/auth/mode`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ enabled })
            });
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            this.showSuccess(`Auth mode ${enabled ? 'enabled' : 'disabled'}`);
            this.loadAuthStatus();
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load auth statistics
     */
    async loadAuthStats() {
        try {
            const response = await fetch(`${this.apiBase}/auth/statistics`);
            const data = await response.json();
            
            const statsDiv = document.getElementById('cc-auth-stats');
            statsDiv.innerHTML = `
                <table class="table table-sm small">
                    <tr><td>Total Auths</td><td>${data.total_auths}</td></tr>
                    <tr><td>Success</td><td>${data.success_count}</td></tr>
                    <tr><td>Success Rate</td><td>${(data.success_rate || 0).toFixed(1)}%</td></tr>
                    <tr><td>Voided</td><td>${data.voided_count}</td></tr>
                    <tr><td>Avg Amount</td><td>$${(data.avg_amount || 0).toFixed(2)}</td></tr>
                </table>
            `;
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Load auth sites
     */
    async loadAuthSites() {
        try {
            const response = await fetch(`${this.apiBase}/auth/sites`);
            const data = await response.json();
            
            const listDiv = document.getElementById('cc-auth-sites');
            if (data.sites && data.sites.length > 0) {
                listDiv.innerHTML = `
                    <table class="table table-sm small">
                        <thead><tr><th>Site</th><th>Type</th><th>Success</th></tr></thead>
                        <tbody>
                            ${data.sites.map(s => `
                                <tr>
                                    <td>${s.name}</td>
                                    <td><span class="badge badge-info">${s.auth_type}</span></td>
                                    <td>${(s.success_rate || 0).toFixed(1)}%</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
            } else {
                listDiv.innerHTML = '<p class="text-muted small">No auth sites configured</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Show add auth site dialog
     */
    showAddAuthSite() {
        const name = prompt('Site name:');
        if (!name) return;
        const url = prompt('Site URL:');
        if (!url) return;
        const authType = prompt('Auth type (auth_only, zero_dollar, donation, trial):') || 'auth_only';
        
        this.addAuthSite(name, url, authType);
    },
    
    /**
     * Add auth site
     */
    async addAuthSite(name, url, authType) {
        try {
            const response = await fetch(`${this.apiBase}/auth/sites`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ name, url, auth_type: authType })
            });
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            this.showSuccess('Auth site added!');
            this.loadAuthSites();
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    // ==================== Phase 17: 3DS Advanced ====================
    
    /**
     * Predict 3DS for a card
     */
    async predict3DS() {
        const input = document.getElementById('cc-3ds-predict-input');
        const resultDiv = document.getElementById('cc-3ds-prediction');
        
        if (!input.value) {
            resultDiv.innerHTML = '<p class="text-danger small">Enter a card number</p>';
            return;
        }
        
        try {
            const response = await fetch(`${this.apiBase}/3ds/predict`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ card_number: input.value })
            });
            const data = await response.json();
            
            if (data.error) {
                resultDiv.innerHTML = `<p class="text-danger small">${data.error}</p>`;
                return;
            }
            
            const likelihoodColor = data.likelihood === 'high' ? 'danger' : (data.likelihood === 'medium' ? 'warning' : 'success');
            
            resultDiv.innerHTML = `
                <div class="card">
                    <div class="card-body p-2">
                        <p><strong>BIN:</strong> ${data.bin}</p>
                        <p>
                            <strong>3DS Likelihood:</strong> 
                            <span class="badge badge-${likelihoodColor}">${data.likelihood.toUpperCase()}</span>
                            <span class="small">(${data.likelihood_score.toFixed(0)}%)</span>
                        </p>
                        <p><strong>Expected Version:</strong> ${data.expected_version}</p>
                        <p><strong>Expected OTP:</strong> ${data.expected_otp}</p>
                        ${data.always_3ds ? '<p class="text-danger small"><i class="fas fa-exclamation-triangle"></i> This BIN always requires 3DS</p>' : ''}
                        ${data.usually_frictionless ? '<p class="text-success small"><i class="fas fa-check"></i> Usually frictionless</p>' : ''}
                        <p class="small text-muted">${data.recommendation}</p>
                    </div>
                </div>
            `;
        } catch (error) {
            resultDiv.innerHTML = `<p class="text-danger small">Error: ${error.message}</p>`;
        }
    },
    
    /**
     * Get 3DS-free cards
     */
    async get3DSFreeCards() {
        try {
            const response = await fetch(`${this.apiBase}/3ds/cards/3ds-free`);
            const data = await response.json();
            
            const resultDiv = document.getElementById('cc-3ds-filtered-cards');
            if (data.cards && data.cards.length > 0) {
                resultDiv.innerHTML = `
                    <p class="small"><strong>${data.count}</strong> cards likely to pass without 3DS</p>
                    <ul class="list-group small" style="max-height: 200px; overflow-y: auto;">
                        ${data.cards.slice(0, 20).map(c => `
                            <li class="list-group-item py-1">
                                ${this.maskCardNumber(c.number || c.id)} 
                                <span class="badge badge-success">${(c._3ds_prediction?.likelihood_score || 0).toFixed(0)}%</span>
                            </li>
                        `).join('')}
                    </ul>
                `;
            } else {
                resultDiv.innerHTML = '<p class="text-muted small">No 3DS-free cards found</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Filter cards by 3DS requirement
     */
    async filter3DSCards(require3DS) {
        try {
            const response = await fetch(`${this.apiBase}/3ds/cards/filter`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ require_3ds: require3DS })
            });
            const data = await response.json();
            
            const resultDiv = document.getElementById('cc-3ds-filtered-cards');
            if (data.cards && data.cards.length > 0) {
                resultDiv.innerHTML = `
                    <p class="small"><strong>${data.count}</strong> cards ${require3DS ? 'likely requiring' : 'likely without'} 3DS</p>
                    <ul class="list-group small" style="max-height: 200px; overflow-y: auto;">
                        ${data.cards.slice(0, 20).map(c => `
                            <li class="list-group-item py-1">
                                ${this.maskCardNumber(c.number || c.id)} 
                                <span class="badge badge-${require3DS ? 'warning' : 'success'}">${(c._3ds_prediction?.likelihood_score || 0).toFixed(0)}%</span>
                            </li>
                        `).join('')}
                    </ul>
                `;
            } else {
                resultDiv.innerHTML = '<p class="text-muted small">No matching cards found</p>';
            }
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Get BIN 3DS profile
     */
    async getBIN3DSProfile() {
        const input = document.getElementById('cc-bin-3ds-input');
        const resultDiv = document.getElementById('cc-bin-3ds-profile');
        
        if (!input.value) {
            resultDiv.innerHTML = '<p class="text-danger small">Enter a BIN</p>';
            return;
        }
        
        try {
            const response = await fetch(`${this.apiBase}/3ds/bin/${input.value}`);
            const data = await response.json();
            
            if (data.error) {
                resultDiv.innerHTML = `<p class="text-danger small">${data.error}</p>`;
                return;
            }
            
            const profile = data.profile;
            resultDiv.innerHTML = `
                <table class="table table-sm small">
                    <tr><td>BIN</td><td>${data.bin}</td></tr>
                    <tr><td>3DS Score</td><td>${data.score.toFixed(0)}%</td></tr>
                    ${profile ? `
                        <tr><td>Bank</td><td>${profile.bank_name || '-'}</td></tr>
                        <tr><td>Country</td><td>${profile.country || '-'}</td></tr>
                        <tr><td>Always 3DS</td><td>${profile.always_3ds ? '<span class="badge badge-danger">Yes</span>' : 'No'}</td></tr>
                        <tr><td>Usually Frictionless</td><td>${profile.usually_frictionless ? '<span class="badge badge-success">Yes</span>' : 'No'}</td></tr>
                        <tr><td>Usual Version</td><td>${profile.usual_version}</td></tr>
                        <tr><td>Usual OTP</td><td>${profile.usual_otp_type}</td></tr>
                        <tr><td>Success w/ 3DS</td><td>${(profile.success_rate_with_3ds || 0).toFixed(1)}%</td></tr>
                        <tr><td>Success w/o 3DS</td><td>${(profile.success_rate_without_3ds || 0).toFixed(1)}%</td></tr>
                    ` : '<tr><td colspan="2" class="text-muted">No profile data yet</td></tr>'}
                </table>
            `;
        } catch (error) {
            resultDiv.innerHTML = `<p class="text-danger small">Error: ${error.message}</p>`;
        }
    },
    
    /**
     * Load 3DS advanced statistics
     */
    async load3DSAdvStats() {
        try {
            const response = await fetch(`${this.apiBase}/3ds/statistics`);
            const data = await response.json();
            
            const statsDiv = document.getElementById('cc-3ds-adv-stats');
            statsDiv.innerHTML = `
                <table class="table table-sm small">
                    <tr><td>Total Events</td><td>${data.total_events}</td></tr>
                    <tr><td>With 3DS</td><td>${data.with_3ds}</td></tr>
                    <tr><td>Without 3DS</td><td>${data.without_3ds}</td></tr>
                    <tr><td>Frictionless</td><td>${data.frictionless}</td></tr>
                    <tr><td>Challenge</td><td>${data.challenge}</td></tr>
                    <tr><td>Success w/ 3DS</td><td>${(data.success_rate_with_3ds || 0).toFixed(1)}%</td></tr>
                    <tr><td>Success w/o 3DS</td><td>${(data.success_rate_without_3ds || 0).toFixed(1)}%</td></tr>
                </table>
            `;
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    // ==================== RECOMMENDATIONS (Phase 25) ====================
    
    /**
     * Load all recommendations data
     */
    async loadRecommendations() {
        try {
            const response = await fetch(`${this.apiBase}/recommendations/overview`);
            const data = await response.json();
            
            if (data.error) {
                this.showError(data.error);
                return;
            }
            
            // Update overview cards
            if (data.top_bins && data.top_bins.length > 0) {
                document.getElementById('cc-rec-top-bin').textContent = 
                    `${data.top_bins[0].bin} (${data.top_bins[0].rate}%)`;
            }
            
            if (data.top_sites && data.top_sites.length > 0) {
                document.getElementById('cc-rec-top-site').textContent = 
                    `${data.top_sites[0].site.substring(0, 15)}...`;
            }
            
            document.getElementById('cc-rec-2d-rate').textContent = 
                `${(data.threeds_summary?.success_rate_without_3ds || 0).toFixed(1)}%`;
            
            document.getElementById('cc-rec-untested').textContent = 
                data.untested_cards_count || 0;
            
            // Render top BINs
            const topBinsDiv = document.getElementById('cc-rec-top-bins');
            if (data.top_bins && data.top_bins.length > 0) {
                topBinsDiv.innerHTML = `
                    <table class="table table-sm small">
                        <thead><tr><th>BIN</th><th>Success</th><th>Tests</th></tr></thead>
                        <tbody>
                            ${data.top_bins.map(b => `
                                <tr onclick="CardChecker.findBestSitesForBinQuick('${b.bin}')" style="cursor:pointer">
                                    <td><code>${b.bin}</code></td>
                                    <td><span class="badge badge-${b.rate >= 70 ? 'success' : b.rate >= 40 ? 'warning' : 'danger'}">${b.rate}%</span></td>
                                    <td>${b.tests}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
            } else {
                topBinsDiv.innerHTML = '<p class="text-muted">No test data yet. Run some tests first!</p>';
            }
            
            // Render top sites
            const topSitesDiv = document.getElementById('cc-rec-top-sites');
            if (data.top_sites && data.top_sites.length > 0) {
                topSitesDiv.innerHTML = `
                    <table class="table table-sm small">
                        <thead><tr><th>Site</th><th>Success</th><th>Tests</th></tr></thead>
                        <tbody>
                            ${data.top_sites.map(s => `
                                <tr onclick="CardChecker.findBestBinsForSiteQuick('${s.site}')" style="cursor:pointer">
                                    <td>${s.site}</td>
                                    <td><span class="badge badge-${s.rate >= 70 ? 'success' : s.rate >= 40 ? 'warning' : 'danger'}">${s.rate}%</span></td>
                                    <td>${s.tests}</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                `;
            } else {
                topSitesDiv.innerHTML = '<p class="text-muted">No test data yet. Run some tests first!</p>';
            }
            
            // Render AI suggestions
            const suggestionsDiv = document.getElementById('cc-rec-suggestions-list');
            if (data.recommendations && data.recommendations.length > 0) {
                suggestionsDiv.innerHTML = data.recommendations
                    .filter(r => r && r.trim())
                    .map(r => `<li class="list-group-item"><i class="fas fa-lightbulb text-warning mr-2"></i>${r}</li>`)
                    .join('');
            }
            
        } catch (error) {
            this.showError(error.message);
        }
    },
    
    /**
     * Find best sites for a given BIN
     */
    async findBestSitesForBin() {
        const input = document.getElementById('cc-rec-bin-input');
        const bin = input.value.trim();
        
        if (!bin || bin.length < 6) {
            alert('Please enter at least 6 digits');
            return;
        }
        
        await this.findBestSitesForBinQuick(bin);
    },
    
    async findBestSitesForBinQuick(bin) {
        const resultDiv = document.getElementById('cc-rec-bin-results');
        resultDiv.innerHTML = '<p class="text-muted">Loading...</p>';
        
        try {
            const response = await fetch(`${this.apiBase}/recommendations/best-site-for-bin/${bin}`);
            const data = await response.json();
            
            if (data.error) {
                resultDiv.innerHTML = `<p class="text-danger">${data.error}</p>`;
                return;
            }
            
            if (!data.sites || data.sites.length === 0) {
                resultDiv.innerHTML = `<p class="text-muted">No test data for BIN ${bin}</p>`;
                return;
            }
            
            // 3DS info
            let threeDsInfo = '';
            if (data.threeds_info && data.threeds_info.likelihood_score !== undefined) {
                const score = data.threeds_info.likelihood_score;
                threeDsInfo = `
                    <div class="alert alert-${score > 70 ? 'warning' : score > 30 ? 'info' : 'success'} py-1 small mb-2">
                        <strong>3DS Likelihood:</strong> ${score.toFixed(0)}% 
                        (${data.threeds_info.likelihood || 'unknown'})
                        ${data.threeds_info.recommendation ? `<br><em>${data.threeds_info.recommendation}</em>` : ''}
                    </div>
                `;
            }
            
            resultDiv.innerHTML = `
                ${threeDsInfo}
                <p class="small mb-1"><strong>BIN ${bin}</strong> - ${data.total_tests} tests</p>
                ${data.best_site ? `<p class="small text-success mb-2"><i class="fas fa-star"></i> Best: ${data.best_site.site} (${data.best_site.success_rate}%)</p>` : ''}
                <table class="table table-sm small">
                    <thead><tr><th>Site</th><th>Rate</th><th>3DS</th><th>Status</th></tr></thead>
                    <tbody>
                        ${data.sites.map(s => `
                            <tr>
                                <td>${s.site}</td>
                                <td>${s.success_rate}%</td>
                                <td>${s.threeds_rate}%</td>
                                <td><span class="badge badge-${s.recommendation === 'excellent' ? 'success' : s.recommendation === 'good' ? 'info' : s.recommendation === 'fair' ? 'warning' : 'danger'}">${s.recommendation}</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            `;
        } catch (error) {
            resultDiv.innerHTML = `<p class="text-danger">${error.message}</p>`;
        }
    },
    
    /**
     * Find best BINs for a given site
     */
    async findBestBinsForSite() {
        const input = document.getElementById('cc-rec-site-input');
        const site = input.value.trim();
        
        if (!site) {
            alert('Please enter a site name');
            return;
        }
        
        await this.findBestBinsForSiteQuick(site);
    },
    
    async findBestBinsForSiteQuick(site) {
        const resultDiv = document.getElementById('cc-rec-site-results');
        resultDiv.innerHTML = '<p class="text-muted">Loading...</p>';
        
        try {
            const response = await fetch(`${this.apiBase}/recommendations/best-bin-for-site/${encodeURIComponent(site)}`);
            const data = await response.json();
            
            if (data.error) {
                resultDiv.innerHTML = `<p class="text-danger">${data.error}</p>`;
                return;
            }
            
            if (!data.bins || data.bins.length === 0) {
                resultDiv.innerHTML = `<p class="text-muted">No test data for site "${site}"</p>`;
                return;
            }
            
            resultDiv.innerHTML = `
                <p class="small mb-1"><strong>${site}</strong> - ${data.total_tests} tests</p>
                ${data.best_bin ? `<p class="small text-success mb-2"><i class="fas fa-star"></i> Best BIN: <code>${data.best_bin.bin}</code> (${data.best_bin.success_rate}%)</p>` : ''}
                <table class="table table-sm small">
                    <thead><tr><th>BIN</th><th>Rate</th><th>Tests</th><th>Status</th></tr></thead>
                    <tbody>
                        ${data.bins.map(b => `
                            <tr>
                                <td><code>${b.bin}</code></td>
                                <td>${b.success_rate}%</td>
                                <td>${b.tests}</td>
                                <td><span class="badge badge-${b.recommendation === 'excellent' ? 'success' : b.recommendation === 'good' ? 'info' : b.recommendation === 'fair' ? 'warning' : 'danger'}">${b.recommendation}</span></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
                ${data.avoid_bins && data.avoid_bins.length > 0 ? `
                    <p class="small text-danger mt-2"><i class="fas fa-ban"></i> Avoid: ${data.avoid_bins.map(b => b.bin).join(', ')}</p>
                ` : ''}
            `;
        } catch (error) {
            resultDiv.innerHTML = `<p class="text-danger">${error.message}</p>`;
        }
    },
    
    /**
     * Load BIN×Site matrix
     */
    async loadBinSiteMatrix() {
        const matrixDiv = document.getElementById('cc-rec-matrix');
        matrixDiv.innerHTML = '<p class="text-muted">Loading matrix...</p>';
        
        try {
            const response = await fetch(`${this.apiBase}/recommendations/bin-site?limit=15`);
            const data = await response.json();
            
            if (data.error) {
                matrixDiv.innerHTML = `<p class="text-danger">${data.error}</p>`;
                return;
            }
            
            if (!data.bin_recommendations || data.bin_recommendations.length === 0) {
                matrixDiv.innerHTML = '<p class="text-muted">Not enough test data to build matrix. Run more tests!</p>';
                return;
            }
            
            // Build matrix visualization
            let html = `
                <p class="small mb-2">
                    <strong>${data.matrix_summary.total_bins}</strong> BINs × 
                    <strong>${data.matrix_summary.total_sites}</strong> Sites 
                    (${data.matrix_summary.total_results} results)
                </p>
                <table class="table table-sm table-bordered small">
                    <thead class="thead-dark">
                        <tr>
                            <th>BIN</th>
                            <th>Overall</th>
                            <th>Sites</th>
                            <th>Best Sites</th>
                            <th>Avoid</th>
                        </tr>
                    </thead>
                    <tbody>
            `;
            
            for (const bin of data.bin_recommendations) {
                const bestSites = bin.best_sites.map(s => `${s.site} (${s.rate}%)`).join(', ') || '-';
                const worstSites = bin.worst_sites.map(s => s.site).join(', ') || '-';
                
                html += `
                    <tr>
                        <td><code>${bin.bin}</code></td>
                        <td><span class="badge badge-${bin.overall_rate >= 70 ? 'success' : bin.overall_rate >= 40 ? 'warning' : 'danger'}">${bin.overall_rate}%</span></td>
                        <td>${bin.sites_tested}</td>
                        <td class="text-success small">${bestSites}</td>
                        <td class="text-danger small">${worstSites}</td>
                    </tr>
                `;
            }
            
            html += '</tbody></table>';
            
            // Add sites best bins section
            html += '<hr><h6>Best BINs per Site</h6><div class="row">';
            
            let count = 0;
            for (const [site, bins] of Object.entries(data.site_best_bins)) {
                if (count >= 6) break;
                if (bins.length === 0) continue;
                
                html += `
                    <div class="col-md-4 mb-2">
                        <div class="card">
                            <div class="card-header py-1 small"><strong>${site}</strong></div>
                            <div class="card-body py-1 small">
                                ${bins.slice(0, 3).map(b => `<code>${b.bin}</code> ${b.rate}%`).join('<br>')}
                            </div>
                        </div>
                    </div>
                `;
                count++;
            }
            
            html += '</div>';
            
            matrixDiv.innerHTML = html;
            
        } catch (error) {
            matrixDiv.innerHTML = `<p class="text-danger">${error.message}</p>`;
        }
    }
};

// Initialize on DOM ready
document.addEventListener('DOMContentLoaded', () => {
    CardChecker.init();
});

// Export for global access
window.CardChecker = CardChecker;
