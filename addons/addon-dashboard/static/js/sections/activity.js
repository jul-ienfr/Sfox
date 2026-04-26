/**
 * Section Activity Feed - Journal d'activité
 * Phase 12 - Multi-Instance & Enterprise
 * 
 * @extends SectionBase
 */

class ActivitySection extends SectionBase {
    constructor(container) {
        super(container, 'activity', {
            autoRefresh: true,
            refreshInterval: 30000
        });
        this.activities = [];
        this.limit = 50;
        this.offset = 0;
        
        // Icônes et couleurs par type d'action
        this.actionStyles = {
            'checkout_success': { icon: 'fa-check-circle', color: 'success' },
            'checkout_failure': { icon: 'fa-times-circle', color: 'danger' },
            'checkout_started': { icon: 'fa-play-circle', color: 'info' },
            'profile_created': { icon: 'fa-user-plus', color: 'primary' },
            'profile_updated': { icon: 'fa-user-edit', color: 'info' },
            'profile_deleted': { icon: 'fa-user-minus', color: 'warning' },
            'config_created': { icon: 'fa-file-plus', color: 'primary' },
            'config_updated': { icon: 'fa-file-edit', color: 'info' },
            'config_deleted': { icon: 'fa-file-minus', color: 'warning' },
            'instance_added': { icon: 'fa-server', color: 'primary' },
            'instance_deleted': { icon: 'fa-server', color: 'danger' },
            'workspace_created': { icon: 'fa-folder-plus', color: 'primary' },
            'workspace_deleted': { icon: 'fa-folder-minus', color: 'warning' },
            'item_shared': { icon: 'fa-share-alt', color: 'info' },
            'sync_import': { icon: 'fa-download', color: 'success' },
            'sync_export': { icon: 'fa-upload', color: 'info' },
            'sync_push': { icon: 'fa-arrow-up', color: 'primary' },
            'sync_pull': { icon: 'fa-arrow-down', color: 'primary' },
            'remote_checkout_started': { icon: 'fa-satellite-dish', color: 'info' },
            'login': { icon: 'fa-sign-in-alt', color: 'success' },
            'logout': { icon: 'fa-sign-out-alt', color: 'secondary' },
            'error': { icon: 'fa-exclamation-triangle', color: 'danger' },
            'default': { icon: 'fa-circle', color: 'secondary' }
        };
    }

    async init() {
        await this.loadActivities();
        this.renderContent();
        this.setupEventListeners();
        
        if (this.options.autoRefresh) {
            this.startAutoRefresh();
        }
    }

    async loadData() {
        await this.loadActivities();
    }

    async loadActivities(append = false) {
        try {
            const data = await this.apiGet(`/api/activity?limit=${this.limit}&offset=${this.offset}`);
            
            if (append) {
                this.activities = [...this.activities, ...(data.activities || [])];
            } else {
                this.activities = data.activities || [];
            }
            
            this.renderContent();
        } catch (error) {
            console.error('Erreur chargement activités:', error);
            this.showToastError('Erreur chargement du feed');
        }
    }

    renderContent() {
        if (!this.container) return;

        const t = window.i18n?.t || (k => k);

        this.container.innerHTML = `
            <div class="section-header">
                <h2><i class="fas fa-stream"></i> ${t('activity.title') || 'Activité Récente'}</h2>
                <div class="header-actions">
                    <button class="btn btn-secondary btn-sm" id="refresh-activity">
                        <i class="fas fa-sync-alt"></i> ${t('common.refresh') || 'Rafraîchir'}
                    </button>
                    <button class="btn btn-secondary btn-sm" id="clear-activity">
                        <i class="fas fa-trash"></i> ${t('activity.clear') || 'Effacer'}
                    </button>
                </div>
            </div>

            <div class="activity-filters">
                <select id="activity-filter-action">
                    <option value="">${t('activity.allActions') || 'Toutes les actions'}</option>
                    <option value="checkout">${t('activity.checkouts') || 'Checkouts'}</option>
                    <option value="profile">${t('activity.profiles') || 'Profils'}</option>
                    <option value="config">${t('activity.configs') || 'Configs'}</option>
                    <option value="sync">${t('activity.sync') || 'Sync'}</option>
                    <option value="workspace">${t('activity.workspaces') || 'Workspaces'}</option>
                    <option value="instance">${t('activity.instances') || 'Instances'}</option>
                </select>
            </div>

            <div class="activity-feed" id="activity-list">
                ${this.activities.length > 0 
                    ? this.activities.map(act => this.renderActivityItem(act)).join('')
                    : `<div class="empty-state">
                        <i class="fas fa-inbox"></i>
                        <p>${t('activity.empty') || 'Aucune activité récente'}</p>
                       </div>`
                }
            </div>

            ${this.activities.length >= this.limit ? `
                <div class="load-more">
                    <button class="btn btn-secondary" id="load-more-btn">
                        <i class="fas fa-chevron-down"></i> ${t('activity.loadMore') || 'Charger plus'}
                    </button>
                </div>
            ` : ''}
        `;
    }

    renderActivityItem(activity) {
        const style = this.actionStyles[activity.action] || this.actionStyles.default;
        const actionLabel = this.getActionLabel(activity.action);
        const timeAgoStr = this.timeAgo(activity.timestamp);
        const details = this.formatDetails(activity.action, activity.details);

        return `
            <div class="activity-item activity-${style.color}" data-action="${this.escapeHtml(activity.action)}">
                <div class="activity-icon">
                    <i class="fas ${style.icon}"></i>
                </div>
                <div class="activity-content">
                    <div class="activity-header">
                        <span class="activity-user">${this.escapeHtml(activity.user || 'system')}</span>
                        <span class="activity-action">${actionLabel}</span>
                    </div>
                    ${details ? `<div class="activity-details">${details}</div>` : ''}
                    <div class="activity-time" title="${this.formatDate(activity.timestamp)}">
                        <i class="far fa-clock"></i> ${timeAgoStr}
                    </div>
                </div>
            </div>
        `;
    }

