/**
 * Refunds Section - Dashboard Integration
 * Gestion des remboursements de tous les checkouts
 * @extends SectionBase
 */

class RefundsSection extends SectionBase {
    constructor(container) {
        super(container, 'refunds', {
            autoRefresh: true,
            refreshInterval: 300000 // 5 minutes
        });
        this.orders = [];
        this.pendingOrders = [];
        this.alerts = [];
        this.stats = {};
        this.filters = {
            status: 'all',
            site: 'all'
        };
        this.countdownInterval = null;
    }

    async init() {
        await super.init();
        this.startCountdownTimers();
    }
    
    async loadData() {
        await Promise.all([
            this.loadStats(),
            this.loadOrders(),
            this.loadAlerts(),
            this.loadPending()
        ]);
    }

    renderContent() {
        return `
            <div class="refunds-section">
                <!-- Stats Header -->
                <div class="refunds-stats-header" id="refunds-stats">
                    <div class="stat-card stat-total">
                        <span class="stat-value" id="refund-stat-total">0</span>
                        <label class="stat-label">Total</label>
                    </div>
                    <div class="stat-card stat-pending">
                        <span class="stat-value" id="refund-stat-pending">0</span>
                        <label class="stat-label">En attente</label>
                    </div>
                    <div class="stat-card stat-success">
                        <span class="stat-value" id="refund-stat-completed">0</span>
                        <label class="stat-label">Complétés</label>
                    </div>
                    <div class="stat-card stat-failed">
                        <span class="stat-value" id="refund-stat-overdue">0</span>
                        <label class="stat-label">En retard</label>
                    </div>
                    <div class="stat-card stat-rate">
                        <span class="stat-value" id="refund-stat-amount">0€</span>
                        <label class="stat-label">Montant pending</label>
                    </div>
                </div>

                <!-- Actions -->
                <div class="refunds-actions">
                    <button class="btn btn-primary" id="btn-create-order">
                        ➕ Ajouter une commande
                    </button>
                    <button class="btn btn-secondary" id="btn-check-deadlines">
                        🔔 Vérifier deadlines
                    </button>
                    <button class="btn btn-secondary" id="btn-refresh">
                        🔄 Rafraîchir
                    </button>
                    <button class="btn btn-danger" id="btn-clear-completed">
                        🗑️ Nettoyer terminés
                    </button>
                </div>

                <!-- Alerts Section -->
                <div class="refunds-alerts-section" id="refunds-alerts">
                    <h3>🚨 Alertes actives</h3>
                    <div class="alerts-list" id="alerts-list">
                        <div class="empty-state">Aucune alerte</div>
                    </div>
                </div>

                <!-- Pending Orders -->
                <div class="refunds-pending-section">
                    <h3>⏰ Commandes en attente</h3>
                    <div class="orders-filters">
                        <select id="refund-filter-status">
                            <option value="all">Tous les statuts</option>
                            <option value="pending">En attente</option>
                            <option value="initiated">Demandé</option>
                            <option value="failed">Échoué</option>
                            <option value="expired">Expiré</option>
                        </select>
                        <select id="refund-filter-site">
                            <option value="all">Tous les sites</option>
                        </select>
                    </div>
                    <div class="orders-list" id="pending-orders-list">
                        <div class="empty-state">Aucune commande en attente</div>
                    </div>
                </div>

                <!-- History -->
                <div class="refunds-history-section">
                    <h3>📋 Historique</h3>
                    <div class="orders-list" id="orders-history-list">
                        <div class="empty-state">Aucun historique</div>
                    </div>
                </div>
            </div>

            <!-- Create Order Modal -->
            <div id="create-order-modal" class="modal" style="display: none;">
                <div class="modal-backdrop"></div>
                <div class="modal-content">
                    <div class="modal-header">
                        <h3>➕ Nouvelle commande</h3>
                        <button class="btn-icon modal-close">✕</button>
                    </div>
                    <div class="modal-body">
                        <div class="form-group">
                            <label>Profile ID *</label>
                            <input type="text" id="order-profile-id" placeholder="ex: profile_001">
                        </div>
                        <div class="form-group">
                            <label>Site *</label>
                            <input type="text" id="order-site-name" placeholder="ex: amazon.fr">
                        </div>
                        <div class="form-group">
                            <label>Numéro de commande</label>
                            <input type="text" id="order-order-id" placeholder="ex: 123-456-789">
                        </div>
                        <div class="form-group">
                            <label>Montant (€)</label>
                            <input type="number" id="order-amount" step="0.01" placeholder="0.00">
                        </div>
                        <div class="form-group">
                            <label>URL de la commande</label>
                            <input type="url" id="order-url" placeholder="https://...">
                        </div>
                        <div class="form-group">
                            <label>URL d'annulation</label>
                            <input type="url" id="order-cancel-url" placeholder="https://...">
                        </div>
                        <div class="form-group">
                            <label>Deadline (heures)</label>
                            <input type="number" id="order-deadline-hours" placeholder="24">
                        </div>
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-secondary modal-close">Annuler</button>
                        <button class="btn btn-primary" id="btn-submit-order">Créer</button>
                    </div>
                </div>
            </div>
        `;
    }

