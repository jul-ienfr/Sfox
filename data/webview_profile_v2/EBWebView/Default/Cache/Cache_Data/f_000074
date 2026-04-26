/**
 * Queue Management Section - Dashboard Integration
 * Gestion de la file d'attente des checkouts
 * 
 * @extends SectionBase
 */

class QueueSection extends SectionBase {
    constructor(container) {
        super(container, 'queue', {
            autoRefresh: true,
            refreshInterval: 5000
        });
        
        this.queueItems = [];
        this.isProcessing = false;
        this.viewMode = 'list'; // 'list' or 'kanban'
        this.filters = {
            status: 'all',
            profile: 'all',
            search: ''
        };
        this.countdownTimers = {};
        
        // Auto-retry settings
        this.autoRetryEnabled = localStorage.getItem('queue-auto-retry') === 'true';
        this.autoRetryMaxAttempts = parseInt(localStorage.getItem('queue-auto-retry-max') || '3');
        this.autoRetryDelay = parseInt(localStorage.getItem('queue-auto-retry-delay') || '30'); // seconds
        
        window.queueSection = this;
    }

    async loadData() {
        await this.loadQueueConfig();
        await this.loadQueue();
    }

    onInit() {
        this.startCountdownTimers();
    }

    /**
     * Charger la configuration de la queue depuis l'API
     */
    async loadQueueConfig() {
        try {
            const data = await this.apiGet('/api/queue/config');
            if (data.config) {
                this.autoRetryEnabled = data.config.auto_retry_enabled ?? this.autoRetryEnabled;
                this.autoRetryMaxAttempts = data.config.auto_retry_max_attempts ?? this.autoRetryMaxAttempts;
                this.autoRetryDelay = data.config.auto_retry_delay ?? this.autoRetryDelay;
                
                // Sync to localStorage as cache
                localStorage.setItem('queue-auto-retry', this.autoRetryEnabled.toString());
                localStorage.setItem('queue-auto-retry-max', this.autoRetryMaxAttempts.toString());
                localStorage.setItem('queue-auto-retry-delay', this.autoRetryDelay.toString());
            }
        } catch (error) {
            console.warn('Erreur chargement config queue, utilisation localStorage:', error);
            // Fallback to localStorage values (already set in constructor)
        }
    }

    /**
     * Sauvegarder la configuration de la queue via API
     */
    async saveQueueConfig() {
        try {
            const config = {
                auto_retry_enabled: this.autoRetryEnabled,
                auto_retry_max_attempts: this.autoRetryMaxAttempts,
                auto_retry_delay: this.autoRetryDelay
            };
            
            await this.apiPost('/api/queue/config', config);
            
            // Always save to localStorage as cache
            localStorage.setItem('queue-auto-retry', this.autoRetryEnabled.toString());
            localStorage.setItem('queue-auto-retry-max', this.autoRetryMaxAttempts.toString());
            localStorage.setItem('queue-auto-retry-delay', this.autoRetryDelay.toString());
        } catch (error) {
            console.error('Erreur sauvegarde config queue:', error);
            // Fallback: save to localStorage only
            localStorage.setItem('queue-auto-retry', this.autoRetryEnabled.toString());
            localStorage.setItem('queue-auto-retry-max', this.autoRetryMaxAttempts.toString());
            localStorage.setItem('queue-auto-retry-delay', this.autoRetryDelay.toString());
        }
    }

    renderContent() {
        const stats = this.getStats();
        
        return `
            <!-- Toolbar -->
            <div class="section-toolbar">
                <div class="toolbar-left">
                    <h2 class="section-title">📋 File d'attente</h2>
                </div>
                <div class="toolbar-center">
                    <div class="search-box">
                        <span class="search-icon">🔍</span>
                        <input type="text" id="queue-search" placeholder="Rechercher..." class="search-input">
                    </div>
                </div>
                <div class="toolbar-right">
                    <select id="queue-status-filter" class="toolbar-select">
                        <option value="all">Tous les statuts</option>
                        <option value="pending">⏳ En attente</option>
                        <option value="processing">⚡ En cours</option>
                        <option value="completed">✅ Réussis</option>
                        <option value="failed">❌ Échoués</option>
                    </select>
                    <select id="queue-profile-filter" class="toolbar-select">
                        <option value="all">Tous les profils</option>
                    </select>
                    <div class="view-toggle">
                        <button class="view-btn ${this.viewMode === 'list' ? 'active' : ''}" id="view-list" title="Liste">☰</button>
                        <button class="view-btn ${this.viewMode === 'kanban' ? 'active' : ''}" id="view-kanban" title="Kanban">▦</button>
                    </div>
                </div>
            </div>

            <!-- KPI Strip -->
            <div class="kpi-strip">
                <div class="kpi-card">
                    <div class="kpi-icon">📊</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="queue-total">${stats.total}</div>
                        <div class="kpi-label">Total</div>
                    </div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">⏳</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="queue-pending">${stats.pending}</div>
                        <div class="kpi-label">En attente</div>
                    </div>
                </div>
                <div class="kpi-card">
                    <div class="kpi-icon">⚡</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="queue-processing">${stats.processing}</div>
                        <div class="kpi-label">En cours</div>
                    </div>
                </div>
                <div class="kpi-card kpi-success">
                    <div class="kpi-icon">✅</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="queue-completed">${stats.completed}</div>
                        <div class="kpi-label">Complétés</div>
                    </div>
                </div>
                <div class="kpi-card kpi-danger">
                    <div class="kpi-icon">❌</div>
                    <div class="kpi-content">
                        <div class="kpi-value" id="queue-failed">${stats.failed}</div>
                        <div class="kpi-label">Échoués</div>
                    </div>
                </div>
            </div>

            <!-- Actions Bar -->
            <div class="actions-bar">
                <button class="btn btn-success" id="add-to-queue">
                    ➕ Ajouter
                </button>
                <button class="btn btn-secondary" id="bulk-import-urls">
                    📥 Import URLs
                </button>
                <button class="btn btn-primary" id="process-queue" ${this.isProcessing ? 'disabled' : ''}>
                    ▶️ Traiter la file
                </button>
                <button class="btn btn-danger" id="clear-queue">
                    🗑️ Vider
                </button>
                <button class="btn ${this.autoRetryEnabled ? 'btn-success' : 'btn-secondary'}" id="toggle-auto-retry">
                    🔄 Auto-retry ${this.autoRetryEnabled ? 'ON' : 'OFF'}
                </button>
                <button class="btn btn-secondary" id="manage-templates">
                    📋 Templates
                </button>
            </div>

            <!-- Countdown Timer (si drop planifié) -->
            <div id="next-drop-countdown" class="countdown-card" style="display: none;">
                <div class="countdown-header">
                    <span class="countdown-title">⏰ Prochain drop planifié</span>
                    <span class="countdown-target" id="countdown-target-name"></span>
                </div>
                <div class="countdown-timer" id="countdown-timer">
                    <div class="countdown-unit">
                        <span class="countdown-value" id="countdown-hours">00</span>
                        <span class="countdown-label">h</span>
                    </div>
                    <span class="countdown-sep">:</span>
                    <div class="countdown-unit">
                        <span class="countdown-value" id="countdown-minutes">00</span>
                        <span class="countdown-label">m</span>
                    </div>
                    <span class="countdown-sep">:</span>
                    <div class="countdown-unit">
                        <span class="countdown-value" id="countdown-seconds">00</span>
                        <span class="countdown-label">s</span>
                    </div>
                </div>
            </div>

            <!-- Queue Container -->
            <div class="card">
                <div class="card-body" style="padding: 0;">
                    <div id="queue-container">
                        <div id="queue-list" class="queue-list-modern">
                            <div class="loading">Chargement de la file...</div>
                        </div>
                    </div>
                </div>
            </div>
            
            ${this.renderStyles()}
        `;
    }
    
