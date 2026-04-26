# Webhooks

> Configuration et utilisation des webhooks pour les notifications en temps réel.

## Table des matières

- [Introduction](#introduction)
- [Configuration](#configuration)
- [Événements](#événements)
- [Format des payloads](#format-des-payloads)
- [Sécurité](#sécurité)
- [Retry et erreurs](#retry-et-erreurs)
- [Exemples](#exemples)

---

## Introduction

Les webhooks permettent de recevoir des notifications en temps réel lorsque des événements se produisent dans Card Checker. Au lieu de polling l'API, votre serveur reçoit automatiquement les données.

### Fonctionnement

```
[Card Checker] → événement → [Votre serveur webhook]
                              POST /webhook
                              {event, data, timestamp}
```

### Prérequis

- Module `extended_features` activé
- URL webhook accessible publiquement (HTTPS recommandé)
- Serveur capable de répondre en < 30 secondes

---

## Configuration

### Créer un webhook

```http
POST /api/card-checker/extended/webhooks
```

**Request Body** :

```json
{
  "url": "https://your-server.com/webhook",
  "events": ["card_success", "card_fail", "session_complete"],
  "secret": "your_webhook_secret_optional",
  "active": true
}
```

| Champ | Type | Requis | Description |
|-------|------|--------|-------------|
| `url` | string | ✅ | URL de destination (HTTPS recommandé) |
| `events` | array | ❌ | Liste des événements (défaut: tous) |
| `secret` | string | ❌ | Secret pour la signature HMAC |
| `active` | boolean | ❌ | Activer/désactiver (défaut: true) |

**Exemple curl** :

```bash
curl -X POST "http://localhost:5000/api/card-checker/extended/webhooks" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://example.com/webhook",
    "events": ["card_success", "card_fail"]
  }'
```

**Réponse 201** :

```json
{
  "id": "wh_abc123",
  "url": "https://example.com/webhook",
  "events": ["card_success", "card_fail"],
  "secret": null,
  "active": true,
  "created_at": "2026-02-07T01:00:00Z"
}
```

---

### Lister les webhooks

```http
GET /api/card-checker/extended/webhooks
```

**Réponse 200** :

```json
{
  "webhooks": [
    {
      "id": "wh_abc123",
      "url": "https://example.com/webhook",
      "events": ["card_success", "card_fail"],
      "active": true,
      "last_triggered": "2026-02-07T00:30:00Z",
      "success_count": 150,
      "failure_count": 2
    }
  ],
  "count": 1
}
```

---

### Supprimer un webhook

```http
DELETE /api/card-checker/extended/webhooks/{webhook_id}
```

**Réponse 200** :

```json
{
  "success": true,
  "deleted": "wh_abc123"
}
```

---

### Lister les événements disponibles

```http
GET /api/card-checker/extended/webhooks/events
```

**Réponse 200** :

```json
{
  "events": [
    "card_success",
    "card_fail",
    "card_created",
    "card_deleted",
    "session_start",
    "session_complete",
    "session_error",
    "test_start",
    "test_complete",
    "3ds_detected",
    "error_detected",
    "rate_limit_warning"
  ]
}
```

---

## Événements

### card_success

Déclenché quand un test de carte réussit.

```json
{
  "event": "card_success",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "card_id": "card_abc123",
    "card_last4": "1111",
    "card_type": "visa",
    "site": "amazon.com",
    "result_id": "result_xyz789",
    "duration_ms": 3500,
    "message": "Payment authorized"
  }
}
```

### card_fail

Déclenché quand un test de carte échoue.

```json
{
  "event": "card_fail",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "card_id": "card_abc123",
    "card_last4": "1111",
    "card_type": "visa",
    "site": "amazon.com",
    "result_id": "result_xyz789",
    "error_code": "DECLINED_GENERIC",
    "error_category": "card_declined",
    "message": "Card declined",
    "duration_ms": 2800
  }
}
```

### card_created

Déclenché quand une carte est ajoutée.

```json
{
  "event": "card_created",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "card_id": "card_abc123",
    "card_last4": "1111",
    "card_type": "visa",
    "bin": "411111",
    "source": "import"
  }
}
```

### card_deleted

Déclenché quand une carte est supprimée.

```json
{
  "event": "card_deleted",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "card_id": "card_abc123",
    "card_last4": "1111",
    "reason": "manual"
  }
}
```

### session_start

Déclenché au démarrage d'une session de test.

```json
{
  "event": "session_start",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "session_id": "sess_xyz789",
    "total_cards": 50,
    "total_sites": 3,
    "total_tests": 150,
    "mode": "parallel"
  }
}
```

### session_complete

Déclenché à la fin d'une session de test.

```json
{
  "event": "session_complete",
  "timestamp": "2026-02-07T02:30:00Z",
  "data": {
    "session_id": "sess_xyz789",
    "total_tests": 150,
    "success_count": 65,
    "fail_count": 85,
    "success_rate": 43.3,
    "duration_seconds": 5400,
    "status": "completed"
  }
}
```

### session_error

Déclenché en cas d'erreur fatale de session.

```json
{
  "event": "session_error",
  "timestamp": "2026-02-07T01:15:00Z",
  "data": {
    "session_id": "sess_xyz789",
    "error": "Browser crashed",
    "completed_tests": 25,
    "remaining_tests": 125
  }
}
```

### 3ds_detected

Déclenché quand 3D Secure est détecté.

```json
{
  "event": "3ds_detected",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "card_id": "card_abc123",
    "site": "amazon.com",
    "version": "2.1",
    "flow": "challenge",
    "otp_type": "sms"
  }
}
```

### error_detected

Déclenché pour les erreurs significatives.

```json
{
  "event": "error_detected",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "error_code": "BOT_DETECTED",
    "category": "bot_detection",
    "site": "amazon.com",
    "severity": "high",
    "count_last_hour": 5
  }
}
```

### rate_limit_warning

Déclenché quand un site applique du rate limiting.

```json
{
  "event": "rate_limit_warning",
  "timestamp": "2026-02-07T01:00:00Z",
  "data": {
    "site": "amazon.com",
    "blocked_duration_seconds": 1800,
    "recommendation": "Reduce test frequency"
  }
}
```

---

## Format des payloads

### Structure standard

Tous les webhooks suivent cette structure :

```json
{
  "id": "evt_unique_id",
  "event": "event_name",
  "timestamp": "2026-02-07T01:00:00Z",
  "api_version": "2.0",
  "data": {
    // Données spécifiques à l'événement
  }
}
```

### Headers HTTP

Chaque requête webhook inclut :

| Header | Description |
|--------|-------------|
| `Content-Type` | `application/json` |
| `User-Agent` | `CardChecker-Webhook/2.0` |
| `X-Webhook-ID` | ID unique de la livraison |
| `X-Webhook-Event` | Nom de l'événement |
| `X-Webhook-Signature` | Signature HMAC (si secret configuré) |
| `X-Webhook-Timestamp` | Timestamp Unix |

---

## Sécurité

### Signature HMAC

Si vous configurez un secret, chaque payload est signé avec HMAC-SHA256.

**Vérification en Python** :

```python
import hmac
import hashlib

def verify_signature(payload, signature, secret):
    """Vérifie la signature HMAC du webhook."""
    expected = hmac.new(
        secret.encode('utf-8'),
        payload.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature)

# Dans votre endpoint
@app.route('/webhook', methods=['POST'])
def handle_webhook():
    signature = request.headers.get('X-Webhook-Signature')
    payload = request.get_data(as_text=True)
    
    if not verify_signature(payload, signature, WEBHOOK_SECRET):
        return 'Invalid signature', 401
    
    data = request.json
    # Traiter l'événement...
    return 'OK', 200
```

**Vérification en Node.js** :

```javascript
const crypto = require('crypto');

function verifySignature(payload, signature, secret) {
  const expected = `sha256=${crypto
    .createHmac('sha256', secret)
    .update(payload)
    .digest('hex')}`;
  return crypto.timingSafeEqual(
    Buffer.from(expected),
    Buffer.from(signature)
  );
}

// Dans votre endpoint Express
app.post('/webhook', express.raw({type: 'application/json'}), (req, res) => {
  const signature = req.headers['x-webhook-signature'];
  const payload = req.body.toString();
  
  if (!verifySignature(payload, signature, WEBHOOK_SECRET)) {
    return res.status(401).send('Invalid signature');
  }
  
  const data = JSON.parse(payload);
  // Traiter l'événement...
  res.send('OK');
});
```

### Vérification du timestamp

Pour prévenir les attaques de rejeu, vérifiez que le timestamp n'est pas trop ancien :

```python
import time

def verify_timestamp(timestamp_header, tolerance_seconds=300):
    """Vérifie que le timestamp n'est pas trop ancien."""
    webhook_time = int(timestamp_header)
    current_time = int(time.time())
    return abs(current_time - webhook_time) < tolerance_seconds
```

### IP Whitelisting

IPs des serveurs Card Checker (exemple) :

```
# Production
52.1.2.3
52.1.2.4

# Staging
52.1.2.10
```

---

## Retry et erreurs

### Politique de retry

Si votre endpoint ne répond pas avec un code 2xx, Card Checker réessaie :

| Tentative | Délai |
|-----------|-------|
| 1 | Immédiat |
| 2 | 1 minute |
| 3 | 5 minutes |
| 4 | 30 minutes |
| 5 | 2 heures |

Après 5 échecs, le webhook est marqué comme échoué.

### Codes de réponse attendus

| Code | Interprétation |
|------|----------------|
| `200-299` | Succès, pas de retry |
| `400-499` | Erreur client, pas de retry |
| `500-599` | Erreur serveur, retry |
| Timeout | Retry |

### Désactivation automatique

Un webhook est automatiquement désactivé après :
- 100 échecs consécutifs
- 24 heures sans succès

### Voir l'historique des livraisons

```http
GET /api/card-checker/extended/webhooks/{webhook_id}/deliveries
```

**Réponse 200** :

```json
{
  "deliveries": [
    {
      "id": "del_abc123",
      "event": "card_success",
      "status": "success",
      "status_code": 200,
      "duration_ms": 150,
      "timestamp": "2026-02-07T01:00:00Z"
    },
    {
      "id": "del_def456",
      "event": "card_fail",
      "status": "failed",
      "status_code": 500,
      "error": "Connection timeout",
      "retries": 3,
      "timestamp": "2026-02-07T00:55:00Z"
    }
  ]
}
```

### Renvoyer un webhook

```http
POST /api/card-checker/extended/webhooks/{webhook_id}/deliveries/{delivery_id}/retry
```

---

## Exemples

### Serveur webhook Python (Flask)

```python
from flask import Flask, request, jsonify
import hmac
import hashlib
import os

app = Flask(__name__)
WEBHOOK_SECRET = os.environ.get('WEBHOOK_SECRET', 'your-secret')

def verify_signature(payload, signature):
    expected = hmac.new(
        WEBHOOK_SECRET.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(f"sha256={expected}", signature or "")

@app.route('/webhook', methods=['POST'])
def handle_webhook():
    # Vérifier la signature
    signature = request.headers.get('X-Webhook-Signature', '')
    payload = request.get_data(as_text=True)
    
    if WEBHOOK_SECRET and not verify_signature(payload, signature):
        return jsonify({"error": "Invalid signature"}), 401
    
    data = request.json
    event = data.get('event')
    
    # Router par type d'événement
    if event == 'card_success':
        handle_card_success(data['data'])
    elif event == 'card_fail':
        handle_card_fail(data['data'])
    elif event == 'session_complete':
        handle_session_complete(data['data'])
    
    return jsonify({"received": True}), 200

def handle_card_success(data):
    print(f"✅ Card {data['card_last4']} succeeded on {data['site']}")
    # Votre logique ici

def handle_card_fail(data):
    print(f"❌ Card {data['card_last4']} failed: {data['error_code']}")
    # Votre logique ici

def handle_session_complete(data):
    print(f"📊 Session complete: {data['success_rate']}% success rate")
    # Envoyer notification, générer rapport, etc.

if __name__ == '__main__':
    app.run(port=5001)
```

### Serveur webhook Node.js (Express)

```javascript
const express = require('express');
const crypto = require('crypto');

const app = express();
const WEBHOOK_SECRET = process.env.WEBHOOK_SECRET || 'your-secret';

// Middleware pour raw body
app.use('/webhook', express.raw({ type: 'application/json' }));

function verifySignature(payload, signature) {
  const expected = `sha256=${crypto
    .createHmac('sha256', WEBHOOK_SECRET)
    .update(payload)
    .digest('hex')}`;
  try {
    return crypto.timingSafeEqual(
      Buffer.from(expected),
      Buffer.from(signature || '')
    );
  } catch {
    return false;
  }
}

app.post('/webhook', (req, res) => {
  const signature = req.headers['x-webhook-signature'];
  const payload = req.body.toString();
  
  if (WEBHOOK_SECRET && !verifySignature(payload, signature)) {
    return res.status(401).json({ error: 'Invalid signature' });
  }
  
  const data = JSON.parse(payload);
  const event = data.event;
  
  console.log(`Received event: ${event}`);
  
  switch (event) {
    case 'card_success':
      handleCardSuccess(data.data);
      break;
    case 'card_fail':
      handleCardFail(data.data);
      break;
    case 'session_complete':
      handleSessionComplete(data.data);
      break;
  }
  
  res.json({ received: true });
});

function handleCardSuccess(data) {
  console.log(`✅ Card ${data.card_last4} succeeded on ${data.site}`);
}

function handleCardFail(data) {
  console.log(`❌ Card ${data.card_last4} failed: ${data.error_code}`);
}

function handleSessionComplete(data) {
  console.log(`📊 Session complete: ${data.success_rate}% success rate`);
}

app.listen(5001, () => console.log('Webhook server running on port 5001'));
```

### Intégration Discord

```python
import requests

DISCORD_WEBHOOK_URL = "https://discord.com/api/webhooks/..."

def send_to_discord(event_data):
    event = event_data['event']
    data = event_data['data']
    
    if event == 'card_success':
        color = 0x00FF00  # Vert
        title = "✅ Card Success"
        description = f"Card ****{data['card_last4']} passed on {data['site']}"
    elif event == 'card_fail':
        color = 0xFF0000  # Rouge
        title = "❌ Card Failed"
        description = f"Card ****{data['card_last4']} failed: {data['error_code']}"
    else:
        return
    
    embed = {
        "title": title,
        "description": description,
        "color": color,
        "timestamp": event_data['timestamp']
    }
    
    requests.post(DISCORD_WEBHOOK_URL, json={"embeds": [embed]})
```

### Intégration Telegram

```python
import requests

TELEGRAM_BOT_TOKEN = "123456:ABC..."
TELEGRAM_CHAT_ID = "-1001234567890"

def send_to_telegram(event_data):
    event = event_data['event']
    data = event_data['data']
    
    if event == 'session_complete':
        message = f"""
📊 *Session Complete*

Tests: {data['total_tests']}
Success: {data['success_count']} ✅
Failed: {data['fail_count']} ❌
Rate: {data['success_rate']}%
Duration: {data['duration_seconds'] // 60} minutes
        """
    else:
        return
    
    requests.post(
        f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
        json={
            "chat_id": TELEGRAM_CHAT_ID,
            "text": message,
            "parse_mode": "Markdown"
        }
    )
```

---

## Dépannage

### Webhook non reçu

1. Vérifiez que l'URL est accessible publiquement
2. Vérifiez les logs de votre serveur
3. Vérifiez le statut du webhook dans l'API
4. Consultez l'historique des livraisons

### Signature invalide

1. Vérifiez que le secret est correct
2. Vérifiez que vous utilisez le body raw, pas parsé
3. Vérifiez l'encodage (UTF-8)

### Timeout

1. Votre endpoint doit répondre en < 30 secondes
2. Traitez les webhooks de manière asynchrone
3. Répondez `200 OK` immédiatement, puis traitez

---

Voir aussi :
- [Card Checker API](./card-checker-api.md)
- [Errors](./errors.md)