    // ==================== API Calls ====================

    async loadStats() {
        try {
            this.stats = await this.apiGet('/api/refund/stats');
            this.renderStats();
        } catch (error) {
            console.error('[Refunds] Erreur chargement stats:', error);
        }
    }

    async loadOrders(limit = 50, offset = 0) {
        try {
            const params = new URLSearchParams({ limit, offset });
            if (this.filters.status && this.filters.status !== 'all') {
                params.append('status', this.filters.status);
            }
            if (this.filters.site && this.filters.site !== 'all') {
                params.append('site', this.filters.site);
            }

            const data = await this.apiGet(`/api/refund/orders?${params}`);
            this.orders = data.orders || [];
            this.renderOrders();
        } catch (error) {
            console.error('[Refunds] Erreur chargement commandes:', error);
            this.showToastError('Impossible de charger les commandes');
        }
    }

    async loadPending() {
        try {
            const data = await this.apiGet('/api/refund/pending');
            this.pendingOrders = data.orders || [];
            this.renderPending();
        } catch (error) {
            console.error('[Refunds] Erreur chargement pending:', error);
        }
    }

    async loadAlerts() {
        try {
            const data = await this.apiGet('/api/refund/alerts');
            this.alerts = data.alerts || [];
            this.renderAlerts();
        } catch (error) {
            console.error('[Refunds] Erreur chargement alertes:', error);
        }
    }

    async createOrder(orderData) {
        try {
            const order = await this.apiPost('/api/refund/orders', orderData);
            this.showSuccess('Commande ajoutée');
            await this.loadData();
            return order;
        } catch (error) {
            console.error('[Refunds] Erreur création:', error);
            this.showToastError(`Erreur: ${error.message}`);
            throw error;
        }
    }

    async markInitiated(orderId, notes = '') {
        try {
            await this.apiPost(`/api/refund/orders/${orderId}/initiated`, { notes });
            this.showSuccess('Refund marqué comme demandé');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors du marquage');
        }
    }

    async markCompleted(orderId, notes = '') {
        try {
            await this.apiPost(`/api/refund/orders/${orderId}/completed`, { notes });
            this.showSuccess('Refund effectué !');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors du marquage');
        }
    }

    async markFailed(orderId, reason = '') {
        try {
            await this.apiPost(`/api/refund/orders/${orderId}/failed`, { reason });
            this.showSuccess('Refund marqué comme échoué');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors du marquage');
        }
    }

    async markNotNeeded(orderId, reason = '') {
        try {
            await this.apiPost(`/api/refund/orders/${orderId}/not-needed`, { reason });
            this.showSuccess('Marqué comme non nécessaire');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors du marquage');
        }
    }

