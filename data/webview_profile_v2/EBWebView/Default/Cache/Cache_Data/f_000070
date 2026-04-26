/**
 * Système de Widgets configurables pour Dashboard SwiftFox
 * Permet de créer, configurer, et réorganiser les widgets du dashboard.
 */

class WidgetManager {
    constructor() {
        this.widgets = new Map();
        this.layouts = {};
        this.currentLayout = 'default';
        this.storageKey = 'SwiftFox_widget_layout';
        this.draggedWidget = null;
        
        // Charger la configuration sauvegardée
        this.loadLayout();
    }
    
    /**
     * Enregistrer un nouveau type de widget
     */
    registerWidget(type, config) {
        this.widgets.set(type, {
            type,
            title: config.title || type,
            icon: config.icon || '📦',
            component: config.component || null,
            render: config.render || (() => '<div>Widget content</div>'),
            refresh: config.refresh || null,
            defaultSize: config.defaultSize || { w: 1, h: 1 },
            minSize: config.minSize || { w: 1, h: 1 },
            maxSize: config.maxSize || { w: 4, h: 4 },
            resizable: config.resizable !== false,
            removable: config.removable !== false,
            refreshInterval: config.refreshInterval || 0, // 0 = pas d'auto-refresh
            settings: config.settings || []
        });
    }
    
    /**
     * Créer une instance de widget
     */
    createWidget(type, options = {}) {
        const widgetConfig = this.widgets.get(type);
        if (!widgetConfig) {
            console.error(`Widget type "${type}" not registered`);
            return null;
        }
        
        const widget = {
            id: options.id || `widget_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`,
            type,
            title: options.title || widgetConfig.title,
            position: options.position || { x: 0, y: 0 },
            size: options.size || { ...widgetConfig.defaultSize },
            settings: options.settings || {},
            visible: options.visible !== false,
            collapsed: options.collapsed || false
        };
        
        return widget;
    }
    
    /**
     * Rendre un widget en HTML
     */
    renderWidget(widget) {
        const config = this.widgets.get(widget.type);
        if (!config) return '';
        
        const sizeClass = `widget-${widget.size.w}x${widget.size.h}`;
        const collapsedClass = widget.collapsed ? 'collapsed' : '';
        
        return `
            <div class="widget ${sizeClass} ${collapsedClass}" 
                 id="${widget.id}" 
                 data-type="${widget.type}"
                 draggable="true">
                <div class="widget-header">
                    <span class="widget-icon">${config.icon}</span>
                    <span class="widget-title">${widget.title}</span>
                    <div class="widget-controls">
                        ${config.refresh ? `
                            <button class="widget-btn" onclick="widgetManager.refreshWidget('${widget.id}')" title="Rafraîchir">
                                🔄
                            </button>
                        ` : ''}
                        <button class="widget-btn" onclick="widgetManager.toggleCollapse('${widget.id}')" title="Réduire">
                            ${widget.collapsed ? '🔽' : '🔼'}
                        </button>
                        ${config.removable ? `
                            <button class="widget-btn widget-btn-danger" onclick="widgetManager.removeWidget('${widget.id}')" title="Supprimer">
                                ✕
                            </button>
                        ` : ''}
                    </div>
                </div>
                <div class="widget-body">
                    ${widget.collapsed ? '' : config.render(widget.settings)}
                </div>
            </div>
        `;
    }
    
    /**
     * Rendre tous les widgets d'un conteneur
     */
    renderWidgets(containerId, widgetList) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        container.innerHTML = widgetList
            .filter(w => w.visible)
            .map(w => this.renderWidget(w))
            .join('');
        
        // Activer le drag & drop
        this.enableDragDrop(container);
        
