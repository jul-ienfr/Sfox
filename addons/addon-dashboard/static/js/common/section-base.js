/**
 * SectionBase - Classe de base pour toutes les sections du dashboard
 * 
 * Fournit les fonctionnalités communes:
 * - Rendering avec loading state
 * - API calls standardisés
 * - Toast notifications
 * - Auto-refresh
 * - Gestion d'erreurs
 * 
 * Usage:
 *   class MySection extends SectionBase {
 *       constructor(container) {
 *           super(container, 'my-section');
 *       }
 *       
 *       async loadData() {
 *           const data = await this.apiGet('/api/my-section/list');
 *           // ...
 *       }
 *       
 *       renderContent() {
 *           return `<div>Mon contenu</div>`;
 *       }
 *   }
 */

class SectionBase {
    /** Registry des sections enregistrées (id -> SectionClass) */
    static _registry = new Map();

    /**
     * Enregistre une section pour chargement dynamique par l'app.
     * @param {string} id - Identifiant de la section (ex: 'batch', 'priorities')
     * @param {typeof SectionBase} SectionClass - Classe de la section
     */
    static register(id, SectionClass) {
        if (id && SectionClass) {
            SectionBase._registry.set(id, SectionClass);
        }
    }

    /**
     * @param {HTMLElement} container - Container DOM pour la section
     * @param {string} name - Nom de la section (pour logs et identification)
     * @param {object} options - Options de configuration
     */
    constructor(container, name, options = {}) {
        this.container = container;
        this.name = name;
        this.options = {
            autoRefresh: options.autoRefresh ?? false,
            refreshInterval: options.refreshInterval ?? 30000,
            showLoadingOnRefresh: options.showLoadingOnRefresh ?? false,
            ...options
        };
        
        this._refreshTimer = null;
        this._isLoading = false;
        this._isInitialized = false;
    }
    
    // ========== Lifecycle Methods ==========
    
    /**
     * Initialisation de la section (à appeler après construction)
     */
    async init() {
        try {
            this.showLoading();
            await this.render();
            await this.loadData();
            this.setupEventListeners();
            
            if (this.options.autoRefresh) {
                this.startAutoRefresh();
            }
            
            this._isInitialized = true;
            this.onInit();
        } catch (error) {
            console.error(`[${this.name}] Init error:`, error);
            this.showError('Erreur lors de l\'initialisation');
        }
    }
    
    /**
     * Hook appelé après init (à surcharger)
     */
    onInit() {}
    
    /**
     * Nettoyage (à appeler avant destruction)
     */
    destroy() {
        this.stopAutoRefresh();
        this.onDestroy();
    }
    
    /**
     * Hook appelé lors de la destruction (à surcharger)
     */
    onDestroy() {}
    
    // ========== Rendering ==========
    
    /**
     * Render principal (à surcharger pour le layout)
     */
    async render() {
        const content = this.renderContent();
        if (content) {
            this.container.innerHTML = content;
        }
    }
    
    /**
     * Retourne le HTML du contenu (à surcharger)
     * @returns {string} HTML content
     */
    renderContent() {
        return `<div class="section-placeholder">Section ${this.name}</div>`;
    }
    
    /**
     * Affiche un état de chargement
     */
    showLoading(message = 'Chargement...') {
        this._isLoading = true;
        const loadingEl = this.container.querySelector('.loading, .loading-state');
        if (loadingEl) {
            loadingEl.style.display = 'flex';
            loadingEl.textContent = message;
        } else if (!this._isInitialized) {
            this.container.innerHTML = `
                <div class="loading-state" style="display: flex; align-items: center; justify-content: center; padding: 2rem;">
                    <span class="spinner"></span>
                    <span style="margin-left: 0.5rem;">${message}</span>
                </div>
            `;
        }
    }
    
    /**
     * Cache l'état de chargement
     */
    hideLoading() {
        this._isLoading = false;
        const loadingEl = this.container.querySelector('.loading, .loading-state');
        if (loadingEl) {
            loadingEl.style.display = 'none';
        }
    }
    
    /**
     * Affiche un message d'erreur
     */
    showError(message, details = null) {
        const errorHtml = `
            <div class="error-state" style="padding: 2rem; text-align: center; color: var(--color-error, #ef4444);">
                <div style="font-size: 2rem; margin-bottom: 1rem;">⚠️</div>
                <div style="font-weight: 500;">${this.escapeHtml(message)}</div>
                ${details ? `<div style="font-size: 0.85rem; opacity: 0.7; margin-top: 0.5rem;">${this.escapeHtml(details)}</div>` : ''}
                <button class="btn btn-secondary" style="margin-top: 1rem;" onclick="this.closest('.error-state').parentNode.section?.loadData()">
                    🔄 Réessayer
                </button>
            </div>
        `;
        
        const errorContainer = this.container.querySelector('.error-container, .section-content');
        if (errorContainer) {
            errorContainer.innerHTML = errorHtml;
        } else {
            this.container.innerHTML = errorHtml;
        }
    }
    
