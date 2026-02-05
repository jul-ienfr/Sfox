# Add-on Sandbox 🧪

Environnement de test isolé pour Camoufox Optimizer. Permet de tester les configurations, simuler des exécutions et mesurer les performances sans effectuer d'actions réelles.

## Fonctionnalités

### 🏃 Modes de test

| Mode | Description |
|------|-------------|
| **Dry-run** | Simulation complète du processus sans action réelle |
| **Mock API** | Test avec réponses API simulées configurables |
| **Test A/B** | Comparaison de deux configurations |
| **Performance** | Mesure des temps d'exécution et métriques |

### 🎭 Mock API

Configurez des réponses simulées pour tester différents scénarios :
- Réponses de succès (200, 201)
- Erreurs client (400, 404)
- Erreurs serveur (500, 503)
- Délai de réponse configurable

### 📊 Métriques collectées

- Temps total d'exécution
- Temps de navigation
- Temps d'interactions
- Utilisation mémoire (simulée)

## Installation

L'add-on est automatiquement disponible s'il est listé dans `addons/addons.json` :

```json
{
  "addons_enabled": [
    "addon-sandbox",
    ...
  ]
}
```

## API REST

### Endpoints disponibles

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/api/sandbox/status` | Statut du sandbox |
| POST | `/api/sandbox/run` | Démarrer un test |
| POST | `/api/sandbox/stop` | Arrêter le test en cours |
| GET | `/api/sandbox/mocks` | Liste des mocks configurés |
| POST | `/api/sandbox/mocks` | Ajouter un mock |
| DELETE | `/api/sandbox/mocks/<endpoint>` | Supprimer un mock |
| DELETE | `/api/sandbox/mocks` | Supprimer tous les mocks |
| GET | `/api/sandbox/results` | Historique des tests |
| GET | `/api/sandbox/current` | Test en cours |
| DELETE | `/api/sandbox/results` | Effacer l'historique |

### Exemples d'utilisation

#### Démarrer un dry-run

```bash
curl -X POST http://localhost:5000/api/sandbox/run \
  -H "Content-Type: application/json" \
  -d '{
    "mode": "dry-run",
    "profile": "mon_profil",
    "config": "ma_config.json",
    "url": "https://example.com/product"
  }'
```

#### Ajouter un mock

```bash
curl -X POST http://localhost:5000/api/sandbox/mocks \
  -H "Content-Type: application/json" \
  -d '{
    "endpoint": "/api/product/123",
    "status_code": 200,
    "response_body": {"available": true, "price": 99.99},
    "delay_ms": 500
  }'
```

#### Vérifier le statut

```bash
curl http://localhost:5000/api/sandbox/status
```

## Utilisation depuis Python

```python
from addons.addon_sandbox import (
    start_dry_run,
    start_mock_test,
    start_ab_test,
    start_performance_test,
    add_mock_response,
    get_test_status,
    stop_current_test
)

# Ajouter des mocks
add_mock_response("/api/cart", 200, {"items": [], "total": 0})
add_mock_response("/api/checkout", 201, {"order_id": "ABC123"})

# Lancer un dry-run
result = start_dry_run(
    profile="mon_profil",
    config="ma_config.json",
    url="https://example.com/checkout"
)

print(f"Test ID: {result['test_id']}")

# Vérifier le statut
status = get_test_status()
print(f"En cours: {status['is_running']}")
```

## Intégration Dashboard

L'add-on s'intègre automatiquement dans le dashboard via le fichier `manifest.json` :

- **Tab ID**: `sandbox`
- **Tab Name**: 🧪 Sandbox
- **Sections**:
  - Configuration de test
  - Mock API Responses
  - Résultats de test

## Structure des fichiers

```
addon-sandbox/
├── __init__.py      # Backend Python avec API REST
├── manifest.json    # Métadonnées et configuration
├── README.md        # Documentation (ce fichier)
└── static/
    ├── sandbox.js   # Interface utilisateur JavaScript
    └── sandbox.css  # Styles CSS
```

## Données persistées

Les données sont stockées dans `data/addon_sandbox_data.json` :

- Historique des 100 derniers tests
- Configuration des mocks

## Hooks utilisés

| Hook | Description |
|------|-------------|
| `before_run` | Appelé avant chaque exécution |
| `after_run` | Appelé après chaque exécution |

## Dépendances

Aucune dépendance externe requise. Utilise uniquement la bibliothèque standard Python.

## Changelog

### v1.0.0
- Version initiale
- Modes : dry-run, mock-api, ab-test, performance
- API REST complète
- Intégration dashboard

## Licence

MIT - Voir LICENSE dans le répertoire racine du projet.
