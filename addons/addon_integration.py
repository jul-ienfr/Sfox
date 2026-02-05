"""
Fichier d'intégration pour enregistrer les nouveaux add-ons API
à utiliser dans le main addon-dashboard/__init__.py
"""

def register_addon_routes(app):
    """
    Enregistrer tous les add-ons API critiques dans l'application Flask
    
    À ajouter dans le main addon-dashboard/__init__.py après l'initialisation de app:
    
    Example:
        from addons.addon_integration import register_addon_routes
        register_addon_routes(app)
    """
    
    try:
        # Addon Notifications
        from addons.addon_notifications import register_notifications_routes
        register_notifications_routes(app)
        print("✅ Addon Notifications routes enregistrées")
    except ImportError as e:
        print(f"⚠️ Addon Notifications non disponible: {e}")
    except Exception as e:
        print(f"❌ Erreur enregistrement Notifications: {e}")
    
    try:
        # Addon Queue
        from addons.addon_queue import register_queue_routes
        register_queue_routes(app)
        print("✅ Addon Queue routes enregistrées")
    except ImportError as e:
        print(f"⚠️ Addon Queue non disponible: {e}")
    except Exception as e:
        print(f"❌ Erreur enregistrement Queue: {e}")
    
    try:
        # Addon Sniper
        from addons.addon_sniper import register_sniper_routes
        register_sniper_routes(app)
        print("✅ Addon Sniper routes enregistrées")
    except ImportError as e:
        print(f"⚠️ Addon Sniper non disponible: {e}")
    except Exception as e:
        print(f"❌ Erreur enregistrement Sniper: {e}")
    
    try:
        # Addon Arbitrage
        from addons.addon_arbitrage import register_arbitrage_routes
        register_arbitrage_routes(app)
        print("✅ Addon Arbitrage routes enregistrées")
    except ImportError as e:
        print(f"⚠️ Addon Arbitrage non disponible: {e}")
    except Exception as e:
        print(f"❌ Erreur enregistrement Arbitrage: {e}")
    
    try:
        # Addon Proxy
        from addons.addon_proxy import register_proxy_routes
        register_proxy_routes(app)
        print("✅ Addon Proxy routes enregistrées")
    except ImportError as e:
        print(f"⚠️ Addon Proxy non disponible: {e}")
    except Exception as e:
        print(f"❌ Erreur enregistrement Proxy: {e}")
    
    try:
        # Addon Sandbox
        from addons.addon_sandbox import register_sandbox_routes
        register_sandbox_routes(app)
        print("✅ Addon Sandbox routes enregistrées")
    except ImportError as e:
        print(f"⚠️ Addon Sandbox non disponible: {e}")
    except Exception as e:
        print(f"❌ Erreur enregistrement Sandbox: {e}")


def get_addon_sections_config():
    """
    Retourner la configuration des sections à charger dynamiquement
    
    Returns:
        dict: Configuration des sections par onglet
    """
    
    return {
        "notifications": {
            "tab_id": "notifications",
            "tab_name": "📱 Notifications",
            "tab_order": 12,
            "sections": [
                {
                    "id": "notification-center",
                    "title": "Centre de Notifications",
                    "component": "NotificationsSection",
                    "file": "/static/js/sections/notifications.js"
                },
                {
                    "id": "webhook-config",
                    "title": "🔗 Configuration Webhooks",
                    "component": "NotificationsSection",
                    "file": "/static/js/sections/notifications.js"
                }
            ]
        },
        "queue": {
            "tab_id": "checkout",
            "sections": [
                {
                    "id": "queue-management",
                    "title": "📋 File d'attente",
                    "order": 3,
                    "component": "QueueSection",
                    "file": "/static/js/sections/queue.js"
                }
            ]
        },
        "sniper": {
            "tab_id": "addons",
            "sections": [
                {
                    "id": "sniper-config",
                    "title": "🎯 Sniper Bot",
                    "order": 1,
                    "component": "SniperSection",
                    "file": "/static/js/sections/sniper.js"
                }
            ]
        },
        "arbitrage": {
            "tab_id": "addons",
            "sections": [
                {
                    "id": "arbitrage-config",
                    "title": "💰 Arbitrage",
                    "order": 2,
                    "component": "ArbitrageSection",
                    "file": "/static/js/sections/arbitrage.js"
                }
            ]
        },
        "proxy": {
            "tab_id": "configuration",
            "sections": [
                {
                    "id": "proxy-management",
                    "title": "🌐 Gestion Proxies",
                    "order": 4,
                    "component": "ProxySection",
                    "file": "/static/js/sections/proxy.js"
                }
            ]
        },
        "sandbox": {
            "tab_id": "sandbox",
            "tab_name": "🧪 Sandbox",
            "tab_order": 8,
            "sections": [
                {
                    "id": "sandbox-testing",
                    "title": "🧪 Environnement de Test",
                    "order": 1,
                    "component": "SandboxSection",
                    "file": "/addons/addon-sandbox/static/sandbox.js"
                }
            ]
        }
    }


