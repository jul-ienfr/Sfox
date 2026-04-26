/**
 * Card Import Progress Widget
 * Phase Frontend 1: Real-time import progress display
 * 
 * Features:
 * - Animated progress bar
 * - Real-time counter updates
 * - Format indicator
 * - Elapsed/estimated time display
 * - WebSocket support for live updates
 */

class ImportProgressWidget {
    constructor(options = {}) {
        this.container = options.container || document.body;
        this.onComplete = options.onComplete || (() => {});
        this.onError = options.onError || (() => {});
        this.onCancel = options.onCancel || (() => {});
        
        this.importId = null;
        this.current = 0;
        this.total = 0;
        this.status = 'idle';
        this.startTime = null;
        this.socket = null;
        
        this.elements = {};
    }
    
    init() {
        this.render();
        this.attachEventListeners();
    }
    
    render() {
        const wrapper = document.createElement('div');
        wrapper.className = 'import-progress-widget';
        wrapper.innerHTML = `
            <div class="progress-header">
                <div class="progress-title">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" class="progress-icon">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                        <polyline points="17 8 12 3 7 8"/>
                        <line x1="12" y1="3" x2="12" y2="15"/>
                    </svg>
                    <h3>Import en cours</h3>
                    <span class="badge badge-secondary" data-format-badge>En attente...</span>
                </div>
                <button type="button" class="btn btn-icon btn-sm btn-close-progress" data-action="minimize" title="Minimiser">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <line x1="5" y1="12" x2="19" y2="12"/>
                    </svg>
                </button>
            </div>
            
            <div class="progress-content" data-progress-content>
                <div class="progress-bar-container">
                    <div class="progress-bar" data-progress-bar>
                        <div class="progress-fill" data-progress-fill style="width: 0%"></div>
                        <div class="progress-label" data-progress-label>0%</div>
                    </div>
                </div>
                
                <div class="progress-stats">
                    <div class="stat">
                        <span class="stat-label">Cartes</span>
                        <span class="stat-value"><span data-current>0</span> / <span data-total>0</span></span>
                    </div>
                    <div class="stat">
                        <span class="stat-label">Format</span>
                        <span class="stat-value" data-format>-</span>
                    </div>
                    <div class="stat">
                        <span class="stat-label">Durée</span>
                        <span class="stat-value" data-duration>00:00</span>
                    </div>
                    <div class="stat">
                        <span class="stat-label">Estimée</span>
                        <span class="stat-value" data-estimated>--:--</span>
                    </div>
                </div>
                
                <div class="progress-details">
                    <div class="detail-item">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="20 6 9 17 4 12"/>
                        </svg>
                        <span data-imported>0</span> importées
                    </div>
                    <div class="detail-item">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <circle cx="12" cy="12" r="10"/>
                            <line x1="12" y1="8" x2="12" y2="12"/>
                            <line x1="12" y1="16" x2="12.01" y2="16"/>
                        </svg>
                        <span data-skipped>0</span> ignorées
                    </div>
                    <div class="detail-item">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <circle cx="12" cy="12" r="10"/>
                            <line x1="15" y1="9" x2="9" y2="15"/>
                            <line x1="9" y1="9" x2="15" y2="15"/>
                        </svg>
                        <span data-errors>0</span> erreurs
                    </div>
                </div>
                
                <div class="progress-message" data-message>Initialisation...</div>
                
                <div class="progress-actions">
                    <button type="button" class="btn btn-sm btn-danger" data-action="cancel" style="display: none;">
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <line x1="18" y1="6" x2="6" y2="18"/>
                            <line x1="6" y1="6" x2="18" y2="18"/>
                        </svg>
                        Annuler
                    </button>
                </div>
            </div>
            
            <div class="progress-minimized" data-progress-minimized style="display: none;">
                <span class="minimized-text">
                    Import: <span data-minimized-percent>0%</span>
                </span>
                <button type="button" class="btn btn-icon btn-sm" data-action="expand">
                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <polyline points="18 15 12 9 6 15"/>
                    </svg>
                </button>
            </div>
        `;
        
        this.container.innerHTML = '';
        this.container.appendChild(wrapper);
        
        // Cache element references
        this.elements = {
            wrapper: wrapper,
            content: wrapper.querySelector('[data-progress-content]'),
            minimized: wrapper.querySelector('[data-progress-minimized]'),
            progressBar: wrapper.querySelector('[data-progress-bar]'),
            progressFill: wrapper.querySelector('[data-progress-fill]'),
            progressLabel: wrapper.querySelector('[data-progress-label]'),
            current: wrapper.querySelector('[data-current]'),
            total: wrapper.querySelector('[data-total]'),
            imported: wrapper.querySelector('[data-imported]'),
            skipped: wrapper.querySelector('[data-skipped]'),
            errors: wrapper.querySelector('[data-errors]'),
            format: wrapper.querySelector('[data-format]'),
            formatBadge: wrapper.querySelector('[data-format-badge]'),
            duration: wrapper.querySelector('[data-duration]'),
            estimated: wrapper.querySelector('[data-estimated]'),
            message: wrapper.querySelector('[data-message]'),
            minimizedPercent: wrapper.querySelector('[data-minimized-percent]'),
            cancelBtn: wrapper.querySelector('[data-action="cancel"]')
        };
    }
    
