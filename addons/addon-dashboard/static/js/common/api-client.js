/**
 * ApiClient - Wrapper fetch unifié pour les appels API du dashboard
 * 
 * Fonctionnalités:
 * - Requêtes GET, POST, PUT, DELETE standardisées
 * - Gestion d'erreurs centralisée
 * - Support du cache optionnel (mémoire)
 * - Debouncing pour éviter les appels multiples
 * - Timeout configurable
 * - Headers par défaut (Content-Type: application/json)
 * 
 * Usage:
 *   // Via l'instance globale
 *   const data = await window.dashboardAPI.get('/api/users');
 *   await window.dashboardAPI.post('/api/users', { name: 'John' });
 *   
 *   // Avec options
 *   const cached = await window.dashboardAPI.get('/api/config', { cache: true, cacheTTL: 60000 });
 *   await window.dashboardAPI.post('/api/action', data, { timeout: 10000 });
 */

class ApiClient {
    /**
     * @param {object} options - Options de configuration
     * @param {string} options.baseUrl - URL de base pour les requêtes
     * @param {number} options.timeout - Timeout par défaut (ms)
     * @param {object} options.defaultHeaders - Headers par défaut
     * @param {boolean} options.enableCache - Activer le cache par défaut
     * @param {number} options.defaultCacheTTL - TTL du cache par défaut (ms)
     * @param {number} options.debounceDelay - Délai de debounce par défaut (ms)
     */
    constructor(options = {}) {
        this.baseUrl = options.baseUrl ?? '';
        this.timeout = options.timeout ?? 30000;
        this.defaultHeaders = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            ...options.defaultHeaders
        };
        this.enableCache = options.enableCache ?? false;
        this.defaultCacheTTL = options.defaultCacheTTL ?? 60000; // 1 minute
        this.debounceDelay = options.debounceDelay ?? 300;
        
        // Cache en mémoire
        this._cache = new Map();
        
        // Requêtes en cours (pour éviter les doublons)
        this._pendingRequests = new Map();
        
        // Debounce timers
        this._debounceTimers = new Map();
        