    getStats() {
        return {
            total: this.queueItems.length,
            pending: this.queueItems.filter(i => i.status === 'pending').length,
            processing: this.queueItems.filter(i => i.status === 'processing').length,
            completed: this.queueItems.filter(i => i.status === 'completed').length,
            failed: this.queueItems.filter(i => i.status === 'failed').length
        };
    }
    
    renderStyles() {
        return `
            <style>
                /* ==================== KPI Strip - Horizontal Layout ==================== */
                .kpi-strip {
                    display: grid;
                    grid-template-columns: repeat(5, 1fr);
                    gap: 1rem;
                    margin-bottom: 1rem;
                }
                
                .kpi-strip .kpi-card {
                    display: flex;
                    align-items: center;
                    gap: 1rem;
                    padding: 1rem 1.25rem;
                    background: var(--bg-secondary, #1a1a2e);
                    border: 1px solid var(--border-color, #333);
                    border-radius: 10px;
                    transition: all 0.2s ease;
                }
                
                .kpi-strip .kpi-card:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 4px 15px rgba(0, 0, 0, 0.2);
                }
                
                .kpi-strip .kpi-icon {
                    font-size: 1.75rem;
                    width: 48px;
                    height: 48px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    background: rgba(99, 102, 241, 0.1);
                    border-radius: 10px;
                }
                
                .kpi-strip .kpi-content {
                    display: flex;
                    flex-direction: column;
                    gap: 0.15rem;
                }
                
                .kpi-strip .kpi-value {
                    font-size: 1.75rem;
                    font-weight: 700;
                    color: var(--text-primary, #fff);
                    line-height: 1;
                }
                
                .kpi-strip .kpi-label {
                    font-size: 0.75rem;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                    color: var(--text-secondary, #9ca3af);
                }
                
                .kpi-strip .kpi-success .kpi-icon {
                    background: rgba(34, 197, 94, 0.15);
                }
                
                .kpi-strip .kpi-success .kpi-value {
                    color: #22c55e;
                }
                
                .kpi-strip .kpi-danger .kpi-icon {
                    background: rgba(239, 68, 68, 0.15);
                }
                
                .kpi-strip .kpi-danger .kpi-value {
                    color: #ef4444;
                }

                @media (max-width: 1200px) {
                    .kpi-strip {
                        grid-template-columns: repeat(3, 1fr);
                    }
                }

                @media (max-width: 768px) {
                    .kpi-strip {
                        grid-template-columns: repeat(2, 1fr);
                    }
                    
                    .kpi-strip .kpi-card {
                        padding: 0.75rem 1rem;
                    }
                    
                    .kpi-strip .kpi-value {
                        font-size: 1.5rem;
                    }
                }

                /* ==================== Actions Bar ==================== */
                .actions-bar {
                    display: flex;
                    gap: 0.5rem;
                    flex-wrap: wrap;
                    margin-bottom: 1rem;
                    padding: 0.75rem 1rem;
                    background: var(--bg-secondary, #1a1a2e);
                    border-radius: 10px;
                    border: 1px solid var(--border-color, #333);
                }
                
                .actions-bar .btn {
                    padding: 0.5rem 1rem;
                    font-size: 0.85rem;
                }

                /* ==================== Countdown Card ==================== */
                .countdown-card {
                    background: linear-gradient(135deg, rgba(99, 102, 241, 0.15), rgba(139, 92, 246, 0.1));
                    border: 1px solid rgba(99, 102, 241, 0.3);
                    border-radius: 12px;
                    padding: 1rem 1.5rem;
                    margin-bottom: 1rem;
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                }
                
                .countdown-header {
                    display: flex;
                    flex-direction: column;
                    gap: 0.25rem;
                }
                
                .countdown-title {
                    font-size: 0.85rem;
                    color: var(--text-secondary);
                }
                
                .countdown-target {
                    font-size: 1.1rem;
                    font-weight: 600;
                    color: var(--text-primary);
                }
                
                .countdown-timer {
                    display: flex;
                    align-items: center;
                    gap: 0.25rem;
                }
                
                .countdown-unit {
                    display: flex;
                    align-items: baseline;
                    gap: 2px;
                }
                
                .countdown-value {
                    font-size: 2rem;
                    font-weight: 700;
                    font-family: monospace;
                    color: #6366f1;
                }
                
                .countdown-label {
                    font-size: 0.75rem;
                    color: var(--text-secondary);
                }
                
                .countdown-sep {
                    font-size: 1.5rem;
                    font-weight: 700;
                    color: #6366f1;
                    margin: 0 0.25rem;
                }
                
                .queue-list-modern {
                    min-height: 200px;
                }
                
                .queue-list-modern .queue-item {
                    display: flex;
                    align-items: center;
                    gap: 1rem;
                    padding: 1rem 1.25rem;
                    border-bottom: 1px solid var(--border-color, #333);
                    transition: background 0.2s;
                }
                
                .queue-list-modern .queue-item:hover {
                    background: var(--bg-secondary, rgba(255,255,255,0.02));
                }
                
                .queue-list-modern .queue-item:last-child {
                    border-bottom: none;
                }
                
                .queue-list-modern .item-status {
                    font-size: 1.5rem;
                    width: 40px;
                    text-align: center;
                }
                
                .queue-list-modern .item-content {
                    flex: 1;
                    min-width: 0;
                }
                
                .queue-list-modern .item-header {
                    display: flex;
                    align-items: center;
                    gap: 0.75rem;
                    margin-bottom: 0.25rem;
                }
                
                .queue-list-modern .item-title {
                    font-weight: 600;
                    font-size: 0.95rem;
                }
                
                .queue-list-modern .item-priority {
                    font-size: 0.7rem;
                    padding: 0.15rem 0.5rem;
                    border-radius: 4px;
                    text-transform: uppercase;
                    font-weight: 500;
                }
                
                .queue-list-modern .priority-high { background: rgba(239, 68, 68, 0.2); color: #ef4444; }
                .queue-list-modern .priority-urgent { background: rgba(239, 68, 68, 0.3); color: #f87171; }
                .queue-list-modern .priority-normal { background: rgba(59, 130, 246, 0.2); color: #3b82f6; }
                .queue-list-modern .priority-low { background: rgba(107, 114, 128, 0.2); color: #9ca3af; }
                
                .queue-list-modern .item-details {
                    display: flex;
                    flex-wrap: wrap;
                    gap: 1rem;
                    font-size: 0.8rem;
                    color: var(--text-secondary);
                }
                
                .queue-list-modern .item-actions {
                    display: flex;
                    gap: 0.5rem;
                }
                
                .queue-list-modern .item-actions .btn {
                    padding: 0.35rem 0.6rem;
                    font-size: 0.8rem;
                }
                
                .queue-list-modern .empty-state {
                    padding: 3rem;
                    text-align: center;
                    color: var(--text-secondary);
                }
            </style>
        `;
    }

