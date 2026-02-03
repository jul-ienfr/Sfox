# addon-api

Serveur HTTP minimal (stdlib) pour health check et statut des métriques addon-monitoring. Rate limiting (60 req/min par client), CORS, lancement en thread.

## Lancement

- **Launcher [14]** ou `python scripts/run_api.py`
- URL de base : **http://127.0.0.1:8765/**

## API

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/health` | Health check. Réponse : `{"status": "ok", "service": "addon-api"}`. |
| GET | `/status` | Métriques addon-monitoring. Réponse JSON : `runs`, `success_count`, `failure_count` (même source que `data/addon_monitoring_metrics.json`). |

**Rate limiting** : 60 requêtes par minute et par client (adresse IP). Au-delà : réponse **429 Too Many Requests** avec en-tête `Retry-After` (secondes).

**CORS** : les réponses incluent les en-têtes `Access-Control-Allow-Origin: *`. La méthode `OPTIONS` est gérée pour les requêtes preflight.

## Données

`/status` lit `data/addon_monitoring_metrics.json`, rempli par **addon-monitoring** lors des checkouts. Activer `addon-monitoring` dans `addons/addons.json` pour que l’API renvoie des runs.

## Fonctions exposées

- **`run_api_server(host="127.0.0.1", port=8765)`** : lance le serveur en arrière-plan (thread daemon). Retourne le serveur.
- **`stop_api_server()`** : arrête le serveur proprement (shutdown + server_close).

Détails : `docs/guide.md` (section Add-on API).
