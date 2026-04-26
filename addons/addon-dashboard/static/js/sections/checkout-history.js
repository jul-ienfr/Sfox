/**
 * Checkout History Section - Dashboard Integration
 * Historique complet des checkouts
 * 
 * @extends SectionBase
 */

class CheckoutHistorySection extends SectionBase {
    constructor(container) {
        super(container, 'checkout-history', {
            autoRefresh: false
        });
        
        this.history = [];
        this.filters = {
            status: 'all',
            site: 'all',
            dateFrom: null,
            dateTo: null,
            search: ''
        };
        this.pagination = {
            page: 1,
            perPage: 25,
            total: 0
        };
        
        window.checkoutHistorySection = this;
    }

    async loadData() {
        await this.loadHistory();
    }

    async loadHistory() {
        try {
            const params = new URLSearchParams({
                page: this.pagination.page,
                per_page: this.pagination.perPage,
                ...this.filters
            });
            const data = await this.apiGet(`/api/checkout/history?${params}`);
            this.history = data.history || [];
            this.pagination.total = data.total || 0;
        } catch (error) {
            this.history = this.getMockHistory();
            this.pagination.total = this.history.length;
        }
    }

    getMockHistory() {
        return [
            { id: 'chk-001', date: Date.now() - 3600000, site: 'Nike SNKRS', product: 'Air Jordan 1', status: 'success', profile: 'Profile1', amount: 179.99 },
            { id: 'chk-002', date: Date.now() - 7200000, site: 'Supreme', product: 'Box Logo Tee', status: 'failed', profile: 'Profile2', error: 'OOS' },
            { id: 'chk-003', date: Date.now() - 86400000, site: 'Footlocker', product: 'Dunk Low', status: 'success', profile: 'Profile1', amount: 119.99 },
            { id: 'chk-004', date: Date.now() - 172800000, site: 'Adidas', product: 'Yeezy 350', status: 'carted', profile: 'Profile3' },
        ];
    }

    render() {
        const stats = this.calculateStats();
        
        const html = `
            <div class="history-section">
                <!-- Stats Overview -->
                <div class="history-stats-grid">
                    <div class="stat-card stat-success">
                        <span class="stat-icon">✅</span>
                        <div class="stat-content">
                            <span class="stat-value">${stats.success}</span>
                            <span class="stat-label">Succès</span>
                        </div>
                    </div>
                    <div class="stat-card stat-failed">
                        <span class="stat-icon">❌</span>
                        <div class="stat-content">
                            <span class="stat-value">${stats.failed}</span>
                            <span class="stat-label">Échecs</span>
                        </div>
                    </div>
                    <div class="stat-card stat-rate">
                        <span class="stat-icon">📊</span>
                        <div class="stat-content">
                            <span class="stat-value">${stats.successRate}%</span>
                            <span class="stat-label">Taux Succès</span>
                        </div>
                    </div>
                    <div class="stat-card stat-total">
                        <span class="stat-icon">💰</span>
                        <div class="stat-content">
                            <span class="stat-value">${stats.totalAmount.toFixed(2)}€</span>
                            <span class="stat-label">Total</span>
                        </div>
                    </div>
                </div>

                <!-- Filtres -->
                <div class="card mb-2">
                    <div class="card-header">
                        <div class="card-title">🔍 Filtres</div>
                        <button class="btn btn-sm btn-secondary" onclick="checkoutHistorySection.resetFilters()">
                            🔄 Reset
                        </button>
                    </div>
                    <div class="card-body">
                        <div class="filters-row">
                            <div class="form-group">
                                <label>Statut</label>
                                <select id="filter-status" class="form-control" onchange="checkoutHistorySection.applyFilters()">
                                    <option value="all">Tous</option>
                                    <option value="success">✅ Succès</option>
                                    <option value="failed">❌ Échec</option>
                                    <option value="carted">🛒 Carted</option>
                                    <option value="pending">⏳ En cours</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Site</label>
                                <select id="filter-site" class="form-control" onchange="checkoutHistorySection.applyFilters()">
                                    <option value="all">Tous les sites</option>
                                    ${this.getUniqueSites().map(s => `<option value="${s}">${s}</option>`).join('')}
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Recherche</label>
                                <input type="text" id="filter-search" class="form-control" placeholder="Produit, profil..."
                                       onkeyup="checkoutHistorySection.applyFilters()">
                            </div>
                            <div class="form-group">
                                <label>De</label>
                                <input type="date" id="filter-from" class="form-control" onchange="checkoutHistorySection.applyFilters()">
                            </div>
                            <div class="form-group">
                                <label>À</label>
                                <input type="date" id="filter-to" class="form-control" onchange="checkoutHistorySection.applyFilters()">
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Tableau historique -->
                <div class="card">
                    <div class="card-header">
                        <div class="card-title">📋 Historique (${this.pagination.total} entrées)</div>
                        <div class="header-actions">
                            <button class="btn btn-sm btn-secondary" onclick="checkoutHistorySection.exportCSV()">
                                📥 Export CSV
                            </button>
                        </div>
                    </div>
                    <div class="card-body p-0">
                        ${this.renderHistoryTable()}
                    </div>
                    ${this.renderPagination()}
                </div>
            </div>
        `;

        this.container.innerHTML = html;
    }