    async loadQueue() {
        try {
            const data = await this.apiGet('/api/queue');
            this.queueItems = data.items || data.queue || [];
            this.renderQueue();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement file:', error);
            // Afficher une liste vide au lieu d'une erreur bloquante
            this.queueItems = [];
            this.renderQueue();
            this.updateStats();
        }
    }

    renderQueue() {
        if (this.viewMode === 'kanban') {
            this.renderKanban();
        } else {
            this.renderListView();
        }
        this.populateProfileFilter();
    }

    renderListView() {
        const list = this.$('#queue-list') || this.$('#queue-container');
        const filtered = this.getFilteredItems();
        
        if (filtered.length === 0) {
            list.innerHTML = '<div id="queue-list" class="queue-list-modern"><div class="empty-state">📭 Aucun élément dans la file d\'attente</div></div>';
            return;
        }

        list.innerHTML = `<div id="queue-list" class="queue-list-modern">
            ${filtered.map(item => `
                <div class="queue-item ${item.status}" data-id="${item.id}">
                    <div class="item-status">
                        ${this.getStatusIcon(item.status)}
                    </div>
                    <div class="item-content">
                        <div class="item-header">
                            <span class="item-title">${this.escapeHtml(item.profile || 'Sans profil')}</span>
                            <span class="item-priority priority-${item.priority || 'normal'}">
                                ${item.priority || 'normal'}
                            </span>
                        </div>
                        <div class="item-details">
                            <span class="detail-item">🌐 ${this.truncateUrl(item.url || 'URL non définie', 50)}</span>
                            ${item.config ? `<span class="detail-item">⚙️ ${this.escapeHtml(item.config)}</span>` : ''}
                            <span class="detail-item">🕐 ${this.formatDate(item.created_at)}</span>
                            ${item.attempts ? `<span class="detail-item">🔄 ${item.attempts} tentative(s)</span>` : ''}
                        </div>
                    </div>
                    <div class="item-actions">
                        ${item.status === 'failed' ? `<button class="btn btn-small btn-primary" onclick="queueSection.retryItem('${item.id}')">🔄 Retry</button>` : ''}
                        ${item.status === 'pending' ? `<button class="btn btn-small btn-success" onclick="queueSection.runItem('${item.id}')">▶️</button>` : ''}
                        <button class="btn btn-small btn-secondary" onclick="queueSection.editItem('${item.id}')">✏️</button>
                        <button class="btn btn-small btn-danger" onclick="queueSection.removeItem('${item.id}')">🗑️</button>
                    </div>
                </div>
            `).join('')}
        </div>`;
    }
    
    truncateUrl(url, maxLength) {
        if (!url) return 'N/A';
        const escaped = this.escapeHtml(url);
        if (escaped.length <= maxLength) return escaped;
        return escaped.substring(0, maxLength) + '...';
    }