    getActionLabel(action) {
        const t = window.i18n?.t || (k => k);
        const labels = {
            'checkout_success': t('activity.action.checkout_success') || 'Checkout réussi',
            'checkout_failure': t('activity.action.checkout_failure') || 'Checkout échoué',
            'checkout_started': t('activity.action.checkout_started') || 'Checkout lancé',
            'profile_created': t('activity.action.profile_created') || 'Profil créé',
            'profile_updated': t('activity.action.profile_updated') || 'Profil modifié',
            'profile_deleted': t('activity.action.profile_deleted') || 'Profil supprimé',
            'config_created': t('activity.action.config_created') || 'Config créée',
            'config_updated': t('activity.action.config_updated') || 'Config modifiée',
            'config_deleted': t('activity.action.config_deleted') || 'Config supprimée',
            'instance_added': t('activity.action.instance_added') || 'Instance ajoutée',
            'instance_deleted': t('activity.action.instance_deleted') || 'Instance supprimée',
            'workspace_created': t('activity.action.workspace_created') || 'Workspace créé',
            'workspace_deleted': t('activity.action.workspace_deleted') || 'Workspace supprimé',
            'item_shared': t('activity.action.item_shared') || 'Item partagé',
            'sync_import': t('activity.action.sync_import') || 'Import sync',
            'sync_export': t('activity.action.sync_export') || 'Export sync',
            'sync_push': t('activity.action.sync_push') || 'Push vers instance',
            'sync_pull': t('activity.action.sync_pull') || 'Pull depuis instance',
            'remote_checkout_started': t('activity.action.remote_checkout') || 'Checkout distant lancé',
            'login': t('activity.action.login') || 'Connexion',
            'logout': t('activity.action.logout') || 'Déconnexion',
            'error': t('activity.action.error') || 'Erreur'
        };
        return labels[action] || action;
    }

    formatDetails(action, details) {
        if (!details || Object.keys(details).length === 0) return '';

        const parts = [];
        
        if (details.profile) parts.push(`Profil: <strong>${this.escapeHtml(details.profile)}</strong>`);
        if (details.site) parts.push(`Site: <strong>${this.escapeHtml(details.site)}</strong>`);
        if (details.config) parts.push(`Config: <strong>${this.escapeHtml(details.config)}</strong>`);
        if (details.instance_id) parts.push(`Instance: <strong>${this.escapeHtml(details.instance_id)}</strong>`);
        if (details.workspace_id) parts.push(`Workspace: <strong>${this.escapeHtml(details.workspace_id)}</strong>`);
        if (details.name) parts.push(`Nom: <strong>${this.escapeHtml(details.name)}</strong>`);
        if (details.item_type) parts.push(`Type: <strong>${this.escapeHtml(details.item_type)}</strong>`);
        if (details.item_name) parts.push(`Item: <strong>${this.escapeHtml(details.item_name)}</strong>`);
        if (details.profiles !== undefined) parts.push(`Profils: <strong>${details.profiles}</strong>`);
        if (details.configs !== undefined) parts.push(`Configs: <strong>${details.configs}</strong>`);
        if (details.target_instance) parts.push(`Cible: <strong>${this.escapeHtml(details.target_instance)}</strong>`);
        if (details.source_instance) parts.push(`Source: <strong>${this.escapeHtml(details.source_instance)}</strong>`);
        if (details.error) parts.push(`Erreur: <span class="text-danger">${this.escapeHtml(details.error)}</span>`);

        return parts.join(' • ');
    }

    setupEventListeners() {
        this.$('#refresh-activity')?.addEventListener('click', () => {
            this.refreshActivities();
        });

        this.$('#clear-activity')?.addEventListener('click', () => {
            this.clearAll();
        });

        this.$('#activity-filter-action')?.addEventListener('change', (e) => {
            this.filterByAction(e.target.value);
        });

        this.$('#load-more-btn')?.addEventListener('click', () => {
            this.loadMore();
        });
    }

    async refreshActivities() {
        this.offset = 0;
        await this.loadActivities();
        this.showSuccess('Feed rafraîchi');
    }

    async loadMore() {
        this.offset += this.limit;
        await this.loadActivities(true);
    }

    filterByAction(filter) {
        const items = this.$$('.activity-item');
        
        items.forEach(item => {
            const action = item.dataset.action;
            if (!filter || action.includes(filter)) {
                item.style.display = '';
            } else {
                item.style.display = 'none';
            }
        });
    }

    async clearAll() {
        if (!confirm('Effacer tout le feed d\'activité ?')) return;
        
        // Note: On ne supprime pas côté serveur pour l'instant
        this.showInfo('Fonctionnalité non disponible');
    }

    // Méthode pour logger une activité depuis d'autres sections
    async logActivity(action, details = {}) {
        try {
            await this.apiPost('/api/activity', {
                user: 'admin',
                action,
                details
            });
        } catch (error) {
            console.error('Erreur log activité:', error);
        }
    }
}

// Export pour utilisation globale
window.ActivitySection = ActivitySection;

if (typeof module !== 'undefined' && module.exports) {
    module.exports = ActivitySection;
}