    /**
     * Affiche un état vide
     */
    showEmpty(message = 'Aucune donnée', icon = '📭') {
        return `
            <div class="empty-state" style="padding: 2rem; text-align: center; color: var(--text-secondary);">
                <div style="font-size: 2rem; margin-bottom: 1rem;">${this.escapeHtml(icon)}</div>
                <div>${this.escapeHtml(message)}</div>
            </div>
        `;
    }
    
    // ========== Data Loading ==========
    
    /**
     * Charge les données (à surcharger)
     */
    async loadData() {
        // À implémenter dans les sous-classes
    }
    
    /**
     * Rafraîchit les données
     */
    async refresh() {
        if (this._isLoading) return;
        
        if (this.options.showLoadingOnRefresh) {
            this.showLoading('Actualisation...');
        }
        
        try {
            await this.loadData();
        } finally {
            this.hideLoading();
        }
    }
    
    // ========== Auto Refresh ==========
    
    /**
     * Démarre l'auto-refresh
     */
    startAutoRefresh() {
        this.stopAutoRefresh();
        this._refreshTimer = setInterval(() => {
            this.refresh();
        }, this.options.refreshInterval);
    }
    
    /**
     * Arrête l'auto-refresh
     */
    stopAutoRefresh() {
        if (this._refreshTimer) {
            clearInterval(this._refreshTimer);
            this._refreshTimer = null;
        }
    }
    
    // ========== API Helpers ==========
    
    /**
     * GET request avec gestion d'erreurs
     */
    async apiGet(endpoint, options = {}) {
        try {
            // Utiliser dashboardAPI si disponible
            if (window.dashboardAPI) {
                return await window.dashboardAPI.get(endpoint, options);
            }
            
            const response = await fetch(endpoint);
            if (!response.ok) {
                throw new Error(`HTTP ${response.status}`);
            }
            return await response.json();
        } catch (error) {
            console.error(`[${this.name}] GET ${endpoint} failed:`, error);
            throw error;
        }
    }
    
    /**
     * POST request avec gestion d'erreurs
     */
    async apiPost(endpoint, data, options = {}) {
        try {
            if (window.dashboardAPI) {
                return await window.dashboardAPI.post(endpoint, data, options);
            }
            
            const headers = { 'Content-Type': 'application/json' };
            if (window._csrfToken) {
                headers['X-CSRF-Token'] = window._csrfToken;
            }
            const response = await fetch(endpoint, {
                method: 'POST',
                headers,
                body: JSON.stringify(data)
            });
            
            const result = await response.json();
            
            if (!response.ok) {
                throw new Error(result.error || `HTTP ${response.status}`);
            }
            
            return result;
        } catch (error) {
            console.error(`[${this.name}] POST ${endpoint} failed:`, error);
            throw error;
        }
    }
    
    /**
     * PUT request
     */
    async apiPut(endpoint, data, options = {}) {
        try {
            if (window.dashboardAPI) {
                return await window.dashboardAPI.put(endpoint, data, options);
            }
            
            const headers = { 'Content-Type': 'application/json' };
            if (window._csrfToken) {
                headers['X-CSRF-Token'] = window._csrfToken;
            }
            const response = await fetch(endpoint, {
                method: 'PUT',
                headers,
                body: JSON.stringify(data)
            });
            
            return await response.json();
        } catch (error) {
            console.error(`[${this.name}] PUT ${endpoint} failed:`, error);
            throw error;
        }
    }
    
    /**
     * DELETE request
     */
    async apiDelete(endpoint, options = {}) {
        try {
            if (window.dashboardAPI) {
                return await window.dashboardAPI.delete(endpoint, options);
            }
            
            const headers = {};
            if (window._csrfToken) {
                headers['X-CSRF-Token'] = window._csrfToken;
            }
            const response = await fetch(endpoint, { method: 'DELETE', headers });
            return await response.json();
        } catch (error) {
            console.error(`[${this.name}] DELETE ${endpoint} failed:`, error);
            throw error;
        }
    }
    
    // ========== Event Listeners ==========
    
