/**
 * API Client optimisé pour Dashboard SwiftFox
 * - Batch requests pour réduire le nombre d'appels
 * - Cache intelligent avec TTL
 * - Retry automatique avec backoff
 * - Debounce pour éviter les appels redondants
 */

class DashboardAPI {
    constructor(options = {}) {
        this.baseUrl = options.baseUrl || '';
        this.cache = new Map();
        this.cacheConfig = {
            metrics: 30000,      // 30s
            profiles: 60000,    // 1min
            configs: 60000,     // 1min
            addons: 120000,     // 2min
            system: 30000,      // 30s
            urls: 60000,        // 1min
            default: 15000      // 15s par défaut
        };
        this.pendingRequests = new Map();
        this.batchQueue = [];
        this.batchTimeout = null;
        this.batchDelay = 50; // ms
        this.maxRetries = 3;
        this.retryDelay = 1000;
    }
    
    /**
     * Obtenir le TTL pour un endpoint
     */
    getCacheTTL(endpoint) {
        for (const [key, ttl] of Object.entries(this.cacheConfig)) {
            if (endpoint.includes(key)) {
                return ttl;
            }
        }
        return this.cacheConfig.default;
    }
    
    /**
     * Vérifier si une entrée cache est valide
     */
    isCacheValid(cacheEntry) {
        if (!cacheEntry) return false;
        return Date.now() - cacheEntry.timestamp < cacheEntry.ttl;
    }
    
    /**
     * Obtenir depuis le cache
     */
    getFromCache(key) {
        const entry = this.cache.get(key);
        if (this.isCacheValid(entry)) {
            return entry.data;
        }
        this.cache.delete(key);
        return null;
    }
    
    /**
     * Stocker dans le cache
     */
    setCache(key, data, ttl) {
        this.cache.set(key, {
            data,
            timestamp: Date.now(),
            ttl: ttl || this.getCacheTTL(key)
        });
    }
    
    /**
     * Invalider le cache pour un pattern
     */
    invalidateCache(pattern = null) {
        if (!pattern) {
            this.cache.clear();
            return;
        }
        
        for (const key of this.cache.keys()) {
            if (key.includes(pattern)) {
                this.cache.delete(key);
            }
        }
    }
    
    /**
     * Faire une requête GET avec cache et déduplication
     */
    async get(endpoint, options = {}) {
        const cacheKey = `GET:${endpoint}`;
        const { skipCache = false, cacheTTL = null } = options;
        
        // Vérifier le cache
        if (!skipCache) {
            const cached = this.getFromCache(cacheKey);
            if (cached !== null) {
                return cached;
            }
        }
        
        // Déduplication : si une requête identique est en cours, attendre son résultat
        if (this.pendingRequests.has(cacheKey)) {
            return this.pendingRequests.get(cacheKey);
        }
        
        // Créer la promesse de requête
        const requestPromise = this.fetchWithRetry(`${this.baseUrl}${endpoint}`, {
            method: 'GET',
            headers: { 'Content-Type': 'application/json' }
        }).then(data => {
            this.setCache(cacheKey, data, cacheTTL);
            this.pendingRequests.delete(cacheKey);
            return data;
        }).catch(error => {
            this.pendingRequests.delete(cacheKey);
            throw error;
        });
        
        this.pendingRequests.set(cacheKey, requestPromise);
        return requestPromise;
    }
    
    /**
     * Faire une requête POST
     */
    async post(endpoint, data, options = {}) {
        const headers = { 'Content-Type': 'application/json' };
        if (window._csrfToken) {
            headers['X-CSRF-Token'] = window._csrfToken;
        }
        const response = await this.fetchWithRetry(`${this.baseUrl}${endpoint}`, {
            method: 'POST',
            headers,
            body: JSON.stringify(data)
        });
        
        // Invalider le cache lié
        if (options.invalidateCache) {
            this.invalidateCache(options.invalidateCache);
        }
        
        return response;
    }
    
    /**
     * Faire une requête PUT
     */
    async put(endpoint, data, options = {}) {
        const headers = { 'Content-Type': 'application/json' };
        if (window._csrfToken) {
            headers['X-CSRF-Token'] = window._csrfToken;
        }
        const response = await this.fetchWithRetry(`${this.baseUrl}${endpoint}`, {
            method: 'PUT',
            headers,
            body: JSON.stringify(data)
        });
        
        if (options.invalidateCache) {
            this.invalidateCache(options.invalidateCache);
        }
        
        return response;
    }
    
    /**
     * Faire une requête DELETE
     */
    async delete(endpoint, options = {}) {
        const headers = { 'Content-Type': 'application/json' };
        if (window._csrfToken) {
            headers['X-CSRF-Token'] = window._csrfToken;
        }
        const response = await this.fetchWithRetry(`${this.baseUrl}${endpoint}`, {
            method: 'DELETE',
            headers,
        });
        
        if (options.invalidateCache) {
            this.invalidateCache(options.invalidateCache);
        }
        
        return response;
    }
    
    /**
     * Récupère le CSRF token si absent
     */
    async ensureCsrfToken() {
        if (window._csrfToken) return;
        try {
            const resp = await fetch('/api/csrf-token?_t=' + Date.now(), { cache: 'no-store' });
            const data = await resp.json();
            window._csrfToken = data.token;
        } catch (_) { /* ignore */ }
    }

