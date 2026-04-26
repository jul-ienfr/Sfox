# SwiftFox 🦊⚡ - API Documentation

> Version 2.0.0 | REST API | OpenAPI 3.0

Documentation complète de l'API REST de SwiftFox.

## 📚 Table des matières

| Documentation | Description |
|--------------|-------------|
| [Card Checker API](./card-checker-api.md) | API complète du Card Checker - gestion des cartes, tests, résultats |
| [PSP API](./psp-api.md) | API PSP, Sites, BIN et prédictions ML |
| [Authentication](./authentication.md) | Authentification, API Keys, sessions et permissions |
| [Webhooks](./webhooks.md) | Configuration des webhooks et événements |
| [Errors](./errors.md) | Codes d'erreur complets avec solutions |
| [OpenAPI Spec](./openapi.yaml) | Spécification OpenAPI 3.0 / Swagger |

## 🚀 Démarrage rapide

### Base URL

```
http://localhost:5000/api
```

### Authentification

Toutes les requêtes API nécessitent une clé API :

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards" \
  -H "X-API-Key: your-api-key"
```

### Exemple : Lister les cartes

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json"
```

Réponse :
```json
{
  "cards": [...],
  "total": 42,
  "filters": {}
}
```

## 📋 Endpoints principaux

### Card Checker (`/api/card-checker`)

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `GET` | `/cards` | Liste toutes les cartes |
| `POST` | `/cards` | Créer une carte |
| `GET` | `/cards/{id}` | Détails d'une carte |
| `PUT` | `/cards/{id}` | Modifier une carte |
| `DELETE` | `/cards/{id}` | Supprimer une carte |
| `POST` | `/tests/start` | Démarrer une session de test |
| `GET` | `/tests/status` | Statut de la session active |
| `GET` | `/results` | Récupérer les résultats |
| `GET` | `/dashboard` | Données du dashboard |

### PSP & Analyse (`/api/card-checker/advanced`)

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `POST` | `/bin/lookup` | Rechercher un BIN |
| `POST` | `/3ds/detect` | Détecter 3D Secure |
| `POST` | `/ml/predict` | Prédiction ML |
| `GET` | `/recommendations/overview` | Recommandations |

### Webhooks (`/api/card-checker/extended`)

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| `GET` | `/webhooks` | Liste des webhooks |
| `POST` | `/webhooks` | Créer un webhook |
| `DELETE` | `/webhooks/{id}` | Supprimer un webhook |

## 🔐 Authentification

L'API supporte plusieurs méthodes d'authentification :

1. **API Key** (recommandé) - Header `X-API-Key`
2. **Bearer Token** - Header `Authorization: Bearer {token}`
3. **Session Cookie** - Pour le dashboard web

Voir [Authentication](./authentication.md) pour plus de détails.

## 📊 Formats de réponse

### Succès

```json
{
  "success": true,
  "data": { ... },
  "meta": {
    "total": 100,
    "page": 1,
    "limit": 20
  }
}
```

### Erreur

```json
{
  "error": "Error message",
  "code": "ERROR_CODE",
  "details": { ... }
}
```

## 🔄 Pagination

Les endpoints qui retournent des listes supportent la pagination :

```
GET /api/card-checker/results?limit=20&offset=0
```

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 100 | Nombre de résultats |
| `offset` | integer | 0 | Position de départ |

## 🏷️ Filtrage

Utilisez les query parameters pour filtrer :

```
GET /api/card-checker/cards?status=live&type=visa&bin=401234
```

## 📈 Rate Limiting

| Plan | Requêtes/minute | Requêtes/jour |
|------|-----------------|---------------|
| Standard | 60 | 10,000 |
| Premium | 300 | 100,000 |

Headers de réponse :
- `X-RateLimit-Limit`: Limite maximale
- `X-RateLimit-Remaining`: Requêtes restantes
- `X-RateLimit-Reset`: Timestamp de réinitialisation

## 🛡️ Codes HTTP

| Code | Signification |
|------|---------------|
| `200` | Succès |
| `201` | Créé avec succès |
| `400` | Requête invalide |
| `401` | Non authentifié |
| `403` | Accès refusé |
| `404` | Ressource non trouvée |
| `429` | Rate limit dépassé |
| `500` | Erreur serveur |
| `503` | Module non chargé |

## 🔧 SDKs et Clients

### Python

```python
import requests

class CardCheckerClient:
    def __init__(self, api_key, base_url="http://localhost:5000/api"):
        self.api_key = api_key
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers["X-API-Key"] = api_key
    
    def get_cards(self, **filters):
        return self.session.get(f"{self.base_url}/card-checker/cards", params=filters).json()
    
    def create_card(self, card_data):
        return self.session.post(f"{self.base_url}/card-checker/cards", json=card_data).json()
```

### JavaScript

```javascript
class CardCheckerClient {
  constructor(apiKey, baseUrl = 'http://localhost:5000/api') {
    this.apiKey = apiKey;
    this.baseUrl = baseUrl;
  }

  async getCards(filters = {}) {
    const params = new URLSearchParams(filters);
    const response = await fetch(`${this.baseUrl}/card-checker/cards?${params}`, {
      headers: { 'X-API-Key': this.apiKey }
    });
    return response.json();
  }

  async createCard(cardData) {
    const response = await fetch(`${this.baseUrl}/card-checker/cards`, {
      method: 'POST',
      headers: {
        'X-API-Key': this.apiKey,
        'Content-Type': 'application/json'
      },
      body: JSON.stringify(cardData)
    });
    return response.json();
  }
}
```

## 📝 Changelog API

### v2.0.0 (2026-02-07)
- API Card Checker complète
- Modules avancés (3DS, ML, Auth Mode)
- Support webhooks
- Recommandations intelligentes

### v1.0.0 (2026-01-01)
- Version initiale
- CRUD cartes de base
- Tests simples

## 🆘 Support

- **Documentation**: Cette documentation
- **Issues**: GitHub Issues
- **Email**: support@example.com

---

*Dernière mise à jour : 2026-02-07*