        // Intercepteurs
        this._requestInterceptors = [];
        this._responseInterceptors = [];
        this._errorInterceptors = [];
    }
    
    // ========== Configuration ==========
    
    /**
     * Configure les options de l'instance
     * @param {object} options - Nouvelles options
     */
    configure(options) {
        if (options.baseUrl !== undefined) this.baseUrl = options.baseUrl;
        if (options.timeout !== undefined) this.timeout = options.timeout;
        if (options.enableCache !== undefined) this.enableCache = options.enableCache;
        if (options.defaultCacheTTL !== undefined) this.defaultCacheTTL = options.defaultCacheTTL;
        if (options.debounceDelay !== undefined) this.debounceDelay = options.debounceDelay;
        
        if (options.defaultHeaders) {
            this.defaultHeaders = { ...this.defaultHeaders, ...options.defaultHeaders };
        }
        
        return this;
    }
    
    /**
     * Ajoute un header par défaut
     * @param {string} name - Nom du header
     * @param {string} value - Valeur du header
     */
    setHeader(name, value) {
        this.defaultHeaders[name] = value;
        return this;
    }
    
    /**
     * Supprime un header par défaut
     * @param {string} name - Nom du header
     */
    removeHeader(name) {
        delete this.defaultHeaders[name];
        return this;
    }
    
    // ========== Intercepteurs ==========
    
    /**
     * Ajoute un intercepteur de requête
     * @param {function} interceptor - Fonction (config) => config
     */
    addRequestInterceptor(interceptor) {
        this._requestInterceptors.push(interceptor);
        return () => {
            const index = this._requestInterceptors.indexOf(interceptor);
            if (index > -1) this._requestInterceptors.splice(index, 1);
        };
    }
    
    /**
     * Ajoute un intercepteur de réponse
     * @param {function} interceptor - Fonction (response, data) => data
     */
    addResponseInterceptor(interceptor) {
        this._responseInterceptors.push(interceptor);
        return () => {
            const index = this._responseInterceptors.indexOf(interceptor);
            if (index > -1) this._responseInterceptors.splice(index, 1);
        };
    }
    
    /**
     * Ajoute un intercepteur d'erreur
     * @param {function} interceptor - Fonction (error) => throw error | return data
     */
    addErrorInterceptor(interceptor) {
        this._errorInterceptors.push(interceptor);
        return () => {
            const index = this._errorInterceptors.indexOf(interceptor);
            if (index > -1) this._errorInterceptors.splice(index, 1);
        };
    }
    
    // ========== Méthodes HTTP ==========
    
    /**
     * Requête GET
     * @param {string} url - URL de l'endpoint
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    async get(url, options = {}) {
        return this._request('GET', url, null, options);
    }
    
    /**
     * Requête POST
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    async post(url, data, options = {}) {
        return this._request('POST', url, data, options);
    }
    
    /**
     * Requête PUT
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    async put(url, data, options = {}) {
        return this._request('PUT', url, data, options);
    }
    
    /**
     * Requête PATCH
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    async patch(url, data, options = {}) {
        return this._request('PATCH', url, data, options);
    }
    
    /**
     * Requête DELETE
     * @param {string} url - URL de l'endpoint
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    async delete(url, options = {}) {
        return this._request('DELETE', url, null, options);
    }
    
    // ========== Méthodes avec debounce ==========
    
    /**
     * GET avec debounce (évite les appels multiples rapides)
     * @param {string} url - URL de l'endpoint
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    getDebounced(url, options = {}) {
        return this._debouncedRequest('GET', url, null, options);
    }
    
    /**
     * POST avec debounce
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    postDebounced(url, data, options = {}) {
        return this._debouncedRequest('POST', url, data, options);
    }
    
    // ========== Cache ==========
    
    /**
     * Vide tout le cache
     */
    clearCache() {
        this._cache.clear();
    }
    
    /**
     * Vide le cache pour une URL spécifique
     * @param {string} url - URL à invalider
     */
    invalidateCache(url) {
        const fullUrl = this._buildUrl(url);
        this._cache.delete(fullUrl);
    }
    
    /**
     * Vide le cache correspondant à un pattern
     * @param {string|RegExp} pattern - Pattern à matcher
     */
    invalidateCachePattern(pattern) {
        const regex = pattern instanceof RegExp ? pattern : new RegExp(pattern);
        for (const key of this._cache.keys()) {
            if (regex.test(key)) {
                this._cache.delete(key);
            }
        }
    }
    
    /**
     * Précharge une URL dans le cache
     * @param {string} url - URL à précharger
     * @param {object} options - Options
     */
    async preload(url, options = {}) {
        return this.get(url, { ...options, cache: true });
    }
    
    // ========== Méthodes internes ==========
    
    /**
     * Construit l'URL complète
     * @private
     */
    _buildUrl(url) {
        if (url.startsWith('http://') || url.startsWith('https://')) {
            return url;
        }
        return `${this.baseUrl}${url}`;
    }
    
    /**
     * Génère une clé de cache unique
     * @private
     */
    _getCacheKey(method, url, data) {
        const dataHash = data ? JSON.stringify(data) : '';
        return `${method}:${url}:${dataHash}`;
    }
    
    /**
     * Vérifie si une entrée de cache est valide
     * @private
     */
    _isCacheValid(entry) {
        return entry && Date.now() < entry.expiresAt;
    }
    
    /**
     * Exécute la requête principale
     * @private
     */
    async _request(method, url, data, options = {}) {
        const fullUrl = this._buildUrl(url);
        const cacheKey = this._getCacheKey(method, fullUrl, data);
        
        // Vérifier le cache (uniquement pour GET par défaut)
        const useCache = options.cache ?? (this.enableCache && method === 'GET');
        if (useCache) {
            const cached = this._cache.get(cacheKey);
            if (this._isCacheValid(cached)) {
                return cached.data;
            }
        }
        
        // Éviter les requêtes en double
        if (options.dedupe !== false) {
            const pending = this._pendingRequests.get(cacheKey);
            if (pending) {
                return pending;
            }
        }
        
        // Préparer la configuration
        let config = {
            method,
            url: fullUrl,
            headers: { ...this.defaultHeaders, ...options.headers },
            timeout: options.timeout ?? this.timeout,
            signal: options.signal
        };
        
        // Ajouter le body si nécessaire
        if (data !== null && data !== undefined) {
            if (data instanceof FormData) {
                // Ne pas définir Content-Type pour FormData (le navigateur le fait)
                delete config.headers['Content-Type'];
                config.body = data;
            } else {
                config.body = JSON.stringify(data);
            }
        }
        
        // Appliquer les intercepteurs de requête
        for (const interceptor of this._requestInterceptors) {
            config = await interceptor(config);
        }
        
        // Créer la promesse de requête
        const requestPromise = this._executeRequest(config, cacheKey, useCache, options);
        
        // Stocker la requête en cours
        this._pendingRequests.set(cacheKey, requestPromise);
        
        try {
            return await requestPromise;
        } finally {
            this._pendingRequests.delete(cacheKey);
        }
    }
    
    /**
     * Exécute la requête fetch avec timeout
     * @private
     */
    async _executeRequest(config, cacheKey, useCache, options) {
        const { url, timeout, ...fetchOptions } = config;
        
        // Créer un AbortController pour le timeout
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), timeout);
        
        // Combiner avec un signal existant si présent
        if (fetchOptions.signal) {
            fetchOptions.signal.addEventListener('abort', () => controller.abort());
        }
        fetchOptions.signal = controller.signal;
        
        try {
            const response = await fetch(url, fetchOptions);
            clearTimeout(timeoutId);
            
            // Parser la réponse
            let responseData;
            const contentType = response.headers.get('content-type');
            
            if (contentType?.includes('application/json')) {
                responseData = await response.json();
            } else if (contentType?.includes('text/')) {
                responseData = await response.text();
            } else {
                // Essayer JSON, sinon blob
                try {
                    responseData = await response.json();
                } catch {
                    responseData = await response.blob();
                }
            }
            
            // Gérer les erreurs HTTP
            if (!response.ok) {
                const error = new ApiError(
                    responseData?.error || responseData?.message || `HTTP ${response.status}`,
                    response.status,
                    responseData
                );
                throw error;
            }
            
            // Appliquer les intercepteurs de réponse
            for (const interceptor of this._responseInterceptors) {
                responseData = await interceptor(response, responseData);
            }
            
            // Mettre en cache si demandé
            if (useCache) {
                const ttl = options.cacheTTL ?? this.defaultCacheTTL;
                this._cache.set(cacheKey, {
                    data: responseData,
                    expiresAt: Date.now() + ttl
                });
            }
            
            return responseData;
            
        } catch (error) {
            clearTimeout(timeoutId);
            
            // Gérer l'abort/timeout
            if (error.name === 'AbortError') {
                const timeoutError = new ApiError(
                    'La requête a expiré (timeout)',
                    0,
                    null,
                    'TIMEOUT'
                );
                throw await this._handleError(timeoutError);
            }
            
            // Gérer les erreurs réseau
            if (error instanceof TypeError && error.message.includes('fetch')) {
                const networkError = new ApiError(
                    'Erreur de connexion réseau',
                    0,
                    null,
                    'NETWORK_ERROR'
                );
                throw await this._handleError(networkError);
            }
            
            throw await this._handleError(error);
        }
    }
    
    /**
     * Gère les erreurs via les intercepteurs
     * @private
     */
    async _handleError(error) {
        let handledError = error;
        
        for (const interceptor of this._errorInterceptors) {
            try {
                const result = await interceptor(handledError);
                // Si l'intercepteur retourne une valeur, on l'utilise comme résultat
                if (result !== undefined) {
                    return result;
                }
            } catch (e) {
                handledError = e;
            }
        }
        
        // Logger l'erreur en console
        console.error('[ApiClient]', handledError.message, handledError);
        
        return handledError;
    }
    
    /**
     * Requête avec debounce
     * @private
     */
    _debouncedRequest(method, url, data, options = {}) {
        const delay = options.debounceDelay ?? this.debounceDelay;
        const key = this._getCacheKey(method, url, data);
        
        return new Promise((resolve, reject) => {
            // Annuler le timer précédent
            const existingTimer = this._debounceTimers.get(key);
            if (existingTimer) {
                clearTimeout(existingTimer.timerId);
                existingTimer.reject(new ApiError('Requête annulée (debounce)', 0, null, 'DEBOUNCED'));
            }
            
            // Créer un nouveau timer
            const timerId = setTimeout(async () => {
                this._debounceTimers.delete(key);
                try {
                    const result = await this._request(method, url, data, options);
                    resolve(result);
                } catch (error) {
                    reject(error);
                }
            }, delay);
            
            this._debounceTimers.set(key, { timerId, reject });
        });
    }
    
    // ========== Utilitaires ==========
    
    /**
     * Construit une URL avec des paramètres de query string
     * @param {string} url - URL de base
     * @param {object} params - Paramètres à ajouter
     * @returns {string} URL complète
     */
    buildUrl(url, params) {
        if (!params || Object.keys(params).length === 0) {
            return url;
        }
        
        const queryString = Object.entries(params)
            .filter(([, value]) => value !== undefined && value !== null)
            .map(([key, value]) => {
                if (Array.isArray(value)) {
                    return value.map(v => `${encodeURIComponent(key)}=${encodeURIComponent(v)}`).join('&');
                }
                return `${encodeURIComponent(key)}=${encodeURIComponent(value)}`;
            })
            .join('&');
        
        const separator = url.includes('?') ? '&' : '?';
        return `${url}${separator}${queryString}`;
    }
    
    /**
     * Télécharge un fichier
     * @param {string} url - URL du fichier
     * @param {string} filename - Nom du fichier à sauvegarder
     */
    async download(url, filename) {
        const fullUrl = this._buildUrl(url);
        const response = await fetch(fullUrl, {
            headers: this.defaultHeaders
        });
        
        if (!response.ok) {
            throw new ApiError(`Erreur de téléchargement: HTTP ${response.status}`, response.status);
        }
        
        const blob = await response.blob();
        const objectUrl = URL.createObjectURL(blob);
        
        const link = document.createElement('a');
        link.href = objectUrl;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        
        URL.revokeObjectURL(objectUrl);
    }
    
    /**
     * Upload un fichier
     * @param {string} url - URL d'upload
     * @param {File|Blob} file - Fichier à uploader
     * @param {object} options - Options supplémentaires
     * @returns {Promise<any>} Réponse du serveur
     */
    async upload(url, file, options = {}) {
        const formData = new FormData();
        formData.append(options.fieldName ?? 'file', file, file.name);
        
        // Ajouter des champs supplémentaires
        if (options.fields) {
            for (const [key, value] of Object.entries(options.fields)) {
                formData.append(key, value);
            }
        }
        
        return this.post(url, formData, {
            ...options,
            headers: {
                // Ne pas inclure Content-Type, il sera automatiquement défini avec boundary
                ...options.headers
            }
        });
    }
}