    /**
     * Fetch avec retry automatique et backoff exponentiel
     */
    async fetchWithRetry(url, options, attempt = 1) {
        try {
            // Auto-fetch CSRF token for state-changing requests
            if (options.method && options.method !== 'GET' && !window._csrfToken) {
                await this.ensureCsrfToken();
                if (window._csrfToken && options.headers) {
                    options.headers['X-CSRF-Token'] = window._csrfToken;
                }
            }

            const response = await fetch(url, options);

            // Gérer l'expiration CSRF silencieusement
            if (response.status === 403 && options.method !== 'GET') {
                try {
                    const cloned = response.clone();
                    const errBody = await cloned.json();
                    if (errBody && errBody.error === "CSRF token invalid") {
                        console.warn("CSRF token expiré, on en demande un nouveau...");
                        window._csrfToken = null;
                        await this.ensureCsrfToken();
                        if (window._csrfToken && options.headers) {
                            options.headers['X-CSRF-Token'] = window._csrfToken;
                        }
                        // On re-tente la requête initiale 1 fois
                        return await fetch(url, options).then(res => this._handleResponse(res));
                    }
                } catch (_) { /* ignore */ }
            }

            return await this._handleResponse(response);
        } catch (error) {
            if (attempt < this.maxRetries && this.isRetryable(error)) {
                const delay = this.retryDelay * Math.pow(2, attempt - 1);
                await this.sleep(delay);
                return this.fetchWithRetry(url, options, attempt + 1);
            }
            throw error;
        }
    }

    async _handleResponse(response) {
        if (!response.ok) {
            // Try to extract error message from JSON body
            let errorMsg = `HTTP ${response.status}: ${response.statusText}`;
            try {
                const errorBody = await response.json();
                if (errorBody && errorBody.error) {
                    errorMsg = errorBody.error;
                }
            } catch (_) { /* body not JSON, use default message */ }
            throw new Error(errorMsg);
        }

        const contentType = response.headers.get('content-type');
        if (contentType?.includes('application/json')) {
            return await response.json();
        }
        return await response.text();
    }
    
    /**
     * Vérifier si une erreur est récupérable
     */
    isRetryable(error) {
        // Retry sur erreurs réseau ou 5xx uniquement
        const msg = error.message || '';
        if (error.name === 'TypeError' && msg.includes('fetch')) return true; // Network error
        if (msg.startsWith('HTTP 5')) return true;
        if (msg.startsWith('HTTP 429')) return true; // Rate limit
        return false;
    }
    
    /**
     * Sleep helper
     */
    sleep(ms) {
        return new Promise(resolve => setTimeout(resolve, ms));
    }
    
    /**
     * BATCH REQUEST - Charger plusieurs endpoints en une seule requête
     * Réduit drastiquement le nombre d'appels réseau
     */
    async batch(endpoints) {
        // Vérifier le cache pour chaque endpoint
        const results = {};
        const uncached = [];
        
        for (const endpoint of endpoints) {
            const cached = this.getFromCache(`GET:${endpoint}`);
            if (cached !== null) {
                results[endpoint] = cached;
            } else {
                uncached.push(endpoint);
            }
        }
        
        // Si tout est en cache, retourner directement
        if (uncached.length === 0) {
            return results;
        }
        
        // Appeler le batch endpoint
        try {
            const batchResponse = await this.post('/api/batch', { endpoints: uncached });
            
            // Stocker en cache et fusionner
            for (const [endpoint, data] of Object.entries(batchResponse.results || {})) {
                this.setCache(`GET:${endpoint}`, data);
                results[endpoint] = data;
            }
            
        } catch (error) {
            // Fallback : appeler chaque endpoint individuellement
            console.warn('[API] Batch failed, falling back to individual requests');
            const promises = uncached.map(async endpoint => {
                try {
                    results[endpoint] = await this.get(endpoint);
                } catch (e) {
                    results[endpoint] = { error: e.message };
                }
            });
            await Promise.all(promises);
        }
        
        return results;
    }
    
    /**
     * Charger toutes les données initiales du dashboard en une seule requête
     */
    async loadInitialData() {
        const endpoints = [
            '/api/metrics',
            '/api/profiles',
            '/api/configs',
            '/api/addons',
            '/api/urls',
            '/api/system/info'
        ];
        
        return this.batch(endpoints);
    }
    
    /**
     * Rafraîchir les métriques (utilisé par auto-refresh)
     */
    async refreshMetrics() {
        this.invalidateCache('metrics');
        return this.get('/api/metrics', { skipCache: true });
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
     * Obtenir les statistiques du cache
     */
    getCacheStats() {
        let validCount = 0;
        let expiredCount = 0;
        let totalSize = 0;
        
        for (const [key, entry] of this.cache.entries()) {
            if (this.isCacheValid(entry)) {
                validCount++;
            } else {
                expiredCount++;
            }
            totalSize += JSON.stringify(entry.data).length;
        }
        
        return {
            total: this.cache.size,
            valid: validCount,
            expired: expiredCount,
            sizeBytes: totalSize,
            sizeKB: Math.round(totalSize / 1024 * 100) / 100
        };
    }
    
    /**
     * Nettoyer le cache expiré
     */
    cleanExpiredCache() {
        for (const [key, entry] of this.cache.entries()) {
            if (!this.isCacheValid(entry)) {
                this.cache.delete(key);
            }
        }
    }
}

// Instance globale
window.dashboardAPI = new DashboardAPI();

// Nettoyage périodique du cache (toutes les 5 minutes)
setInterval(() => {
    window.dashboardAPI.cleanExpiredCache();
}, 5 * 60 * 1000);

// Export pour modules ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = DashboardAPI;
}