    getStatusIcon(status) {
        const icons = {
            pending: '⏳',
            processing: '⚡',
            completed: '✅',
            failed: '❌',
            paused: '⏸️'
        };
        return icons[status] || '⏳';
    }

    updateStats() {
        const stats = this.getStats();
        
        const totalEl = this.$('#queue-total');
        const pendingEl = this.$('#queue-pending');
        const processingEl = this.$('#queue-processing');
        const completedEl = this.$('#queue-completed');
        const failedEl = this.$('#queue-failed');
        
        if (totalEl) totalEl.textContent = stats.total;
        if (pendingEl) pendingEl.textContent = stats.pending;
        if (processingEl) processingEl.textContent = stats.processing;
        if (completedEl) completedEl.textContent = stats.completed;
        if (failedEl) failedEl.textContent = stats.failed;
    }

    setupEventListeners() {
        // Add to queue
        this.$('#add-to-queue')?.addEventListener('click', () => {
            this.showAddModal();
        });

        // Bulk import URLs
        this.$('#bulk-import-urls')?.addEventListener('click', () => {
            this.showBulkImportModal();
        });

        // Process queue
        this.$('#process-queue')?.addEventListener('click', () => {
            this.processQueue();
        });

        // Clear queue
        this.$('#clear-queue')?.addEventListener('click', () => {
            if (confirm('Êtes-vous sûr de vouloir vider la file d\'attente ?')) {
                this.clearQueue();
            }
        });

        // Item actions using delegate
        this.delegate('click', '[data-action]', (e, target) => {
            const item = target.closest('.queue-item');
            const itemId = item?.dataset.id;
            
            switch (target.dataset.action) {
                case 'run':
                    this.runItem(itemId);
                    break;
                case 'edit':
                    this.editItem(itemId);
                    break;
                case 'pause':
                    this.pauseItem(itemId);
                    break;
                case 'resume':
                    this.resumeItem(itemId);
                    break;
                case 'delete':
                    this.deleteItem(itemId);
                    break;
            }
        });

        // View mode toggle
        this.$('#view-list')?.addEventListener('click', () => {
            this.setViewMode('list');
        });
        this.$('#view-kanban')?.addEventListener('click', () => {
            this.setViewMode('kanban');
        });

        // Filters
        this.$('#queue-status-filter')?.addEventListener('change', () => {
            this.applyFilters();
        });
        this.$('#queue-profile-filter')?.addEventListener('change', () => {
            this.applyFilters();
        });
        this.$('#queue-search')?.addEventListener('input', () => {
            this.applyFilters();
        });

        // Auto-retry toggle
        this.$('#toggle-auto-retry')?.addEventListener('click', () => {
            this.toggleAutoRetry();
        });

        // Templates management
        this.$('#manage-templates')?.addEventListener('click', () => {
            this.showTemplatesModal();
        });
    }

    // ========== CHECKOUT TEMPLATES ==========

    /**
     * Charger les templates depuis l'API (avec fallback localStorage)
     */
    async loadTemplates() {
        try {
            const data = await this.apiGet('/api/queue/templates');
            const templates = data.templates || [];
            // Cache in localStorage
            localStorage.setItem('checkout-templates', JSON.stringify(templates));
            return templates;
        } catch (error) {
            console.warn('Erreur chargement templates depuis API, utilisation cache:', error);
        }
        
        // Fallback to localStorage
        try {
            return JSON.parse(localStorage.getItem('checkout-templates') || '[]');
        } catch {
            return [];
        }
    }

    /**
     * Version synchrone pour compatibilité (utilise cache localStorage)
     */
    loadTemplatesSync() {
        try {
            return JSON.parse(localStorage.getItem('checkout-templates') || '[]');
        } catch {
            return [];
        }
    }

    /**
     * Sauvegarder les templates via API (avec cache localStorage)
     */
    async saveTemplates(templates) {
        // Always cache locally first
        localStorage.setItem('checkout-templates', JSON.stringify(templates));
        
        try {
            await this.apiPost('/api/queue/templates', { templates });
        } catch (error) {
            console.error('Erreur sauvegarde templates:', error);
            // Templates are still saved in localStorage
        }
    }

