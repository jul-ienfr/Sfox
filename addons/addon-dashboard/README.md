# addon-dashboard

Interface web pour visualiser les runs enregistrés par **addon-monitoring** : résumé (cartes succès/échec/en cours), graphique sur 7 jours, tableau des derniers runs, filtres et exports.

## Lancement

- **Launcher [11]** ou `python scripts/run_dashboard.py`
- URL : **http://127.0.0.1:8766/**

## API

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/` ou `/index.html` | Page du dashboard (HTML). |
| GET | `/api/health` | Health check. Réponse : `{"status": "ok", "service": "addon-dashboard"}`. |
| GET | `/api/status` | JSON : `runs`, `success_count`, `failure_count`. Accepte les paramètres de requête pour filtrer (voir ci-dessous). |
| GET | `/api/export/csv` | Téléchargement CSV (profile, url, started_at, status, finished_at, duration_sec). Accepte les mêmes paramètres de filtrage. |
| GET | `/api/export/json` | Téléchargement JSON (même structure que `/api/status`). Accepte les mêmes paramètres de filtrage. |

**Paramètres de requête** (optionnels, pour `/api/status`, `/api/export/csv`, `/api/export/json`) :

- `profile` : nom du profil (ou valeur spéciale pour « sans profil »).
- `status` : `success`, `failure` ou `running`.
- `period` : `7` (7 derniers jours) ou `30` (30 derniers jours).
- `url` : URL du run (encodée si nécessaire).

Exemple : `/api/export/csv?period=7&status=success` renvoie uniquement les runs en succès des 7 derniers jours.

**CORS** : les réponses des routes API incluent les en-têtes `Access-Control-Allow-Origin: *` pour permettre les appels depuis un autre domaine (navigateur ou script). La méthode `OPTIONS` est gérée pour les requêtes preflight.

## Page web

- **Pré-filtres par URL** : `?profile=…&status=…&period=7|30&url=…` applique les filtres au chargement.
- **Langue** : `?locale=en` pour l’anglais (défaut : français).
- **Filtres** : Profil, Statut, Période (tous / 7 j / 30 j), Site / URL. Les liens « Télécharger CSV » et « Télécharger JSON » utilisent automatiquement les filtres en cours.
- **Rafraîchir** : bouton manuel et option « Rafraîchir auto (30 s) ».

## Données

Les métriques proviennent de `data/addon_monitoring_metrics.json`, rempli par **addon-monitoring** lors des checkouts. Activer `addon-monitoring` dans `addons/addons.json` pour que le dashboard affiche des runs.

## Fonctions exposées

- **`run_dashboard_server(host="127.0.0.1", port=8766)`** : lance le serveur (bloquant).
- **`stop_dashboard_server()`** : arrête le serveur proprement (utile si le serveur a été démarré dans un thread).

## Tests

Les routes `/api/status`, `/api/export/csv` et `/api/export/json` avec paramètres de requête (profile, status, period, url) sont couvertes par les tests unitaires (tests/test_addons.py, classe TestAddonDashboard).

Détails : `docs/guide.md` (section Add-on Dashboard).
