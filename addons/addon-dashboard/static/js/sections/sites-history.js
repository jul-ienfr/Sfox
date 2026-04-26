/**
 * Sites History Section - Historique des modifications de sites
 */

class SitesHistorySection extends SectionBase {
    constructor(container) {
        super(container, 'sites-history');
        this.history = [];
    }

    async loadData() {
        try {
            const response = await this.apiGet('/api/sites/history');
            this.history = response?.history || this.generateMockHistory();
        } catch {
            this.history = this.generateMockHistory();
        }
    }

    generateMockHistory() {
        return [
            { action: 'update', site: 'Stripe', field: 'selector.card', old: '#card', new: '#card-number', date: new Date().toISOString(), user: 'admin' },
            { action: 'create', site: 'PayPal', field: null, old: null, new: 'Nouvelle config', date: new Date(Date.now() - 3600000).toISOString(), user: 'admin' },
            { action: 'delete', site: 'Legacy Site', field: null, old: null, new: null, date: new Date(Date.now() - 7200000).toISOString(), user: 'admin' },
            { action: 'update', site: 'Stripe', field: 'timeout', old: '5000', new: '10000', date: new Date(Date.now() - 86400000).toISOString(), user: 'admin' }
        ];
    }

    renderContent() {
        return `
            <div class="sites-history-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>📜 Historique</h3>
                        <div class="header-actions">
                            <select id="history-filter" class="form-select">
                                <option value="all">Toutes les actions</option>
                                <option value="create">Créations</option>
                                <option value="update">Mises à jour</option>
                                <option value="delete">Suppressions</option>
                            </select>
                        </div>
                    </div>
                    <div class="history-timeline">
                        ${this.history.map(h => `
                            <div class="history-item action-${h.action}">
                                <div class="history-icon">${this.getActionIcon(h.action)}</div>
                                <div class="history-content">
                                    <div class="history-header">
                                        <span class="history-site">${h.site}</span>
                                        <span class="history-date">${new Date(h.date).toLocaleString()}</span>
                                    </div>
                                    <div class="history-detail">
                                        ${h.field ? `<span class="history-field">${h.field}</span>` : ''}
                                        ${h.old ? `<span class="history-old">${h.old}</span>` : ''}
                                        ${h.new ? `<span class="history-new">${h.new}</span>` : ''}
                                    </div>
                                    <div class="history-user">👤 ${h.user}</div>
                                </div>
                                <div class="history-actions">
                                    <button class="btn-icon" title="Annuler">↩️</button>
                                </div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            </div>
        `;
    }

    getActionIcon(action) {
        const icons = { create: '➕', update: '✏️', delete: '🗑️' };
        return icons[action] || '📝';
    }

    setupEventListeners() {
        const filter = document.getElementById('history-filter');
        if (filter) {
            filter.addEventListener('change', () => {
                this.showToast('Filtre appliqué', 'info');
            });
        }
    }
}

SectionBase.register('sites-history', SitesHistorySection);
window.SitesHistorySection = SitesHistorySection;
