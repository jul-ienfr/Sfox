/**
 * Checkout Templates Section - Dashboard Integration
 * Gestion des templates de checkout
 * 
 * @extends SectionBase
 */

class TemplatesSection extends SectionBase {
    constructor(container) {
        super(container, 'templates', {
            autoRefresh: false
        });
        
        this.templates = [];
        this.categories = ['Sneakers', 'Streetwear', 'Electronics', 'Tickets', 'General'];
        
        window.templatesSection = this;
    }

    async loadData() {
        await this.loadTemplates();
    }

    async loadTemplates() {
        try {
            const data = await this.apiGet('/api/templates');
            this.templates = data.templates || [];
        } catch (error) {
            this.templates = this.getDefaultTemplates();
        }
    }

    getDefaultTemplates() {
        return [
            {
                id: 'tpl-1',
                name: 'Nike SNKRS Rush',
                category: 'Sneakers',
                icon: '👟',
                config: { speed: 'max', captcha: 'auto', retry: true },
                usageCount: 42
            },
            {
                id: 'tpl-2',
                name: 'Supreme Drop',
                category: 'Streetwear',
                icon: '🔴',
                config: { speed: 'max', autofill: true, retry: true },
                usageCount: 28
            },
            {
                id: 'tpl-3',
                name: 'Standard Checkout',
                category: 'General',
                icon: '🛒',
                config: { speed: 'normal', retry: false },
                usageCount: 156
            }
        ];
    }

