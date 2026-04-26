/**
 * Service Worker pour Dashboard SwiftFox
 * Permet le mode offline, le caching intelligent, et les notifications push.
 */

const CACHE_NAME = 'SwiftFox-dashboard-v2.2';
const STATIC_CACHE = 'SwiftFox-static-v2.2';
const API_CACHE = 'SwiftFox-api-v2.2';

// Ressources statiques à mettre en cache immédiatement
const STATIC_ASSETS = [
    '/dashboard',
    '/static/css/main.css',
    '/static/css/navigation.css',
    '/static/css/profiles.css',
    '/static/css/json-editor.css',
    '/static/css/log-viewer.css',
    '/static/css/sandbox.css',
    '/static/js/app.js',
    '/static/js/i18n.js',
    '/static/js/charts.js',
    '/static/js/json-editor.js',
    '/static/js/log-viewer.js',
    '/static/js/api-client.js',
    '/static/js/websocket-client.js',
    '/static/js/tabs/profiles-tab.js',
    '/static/js/addon-loader.js',
    '/static/manifest.json'
];

// Endpoints API à cacher (avec stratégie stale-while-revalidate)
const CACHEABLE_API = [
    '/api/profiles',
    '/api/configs',
    '/api/addons',
    '/api/urls',
    '/api/system/info'
];

// Endpoints API à ne jamais cacher
const NO_CACHE_API = [
    '/api/metrics',
    '/api/checkout',
    '/api/logs',
    '/api/batch'
];

/**
 * Installation du Service Worker
 */
self.addEventListener('install', event => {
    console.log('[SW] Installing Service Worker...');
    
    event.waitUntil(
        caches.open(STATIC_CACHE)
            .then(cache => {
                console.log('[SW] Caching static assets');
                return cache.addAll(STATIC_ASSETS);
            })
            .then(() => {
                console.log('[SW] Static assets cached');
                return self.skipWaiting();
            })
            .catch(error => {
                console.error('[SW] Cache failed:', error);
            })
    );
});

/**
 * Activation du Service Worker
 */
self.addEventListener('activate', event => {
    console.log('[SW] Activating Service Worker...');
    
    event.waitUntil(
        caches.keys().then(cacheNames => {
            return Promise.all(
                cacheNames
                    .filter(name => name !== STATIC_CACHE && name !== API_CACHE)
                    .map(name => {
                        console.log('[SW] Deleting old cache:', name);
                        return caches.delete(name);
                    })
            );
        }).then(() => {
            console.log('[SW] Service Worker activated');
            return self.clients.claim();
        })
    );
});

/**
 * Interception des requêtes
 */
self.addEventListener('fetch', event => {
    const url = new URL(event.request.url);
    
    // Ignorer les requêtes non-GET
    if (event.request.method !== 'GET') {
        return;
    }
    
    // Ignorer les requêtes WebSocket
    if (url.protocol === 'ws:' || url.protocol === 'wss:') {
        return;
    }
    
    // Stratégie pour les ressources statiques: Cache First
    if (isStaticAsset(url.pathname)) {
        event.respondWith(cacheFirst(event.request, STATIC_CACHE));
        return;
    }
    
    // Stratégie pour les API cachables: Stale While Revalidate
    if (isCacheableAPI(url.pathname)) {
        event.respondWith(staleWhileRevalidate(event.request, API_CACHE));
        return;
    }
    
    // Stratégie pour les API non-cachables: Network Only avec fallback
    if (isNoCacheAPI(url.pathname)) {
        event.respondWith(networkOnly(event.request));
        return;
    }
    
    // Stratégie par défaut: Network First
    event.respondWith(networkFirst(event.request, CACHE_NAME));
});

/**
 * Vérifier si c'est une ressource statique
 */
function isStaticAsset(pathname) {
    return pathname.startsWith('/static/') || 
           pathname === '/dashboard' ||
           pathname === '/' ||
           pathname.endsWith('.css') ||
           pathname.endsWith('.js') ||
           pathname.endsWith('.png') ||
           pathname.endsWith('.ico');
}

/**
 * Vérifier si l'API est cachable
 */
function isCacheableAPI(pathname) {
    return CACHEABLE_API.some(api => pathname.startsWith(api));
}

/**
 * Vérifier si l'API ne doit pas être cachée
 */
function isNoCacheAPI(pathname) {
    return NO_CACHE_API.some(api => pathname.startsWith(api));
}

/**
 * Stratégie Cache First
 * Retourne le cache si disponible, sinon fetch réseau
 */
