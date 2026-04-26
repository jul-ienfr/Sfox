/**
 * WebSocket Client pour Dashboard SwiftFox
 * Gère les connexions temps réel pour logs, checkouts, et notifications
 */

class DashboardWebSocket {
    constructor(options = {}) {
        this.baseUrl = options.baseUrl || `ws://${window.location.host}`;
        this.reconnectInterval = options.reconnectInterval || 3000;
        this.maxReconnectAttempts = options.maxReconnectAttempts || 10;
        this.connections = {};
        this.listeners = {};
        this.reconnectAttempts = {};
        this.messageQueue = {};
        this.isOnline = navigator.onLine;
        
        // Écouter les changements de connexion
        window.addEventListener('online', () => this.handleOnline());
        window.addEventListener('offline', () => this.handleOffline());
    }
    
    /**
     * Établir une connexion WebSocket
     * @param {string} channel - Nom du canal (logs, checkout, notifications)
     * @param {object} options - Options de connexion
     */
    connect(channel, options = {}) {
        if (this.connections[channel]?.readyState === WebSocket.OPEN) {
            console.log(`[WS] Déjà connecté à ${channel}`);
            return Promise.resolve(this.connections[channel]);
        }
        
        return new Promise((resolve, reject) => {
            const url = `${this.baseUrl}/ws/${channel}`;
            console.log(`[WS] Connexion à ${url}...`);
            
            try {
                const ws = new WebSocket(url);
                this.connections[channel] = ws;
                this.reconnectAttempts[channel] = 0;
                this.messageQueue[channel] = [];
                
                ws.onopen = () => {
                    console.log(`[WS] Connecté à ${channel}`);
                    this.reconnectAttempts[channel] = 0;
                    
                    // Envoyer les messages en attente
                    while (this.messageQueue[channel].length > 0) {
                        const msg = this.messageQueue[channel].shift();
                        ws.send(JSON.stringify(msg));
                    }
                    
                    this.emit(channel, 'connected', { channel });
                    resolve(ws);
                };
                
                ws.onmessage = (event) => {
                    try {
                        const data = JSON.parse(event.data);
                        this.emit(channel, 'message', data);
                        
                        // Émettre aussi par type de message
                        if (data.type) {
                            this.emit(channel, data.type, data);
                        }
                    } catch (e) {
                        this.emit(channel, 'message', { raw: event.data });
                    }
                };
                
                ws.onerror = (error) => {
                    console.error(`[WS] Erreur ${channel}:`, error);
                    this.emit(channel, 'error', error);
                };
                
                ws.onclose = (event) => {
                    console.log(`[WS] Déconnecté de ${channel} (code: ${event.code})`);
                    this.emit(channel, 'disconnected', { code: event.code, reason: event.reason });
                    
                    // Reconnexion automatique si pas fermé volontairement
                    if (event.code !== 1000 && this.isOnline) {
                        this.scheduleReconnect(channel, options);
                    }
                };
                
            } catch (error) {
                console.error(`[WS] Erreur création ${channel}:`, error);
                reject(error);
            }
        });
    }
    
    /**
     * Planifier une reconnexion
     */
    scheduleReconnect(channel, options) {
        if (this.reconnectAttempts[channel] >= this.maxReconnectAttempts) {
            console.log(`[WS] Max tentatives atteint pour ${channel}`);
            this.emit(channel, 'max_reconnect', { channel });
            return;
        }
        
        this.reconnectAttempts[channel]++;
        const delay = this.reconnectInterval * Math.pow(1.5, this.reconnectAttempts[channel] - 1);
        
        console.log(`[WS] Reconnexion ${channel} dans ${delay}ms (tentative ${this.reconnectAttempts[channel]})`);
        
        setTimeout(() => {
            if (this.isOnline) {
                this.connect(channel, options);
            }
        }, delay);
    }
    
    /**
     * Fermer une connexion
     */
    disconnect(channel) {
        const ws = this.connections[channel];
        if (ws) {
            ws.close(1000, 'Client disconnect');
            delete this.connections[channel];
        }
    }
    
    /**
     * Fermer toutes les connexions
     */
    disconnectAll() {
        Object.keys(this.connections).forEach(channel => {
            this.disconnect(channel);
        });
    }
    
    /**
     * Envoyer un message
     */
    send(channel, data) {
        const ws = this.connections[channel];
        if (ws?.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify(data));
            return true;
        } else {
            // Mettre en file d'attente si pas connecté
            if (!this.messageQueue[channel]) {
                this.messageQueue[channel] = [];
            }
            this.messageQueue[channel].push(data);
            return false;
        }
    }
    
    /**
     * S'abonner à un événement
     */
    on(channel, event, callback) {
        const key = `${channel}:${event}`;
        if (!this.listeners[key]) {
            this.listeners[key] = [];
        }
        this.listeners[key].push(callback);
        
        return () => this.off(channel, event, callback);
    }
    
    /**
     * Se désabonner d'un événement
     */
    off(channel, event, callback) {
        const key = `${channel}:${event}`;
        if (this.listeners[key]) {
            this.listeners[key] = this.listeners[key].filter(cb => cb !== callback);
        }
    }
    
    /**
     * Émettre un événement
     */
    emit(channel, event, data) {
        const key = `${channel}:${event}`;
        if (this.listeners[key]) {
            this.listeners[key].forEach(callback => {
                try {
                    callback(data);
                } catch (e) {
                    console.error(`[WS] Erreur listener ${key}:`, e);
                }
            });
        }
        
        // Émettre aussi sur le canal global
        const globalKey = `*:${event}`;
        if (this.listeners[globalKey]) {
            this.listeners[globalKey].forEach(callback => {
                try {
                    callback({ channel, ...data });
                } catch (e) {
                    console.error(`[WS] Erreur listener global ${event}:`, e);
                }
            });
        }
    }
    
    /**
     * Gérer le retour en ligne
     */
    handleOnline() {
        this.isOnline = true;
        console.log('[WS] Retour en ligne, reconnexion...');
        
        Object.keys(this.connections).forEach(channel => {
            if (this.connections[channel]?.readyState !== WebSocket.OPEN) {
                this.connect(channel);
            }
        });
    }
    
    /**
     * Gérer la perte de connexion
     */
    handleOffline() {
        this.isOnline = false;
        console.log('[WS] Hors ligne');
    }
    
    /**
     * Vérifier si connecté à un canal
     */
    isConnected(channel) {
        return this.connections[channel]?.readyState === WebSocket.OPEN;
    }
    
    /**
     * Obtenir le statut de toutes les connexions
     */
    getStatus() {
        const status = {};
        Object.keys(this.connections).forEach(channel => {
            const ws = this.connections[channel];
            status[channel] = {
                state: ws?.readyState,
                stateName: ['CONNECTING', 'OPEN', 'CLOSING', 'CLOSED'][ws?.readyState] || 'UNKNOWN',
                reconnectAttempts: this.reconnectAttempts[channel] || 0,
                queuedMessages: this.messageQueue[channel]?.length || 0
            };
        });
        return status;
    }
}

// Export pour le navigateur
window.DashboardWebSocket = DashboardWebSocket;

// Instance globale
window.dashboardWS = new DashboardWebSocket();

// Export pour modules ES6
if (typeof module !== 'undefined' && module.exports) {
    module.exports = DashboardWebSocket;
}