/**
 * Classe d'erreur personnalisée pour les erreurs API
 */
class ApiError extends Error {
    /**
     * @param {string} message - Message d'erreur
     * @param {number} status - Code HTTP
     * @param {any} data - Données de réponse
     * @param {string} code - Code d'erreur interne
     */
    constructor(message, status = 0, data = null, code = null) {
        super(message);
        this.name = 'ApiError';
        this.status = status;
        this.data = data;
        this.code = code ?? this._getCodeFromStatus(status);
    }
    
    /**
     * Détermine le code d'erreur à partir du status HTTP
     * @private
     */
    _getCodeFromStatus(status) {
        if (status === 0) return 'NETWORK_ERROR';
        if (status === 400) return 'BAD_REQUEST';
        if (status === 401) return 'UNAUTHORIZED';
        if (status === 403) return 'FORBIDDEN';
        if (status === 404) return 'NOT_FOUND';
        if (status === 409) return 'CONFLICT';
        if (status === 422) return 'VALIDATION_ERROR';
        if (status === 429) return 'RATE_LIMITED';
        if (status >= 500) return 'SERVER_ERROR';
        return 'UNKNOWN_ERROR';
    }
    
    /**
     * Vérifie si l'erreur est une erreur réseau
     */
    isNetworkError() {
        return this.code === 'NETWORK_ERROR' || this.code === 'TIMEOUT';
    }
    