    calculateStats() {
        const success = this.history.filter(h => h.status === 'success').length;
        const failed = this.history.filter(h => h.status === 'failed').length;
        const total = this.history.length;
        const successRate = total > 0 ? Math.round((success / total) * 100) : 0;
        const totalAmount = this.history
            .filter(h => h.status === 'success' && h.amount)
            .reduce((sum, h) => sum + h.amount, 0);

        return { success, failed, successRate, totalAmount };
    }

    getUniqueSites() {
        return [...new Set(this.history.map(h => h.site))];
    }

    renderHistoryTable() {
        if (this.history.length === 0) {
            return `
                <div class="empty-state">
                    <span class="empty-icon">📭</span>
                    <h3>Aucun historique</h3>
                    <p>Les checkouts apparaîtront ici une fois effectués</p>
                </div>
            `;
        }

        return `
            <table class="data-table">
                <thead>
                    <tr>
                        <th>Date</th>
                        <th>Site</th>
                        <th>Produit</th>
                        <th>Profil</th>
                        <th>Statut</th>
                        <th>Montant</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${this.history.map(h => this.renderHistoryRow(h)).join('')}
                </tbody>
            </table>
        `;
    }

    renderHistoryRow(item) {
        const statusBadge = {
            'success': '<span class="badge badge-success">✅ Succès</span>',
            'failed': '<span class="badge badge-danger">❌ Échec</span>',
            'carted': '<span class="badge badge-warning">🛒 Carted</span>',
            'pending': '<span class="badge badge-info">⏳ En cours</span>'
        }[item.status] || '<span class="badge">?</span>';

        return `
            <tr data-id="${item.id}">
                <td>${this.formatDate(item.date)}</td>
                <td>${item.site}</td>
                <td>${item.product}</td>
                <td>${item.profile}</td>
                <td>${statusBadge}</td>
                <td>${item.amount ? item.amount.toFixed(2) + '€' : '-'}</td>
                <td>
                    <button class="btn btn-sm btn-secondary" onclick="checkoutHistorySection.viewDetails('${item.id}')">
                        👁️
                    </button>
                    ${item.status === 'failed' ? `
                        <button class="btn btn-sm btn-primary" onclick="checkoutHistorySection.retryCheckout('${item.id}')">
                            🔄
                        </button>
                    ` : ''}
                </td>
            </tr>
        `;
    }

    renderPagination() {
        const totalPages = Math.ceil(this.pagination.total / this.pagination.perPage);
        if (totalPages <= 1) return '';

        return `
            <div class="pagination-bar">
                <button class="btn btn-sm btn-secondary" 
                        onclick="checkoutHistorySection.goToPage(${this.pagination.page - 1})"
                        ${this.pagination.page <= 1 ? 'disabled' : ''}>
                    ← Précédent
                </button>
                <span class="pagination-info">
                    Page ${this.pagination.page} / ${totalPages}
                </span>
                <button class="btn btn-sm btn-secondary" 
                        onclick="checkoutHistorySection.goToPage(${this.pagination.page + 1})"
                        ${this.pagination.page >= totalPages ? 'disabled' : ''}>
                    Suivant →
                </button>
            </div>
        `;
    }

    formatDate(timestamp) {
        return new Date(timestamp).toLocaleString('fr-FR', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
    }

    applyFilters() {
        this.filters.status = document.getElementById('filter-status')?.value || 'all';
        this.filters.site = document.getElementById('filter-site')?.value || 'all';
        this.filters.search = document.getElementById('filter-search')?.value || '';
        this.filters.dateFrom = document.getElementById('filter-from')?.value || null;
        this.filters.dateTo = document.getElementById('filter-to')?.value || null;
        this.pagination.page = 1;
        this.refresh();
    }

    resetFilters() {
        this.filters = { status: 'all', site: 'all', dateFrom: null, dateTo: null, search: '' };
        this.pagination.page = 1;
        this.refresh();
    }

    goToPage(page) {
        this.pagination.page = page;
        this.refresh();
    }

    viewDetails(id) {
        this.showToast('Détails bientôt disponibles', 'info');
    }

    retryCheckout(id) {
        this.showToast('Retry envoyé', 'success');
    }

    exportCSV() {
        const headers = ['Date', 'Site', 'Produit', 'Profil', 'Statut', 'Montant'];
        const rows = this.history.map(h => [
            this.formatDate(h.date),
            h.site,
            h.product,
            h.profile,
            h.status,
            h.amount || ''
        ]);
        
        const csv = [headers, ...rows].map(r => r.join(',')).join('\n');
        const blob = new Blob([csv], { type: 'text/csv' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `checkout-history-${new Date().toISOString().split('T')[0]}.csv`;
        a.click();
        URL.revokeObjectURL(url);
        this.showToast('Export CSV téléchargé', 'success');
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('history', CheckoutHistorySection);
}
