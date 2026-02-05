/**
 * Sniper Configuration Section - Dashboard Integration
 * Configuration et gestion du bot sniper
 */

export class SniperSection {
    constructor(container) {
        this.container = container;
        this.config = {};
        this.products = [];
    }

    async init() {
        await this.render();
        await this.loadConfig();
        this.setupEventListeners();
    }

    async render() {
        this.container.innerHTML = `
            <div class="sniper-section">
                <div class="section-card">
                    <div class="section-header">
                        <h3>🎯 Configuration Sniper Bot</h3>
                        <button class="btn-primary" id="sniper-toggle">
                            <i class="icon-power"></i> <span id="sniper-status">Désactivé</span>
                        </button>
                    </div>

                    <!-- Configuration Form -->
                    <form id="sniper-form" class="form-grid">
                        <div class="form-group">
                            <label>Mode de Monitoring</label>
                            <select name="monitoring_mode" required>
                                <option value="continuous">Continu</option>
                                <option value="interval">Par intervalle</option>
                                <option value="webhook">Webhook</option>
                            </select>
                        </div>

                        <div class="form-group">
                            <label>Intervalle (secondes)</label>
                            <input type="number" name="check_interval" value="5" min="1" max="300">
                        </div>

                        <div class="form-group">
                            <label>Délai Maximum Checkout (ms)</label>
                            <input type="number" name="max_checkout_time" value="10000" min="1000">
                        </div>

                        <div class="form-group">
                            <label>Nombre de Tentatives</label>
                            <input type="number" name="max_retries" value="3" min="1">
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="enable_notifications" checked>
                                Notifications en temps réel
                            </label>
                        </div>

                        <div class="form-group full">
                            <label>
                                <input type="checkbox" name="enable_logs" checked>
                                Logs détaillés
                            </label>
                        </div>

                        <button type="submit" class="btn-primary">💾 Sauvegarder Configuration</button>
                    </form>

                    <!-- Products Monitoring -->
                    <div class="sniper-products">
                        <div class="subsection-header">
                            <h4>📦 Produits en Surveillance</h4>
                            <button class="btn-secondary" id="add-product">
                                <i class="icon-plus"></i> Ajouter Produit
                            </button>
                        </div>
                        <div id="products-list" class="products-list">
                            <div class="loading">Chargement des produits...</div>
                        </div>
                    </div>

                    <!-- Recent Snipes -->
                    <div class="sniper-history">
                        <div class="subsection-header">
                            <h4>⚡ Achats Récents</h4>
                        </div>
                        <div id="snipes-history" class="snipes-history">
                            <div class="loading">Chargement de l'historique...</div>
                        </div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadConfig() {
        try {
            const response = await fetch('/api/sniper/config');
            const data = await response.json();
            this.config = data.config || {};
            this.populateForm();
            await this.loadProducts();
            await this.loadHistory();
        } catch (error) {
            console.error('Erreur chargement config sniper:', error);
        }
    }

    populateForm() {
        const form = document.getElementById('sniper-form');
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

    async loadProducts() {
        try {
            const response = await fetch('/api/sniper/products');
            const data = await response.json();
            this.products = data.products || [];
            this.renderProducts();
        } catch (error) {
            console.error('Erreur chargement produits:', error);
        }
    }

    renderProducts() {
        const list = document.getElementById('products-list');
        if (this.products.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun produit en surveillance</div>';
            return;
        }

        list.innerHTML = this.products.map(product => `
            <div class="product-item">
                <div class="product-info">
                    <div class="product-name">${product.name}</div>
                    <div class="product-url">${product.url}</div>
                    <div class="product-price">Prix Cible: ${product.target_price} ${product.currency}</div>
                </div>
                <div class="product-status">
                    <span class="status-badge ${product.status}">${product.status}</span>
                </div>
                <div class="product-actions">
                    <button class="btn-icon" data-action="edit">✏️</button>
                    <button class="btn-icon" data-action="delete">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    async loadHistory() {
        try {
            const response = await fetch('/api/sniper/history');
            const data = await response.json();
            this.renderHistory(data.history || []);
        } catch (error) {
            console.error('Erreur chargement historique:', error);
        }
    }

    renderHistory(history) {
        const container = document.getElementById('snipes-history');
        if (history.length === 0) {
            container.innerHTML = '<div class="empty-state">Aucun achat encore</div>';
            return;
        }

        container.innerHTML = history.slice(0, 10).map(item => `
            <div class="history-item">
                <div class="item-time">${new Date(item.timestamp).toLocaleString('fr-FR')}</div>
                <div class="item-details">
                    <div>${item.product_name}</div>
                    <div class="item-result ${item.success ? 'success' : 'error'}">
                        ${item.success ? '✅ Succès' : '❌ Échec'}
                    </div>
                </div>
            </div>
        `).join('');
    }

    setupEventListeners() {
        // Toggle sniper
        document.getElementById('sniper-toggle')?.addEventListener('click', () => {
            this.toggleSniper();
        });

        // Save configuration
        document.getElementById('sniper-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Add product
        document.getElementById('add-product')?.addEventListener('click', () => {
            this.showProductModal();
        });

        // Product actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (action) {
                const item = action.closest('.product-item');
                const productId = item?.dataset.id;
                
                if (action.dataset.action === 'edit') {
                    this.editProduct(productId);
                } else if (action.dataset.action === 'delete') {
                    this.deleteProduct(productId);
                }
            }
        });
    }

    async toggleSniper() {
        // À implémenter: toggle sniper
        console.log('Toggle sniper');
    }

    async saveConfig() {
        const form = document.getElementById('sniper-form');
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);
        
        try {
            const response = await fetch('/api/sniper/config', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(config)
            });
            
            if (response.ok) {
                this.showToast('Configuration sauvegardée', 'success');
            }
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToast('Erreur sauvegarde', 'error');
        }
    }

    showProductModal() {
        console.log('Modal ajout produit à implémenter');
    }

    editProduct(id) {
        console.log('Édition produit:', id);
    }

    async deleteProduct(id) {
        if (!confirm('Supprimer ce produit ?')) return;
        
        try {
            await fetch(`/api/sniper/products/${id}`, { method: 'DELETE' });
            await this.loadProducts();
        } catch (error) {
            console.error('Erreur suppression produit:', error);
        }
    }

    showToast(message, type = 'info') {
        console.log(`[${type}] ${message}`);
    }

    destroy() {
        // Cleanup
    }
}

window.SniperSection = SniperSection;