    /**
     * Afficher le modal de gestion des templates
     */
    async showTemplatesModal() {
        const templates = await this.loadTemplates();
        
        // Charger les profils et configs disponibles
        let profiles = [];
        let configs = [];
        try {
            const [profilesData, configsData] = await Promise.all([
                this.apiGet('/api/profiles'),
                this.apiGet('/api/configs')
            ]);
            profiles = profilesData.profiles || [];
            configs = configsData.configs || [];
        } catch (e) {
            console.error('Erreur chargement données:', e);
        }

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'templates-modal';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="queueSection.closeTemplatesModal()"></div>
            <div class="modal-content" style="max-width: 600px;">
                <div class="modal-header">
                    <h3>📋 Templates de Checkout</h3>
                    <button class="btn-icon" onclick="queueSection.closeTemplatesModal()">✕</button>
                </div>
                <div class="modal-body">
                    <!-- Créer un nouveau template -->
                    <div style="background: var(--bg-secondary); padding: 1rem; border-radius: 8px; margin-bottom: 1rem;">
                        <h4 style="margin-bottom: 0.75rem;">➕ Nouveau template</h4>
                        <div style="display: grid; gap: 0.5rem;">
                            <input type="text" id="template-name" placeholder="Nom du template" class="form-input">
                            <select id="template-profile" class="form-input">
                                <option value="">-- Sélectionner un profil --</option>
                                ${profiles.map(p => `<option value="${this.escapeHtml(p.name)}">${this.escapeHtml(p.name)}</option>`).join('')}
                            </select>
                            <select id="template-config" class="form-input">
                                <option value="">-- Sélectionner une config --</option>
                                ${configs.map(c => `<option value="${this.escapeHtml(c.name)}">${this.escapeHtml(c.name)}</option>`).join('')}
                            </select>
                            <input type="url" id="template-url" placeholder="URL (optionnel)" class="form-input">
                            <button class="btn btn-primary" onclick="queueSection.addTemplate()">💾 Sauvegarder</button>
                        </div>
                    </div>

                    <!-- Liste des templates existants -->
                    <h4 style="margin-bottom: 0.75rem;">📚 Templates sauvegardés</h4>
                    <div id="templates-list" style="display: flex; flex-direction: column; gap: 0.5rem; max-height: 300px; overflow-y: auto;">
                        ${templates.length === 0 ? 
                            '<p style="color: var(--text-secondary); text-align: center; padding: 1rem;">Aucun template sauvegardé</p>' :
                            templates.map((t, i) => `
                                <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 6px;">
                                    <div style="flex: 1;">
                                        <div style="font-weight: 600;">${this.escapeHtml(t.name)}</div>
                                        <div style="font-size: 0.8rem; color: var(--text-secondary);">
                                            👤 ${this.escapeHtml(t.profile)} | ⚙️ ${this.escapeHtml(t.config)}
                                            ${t.url ? ` | 🌐 ${this.escapeHtml(t.url.substring(0, 30))}...` : ''}
                                        </div>
                                    </div>
                                    <button class="btn btn-small btn-primary" onclick="queueSection.useTemplate(${i})" data-tooltip="Utiliser">▶️</button>
                                    <button class="btn btn-small btn-danger" onclick="queueSection.deleteTemplate(${i})" data-tooltip="Supprimer">🗑️</button>
                                </div>
                            `).join('')
                        }
                    </div>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    closeTemplatesModal() {
        document.getElementById('templates-modal')?.remove();
    }

    /**
     * Ajouter un nouveau template
     */
    async addTemplate() {
        const name = document.getElementById('template-name')?.value.trim();
        const profile = document.getElementById('template-profile')?.value;
        const config = document.getElementById('template-config')?.value;
        const url = document.getElementById('template-url')?.value.trim();

        if (!name) {
            this.showToastError('Veuillez entrer un nom pour le template');
            return;
        }
        if (!profile) {
            this.showToastError('Veuillez sélectionner un profil');
            return;
        }
        if (!config) {
            this.showToastError('Veuillez sélectionner une configuration');
            return;
        }

        const templates = await this.loadTemplates();
        templates.push({
            name,
            profile,
            config,
            url: url || null,
            createdAt: new Date().toISOString()
        });
        await this.saveTemplates(templates);

        this.closeTemplatesModal();
        this.showTemplatesModal();
        this.showSuccess('Template sauvegardé !');
    }

    /**
     * Supprimer un template
     */
    async deleteTemplate(index) {
        if (!confirm('Supprimer ce template ?')) return;
        
        const templates = await this.loadTemplates();
        templates.splice(index, 1);
        await this.saveTemplates(templates);

        this.closeTemplatesModal();
        this.showTemplatesModal();
        this.showInfo('Template supprimé');
    }

    /**
     * Utiliser un template pour créer un checkout
     */
    async useTemplate(index) {
        const templates = await this.loadTemplates();
        const template = templates[index];
        if (!template) return;

        // Demander l'URL si elle n'est pas définie
        let url = template.url;
        if (!url) {
            url = prompt('Entrez l\'URL pour ce checkout:');
            if (!url) return;
        }

        try {
            await this.apiPost('/api/queue/add', {
                profile: template.profile,
                config: template.config,
                url: url,
                status: 'pending'
            });

            this.closeTemplatesModal();
            this.showSuccess(`Checkout ajouté: ${template.name}`);
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur utilisation template:', error);
            this.showToastError('Erreur de connexion');
        }
    }

    // ========== AUTO-RETRY ==========

    async toggleAutoRetry() {
        this.autoRetryEnabled = !this.autoRetryEnabled;
        
        // Sauvegarder via API + localStorage
        await this.saveQueueConfig();
        
        // Mettre à jour le bouton
        const btn = this.$('#toggle-auto-retry');
        if (btn) {
            btn.className = this.autoRetryEnabled ? 'btn-success' : 'btn-secondary';
            btn.innerHTML = `🔄 Auto-retry ${this.autoRetryEnabled ? 'ON' : 'OFF'}`;
        }

        if (this.autoRetryEnabled) {
            this.showSuccess('Auto-retry activé - Les échecs seront relancés automatiquement');
            this.checkAndRetryFailed();
        } else {
            this.showInfo('Auto-retry désactivé');
        }
    }

    /**
     * Vérifier et relancer automatiquement les items échoués
     */
    async checkAndRetryFailed() {
        if (!this.autoRetryEnabled) return;

        const failedItems = this.queueItems.filter(item => 
            item.status === 'failed' && 
            (item.retry_count || 0) < this.autoRetryMaxAttempts
        );

        for (const item of failedItems) {
            // Attendre le délai entre les retries
            await new Promise(resolve => setTimeout(resolve, this.autoRetryDelay * 1000));
            
            if (!this.autoRetryEnabled) break; // Si désactivé entre temps
            
            try {
                await this.apiPost(`/api/queue/retry/${item.id}`, {
                    retry_count: (item.retry_count || 0) + 1
                });
                
                this.showInfo(`Auto-retry: ${item.profile || item.url?.substring(0, 30)}...`);
            } catch (error) {
                console.error('Erreur auto-retry:', error);
            }
        }

        // Rafraîchir la liste
        await this.loadQueue();
    }

    /**
     * Retry manuel d'un item
     */
    async retryItem(itemId) {
        try {
            await this.apiPost(`/api/queue/retry/${itemId}`);
            this.showSuccess('Item remis en queue');
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur retry:', error);
            this.showToastError('Erreur de connexion');
        }
    }

    /**
     * Supprimer un item
     */
    async removeItem(itemId) {
        if (!confirm('Supprimer cet élément de la queue ?')) return;
        
        try {
            await this.apiDelete(`/api/queue/remove/${itemId}`);
            this.showSuccess('Item supprimé');
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur suppression:', error);
        }
    }

    async processQueue() {
        try {
            this.isProcessing = true;
            const data = await this.apiPost('/api/queue/run-next');
            
            if (data.success) {
                this.showSuccess('Traitement de la file démarré');
                await this.loadQueue();
            }
        } catch (error) {
            console.error('Erreur traitement file:', error);
            this.showToastError('Erreur lors du traitement');
        } finally {
            this.isProcessing = false;
        }
    }

    async runItem(id) {
        try {
            await this.apiPost(`/api/queue/run/${id}`);
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur exécution item:', error);
        }
    }

    async pauseItem(id) {
        try {
            await this.apiPost(`/api/queue/pause/${id}`);
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur pause item:', error);
        }
    }

    async resumeItem(id) {
        try {
            await this.apiPost(`/api/queue/resume/${id}`);
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur reprise item:', error);
        }
    }

    async deleteItem(id) {
        if (!confirm('Supprimer cet élément de la file ?')) return;
        
        try {
            await this.apiDelete(`/api/queue/remove/${id}`);
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur suppression item:', error);
        }
    }

    async clearQueue() {
        try {
            await this.apiPost('/api/queue/clear');
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur vidage file:', error);
        }
    }

    /**
     * Afficher le modal d'ajout à la queue
     */
    async showAddModal() {
        // Charger les profils et configs disponibles
        let profiles = [];
        let configs = [];
        try {
            const [profilesData, configsData] = await Promise.all([
                this.apiGet('/api/profiles'),
                this.apiGet('/api/configs')
            ]);
            profiles = profilesData.profiles || [];
            configs = configsData.configs || [];
        } catch (e) {
            console.error('Erreur chargement données:', e);
        }

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'add-queue-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="queueSection.closeAddModal()"></div>
            <div class="modal-content" style="max-width: 500px;">
                <div class="modal-header">
                    <h3>➕ Ajouter à la file d'attente</h3>
                    <button class="btn-icon" onclick="queueSection.closeAddModal()">✕</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Profil *</label>
                        <select id="add-queue-profile" class="form-input" required>
                            <option value="">-- Sélectionner un profil --</option>
                            ${profiles.map(p => `<option value="${this.escapeHtml(p.name)}">${this.escapeHtml(p.name)}</option>`).join('')}
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Configuration *</label>
                        <select id="add-queue-config" class="form-input" required>
                            <option value="">-- Sélectionner une config --</option>
                            ${configs.map(c => `<option value="${this.escapeHtml(c.name)}">${this.escapeHtml(c.name)}</option>`).join('')}
                        </select>
                    </div>
                    <div class="form-group">
                        <label>URL *</label>
                        <input type="url" id="add-queue-url" class="form-input" placeholder="https://example.com/product" required>
                    </div>
                    <div class="form-group">
                        <label>Priorité</label>
                        <select id="add-queue-priority" class="form-input">
                            <option value="low">🟢 Basse</option>
                            <option value="normal" selected>🟡 Normale</option>
                            <option value="high">🔴 Haute</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Planifier (optionnel)</label>
                        <input type="datetime-local" id="add-queue-scheduled" class="form-input">
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <button class="btn btn-secondary" onclick="queueSection.closeAddModal()">Annuler</button>
                    <button class="btn btn-primary" onclick="queueSection.doAddToQueue()">➕ Ajouter</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);
    }