    async extendDeadline(orderId, extraHours = 24) {
        try {
            await this.apiPost(`/api/refund/orders/${orderId}/extend`, { extra_hours: extraHours });
            this.showSuccess(`Deadline étendue de ${extraHours}h`);
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors de l\'extension');
        }
    }

    async acknowledgeAlert(orderId) {
        try {
            await this.apiPost(`/api/refund/alerts/${orderId}/acknowledge`);
            await this.loadAlerts();
        } catch (error) {
            console.error('[Refunds] Erreur acknowledge:', error);
        }
    }

    async checkDeadlines() {
        try {
            const data = await this.apiPost('/api/refund/check-deadlines');
            if (data.new_alerts > 0) {
                this.showWarning(`${data.new_alerts} nouvelle(s) alerte(s) !`);
            }
            await this.loadData();
        } catch (error) {
            console.error('[Refunds] Erreur check deadlines:', error);
        }
    }

    async deleteOrder(orderId) {
        if (!confirm('Supprimer cette commande ?')) return;
        
        try {
            await this.apiDelete(`/api/refund/orders/${orderId}`);
            this.showSuccess('Commande supprimée');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors de la suppression');
        }
    }

    async clearCompleted() {
        if (!confirm('Supprimer toutes les commandes terminées ?')) return;
        
        try {
            const data = await this.apiDelete('/api/refund/orders/completed');
            this.showSuccess(`${data.deleted} commande(s) supprimée(s)`);
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors de la suppression');
        }
    }

    // ==================== Rendering ====================

    renderStats() {
        const stats = this.stats || {};
        const byStatus = stats.by_status || {};
        const amounts = stats.amounts || {};

        const totalEl = this.$('#refund-stat-total');
        const pendingEl = this.$('#refund-stat-pending');
        const completedEl = this.$('#refund-stat-completed');
        const overdueEl = this.$('#refund-stat-overdue');
        const amountEl = this.$('#refund-stat-amount');
        
        if (totalEl) totalEl.textContent = stats.total_orders || 0;
        if (pendingEl) pendingEl.textContent = (byStatus.pending || 0) + (byStatus.initiated || 0);
        if (completedEl) completedEl.textContent = byStatus.completed || 0;
        if (overdueEl) overdueEl.textContent = stats.overdue_count || 0;
        if (amountEl) amountEl.textContent = `${(amounts.pending || 0).toFixed(2)}€`;

        // Update site filter
        const siteFilter = this.$('#refund-filter-site');
        if (siteFilter && stats.by_site) {
            const currentValue = siteFilter.value;
            siteFilter.innerHTML = '<option value="all">Tous les sites</option>';
            Object.keys(stats.by_site).forEach(site => {
                siteFilter.innerHTML += `<option value="${this.escapeHtml(site)}">${this.escapeHtml(site)}</option>`;
            });
            siteFilter.value = currentValue;
        }
    }

    renderAlerts() {
        const container = this.$('#alerts-list');
        if (!container) return;

        const unacknowledged = this.alerts.filter(a => !a.acknowledged);
        
        if (unacknowledged.length === 0) {
            container.innerHTML = '<div class="empty-state">✅ Aucune alerte active</div>';
            return;
        }

        container.innerHTML = unacknowledged.map(alert => `
            <div class="alert-item ${this.getPriorityClass(alert.alert_type)}">
                <div class="alert-icon">${this.getAlertIcon(alert.alert_type)}</div>
                <div class="alert-content">
                    <div class="alert-message">${this.escapeHtml(alert.message)}</div>
                    <div class="alert-meta">
                        <span>${this.escapeHtml(alert.site_name)}</span>
                        <span>•</span>
                        <span>${this.formatDate(alert.created_at)}</span>
                    </div>
                </div>
                <div class="alert-actions">
                    <button class="btn btn-sm btn-primary" data-action="complete" data-id="${alert.order_id}">
                        ✅ Refund
                    </button>
                    <button class="btn btn-sm btn-secondary" data-action="acknowledge" data-id="${alert.order_id}">
                        👁️ Vu
                    </button>
                </div>
            </div>
        `).join('');
    }

    renderPending() {
        const container = this.$('#pending-orders-list');
        if (!container) return;

        const orders = this.pendingOrders || [];
        
        if (orders.length === 0) {
            container.innerHTML = '<div class="empty-state">✅ Aucune commande en attente de refund</div>';
            return;
        }

        container.innerHTML = orders.map(order => this.renderOrderCard(order, true)).join('');
    }

    renderOrders() {
        const container = this.$('#orders-history-list');
        if (!container) return;

        const completed = this.orders.filter(o => 
            ['completed', 'not_needed'].includes(o.refund_status)
        );
        
        if (completed.length === 0) {
            container.innerHTML = '<div class="empty-state">Aucun historique</div>';
            return;
        }

        container.innerHTML = completed.map(order => this.renderOrderCard(order, false)).join('');
    }

    renderOrderCard(order, showActions = true) {
        const deadline = order.refund_deadline ? new Date(order.refund_deadline) : null;
        const hoursRemaining = deadline ? (deadline - new Date()) / (1000 * 60 * 60) : null;
        const priorityClass = hoursRemaining !== null ? this.getPriorityFromHours(hoursRemaining) : '';
        const statusBadge = this.getStatusBadge(order.refund_status);

        return `
            <div class="order-card ${priorityClass}" data-order-id="${order.id}">
                <div class="order-header">
                    <div class="order-site">
                        <strong>${this.escapeHtml(order.site_name)}</strong>
                        ${order.order_id ? `<span class="order-id">#${this.escapeHtml(order.order_id)}</span>` : ''}
                    </div>
                    ${statusBadge}
                </div>
                
                <div class="order-body">
                    <div class="order-info">
                        <div class="info-row">
                            <span class="label">Profile:</span>
                            <span>${this.escapeHtml(order.profile_id)}</span>
                        </div>
                        ${order.amount > 0 ? `
                            <div class="info-row">
                                <span class="label">Montant:</span>
                                <span class="amount">${order.amount.toFixed(2)} ${order.currency || 'EUR'}</span>
                            </div>
                        ` : ''}
                        <div class="info-row">
                            <span class="label">Créé:</span>
                            <span>${this.formatDate(order.created_at)}</span>
                        </div>
                        ${order.refund_deadline && showActions ? `
                            <div class="info-row deadline-row">
                                <span class="label">Deadline:</span>
                                <span class="countdown" data-deadline="${order.refund_deadline}">
                                    ${this.formatCountdown(hoursRemaining)}
                                </span>
                            </div>
                        ` : ''}
                    </div>
                    
                    ${order.cancel_url || order.order_url ? `
                        <div class="order-links">
                            ${order.order_url ? `<a href="${order.order_url}" target="_blank" class="btn btn-sm btn-link">📦 Voir</a>` : ''}
                            ${order.cancel_url ? `<a href="${order.cancel_url}" target="_blank" class="btn btn-sm btn-link">❌ Annuler</a>` : ''}
                        </div>
                    ` : ''}
                </div>
                
                ${showActions ? `
                    <div class="order-actions">
                        ${order.refund_status === 'pending' ? `
                            <button class="btn btn-sm btn-warning" data-action="initiated" data-id="${order.id}">📤 Demandé</button>
                        ` : ''}
                        <button class="btn btn-sm btn-success" data-action="completed" data-id="${order.id}">✅ OK</button>
                        <button class="btn btn-sm btn-danger" data-action="failed" data-id="${order.id}">❌ Échoué</button>
                        <button class="btn btn-sm btn-secondary" data-action="not-needed" data-id="${order.id}">⏭️ Skip</button>
                        <button class="btn btn-sm btn-secondary" data-action="extend" data-id="${order.id}">⏰ +24h</button>
                        <button class="btn btn-sm btn-icon" data-action="delete" data-id="${order.id}">🗑️</button>
                    </div>
                ` : ''}
            </div>
        `;
    }

    // ==================== Helpers ====================

    getPriorityClass(alertType) {
        const classes = {
            'deadline_exceeded': 'priority-urgent',
            'urgent': 'priority-urgent',
            'critical': 'priority-critical',
            'warning': 'priority-warning'
        };
        return classes[alertType] || '';
    }

    getPriorityFromHours(hours) {
        if (hours <= 0) return 'priority-urgent';
        if (hours <= 2) return 'priority-urgent';
        if (hours <= 6) return 'priority-critical';
        if (hours <= 12) return 'priority-warning';
        return '';
    }

    getAlertIcon(alertType) {
        const icons = {
            'deadline_exceeded': '🚨',
            'urgent': '🔴',
            'critical': '🟠',
            'warning': '🟡'
        };
        return icons[alertType] || '⚠️';
    }

    getStatusBadge(status) {
        const badges = {
            'pending': '<span class="badge badge-warning">En attente</span>',
            'initiated': '<span class="badge badge-info">Demandé</span>',
            'processing': '<span class="badge badge-info">En cours</span>',
            'completed': '<span class="badge badge-success">Remboursé</span>',
            'failed': '<span class="badge badge-danger">Échoué</span>',
            'expired': '<span class="badge badge-danger">Expiré</span>',
            'not_needed': '<span class="badge badge-secondary">Non nécessaire</span>'
        };
        return badges[status] || `<span class="badge">${status}</span>`;
    }

    formatCountdown(hours) {
        if (hours === null) return '-';
        if (hours <= 0) return '⚠️ EXPIRÉ';
        
        const h = Math.floor(hours);
        const m = Math.floor((hours - h) * 60);
        
        if (h >= 24) {
            const d = Math.floor(h / 24);
            return `${d}j ${h % 24}h`;
        }
        return `${h}h ${m}m`;
    }

    startCountdownTimers() {
        this.countdownInterval = setInterval(() => {
            this.$$('.countdown[data-deadline]').forEach(el => {
                const deadline = new Date(el.dataset.deadline);
                const hours = (deadline - new Date()) / (1000 * 60 * 60);
                el.textContent = this.formatCountdown(hours);
                
                const card = el.closest('.order-card');
                if (card) {
                    card.classList.remove('priority-urgent', 'priority-critical', 'priority-warning');
                    const priority = this.getPriorityFromHours(hours);
                    if (priority) card.classList.add(priority);
                }
            });
        }, 60000);
    }

    // ==================== Event Handlers ====================

    setupEventListeners() {
        this.delegate('click', '#btn-create-order', () => this.showCreateModal());
        this.delegate('click', '#btn-check-deadlines', () => this.checkDeadlines());
        this.delegate('click', '#btn-refresh', () => this.loadData());
        this.delegate('click', '#btn-clear-completed', () => this.clearCompleted());
        
        this.delegate('change', '#refund-filter-status', () => this.onFilterChange());
        this.delegate('change', '#refund-filter-site', () => this.onFilterChange());
        
        this.delegate('click', '.modal-close, .modal-backdrop', () => this.closeCreateModal());
        this.delegate('click', '#btn-submit-order', () => this.submitCreateOrder());
        
        // Order actions
        this.delegate('click', '[data-action]', (e, target) => {
            const id = target.dataset.id;
            const action = target.dataset.action;
            
            switch (action) {
                case 'complete':
                case 'completed':
                    this.markCompleted(id);
                    break;
                case 'acknowledge':
                    this.acknowledgeAlert(id);
                    break;
                case 'initiated':
                    this.markInitiated(id);
                    break;
                case 'failed':
                    this.markFailed(id);
                    break;
                case 'not-needed':
                    this.markNotNeeded(id);
                    break;
                case 'extend':
                    this.extendDeadline(id, 24);
                    break;
                case 'delete':
                    this.deleteOrder(id);
                    break;
            }
        });

        // Keyboard shortcuts
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape') {
                this.closeCreateModal();
            }
        });
    }

    onFilterChange() {
        this.filters.status = this.$('#refund-filter-status')?.value || 'all';
        this.filters.site = this.$('#refund-filter-site')?.value || 'all';
        this.loadOrders();
    }

    showCreateModal() {
        const modal = this.$('#create-order-modal');
        if (modal) modal.style.display = 'flex';
    }

    closeCreateModal() {
        const modal = this.$('#create-order-modal');
        if (modal) modal.style.display = 'none';
        
        ['order-profile-id', 'order-site-name', 'order-order-id', 'order-amount', 
         'order-url', 'order-cancel-url', 'order-deadline-hours'].forEach(id => {
            const el = this.$(`#${id}`);
            if (el) el.value = '';
        });
    }

    async submitCreateOrder() {
        const profileId = this.$('#order-profile-id')?.value;
        const siteName = this.$('#order-site-name')?.value;

        if (!profileId || !siteName) {
            this.showToastError('Profile ID et Site sont obligatoires');
            return;
        }

        const orderData = {
            profile_id: profileId,
            site_name: siteName,
            order_id: this.$('#order-order-id')?.value || '',
            amount: parseFloat(this.$('#order-amount')?.value) || 0,
            order_url: this.$('#order-url')?.value || '',
            cancel_url: this.$('#order-cancel-url')?.value || ''
        };

        const deadlineHours = parseInt(this.$('#order-deadline-hours')?.value);
        if (deadlineHours > 0) {
            orderData.custom_deadline_hours = deadlineHours;
        }

        await this.createOrder(orderData);
        this.closeCreateModal();
    }

    onDestroy() {
        if (this.countdownInterval) {
            clearInterval(this.countdownInterval);
        }
    }
}

// Export pour utilisation globale
window.RefundsSection = RefundsSection;
window.refundsSection = null;

document.addEventListener('DOMContentLoaded', () => {
    const container = document.querySelector('#tab-refunds .tab-body, .refunds-section');
    if (container) {
        window.refundsSection = new RefundsSection(container);
        window.refundsSection.init();
    }
});