    render() {
        const html = `
            <div class="templates-section">
                <!-- Header -->
                <div class="section-header-bar">
                    <div class="header-info">
                        <h3>📋 Templates de Checkout</h3>
                        <p class="text-muted">Configurations pré-définies pour différents scénarios</p>
                    </div>
                    <button class="btn btn-primary" onclick="templatesSection.createTemplate()">
                        ➕ Nouveau Template
                    </button>
                </div>

                <!-- Filtres par catégorie -->
                <div class="template-filters">
                    <button class="filter-btn active" data-category="all" onclick="templatesSection.filterByCategory('all')">
                        📁 Tous
                    </button>
                    ${this.categories.map(cat => `
                        <button class="filter-btn" data-category="${cat}" onclick="templatesSection.filterByCategory('${cat}')">
                            ${this.getCategoryIcon(cat)} ${cat}
                        </button>
                    `).join('')}
                </div>

                <!-- Grille de templates -->
                <div class="templates-grid">
                    ${this.renderTemplates()}
                </div>

                <!-- Quick Actions -->
                <div class="card mt-2">
                    <div class="card-header">
                        <div class="card-title">⚡ Actions Rapides</div>
                    </div>
                    <div class="card-body">
                        <div class="quick-actions-row">
                            <button class="btn btn-secondary" onclick="templatesSection.importTemplates()">
                                📥 Importer
                            </button>
                            <button class="btn btn-secondary" onclick="templatesSection.exportTemplates()">
                                📤 Exporter
                            </button>
                            <button class="btn btn-secondary" onclick="templatesSection.duplicateSelected()">
                                📋 Dupliquer
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;

        this.container.innerHTML = html;
    }

    getCategoryIcon(category) {
        const icons = {
            'Sneakers': '👟',
            'Streetwear': '👕',
            'Electronics': '📱',
            'Tickets': '🎫',
            'General': '🛒'
        };
        return icons[category] || '📦';
    }

    renderTemplates() {
        if (this.templates.length === 0) {
            return `
                <div class="empty-state">
                    <span class="empty-icon">📋</span>
                    <h3>Aucun template</h3>
                    <p>Créez votre premier template de checkout</p>
                    <button class="btn btn-primary mt-1" onclick="templatesSection.createTemplate()">
                        ➕ Créer un Template
                    </button>
                </div>
            `;
        }

        return this.templates.map(tpl => `
            <div class="template-card" data-id="${tpl.id}" data-category="${tpl.category}">
                <div class="template-header">
                    <span class="template-icon">${tpl.icon || '📋'}</span>
                    <span class="template-category badge">${tpl.category}</span>
                </div>
                <div class="template-body">
                    <h4 class="template-name">${tpl.name}</h4>
                    <div class="template-config">
                        ${this.renderConfigBadges(tpl.config)}
                    </div>
                </div>
                <div class="template-footer">
                    <span class="template-usage">
                        <span class="usage-icon">📊</span>
                        ${tpl.usageCount} utilisations
                    </span>
                    <div class="template-actions">
                        <button class="btn btn-sm btn-primary" onclick="templatesSection.useTemplate('${tpl.id}')">
                            ▶️ Utiliser
                        </button>
                        <button class="btn btn-sm btn-secondary" onclick="templatesSection.editTemplate('${tpl.id}')">
                            ✏️
                        </button>
                        <button class="btn btn-sm btn-danger" onclick="templatesSection.deleteTemplate('${tpl.id}')">
                            🗑️
                        </button>
                    </div>
                </div>
            </div>
        `).join('');
    }

    renderConfigBadges(config) {
        const badges = [];
        if (config.speed === 'max') badges.push('<span class="config-badge speed">⚡ Max Speed</span>');
        if (config.captcha === 'auto') badges.push('<span class="config-badge captcha">🤖 Auto Captcha</span>');
        if (config.retry) badges.push('<span class="config-badge retry">🔄 Retry</span>');
        if (config.autofill) badges.push('<span class="config-badge autofill">✍️ Autofill</span>');
        return badges.join('') || '<span class="config-badge default">📋 Standard</span>';
    }

    filterByCategory(category) {
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.category === category);
        });

        document.querySelectorAll('.template-card').forEach(card => {
            if (category === 'all' || card.dataset.category === category) {
                card.style.display = '';
            } else {
                card.style.display = 'none';
            }
        });
    }

    createTemplate() {
        const name = prompt('Nom du template:', 'Mon Template');
        if (!name) return;
        
        const newTemplate = {
            id: `tpl_${Date.now()}`,
            name,
            category: 'custom',
            sites: [],
            config: {},
            created: new Date().toISOString()
        };
        
        this.templates.push(newTemplate);
        this.render();
        this.showToast(`Template "${name}" créé`, 'success');
    }

    useTemplate(id) {
        const tpl = this.templates.find(t => t.id === id);
        if (tpl) {
            this.showToast(`Template "${tpl.name}" appliqué`, 'success');
            // Émettre un événement pour que la section Launch puisse l'utiliser
            window.dispatchEvent(new CustomEvent('template-selected', { detail: tpl }));
        }
    }

    editTemplate(id) {
        const tpl = this.templates.find(t => t.id === id);
        if (!tpl) return;
        
        const newName = prompt('Nouveau nom:', tpl.name);
        if (newName && newName !== tpl.name) {
            tpl.name = newName;
            this.render();
            this.showToast('Template modifié', 'success');
        }
    }

    async deleteTemplate(id) {
        if (!confirm('Supprimer ce template ?')) return;
        try {
            await this.apiDelete(`/api/templates/${id}`);
            await this.refresh();
            this.showToast('Template supprimé', 'success');
        } catch (error) {
            this.showToast('Erreur: ' + error.message, 'error');
        }
    }

    importTemplates() {
        const input = document.createElement('input');
        input.type = 'file';
        input.accept = '.json';
        input.onchange = (e) => {
            const file = e.target.files[0];
            if (!file) return;
            
            const reader = new FileReader();
            reader.onload = (event) => {
                try {
                    const imported = JSON.parse(event.target.result);
                    if (Array.isArray(imported)) {
                        this.templates.push(...imported);
                        this.render();
                        this.showToast(`${imported.length} template(s) importé(s)`, 'success');
                    }
                } catch (error) {
                    this.showToast('Erreur import: ' + error.message, 'error');
                }
            };
            reader.readAsText(file);
        };
        input.click();
    }

    async refresh() {
        await this.loadData();
        this.render();
    }

    exportTemplates() {
        const data = JSON.stringify(this.templates, null, 2);
        const blob = new Blob([data], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'checkout-templates.json';
        a.click();
        URL.revokeObjectURL(url);
        this.showToast('Templates exportés', 'success');
    }

    duplicateSelected() {
        this.showToast('Sélectionnez d\'abord un template', 'info');
    }
}

// Auto-register
if (typeof SectionBase !== 'undefined') {
    SectionBase.register('templates', TemplatesSection);
}
