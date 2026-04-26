/**
 * Arbitrage Configuration Section - Dashboard Integration
 * Configuration et gestion du bot arbitrage
 * @extends SectionBase
 */

class ArbitrageSection extends SectionBase {
    constructor(container) {
        super(container, 'arbitrage', {
            autoRefresh: true,
            refreshInterval: 30000
        });
        this.config = {};
        this.opportunities = [];
    }

    async init() {
        await super.init();
    }
    
    async loadData() {
        await Promise.all([
            this.loadConfig(),
            this.loadOpportunities()
        ]);
    }

    renderContent() {
        return `
            <div class="arbitrage-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>💰 Configuration Arbitrage</h3>
                        <button class="btn-primary" id="arbitrage-toggle">
                            <i class="icon-power"></i> <span id="arbitrage-status">Désactivé</span>
                        </button>
                    </div>

                    <!-- Stats -->
                    <div class="arb-stats">
                        <div class="stat-card">
                            <div class="stat-label">Opportunités Trouvées</div>
                            <div class="stat-value" id="opp-count">0</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Profit Potentiel</div>
                            <div class="stat-value" id="profit-potential">0€</div>
                        </div>
                        <div class="stat-card">
                            <div class="stat-label">Achat en Cours</div>
                            <div class="stat-value" id="processing-count">0</div>
                        </div>
                    </div>

                    <!-- Configuration -->
                    <form id="arbitrage-form" class="form-grid">
                        <div class="form-group">
                            <label>Profit Minimum (%)</label>
                            <input type="number" name="min_profit_percent" value="10" min="1" max="100">
                        </div>

                        <div class="form-group">
                            <label>Profit Minimum (€)</label>
                            <input type="number" name="min_profit_amount" value="5" min="1">
                        </div>

                        <div class="form-group">
                            <label>Intervalle Scan (secondes)</label>
                            <input type="number" name="scan_interval" value="60" min="10">
                        </div>

                        <div class="form-group">
                            <label>Nombre max de threads</label>
                            <input type="number" name="max_threads" value="5" min="1" max="20">
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="auto_buy" checked>
                                Achat Automatique
                            </label>
                        </div>

                        <button type="submit" class="btn-primary">💾 Sauvegarder</button>
                    </form>

                    <!-- Opportunities -->
                    <div class="arbitrage-opportunities">
                        <div class="subsection-header">
                            <h4>🎯 Opportunités Récentes</h4>
                            <button class="btn-secondary" id="refresh-opp">🔄 Rafraîchir</button>
                        </div>
                        <div id="opportunities-list" class="opportunities-list">
                            <div class="loading">Chargement des opportunités...</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/arbitrage/config');
            this.config = data.config || {};
            this.populateForm();
        } catch (error) {
            console.error('[Arbitrage] Erreur chargement config:', error);
        }
    }

    populateForm() {
        const form = this.$('#arbitrage-form');
        if (!form) return;
        
        Object.keys(this.config).forEach(key => {
            const field = form.elements[key];
            if (field) {
                if (field.type === 'checkbox') {
                    field.checked = this.config[key];
                } else {
                    field.value = this.config[key];
                }
            }
        });
    }

    async loadOpportunities() {
        try {
            const data = await this.apiGet('/api/arbitrage/opportunities');
            this.opportunities = data.opportunities || [];
            this.renderOpportunities();
            this.updateStats();
        } catch (error) {
            console.error('[Arbitrage] Erreur chargement opportunités:', error);
        }
    }

    renderOpportunities() {
        const list = this.$('#opportunities-list');
        if (!list) return;
        
        if (this.opportunities.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune opportunité pour le moment</div>';
            return;
        }

        list.innerHTML = this.opportunities.map(opp => `
            <div class="opportunity-card ${opp.status}" data-id="${opp.id}">
                <div class="opp-header">
                    <div class="opp-title">${this.escapeHtml(opp.product_name)}</div>
                    <div class="opp-profit ${opp.profit_percent > 0 ? 'positive' : 'negative'}">
                        ${opp.profit_percent > 0 ? '+' : ''}${opp.profit_percent}% (${opp.profit_amount}€)
                    </div>
                </div>
                <div class="opp-details">
                    <div class="opp-prices">
                        <span>Achat: ${opp.buy_price}€</span>
                        <span>Vente: ${opp.sell_price}€</span>
                    </div>
                    <div class="opp-sources">
                        <span>Source: ${this.escapeHtml(opp.source_site)}</span>
                        <span>Destination: ${this.escapeHtml(opp.dest_site)}</span>
                    </div>
                    <div class="opp-timing">
                        Détecté: ${this.formatDate(opp.detected_at)}
                    </div>
                </div>
                <div class="opp-actions">
                    <button class="btn-success" data-action="buy">
                        💳 Acheter Maintenant
                    </button>
                    <button class="btn-secondary" data-action="details">
                        📊 Détails
                    </button>
                </div>
            </div>
        `).join('');
    }

    updateStats() {
        const oppCount = this.opportunities.length;
        const profitTotal = this.opportunities.reduce((sum, o) => sum + (o.profit_amount || 0), 0);
        const processing = this.opportunities.filter(o => o.status === 'processing').length;

        const oppCountEl = this.$('#opp-count');
        const profitEl = this.$('#profit-potential');
        const processingEl = this.$('#processing-count');
        
        if (oppCountEl) oppCountEl.textContent = oppCount;
        if (profitEl) profitEl.textContent = profitTotal.toFixed(2) + '€';
        if (processingEl) processingEl.textContent = processing;
    }

    setupEventListeners() {
        // Toggle arbitrage
        this.delegate('click', '#arbitrage-toggle', () => {
            this.toggleArbitrage();
        });

        // Save config
        this.delegate('submit', '#arbitrage-form', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Refresh opportunities
        this.delegate('click', '#refresh-opp', () => {
            this.loadOpportunities();
        });

        // Opportunity actions
        this.delegate('click', '[data-action]', (e, target) => {
            const card = target.closest('.opportunity-card');
            const oppId = card?.dataset.id;
            
            if (target.dataset.action === 'buy') {
                this.buyOpportunity(oppId);
            } else if (target.dataset.action === 'details') {
                this.showDetails(oppId);
            }
        });
    }

    async toggleArbitrage() {
        console.log('Toggle arbitrage');
    }

    async saveConfig() {
        const form = this.$('#arbitrage-form');
        if (!form) return;
        
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);
        
        // Handle checkbox
        config.auto_buy = form.elements['auto_buy']?.checked || false;
        
        try {
            await this.apiPost('/api/arbitrage/config', config);
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('[Arbitrage] Erreur sauvegarde:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    async buyOpportunity(id) {
        if (!confirm('Lancer l\'achat pour cette opportunité ?')) return;
        
        try {
            await this.apiPost(`/api/arbitrage/opportunities/${id}/buy`);
            this.showSuccess('Achat lancé');
            await this.loadOpportunities();
        } catch (error) {
            console.error('[Arbitrage] Erreur achat:', error);
            this.showToastError('Erreur achat');
        }
    }

    showDetails(id) {
        console.log('Détails opportunité:', id);
    }
}

// Export pour utilisation globale
window.ArbitrageSection = ArbitrageSection;