    /**
     * Vérifie si l'erreur est une erreur d'authentification
     */
    isAuthError() {
        return this.code === 'UNAUTHORIZED' || this.code === 'FORBIDDEN';
    }
    
    /**
     * Vérifie si l'erreur est une erreur serveur
     */
    isServerError() {
        return this.status >= 500;
    }
    
    /**
     * Vérifie si la requête peut être réessayée
     */
    isRetryable() {
        return this.isNetworkError() || this.isServerError() || this.code === 'RATE_LIMITED';
    }
}


// ========== Instance globale ==========

/**
 * Instance globale du client API
 * @type {ApiClient}
 */
const dashboardAPI = new ApiClient({
    timeout: 30000,
    enableCache: false,
    defaultCacheTTL: 60000,
    debounceDelay: 300
});

// Fonctions raccourcies pour accès direct
const api = {
    /**
     * GET request
     * @param {string} url - URL de l'endpoint
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    get: (url, options) => dashboardAPI.get(url, options),
    
    /**
     * POST request
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    post: (url, data, options) => dashboardAPI.post(url, data, options),
    
    /**
     * PUT request
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    put: (url, data, options) => dashboardAPI.put(url, data, options),
    
    /**
     * DELETE request
     * @param {string} url - URL de l'endpoint
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    delete: (url, options) => dashboardAPI.delete(url, options),
    
    /**
     * PATCH request
     * @param {string} url - URL de l'endpoint
     * @param {any} data - Données à envoyer
     * @param {object} options - Options de la requête
     * @returns {Promise<any>} Données de la réponse
     */
    patch: (url, data, options) => dashboardAPI.patch(url, data, options)
};


// ========== Exports ==========

// Export global
window.dashboardAPI = dashboardAPI;
window.ApiClient = ApiClient;
window.ApiError = ApiError;
window.api = api;

// Export ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = { ApiClient, ApiError, dashboardAPI, api };
}