        // Démarrer les auto-refresh
        widgetList.forEach(widget => {
            const config = this.widgets.get(widget.type);
            if (config?.refreshInterval > 0) {
                this.startAutoRefresh(widget.id, config.refreshInterval);
            }
        });
    }
    
    /**
     * Rafraîchir un widget
     */
    async refreshWidget(widgetId) {
        const widgetEl = document.getElementById(widgetId);
        if (!widgetEl) return;
        
        const type = widgetEl.dataset.type;
        const config = this.widgets.get(type);
        
        if (config?.refresh) {
            const body = widgetEl.querySelector('.widget-body');
            body.innerHTML = '<div class="widget-loading">Chargement...</div>';
            
            try {
                const data = await config.refresh();
                body.innerHTML = config.render(data);
            } catch (error) {
                body.innerHTML = `<div class="widget-error">Erreur: ${error.message}</div>`;
            }
        }
    }
    
    /**
     * Démarrer l'auto-refresh d'un widget
     */
    startAutoRefresh(widgetId, interval) {
        const existing = this._refreshIntervals?.[widgetId];
        if (existing) clearInterval(existing);
        
        if (!this._refreshIntervals) this._refreshIntervals = {};
        
        this._refreshIntervals[widgetId] = setInterval(() => {
            this.refreshWidget(widgetId);
        }, interval);
    }
    
    /**
     * Toggle collapse d'un widget
     */
    toggleCollapse(widgetId) {
        const widgetEl = document.getElementById(widgetId);
        if (!widgetEl) return;
        
        widgetEl.classList.toggle('collapsed');
        
        const btn = widgetEl.querySelector('.widget-controls button:nth-child(2)');
        const isCollapsed = widgetEl.classList.contains('collapsed');
        if (btn) btn.textContent = isCollapsed ? '🔽' : '🔼';
        
        const body = widgetEl.querySelector('.widget-body');
        if (body) body.style.display = isCollapsed ? 'none' : 'block';
        
        this.saveLayout();
    }
    
    /**
     * Supprimer un widget
     */
    removeWidget(widgetId) {
        const widgetEl = document.getElementById(widgetId);
        if (!widgetEl) return;
        
        // Animation de suppression
        widgetEl.style.transition = 'all 0.3s ease';
        widgetEl.style.opacity = '0';
        widgetEl.style.transform = 'scale(0.8)';
        
        setTimeout(() => {
            widgetEl.remove();
            this.saveLayout();
        }, 300);
        
        // Arrêter l'auto-refresh
        if (this._refreshIntervals?.[widgetId]) {
            clearInterval(this._refreshIntervals[widgetId]);
            delete this._refreshIntervals[widgetId];
        }
    }
    
    /**
     * Activer le drag & drop
     */
    enableDragDrop(container) {
        const widgets = container.querySelectorAll('.widget');
        
        widgets.forEach(widget => {
            widget.addEventListener('dragstart', (e) => this.handleDragStart(e));
            widget.addEventListener('dragend', (e) => this.handleDragEnd(e));
            widget.addEventListener('dragover', (e) => this.handleDragOver(e));
            widget.addEventListener('drop', (e) => this.handleDrop(e));
        });
        
        container.addEventListener('dragover', (e) => e.preventDefault());
    }
    
    handleDragStart(e) {
        this.draggedWidget = e.target.closest('.widget');
        e.target.classList.add('dragging');
        e.dataTransfer.effectAllowed = 'move';
    }
    
    handleDragEnd(e) {
        e.target.classList.remove('dragging');
        this.draggedWidget = null;
        
        // Supprimer tous les indicateurs
        document.querySelectorAll('.widget-drop-indicator').forEach(el => el.remove());
        
        this.saveLayout();
    }
    
    handleDragOver(e) {
        e.preventDefault();
        const target = e.target.closest('.widget');
        if (target && target !== this.draggedWidget) {
            target.classList.add('drag-over');
        }
    }
    
    handleDrop(e) {
        e.preventDefault();
        const target = e.target.closest('.widget');
        
        if (target && target !== this.draggedWidget && this.draggedWidget) {
            const container = target.parentNode;
            const allWidgets = [...container.querySelectorAll('.widget')];
            const draggedIndex = allWidgets.indexOf(this.draggedWidget);
            const targetIndex = allWidgets.indexOf(target);
            
            if (draggedIndex < targetIndex) {
                target.after(this.draggedWidget);
            } else {
                target.before(this.draggedWidget);
            }
        }
        
        document.querySelectorAll('.widget.drag-over').forEach(el => {
            el.classList.remove('drag-over');
        });
    }
    
    /**
     * Sauvegarder la disposition
     */
    saveLayout() {
        const containers = document.querySelectorAll('[data-widget-container]');
        const layout = {};
        
        containers.forEach(container => {
            const containerId = container.id;
            const widgets = [...container.querySelectorAll('.widget')].map((el, index) => ({
                id: el.id,
                type: el.dataset.type,
                position: index,
                collapsed: el.classList.contains('collapsed')
            }));
            layout[containerId] = widgets;
        });
        
        localStorage.setItem(this.storageKey, JSON.stringify(layout));
    }
    
    /**
     * Charger la disposition
     */
    loadLayout() {
        try {
            const saved = localStorage.getItem(this.storageKey);
            if (saved) {
                this.layouts = JSON.parse(saved);
            }
        } catch (e) {
            console.error('Failed to load widget layout:', e);
        }
    }
    
    /**
     * Réinitialiser la disposition
     */
    resetLayout() {
        localStorage.removeItem(this.storageKey);
        this.layouts = {};
        location.reload();
    }
    
    /**
     * Obtenir la liste des widgets disponibles
     */
    getAvailableWidgets() {
        return [...this.widgets.entries()].map(([type, config]) => ({
            type,
            title: config.title,
            icon: config.icon,
            description: config.description || ''
        }));
    }
    
    /**
     * Afficher le sélecteur de widgets
     */
    showWidgetPicker(containerId) {
        const available = this.getAvailableWidgets();
        
        const modal = document.createElement('div');
        modal.className = 'widget-picker-modal';
        modal.innerHTML = `
            <div class="widget-picker-backdrop" onclick="this.parentNode.remove()"></div>
            <div class="widget-picker-content">
                <div class="widget-picker-header">
                    <h3>Ajouter un Widget</h3>
                    <button class="btn-icon" onclick="this.closest('.widget-picker-modal').remove()">✕</button>
                </div>
                <div class="widget-picker-body">
                    ${available.map(w => `
                        <div class="widget-picker-item" onclick="widgetManager.addWidgetFromPicker('${containerId}', '${w.type}')">
                            <span class="widget-picker-icon">${w.icon}</span>
                            <span class="widget-picker-title">${w.title}</span>
                        </div>
                    `).join('')}
                </div>
            </div>
        `;
        
        document.body.appendChild(modal);
    }
    
    /**
     * Ajouter un widget depuis le picker
     */
    addWidgetFromPicker(containerId, type) {
        const container = document.getElementById(containerId);
        if (!container) return;
        
        const widget = this.createWidget(type);
        if (!widget) return;
        
        container.insertAdjacentHTML('beforeend', this.renderWidget(widget));
        this.enableDragDrop(container);
        this.saveLayout();
        
        // Fermer le modal
        document.querySelector('.widget-picker-modal')?.remove();
    }
}

