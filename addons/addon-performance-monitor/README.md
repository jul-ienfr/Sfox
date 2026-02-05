# Addon Performance Monitor

Moniteur de performance système en temps réel pour Camoufox Optimizer.

## Fonctionnalités

- ✅ **Monitoring CPU** : Utilisation, nombre de cœurs, fréquence
- ✅ **Monitoring RAM** : Total, utilisé, disponible, pourcentage
- ✅ **Monitoring Disque** : Espace total, utilisé, libre
- ✅ **Monitoring Réseau** : Bytes envoyés/reçus, paquets
- ✅ **Monitoring Processus** : PID, mémoire RSS/VMS, CPU
- ✅ **Historique** : 100 derniers points de données
- ✅ **Statistiques** : Moyennes, min, max

## API Endpoints

### GET `/api/performance/current`
Retourne les métriques système actuelles.

**Response:**
```json
{
  "success": true,
  "metrics": {
    "timestamp": "2026-02-05T00:12:36.102Z",
    "cpu": {
      "percent": 45.2,
      "count": 8,
      "frequency": 2400.0
    },
    "memory": {
      "total": 16777216000,
      "available": 8388608000,
      "used": 8388608000,
      "percent": 50.0
    },
    "disk": {
      "total": 1000000000000,
      "used": 500000000000,
      "free": 500000000000,
      "percent": 50.0
    },
    "network": {
      "bytes_sent": 1000000,
      "bytes_recv": 2000000,
      "packets_sent": 1000,
      "packets_recv": 2000
    },
    "process": {
      "pid": 12345,
      "memory_rss": 35651584,
      "memory_vms": 50000000,
      "cpu_percent": 2.5
    }
  }
}
```

### GET `/api/performance/history?limit=100`
Retourne l'historique des métriques.

**Response:**
```json
{
  "success": true,
  "history": [...],
  "count": 100
}
```

### GET `/api/performance/stats`
Retourne les statistiques de performance.

**Response:**
```json
{
  "success": true,
  "stats": {
    "cpu": {
      "avg": 42.5,
      "max": 95.0,
      "min": 10.2
    },
    "memory": {
      "avg": 55.3,
      "max": 80.1,
      "min": 35.7
    },
    "samples": 100
  }
}
```

## Utilisation Backend

```python
from addons.addon_performance_monitor import get_current_metrics

# Obtenir les métriques actuelles
result = get_current_metrics()
if result["success"]:
    metrics = result["metrics"]
    print(f"CPU: {metrics['cpu']['percent']}%")
    print(f"RAM: {metrics['memory']['percent']}%")
```

## Intégration Dashboard

L'addon ajoute un nouvel onglet "Performance" (📊) dans le dashboard avec :

- **Gauges** : CPU, RAM, Disque en temps réel
- **Graphiques** : Courbes historiques
- **Processus** : Info du processus actuel
- **Auto-refresh** : 2 secondes

## Dépendances

- **psutil** : Monitoring système
  ```bash
  pip install psutil
  ```

## Performances

- **Collecte métriques** : <10ms
- **Historique** : 100 points max (~10 KB mémoire)
- **Auto-refresh** : 2 secondes (configurable)

## Version

1.0.0 - Version initiale