    attachEventListeners() {
        this.elements.wrapper.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (!action) return;
            
            switch (action.dataset.action) {
                case 'minimize':
                    this.minimize();
                    break;
                case 'expand':
                    this.expand();
                    break;
                case 'cancel':
                    this.cancel();
                    break;
            }
        });
    }
    
    start(importId, total, format) {
        this.importId = importId;
        this.total = total;
        this.current = 0;
        this.status = 'running';
        this.startTime = Date.now();
        
        // Update UI
        this.elements.total.textContent = this.formatNumber(total);
        this.elements.format.textContent = format || '-';
        this.elements.formatBadge.textContent = format || 'En cours';
        this.elements.cancelBtn.style.display = 'inline-flex';
        
        this.updateProgress(0, total);
        this.startTimer();
        
        // Connect to WebSocket for live updates
        this.connectWebSocket(importId);
    }
    
    updateProgress(current, total, message = '') {
        this.current = current;
        this.total = total;
        
        const percentage = total > 0 ? Math.round((current / total) * 100) : 0;
        
        // Update progress bar
        this.elements.progressFill.style.width = `${percentage}%`;
        this.elements.progressLabel.textContent = `${percentage}%`;
        
        // Update current counter
        this.elements.current.textContent = this.formatNumber(current);
        
        // Update minimized view
        this.elements.minimizedPercent.textContent = `${percentage}%`;
        
        // Update message if provided
        if (message) {
            this.elements.message.textContent = message;
        }
        
        // Update estimated time
        this.updateEstimatedTime();
    }
    
    updateStats(imported, skipped, errors) {
        this.elements.imported.textContent = this.formatNumber(imported);
        this.elements.skipped.textContent = this.formatNumber(skipped);
        this.elements.errors.textContent = this.formatNumber(errors);
    }
    
    updateEstimatedTime() {
        if (!this.startTime || this.current === 0) {
            this.elements.estimated.textContent = '--:--';
            return;
        }
        
        const elapsed = Date.now() - this.startTime;
        const msPerItem = elapsed / this.current;
        const remaining = (this.total - this.current) * msPerItem;
        
        this.elements.estimated.textContent = this.formatDuration(remaining);
    }
    
    startTimer() {
        this.timerInterval = setInterval(() => {
            if (this.startTime) {
                const elapsed = Date.now() - this.startTime;
                this.elements.duration.textContent = this.formatDuration(elapsed);
                this.updateEstimatedTime();
            }
        }, 1000);
    }
    
    stopTimer() {
        if (this.timerInterval) {
            clearInterval(this.timerInterval);
            this.timerInterval = null;
        }
    }
    
    complete(result) {
        this.status = 'completed';
        this.current = this.total;
        this.stopTimer();
        this.disconnectWebSocket();
        
        // Update UI
        this.elements.progressFill.style.width = '100%';
        this.elements.progressLabel.textContent = '100%';
        this.elements.current.textContent = this.formatNumber(this.total);
        this.elements.message.textContent = 'Import terminé !';
        this.elements.formatBadge.textContent = 'Terminé';
        this.elements.formatBadge.className = 'badge badge-success';
        this.elements.cancelBtn.style.display = 'none';
        
        // Update stats
        this.updateStats(
            result.imported || 0,
            result.skipped || 0,
            result.errors?.length || 0
        );
        
        // Auto-hide after 3 seconds
        setTimeout(() => {
            this.onComplete(result);
        }, 3000);
    }
    
    error(error) {
        this.status = 'error';
        this.stopTimer();
        this.disconnectWebSocket();
        
        // Update UI
        this.elements.message.textContent = `Erreur: ${error}`;
        this.elements.message.classList.add('text-danger');
        this.elements.formatBadge.textContent = 'Erreur';
        this.elements.formatBadge.className = 'badge badge-danger';
        this.elements.cancelBtn.style.display = 'none';
        
        this.onError(error);
    }
    
    cancel() {
        if (this.status !== 'running') return;
        
        if (confirm('Annuler l\'import en cours ?')) {
            this.status = 'cancelled';
            this.stopTimer();
            this.disconnectWebSocket();
            
            this.elements.message.textContent = 'Import annulé';
            this.elements.formatBadge.textContent = 'Annulé';
            this.elements.formatBadge.className = 'badge badge-warning';
            this.elements.cancelBtn.style.display = 'none';
            
            this.onCancel(this.importId);
        }
    }
    
    minimize() {
        this.elements.content.style.display = 'none';
        this.elements.minimized.style.display = 'flex';
    }
    
    expand() {
        this.elements.content.style.display = 'block';
        this.elements.minimized.style.display = 'none';
    }
    
    connectWebSocket(importId) {
        // Try to connect to WebSocket for live updates
        try {
            const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
            const host = window.location.host;
            const wsUrl = `${protocol}//${host}/ws/card-checker/import`;
            
            this.socket = new WebSocket(wsUrl);
            
            this.socket.onopen = () => {
                // Subscribe to import updates
                this.socket.send(JSON.stringify({
                    action: 'subscribe',
                    import_id: importId
                }));
            };
            
            this.socket.onmessage = (event) => {
                const data = JSON.parse(event.data);
                this.handleWebSocketMessage(data);
            };
            
            this.socket.onerror = (error) => {
                console.warn('WebSocket error, falling back to polling:', error);
                this.socket = null;
            };
            
            this.socket.onclose = () => {
                this.socket = null;
            };
            
        } catch (error) {
            console.warn('WebSocket not available:', error);
            this.socket = null;
        }
    }
    
    disconnectWebSocket() {
        if (this.socket) {
            this.socket.close();
            this.socket = null;
        }
    }
    
    handleWebSocketMessage(data) {
        switch (data.type) {
            case 'progress':
                this.updateProgress(
                    data.data.current,
                    data.data.total,
                    data.data.message
                );
                break;
                
            case 'completed':
                this.complete(data.data.result || data.data);
                break;
                
            case 'error':
                this.error(data.data.error || 'Erreur inconnue');
                break;
                
            case 'cancelled':
                this.cancel();
                break;
        }
    }
    
    formatNumber(num) {
        return new Intl.NumberFormat('fr-FR').format(num);
    }
    
    formatDuration(ms) {
        const seconds = Math.floor(ms / 1000);
        const minutes = Math.floor(seconds / 60);
        const hours = Math.floor(minutes / 60);
        
        if (hours > 0) {
            return `${hours}h ${minutes % 60}m`;
        } else if (minutes > 0) {
            return `${minutes}m ${seconds % 60}s`;
        } else {
            return `${seconds}s`;
        }
    }
    
    reset() {
        this.importId = null;
        this.current = 0;
        this.total = 0;
        this.status = 'idle';
        this.startTime = null;
        
        this.elements.progressFill.style.width = '0%';
        this.elements.progressLabel.textContent = '0%';
        this.elements.current.textContent = '0';
        this.elements.total.textContent = '0';
        this.elements.imported.textContent = '0';
        this.elements.skipped.textContent = '0';
        this.elements.errors.textContent = '0';
        this.elements.duration.textContent = '00:00';
        this.elements.estimated.textContent = '--:--';
        this.elements.message.textContent = 'En attente...';
        this.elements.format.textContent = '-';
        this.elements.formatBadge.textContent = 'En attente';
        this.elements.formatBadge.className = 'badge badge-secondary';
        this.elements.cancelBtn.style.display = 'none';
        this.elements.message.classList.remove('text-danger');
        
        this.stopTimer();
        this.disconnectWebSocket();
    }
    
    destroy() {
        this.stopTimer();
        this.disconnectWebSocket();
        if (this.elements.wrapper && this.elements.wrapper.parentNode) {
            this.elements.wrapper.parentNode.removeChild(this.elements.wrapper);
        }
    }
}

// Export for use in other modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = ImportProgressWidget;
}
