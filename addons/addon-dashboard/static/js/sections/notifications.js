/**
 * Notifications Section - Dashboard Integration
 * Gestion des notifications et webhooks
 */

export class NotificationsSection {
    constructor(container) {
        this.container = container;
        this.notifications = [];
        this.webhooks = [];
        this.channels = [];
    }

    async init() {
        await this.render();
        await this.loadNotifications();
        this.setupEventListeners();
        this.startAutoRefresh();
    }

    async render() {
        this.container.innerHTML = `
            <div class="notifications-section">
                <!-- Notification Center -->
                <div class="section-card" id="notification-center">
                    <div class="section-header">
                        <h3>📱 Centre de Notifications</h3>
                        <div class="header-actions">
                            <button class="btn-secondary" id="mark-all-read">
                                <i class="icon-check"></i> Tout marquer comme lu
                            </button>
                            <button class="btn-secondary" id="clear-all">
                                <i class="icon-trash"></i> Tout effacer
                            </button>
                        </div>
                    </div>
                    <div class="notification-filters">
                        <button class="filter-btn active" data-filter="all">Toutes</button>
                        <button class="filter-btn" data-filter="info">Info</button>
                        <button class="filter-btn" data-filter="success">Succès</button>
                        <button class="filter-btn" data-filter="warning">Avertissement</button>
                        <button class="filter-btn" data-filter="error">Erreur</button>
                    </div>
                    <div id="notifications-list" class="notifications-list">
                        <div class="loading">Chargement des notifications...</div>
                    </div>
                </div>

                <!-- Webhook Configuration -->
                <div class="section-card" id="webhook-config">
                    <div class="section-header">
                        <h3>🔗 Configuration Webhooks</h3>
                        <button class="btn-primary" id="add-webhook">
                            <i class="icon-plus"></i> Nouveau Webhook
                        </button>
                    </div>
                    <div id="webhooks-list" class="webhooks-list">
                        <div class="loading">Chargement des webhooks...</div>
                    </div>
                </div>

                <!-- Notification Channels -->
                <div class="section-card" id="notification-channels">
                    <div class="section-header">
                        <h3>📢 Canaux de Notification</h3>
                    </div>
                    <div id="channels-grid" class="channels-grid">
                        <div class="loading">Chargement des canaux...</div>
                    </div>
                </div>
            </div>
        `;
    }

    async loadNotifications() {
        try {
            const response = await fetch('/api/notifications');
            const data = await response.json();
            this.notifications = data.notifications || [];
            this.renderNotifications();
        } catch (error) {
            console.error('Erreur chargement notifications:', error);
            this.showError('Impossible de charger les notifications');
        }
    }

    renderNotifications(filter = 'all') {
        const list = document.getElementById('notifications-list');
        const filtered = filter === 'all' 
            ? this.notifications 
            : this.notifications.filter(n => n.type === filter);

        if (filtered.length === 0) {
            list.innerHTML = '<div class="empty-state">Aucune notification</div>';
            return;
        }

        list.innerHTML = filtered.map(notif => `
            <div class="notification-item ${notif.type} ${notif.read ? 'read' : 'unread'}" data-id="${notif.id}">
                <div class="notif-icon">${this.getNotifIcon(notif.type)}</div>
                <div class="notif-content">
                    <div class="notif-title">${notif.title}</div>
                    <div class="notif-message">${notif.message}</div>
                    <div class="notif-time">${this.formatTime(notif.timestamp)}</div>
                </div>
                <div class="notif-actions">
                    ${!notif.read ? '<button class="btn-icon" data-action="mark-read"><i class="icon-check"></i></button>' : ''}
                    <button class="btn-icon" data-action="delete"><i class="icon-trash"></i></button>
                </div>
            </div>
        `).join('');
    }

    getNotifIcon(type) {
        const icons = {
            info: 'ℹ️',
            success: '✅',
            warning: '⚠️',
            error: '❌'
        };
        return icons[type] || 'ℹ️';
    }

    formatTime(timestamp) {
        const date = new Date(timestamp);
        const now = new Date();
        const diff = now - date;
        const minutes = Math.floor(diff / 60000);
        const hours = Math.floor(minutes / 60);
        const days = Math.floor(hours / 24);

        if (minutes < 1) return 'À l\'instant';
        if (minutes < 60) return `Il y a ${minutes} min`;
        if (hours < 24) return `Il y a ${hours}h`;
        if (days < 7) return `Il y a ${days}j`;
        return date.toLocaleDateString('fr-FR');
    }

    setupEventListeners() {
        // Filter buttons
        document.querySelectorAll('.filter-btn').forEach(btn => {
            btn.addEventListener('click', (e) => {
                document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
                e.target.classList.add('active');
                this.renderNotifications(e.target.dataset.filter);
            });
        });

        // Mark all as read
        document.getElementById('mark-all-read')?.addEventListener('click', () => {
            this.markAllAsRead();
        });

        // Clear all
        document.getElementById('clear-all')?.addEventListener('click', () => {
            if (confirm('Êtes-vous sûr de vouloir effacer toutes les notifications ?')) {
                this.clearAll();
            }
        });

        // Notification actions
        this.container.addEventListener('click', (e) => {
            const action = e.target.closest('[data-action]');
            if (action) {
                const notifItem = action.closest('.notification-item');
                const notifId = notifItem?.dataset.id;
                
                if (action.dataset.action === 'mark-read') {
                    this.markAsRead(notifId);
                } else if (action.dataset.action === 'delete') {
                    this.deleteNotification(notifId);
                }
            }
        });

        // Add webhook button
        document.getElementById('add-webhook')?.addEventListener('click', () => {
            this.showWebhookModal();
        });
    }

    async markAsRead(id) {
        try {
            await fetch(`/api/notifications/${id}/read`, { method: 'POST' });
            const notif = this.notifications.find(n => n.id === id);
            if (notif) notif.read = true;
            this.renderNotifications();
        } catch (error) {
            console.error('Erreur marquage notification:', error);
        }
    }

    async markAllAsRead() {
        try {
            await fetch('/api/notifications/read-all', { method: 'POST' });
            this.notifications.forEach(n => n.read = true);
            this.renderNotifications();
        } catch (error) {
            console.error('Erreur marquage toutes notifications:', error);
        }
    }

    async deleteNotification(id) {
        try {
            await fetch(`/api/notifications/${id}`, { method: 'DELETE' });
            this.notifications = this.notifications.filter(n => n.id !== id);
            this.renderNotifications();
        } catch (error) {
            console.error('Erreur suppression notification:', error);
        }
    }

    async clearAll() {
        try {
            await fetch('/api/notifications/clear-all', { method: 'POST' });
            this.notifications = [];
            this.renderNotifications();
        } catch (error) {
            console.error('Erreur effacement notifications:', error);
        }
    }

    showWebhookModal() {
        // À implémenter: modal de création de webhook
        console.log('Modal webhook à implémenter');
    }

    startAutoRefresh() {
        setInterval(() => {
            this.loadNotifications();
        }, 30000); // Refresh toutes les 30s
    }

    showError(message) {
        const list = document.getElementById('notifications-list');
        if (list) {
            list.innerHTML = `<div class="error-state">${message}</div>`;
        }
    }

    destroy() {
        // Cleanup
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

// Export pour utilisation dans le dashboard
window.NotificationsSection = NotificationsSection;
