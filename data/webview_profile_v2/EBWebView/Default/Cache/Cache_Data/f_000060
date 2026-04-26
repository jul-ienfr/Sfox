/**
 * Sniper Configuration Section - Dashboard Integration
 * Configuration et gestion du bot sniper
 * 
 * Extends SectionBase for common functionality
 */

class SniperSection extends SectionBase {
    constructor(container) {
        super(container, 'sniper', {
            autoRefresh: false
        });
        this.config = {};
        this.products = [];
        this.isEnabled = false;
        
        // Expose to window for modal callbacks
        window.sniperSection = this;
    }

    async loadData() {
        await this.loadConfig();
    }

    renderContent() {
        return `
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

    setupEventListeners() {
        // Toggle sniper
        this.$('#sniper-toggle')?.addEventListener('click', () => {
            this.toggleSniper();
        });

        // Save configuration
        this.$('#sniper-form')?.addEventListener('submit', (e) => {
            e.preventDefault();
            this.saveConfig();
        });

        // Add product
        this.$('#add-product')?.addEventListener('click', () => {
            this.showProductModal();
        });

        // Product actions (delegation)
        this.delegate('click', '[data-action]', (e, target) => {
            const action = target.dataset.action;
            const item = target.closest('.product-item');
            const productId = item?.dataset.id;
            
            if (action === 'edit') {
                this.editProduct(productId);
            } else if (action === 'delete') {
                this.deleteProduct(productId);
            }
        });
    }

    async loadConfig() {
        try {
            const data = await this.apiGet('/api/sniper/config');
            this.config = data.config || {};
            this.isEnabled = data.enabled || this.config.enabled || false;
            this.populateForm();
            this.updateStatusButton();
            await this.loadProducts();
            await this.loadHistory();
        } catch (error) {
            console.error('Erreur chargement config sniper:', error);
        }
    }

    updateStatusButton() {
        const statusSpan = this.$('#sniper-status');
        const toggleBtn = this.$('#sniper-toggle');
        
        if (statusSpan) {
            statusSpan.textContent = this.isEnabled ? 'Activé' : 'Désactivé';
        }
        if (toggleBtn) {
            toggleBtn.className = this.isEnabled ? 'btn-success' : 'btn-primary';
        }
    }

    populateForm() {
        const form = this.$('#sniper-form');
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

    async loadProducts() {
        try {
            const data = await this.apiGet('/api/sniper/products');
            this.products = data.products || [];
            this.renderProducts();
        } catch (error) {
            console.error('Erreur chargement produits:', error);
        }
    }

    renderProducts() {
        const list = this.$('#products-list');
        if (!list) return;
        
        if (this.products.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucun produit en surveillance</div>';
            return;
        }

        list.innerHTML = this.products.map(product => `
            <div class="product-item" data-id="${this.escapeHtml(product.id)}">
                <div class="product-info">
                    <div class="product-name">${this.escapeHtml(product.name)}</div>
                    <div class="product-url" title="${this.escapeHtml(product.url || '')}">${product.url?.length > 50 ? this.escapeHtml(product.url.substring(0, 50)) + '...' : this.escapeHtml(product.url || '')}</div>
                    ${product.target_price ? `<div class="product-price">Prix Cible: ${this.escapeHtml(String(product.target_price))} ${this.escapeHtml(product.currency || 'EUR')}</div>` : ''}
                    ${product.size ? `<div class="product-size">Taille: ${this.escapeHtml(product.size)}</div>` : ''}
                </div>
                <div class="product-status">
                    <span class="status-badge ${this.escapeHtml(product.status || '')}">${this.getStatusLabel(product.status)}</span>
                </div>
                <div class="product-actions">
                    <button class="btn-icon" data-action="edit" data-tooltip="Modifier">✏️</button>
                    <button class="btn-icon" data-action="delete" data-tooltip="Supprimer">🗑️</button>
                </div>
            </div>
        `).join('');
    }

    async loadHistory() {
        try {
            const data = await this.apiGet('/api/sniper/history');
            this.renderHistory(data.history || []);
        } catch (error) {
            console.error('Erreur chargement historique:', error);
        }
    }

    renderHistory(history) {
        const container = this.$('#snipes-history');
        if (!container) return;
        
        if (history.length === 0) {
            container.innerHTML = '<div class="empty-state">Aucun achat encore</div>';
            return;
        }

        container.innerHTML = history.slice(0, 10).map(item => `
            <div class="history-item">
                <div class="item-time">${this.formatDate(item.timestamp)}</div>
                <div class="item-details">
                    <div>${this.escapeHtml(item.product_name)}</div>
                    <div class="item-result ${item.success ? 'success' : 'error'}">
                        ${item.success ? '✅ Succès' : '❌ Échec'}
                    </div>
                </div>
            </div>
        `).join('');
    }

    async toggleSniper() {
        try {
            const data = await this.apiPost('/api/sniper/toggle', { enabled: !this.isEnabled });

            this.isEnabled = data.enabled ?? !this.isEnabled;
            this.updateStatusButton();
            
            if (this.isEnabled) {
                this.showSuccess('Sniper activé - Surveillance en cours');
            } else {
                this.showInfo('Sniper désactivé');
            }
        } catch (error) {
            console.error('Erreur toggle sniper:', error);
            this.showToastError('Erreur de connexion');
        }
    }

    async saveConfig() {
        const form = this.$('#sniper-form');
        if (!form) return;
        
        const formData = new FormData(form);
        const config = Object.fromEntries(formData);
        
        try {
            await this.apiPost('/api/sniper/config', config);
            this.showSuccess('Configuration sauvegardée');
        } catch (error) {
            console.error('Erreur sauvegarde config:', error);
            this.showToastError('Erreur sauvegarde');
        }
    }

    showProductModal() {
        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'add-product-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="sniperSection.closeProductModal()"></div>
            <div class="modal-content" style="max-width: 550px;">
                <div class="modal-header">
                    <h3>📦 Ajouter un Produit à Surveiller</h3>
                    <button class="btn-icon" onclick="sniperSection.closeProductModal()">✕</button>
                </div>
                <div class="modal-body">
                    <div class="form-group">
                        <label>Nom du produit *</label>
                        <input type="text" id="add-product-name" class="form-input" placeholder="Nike Air Max 90" required>
                    </div>
                    <div class="form-group">
                        <label>URL du produit *</label>
                        <input type="url" id="add-product-url" class="form-input" placeholder="https://www.nike.com/..." required>
                    </div>
                    <div class="form-group">
                        <label>Prix cible (optionnel)</label>
                        <div style="display: flex; gap: 0.5rem;">
                            <input type="number" id="add-product-price" class="form-input" placeholder="150" min="0" step="0.01" style="flex: 1;">
                            <select id="add-product-currency" class="form-input" style="width: 100px;">
                                <option value="EUR">EUR</option>
                                <option value="USD">USD</option>
                                <option value="GBP">GBP</option>
                            </select>
                        </div>
                    </div>
                    <div class="form-group">
                        <label>Taille / Variante (optionnel)</label>
                        <input type="text" id="add-product-size" class="form-input" placeholder="42, M, etc.">
                    </div>
                    <div class="form-group">
                        <label>Profil à utiliser</label>
                        <select id="add-product-profile" class="form-input">
                            <option value="">-- Sélectionner un profil --</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Priorité</label>
                        <select id="add-product-priority" class="form-input">
                            <option value="low">🟢 Basse</option>
                            <option value="normal" selected>🟡 Normale</option>
                            <option value="high">🔴 Haute</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="add-product-auto-checkout" checked> Auto-checkout si disponible
                        </label>
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <button class="btn btn-secondary" onclick="sniperSection.closeProductModal()">Annuler</button>
                    <button class="btn btn-primary" onclick="sniperSection.doAddProduct()">➕ Ajouter</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        this.loadProfilesForModal('add-product-profile');
    }

    closeProductModal() {
        document.getElementById('add-product-modal')?.remove();
    }

    async loadProfilesForModal(selectId) {
        try {
            const data = await this.apiGet('/api/profiles');
            const select = document.getElementById(selectId);
            if (select && data.profiles) {
                data.profiles.forEach(p => {
                    const opt = document.createElement('option');
                    opt.value = p.name;
                    opt.textContent = p.name;
                    select.appendChild(opt);
                });
            }
        } catch (error) {
            console.error('Erreur chargement profils:', error);
        }
    }

    async doAddProduct() {
        const name = document.getElementById('add-product-name')?.value.trim();
        const url = document.getElementById('add-product-url')?.value.trim();
        const price = parseFloat(document.getElementById('add-product-price')?.value) || null;
        const currency = document.getElementById('add-product-currency')?.value;
        const size = document.getElementById('add-product-size')?.value.trim();
        const profile = document.getElementById('add-product-profile')?.value;
        const priority = document.getElementById('add-product-priority')?.value;
        const autoCheckout = document.getElementById('add-product-auto-checkout')?.checked;

        if (!name) {
            this.showToastError('Veuillez entrer le nom du produit');
            return;
        }
        if (!url || (!url.startsWith('http://') && !url.startsWith('https://'))) {
            this.showToastError('Veuillez entrer une URL valide');
            return;
        }

        try {
            const payload = {
                name,
                url,
                target_price: price,
                currency,
                size: size || null,
                profile: profile || null,
                priority,
                auto_checkout: autoCheckout,
                status: 'monitoring'
            };

            await this.apiPost('/api/sniper/products', payload);
            this.closeProductModal();
            this.showSuccess('Produit ajouté à la surveillance');
            await this.loadProducts();
        } catch (error) {
            console.error('Erreur ajout produit:', error);
            this.showToastError('Erreur de connexion');
        }
    }

    async editProduct(id) {
        const product = this.products.find(p => p.id === id || p.id === parseInt(id));
        if (!product) {
            this.showToastError('Produit non trouvé');
            return;
        }

        const modal = document.createElement('div');
        modal.className = 'modal';
        modal.id = 'edit-product-modal';
        modal.style.display = 'flex';
        modal.innerHTML = `
            <div class="modal-backdrop" onclick="sniperSection.closeEditProductModal()"></div>
            <div class="modal-content" style="max-width: 550px;">
                <div class="modal-header">
                    <h3>✏️ Modifier le Produit</h3>
                    <button class="btn-icon" onclick="sniperSection.closeEditProductModal()">✕</button>
                </div>
                <div class="modal-body">
                    <input type="hidden" id="edit-product-id" value="${this.escapeHtml(product.id)}">
                    <div class="form-group">
                        <label>Nom du produit *</label>
                        <input type="text" id="edit-product-name" class="form-input" value="${this.escapeHtml(product.name || '')}" required>
                    </div>
                    <div class="form-group">
                        <label>URL du produit *</label>
                        <input type="url" id="edit-product-url" class="form-input" value="${this.escapeHtml(product.url || '')}" required>
                    </div>
                    <div class="form-group">
                        <label>Prix cible (optionnel)</label>
                        <div style="display: flex; gap: 0.5rem;">
                            <input type="number" id="edit-product-price" class="form-input" value="${product.target_price || ''}" min="0" step="0.01" style="flex: 1;">
                            <select id="edit-product-currency" class="form-input" style="width: 100px;">
                                <option value="EUR" ${product.currency === 'EUR' ? 'selected' : ''}>EUR</option>
                                <option value="USD" ${product.currency === 'USD' ? 'selected' : ''}>USD</option>
                                <option value="GBP" ${product.currency === 'GBP' ? 'selected' : ''}>GBP</option>
                            </select>
                        </div>
                    </div>
                    <div class="form-group">
                        <label>Taille / Variante (optionnel)</label>
                        <input type="text" id="edit-product-size" class="form-input" value="${this.escapeHtml(product.size || '')}">
                    </div>
                    <div class="form-group">
                        <label>Profil à utiliser</label>
                        <select id="edit-product-profile" class="form-input">
                            <option value="">-- Sélectionner un profil --</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Priorité</label>
                        <select id="edit-product-priority" class="form-input">
                            <option value="low" ${product.priority === 'low' ? 'selected' : ''}>🟢 Basse</option>
                            <option value="normal" ${product.priority === 'normal' ? 'selected' : ''}>🟡 Normale</option>
                            <option value="high" ${product.priority === 'high' ? 'selected' : ''}>🔴 Haute</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>Statut</label>
                        <select id="edit-product-status" class="form-input">
                            <option value="monitoring" ${product.status === 'monitoring' ? 'selected' : ''}>👀 En surveillance</option>
                            <option value="paused" ${product.status === 'paused' ? 'selected' : ''}>⏸️ En pause</option>
                            <option value="purchased" ${product.status === 'purchased' ? 'selected' : ''}>✅ Acheté</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>
                            <input type="checkbox" id="edit-product-auto-checkout" ${product.auto_checkout !== false ? 'checked' : ''}> Auto-checkout si disponible
                        </label>
                    </div>
                </div>
                <div class="modal-footer" style="display: flex; gap: 0.5rem; justify-content: flex-end;">
                    <button class="btn btn-secondary" onclick="sniperSection.closeEditProductModal()">Annuler</button>
                    <button class="btn btn-primary" onclick="sniperSection.doUpdateProduct()">💾 Sauvegarder</button>
                </div>
            </div>
        `;
        document.body.appendChild(modal);

        await this.loadProfilesForModal('edit-product-profile');
        if (product.profile) {
            document.getElementById('edit-product-profile').value = product.profile;
        }
    }

    closeEditProductModal() {
        document.getElementById('edit-product-modal')?.remove();
    }

    async doUpdateProduct() {
        const id = document.getElementById('edit-product-id')?.value;
        const name = document.getElementById('edit-product-name')?.value.trim();
        const url = document.getElementById('edit-product-url')?.value.trim();
        const price = parseFloat(document.getElementById('edit-product-price')?.value) || null;
        const currency = document.getElementById('edit-product-currency')?.value;
        const size = document.getElementById('edit-product-size')?.value.trim();
        const profile = document.getElementById('edit-product-profile')?.value;
        const priority = document.getElementById('edit-product-priority')?.value;
        const status = document.getElementById('edit-product-status')?.value;
        const autoCheckout = document.getElementById('edit-product-auto-checkout')?.checked;

        if (!name) {
            this.showToastError('Veuillez entrer le nom du produit');
            return;
        }
        if (!url || (!url.startsWith('http://') && !url.startsWith('https://'))) {
            this.showToastError('Veuillez entrer une URL valide');
            return;
        }

        try {
            const payload = {
                name,
                url,
                target_price: price,
                currency,
                size: size || null,
                profile: profile || null,
                priority,
                status,
                auto_checkout: autoCheckout
            };

            await this.apiPut(`/api/sniper/products/${id}`, payload);
            this.closeEditProductModal();
            this.showSuccess('Produit mis à jour');
            await this.loadProducts();
        } catch (error) {
            console.error('Erreur mise à jour produit:', error);
            this.showToastError('Erreur de connexion');
        }
    }

    async deleteProduct(id) {
        if (!confirm('Supprimer ce produit ?')) return;
        
        try {
            await this.apiDelete(`/api/sniper/products/${id}`);
            await this.loadProducts();
            this.showSuccess('Produit supprimé');
        } catch (error) {
            console.error('Erreur suppression produit:', error);
            this.showToastError('Erreur de suppression');
        }
    }

    getStatusLabel(status) {
        const labels = {
            monitoring: '👀 En surveillance',
            paused: '⏸️ En pause',
            available: '✅ Disponible',
            purchased: '🛒 Acheté',
            out_of_stock: '❌ Épuisé',
            error: '⚠️ Erreur'
        };
        return labels[status] || status;
    }

    onDestroy() {
        window.sniperSection = null;
    }
}

window.SniperSection = SniperSection;
