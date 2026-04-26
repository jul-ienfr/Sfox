# Codes d'erreur

> Liste complète des codes d'erreur avec descriptions et solutions.

## Table des matières

- [Codes HTTP](#codes-http)
- [Codes d'erreur API](#codes-derreur-api)
- [Codes d'erreur paiement](#codes-derreur-paiement)
- [Mapping PSP](#mapping-psp)
- [Dépannage](#dépannage)

---

## Codes HTTP

### Succès (2xx)

| Code | Message | Description |
|------|---------|-------------|
| `200` | OK | Requête réussie |
| `201` | Created | Ressource créée avec succès |
| `204` | No Content | Requête réussie, pas de contenu |

### Erreurs client (4xx)

| Code | Message | Description | Solution |
|------|---------|-------------|----------|
| `400` | Bad Request | Requête invalide | Vérifiez le format JSON et les paramètres requis |
| `401` | Unauthorized | Non authentifié | Ajoutez ou corrigez votre clé API |
| `403` | Forbidden | Accès refusé | Vérifiez vos permissions |
| `404` | Not Found | Ressource introuvable | Vérifiez l'ID ou l'URL |
| `405` | Method Not Allowed | Méthode HTTP non autorisée | Utilisez la bonne méthode (GET, POST, etc.) |
| `409` | Conflict | Conflit de ressource | La ressource existe déjà |
| `422` | Unprocessable Entity | Données invalides | Corrigez les erreurs de validation |
| `429` | Too Many Requests | Rate limit atteint | Attendez avant de réessayer |

### Erreurs serveur (5xx)

| Code | Message | Description | Solution |
|------|---------|-------------|----------|
| `500` | Internal Server Error | Erreur serveur | Réessayez, contactez le support |
| `502` | Bad Gateway | Erreur proxy | Problème réseau temporaire |
| `503` | Service Unavailable | Module non chargé | Activez le module requis dans la config |
| `504` | Gateway Timeout | Timeout serveur | Réduisez la charge, réessayez |

---

## Codes d'erreur API

### Format standard

```json
{
  "error": "Message d'erreur lisible",
  "code": "ERROR_CODE",
  "details": {
    "field": "Détail spécifique"
  },
  "hint": "Suggestion pour résoudre"
}
```

### Erreurs d'authentification

| Code | Message | Solution |
|------|---------|----------|
| `AUTH_MISSING` | No API key provided | Ajoutez le header `X-API-Key` |
| `AUTH_INVALID` | Invalid API key | Vérifiez votre clé API |
| `AUTH_EXPIRED` | API key expired | Générez une nouvelle clé |
| `AUTH_REVOKED` | API key revoked | Contactez l'administrateur |
| `AUTH_PERMISSIONS` | Insufficient permissions | Demandez les permissions nécessaires |

### Erreurs de validation

| Code | Message | Solution |
|------|---------|----------|
| `VALIDATION_ERROR` | Validation failed | Vérifiez les champs requis |
| `INVALID_CARD_NUMBER` | Invalid card number | Numéro de carte invalide (Luhn) |
| `CARD_EXPIRED` | Card already expired | La carte est expirée |
| `INVALID_CVV` | Invalid CVV format | CVV doit être 3 ou 4 chiffres |
| `INVALID_DATE` | Invalid expiration date | Format MM/YY ou MM/YYYY |
| `DUPLICATE_CARD` | Card already exists | Cette carte existe déjà |

### Erreurs de ressource

| Code | Message | Solution |
|------|---------|----------|
| `NOT_FOUND` | Resource not found | Vérifiez l'ID de la ressource |
| `CARD_NOT_FOUND` | Card not found | L'ID de carte n'existe pas |
| `SESSION_NOT_FOUND` | Session not found | L'ID de session n'existe pas |
| `RESULT_NOT_FOUND` | Result not found | L'ID de résultat n'existe pas |

### Erreurs d'opération

| Code | Message | Solution |
|------|---------|----------|
| `SESSION_ALREADY_ACTIVE` | A session is already running | Attendez ou annulez la session active |
| `NO_ACTIVE_SESSION` | No active session | Démarrez une session d'abord |
| `SESSION_PAUSED` | Session is paused | Reprenez la session |
| `CONFIRMATION_REQUIRED` | Confirmation required | Ajoutez `?confirm=true` |

### Erreurs de module

| Code | Message | Solution |
|------|---------|----------|
| `MODULE_NOT_LOADED` | Module 'xxx' not loaded | Activez le module dans la config |
| `MANAGER_NOT_AVAILABLE` | Manager not available | Erreur d'initialisation |

---

## Codes d'erreur paiement

### Catégories

| Catégorie | Description | Retry ? |
|-----------|-------------|---------|
| `success` | Transaction réussie | N/A |
| `card_declined` | Carte refusée | Parfois |
| `insufficient_funds` | Fonds insuffisants | Oui (attendre) |
| `card_expired` | Carte expirée | Non |
| `invalid_card` | Carte invalide | Non |
| `cvv_error` | Erreur CVV | Oui |
| `avs_error` | Erreur AVS/adresse | Oui |
| `fraud_suspected` | Fraude suspectée | Non |
| `3ds_required` | 3DS requis | Oui |
| `3ds_failed` | 3DS échoué | Oui |
| `velocity_limit` | Limite atteinte | Oui (attendre) |
| `blocked_card` | Carte bloquée | Non |
| `blocked_bin` | BIN bloqué | Non |
| `blocked_country` | Pays bloqué | Non |
| `network_error` | Erreur réseau | Oui |
| `site_error` | Erreur site | Oui |
| `timeout` | Timeout | Oui |
| `captcha` | Captcha requis | Manuel |
| `bot_detection` | Bot détecté | Oui (attendre) |

### Liste complète des codes

#### Succès

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `SUCCESS` | success | Transaction approuvée | Non | - |

#### Carte refusée

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `DECLINED_GENERIC` | card_declined | Carte refusée | Oui | 5s |
| `DECLINED_DO_NOT_HONOR` | card_declined | Ne pas honorer | Non | - |
| `DECLINED_PICKUP` | card_declined | Retenir la carte | Non | - |
| `DECLINED_RESTRICTED` | card_declined | Carte restreinte | Non | - |
| `DECLINED_CALL_ISSUER` | card_declined | Appeler l'émetteur | Non | - |

#### Fonds insuffisants

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `INSUFFICIENT_FUNDS` | insufficient_funds | Fonds insuffisants | Oui | 1h |
| `CREDIT_EXCEEDED` | insufficient_funds | Limite de crédit dépassée | Oui | 24h |

#### Carte expirée / invalide

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `CARD_EXPIRED` | card_expired | Carte expirée | Non | - |
| `CARD_NOT_YET_VALID` | card_expired | Carte pas encore valide | Non | - |
| `INVALID_CARD_NUMBER` | invalid_card | Numéro invalide | Non | - |
| `INVALID_CARD` | invalid_card | Carte invalide | Non | - |
| `CARD_NOT_SUPPORTED` | invalid_card | Type non supporté | Non | - |
| `CARD_LOST` | invalid_card | Carte perdue | Non | - |
| `CARD_STOLEN` | invalid_card | Carte volée | Non | - |
| `CARD_INACTIVE` | invalid_card | Carte inactive | Non | - |

#### Erreurs CVV

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `CVV_INVALID` | cvv_error | CVV invalide | Oui | 0 |
| `CVV_MISMATCH` | cvv_error | CVV ne correspond pas | Oui | 0 |

#### Erreurs AVS

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `AVS_MISMATCH` | avs_error | Adresse non vérifiée | Oui | 0 |
| `AVS_NOT_AVAILABLE` | avs_error | AVS non disponible | Oui | 0 |

#### Fraude

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `FRAUD_SUSPECTED` | fraud_suspected | Fraude suspectée | Non | - |
| `FRAUD_BLOCK` | fraud_suspected | Bloqué par anti-fraude | Non | - |
| `FRAUD_VELOCITY` | fraud_suspected | Trop de tentatives | Oui | 30min |

#### 3D Secure

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `3DS_REQUIRED` | 3ds_required | 3DS requis | Oui | 0 |
| `3DS_FAILED` | 3ds_failed | 3DS échoué | Oui | 1min |
| `3DS_TIMEOUT` | 3ds_failed | 3DS timeout | Oui | 30s |
| `3DS_CANCELLED` | 3ds_failed | 3DS annulé | Oui | 0 |

#### Limites

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `VELOCITY_EXCEEDED` | velocity_limit | Vélocité dépassée | Oui | 1h |
| `DAILY_LIMIT` | velocity_limit | Limite journalière | Oui | 24h |
| `MONTHLY_LIMIT` | velocity_limit | Limite mensuelle | Oui | 7j |
| `AMOUNT_LIMIT` | velocity_limit | Montant trop élevé | Oui | 0 |

#### Blocages

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `BLOCKED_CARD` | blocked_card | Carte bloquée | Non | - |
| `BLOCKED_BIN` | blocked_bin | BIN bloqué | Non | - |
| `BLOCKED_COUNTRY` | blocked_country | Pays bloqué | Non | - |
| `BLOCKED_IP` | blocked_country | IP bloquée | Oui | 1h |

#### Erreurs réseau

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `NETWORK_ERROR` | network_error | Erreur réseau | Oui | 5s |
| `GATEWAY_ERROR` | network_error | Erreur passerelle | Oui | 10s |
| `ISSUER_UNAVAILABLE` | network_error | Émetteur indisponible | Oui | 30s |

#### Erreurs site

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `SITE_ERROR` | site_error | Erreur site | Oui | 10s |
| `CART_EXPIRED` | site_error | Panier expiré | Oui | 0 |
| `OUT_OF_STOCK` | site_error | Rupture de stock | Non | - |
| `PRICE_CHANGED` | site_error | Prix modifié | Oui | 0 |
| `INVALID_MERCHANT` | site_error | Marchand invalide | Non | - |
| `INVALID_AMOUNT` | site_error | Montant invalide | Oui | 0 |
| `CURRENCY_NOT_SUPPORTED` | site_error | Devise non supportée | Non | - |

#### Timeout

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `TIMEOUT` | timeout | Timeout | Oui | 10s |

#### Captcha / Bot

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `CAPTCHA_REQUIRED` | captcha | Captcha requis | Manuel | - |
| `CAPTCHA_FAILED` | captcha | Captcha échoué | Oui | 5s |
| `BOT_DETECTED` | bot_detection | Bot détecté | Oui | 1min |
| `BLOCKED_UA` | bot_detection | User-Agent bloqué | Oui | 0 |
| `FINGERPRINT_MISMATCH` | bot_detection | Fingerprint différent | Oui | 30s |

#### Autres

| Code | Catégorie | Description | Retry | Délai |
|------|-----------|-------------|-------|-------|
| `DUPLICATE_TRANSACTION` | card_declined | Transaction dupliquée | Oui | 1min |
| `PROCESSING_ERROR` | network_error | Erreur de traitement | Oui | 10s |
| `AUTHENTICATION_REQUIRED` | 3ds_required | Authentification requise | Oui | 0 |
| `ACCOUNT_CLOSED` | blocked_card | Compte fermé | Non | - |
| `REFUND_ERROR` | site_error | Erreur remboursement | Oui | 0 |

---

## Mapping PSP

### Stripe

| Code Stripe | Code normalisé |
|-------------|----------------|
| `card_declined` | `DECLINED_GENERIC` |
| `insufficient_funds` | `INSUFFICIENT_FUNDS` |
| `expired_card` | `CARD_EXPIRED` |
| `incorrect_cvc` | `CVV_INVALID` |
| `processing_error` | `PROCESSING_ERROR` |
| `fraudulent` | `FRAUD_SUSPECTED` |

### Adyen

| Code Adyen | Code normalisé |
|------------|----------------|
| `Refused` | `DECLINED_GENERIC` |
| `Not Enough Balance` | `INSUFFICIENT_FUNDS` |
| `Expired Card` | `CARD_EXPIRED` |
| `CVC Declined` | `CVV_INVALID` |
| `FRAUD` | `FRAUD_SUSPECTED` |

### PayPal

| Code PayPal | Code normalisé |
|-------------|----------------|
| `INSTRUMENT_DECLINED` | `DECLINED_GENERIC` |
| `INSUFFICIENT_FUNDS` | `INSUFFICIENT_FUNDS` |
| `TRANSACTION_REFUSED` | `DECLINED_GENERIC` |

### Braintree

| Code Braintree | Code normalisé |
|----------------|----------------|
| `2000` | `DECLINED_GENERIC` |
| `2001` | `INSUFFICIENT_FUNDS` |
| `2004` | `CARD_EXPIRED` |
| `2010` | `CVV_INVALID` |

---

## Dépannage

### Par code d'erreur

#### DECLINED_GENERIC

**Causes possibles :**
1. La banque refuse sans raison spécifique
2. Carte inactive ou bloquée
3. Limite de crédit atteinte

**Solutions :**
1. Essayer une autre carte
2. Contacter la banque émettrice
3. Essayer un montant plus faible

#### INSUFFICIENT_FUNDS

**Causes possibles :**
1. Solde insuffisant
2. Limite de découvert atteinte

**Solutions :**
1. Attendre un réapprovisionnement
2. Essayer avec un montant inférieur

#### CVV_INVALID

**Causes possibles :**
1. CVV mal saisi
2. CVV expiré (certaines banques)
3. Mauvaise carte (physique vs virtuelle)

**Solutions :**
1. Vérifier le CVV au dos de la carte
2. Pour AMEX, vérifier le code à 4 chiffres sur le devant

#### 3DS_REQUIRED

**Causes possibles :**
1. Le site requiert 3D Secure
2. La banque force 3DS pour ce montant
3. Transaction considérée risquée

**Solutions :**
1. Utiliser un site sans 3DS si possible
2. Essayer une carte sans 3DS obligatoire
3. Compléter l'authentification 3DS

#### BOT_DETECTED

**Causes possibles :**
1. Fingerprint détecté comme non-humain
2. Comportement trop rapide
3. IP/User-Agent blacklisté

**Solutions :**
1. Attendre 30-60 minutes
2. Changer d'IP (proxy/VPN)
3. Ralentir les actions
4. Vérifier les paramètres du navigateur

#### BLOCKED_BIN

**Causes possibles :**
1. Le marchand a blacklisté ce BIN
2. Le pays d'émission est bloqué
3. Type de carte non accepté

**Solutions :**
1. Essayer une carte d'un autre BIN
2. Essayer une carte d'un autre pays
3. Vérifier les types de cartes acceptés

### Par symptôme

#### Toutes les cartes échouent sur un site

1. Vérifiez le statut du site
2. Le site a peut-être changé son checkout
3. Votre IP est peut-être bloquée
4. Rate limiting actif

#### Une carte échoue partout

1. La carte est probablement dead
2. Vérifiez l'expiration
3. Vérifiez le CVV
4. La carte peut être bloquée par la banque

#### Taux de succès en baisse

1. Vérifiez les erreurs fréquentes
2. Le site a peut-être renforcé sa sécurité
3. Les cartes sont peut-être usées
4. Problème de fingerprint

### Codes de sévérité

| Sévérité | Description | Action |
|----------|-------------|--------|
| `low` | Erreur mineure | Retry automatique |
| `medium` | Erreur significative | Investigation |
| `high` | Erreur grave | Action requise |
| `critical` | Erreur critique | Stop immédiat |

---

## Statistiques

Pour obtenir les statistiques des erreurs :

```http
GET /api/card-checker/error-codes/statistics
```

**Réponse :**

```json
{
  "total_codes": 50,
  "by_category": {
    "card_declined": 8,
    "insufficient_funds": 2,
    "fraud_suspected": 3,
    "3ds_required": 2
  },
  "by_severity": {
    "low": 12,
    "medium": 20,
    "high": 12,
    "critical": 6
  },
  "retryable": 32
}
```

---

Voir aussi :
- [Card Checker API](./card-checker-api.md)
- [PSP API](./psp-api.md)
- [Webhooks](./webhooks.md) pour les notifications d'erreur