    closeAddModal() {
        document.getElementById('add-queue-modal')?.remove();
    }

    /**
     * Exécuter l'ajout à la queue
     */
    async doAddToQueue() {
        const profile = document.getElementById('add-queue-profile')?.value;
        const config = document.getElementById('add-queue-config')?.value;
        const url = document.getElementById('add-queue-url')?.value.trim();
        const priority = document.getElementById('add-queue-priority')?.value || 'normal';
        const scheduled = document.getElementById('add-queue-scheduled')?.value;

        if (!profile) {
            this.showToastError('Veuillez sélectionner un profil');
            return;
        }
        if (!config) {
            this.showToastError('Veuillez sélectionner une configuration');
            return;
        }
        if (!url || (!url.startsWith('http://') && !url.startsWith('https://'))) {
            this.showToastError('Veuillez entrer une URL valide');
            return;
        }

        try {
            const payload = {
                profile,
                config,
                url,
                priority,
                status: 'pending'
            };
            
            if (scheduled) {
                payload.scheduled_at = new Date(scheduled).toISOString();
            }

            await this.apiPost('/api/queue/add', payload);
            this.closeAddModal();
            this.showSuccess('Élément ajouté à la file');
            await this.loadQueue();
        } catch (error) {
            console.error('Erreur ajout queue:', error);
            this.showToastError(error.message || 'Erreur lors de l\'ajout');
        }
    }

    editItem(id) {
        // À implémenter: édition d'un item
        console.log('Édition item:', id);
    }

    /**
     * Afficher le modal d'import URLs en masse
     */
    showBulkImportModal() {
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'bulk-import-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="document.getElementById('bulk-import-modal').remove()"></div>
            <div class="modal-content" style="max-width: 600px;">
                <div class="modal-header">
                    <h3>📥 Importer des URLs en masse</h3>
                    <button class="btn-icon" onclick="document.getElementById('bulk-import-modal').remove()">✕</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Profil par défaut</label>
                        <select id="bulk-import-profile" class="form-select">
                            <option value="">-- Sélectionner un profil --</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Configuration</label>
                        <select id="bulk-import-config" class="form-select">
                            <option value="">-- Sélectionner une config --</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>URLs (une par ligne)</label>
                        <textarea id="bulk-import-urls" class="urls-import-area" 
                            placeholder="https://example.com/product1&#10;https://example.com/product2&#10;https://example.com/product3"
                            oninput="document.getElementById('urls-count').textContent = this.value.split('\\n').filter(u => u.trim()).length"
                        ></textarea>
                        <div class="urls-import-hint">
                            <span class="urls-import-count" id="urls-count">0</span> URL(s) détectée(s)
                        </div>
                    </div>
                    <div class="form-group">
                        <label>Priorité</label>
                        <select id="bulk-import-priority" class="form-select">
                            <option value="low">🟢 Basse</option>
                            <option value="normal" selected>🟡 Normale</option>
                            <option value="high">🔴 Haute</option>
                        </select>
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="document.getElementById('bulk-import-modal').remove()">Annuler</button>
                    <button class="btn btn-primary" onclick="window.queueSection.doBulkImport()">
                        📥 Importer les URLs
                    </button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);

