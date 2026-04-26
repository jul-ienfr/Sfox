/**
 * History Viewer Component
 * Liste des imports passés avec filtres et fonctionnalité de rollback
 *
 * @class HistoryViewer
 */
class HistoryViewer {
    constructor(options = {}) {
        this.cardChecker = options.cardChecker || null;
        this.imports = [];
        this.filters = {
            format: 'all',
            status: 'all',
            dateFrom: null,
            dateTo: null,
            search: ''
        };
        this.pagination = {
            page: 1,
            limit: 20,
            total: 0
        };
    }

    /**
     * Show history modal
     */
    async showModal() {
        await this.loadHistory();

        const modal = document.createElement('div');
        modal.className = 'modal-overlay cc-history-modal';
        modal.innerHTML = `
            <div class="modal-content cc-modal-large">
                <div class="modal-header">
                    <h3>📜 Historique des imports</h3>
                    <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                </div>
                <div class="modal-body cc-history-body">
                    <!-- Filters -->
                    <div class="cc-history-filters">
                        <div class="cc-filter-group">
                            <input type="text" id="cc-history-search" placeholder="Rechercher..." value="${this.filters.search}">
                        </div>
                        <div class="cc-filter-group">
                            <select id="cc-history-format" class="cc-select">
                                <option value="all" ${this.filters.format === 'all' ? 'selected' : ''}>Tous formats</option>
                                <option value="emoji_kv" ${this.filters.format === 'emoji_kv' ? 'selected' : ''}>Emoji KV</option>
                                <option value="csv" ${this.filters.format === 'csv' ? 'selected' : ''}>CSV</option>
                                <option value="json" ${this.filters.format === 'json' ? 'selected' : ''}>JSON</option>
                                <option value="xlsx" ${this.filters.format === 'xlsx' ? 'selected' : ''}>Excel</option>
                            </select>
                        </div>
                        <div class="cc-filter-group">
                            <select id="cc-history-status" class="cc-select">
                                <option value="all" ${this.filters.status === 'all' ? 'selected' : ''}>Tous statuts</option>
                                <option value="completed" ${this.filters.status === 'completed' ? 'selected' : ''}>Terminé</option>
                                <option value="failed" ${this.filters.status === 'failed' ? 'selected' : ''}>Échoué</option>
                                <option value="partial" ${this.filters.status === 'partial' ? 'selected' : ''}>Partiel</option>
                            </select>
                        </div>
                        <div class="cc-filter-group">
                            <input type="date" id="cc-history-date-from" ${this.filters.dateFrom ? `value="${this.filters.dateFrom}"` : ''}>
                            <input type="date" id="cc-history-date-to" ${this.filters.dateTo ? `value="${this.filters.dateTo}"` : ''}>
                        </div>
                        <button class="btn btn-sm btn-cc-secondary" id="cc-history-reset-btn">Réinitialiser</button>
                    </div>

                    <!-- Stats Summary -->
                    <div class="cc-history-stats" id="cc-history-stats">
                        ${this._renderStatsSummary()}
                    </div>

                    <!-- Import List -->
                    <div class="cc-history-list" id="cc-history-list">
                        ${this._renderImportList()}
                    </div>

                    <!-- Pagination -->
                    <div class="cc-history-pagination" id="cc-history-pagination">
                        ${this._renderPagination()}
                    </div>
                </div>
                <div class="modal-footer">
                    <button class="btn btn-secondary" onclick="this.closest('.modal-overlay').remove()">Fermer</button>
                </div>
            </div>
        `;

        document.body.appendChild(modal);
        this._setupHistoryEvents(modal);
    }

    /**
     * Load history from server
     */
    async loadHistory() {
        try {
            const params = new URLSearchParams();
            params.append('page', this.pagination.page);
            params.append('limit', this.pagination.limit);
            if (this.filters.format !== 'all') params.append('format', this.filters.format);
            if (this.filters.status !== 'all') params.append('status', this.filters.status);
            if (this.filters.search) params.append('search', this.filters.search);
            if (this.filters.dateFrom) params.append('date_from', this.filters.dateFrom);
            if (this.filters.dateTo) params.append('date_to', this.filters.dateTo);

            const response = await fetch(`/api/card-checker/cards/import/history?${params}`);
            if (response.ok) {
                const data = await response.json();
                this.imports = data.imports || [];
                this.pagination.total = data.total || 0;
            }
        } catch (error) {
            console.error('[HistoryViewer] Error loading history:', error);
            this.imports = [];
        }
    }

