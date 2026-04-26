# Authentication

> Guide complet pour l'authentification et les autorisations de l'API.

## Table des matières

- [Méthodes d'authentification](#méthodes-dauthentification)
- [API Keys](#api-keys)
- [Sessions](#sessions)
- [Permissions](#permissions)
- [Rate Limiting](#rate-limiting)
- [Sécurité](#sécurité)

---

## Méthodes d'authentification

L'API supporte trois méthodes d'authentification :

| Méthode | Header | Usage recommandé |
|---------|--------|-----------------|
| API Key | `X-API-Key: {key}` | Intégrations serveur, scripts |
| Bearer Token | `Authorization: Bearer {token}` | Applications mobiles, SPA |
| Session Cookie | `Cookie: session={id}` | Dashboard web |

### Priorité

Si plusieurs méthodes sont présentes, l'ordre de priorité est :
1. `Authorization: Bearer` header
2. `X-API-Key` header
3. Session cookie

---

## API Keys

### Format

Les clés API suivent le format :

```
cc_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
cc_test_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

- `cc_live_` : Clé de production
- `cc_test_` : Clé de test (sandbox)

### Utilisation

**Header HTTP** (recommandé) :

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards" \
  -H "X-API-Key: cc_live_abc123def456..."
```

**Query Parameter** (déconseillé pour des raisons de sécurité) :

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards?api_key=cc_live_abc123..."
```

### Générer une clé API

Via le dashboard ou l'API :

```http
POST /api/admin/api-keys
```

**Request Body** :

```json
{
  "name": "My Integration",
  "permissions": ["cards:read", "cards:write", "tests:execute"],
  "expires_at": "2027-01-01T00:00:00Z"
}
```

**Réponse 201** :

```json
{
  "id": "key_abc123",
  "key": "cc_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxx",
  "name": "My Integration",
  "permissions": ["cards:read", "cards:write", "tests:execute"],
  "created_at": "2026-02-07T01:00:00Z",
  "expires_at": "2027-01-01T00:00:00Z"
}
```

⚠️ **Important** : La clé complète n'est affichée qu'une seule fois. Conservez-la en lieu sûr.

### Lister les clés API

```http
GET /api/admin/api-keys
```

**Réponse 200** :

```json
{
  "keys": [
    {
      "id": "key_abc123",
      "name": "My Integration",
      "key_prefix": "cc_live_abc1...",
      "permissions": ["cards:read", "cards:write"],
      "last_used": "2026-02-06T15:30:00Z",
      "created_at": "2026-01-01T00:00:00Z",
      "expires_at": "2027-01-01T00:00:00Z"
    }
  ],
  "total": 3
}
```

### Révoquer une clé API

```http
DELETE /api/admin/api-keys/{key_id}
```

**Réponse 200** :

```json
{
  "success": true,
  "revoked": "key_abc123"
}
```

### Rotation de clé

```http
POST /api/admin/api-keys/{key_id}/rotate
```

Génère une nouvelle clé et invalide l'ancienne.

**Réponse 200** :

```json
{
  "id": "key_abc123",
  "new_key": "cc_live_newkeyxxxxxxxxxxxxxxxxxx",
  "old_key_valid_until": "2026-02-08T01:00:00Z"
}
```

---

## Sessions

### Créer une session

```http
POST /api/auth/login
```

**Request Body** :

```json
{
  "username": "admin",
  "password": "secure_password"
}
```

**Réponse 200** :

```json
{
  "session_id": "sess_abc123xyz",
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "expires_at": "2026-02-08T01:00:00Z",
  "user": {
    "id": "user_123",
    "username": "admin",
    "role": "admin"
  }
}
```

### Utiliser le token

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards" \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIs..."
```

### Vérifier la session

```http
GET /api/auth/session
```

**Réponse 200** :

```json
{
  "valid": true,
  "user": {
    "id": "user_123",
    "username": "admin",
    "role": "admin"
  },
  "expires_at": "2026-02-08T01:00:00Z"
}
```

### Rafraîchir le token

```http
POST /api/auth/refresh
```

**Réponse 200** :

```json
{
  "token": "eyJhbGciOiJIUzI1NiIs...",
  "expires_at": "2026-02-08T02:00:00Z"
}
```

### Terminer la session

```http
POST /api/auth/logout
```

**Réponse 200** :

```json
{
  "success": true
}
```

---

## Permissions

### Liste des permissions

| Permission | Description |
|------------|-------------|
| `cards:read` | Lire les cartes |
| `cards:write` | Créer/modifier les cartes |
| `cards:delete` | Supprimer les cartes |
| `tests:read` | Voir les résultats de tests |
| `tests:execute` | Exécuter des tests |
| `tests:manage` | Gérer les sessions de tests |
| `config:read` | Lire la configuration |
| `config:write` | Modifier la configuration |
| `export:basic` | Export CSV/JSON basique |
| `export:full` | Export complet avec données sensibles |
| `admin:users` | Gérer les utilisateurs |
| `admin:keys` | Gérer les clés API |
| `admin:audit` | Voir les logs d'audit |

### Rôles prédéfinis

| Rôle | Permissions |
|------|-------------|
| `viewer` | `cards:read`, `tests:read` |
| `tester` | `cards:read`, `tests:read`, `tests:execute` |
| `editor` | `cards:*`, `tests:*`, `export:basic` |
| `admin` | Toutes les permissions |

### Vérifier les permissions

```http
GET /api/auth/permissions
```

**Réponse 200** :

```json
{
  "permissions": ["cards:read", "cards:write", "tests:execute"],
  "role": "editor"
}
```

### Créer un rôle personnalisé

```http
POST /api/admin/roles
```

**Request Body** :

```json
{
  "name": "custom_tester",
  "permissions": ["cards:read", "tests:read", "tests:execute", "export:basic"]
}
```

---

## Rate Limiting

### Limites par défaut

| Type | Limite/minute | Limite/jour |
|------|---------------|-------------|
| API Key (standard) | 60 | 10,000 |
| API Key (premium) | 300 | 100,000 |
| Session | 120 | 20,000 |
| Non authentifié | 10 | 100 |

### Headers de réponse

Chaque réponse inclut des headers de rate limiting :

```http
HTTP/1.1 200 OK
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 45
X-RateLimit-Reset: 1707267600
```

| Header | Description |
|--------|-------------|
| `X-RateLimit-Limit` | Limite maximale par période |
| `X-RateLimit-Remaining` | Requêtes restantes |
| `X-RateLimit-Reset` | Timestamp Unix de réinitialisation |

### Réponse 429

Quand la limite est atteinte :

```json
{
  "error": "Too Many Requests",
  "retry_after_seconds": 45,
  "message": "Rate limit exceeded. Please wait before retrying."
}
```

Headers additionnels :
```http
Retry-After: 45
```

### Augmenter les limites

Contactez l'administrateur pour augmenter vos limites ou passez à un plan premium.

---

## Sécurité

### Bonnes pratiques

1. **Ne jamais exposer les clés API** dans le code client ou les dépôts Git
2. **Utiliser HTTPS** pour toutes les communications
3. **Rotation régulière** des clés API (tous les 90 jours recommandé)
4. **Permissions minimales** : n'accordez que les permissions nécessaires
5. **Surveillance** : vérifiez régulièrement l'activité des clés API

### Variables d'environnement

```bash
# .env (ne jamais commiter !)
CARD_CHECKER_API_KEY=cc_live_xxxxxxxxxxxxxxxxxxxxxx
```

```python
import os
api_key = os.environ.get('CARD_CHECKER_API_KEY')
```

### IP Whitelisting

Restreindre les clés API à certaines IPs :

```http
PUT /api/admin/api-keys/{key_id}
```

**Request Body** :

```json
{
  "allowed_ips": ["192.168.1.0/24", "10.0.0.1"]
}
```

### Audit des accès

Toutes les requêtes API sont loguées :

```http
GET /api/admin/audit?action=api_call
```

**Réponse 200** :

```json
{
  "entries": [
    {
      "timestamp": "2026-02-07T01:00:00Z",
      "action": "api_call",
      "key_id": "key_abc123",
      "endpoint": "GET /api/card-checker/cards",
      "ip": "192.168.1.100",
      "status": 200,
      "duration_ms": 45
    }
  ]
}
```

### Alertes de sécurité

Configurez des alertes pour :
- Tentatives de connexion échouées
- Utilisation depuis des IPs inhabituelles
- Rate limiting fréquent
- Accès aux endpoints sensibles

```http
POST /api/admin/alerts
```

**Request Body** :

```json
{
  "type": "failed_auth",
  "threshold": 5,
  "window_minutes": 15,
  "notify": ["email:admin@example.com", "webhook:https://..."]
}
```

---

## Exemples de code

### Python

```python
import os
import requests

class CardCheckerClient:
    def __init__(self, api_key=None, base_url="http://localhost:5000/api"):
        self.api_key = api_key or os.environ.get('CARD_CHECKER_API_KEY')
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({
            'X-API-Key': self.api_key,
            'Content-Type': 'application/json'
        })
    
    def get_cards(self):
        response = self.session.get(f"{self.base_url}/card-checker/cards")
        response.raise_for_status()
        return response.json()

# Usage
client = CardCheckerClient()
cards = client.get_cards()
```

### JavaScript (Node.js)

```javascript
const axios = require('axios');

class CardCheckerClient {
  constructor(apiKey = process.env.CARD_CHECKER_API_KEY) {
    this.client = axios.create({
      baseURL: 'http://localhost:5000/api',
      headers: {
        'X-API-Key': apiKey,
        'Content-Type': 'application/json'
      }
    });
  }

  async getCards() {
    const response = await this.client.get('/card-checker/cards');
    return response.data;
  }
}

// Usage
const client = new CardCheckerClient();
client.getCards().then(console.log);
```

### cURL avec fichier de config

```bash
# ~/.curlrc
-H "X-API-Key: cc_live_xxxxxxxxxxxxxxxxxxxxxx"
-H "Content-Type: application/json"

# Usage
curl https://localhost:5000/api/card-checker/cards
```

---

## Dépannage

### Erreur 401 Unauthorized

```json
{
  "error": "Unauthorized",
  "message": "Invalid or missing API key"
}
```

**Solutions** :
1. Vérifiez que la clé API est correcte
2. Vérifiez le header (`X-API-Key` pas `X-Api-Key`)
3. Vérifiez que la clé n'a pas expiré

### Erreur 403 Forbidden

```json
{
  "error": "Forbidden",
  "message": "Insufficient permissions for this operation"
}
```

**Solutions** :
1. Vérifiez les permissions de votre clé API
2. Demandez les permissions nécessaires à l'administrateur

### Erreur 429 Too Many Requests

Attendez le délai indiqué dans `Retry-After` ou contactez l'administrateur pour augmenter vos limites.

---

Voir aussi :
- [Errors](./errors.md) pour les codes d'erreur détaillés
- [Card Checker API](./card-checker-api.md) pour les endpoints disponibles