        // Charger les profils et configs
        this.loadProfilesAndConfigs();
    }

    /**
     * Charger les profils et configs pour le modal d'import
     */
    async loadProfilesAndConfigs() {
        try {
            const profilesData = await this.apiGet('/api/profiles');
            const profileSelect = document.getElementById('bulk-import-profile');
            if (profileSelect && profilesData.profiles) {
                profilesData.profiles.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = p.name;
                    opt.textContent = p.name;
                    profileSelect.appendChild(opt);
                });
            }

            const configsData = await this.apiGet('/api/configs');
            const configSelect = document.getElementById('bulk-import-config');
            if (configSelect && configsData.configs) {
                configsData.configs.forEach(c => {
                    const opt = document.createElement('option');
                    opt.value = c.name;
                    opt.textContent = c.name;
                    configSelect.appendChild(opt);
                });
            }
        } catch (error) {
            console.error('Erreur chargement profils/configs:', error);
        }
    }

    /**
     * Exécuter l'import en masse des URLs
     */
    async doBulkImport() {
        const urlsText = document.getElementById('bulk-import-urls')?.value || '';
        const profile = document.getElementById('bulk-import-profile')?.value || '';
        const config = document.getElementById('bulk-import-config')?.value || '';
        const priority = document.getElementById('bulk-import-priority')?.value || 'normal';

        // Parser les URLs
        const urls = urlsText.split('\n')
            .map(u => u.trim())
            .filter(u => u && (u.startsWith('http://') || u.startsWith('https://')));

        if (urls.length === 0) {
            this.showToastError('Aucune URL valide détectée. Les URLs doivent commencer par http:// ou https://');
            return;
        }

        if (!profile) {
            this.showToastError('Veuillez sélectionner un profil');
            return;
        }

        if (!config) {
            this.showToastError('Veuillez sélectionner une configuration');
            return;
        }

        try {
            // Ajouter chaque URL à la queue
            const results = { success: 0, errors: [] };
            
            for (const url of urls) {
                try {
                    await this.apiPost('/api/queue/add', {
                        profile,
                        url,
                        config,
                        priority,
                        status: 'pending'
                    });
                    results.success++;
                } catch (e) {
                    results.errors.push(url);
                }
            }

            // Fermer le modal
            document.getElementById('bulk-import-modal')?.remove();

            // Rafraîchir la liste
            await this.loadQueue();

            // Afficher le résultat
            if (results.errors.length === 0) {
                this.showSuccess(`${results.success} URL(s) ajoutée(s) à la file avec succès !`);
            } else {
                this.showWarning(`${results.success} URL(s) ajoutée(s), ${results.errors.length} erreur(s)`);
            }
        } catch (error) {
            console.error('Erreur import bulk:', error);
            this.showToastError('Erreur lors de l\'import');
        }
    }

    // ========== VIEW MODE TOGGLE ==========

    setViewMode(mode) {
        this.viewMode = mode;
        // Mettre à jour les boutons
        const listBtn = this.$('#view-list');
        const kanbanBtn = this.$('#view-kanban');
        
        if (listBtn) {
            listBtn.style.background = mode === 'list' ? 'var(--primary)' : 'var(--bg-secondary)';
            listBtn.style.color = mode === 'list' ? 'white' : 'inherit';
        }
        if (kanbanBtn) {
            kanbanBtn.style.background = mode === 'kanban' ? 'var(--primary)' : 'var(--bg-secondary)';
            kanbanBtn.style.color = mode === 'kanban' ? 'white' : 'inherit';
        }
        
        this.renderQueue();
    }

    // ========== FILTERS ==========

    applyFilters() {
        this.filters.status = this.$('#queue-status-filter')?.value || 'all';
        this.filters.profile = this.$('#queue-profile-filter')?.value || 'all';
        this.filters.search = this.$('#queue-search')?.value.toLowerCase() || '';
        this.renderQueue();
    }

    getFilteredItems() {
        return this.queueItems.filter(item => {
            // Filter by status
            if (this.filters.status !== 'all' && item.status !== this.filters.status) {
                return false;
            }
            // Filter by profile
            if (this.filters.profile !== 'all' && item.profile !== this.filters.profile) {
                return false;
            }
            // Filter by search
            if (this.filters.search) {
                const searchText = `${item.url || ''} ${item.profile || ''} ${item.config || ''}`.toLowerCase();
                if (!searchText.includes(this.filters.search)) {
                    return false;
                }
            }
            return true;
        });
    }

    populateProfileFilter() {
        const profileSelect = this.$('#queue-profile-filter');
        if (!profileSelect) return;
        
        const profiles = [...new Set(this.queueItems.map(i => i.profile).filter(Boolean))];
        profiles.forEach(p => {
            if (!profileSelect.querySelector(`option[value="${p}"]`)) {
                const opt = document.createElement('option');
                opt.value = p;
                opt.textContent = p;
                profileSelect.appendChild(opt);
            }
        });
    }

    // ========== KANBAN VIEW ==========

    renderKanban() {
        const container = this.$('#queue-container');
        const filtered = this.getFilteredItems();
        
        const columns = {
            pending: { title: '⏳ En attente', items: [], color: '#6b7280' },
            running: { title: '⚡ En cours', items: [], color: '#3b82f6' },
            success: { title: '✅ Réussis', items: [], color: '#10b981' },
            failed: { title: '❌ Échoués', items: [], color: '#ef4444' }
        };

        // Trier les items dans les colonnes
        filtered.forEach(item => {
            const status = item.status || 'pending';
            if (columns[status]) {
                columns[status].items.push(item);
            } else {
                columns.pending.items.push(item);
            }
        });

        container.innerHTML = `
            <div class="kanban-board">
                ${Object.entries(columns).map(([key, col]) => `
                    <div class="kanban-column kanban-column-${key}" data-status="${key}">
                        <div class="kanban-column-header">
                            <span class="kanban-column-title">${col.title}</span>
                            <span class="kanban-column-count">${col.items.length}</span>
                        </div>
                        <div class="kanban-cards" data-status="${key}">
                            ${col.items.length === 0 ? `
                                <div class="kanban-empty">Aucun élément</div>
                            ` : col.items.map(item => this.renderKanbanCard(item)).join('')}
                        </div>
                    </div>
                `).join('')}
            </div>
        `;

        // Setup drag and drop
        this.setupKanbanDragDrop();
    }

    renderKanbanCard(item) {
        const url = item.url || 'URL inconnue';
        let domain = url;
        try {
            domain = url.includes('://') ? new URL(url).hostname : url;
        } catch (e) {}
        
        return `
            <div class="kanban-card" draggable="true" data-id="${item.id}">
                <div class="kanban-card-title" title="${this.escapeHtml(url)}">${this.escapeHtml(domain)}</div>
                <div class="kanban-card-meta">
                    <span>👤 ${this.escapeHtml(item.profile || '—')}</span>
                    <span>⚙️ ${this.escapeHtml(item.config || '—')}</span>
                </div>
                ${item.scheduled_at ? `
                    <div class="kanban-card-countdown" data-target="${item.scheduled_at}" style="font-size: 0.7rem; color: var(--primary); margin-top: 4px;">
                        ⏰ Planifié
                    </div>
                ` : ''}
                <div class="kanban-card-actions">
                    <button class="btn btn-small btn-secondary" onclick="queueSection.retryItem('${item.id}')" data-tooltip="Relancer">🔄</button>
                    <button class="btn btn-small btn-danger" onclick="queueSection.removeItem('${item.id}')" data-tooltip="Supprimer">🗑️</button>
                </div>
            </div>
        `;
    }

    setupKanbanDragDrop() {
        const cards = this.$$('.kanban-card');
        const columns = this.$$('.kanban-cards');

        cards.forEach(card => {
            card.addEventListener('dragstart', (e) => {
                card.classList.add('dragging');
                e.dataTransfer.setData('text/plain', card.dataset.id);
            });

            card.addEventListener('dragend', () => {
                card.classList.remove('dragging');
            });
        });

        columns.forEach(column => {
            column.addEventListener('dragover', (e) => {
                e.preventDefault();
                column.style.background = 'var(--bg-tertiary)';
            });

            column.addEventListener('dragleave', () => {
                column.style.background = '';
            });

            column.addEventListener('drop', async (e) => {
                e.preventDefault();
                column.style.background = '';
                
                const itemId = e.dataTransfer.getData('text/plain');
                const newStatus = column.dataset.status;
                
                // Mettre à jour le statut via API
                try {
                    await this.apiPost(`/api/queue/update/${itemId}`, { status: newStatus });
                    await this.loadQueue();
                } catch (error) {
                    console.error('Erreur mise à jour statut:', error);
                }
            });
        });
    }

    // ========== COUNTDOWN TIMERS ==========

    startCountdownTimers() {
        // Trouver le prochain item planifié
        setInterval(() => {
            this.updateCountdowns();
        }, 1000);
    }

    updateCountdowns() {
        const scheduledItems = this.queueItems.filter(item => 
            item.scheduled_at && new Date(item.scheduled_at) > new Date()
        );

        const countdownContainer = this.$('#next-drop-countdown');
        
        if (scheduledItems.length === 0) {
            if (countdownContainer) countdownContainer.style.display = 'none';
            return;
        }

        // Trouver le plus proche
        scheduledItems.sort((a, b) => new Date(a.scheduled_at) - new Date(b.scheduled_at));
        const nextItem = scheduledItems[0];
        const targetTime = new Date(nextItem.scheduled_at);
        const now = new Date();
        const diff = targetTime - now;

        if (diff <= 0) {
            if (countdownContainer) countdownContainer.style.display = 'none';
            return;
        }

        // Afficher le countdown
        if (countdownContainer) {
            countdownContainer.style.display = 'block';
            
            const hours = Math.floor(diff / (1000 * 60 * 60));
            const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
            const seconds = Math.floor((diff % (1000 * 60)) / 1000);

            const hoursEl = this.$('#countdown-hours');
            const minutesEl = this.$('#countdown-minutes');
            const secondsEl = this.$('#countdown-seconds');
            const targetNameEl = this.$('#countdown-target-name');
            
            if (hoursEl) hoursEl.textContent = String(hours).padStart(2, '0');
            if (minutesEl) minutesEl.textContent = String(minutes).padStart(2, '0');
            if (secondsEl) secondsEl.textContent = String(seconds).padStart(2, '0');
            if (targetNameEl) targetNameEl.textContent = nextItem.profile || nextItem.url?.substring(0, 30) || '';

            // Ajouter classe urgent si moins de 5 minutes
            const timer = this.$('#countdown-timer');
            if (diff < 5 * 60 * 1000) {
                timer?.classList.add('urgent');
            } else {
                timer?.classList.remove('urgent');
            }
        }
    }

    onDestroy() {
        // Cleanup is handled by SectionBase.stopAutoRefresh()
    }
}

// Export pour utilisation dans le dashboard
window.QueueSection = QueueSection;