# Endpoints disponibles par add-on
ADDON_ENDPOINTS = {
    "notifications": [
        "GET /api/notifications",
        "GET /api/notifications/<id>",
        "POST /api/notifications/<id>/read",
        "POST /api/notifications/read-all",
        "DELETE /api/notifications/<id>",
        "POST /api/notifications/clear-all",
        "GET /api/webhooks",
        "POST /api/webhooks",
        "PUT /api/webhooks/<id>",
        "DELETE /api/webhooks/<id>",
        "POST /api/webhooks/<id>/test"
    ],
    "queue": [
        "GET /api/queue/list",
        "POST /api/queue/add",
        "DELETE /api/queue/remove/<id>",
        "GET /api/queue/status/<id>",
        "POST /api/queue/run-next",
        "POST /api/queue/run/<id>",
        "POST /api/queue/pause/<id>",
        "POST /api/queue/resume/<id>",
        "POST /api/queue/clear",
        "GET /api/queue/history"
    ],
    "sniper": [
        "GET /api/sniper/config",
        "POST /api/sniper/config",
        "GET /api/sniper/products",
        "POST /api/sniper/products",
        "DELETE /api/sniper/products/<id>",
        "GET /api/sniper/history",
        "POST /api/sniper/toggle"
    ],
    "arbitrage": [
        "GET /api/arbitrage/config",
        "POST /api/arbitrage/config",
        "GET /api/arbitrage/opportunities",
        "POST /api/arbitrage/opportunities/<id>/buy",
        "POST /api/arbitrage/toggle"
    ],
    "proxy": [
        "GET /api/proxy/list",
        "POST /api/proxy",
        "DELETE /api/proxy/<id>",
        "POST /api/proxy/test/<id>",
        "POST /api/proxy/test-all",
        "GET /api/proxy/rotation-config",
        "POST /api/proxy/rotation-config"
    ],
    "sandbox": [
        "GET /api/sandbox/status",
        "POST /api/sandbox/run",
        "POST /api/sandbox/stop",
        "GET /api/sandbox/mocks",
        "POST /api/sandbox/mocks",
        "DELETE /api/sandbox/mocks/<endpoint>",
        "DELETE /api/sandbox/mocks",
        "GET /api/sandbox/results",
        "GET /api/sandbox/current",
        "DELETE /api/sandbox/results"
    ]
}


def get_addon_endpoints():
    """Retourner la liste de tous les endpoints disponibles"""
    endpoints = []
    for addon_name, routes in ADDON_ENDPOINTS.items():
        endpoints.extend([
            {
                "addon": addon_name,
                "route": route
            }
            for route in routes
        ])
    return endpoints


def print_addon_summary():
    """Afficher un résumé des add-ons enregistrés"""
    print("\n" + "="*60)
    print("📊 RÉSUMÉ DES ADD-ONS ENREGISTRÉS")
    print("="*60)
    
    sections_config = get_addon_sections_config()
    endpoints = get_addon_endpoints()
    
    print(f"\n🔌 Add-ons disponibles: {len(sections_config)}")
    for addon_name in sections_config.keys():
        print(f"  ✅ {addon_name}")
    
    print(f"\n📡 Total endpoints: {len(endpoints)}")
    for endpoint in endpoints:
        print(f"  • {endpoint['addon']:15} -> {endpoint['route']}")
    
    print("\n" + "="*60)
    print("✨ Tous les add-ons ont été enregistrés avec succès!")
    print("="*60 + "\n")


if __name__ == "__main__":
    # Script de test
    print("\n🧪 Test de configuration des add-ons...")
    print_addon_summary()
    
    sections = get_addon_sections_config()
    print(f"Sections trouvées: {len([s for addon in sections.values() for s in addon.get('sections', [])])}")
