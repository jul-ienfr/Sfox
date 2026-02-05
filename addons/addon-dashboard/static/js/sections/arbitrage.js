/**
 * Arbitrage Configuration Section - Dashboard Integration
 * Configuration et gestion du bot arbitrage
 */

export class ArbitrageSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.opportunities = [];
    }

    async init() {
        await this.render();
        await this.loadConfig();
        await this.loadOpportunities();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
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
            const response = await fetch('/api/arbitrage/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
        } catch (error) {
            console.error('Erreur chargement config arbitrage:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('arbitrage-form');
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
            const response = await fetch('/api/arbitrage/opportunities');
            const data = await response.json();
            this.opportunities = data.opportunities || [];
            this.renderOpportunities();
            this.updateStats();
        } catch (error) {
            console.error('Erreur chargement opportunités:', error);
        }
    }

    renderOpportunities() {
        const list = document.getElementById('opportunities-list');
        
        if (this.opportunities.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune opportunité pour le moment</div>';
            return;
        }

        list.innerHTML = this.opportunities.map(opp => `
            <div class="opportunity-card ${opp.status}">
                <div class="opp-header">
                    <div class="opp-title">${opp.product_name}</div>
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
                        <span>Source: ${opp.source_site}</span>
                        <span>Destination: ${opp.dest_site}</span>
                    </div>
                    <div class="opp-timing">
                        Détecté: ${new Date(opp.detected_at).toLocaleTimeString('fr-FR')}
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

        document.getElementById('opp-count').textContent = oppCount;
        document.getElementById('profit-potential').textContent = profitTotal.toFixed(2) + '€';
        document.getElementById('processing-count').textContent = processing;
    }

    setupEventListeners() {
        // Toggle arbitrage
        document.getElementById('arbitrage-toggle')?.addEventListener('click', () => {
            this.toggleArbitrage();
        });

        // Save config
        document.getElementById('arbitrage-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Refresh opportunities
        document.getElementById('refresh-opp')?.addEventListener('click', () => {
            this.loadOpportunities();
        });

        // Opportunity actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (action) {
                const card = action.closest('.opportunity-card');
                const oppId = card?.dataset.id;
                
                if (action.dataset.action === 'buy') {
                    this.buyOpportunity(oppId);
                } else if (action.dataset.action === 'details') {
                    this.showDetails(oppId);
                }
            }
        });
    }

    async toggleArbitrage() {
        console.log('Toggle arbitrage');
    }

    async saveConfig() {
        const form = document.getElementById('arbitrage-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);
        
        try {
            const response = await fetch('/api/arbitrage/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });
            
            if (response.ok) {
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    async buyOpportunity(id) {
        if (!confirm('Lancer l\'achat pour cette opportunité ?')) return;
        
        try {
            const response = await fetch(`/api/arbitrage/opportunities/${id}/buy`, { method: 'POST' });
            if (response.ok) {
                this.showToast('Achat lancé', 'success');
                await this.loadOpportunities();
            }
        } catch (error) {
            console.error('Erreur achat:', error);
            this.showToast('Erreur achat', 'error');
        }
    }

    showDetails(id) {
        console.log('Détails opportunité:', id);
    }

    startAutoRefresh() {
        this.refreshInterval = setInterval(() => {
            this.loadOpportunities();
        }, 30000); // Refresh toutes les 30s
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

window.ArbitrageSection = ArbitrageSection;