    /**
     * Configure les event listeners (à surcharger)
     */
    setupEventListeners() {
        // À implémenter dans les sous-classes
    }
    
    /**
     * Helper pour déléguer les événements
     */
    delegate(eventType, selector, handler) {
        this.container.addEventListener(eventType, (e) => {
            const target = e.target.closest(selector);
            if (target) {
                handler.call(this, e, target);
            }
        });
    }
    
    // ========== Toast Notifications ==========
    
    /**
     * Affiche un toast de succès
     */
    showSuccess(message) {
        this._showToast(message, 'success');
    }
    
    /**
     * Affiche un toast d'erreur
     */
    showToastError(message) {
        this._showToast(message, 'error');
    }
    
    /**
     * Affiche un toast d'avertissement
     */
    showWarning(message) {
        this._showToast(message, 'warning');
    }
    
    /**
     * Affiche un toast d'info
     */
    showInfo(message) {
        this._showToast(message, 'info');
    }
    
    /**
     * Affiche un toast (utilise dashboardApp si disponible)
     */
    _showToast(message, type = 'info') {
        if (window.dashboardApp) {
            switch (type) {
                case 'success':
                    window.dashboardApp.showSuccess?.(message);
                    break;
                case 'error':
                    window.dashboardApp.showError?.(message);
                    break;
                case 'warning':
                    window.dashboardApp.showWarning?.(message);
                    break;
                default:
                    window.dashboardApp.showInfo?.(message);
            }
        } else {
            console.log(`[${this.name}] [${type.toUpperCase()}] ${message}`);
        }
    }
    
    // ========== Utilities ==========
    
    /**
     * Formatte une date relative (il y a X minutes)
     */
    timeAgo(timestamp) {
        if (!timestamp) return 'N/A';
        
        const date = typeof timestamp === 'string' ? new Date(timestamp) : new Date(timestamp);
        const seconds = Math.floor((Date.now() - date.getTime()) / 1000);
        
        if (seconds < 60) return 'à l\'instant';
        if (seconds < 3600) return `il y a ${Math.floor(seconds / 60)} min`;
        if (seconds < 86400) return `il y a ${Math.floor(seconds / 3600)}h`;
        if (seconds < 604800) return `il y a ${Math.floor(seconds / 86400)}j`;
        
        return date.toLocaleDateString('fr-FR');
    }
    
    /**
     * Formatte une date complète
     */
    formatDate(timestamp, options = {}) {
        if (!timestamp) return 'N/A';
        
        const date = typeof timestamp === 'string' ? new Date(timestamp) : new Date(timestamp);
        
        const defaultOptions = {
            day: '2-digit',
            month: '2-digit', 
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            ...options
        };
        
        return date.toLocaleString('fr-FR', defaultOptions);
    }
    
    /**
     * Debounce une fonction
     */
    debounce(func, wait) {
        let timeout;
        return (...args) => {
            clearTimeout(timeout);
            timeout = setTimeout(() => func.apply(this, args), wait);
        };
    }
    
    /**
     * Throttle une fonction
     */
    throttle(func, limit) {
        let inThrottle;
        return (...args) => {
            if (!inThrottle) {
                func.apply(this, args);
                inThrottle = true;
                setTimeout(() => inThrottle = false, limit);
            }
        };
    }
    
    /**
     * Échappe le HTML pour éviter les injections XSS
     */
    escapeHtml(text) {
        if (!text) return '';
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }
    
    /**
     * Extrait les données d'un formulaire
     */
    getFormData(form) {
        if (typeof form === 'string') {
            form = this.container.querySelector(form);
        }
        
        if (!form) return {};
        
        const formData = new FormData(form);
        const data = {};
        
        for (const [key, value] of formData.entries()) {
            // Gérer les checkboxes multiples
            if (data[key]) {
                if (!Array.isArray(data[key])) {
                    data[key] = [data[key]];
                }
                data[key].push(value);
            } else {
                data[key] = value;
            }
        }
        
        // Convertir les checkboxes non cochées
        form.querySelectorAll('input[type="checkbox"]').forEach(cb => {
            if (!formData.has(cb.name)) {
                data[cb.name] = false;
            } else if (data[cb.name] === 'on') {
                data[cb.name] = true;
            }
        });
        
        return data;
    }
    
    /**
     * Obtient un élément dans la section
     */
    $(selector) {
        return this.container.querySelector(selector);
    }
    
    /**
     * Obtient tous les éléments matchant le sélecteur
     */
    $$(selector) {
        return this.container.querySelectorAll(selector);
    }
}

// Export global
window.SectionBase = SectionBase;

// Export ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = SectionBase;
}