    /**
     * Render stats summary
     * @private
     */
    _renderStatsSummary() {
        const totalImports = this.imports.length;
        const totalCards = this.imports.reduce((sum, imp) => sum + (imp.imported || 0), 0);
        const totalErrors = this.imports.reduce((sum, imp) => sum + (imp.errors_count || 0), 0);
        const successRate = totalImports > 0
            ? Math.round((this.imports.filter(i => i.status === 'completed').length / totalImports) * 100)
            : 0;

        return `
            <div class="cc-stat-cards">
                <div class="cc-stat-card">
                    <div class="cc-stat-value">${totalImports}</div>
                    <div class="cc-stat-label">Imports</div>
                </div>
                <div class="cc-stat-card">
                    <div class="cc-stat-value">${totalCards}</div>
                    <div class="cc-stat-label">Cartes importées</div>
                </div>
                <div class="cc-stat-card">
                    <div class="cc-stat-value">${totalErrors}</div>
                    <div class="cc-stat-label">Erreurs</div>
                </div>
                <div class="cc-stat-card">
                    <div class="cc-stat-value">${successRate}%</div>
                    <div class="cc-stat-label">Taux de succès</div>
                </div>
            </div>
        `;
    }

    /**
     * Render import list
     * @private
     */
    _renderImportList() {
        if (this.imports.length === 0) {
            return '<p class="cc-empty-state">Aucun import trouvé</p>';
        }

        return `
            <table class="cc-history-table">
                <thead>
                    <tr>
                        <th>Date/Heure</th>
                        <th>Fichier</th>
                        <th>Format</th>
                        <th>Statut</th>
                        <th>Importées</th>
                        <th>Ignorées</th>
                        <th>Erreurs</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    ${this.imports.map(imp => `
                        <tr class="cc-history-row" data-import-id="${imp.id}">
                            <td>${this._formatDateTime(imp.timestamp)}</td>
                            <td>${this._escapeHtml(imp.filename || '-')}</td>
                            <td><span class="cc-badge cc-badge-info">${this._escapeHtml(imp.format || '-')}</span></td>
                            <td>${this._renderStatusBadge(imp.status)}</td>
                            <td>${imp.imported || 0}</td>
                            <td>${imp.skipped || 0}</td>
                            <td>${imp.errors_count || 0}</td>
                            <td>
                                <div class="cc-row-actions">
                                    <button class="btn btn-sm btn-cc-secondary cc-view-details-btn" data-import-id="${imp.id}" title="Voir détails">
                                        👁️
                                    </button>
                                    ${imp.can_rollback ? `
                                    <button class="btn btn-sm btn-cc-warning cc-rollback-btn" data-import-id="${imp.id}" title="Annuler l'import">
                                        ↩️
                                    </button>
                                    ` : ''}
                                    <button class="btn btn-sm btn-cc-secondary cc-export-report-btn" data-import-id="${imp.id}" title="Exporter rapport">
                                        📄
                                    </button>
                                </div>
                            </td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
        `;
    }

    /**
     * Render pagination
     * @private
     */
    _renderPagination() {
        const totalPages = Math.ceil(this.pagination.total / this.pagination.limit);
        if (totalPages <= 1) return '';

        const pages = [];
        for (let i = 1; i <= totalPages; i++) {
            if (i === 1 || i === totalPages || (i >= this.pagination.page - 2 && i <= this.pagination.page + 2)) {
                pages.push(i);
            } else if (pages[pages.length - 1] !== '...') {
                pages.push('...');
            }
        }

        return `
            <div class="cc-pagination">
                <button class="btn btn-sm btn-cc-secondary ${this.pagination.page === 1 ? 'disabled' : ''}"
                        data-page="${this.pagination.page - 1}" ${this.pagination.page === 1 ? 'disabled' : ''}>
                    ← Précédent
                </button>
                ${pages.map(p => p === '...'
                    ? '<span class="cc-pagination-ellipsis">...</span>'
                    : `<button class="btn btn-sm ${p === this.pagination.page ? 'btn-cc-primary' : 'btn-cc-secondary'}" data-page="${p}">${p}</button>`
                ).join('')}
                <button class="btn btn-sm btn-cc-secondary ${this.pagination.page === totalPages ? 'disabled' : ''}"
                        data-page="${this.pagination.page + 1}" ${this.pagination.page === totalPages ? 'disabled' : ''}>
                    Suivant →
                </button>
            </div>
        `;
    }

    /**
     * Setup event listeners
     * @private
     */
    _setupHistoryEvents(modal) {
        // Filter inputs
        const searchInput = modal.querySelector('#cc-history-search');
        const formatSelect = modal.querySelector('#cc-history-format');
        const statusSelect = modal.querySelector('#cc-history-status');
        const dateFromInput = modal.querySelector('#cc-history-date-from');
        const dateToInput = modal.querySelector('#cc-history-date-to');

        const applyFilters = async () => {
            this.filters.search = searchInput.value;
            this.filters.format = formatSelect.value;
            this.filters.status = statusSelect.value;
            this.filters.dateFrom = dateFromInput.value;
            this.filters.dateTo = dateToInput.value;
            this.pagination.page = 1;
            await this.loadHistory();
            this._refreshHistoryContent(modal);
        };

        let searchTimeout;
        searchInput.addEventListener('input', () => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(applyFilters, 300);
        });

        formatSelect.addEventListener('change', applyFilters);
        statusSelect.addEventListener('change', applyFilters);
        dateFromInput.addEventListener('change', applyFilters);
        dateToInput.addEventListener('change', applyFilters);

        // Reset button
        modal.querySelector('#cc-history-reset-btn').addEventListener('click', async () => {
            searchInput.value = '';
            formatSelect.value = 'all';
            statusSelect.value = 'all';
            dateFromInput.value = '';
            dateToInput.value = '';
            this.filters = { format: 'all', status: 'all', dateFrom: null, dateTo: null, search: '' };
            this.pagination.page = 1;
            await this.loadHistory();
            this._refreshHistoryContent(modal);
        });

        // Pagination buttons
        modal.querySelector('.cc-history-pagination').addEventListener('click', async (e) => {
            if (e.target.dataset.page) {
                this.pagination.page = parseInt(e.target.dataset.page);
                await this.loadHistory();
                this._refreshHistoryContent(modal);
            }
        });

        // Row action buttons
        modal.querySelector('.cc-history-list').addEventListener('click', async (e) => {
            const importId = e.target.closest('[data-import-id]')?.dataset.importId;
            if (!importId) return;

            if (e.target.classList.contains('cc-view-details-btn')) {
                await this._showImportDetails(importId, modal);
            } else if (e.target.classList.contains('cc-rollback-btn')) {
                await this._rollbackImport(importId, modal);
            } else if (e.target.classList.contains('cc-export-report-btn')) {
                await this._exportReport(importId);
            }
        });
    }

    /**
     * Refresh history content in modal
     * @private
     */
    async _refreshHistoryContent(modal) {
        modal.querySelector('#cc-history-stats').innerHTML = this._renderStatsSummary();
        modal.querySelector('#cc-history-list').innerHTML = this._renderImportList();
        modal.querySelector('#cc-history-pagination').innerHTML = this._renderPagination();
    }

    /**
     * Show import details
     * @private
     */
    async _showImportDetails(importId, parentModal) {
        try {
            const response = await fetch(`/api/card-checker/cards/import/history/${importId}`);
            if (!response.ok) throw new Error('Import not found');

            const data = await response.json();
            const imp = data.import;

            const modal = document.createElement('div');
            modal.className = 'modal-overlay cc-import-details-modal';
            modal.innerHTML = `
                <div class="modal-content">
                    <div class="modal-header">
                        <h4>Détails de l'import</h4>
                        <button class="btn-close" onclick="this.closest('.modal-overlay').remove()">&times;</button>
                    </div>
                    <div class="modal-body">
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">ID:</span>
                            <span class="cc-detail-value">${this._escapeHtml(imp.id)}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Fichier:</span>
                            <span class="cc-detail-value">${this._escapeHtml(imp.filename || '-')}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Date:</span>
                            <span class="cc-detail-value">${this._formatDateTime(imp.timestamp)}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Format:</span>
                            <span class="cc-detail-value">${this._escapeHtml(imp.format || '-')}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Statut:</span>
                            <span class="cc-detail-value">${this._renderStatusBadge(imp.status)}</span>
                        </div>
                        <hr>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Cartes importées:</span>
                            <span class="cc-detail-value">${imp.imported || 0}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Ignorées:</span>
                            <span class="cc-detail-value">${imp.skipped || 0}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Erreurs:</span>
                            <span class="cc-detail-value">${imp.errors_count || 0}</span>
                        </div>
                        <div class="cc-detail-row">
                            <span class="cc-detail-label">Durée:</span>
                            <span class="cc-detail-value">${imp.duration_ms ? ((imp.duration_ms / 1000).toFixed(2) + 's') : '-'}</span>
                        </div>
                        ${imp.warnings && imp.warnings.length > 0 ? `
                        <hr>
                        <div class="cc-detail-section">
                            <h5>Avertissements</h5>
                            <ul class="cc-warnings-list">
                                ${imp.warnings.map(w => `<li>${this._escapeHtml(w)}</li>`).join('')}
                            </ul>
                        </div>
                        ` : ''}
                        ${imp.errors && imp.errors.length > 0 ? `
                        <hr>
                        <div class="cc-detail-section">
                            <h5>Erreurs</h5>
                            <div class="cc-errors-list">
                                ${imp.errors.slice(0, 10).map(e => `
                                    <div class="cc-error-entry">
                                        <span class="cc-error-line">Ligne ${e.line || '?'}</span>
                                        <span class="cc-error-msg">${this._escapeHtml(e.message || e.error || '')}</span>
                                    </div>
                                `).join('')}
                                ${imp.errors.length > 10 ? `<p>... et ${imp.errors.length - 10} autres erreurs</p>` : ''}
                            </div>
                        </div>
                        ` : ''}
                    </div>
                    <div class="modal-footer">
                        <button class="btn btn-cc-primary" onclick="this.closest('.modal-overlay').remove()">Fermer</button>
                    </div>
                </div>
            `;
            document.body.appendChild(modal);

        } catch (error) {
            console.error('Error loading import details:', error);
            if (this.cardChecker) {
                this.cardChecker.showError('Impossible de charger les détails');
            }
        }
    }

    /**
     * Rollback an import
     * @private
     */
    async _rollbackImport(importId, modal) {
        if (!confirm('Êtes-vous sûr de vouloir annuler cet import ? Les cartes importées seront supprimées.')) {
            return;
        }

        try {
            const response = await fetch(`/api/card-checker/cards/import/history/${importId}/rollback`, {
                method: 'POST'
            });

            if (response.ok) {
                const data = await response.json();
                if (this.cardChecker) {
                    this.cardChecker.showSuccess(`${data.removed || 0} carte(s) supprimée(s)`);
                }
                await this.loadHistory();
                this._refreshHistoryContent(modal);
            } else {
                const data = await response.json();
                alert('Erreur: ' + (data.error || 'Impossible d\'annuler l\'import'));
            }
        } catch (error) {
            console.error('Error rolling back import:', error);
            alert('Erreur lors de l\'annulation de l\'import');
        }
    }

    /**
     * Export import report
     * @private
     */
    async _exportReport(importId) {
        try {
            const response = await fetch(`/api/card-checker/cards/import/report?import_id=${importId}&format=csv`);
            if (response.ok) {
                const blob = await response.blob();
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `import_report_${importId}.csv`;
                a.click();
                URL.revokeObjectURL(url);
                if (this.cardChecker) {
                    this.cardChecker.showSuccess('Rapport exporté');
                }
            }
        } catch (error) {
            console.error('Error exporting report:', error);
            if (this.cardChecker) {
                this.cardChecker.showError('Impossible d\'exporter le rapport');
            }
        }
    }

    /**
     * Render status badge
     * @private
     */
    _renderStatusBadge(status) {
        const badges = {
            completed: '<span class="cc-badge cc-badge-success">✓ Terminé</span>',
            failed: '<span class="cc-badge cc-badge-error">✗ Échoué</span>',
            partial: '<span class="cc-badge cc-badge-warning">⚠ Partiel</span>',
            pending: '<span class="cc-badge cc-badge-info">⏳ En cours</span>'
        };
        return badges[status] || `<span class="cc-badge">${status}</span>`;
    }

    /**
     * Format date/time
     * @private
     */
    _formatDateTime(timestamp) {
        if (!timestamp) return '-';
        const date = new Date(timestamp);
        return date.toLocaleString('fr-FR', {
            day: '2-digit',
            month: '2-digit',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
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
}

// Export for global use
if (typeof window !== 'undefined') {
    window.HistoryViewer = HistoryViewer;
}
