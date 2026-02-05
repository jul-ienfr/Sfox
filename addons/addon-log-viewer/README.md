# Addon Log Viewer

Visionneuse de logs en temps réel pour Camoufox Optimizer avec filtrage avancé et export.

## Fonctionnalités

- ✅ **Logs en temps réel** : Buffer circulaire de 1000 logs en mémoire
- ✅ **Filtrage avancé** : Par niveau (INFO, DEBUG, ERROR, WARNING), source, ou recherche texte
- ✅ **Export** : JSON ou CSV pour archivage
- ✅ **Statistiques** : Comptage par niveau et source
- ✅ **Auto-refresh** : Mise à jour automatique chaque 5 secondes
- ✅ **Thread-safe** : Locks pour opérations concurrentes

## API Endpoints

### GET `/api/logs/list`
Liste tous les logs avec pagination.

**Query Parameters:**
- `limit` (int): Nombre de logs à retourner (défaut: 100)
- `offset` (int): Décalage pagination (défaut: 0)

**Response:**
```json
{
  "logs": [
    {
      "timestamp": "2026-02-05T00:04:24.454Z",
      "level": "info",
      "message": "Dashboard initialized",
      "source": "dashboard",
      "metadata": {}
    }
  ],
  "total": 450,
  "limit": 100,
  "offset": 0,
  "has_more": true
}
```

### POST `/api/logs/filter`
Filtre les logs selon plusieurs critères.

**Request:**
```json
{
  "level": "error",
  "source": "checkout",
  "search": "timeout",
  "limit": 50
}
```

**Response:**
```json
{
  "logs": [...],
  "total": 12,
  "limit": 50,
  "filters": {
    "level": "error",
    "source": "checkout",
    "search": "timeout"
  }
}
```

### POST `/api/logs/clear`
Vide entièrement le buffer de logs.

**Response:**
```json
{
  "success": true,
  "message": "Logs cleared"
}
```

### GET `/api/logs/export`
Exporte les logs dans le format spécifié.

**Query Parameters:**
- `format` (string): `json` ou `csv`

**Response (JSON):**
```json
{
  "success": true,
  "format": "json",
  "data": [...],
  "count": 450
}
```

**Response (CSV):**
```csv
timestamp,level,source,message
2026-02-05T00:04:24.454Z,info,dashboard,Dashboard initialized
```

## Utilisation Backend

```python
from addons.addon_log_viewer import add_log, filter_logs, get_stats

# Ajouter un log
add_log("info", "Checkout started", "checkout", {"profile": "test"})
add_log("error", "Connection timeout", "checkout", {"retry": 3})

# Filtrer les logs
errors = filter_logs(level="error", limit=50)
print(errors["total"])  # 12 errors

# Statistiques
stats = get_stats()
print(stats)
# {
#   "total": 450,
#   "by_level": {"info": 300, "error": 100, "debug": 50},
#   "by_source": {"dashboard": 200, "checkout": 250}
# }
```

## Intégration Dashboard

L'addon ajoute un nouvel onglet "Logs" (📋) dans le dashboard avec :

- **Liste des logs** avec timestamp, niveau, source
- **Filtrage** par niveau/source/recherche
- **Export** en JSON/CSV
- **Auto-refresh** 5 secondes
- **Statistiques** en temps réel
- **Bouton Clear** pour vider les logs

## Configuration

### Limites
- **Buffer max**: 1000 logs (configurable via `_MAX_LOGS`)
- **Pas de persistance**: Les logs sont perdus au redémarrage

### Niveaux de Log
```
"debug"   - Informations de débogage
"info"    - Informations générales
"warning" - Avertissements
"error"   - Erreurs
```

## Performances

- **Mémoire**: ~1 MB pour 1000 logs (1 KB par log moyenne)
- **Requête filter**: <5ms pour 1000 logs
- **Thread-safe**: Locks optimisés, pas de blocking

## Dépendances

Aucune (utilise uniquement bibliothèque standard Python).

## Version

1.0.0 - Version initiale
