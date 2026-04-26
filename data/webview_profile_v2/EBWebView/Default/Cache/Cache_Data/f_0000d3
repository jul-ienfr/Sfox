/**
 * Section Cost Tracking
 * Suivi des coûts par session, par site, et calcul ROI
 * @extends SectionBase
 */

class CostTrackingSection extends SectionBase {
    constructor(container) {
        super(container, 'cost-tracking', {
            autoRefresh: true,
            refreshInterval: 60000
        });
        this.stats = {};
        this.costs = [];
        this.budgets = {};
        this.filters = {
            period: '30d',
            category: 'all'
        };
        this.chart = null;
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadStats(),
            this.loadCosts(),
            this.loadBudgets()
        ]);
    }

    renderContent() {
        return `
            <div class="cost-tracking-section">
                
                <!-- Header Stats -->
                <div class="cost-stats-header">
                    <div class="stat-card">
                        <div class="stat-label">Dépenses Totales</div>
                        <div class="stat-value" id="cost-total">0.00€</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Ce Mois</div>
                        <div class="stat-value" id="cost-month">0.00€</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">Aujourd'hui</div>
                        <div class="stat-value" id="cost-today">0.00€</div>
                    </div>
                    <div class="stat-card">
                        <div class="stat-label">ROI Moyen</div>
                        <div class="stat-value" id="cost-roi">0%</div>
                    </div>
                </div>

                <!-- Main Grid -->
                <div class="cost-grid">
                    
                    <!-- Chart Section -->
                    <div class="card cost-chart-card">
                        <div class="card-header">
                            <div class="card-title">📊 Évolution des Coûts</div>
                            <div class="card-actions">
                                <select id="cost-period-filter" class="form-control">
                                    <option value="7d">7 jours</option>
                                    <option value="30d" selected>30 jours</option>
                                    <option value="90d">90 jours</option>
                                    <option value="1y">1 an</option>
                                </select>
                            </div>
                        </div>
                        <div class="card-body">
                            <canvas id="cost-chart" height="200"></canvas>
                        </div>
                    </div>

                    <!-- Budget Status -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">💰 Budgets</div>
                            <button class="btn btn-sm btn-primary" id="btn-set-budget">+ Budget</button>
                        </div>
                        <div class="card-body">
                            <div id="budgets-list">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Category Breakdown -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">📈 Par Catégorie</div>
                        </div>
                        <div class="card-body">
                            <div id="category-breakdown">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>

                    <!-- Site Costs -->
                    <div class="card">
                        <div class="card-header">
                            <div class="card-title">🌐 Coûts par Site</div>
                        </div>
                        <div class="card-body">
                            <div id="site-costs" style="max-height: 250px; overflow-y: auto;">
                                <p class="text-secondary text-center">Chargement...</p>
                            </div>
                        </div>
                    </div>
                </div>

                <!-- Transactions List -->
                <div class="card" style="margin-top: 1rem;">
                    <div class="card-header">
                        <div class="card-title">📝 Transactions Récentes</div>
                        <div class="card-actions">
                            <select id="cost-category-filter" class="form-control">
                                <option value="all">Toutes catégories</option>
                                <option value="captcha">Captcha</option>
                                <option value="proxy">Proxy</option>
                                <option value="sms">SMS</option>
                                <option value="email">Email</option>
                                <option value="card">Card Check</option>
                                <option value="other">Autre</option>
                            </select>
                            <button class="btn btn-sm btn-primary" id="btn-add-cost">+ Ajouter</button>
                            <button class="btn btn-sm btn-secondary" id="btn-refresh-costs">🔄</button>
                        </div>
                    </div>
                    <div class="card-body">
                        <div id="transactions-list">
                            <p class="text-secondary text-center">Chargement...</p>
                        </div>
                    </div>
                </div>

                <!-- Add Cost Modal -->
                <div id="add-cost-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 400px;">
                        <div class="modal-header">
                            <h3>➕ Ajouter un coût</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Montant (€) *</label>
                                <input type="number" id="new-cost-amount" class="form-control" step="0.01" placeholder="0.00">
                            </div>
                            <div class="form-group">
                                <label>Catégorie *</label>
                                <select id="new-cost-category" class="form-control">
                                    <option value="captcha">Captcha</option>
                                    <option value="proxy">Proxy</option>
                                    <option value="sms">SMS</option>
                                    <option value="email">Email</option>
                                    <option value="card">Card Check</option>
                                    <option value="other">Autre</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Site (optionnel)</label>
                                <input type="text" id="new-cost-site" class="form-control" placeholder="ex: amazon.fr">
                            </div>
                            <div class="form-group">
                                <label>Description</label>
                                <input type="text" id="new-cost-description" class="form-control" placeholder="Description...">
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="confirm-add-cost">Ajouter</button>
                        </div>
                    </div>
                </div>

                <!-- Set Budget Modal -->
                <div id="set-budget-modal" class="modal hidden">
                    <div class="modal-backdrop"></div>
                    <div class="modal-content" style="max-width: 400px;">
                        <div class="modal-header">
                            <h3>💰 Définir un budget</h3>
                            <button class="modal-close">×</button>
                        </div>
                        <div class="modal-body">
                            <div class="form-group">
                                <label>Catégorie</label>
                                <select id="budget-category" class="form-control">
                                    <option value="total">Total</option>
                                    <option value="captcha">Captcha</option>
                                    <option value="proxy">Proxy</option>
                                    <option value="sms">SMS</option>
                                    <option value="email">Email</option>
                                    <option value="card">Card Check</option>
                                </select>
                            </div>
                            <div class="form-group">
                                <label>Budget mensuel (€)</label>
                                <input type="number" id="budget-amount" class="form-control" step="0.01" placeholder="100.00">
                            </div>
                            <div class="form-group">
                                <label>Alerte à (%)</label>
                                <input type="number" id="budget-alert-threshold" class="form-control" value="80" min="50" max="100">
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button class="btn btn-secondary modal-close">Annuler</button>
                            <button class="btn btn-primary" id="confirm-set-budget">Définir</button>
                        </div>
                    </div>
                </div>
            </div>

            <style>
                .cost-tracking-section { display: flex; flex-direction: column; gap: 1rem; }
                .cost-stats-header { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 1rem; }
                .cost-stats-header .stat-card { padding: 1rem; background: var(--bg-secondary); border-radius: 8px; text-align: center; }
                .cost-stats-header .stat-value { font-size: 1.5rem; font-weight: bold; color: var(--primary); }
                .cost-stats-header .stat-label { font-size: 0.85rem; color: var(--text-secondary); }
                .cost-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
                .cost-chart-card { grid-column: 1 / -1; }
                .budget-item { display: flex; justify-content: space-between; align-items: center; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                .budget-progress { width: 100%; height: 8px; background: var(--bg-tertiary); border-radius: 4px; margin-top: 0.5rem; overflow: hidden; }
                .budget-progress-bar { height: 100%; border-radius: 4px; transition: width 0.3s; }
                .category-item { display: flex; justify-content: space-between; align-items: center; padding: 0.5rem; border-bottom: 1px solid var(--border); }
                .site-cost-item { display: flex; justify-content: space-between; padding: 0.5rem; border-bottom: 1px solid var(--border); }
                .transaction-item { display: flex; align-items: center; gap: 1rem; padding: 0.75rem; background: var(--bg-secondary); border-radius: 8px; margin-bottom: 0.5rem; }
                @media (max-width: 768px) {
                    .cost-grid { grid-template-columns: 1fr; }
                    .cost-chart-card { grid-column: 1; }
                }
            </style>
        `;
    }

    // ========== API CALLS ==========

    async loadStats() {
        try {
            const data = await this.apiGet('/api/costs/stats');
            this.stats = data || {};
            this.renderStats();
        } catch (error) {
            console.error('[CostTracking] Erreur chargement stats:', error);
        }
    }

    async loadCosts() {
        try {
            const params = new URLSearchParams({
                period: this.filters.period,
                category: this.filters.category
            });
            const data = await this.apiGet(`/api/costs?${params}`);
            this.costs = Array.isArray(data.costs) ? data.costs : [];
            this.renderTransactions();
            this.renderCategoryBreakdown(data.by_category || {});
            this.renderSiteCosts(data.by_site || {});
            this.renderChart(data.daily || []);
        } catch (error) {
            console.error('[CostTracking] Erreur chargement coûts:', error);
        }
    }

    async loadBudgets() {
        try {
            const data = await this.apiGet('/api/costs/budgets');
            this.budgets = data || {};
            this.renderBudgets();
        } catch (error) {
            console.error('[CostTracking] Erreur chargement budgets:', error);
        }
    }

    async addCost(costData) {
        try {
            await this.apiPost('/api/costs', costData);
            this.showSuccess('Coût ajouté');
            await this.loadData();
        } catch (error) {
            console.error('[CostTracking] Erreur ajout coût:', error);
            this.showToastError('Erreur lors de l\'ajout');
        }
    }

    async setBudget(budgetData) {
        try {
            await this.apiPost('/api/costs/budgets', budgetData);
            this.showSuccess('Budget défini');
            await this.loadBudgets();
        } catch (error) {
            console.error('[CostTracking] Erreur définition budget:', error);
            this.showToastError('Erreur lors de la définition du budget');
        }
    }

    async deleteCost(costId) {
        try {
            await this.apiDelete(`/api/costs/${costId}`);
            this.showSuccess('Coût supprimé');
            await this.loadData();
        } catch (error) {
            this.showToastError('Erreur lors de la suppression');
        }
    }

    // ========== RENDERING ==========

    renderStats() {
        const totalEl = this.$('#cost-total');
        const monthEl = this.$('#cost-month');
        const todayEl = this.$('#cost-today');
        const roiEl = this.$('#cost-roi');
        
        if (totalEl) totalEl.textContent = `${(this.stats.total || 0).toFixed(2)}€`;
        if (monthEl) monthEl.textContent = `${(this.stats.this_month || 0).toFixed(2)}€`;
        if (todayEl) todayEl.textContent = `${(this.stats.today || 0).toFixed(2)}€`;
        if (roiEl) {
            const roi = this.stats.roi || 0;
            roiEl.textContent = `${roi >= 0 ? '+' : ''}${roi.toFixed(1)}%`;
            roiEl.style.color = roi >= 0 ? 'var(--success)' : 'var(--danger)';
        }
    }

    renderBudgets() {
        const container = this.$('#budgets-list');
        if (!container) return;
        
        const budgetEntries = Object.entries(this.budgets);
        
        if (budgetEntries.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucun budget défini</p>';
            return;
        }
        
        container.innerHTML = budgetEntries.map(([category, budget]) => {
            const spent = budget.spent || 0;
            const limit = budget.limit || 100;
            const percent = Math.min((spent / limit) * 100, 100);
            const isOver = spent > limit;
            const isWarning = percent >= (budget.alert_threshold || 80);
            
            const barColor = isOver ? 'var(--danger)' : (isWarning ? 'var(--warning)' : 'var(--success)');
            
            return `
                <div class="budget-item">
                    <div style="flex: 1;">
                        <div style="display: flex; justify-content: space-between;">
                            <span style="font-weight: 500;">${this.getCategoryLabel(category)}</span>
                            <span>${spent.toFixed(2)}€ / ${limit.toFixed(2)}€</span>
                        </div>
                        <div class="budget-progress">
                            <div class="budget-progress-bar" style="width: ${percent}%; background: ${barColor};"></div>
                        </div>
                    </div>
                    <button class="btn btn-sm btn-icon" data-action="delete-budget" data-category="${category}">🗑️</button>
                </div>
            `;
        }).join('');
    }

    renderCategoryBreakdown(byCategory) {
        const container = this.$('#category-breakdown');
        if (!container) return;
        
        const entries = Object.entries(byCategory).sort((a, b) => b[1] - a[1]);
        
        if (entries.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucune donnée</p>';
            return;
        }
        
        const total = entries.reduce((sum, [, value]) => sum + value, 0);
        
        container.innerHTML = entries.map(([category, amount]) => {
            const percent = total > 0 ? ((amount / total) * 100).toFixed(1) : 0;
            return `
                <div class="category-item">
                    <span>${this.getCategoryIcon(category)} ${this.getCategoryLabel(category)}</span>
                    <span>${amount.toFixed(2)}€ (${percent}%)</span>
                </div>
            `;
        }).join('');
    }

    renderSiteCosts(bySite) {
        const container = this.$('#site-costs');
        if (!container) return;
        
        const entries = Object.entries(bySite).sort((a, b) => b[1] - a[1]);
        
        if (entries.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucune donnée</p>';
            return;
        }
        
        container.innerHTML = entries.map(([site, amount]) => `
            <div class="site-cost-item">
                <span>${this.escapeHtml(site)}</span>
                <span>${amount.toFixed(2)}€</span>
            </div>
        `).join('');
    }

    renderTransactions() {
        const container = this.$('#transactions-list');
        if (!container) return;
        
        if (this.costs.length === 0) {
            container.innerHTML = '<p class="text-secondary text-center">Aucune transaction</p>';
            return;
        }
        
        container.innerHTML = this.costs.slice(0, 50).map(cost => `
            <div class="transaction-item">
                <div class="transaction-icon">${this.getCategoryIcon(cost.category)}</div>
                <div style="flex: 1;">
                    <div style="font-weight: 500;">${this.escapeHtml(cost.description || cost.category)}</div>
                    <div style="font-size: 0.85rem; color: var(--text-secondary);">
                        ${cost.site ? this.escapeHtml(cost.site) + ' • ' : ''}${this.timeAgo(cost.created_at)}
                    </div>
                </div>
                <div style="font-weight: bold; color: var(--danger);">-${cost.amount.toFixed(2)}€</div>
                <button class="btn btn-sm btn-icon" data-action="delete" data-id="${cost.id}">🗑️</button>
            </div>
        `).join('');
    }

    renderChart(dailyData) {
        const canvas = this.$('#cost-chart');
        if (!canvas || typeof Chart === 'undefined') return;
        
        if (this.chart) {
            this.chart.destroy();
        }
        
        const labels = dailyData.map(d => this.formatDate(d.date, { format: 'short' }));
        const values = dailyData.map(d => d.total || 0);
        
        this.chart = new Chart(canvas.getContext('2d'), {
            type: 'line',
            data: {
                labels,
                datasets: [{
                    label: 'Coûts journaliers (€)',
                    data: values,
                    borderColor: 'rgb(239, 68, 68)',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    fill: true,
                    tension: 0.3
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    y: {
                        beginAtZero: true,
                        ticks: {
                            callback: value => `${value}€`
                        }
                    }
                }
            }
        });
    }

    // ========== HELPERS ==========

    getCategoryIcon(category) {
        const icons = {
            'captcha': '🤖',
            'proxy': '🌐',
            'sms': '📱',
            'email': '📧',
            'card': '💳',
            'other': '📦',
            'total': '💰'
        };
        return icons[category] || '📦';
    }

    getCategoryLabel(category) {
        const labels = {
            'captcha': 'Captcha',
            'proxy': 'Proxy',
            'sms': 'SMS',
            'email': 'Email',
            'card': 'Card Check',
            'other': 'Autre',
            'total': 'Total'
        };
        return labels[category] || category;
    }

    // ========== EVENT LISTENERS ==========

    setupEventListeners() {
        this.delegate('click', '#btn-refresh-costs', () => this.loadData());
        this.delegate('click', '#btn-add-cost', () => this.openAddCost());
        this.delegate('click', '#btn-set-budget', () => this.openSetBudget());
        
        this.delegate('click', '.modal-close, .modal-backdrop', () => {
            this.$('#add-cost-modal')?.classList.add('hidden');
            this.$('#set-budget-modal')?.classList.add('hidden');
        });
        
        this.delegate('click', '#confirm-add-cost', () => this.confirmAddCost());
        this.delegate('click', '#confirm-set-budget', () => this.confirmSetBudget());
        
        this.delegate('change', '#cost-period-filter', () => this.onPeriodChange());
        this.delegate('change', '#cost-category-filter', () => this.onCategoryChange());
        
        this.delegate('click', '[data-action="delete"]', (e, target) => {
            const id = target.dataset.id;
            if (confirm('Supprimer ce coût ?')) {
                this.deleteCost(id);
            }
        });
        
        this.delegate('click', '[data-action="delete-budget"]', (e, target) => {
            const category = target.dataset.category;
            if (confirm('Supprimer ce budget ?')) {
                this.deleteBudget(category);
            }
        });
    }

    openAddCost() {
        this.$('#add-cost-modal')?.classList.remove('hidden');
    }

    openSetBudget() {
        this.$('#set-budget-modal')?.classList.remove('hidden');
    }

    async confirmAddCost() {
        const amount = parseFloat(this.$('#new-cost-amount')?.value);
        const category = this.$('#new-cost-category')?.value;
        
        if (!amount || amount <= 0) {
            this.showWarning('Montant invalide');
            return;
        }
        
        const costData = {
            amount,
            category,
            site: this.$('#new-cost-site')?.value || null,
            description: this.$('#new-cost-description')?.value || null
        };
        
        await this.addCost(costData);
        this.$('#add-cost-modal')?.classList.add('hidden');
        
        // Reset form
        this.$('#new-cost-amount').value = '';
        this.$('#new-cost-site').value = '';
        this.$('#new-cost-description').value = '';
    }

    async confirmSetBudget() {
        const category = this.$('#budget-category')?.value;
        const amount = parseFloat(this.$('#budget-amount')?.value);
        const alertThreshold = parseInt(this.$('#budget-alert-threshold')?.value) || 80;
        
        if (!amount || amount <= 0) {
            this.showWarning('Montant invalide');
            return;
        }
        
        await this.setBudget({
            category,
            limit: amount,
            alert_threshold: alertThreshold
        });
        
        this.$('#set-budget-modal')?.classList.add('hidden');
        this.$('#budget-amount').value = '';
    }

    async deleteBudget(category) {
        try {
            await this.apiDelete(`/api/costs/budgets/${category}`);
            this.showSuccess('Budget supprimé');
            await this.loadBudgets();
        } catch (error) {
            this.showToastError('Erreur lors de la suppression');
        }
    }

    onPeriodChange() {
        this.filters.period = this.$('#cost-period-filter')?.value || '30d';
        this.loadCosts();
    }

    onCategoryChange() {
        this.filters.category = this.$('#cost-category-filter')?.value || 'all';
        this.loadCosts();
    }

    onDestroy() {
        if (this.chart) {
            this.chart.destroy();
            this.chart = null;
        }
    }
}

// Export
window.CostTrackingSection = CostTrackingSection;
window.costTrackingSection = null;
