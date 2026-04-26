# Card Checker API

> API REST complète pour la gestion des cartes et tests de paiement.

**Base URL**: `/api/card-checker`

## Table des matières

- [Cards](#cards)
- [Profiles](#profiles)
- [Tests](#tests)
- [Results](#results)
- [Sessions](#sessions)
- [Export](#export)
- [Error Codes](#error-codes)
- [Screenshots](#screenshots)
- [Logs](#logs)
- [Config](#config)
- [Dashboard](#dashboard)
- [Health](#health)
- [Security](#security)
- [Advanced Features](#advanced-features)

---

## Cards

### Lister les cartes

```http
GET /cards
```

**Query Parameters**:

| Paramètre | Type | Description |
|-----------|------|-------------|
| `status` | string | Filtrer par statut (`live`, `dead`, `unknown`) |
| `type` | string | Filtrer par type (`visa`, `mastercard`, `amex`) |
| `bin` | string | Filtrer par BIN (6 premiers chiffres) |

**Exemple curl**:

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards?status=live&type=visa" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "cards": [
    {
      "id": "card_abc123",
      "number": "4111111111111111",
      "exp_month": "12",
      "exp_year": "2027",
      "cvv": "123",
      "type": "visa",
      "status": "live",
      "bin_info": {
        "bank": "Chase",
        "country": "US",
        "type": "credit"
      },
      "created_at": "2026-02-01T10:00:00Z",
      "updated_at": "2026-02-05T15:30:00Z"
    }
  ],
  "total": 42,
  "filters": {
    "status": "live",
    "type": "visa"
  }
}
```

---

### Obtenir une carte

```http
GET /cards/{card_id}
```

**Path Parameters**:

| Paramètre | Type | Description |
|-----------|------|-------------|
| `card_id` | string | ID unique de la carte |

**Exemple curl**:

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards/card_abc123" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "id": "card_abc123",
  "number": "4111111111111111",
  "exp_month": "12",
  "exp_year": "2027",
  "cvv": "123",
  "holder_name": "John Doe",
  "type": "visa",
  "status": "live",
  "bin_info": {
    "bank": "Chase",
    "country": "US",
    "type": "credit",
    "level": "classic"
  },
  "test_count": 15,
  "success_count": 12,
  "last_tested": "2026-02-05T15:30:00Z"
}
```

**Réponse 404**:

```json
{
  "error": "Card not found"
}
```

---

### Obtenir les détails complets d'une carte

```http
GET /cards/{card_id}/detail
```

Retourne la carte avec son historique complet et résultats par site.

**Exemple curl**:

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards/card_abc123/detail" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "card": { ... },
  "profile": {
    "first_name": "John",
    "last_name": "Doe",
    "email": "john.doe@example.com",
    "address": "123 Main St",
    "city": "New York",
    "zip": "10001",
    "country": "US",
    "phone": "+1234567890"
  },
  "results": [ ... ],
  "results_by_site": {
    "amazon.com": [ ... ],
    "ebay.com": [ ... ]
  },
  "total_tests": 15,
  "success_count": 12,
  "fail_count": 3
}
```

---

### Créer une carte

```http
POST /cards
```

**Request Body**:

```json
{
  "number": "4111111111111111",
  "exp_month": "12",
  "exp_year": "2027",
  "cvv": "123",
  "holder_name": "John Doe"
}
```

**Champs requis**: `number`, `exp_month`, `exp_year`, `cvv`

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/cards" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "number": "4111111111111111",
    "exp_month": "12",
    "exp_year": "2027",
    "cvv": "123"
  }'
```

**Réponse 201**:

```json
{
  "id": "card_new123",
  "number": "4111111111111111",
  "exp_month": "12",
  "exp_year": "2027",
  "cvv": "123",
  "type": "visa",
  "status": "unknown",
  "created_at": "2026-02-07T01:00:00Z"
}
```

**Réponse 400**:

```json
{
  "error": "Validation failed",
  "details": {
    "number": "Invalid card number (Luhn check failed)",
    "exp_year": "Card already expired"
  }
}
```

---

### Modifier une carte

```http
PUT /cards/{card_id}
PATCH /cards/{card_id}
```

**Request Body** (champs optionnels):

```json
{
  "holder_name": "Jane Doe",
  "status": "live",
  "notes": "Test card"
}
```

**Exemple curl**:

```bash
curl -X PATCH "http://localhost:5000/api/card-checker/cards/card_abc123" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"status": "dead", "notes": "Card blocked"}'
```

**Réponse 200**:

```json
{
  "id": "card_abc123",
  "status": "dead",
  "notes": "Card blocked",
  "updated_at": "2026-02-07T01:00:00Z"
}
```

---

### Supprimer une carte

```http
DELETE /cards/{card_id}
```

**Exemple curl**:

```bash
curl -X DELETE "http://localhost:5000/api/card-checker/cards/card_abc123" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "success": true,
  "deleted": "card_abc123"
}
```

---

### Supprimer toutes les cartes

```http
DELETE /cards?confirm=true
```

⚠️ **Attention**: Opération irréversible. Le paramètre `confirm=true` est requis.

**Exemple curl**:

```bash
curl -X DELETE "http://localhost:5000/api/card-checker/cards?confirm=true" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "success": true,
  "deleted_count": 42
}
```

---

### Importer des cartes

```http
POST /cards/import
```

**Content-Type**: `multipart/form-data`

**Formats supportés**: `.txt`, `.csv`, `.json`

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/cards/import" \
  -H "X-API-Key: your-api-key" \
  -F "file=@cards.txt"
```

**Format fichier TXT** (une carte par ligne):
```
4111111111111111|12|2027|123
5500000000000004|06|2028|456
```

**Réponse 200**:

```json
{
  "success": true,
  "imported": 50,
  "skipped": 3,
  "errors": [
    "Line 5: Invalid card number",
    "Line 12: Card already exists"
  ]
}
```

---

### Statistiques des cartes

```http
GET /cards/statistics
```

**Exemple curl**:

```bash
curl -X GET "http://localhost:5000/api/card-checker/cards/statistics" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "total": 150,
  "by_status": {
    "live": 42,
    "dead": 80,
    "unknown": 28
  },
  "by_type": {
    "visa": 90,
    "mastercard": 45,
    "amex": 15
  },
  "by_country": {
    "US": 80,
    "UK": 30,
    "FR": 25,
    "DE": 15
  },
  "expired": 5,
  "expiring_soon": 12
}
```

---

## Profiles

### Lister les profils

```http
GET /profiles
```

**Réponse 200**:

```json
{
  "profiles": [
    {
      "id": "profile_123",
      "card_id": "card_abc123",
      "first_name": "John",
      "last_name": "Doe",
      "email": "john.doe@example.com",
      "address": "123 Main St",
      "city": "New York",
      "state": "NY",
      "zip": "10001",
      "country": "US",
      "phone": "+1234567890"
    }
  ],
  "total": 42
}
```

---

### Générer un profil

```http
POST /profiles/{card_id}/generate
```

**Request Body**:

```json
{
  "strategy": "realistic"
}
```

**Stratégies disponibles**:
- `realistic` - Génère un profil réaliste correspondant au pays de la carte
- `random` - Génère un profil totalement aléatoire
- `minimal` - Génère uniquement les champs obligatoires

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/profiles/card_abc123/generate" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"strategy": "realistic"}'
```

**Réponse 201**:

```json
{
  "id": "profile_new456",
  "card_id": "card_abc123",
  "first_name": "John",
  "last_name": "Smith",
  "email": "john.smith42@gmail.com",
  "address": "456 Oak Avenue",
  "city": "Los Angeles",
  "state": "CA",
  "zip": "90001",
  "country": "US",
  "phone": "+13105551234",
  "generated_at": "2026-02-07T01:00:00Z"
}
```

---

### Générer des variantes de profil

```http
POST /profiles/{card_id}/variants
```

Génère plusieurs variantes de profil pour A/B testing.

**Request Body**:

```json
{
  "count": 3,
  "vary_fields": ["email", "phone"]
}
```

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/profiles/card_abc123/variants" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"count": 3}'
```

**Réponse 201**:

```json
{
  "card_id": "card_abc123",
  "variants": [
    { "id": "variant_1", ... },
    { "id": "variant_2", ... },
    { "id": "variant_3", ... }
  ],
  "count": 3
}
```

---

## Tests

### Démarrer une session de test

```http
POST /tests/start
```

**Request Body**:

```json
{
  "card_ids": ["card_abc123", "card_def456"],
  "site_configs": ["amazon.com", "ebay.com"],
  "mode": "sequential",
  "parallel_workers": 3
}
```

**Modes disponibles**:
- `sequential` - Teste les cartes une par une
- `parallel` - Tests parallèles (utilise `parallel_workers`)

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/tests/start" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "card_ids": ["card_abc123"],
    "site_configs": ["amazon.com"],
    "mode": "sequential"
  }'
```

**Réponse 200**:

```json
{
  "success": true,
  "session": {
    "id": "session_xyz789",
    "status": "running",
    "total_tests": 5,
    "completed": 0,
    "success": 0,
    "failed": 0,
    "started_at": "2026-02-07T01:00:00Z"
  }
}
```

---

### Statut de la session

```http
GET /tests/status
```

**Réponse 200** (session active):

```json
{
  "active": true,
  "session": {
    "id": "session_xyz789",
    "status": "running",
    "total_tests": 5,
    "completed": 3,
    "success": 2,
    "failed": 1,
    "current_card": "card_abc123",
    "current_site": "amazon.com",
    "progress_percent": 60,
    "eta_seconds": 120
  }
}
```

**Réponse 200** (pas de session):

```json
{
  "active": false,
  "session": null
}
```

---

### Pause / Resume / Cancel

```http
POST /tests/pause
POST /tests/resume
POST /tests/cancel
```

**Exemple curl**:

```bash
# Pause
curl -X POST "http://localhost:5000/api/card-checker/tests/pause" \
  -H "X-API-Key: your-api-key"

# Resume
curl -X POST "http://localhost:5000/api/card-checker/tests/resume" \
  -H "X-API-Key: your-api-key"

# Cancel
curl -X POST "http://localhost:5000/api/card-checker/tests/cancel" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "success": true
}
```

---

### Test rapide

```http
POST /tests/quick
```

Exécute un test unique sans créer de session.

**Request Body**:

```json
{
  "card_id": "card_abc123",
  "site_config": "amazon.com"
}
```

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/tests/quick" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"card_id": "card_abc123", "site_config": "amazon.com"}'
```

**Réponse 200**:

```json
{
  "id": "result_quick123",
  "card_id": "card_abc123",
  "site": "amazon.com",
  "success": true,
  "status": "live",
  "message": "Payment authorized",
  "duration_ms": 3500,
  "screenshot": "/screenshots/result_quick123.png",
  "timestamp": "2026-02-07T01:00:00Z"
}
```

---

## Results

### Lister les résultats

```http
GET /results
```

**Query Parameters**:

| Paramètre | Type | Description |
|-----------|------|-------------|
| `card_id` | string | Filtrer par carte |
| `site_config` | string | Filtrer par site |
| `status` | string | Filtrer par statut (`success`, `failed`) |
| `limit` | integer | Nombre de résultats (default: 100) |
| `offset` | integer | Position de départ (default: 0) |

**Exemple curl**:

```bash
curl -X GET "http://localhost:5000/api/card-checker/results?status=success&limit=20" \
  -H "X-API-Key: your-api-key"
```

**Réponse 200**:

```json
{
  "results": [
    {
      "id": "result_123",
      "card_id": "card_abc123",
      "site": "amazon.com",
      "success": true,
      "status": "live",
      "error_code": null,
      "message": "Payment authorized",
      "duration_ms": 3500,
      "timestamp": "2026-02-07T01:00:00Z"
    }
  ],
  "count": 20,
  "limit": 20,
  "offset": 0
}
```

---

### Statistiques des résultats

```http
GET /results/statistics
```

**Réponse 200**:

```json
{
  "total": 500,
  "success": 200,
  "failed": 300,
  "success_rate": 40.0,
  "avg_duration_ms": 4200,
  "by_site": {
    "amazon.com": { "success": 50, "failed": 30, "rate": 62.5 },
    "ebay.com": { "success": 40, "failed": 60, "rate": 40.0 }
  },
  "by_error": {
    "DECLINED_GENERIC": 120,
    "INSUFFICIENT_FUNDS": 45,
    "CVV_INVALID": 30
  }
}
```

---

### Matrice Card/Site

```http
GET /results/matrix
```

Retourne une matrice de résultats cartes × sites.

**Réponse 200**:

```json
{
  "cards": ["card_abc123", "card_def456"],
  "sites": ["amazon.com", "ebay.com"],
  "matrix": {
    "card_abc123": {
      "amazon.com": { "success": true, "last_tested": "2026-02-07T01:00:00Z" },
      "ebay.com": { "success": false, "error": "DECLINED" }
    },
    "card_def456": {
      "amazon.com": { "success": false, "error": "CVV_INVALID" },
      "ebay.com": null
    }
  }
}
```

---

### Timeline des résultats

```http
GET /results/timeline
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | integer | 7 | Nombre de jours |

**Réponse 200**:

```json
{
  "days": [
    { "date": "2026-02-01", "success": 20, "failed": 15, "rate": 57.1 },
    { "date": "2026-02-02", "success": 25, "failed": 10, "rate": 71.4 },
    ...
  ]
}
```

---

### Distribution des erreurs

```http
GET /results/errors
```

**Réponse 200**:

```json
{
  "errors": {
    "DECLINED_GENERIC": { "count": 120, "percent": 40.0 },
    "INSUFFICIENT_FUNDS": { "count": 45, "percent": 15.0 },
    "CVV_INVALID": { "count": 30, "percent": 10.0 },
    "3DS_REQUIRED": { "count": 25, "percent": 8.3 }
  },
  "total_errors": 300
}
```

---

### Meilleures cartes

```http
GET /results/best-cards
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 10 | Nombre de cartes |

**Réponse 200**:

```json
{
  "cards": [
    { "card_id": "card_abc123", "success_rate": 85.0, "tests": 20 },
    { "card_id": "card_def456", "success_rate": 75.0, "tests": 16 }
  ]
}
```

---

### Meilleurs sites

```http
GET /results/best-sites
```

**Réponse 200**:

```json
{
  "sites": [
    { "site": "amazon.com", "success_rate": 65.0, "tests": 100 },
    { "site": "ebay.com", "success_rate": 55.0, "tests": 80 }
  ]
}
```

---

## Sessions

### Lister les sessions

```http
GET /sessions
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 50 | Nombre de sessions |

**Réponse 200**:

```json
{
  "sessions": [
    {
      "id": "session_xyz789",
      "status": "completed",
      "total_tests": 50,
      "success": 30,
      "failed": 20,
      "started_at": "2026-02-07T00:00:00Z",
      "completed_at": "2026-02-07T01:30:00Z"
    }
  ],
  "total": 15
}
```

---

### Détails d'une session

```http
GET /sessions/{session_id}
```

**Réponse 200**:

```json
{
  "id": "session_xyz789",
  "status": "completed",
  "mode": "sequential",
  "card_ids": ["card_abc123", "card_def456"],
  "site_configs": ["amazon.com", "ebay.com"],
  "total_tests": 50,
  "success": 30,
  "failed": 20,
  "results": [ ... ],
  "started_at": "2026-02-07T00:00:00Z",
  "completed_at": "2026-02-07T01:30:00Z"
}
```

---

### Reprendre une session

```http
POST /sessions/{session_id}/resume
```

Reprend une session interrompue depuis son dernier checkpoint.

**Réponse 200**:

```json
{
  "success": true,
  "session": { ... },
  "resumed_from_index": 25
}
```

---

### Supprimer une session

```http
DELETE /sessions/{session_id}
```

**Réponse 200**:

```json
{
  "success": true,
  "deleted": "session_xyz789"
}
```

---

## Export

### Export CSV

```http
GET /export/csv
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `include_cards` | boolean | false | Inclure les données cartes |

**Réponse**: Fichier CSV téléchargeable

---

### Export JSON

```http
GET /export/json
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `include_cards` | boolean | false | Inclure les données cartes |

**Réponse 200**:

```json
{
  "exported_at": "2026-02-07T01:00:00Z",
  "results": [ ... ],
  "statistics": { ... }
}
```

---

### Export Report complet

```http
GET /export/report
```

**Réponse 200**:

```json
{
  "generated_at": "2026-02-07T01:00:00Z",
  "summary": {
    "total_cards": 150,
    "total_tests": 500,
    "total_sessions": 15
  },
  "card_statistics": { ... },
  "result_statistics": { ... },
  "error_distribution": { ... },
  "timeline_7d": [ ... ],
  "best_cards": [ ... ],
  "best_sites": [ ... ],
  "matrix": { ... }
}
```

---

### Export Matrice CSV

```http
GET /export/matrix
```

**Réponse**: Fichier CSV avec la matrice cartes × sites

---

## Error Codes

### Lister les codes d'erreur

```http
GET /error-codes
```

**Query Parameters**:

| Paramètre | Type | Description |
|-----------|------|-------------|
| `category` | string | Filtrer par catégorie |

**Réponse 200**:

```json
{
  "codes": [
    {
      "code": "DECLINED_GENERIC",
      "category": "card_declined",
      "description": "Card declined",
      "severity": "medium",
      "retry_allowed": true
    },
    {
      "code": "INSUFFICIENT_FUNDS",
      "category": "insufficient_funds",
      "description": "Insufficient funds",
      "severity": "medium",
      "retry_allowed": true
    }
  ],
  "total": 50
}
```

---

### Statistiques des codes d'erreur

```http
GET /error-codes/statistics
```

**Réponse 200**:

```json
{
  "total_codes": 50,
  "by_category": {
    "card_declined": 8,
    "insufficient_funds": 2,
    "fraud_suspected": 3
  },
  "by_severity": {
    "low": 12,
    "medium": 20,
    "high": 12,
    "critical": 6
  }
}
```

---

## Screenshots

### Lister les screenshots

```http
GET /screenshots
```

**Query Parameters**:

| Paramètre | Type | Description |
|-----------|------|-------------|
| `card_id` | string | Filtrer par carte |
| `test_id` | string | Filtrer par test |

**Réponse 200**:

```json
{
  "screenshots": [
    {
      "id": "screen_123",
      "path": "/screenshots/screen_123.png",
      "card_id": "card_abc123",
      "test_id": "result_456",
      "site": "amazon.com",
      "type": "error",
      "timestamp": "2026-02-07T01:00:00Z"
    }
  ],
  "total": 25
}
```

---

### Statistiques screenshots

```http
GET /screenshots/statistics
```

**Réponse 200**:

```json
{
  "total": 250,
  "by_type": {
    "success": 100,
    "error": 120,
    "3ds": 30
  },
  "disk_usage_mb": 450
}
```

---

## Logs

### Récupérer les logs

```http
GET /logs
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `count` | integer | 20 | Nombre de logs |

**Réponse 200**:

```json
{
  "logs": [
    {
      "timestamp": "2026-02-07T01:00:00Z",
      "level": "INFO",
      "message": "Test started for card_abc123",
      "module": "test_runner"
    }
  ],
  "total": 20
}
```

---

### Logs en temps réel

```http
GET /logs/live
```

Retourne les logs de la session active.

**Réponse 200**:

```json
{
  "session_id": "session_xyz789",
  "logs": [ ... ],
  "timestamp": "2026-02-07T01:00:00Z"
}
```

---

## Config

### Obtenir la configuration

```http
GET /config
```

**Réponse 200**:

```json
{
  "modules": {
    "security": true,
    "bin_checker": true,
    "threeds_handler": true,
    "smart_tester": false
  },
  "test_settings": {
    "default_timeout_ms": 30000,
    "max_retries": 3,
    "parallel_workers": 3
  },
  "integrations": {
    "webhooks_enabled": true,
    "queue_enabled": false
  }
}
```

---

### Modifier la configuration

```http
PUT /config
PATCH /config
```

**Request Body**:

```json
{
  "test_settings": {
    "default_timeout_ms": 45000
  }
}
```

**Réponse 200**:

```json
{
  "modules": { ... },
  "test_settings": {
    "default_timeout_ms": 45000,
    ...
  }
}
```

---

## Dashboard

### Données du dashboard

```http
GET /dashboard
```

Retourne toutes les données nécessaires au dashboard en une requête.

**Réponse 200**:

```json
{
  "cards": {
    "statistics": { ... },
    "recent": [ ... ]
  },
  "results": {
    "statistics": { ... },
    "recent": [ ... ],
    "timeline": [ ... ]
  },
  "session": {
    "active": true,
    "id": "session_xyz789",
    ...
  },
  "config": { ... }
}
```

---

## Health

### Health check

```http
GET /health
```

**Réponse 200**:

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "managers": {
    "card_manager": true,
    "profile_generator": true,
    "test_runner": true,
    "result_tracker": true,
    "error_detector": true
  }
}
```

---

## Security

> ⚠️ Requiert le module `security` activé.

### Statut sécurité

```http
GET /security/status
```

**Réponse 200**:

```json
{
  "encryption_enabled": true,
  "audit_enabled": true,
  "consent_given": true,
  "last_purge": "2026-02-01T00:00:00Z"
}
```

---

### Audit log

```http
GET /security/audit
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 100 | Nombre d'entrées |
| `action` | string | - | Filtrer par action |

**Réponse 200**:

```json
{
  "entries": [
    {
      "timestamp": "2026-02-07T01:00:00Z",
      "action": "card_created",
      "user": "api_key_xxx",
      "resource": "card_abc123",
      "details": { ... }
    }
  ],
  "total": 50
}
```

---

### Purge des données

```http
POST /security/purge
```

**Request Body**:

```json
{
  "results_days": 90,
  "logs_days": 30,
  "screenshots_days": 30
}
```

**Réponse 200**:

```json
{
  "success": true,
  "purged": {
    "results": 150,
    "logs": 500,
    "screenshots": 75
  }
}
```

---

### Consentement légal

```http
GET /security/consent
POST /security/consent
```

**GET Réponse**:

```json
{
  "consent_given": true,
  "disclaimer": "This software is for educational purposes only..."
}
```

**POST Request Body**:

```json
{
  "user": "admin"
}
```

---

### Export chiffré

```http
POST /export/encrypted
```

**Request Body**:

```json
{
  "password": "secure_password"
}
```

**Réponse**: Fichier `.enc` téléchargeable

---

## Advanced Features

### Statut des modules avancés

```http
GET /advanced/status
```

**Réponse 200**:

```json
{
  "loaded_modules": ["bin_checker", "threeds_handler", "security"],
  "available_modules": ["integrations", "security", "bin_checker", "threeds_handler", "smart_tester", "categorizer", "bulk_operations"],
  "modules_status": {
    "bin_checker": { "loaded": true, "enabled_in_config": true },
    "threeds_handler": { "loaded": true, "enabled_in_config": true },
    "smart_tester": { "loaded": false, "enabled_in_config": false }
  }
}
```

---

### Liste des modules

```http
GET /modules
```

**Réponse 200**:

```json
{
  "loaded_modules": ["bin_checker", "threeds_handler"],
  "config": {
    "bin_checker": true,
    "threeds_handler": true,
    "smart_tester": false
  }
}
```

---

Voir aussi:
- [PSP API](./psp-api.md) pour les endpoints BIN, 3DS, ML
- [Webhooks](./webhooks.md) pour la configuration des webhooks
- [Errors](./errors.md) pour la liste complète des codes d'erreur