async function cacheFirst(request, cacheName) {
    const cache = await caches.open(cacheName);
    const cached = await cache.match(request);
    
    if (cached) {
        return cached;
    }
    
    try {
        const response = await fetch(request);
        if (response.ok) {
            cache.put(request, response.clone());
        }
        return response;
    } catch (error) {
        return createOfflineResponse();
    }
}

/**
 * Stratégie Network First
 * Essaie le réseau d'abord, fallback sur cache
 */
async function networkFirst(request, cacheName) {
    const cache = await caches.open(cacheName);
    
    try {
        const response = await fetch(request);
        if (response.ok) {
            cache.put(request, response.clone());
        }
        return response;
    } catch (error) {
        const cached = await cache.match(request);
        if (cached) {
            return cached;
        }
        return createOfflineResponse();
    }
}

/**
 * Stratégie Stale While Revalidate
 * Retourne le cache immédiatement et met à jour en arrière-plan
 */
async function staleWhileRevalidate(request, cacheName) {
    const cache = await caches.open(cacheName);
    const cached = await cache.match(request);
    
    // Fetch en arrière-plan
    const fetchPromise = fetch(request).then(response => {
        if (response.ok) {
            cache.put(request, response.clone());
        }
        return response;
    }).catch(() => cached);
    
    // Retourner le cache si disponible, sinon attendre le fetch
    return cached || fetchPromise;
}

/**
 * Stratégie Network Only
 */
async function networkOnly(request) {
    try {
        return await fetch(request);
    } catch (error) {
        return createOfflineResponse();
    }
}

/**
 * Créer une réponse offline
 */
function createOfflineResponse() {
    return new Response(
        JSON.stringify({
            error: 'Offline',
            message: 'Vous êtes hors ligne. Certaines données peuvent être obsolètes.',
            offline: true
        }),
        {
            status: 503,
            statusText: 'Service Unavailable',
            headers: { 'Content-Type': 'application/json' }
        }
    );
}

/**
 * Gestion des notifications push
 */
self.addEventListener('push', event => {
    if (!event.data) return;
    
    const data = event.data.json();
    
    const options = {
        body: data.message || 'Nouvelle notification',
        icon: '/static/icons/icon-192.png',
        badge: '/static/icons/icon-72.png',
        vibrate: [100, 50, 100],
        data: {
            url: data.url || '/dashboard',
            ...data
        },
        actions: data.actions || [
            { action: 'open', title: 'Ouvrir' },
            { action: 'dismiss', title: 'Ignorer' }
        ],
        tag: data.tag || 'SwiftFox-notification',
        renotify: true
    };
    
    event.waitUntil(
        self.registration.showNotification(data.title || 'SwiftFox', options)
    );
});

/**
 * Clic sur notification
 */
self.addEventListener('notificationclick', event => {
    event.notification.close();
    
    if (event.action === 'dismiss') {
        return;
    }
    
    const url = event.notification.data?.url || '/dashboard';
    
    event.waitUntil(
        clients.matchAll({ type: 'window' }).then(windowClients => {
            // Chercher une fenêtre existante
            for (const client of windowClients) {
                if (client.url.includes('/dashboard') && 'focus' in client) {
                    client.navigate(url);
                    return client.focus();
                }
            }
            // Ouvrir une nouvelle fenêtre
            if (clients.openWindow) {
                return clients.openWindow(url);
            }
        })
    );
});

/**
 * Synchronisation en arrière-plan
 */
self.addEventListener('sync', event => {
    if (event.tag === 'sync-metrics') {
        event.waitUntil(syncMetrics());
    } else if (event.tag === 'sync-checkouts') {
        event.waitUntil(syncCheckouts());
    }
});

async function syncMetrics() {
    try {
        const response = await fetch('/api/metrics');
        const cache = await caches.open(API_CACHE);
        await cache.put('/api/metrics', response);
        console.log('[SW] Metrics synced');
    } catch (error) {
        console.error('[SW] Sync failed:', error);
    }
}

async function syncCheckouts() {
    // Synchroniser les checkouts en attente
    console.log('[SW] Syncing checkouts...');
}

/**
 * Message du client
 */
self.addEventListener('message', event => {
    if (event.data.type === 'SKIP_WAITING') {
        self.skipWaiting();
    } else if (event.data.type === 'CACHE_URLS') {
        caches.open(STATIC_CACHE).then(cache => {
            cache.addAll(event.data.urls);
        });
    } else if (event.data.type === 'CLEAR_CACHE') {
        caches.keys().then(names => {
            names.forEach(name => caches.delete(name));
        });
    }
});

console.log('[SW] Service Worker loaded');
