/**
 * Système de Notifications Intelligentes pour Dashboard SwiftFox
 * Gère les notifications push, toast, et alertes.
 */

class NotificationManager {
    constructor(options = {}) {
        this.container = null;
        this.notifications = [];
        this.maxVisible = options.maxVisible || 5;
        this.defaultDuration = options.defaultDuration || 5000;
        this.position = options.position || 'top-right';
        this.pushEnabled = false;
        this.pushSubscription = null;
        
        // Règles d'alertes intelligentes
        this.alertRules = [];
        
        // Créer le conteneur
        this.init();
        
        // Vérifier les permissions push
        this.checkPushPermission();
    }
    
    /**
     * Initialiser le conteneur de notifications
     */
    init() {
        // Supprimer le conteneur existant s'il y en a un
        const existing = document.getElementById('notification-container');
        if (existing) existing.remove();
        
        this.container = document.createElement('div');
        this.container.id = 'notification-container';
        this.container.className = `notification-container ${this.position}`;
        if (document.body) {
            document.body.appendChild(this.container);
        }
        
        // Ajouter les styles
        this.addStyles();
    }
    
    /**
     * Ajouter les styles CSS
     */
    addStyles() {
        if (document.getElementById('notification-styles')) return;
        
        const style = document.createElement('style');
        style.id = 'notification-styles';
        style.textContent = `
            .notification-container {
                position: fixed;
                z-index: 9999;
                display: flex;
                flex-direction: column;
                gap: 8px;
                padding: 16px;
                max-width: 400px;
                pointer-events: none;
            }
            
            .notification-container.top-right {
                top: 0;
                right: 0;
            }
            
            .notification-container.top-left {
                top: 0;
                left: 0;
            }
            
            .notification-container.bottom-right {
                bottom: 0;
                right: 0;
            }
            
            .notification-container.bottom-left {
                bottom: 0;
                left: 0;
            }
            
            .notification-container.top-center {
                top: 0;
                left: 50%;
                transform: translateX(-50%);
            }
            
            .notification-toast {
                display: flex;
                align-items: flex-start;
                padding: 14px 16px;
                background: var(--bg-primary, #fff);
                border-radius: 12px;
                box-shadow: 0 4px 20px rgba(0,0,0,0.15);
                border-left: 4px solid var(--color-primary, #6366f1);
                pointer-events: all;
                animation: slideIn 0.3s ease;
                transition: all 0.3s ease;
                max-width: 100%;
            }
            
            .notification-toast.hiding {
                animation: slideOut 0.3s ease forwards;
            }
            
            .notification-toast.info {
                border-left-color: var(--color-primary, #6366f1);
            }
            
            .notification-toast.success {
                border-left-color: var(--color-success, #22c55e);
            }
            
            .notification-toast.warning {
                border-left-color: var(--color-warning, #f59e0b);
            }
            
            .notification-toast.error {
                border-left-color: var(--color-danger, #ef4444);
            }
            
            .notification-icon {
                font-size: 20px;
                margin-right: 12px;
                flex-shrink: 0;
            }
            
            .notification-content {
                flex: 1;
                min-width: 0;
            }
            
            .notification-title {
                font-weight: 600;
                font-size: 14px;
                color: var(--text-primary, #1e1e1e);
                margin-bottom: 2px;
            }
            
            .notification-message {
                font-size: 13px;
                color: var(--text-secondary, #666);
                word-wrap: break-word;
            }
            
            .notification-close {
                width: 24px;
                height: 24px;
                border: none;
                background: transparent;
                cursor: pointer;
                font-size: 16px;
                color: var(--text-secondary, #666);
                border-radius: 4px;
                margin-left: 8px;
                flex-shrink: 0;
                transition: background 0.2s;
            }
            
            .notification-close:hover {
                background: var(--bg-secondary, #f5f5f5);
            }
            
            .notification-actions {
                display: flex;
                gap: 8px;
                margin-top: 10px;
            }
            
            .notification-action {
                padding: 6px 12px;
                border: none;
                border-radius: 6px;
                font-size: 12px;
                font-weight: 500;
                cursor: pointer;
                transition: all 0.2s;
            }
            
            .notification-action.primary {
                background: var(--color-primary, #6366f1);
                color: white;
            }
            
            .notification-action.primary:hover {
                opacity: 0.9;
            }
            
            .notification-action.secondary {
                background: var(--bg-secondary, #f5f5f5);
                color: var(--text-primary, #1e1e1e);
            }
            
            .notification-progress {
                position: absolute;
                bottom: 0;
                left: 0;
                right: 0;
                height: 3px;
                background: var(--bg-secondary, #f5f5f5);
                border-radius: 0 0 12px 12px;
                overflow: hidden;
            }
            
            .notification-progress-bar {
                height: 100%;
                background: currentColor;
                opacity: 0.5;
                animation: progress linear forwards;
            }
            
            @keyframes slideIn {
                from {
                    opacity: 0;
                    transform: translateX(100%);
                }
                to {
                    opacity: 1;
                    transform: translateX(0);
                }
            }
            
            @keyframes slideOut {
                from {
                    opacity: 1;
                    transform: translateX(0);
                }
                to {
                    opacity: 0;
                    transform: translateX(100%);
                }
            }
            
            @keyframes progress {
                from { width: 100%; }
                to { width: 0%; }
            }
            
            /* Dark mode */
            [data-theme="dark"] .notification-toast {
                background: var(--bg-primary, #1a1a2e);
                box-shadow: 0 4px 20px rgba(0,0,0,0.4);
            }
            
            /* Mobile */
            @media (max-width: 480px) {
                .notification-container {
                    left: 8px;
                    right: 8px;
                    max-width: none;
                    transform: none;
                }
                
                .notification-container.top-right,
                .notification-container.top-left,
                .notification-container.top-center {
                    top: 8px;
                }
            }
        `;
        if (document.head) document.head.appendChild(style);
    }
    