// Widgets prédéfinis
const defaultWidgets = [
    {
        type: 'kpi-summary',
        title: 'Résumé KPIs',
        icon: '📊',
        defaultSize: { w: 4, h: 1 },
        refresh: async () => {
            const data = await window.dashboardAPI?.get('/api/metrics') || {};
            return data;
        },
        render: (data) => `
            <div class="kpi-grid">
                <div class="kpi-card kpi-primary">
                    <div class="kpi-value">${data.runs?.length || 0}</div>
                    <div class="kpi-label">Total Runs</div>
                </div>
                <div class="kpi-card kpi-success">
                    <div class="kpi-value">${data.success_count || 0}</div>
                    <div class="kpi-label">Succès</div>
                </div>
                <div class="kpi-card kpi-danger">
                    <div class="kpi-value">${data.failure_count || 0}</div>
                    <div class="kpi-label">Échecs</div>
                </div>
                <div class="kpi-card kpi-warning">
                    <div class="kpi-value">${data.running_count || 0}</div>
                    <div class="kpi-label">En cours</div>
                </div>
            </div>
        `,
        refreshInterval: 30000
    },
    {
        type: 'recent-runs',
        title: 'Derniers Runs',
        icon: '📋',
        defaultSize: { w: 2, h: 2 },
        refresh: async () => {
            const data = await window.dashboardAPI?.get('/api/metrics') || {};
            return { runs: (data.runs || []).slice(0, 5) };
        },
        render: (data) => {
            const runs = data.runs || [];
            if (runs.length === 0) return '<p class="text-muted">Aucun run récent</p>';
            
            return `
                <ul class="run-list">
                    ${runs.map(run => `
                        <li class="run-item run-${run.status}">
                            <span class="run-status">${run.status === 'success' ? '✓' : run.status === 'failure' ? '✗' : '⏳'}</span>
                            <span class="run-profile">${run.profile || '-'}</span>
                            <span class="run-time">${run.started_at ? new Date(run.started_at).toLocaleTimeString('fr-FR') : '-'}</span>
                        </li>
                    `).join('')}
                </ul>
            `;
        },
        refreshInterval: 15000
    },
    {
        type: 'system-status',
        title: 'État Système',
        icon: '🖥️',
        defaultSize: { w: 1, h: 1 },
        refresh: async () => {
            const data = await window.dashboardAPI?.get('/api/system/info') || {};
            return data;
        },
        render: (data) => `
            <div class="system-stats">
                <div class="stat-row">
                    <span>Profils</span>
                    <span class="stat-value">${data.profiles_count || 0}</span>
                </div>
                <div class="stat-row">
                    <span>Configs</span>
                    <span class="stat-value">${data.configs_count || 0}</span>
                </div>
                <div class="stat-row">
                    <span>Add-ons</span>
                    <span class="stat-value">${data.addons_enabled_count || 0}/${data.addons_total_count || 0}</span>
                </div>
            </div>
        `,
        refreshInterval: 60000
    },
    {
        type: 'quick-actions',
        title: 'Actions Rapides',
        icon: '⚡',
        defaultSize: { w: 1, h: 1 },
        render: () => `
            <div class="quick-actions">
                <button class="btn btn-primary btn-block" onclick="window.location.hash='checkout'">
                    🛒 Nouveau Checkout
                </button>
                <button class="btn btn-secondary btn-block" onclick="window.location.hash='profiles'">
                    👤 Voir Profils
                </button>
                <button class="btn btn-secondary btn-block" onclick="window.location.hash='sites'">
                    🌐 Configs Sites
                </button>
            </div>
        `
    },
    {
        type: 'notifications',
        title: 'Notifications',
        icon: '🔔',
        defaultSize: { w: 1, h: 2 },
        render: (data) => {
            const notifications = data.notifications || [];
            if (notifications.length === 0) {
                return '<p class="text-muted text-center">Aucune notification</p>';
            }
            return `
                <ul class="notification-list">
                    ${notifications.map(n => `
                        <li class="notification-item notification-${n.level}">
                            <span class="notification-title">${n.title}</span>
                            <span class="notification-message">${n.message}</span>
                        </li>
                    `).join('')}
                </ul>
            `;
        }
    }
];

// Instance globale
window.widgetManager = new WidgetManager();

// Enregistrer les widgets par défaut
defaultWidgets.forEach(w => window.widgetManager.registerWidget(w.type, w));

// Export pour modules ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = WidgetManager;
}
