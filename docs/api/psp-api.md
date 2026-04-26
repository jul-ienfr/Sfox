# PSP API

> API pour la gestion des PSP, BIN, 3D Secure et prédictions ML.

**Base URL**: `/api/card-checker`

## Table des matières

- [BIN Lookup](#bin-lookup)
- [3D Secure](#3d-secure)
- [Site Analysis](#site-analysis)
- [ML Predictions](#ml-predictions)
- [Recommendations](#recommendations)
- [Auth Mode](#auth-mode)
- [Quality & Validation](#quality--validation)

---

## BIN Lookup

> Requiert le module `bin_checker` ou `extended_features`.

### Lookup BIN

```http
POST /advanced/bin/lookup
```

Recherche les informations d'un BIN (Bank Identification Number).

**Request Body**:

```json
{
  "card_number": "4111111111111111",
  "use_api": false
}
```

| Champ | Type | Description |
|-------|------|-------------|
| `card_number` | string | Numéro de carte (au moins 6 chiffres) |
| `use_api` | boolean | Utiliser une API externe (optionnel) |

**Exemple curl**:

```bash
curl -X POST "http://localhost:5000/api/card-checker/advanced/bin/lookup" \
  -H "X-API-Key: your-api-key" \
  -H "Content-Type: application/json" \
  -d '{"card_number": "4111111111111111"}'
```

**Réponse 200**:

```json
{
  "bin": "411111",
  "bank_name": "Chase",
  "country": "United States",
  "country_code": "US",
  "card_brand": "visa",
  "card_type": "credit",
  "card_level": "classic",
  "is_prepaid": false,
  "is_virtual": false,
  "three_ds_likely": false
}
```

---

### Statistiques BIN

```http
GET /advanced/bin/statistics
```

**Réponse 200**:

```json
{
  "total_bins": 1250,
  "by_country": {
    "US": 450,
    "UK": 200,
    "FR": 150
  },
  "by_brand": {
    "visa": 600,
    "mastercard": 400,
    "amex": 150
  },
  "by_type": {
    "credit": 800,
    "debit": 350,
    "prepaid": 100
  }
}
```

---

### Filtrer par BIN

```http
POST /advanced/bin/filter
```

Filtre les cartes par pays ou BIN.

**Request Body**:

```json
{
  "country_code": "US"
}
```

**Réponse 200**:

```json
{
  "cards": [
    { "id": "card_123", "number": "4111...", "bin": "411111", "country": "US" }
  ],
  "count": 45,
  "filter": { "country_code": "US" }
}
```

---

### Extended BIN Database

```http
POST /extended/bin-db/lookup
```

Lookup dans la base de données BIN étendue.

**Request Body**:

```json
{
  "bin": "411111"
}
```

**Réponse 200**:

```json
{
  "bin": "411111",
  "found": true,
  "bank_name": "JPMorgan Chase",
  "country": "United States",
  "country_code": "US",
  "card_brand": "visa",
  "card_type": "credit",
  "card_level": "signature",
  "is_prepaid": false,
  "is_virtual": false,
  "three_ds_likely": true,
  "success_rate": 72.5,
  "total_tests": 150,
  "notes": "High success rate with US merchants"
}
```

---

### Mettre à jour BIN

```http
PUT /extended/bin-db/update
```

**Request Body**:

```json
{
  "bin": "411111",
  "bank_name": "Chase Bank",
  "country": "US",
  "card_brand": "visa",
  "card_type": "credit",
  "three_ds_likely": true,
  "notes": "Updated info"
}
```

**Réponse 200**:

```json
{
  "success": true,
  "bin": "411111"
}
```

---

### Blacklister un BIN

```http
POST /extended/bin-db/blacklist
```

**Request Body**:

```json
{
  "bin": "411111",
  "reason": "Always declined"
}
```

**Réponse 200**:

```json
{
  "success": true,
  "bin": "411111",
  "blacklisted": true
}
```

---

### Meilleurs BINs

```http
GET /extended/bin-db/best
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 20 | Nombre de BINs |

**Réponse 200**:

```json
{
  "bins": [
    {
      "bin": "411111",
      "bank_name": "Chase",
      "success_rate": 85.0,
      "total_tests": 200,
      "country": "US"
    }
  ],
  "count": 20
}
```

---

## 3D Secure

> Requiert le module `threeds_handler` ou `threeds_advanced`.

### Détecter 3DS

```http
POST /advanced/3ds/detect
```

Détecte la présence de 3D Secure dans le contenu d'une page.

**Request Body**:

```json
{
  "content": "<html>...3D Secure verification required...</html>",
  "site": "amazon.com"
}
```

**Réponse 200**:

```json
{
  "detected": true,
  "version": "2.1",
  "flow": "challenge",
  "provider": "visa",
  "otp_type": "sms",
  "confidence": 0.95
}
```

---

### Vérifier un site

```http
GET /advanced/3ds/site/{site_name}
```

**Réponse 200**:

```json
{
  "site": "amazon.com",
  "requires_3ds": true,
  "info": {
    "version": "2.1",
    "usually_frictionless": true,
    "otp_type": "push"
  }
}
```

---

### Cartes 3DS

```http
GET /advanced/3ds/cards
```

Retourne les cartes qui ont déclenché 3DS.

**Réponse 200**:

```json
{
  "cards": ["card_abc123", "card_def456"],
  "count": 25
}
```

---

### Marquer une carte 3DS

```http
POST /advanced/3ds/mark
```

**Request Body**:

```json
{
  "card_id": "card_abc123",
  "site": "amazon.com"
}
```

**Réponse 200**:

```json
{
  "success": true
}
```

---

### Statistiques 3DS

```http
GET /advanced/3ds/statistics
```

**Réponse 200**:

```json
{
  "total_3ds_events": 150,
  "by_version": {
    "1.0": 20,
    "2.1": 100,
    "2.2": 30
  },
  "by_flow": {
    "frictionless": 80,
    "challenge": 70
  },
  "success_rate_with_3ds": 65.0,
  "success_rate_without_3ds": 55.0
}
```

---

### 3D Secure Advanced

```http
POST /3ds/detect
```

Détection avancée de 3DS.

**Request Body**:

```json
{
  "content": "<html>...</html>",
  "url": "https://checkout.example.com/3ds"
}
```

**Réponse 200**:

```json
{
  "detected": true,
  "version": "2.2",
  "flow": "challenge",
  "provider": "mastercard_identity_check",
  "otp_type": "push",
  "confidence": 0.98,
  "elements_found": ["3ds-iframe", "challenge-form"]
}
```

---

### Prédiction 3DS

```http
POST /3ds/predict
```

Prédit la probabilité de 3DS pour une carte.

**Request Body**:

```json
{
  "card_number": "4111111111111111",
  "site_name": "amazon.com"
}
```

**Réponse 200**:

```json
{
  "likelihood": 0.75,
  "reason": "BIN known to trigger 3DS on this site",
  "recommendation": "Consider using a different card",
  "bin_3ds_rate": 0.80,
  "site_3ds_rate": 0.70
}
```

---

### Profil 3DS par BIN

```http
GET /3ds/bin/{bin6}
```

**Réponse 200**:

```json
{
  "bin": "411111",
  "profile": {
    "bank_name": "Chase",
    "country": "US",
    "always_3ds": false,
    "usually_frictionless": true,
    "usual_version": "2.1",
    "usual_otp_type": "push"
  },
  "score": 0.35
}
```

---

### Cartes sans 3DS

```http
GET /3ds/cards/3ds-free
```

Retourne les cartes qui passent généralement sans 3DS.

**Réponse 200**:

```json
{
  "cards": [
    { "id": "card_abc123", "bin": "411111", "3ds_rate": 0.1 }
  ],
  "count": 15
}
```

---

### Enregistrer événement 3DS

```http
POST /3ds/record
```

**Request Body**:

```json
{
  "card_number": "4111111111111111",
  "site_name": "amazon.com",
  "detected": true,
  "version": "2.1",
  "flow": "challenge",
  "success": true
}
```

**Réponse 200**:

```json
{
  "success": true
}
```

---

### Vérifier skip 3DS

```http
POST /3ds/should-skip
```

Vérifie si une carte devrait être évitée à cause du 3DS.

**Request Body**:

```json
{
  "card_number": "4111111111111111"
}
```

**Réponse 200**:

```json
{
  "should_skip": false,
  "reason": null
}
```

---

### Types et versions 3DS

```http
GET /3ds/versions
```

**Réponse 200**:

```json
{
  "versions": ["1.0", "2.1", "2.2"],
  "flows": ["frictionless", "challenge", "decoupled"],
  "providers": ["visa_secure", "mastercard_identity_check", "amex_safekey"],
  "otp_types": ["sms", "email", "push", "app"]
}
```

---

## Site Analysis

> Requiert le module `extended_features`.

### Profil de site

```http
GET /extended/site/profile/{site_name}
```

**Réponse 200**:

```json
{
  "site_name": "amazon.com",
  "found": true,
  "psp": "stripe",
  "antifraud": "riskified",
  "requires_avs": true,
  "requires_3ds": true,
  "success_rate": 62.5,
  "total_tests": 200,
  "best_bins": ["411111", "552222"],
  "worst_bins": ["370000"],
  "recommended": true
}
```

---

### Détecter PSP et anti-fraude

```http
POST /extended/site/detect
```

**Request Body**:

```json
{
  "content": "<html>...stripe.js...</html>",
  "network_requests": [
    "https://js.stripe.com/v3/",
    "https://beacon.riskified.com/"
  ]
}
```

**Réponse 200**:

```json
{
  "psp": "stripe",
  "antifraud": "riskified"
}
```

---

### Sites recommandés

```http
GET /extended/site/recommended
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | integer | 10 | Nombre de sites |

**Réponse 200**:

```json
{
  "sites": [
    {
      "site_name": "amazon.com",
      "success_rate": 65.0,
      "ease_of_use": 8,
      "recommendation_score": 85
    }
  ],
  "count": 10
}
```

---

### Statistiques sites

```http
GET /extended/site/statistics
```

**Réponse 200**:

```json
{
  "total_sites": 50,
  "by_psp": {
    "stripe": 20,
    "adyen": 15,
    "paypal": 10
  },
  "by_antifraud": {
    "riskified": 12,
    "signifyd": 8,
    "none": 20
  },
  "avg_success_rate": 55.0
}
```

---

## ML Predictions

> Machine Learning pour la prédiction de succès.

### Entraîner le modèle

```http
POST /ml/train
```

Entraîne le modèle ML sur les résultats historiques.

**Réponse 200**:

```json
{
  "success": true,
  "trained_on": 5000
}
```

---

### Prédire le succès

```http
POST /ml/predict
```

**Request Body**:

```json
{
  "card": {
    "number": "4111111111111111",
    "type": "visa",
    "bin": "411111"
  },
  "site_name": "amazon.com"
}
```

**Réponse 200**:

```json
{
  "success_probability": 0.72,
  "confidence": 0.85,
  "factors": {
    "bin_success_rate": 0.75,
    "site_success_rate": 0.65,
    "card_type_factor": 0.80
  },
  "recommendation": "Good chance of success"
}
```

---

### Meilleur site pour une carte

```http
POST /ml/best-site
```

**Request Body**:

```json
{
  "card": {
    "number": "4111111111111111",
    "type": "visa"
  },
  "sites": ["amazon.com", "ebay.com", "walmart.com"]
}
```

**Réponse 200**:

```json
{
  "best_site": "amazon.com",
  "probability": 0.78,
  "rankings": [
    { "site": "amazon.com", "probability": 0.78 },
    { "site": "walmart.com", "probability": 0.65 },
    { "site": "ebay.com", "probability": 0.52 }
  ]
}
```

---

### Analyser une erreur

```http
POST /ml/analyze-error
```

Analyse NLP d'un message d'erreur.

**Request Body**:

```json
{
  "message": "Your card was declined. Please try a different payment method."
}
```

**Réponse 200**:

```json
{
  "error_code": "DECLINED_GENERIC",
  "category": "card_declined",
  "confidence": 0.92,
  "is_retryable": true,
  "suggested_action": "Try with a different card",
  "similar_errors": ["DECLINED_DO_NOT_HONOR", "DECLINED_CALL_ISSUER"]
}
```

---

### Détecter les anomalies

```http
GET /ml/anomalies
```

Détecte les anomalies dans les résultats récents.

**Réponse 200**:

```json
{
  "alerts": [
    {
      "type": "success_rate_drop",
      "site": "amazon.com",
      "current_rate": 0.30,
      "expected_rate": 0.65,
      "severity": "high"
    },
    {
      "type": "new_error_pattern",
      "error": "BOT_DETECTED",
      "frequency": 15,
      "severity": "medium"
    }
  ],
  "count": 2
}
```

---

### Statut ML

```http
GET /ml/status
```

**Réponse 200**:

```json
{
  "model_trained": true,
  "last_training": "2026-02-06T12:00:00Z",
  "training_samples": 5000,
  "accuracy": 0.78,
  "features_used": ["bin", "card_type", "site", "hour", "day_of_week"]
}
```

---

## Recommendations

### Overview des recommandations

```http
GET /recommendations/overview
```

**Réponse 200**:

```json
{
  "top_bins": [
    { "bin": "411111", "rate": 85.0, "tests": 50 }
  ],
  "top_sites": [
    { "site": "amazon.com", "rate": 65.0, "tests": 100 }
  ],
  "untested_cards_count": 25,
  "total_bins_tested": 45,
  "total_sites_tested": 12,
  "threeds_summary": {
    "with_3ds": 120,
    "without_3ds": 380,
    "success_rate_with_3ds": 45.0,
    "success_rate_without_3ds": 62.0
  },
  "recommendations": [
    "Top BIN: 411111 (85.0% success)",
    "Top Site: amazon.com (65.0% success)",
    "25 cards never tested - consider testing them"
  ]
}
```

---

### Recommandations BIN×Site

```http
GET /recommendations/bin-site
```

Matrice de recommandations BIN×Site.

**Réponse 200**:

```json
{
  "bin_recommendations": [
    {
      "bin": "411111",
      "total_tests": 100,
      "total_success": 75,
      "overall_rate": 75.0,
      "best_sites": [
        { "site": "amazon.com", "rate": 90.0, "tests": 20 }
      ],
      "worst_sites": [
        { "site": "ebay.com", "rate": 25.0, "tests": 10 }
      ],
      "sites_tested": 5
    }
  ],
  "site_best_bins": {
    "amazon.com": [
      { "bin": "411111", "rate": 90.0, "tests": 20 }
    ]
  },
  "matrix_summary": {
    "total_bins": 45,
    "total_sites": 12,
    "total_results": 500
  }
}
```

---

### Meilleur BIN pour un site

```http
GET /recommendations/best-bin-for-site/{site_name}
```

**Réponse 200**:

```json
{
  "site": "amazon.com",
  "total_tests": 150,
  "bins": [
    {
      "bin": "411111",
      "success_rate": 90.0,
      "tests": 20,
      "successes": 18,
      "top_errors": [["CVV_INVALID", 1]],
      "recommendation": "excellent"
    }
  ],
  "best_bin": { ... },
  "avoid_bins": [ ... ]
}
```

---

### Meilleur site pour un BIN

```http
GET /recommendations/best-site-for-bin/{bin6}
```

**Réponse 200**:

```json
{
  "bin": "411111",
  "total_tests": 80,
  "sites": [
    {
      "site": "amazon.com",
      "success_rate": 90.0,
      "tests": 20,
      "threeds_rate": 10.0,
      "recommendation": "excellent"
    }
  ],
  "best_site": { ... },
  "avoid_sites": [ ... ],
  "threeds_info": { ... }
}
```

---

## Auth Mode

> Mode authentification seule (auth-only testing).

### Statut Auth Mode

```http
GET /auth/mode
```

**Réponse 200**:

```json
{
  "auth_only_mode": true,
  "statistics": {
    "total_auths": 500,
    "success": 350,
    "failed": 150,
    "rate": 70.0
  }
}
```

---

### Activer/Désactiver Auth Mode

```http
POST /auth/mode
```

**Request Body**:

```json
{
  "enabled": true
}
```

**Réponse 200**:

```json
{
  "success": true,
  "auth_only_mode": true
}
```

---

### Sites Auth

```http
GET /auth/sites
```

**Query Parameters**:

| Paramètre | Type | Description |
|-----------|------|-------------|
| `type` | string | Type d'auth (`auth_only`, `preauth`, `zero_auth`) |

**Réponse 200**:

```json
{
  "sites": [
    {
      "name": "stripe_test",
      "url": "https://stripe.com/test",
      "auth_type": "auth_only",
      "psp": "stripe",
      "min_amount": 0,
      "max_amount": 1,
      "currency": "USD",
      "requires_account": false,
      "supports_void": true
    }
  ],
  "count": 15
}
```

---

### Ajouter un site Auth

```http
POST /auth/sites
```

**Request Body**:

```json
{
  "name": "my_auth_site",
  "url": "https://example.com/auth",
  "auth_type": "zero_auth",
  "psp": "stripe",
  "currency": "USD"
}
```

**Réponse 201**:

```json
{
  "name": "my_auth_site",
  "url": "https://example.com/auth",
  ...
}
```

---

### Supprimer un site Auth

```http
DELETE /auth/sites/{site_name}
```

---

### Sites Auth recommandés

```http
GET /auth/sites/recommended
```

**Réponse 200**:

```json
{
  "sites": [
    {
      "name": "stripe_test",
      "success_rate": 85.0,
      "speed_ms": 1200
    }
  ],
  "count": 10
}
```

---

### Résultats Auth

```http
GET /auth/results
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `card_id` | string | - | Filtrer par carte |
| `limit` | integer | 100 | Nombre de résultats |

---

### Types d'Auth

```http
GET /auth/types
```

**Réponse 200**:

```json
{
  "types": ["auth_only", "preauth", "zero_auth", "avs_only"]
}
```

---

## Quality & Validation

### Rapport qualité

```http
GET /quality/report
```

**Réponse 200**:

```json
{
  "total_cards": 150,
  "valid_cards": 140,
  "issues": {
    "expired": 5,
    "invalid_number": 2,
    "missing_cvv": 3
  },
  "quality_score": 93.3
}
```

---

### Cartes dupliquées

```http
GET /quality/duplicates
```

**Réponse 200**:

```json
{
  "duplicates": [
    {
      "number": "4111111111111111",
      "card_ids": ["card_abc", "card_def"]
    }
  ],
  "count": 3
}
```

---

### Cartes expirées

```http
GET /quality/expired
```

**Réponse 200**:

```json
{
  "expired_card_ids": ["card_abc", "card_xyz"],
  "count": 5
}
```

---

### Cartes expirant bientôt

```http
GET /quality/expiring-soon
```

**Query Parameters**:

| Paramètre | Type | Default | Description |
|-----------|------|---------|-------------|
| `days` | integer | 30 | Jours avant expiration |

**Réponse 200**:

```json
{
  "expiring": [
    { "card_id": "card_abc", "exp_date": "02/2026", "days_left": 15 }
  ],
  "count": 12,
  "within_days": 30
}
```

---

## Codes d'erreur API

| Code | HTTP | Description |
|------|------|-------------|
| `MODULE_NOT_LOADED` | 503 | Le module requis n'est pas chargé |
| `INVALID_REQUEST` | 400 | Requête invalide |
| `NOT_FOUND` | 404 | Ressource non trouvée |
| `RATE_LIMITED` | 429 | Limite de requêtes atteinte |

**Exemple d'erreur**:

```json
{
  "error": "Module 'bin_checker' not loaded",
  "hint": "Enable it in config: modules.bin_checker = true"
}
```

---

Voir aussi:
- [Card Checker API](./card-checker-api.md) pour les endpoints de base
- [Errors](./errors.md) pour la liste complète des codes d'erreur