    /**
     * Afficher une notification toast
     */
    show(options) {
        const id = `notif_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
        
        const notification = {
            id,
            type: options.type || 'info',
            title: options.title || '',
            message: options.message || '',
            duration: options.duration ?? this.defaultDuration,
            closable: options.closable !== false,
            actions: options.actions || [],
            showProgress: options.showProgress !== false && options.duration > 0,
            onClick: options.onClick || null,
            onClose: options.onClose || null
        };
        
        // Limiter le nombre de notifications visibles
        while (this.notifications.length >= this.maxVisible) {
            const oldest = this.notifications.shift();
            this.removeNotification(oldest.id, true);
        }
        
        this.notifications.push(notification);
        this.renderNotification(notification);
        
        // Auto-fermeture
        if (notification.duration > 0) {
            setTimeout(() => {
                this.hide(id);
            }, notification.duration);
        }
        
        return id;
    }
    
    /**
     * Raccourcis pour les types de notifications
     */
    info(title, message, options = {}) {
        return this.show({ ...options, type: 'info', title, message });
    }
    
    success(title, message, options = {}) {
        return this.show({ ...options, type: 'success', title, message });
    }
    
    warning(title, message, options = {}) {
        return this.show({ ...options, type: 'warning', title, message });
    }
    
    error(title, message, options = {}) {
        return this.show({ ...options, type: 'error', title, message, duration: options.duration ?? 10000 });
    }
    
    /**
     * Rendre une notification
     */
    renderNotification(notification) {
        const icons = {
            info: 'ℹ️',
            success: '✓',
            warning: '⚠️',
            error: '✕'
        };
        
        const el = document.createElement('div');
        el.className = `notification-toast ${notification.type}`;
        el.id = notification.id;
        el.style.position = 'relative';
        
        if (notification.onClick) {
            el.style.cursor = 'pointer';
            el.addEventListener('click', (e) => {
                if (!e.target.closest('.notification-close, .notification-action')) {
                    notification.onClick();
                }
            });
        }
        
        el.innerHTML = `
            <span class="notification-icon">${icons[notification.type]}</span>
            <div class="notification-content">
                ${notification.title ? `<div class="notification-title">${notification.title}</div>` : ''}
                ${notification.message ? `<div class="notification-message">${notification.message}</div>` : ''}
                ${notification.actions.length > 0 ? `
                    <div class="notification-actions">
                        ${notification.actions.map((action, i) => `
                            <button class="notification-action ${action.primary ? 'primary' : 'secondary'}" 
                                    data-action-index="${i}">
                                ${action.label}
                            </button>
                        `).join('')}
                    </div>
                ` : ''}
            </div>
            ${notification.closable ? `<button class="notification-close">✕</button>` : ''}
            ${notification.showProgress ? `
                <div class="notification-progress">
                    <div class="notification-progress-bar" style="animation-duration: ${notification.duration}ms"></div>
                </div>
            ` : ''}
        `;
        
        // Event listeners
        el.querySelector('.notification-close')?.addEventListener('click', () => {
            this.hide(notification.id);
        });
        
        el.querySelectorAll('.notification-action').forEach(btn => {
            btn.addEventListener('click', () => {
                const index = parseInt(btn.dataset.actionIndex);
                notification.actions[index]?.onClick?.();
                if (notification.actions[index]?.closeOnClick !== false) {
                    this.hide(notification.id);
                }
            });
        });
        
        if (this.container) this.container.appendChild(el);
    }
    
    /**
     * Masquer une notification
     */
    hide(id) {
        const el = document.getElementById(id);
        if (!el) return;
        
        const notification = this.notifications.find(n => n.id === id);
        
        el.classList.add('hiding');
        
        setTimeout(() => {
            this.removeNotification(id);
            notification?.onClose?.();
        }, 300);
    }
    
    /**
     * Supprimer une notification du DOM
     */
    removeNotification(id, immediate = false) {
        const el = document.getElementById(id);
        if (el) {
            if (immediate) {
                el.remove();
            } else {
                el.classList.add('hiding');
                setTimeout(() => el.remove(), 300);
            }
        }
        
        this.notifications = this.notifications.filter(n => n.id !== id);
    }
    
    /**
     * Fermer toutes les notifications
     */
    hideAll() {
        [...this.notifications].forEach(n => this.hide(n.id));
    }
    
    /**
     * Vérifier les permissions push
     */
    async checkPushPermission() {
        if (!('Notification' in window)) {
            console.log('Notifications non supportées');
            return false;
        }
        
        this.pushEnabled = Notification.permission === 'granted';
        return this.pushEnabled;
    }
    
    /**
     * Demander la permission push
     */
    async requestPushPermission() {
        if (!('Notification' in window)) {
            return false;
        }
        
        const permission = await Notification.requestPermission();
        this.pushEnabled = permission === 'granted';
        
        if (this.pushEnabled) {
            this.success('Notifications activées', 'Vous recevrez les alertes importantes.');
        }
        
        return this.pushEnabled;
    }
    
    /**
     * Envoyer une notification push
     */
    async sendPush(title, options = {}) {
        if (!this.pushEnabled) {
            // Fallback sur toast
            return this.show({
                title,
                message: options.body,
                type: options.type || 'info'
            });
        }
        
        const notification = new Notification(title, {
            body: options.body || '',
            icon: options.icon || '/static/icons/icon-192.png',
            badge: '/static/icons/icon-72.png',
            tag: options.tag || 'SwiftFox',
            requireInteraction: options.requireInteraction || false,
            ...options
        });
        
        if (options.onClick) {
            notification.onclick = options.onClick;
        }
        
        return notification;
    }
    
    /**
     * Ajouter une règle d'alerte intelligente
     */
    addAlertRule(rule) {
        this.alertRules.push({
            id: rule.id || `rule_${Date.now()}`,
            name: rule.name || 'Alerte',
            condition: rule.condition, // Function qui retourne true/false
            action: rule.action, // Function à exécuter
            type: rule.type || 'info',
            once: rule.once || false, // Si true, supprimée après exécution
            cooldown: rule.cooldown || 0, // Temps min entre deux alertes (ms)
            lastTriggered: 0
        });
    }
    
    /**
     * Évaluer les règles d'alertes
     */
    evaluateRules(data) {
        const now = Date.now();
        
        this.alertRules = this.alertRules.filter(rule => {
            try {
                // Vérifier le cooldown
                if (rule.cooldown > 0 && now - rule.lastTriggered < rule.cooldown) {
                    return true;
                }
                
                // Évaluer la condition
                if (rule.condition(data)) {
                    rule.lastTriggered = now;
                    
                    // Exécuter l'action
                    const result = rule.action(data, this);
                    
                    // Supprimer si one-shot
                    if (rule.once) {
                        return false;
                    }
                }
                
                return true;
            } catch (e) {
                console.error(`Error evaluating rule ${rule.id}:`, e);
                return true;
            }
        });
    }
    
    /**
     * Supprimer une règle
     */
    removeAlertRule(ruleId) {
        this.alertRules = this.alertRules.filter(r => r.id !== ruleId);
    }
}

// Instance globale
window.notifications = new NotificationManager();

// Règles d'alertes par défaut
window.notifications.addAlertRule({
    id: 'checkout-failure',
    name: 'Échec de checkout',
    condition: (data) => data.type === 'checkout_failed',
    action: (data, notif) => {
        notif.error('Checkout échoué', data.message || 'Une erreur est survenue', {
            actions: [
                { label: 'Voir les logs', onClick: () => window.location.hash = 'logs' },
                { label: 'Réessayer', onClick: () => window.dashboardApp?.retryCheckout?.(data.checkoutId) }
            ]
        });
    },
    cooldown: 5000
});

window.notifications.addAlertRule({
    id: 'checkout-success',
    name: 'Succès de checkout',
    condition: (data) => data.type === 'checkout_success',
    action: (data, notif) => {
        notif.success('Checkout réussi', data.message || 'Commande passée avec succès');
    }
});

window.notifications.addAlertRule({
    id: 'high-failure-rate',
    name: 'Taux d\'échec élevé',
    condition: (data) => {
        if (data.type !== 'metrics_update') return false;
        const total = (data.success_count || 0) + (data.failure_count || 0);
        if (total < 5) return false;
        const failureRate = (data.failure_count || 0) / total;
        return failureRate > 0.5;
    },
    action: (data, notif) => {
        const rate = Math.round((data.failure_count / ((data.success_count || 0) + (data.failure_count || 0))) * 100);
        notif.warning('Taux d\'échec élevé', `${rate}% des checkouts ont échoué. Vérifiez vos configurations.`, {
            duration: 10000,
            actions: [
                { label: 'Voir analytics', onClick: () => window.location.hash = 'analytics' }
            ]
        });
    },
    cooldown: 300000 // 5 minutes
});

// Export pour le navigateur
window.NotificationManager = NotificationManager;

// Export pour modules ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = NotificationManager;
}
