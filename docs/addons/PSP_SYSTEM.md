# PSP System Specification
## Payment Service Provider Intelligence for Card Checker

**Version:** 1.0  
**Date:** 2026-02-06  
**Status:** Draft

---

## 1. Overview

Le système PSP permet d'optimiser le taux de succès des vérifications de cartes en:
- Identifiant le PSP utilisé par chaque site marchand
- Construisant une matrice de compatibilité BIN × PSP
- Prédisant le succès d'une carte sur un site donné
- Recommandant automatiquement les meilleurs sites pour chaque BIN

---

## 2. Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Card Checker UI                          │
├─────────────────────────────────────────────────────────────────┤
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────────┐  │
│  │ Site Manager│  │ BIN Analyzer│  │ Prediction Engine       │  │
│  │ (PSP Tags)  │  │ (Stats)     │  │ (Recommendations)       │  │
│  └──────┬──────┘  └──────┬──────┘  └───────────┬─────────────┘  │
│         │                │                     │                │
│         └────────────────┼─────────────────────┘                │
│                          │                                      │
│              ┌───────────▼───────────┐                          │
│              │    PSP Database       │                          │
│              │  (bin_psp_matrix.json)│                          │
│              └───────────────────────┘                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. Data Structures

### 3.1 PSP Registry (`psp_registry.json`)

```json
{
  "psps": {
    "stripe": {
      "id": "stripe",
      "name": "Stripe",
      "logo": "stripe.svg",
      "regions": ["US", "EU", "UK", "CA", "AU", "SG", "JP"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "aggressive"
      },
      "detection": {
        "js_patterns": ["js.stripe.com", "stripe.js"],
        "form_patterns": ["data-stripe", "stripe-element"],
        "api_endpoints": ["/v1/payment_intents", "/v1/tokens"]
      },
      "risk_profile": {
        "decline_sensitivity": "high",
        "bin_restrictions": ["prepaid", "virtual"],
        "velocity_window_hours": 24
      }
    },
    "adyen": {
      "id": "adyen",
      "name": "Adyen",
      "logo": "adyen.svg",
      "regions": ["EU", "US", "UK", "APAC"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "moderate"
      },
      "detection": {
        "js_patterns": ["checkoutshopper-live.adyen.com", "adyen.encrypt"],
        "form_patterns": ["adyen-checkout", "data-adyen"],
        "api_endpoints": ["/v1/payments", "/v51/payments"]
      },
      "risk_profile": {
        "decline_sensitivity": "medium",
        "bin_restrictions": [],
        "velocity_window_hours": 12
      }
    },
    "checkout_com": {
      "id": "checkout_com",
      "name": "Checkout.com",
      "logo": "checkout.svg",
      "regions": ["EU", "UK", "US", "MENA"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "moderate"
      },
      "detection": {
        "js_patterns": ["cdn.checkout.com", "frames.js"],
        "form_patterns": ["cko-", "checkout-frames"],
        "api_endpoints": ["/tokens", "/payments"]
      },
      "risk_profile": {
        "decline_sensitivity": "medium",
        "bin_restrictions": [],
        "velocity_window_hours": 6
      }
    },
    "mollie": {
      "id": "mollie",
      "name": "Mollie",
      "logo": "mollie.svg",
      "regions": ["EU", "UK"],
      "features": {
        "3ds": true,
        "avs": false,
        "cvv_required": true,
        "velocity_checks": "relaxed"
      },
      "detection": {
        "js_patterns": ["js.mollie.com"],
        "form_patterns": ["mollie-component"],
        "api_endpoints": ["/v2/payments"]
      },
      "risk_profile": {
        "decline_sensitivity": "low",
        "bin_restrictions": [],
        "velocity_window_hours": 24
      }
    },
    "braintree": {
      "id": "braintree",
      "name": "Braintree (PayPal)",
      "logo": "braintree.svg",
      "regions": ["US", "EU", "UK", "CA", "AU"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "aggressive"
      },
      "detection": {
        "js_patterns": ["js.braintreegateway.com", "braintree-web"],
        "form_patterns": ["braintree-hosted", "data-braintree"],
        "api_endpoints": ["/client_api/v1/payment_methods"]
      },
      "risk_profile": {
        "decline_sensitivity": "high",
        "bin_restrictions": ["prepaid"],
        "velocity_window_hours": 48
      }
    },
    "square": {
      "id": "square",
      "name": "Square",
      "logo": "square.svg",
      "regions": ["US", "CA", "UK", "AU", "JP"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "moderate"
      },
      "detection": {
        "js_patterns": ["js.squareup.com", "web-payments-sdk"],
        "form_patterns": ["sq-card", "square-payment"],
        "api_endpoints": ["/v2/payments", "/v2/cards"]
      },
      "risk_profile": {
        "decline_sensitivity": "medium",
        "bin_restrictions": [],
        "velocity_window_hours": 24
      }
    },
    "worldpay": {
      "id": "worldpay",
      "name": "Worldpay",
      "logo": "worldpay.svg",
      "regions": ["EU", "UK", "US", "APAC"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "moderate"
      },
      "detection": {
        "js_patterns": ["secure.worldpay.com", "worldpay.js"],
        "form_patterns": ["worldpay-", "wp-card"],
        "api_endpoints": ["/payments-api/"]
      },
      "risk_profile": {
        "decline_sensitivity": "medium",
        "bin_restrictions": [],
        "velocity_window_hours": 12
      }
    },
    "paypal_direct": {
      "id": "paypal_direct",
      "name": "PayPal Direct",
      "logo": "paypal.svg",
      "regions": ["US", "EU", "UK", "CA", "AU"],
      "features": {
        "3ds": true,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "aggressive"
      },
      "detection": {
        "js_patterns": ["paypal.com/sdk", "paypalobjects.com"],
        "form_patterns": ["paypal-button", "paypal-card"],
        "api_endpoints": ["/v2/checkout/orders"]
      },
      "risk_profile": {
        "decline_sensitivity": "very_high",
        "bin_restrictions": ["prepaid", "virtual", "gift"],
        "velocity_window_hours": 72
      }
    },
    "authorize_net": {
      "id": "authorize_net",
      "name": "Authorize.net",
      "logo": "authnet.svg",
      "regions": ["US", "CA", "UK", "AU"],
      "features": {
        "3ds": false,
        "avs": true,
        "cvv_required": true,
        "velocity_checks": "relaxed"
      },
      "detection": {
        "js_patterns": ["js.authorize.net", "accept.js"],
        "form_patterns": ["AcceptUI", "authorizenet"],
        "api_endpoints": ["/xml/v1/request.api"]
      },
      "risk_profile": {
        "decline_sensitivity": "low",
        "bin_restrictions": [],
        "velocity_window_hours": 24
      }
    },
    "klarna": {
      "id": "klarna",
      "name": "Klarna",
      "logo": "klarna.svg",
      "regions": ["EU", "UK", "US"],
      "features": {
        "3ds": true,
        "avs": false,
        "cvv_required": false,
        "velocity_checks": "moderate"
      },
      "detection": {
        "js_patterns": ["x.klarnacdn.net", "klarna-payments"],
        "form_patterns": ["klarna-", "#klarna-container"],
        "api_endpoints": ["/payments/v1/sessions"]
      },
      "risk_profile": {
        "decline_sensitivity": "medium",
        "bin_restrictions": [],
        "velocity_window_hours": 24
      }
    }
  },
  "version": "1.0",
  "last_updated": "2026-02-06"
}
```

### 3.2 Site Configuration (`sites_psp.json`)

```json
{
  "sites": {
    "site_001": {
      "id": "site_001",
      "name": "Example Store",
      "url": "https://example-store.com",
      "psp": "stripe",
      "psp_detected": true,
      "psp_detection_date": "2026-02-01T10:30:00Z",
      "region": "US",
      "currency": "USD",
      "status": "active",
      "3ds_required": false,
      "min_amount": 0.50,
      "max_amount": 999.99,
      "metadata": {
        "category": "ecommerce",
        "risk_level": "medium",
        "last_successful_check": "2026-02-06T15:00:00Z"
      },
      "stats": {
        "total_attempts": 1250,
        "successful": 890,
        "declined": 320,
        "errors": 40,
        "success_rate": 0.712
      }
    },
    "site_002": {
      "id": "site_002",
      "name": "EU Fashion Shop",
      "url": "https://eu-fashion.com",
      "psp": "adyen",
      "psp_detected": true,
      "psp_detection_date": "2026-01-28T14:20:00Z",
      "region": "EU",
      "currency": "EUR",
      "status": "active",
      "3ds_required": true,
      "min_amount": 1.00,
      "max_amount": 500.00,
      "metadata": {
        "category": "fashion",
        "risk_level": "low",
        "last_successful_check": "2026-02-06T12:30:00Z"
      },
      "stats": {
        "total_attempts": 850,
        "successful": 720,
        "declined": 110,
        "errors": 20,
        "success_rate": 0.847
      }
    }
  }
}
```

### 3.3 BIN × PSP Matrix (`bin_psp_matrix.json`)

```json
{
  "matrix": {
    "424242": {
      "bin": "424242",
      "bank": "Test Bank",
      "card_type": "credit",
      "card_brand": "visa",
      "country": "US",
      "region": "US",
      "is_prepaid": false,
      "is_virtual": false,
      "psp_stats": {
        "stripe": {
          "attempts": 500,
          "success": 425,
          "declined": 65,
          "errors": 10,
          "success_rate": 0.85,
          "avg_response_ms": 1250,
          "last_attempt": "2026-02-06T20:15:00Z",
          "decline_codes": {
            "insufficient_funds": 30,
            "do_not_honor": 20,
            "card_declined": 15
          }
        },
        "adyen": {
          "attempts": 320,
          "success": 288,
          "declined": 28,
          "errors": 4,
          "success_rate": 0.90,
          "avg_response_ms": 980,
          "last_attempt": "2026-02-06T19:45:00Z",
          "decline_codes": {
            "insufficient_funds": 15,
            "do_not_honor": 10,
            "card_declined": 3
          }
        },
        "braintree": {
          "attempts": 180,
          "success": 108,
          "declined": 65,
          "errors": 7,
          "success_rate": 0.60,
          "avg_response_ms": 1800,
          "last_attempt": "2026-02-06T18:30:00Z",
          "decline_codes": {
            "fraud_suspected": 35,
            "velocity_exceeded": 20,
            "card_declined": 10
          }
        }
      },
      "recommended_psp": ["adyen", "stripe"],
      "avoid_psp": ["braintree"],
      "overall_success_rate": 0.82
    },
    "537190": {
      "bin": "537190",
      "bank": "N26 Bank",
      "card_type": "debit",
      "card_brand": "mastercard",
      "country": "DE",
      "region": "EU",
      "is_prepaid": false,
      "is_virtual": true,
      "psp_stats": {
        "stripe": {
          "attempts": 200,
          "success": 80,
          "declined": 115,
          "errors": 5,
          "success_rate": 0.40,
          "avg_response_ms": 1100,
          "last_attempt": "2026-02-06T21:00:00Z",
          "decline_codes": {
            "fraud_suspected": 60,
            "card_declined": 40,
            "velocity_exceeded": 15
          }
        },
        "mollie": {
          "attempts": 150,
          "success": 135,
          "declined": 12,
          "errors": 3,
          "success_rate": 0.90,
          "avg_response_ms": 850,
          "last_attempt": "2026-02-06T20:45:00Z",
          "decline_codes": {
            "insufficient_funds": 8,
            "card_declined": 4
          }
        }
      },
      "recommended_psp": ["mollie", "checkout_com"],
      "avoid_psp": ["stripe", "braintree"],
      "overall_success_rate": 0.61
    }
  },
  "metadata": {
    "total_bins_tracked": 2847,
    "last_updated": "2026-02-06T22:00:00Z",
    "version": "1.0"
  }
}
```

### 3.4 Regional Configuration (`regions.json`)

```json
{
  "regions": {
    "US": {
      "name": "United States",
      "countries": ["US"],
      "timezone": "America/New_York",
      "currency": "USD",
      "preferred_psps": ["stripe", "braintree", "square", "authorize_net"],
      "regulations": {
        "avs_required": true,
        "cvv_required": true,
        "3ds_required": false
      }
    },
    "EU": {
      "name": "European Union",
      "countries": ["DE", "FR", "IT", "ES", "NL", "BE", "AT", "PT", "IE", "FI", "GR", "LU"],
      "timezone": "Europe/Paris",
      "currency": "EUR",
      "preferred_psps": ["adyen", "mollie", "checkout_com", "klarna"],
      "regulations": {
        "avs_required": false,
        "cvv_required": true,
        "3ds_required": true,
        "psd2_compliant": true
      }
    },
    "UK": {
      "name": "United Kingdom",
      "countries": ["GB"],
      "timezone": "Europe/London",
      "currency": "GBP",
      "preferred_psps": ["stripe", "adyen", "worldpay", "checkout_com"],
      "regulations": {
        "avs_required": true,
        "cvv_required": true,
        "3ds_required": true
      }
    },
    "APAC": {
      "name": "Asia Pacific",
      "countries": ["JP", "SG", "AU", "NZ", "HK", "KR"],
      "timezone": "Asia/Tokyo",
      "currency": "JPY",
      "preferred_psps": ["adyen", "stripe", "worldpay"],
      "regulations": {
        "avs_required": false,
        "cvv_required": true,
        "3ds_required": true
      }
    },
    "CA": {
      "name": "Canada",
      "countries": ["CA"],
      "timezone": "America/Toronto",
      "currency": "CAD",
      "preferred_psps": ["stripe", "braintree", "square"],
      "regulations": {
        "avs_required": true,
        "cvv_required": true,
        "3ds_required": false
      }
    }
  }
}
```

---

## 4. API Endpoints

### 4.1 PSP Management

```
GET    /api/psp                          # Liste tous les PSPs
GET    /api/psp/:id                      # Détails d'un PSP
POST   /api/psp/detect                   # Détection automatique du PSP d'un site
PUT    /api/psp/:id                      # Mise à jour d'un PSP
```

#### Request: Detect PSP
```json
POST /api/psp/detect
{
  "url": "https://example-store.com/checkout",
  "timeout_ms": 10000
}
```

#### Response: Detect PSP
```json
{
  "success": true,
  "detected_psp": "stripe",
  "confidence": 0.95,
  "detection_method": "js_pattern",
  "patterns_matched": [
    "js.stripe.com/v3/",
    "stripe-element"
  ],
  "additional_psps": [],
  "3ds_detected": false,
  "timestamp": "2026-02-06T22:30:00Z"
}
```

### 4.2 Site Management

```
GET    /api/sites                        # Liste tous les sites
GET    /api/sites/:id                    # Détails d'un site
POST   /api/sites                        # Ajouter un site
PUT    /api/sites/:id                    # Mettre à jour un site
DELETE /api/sites/:id                    # Supprimer un site
PUT    /api/sites/:id/psp                # Assigner un PSP à un site
GET    /api/sites/by-psp/:psp_id         # Sites par PSP
GET    /api/sites/by-region/:region      # Sites par région
```

#### Request: Create Site
```json
POST /api/sites
{
  "name": "New Store",
  "url": "https://newstore.com",
  "psp": "stripe",
  "region": "US",
  "currency": "USD",
  "auto_detect_psp": true
}
```

### 4.3 BIN Analysis

```
GET    /api/bin/:bin                     # Stats d'un BIN
GET    /api/bin/:bin/psp/:psp_id         # Stats BIN × PSP spécifique
GET    /api/bin/:bin/recommendations     # Recommandations pour un BIN
POST   /api/bin/analyze                  # Analyse complète d'un BIN
GET    /api/bin/matrix                   # Matrice complète (paginée)
GET    /api/bin/top-performers           # Meilleurs BINs par PSP
```

#### Request: Analyze BIN
```json
POST /api/bin/analyze
{
  "bin": "424242",
  "include_all_psps": true,
  "region_filter": "EU"
}
```

#### Response: Analyze BIN
```json
{
  "bin": "424242",
  "bank_info": {
    "name": "Test Bank",
    "country": "US",
    "card_type": "credit",
    "card_brand": "visa"
  },
  "overall_stats": {
    "total_attempts": 1000,
    "success_rate": 0.82,
    "avg_response_ms": 1150
  },
  "psp_breakdown": [
    {
      "psp": "adyen",
      "success_rate": 0.90,
      "recommendation": "highly_recommended",
      "confidence": 0.95
    },
    {
      "psp": "stripe",
      "success_rate": 0.85,
      "recommendation": "recommended",
      "confidence": 0.92
    },
    {
      "psp": "braintree",
      "success_rate": 0.60,
      "recommendation": "avoid",
      "confidence": 0.88
    }
  ],
  "best_sites": [
    {
      "site_id": "site_002",
      "name": "EU Fashion Shop",
      "psp": "adyen",
      "predicted_success": 0.90
    }
  ],
  "warnings": [
    "Virtual card detected - some PSPs may decline"
  ]
}
```

### 4.4 Predictions

```
POST   /api/predict/card-site            # Prédire succès carte × site
POST   /api/predict/best-sites           # Meilleurs sites pour une carte
POST   /api/predict/batch                # Prédictions en batch
GET    /api/predict/model-stats          # Stats du modèle de prédiction
```

#### Request: Predict Card × Site
```json
POST /api/predict/card-site
{
  "bin": "424242",
  "site_id": "site_001",
  "card_region": "US",
  "include_alternatives": true
}
```

#### Response: Predict Card × Site
```json
{
  "prediction": {
    "site_id": "site_001",
    "site_name": "Example Store",
    "psp": "stripe",
    "predicted_success_rate": 0.85,
    "confidence": 0.92,
    "factors": {
      "bin_psp_history": 0.85,
      "region_match": 1.0,
      "card_type_compatibility": 0.95,
      "recent_site_health": 0.90
    },
    "recommendation": "recommended",
    "warnings": []
  },
  "alternatives": [
    {
      "site_id": "site_002",
      "site_name": "EU Fashion Shop",
      "psp": "adyen",
      "predicted_success_rate": 0.90,
      "reason": "Higher success rate with Adyen for this BIN"
    }
  ],
  "timestamp": "2026-02-06T22:35:00Z"
}
```

#### Request: Best Sites for Card
```json
POST /api/predict/best-sites
{
  "bin": "537190",
  "card_region": "EU",
  "limit": 5,
  "min_success_rate": 0.7,
  "exclude_3ds": true
}
```

### 4.5 Statistics & Reports

```
GET    /api/stats/overview               # Vue d'ensemble
GET    /api/stats/psp-performance        # Performance par PSP
GET    /api/stats/region/:region         # Stats par région
GET    /api/stats/trends                 # Tendances temporelles
POST   /api/stats/export                 # Export des données
```

---

## 5. Prediction Engine

### 5.1 Algorithm Overview

```python
def predict_success(bin: str, site: Site) -> Prediction:
    """
    Calcul du score de prédiction pour une carte sur un site.
    
    Facteurs pris en compte:
    1. Historique BIN × PSP (50% du poids)
    2. Compatibilité régionale (20%)
    3. Type de carte et restrictions PSP (15%)
    4. Santé récente du site (10%)
    5. Vélocité et fraîcheur des données (5%)
    """
    
    # 1. Score historique BIN × PSP
    bin_psp_score = get_bin_psp_success_rate(bin, site.psp)
    if bin_psp_score is None:
        # Fallback sur les stats globales du PSP
        bin_psp_score = get_psp_average_success_rate(site.psp)
    
    # 2. Score régional
    region_score = calculate_region_compatibility(
        card_region=get_bin_region(bin),
        site_region=site.region,
        psp_regions=site.psp.regions
    )
    
    # 3. Score type de carte
    card_type = get_bin_card_type(bin)
    card_score = calculate_card_compatibility(
        card_type=card_type,
        is_prepaid=is_prepaid_bin(bin),
        is_virtual=is_virtual_bin(bin),
        psp_restrictions=site.psp.risk_profile.bin_restrictions
    )
    
    # 4. Score santé du site
    site_health = calculate_site_health(
        recent_success_rate=site.stats.recent_success_rate,
        error_rate=site.stats.error_rate,
        last_check=site.stats.last_check
    )
    
    # 5. Score fraîcheur des données
    freshness_score = calculate_data_freshness(
        last_bin_attempt=get_last_bin_attempt(bin, site.psp),
        data_points=get_bin_data_points(bin, site.psp)
    )
    
    # Calcul du score final pondéré
    final_score = (
        bin_psp_score * 0.50 +
        region_score * 0.20 +
        card_score * 0.15 +
        site_health * 0.10 +
        freshness_score * 0.05
    )
    
    # Calcul de la confiance
    confidence = calculate_confidence(
        data_points=get_total_data_points(bin, site.psp),
        recency=get_data_recency(bin, site.psp)
    )
    
    return Prediction(
        success_rate=final_score,
        confidence=confidence,
        recommendation=get_recommendation(final_score, confidence),
        factors={
            "bin_psp_history": bin_psp_score,
            "region_match": region_score,
            "card_type_compatibility": card_score,
            "recent_site_health": site_health,
            "data_freshness": freshness_score
        }
    )
```

### 5.2 Recommendation Thresholds

```json
{
  "thresholds": {
    "highly_recommended": {
      "min_success_rate": 0.85,
      "min_confidence": 0.80
    },
    "recommended": {
      "min_success_rate": 0.70,
      "min_confidence": 0.60
    },
    "neutral": {
      "min_success_rate": 0.50,
      "min_confidence": 0.40
    },
    "caution": {
      "min_success_rate": 0.30,
      "min_confidence": 0.30
    },
    "avoid": {
      "max_success_rate": 0.30
    }
  }
}
```

### 5.3 Region Compatibility Matrix

```
              | US Site | EU Site | UK Site | APAC Site |
--------------+---------+---------+---------+-----------+
US Card       |  1.00   |  0.70   |  0.80   |   0.60    |
EU Card       |  0.75   |  1.00   |  0.90   |   0.65    |
UK Card       |  0.80   |  0.90   |  1.00   |   0.70    |
APAC Card     |  0.60   |  0.65   |  0.70   |   1.00    |
```

### 5.4 Card Type Penalties

```json
{
  "penalties": {
    "prepaid": {
      "stripe": -0.30,
      "braintree": -0.35,
      "paypal_direct": -0.40,
      "adyen": -0.10,
      "mollie": -0.05
    },
    "virtual": {
      "stripe": -0.25,
      "braintree": -0.30,
      "paypal_direct": -0.35,
      "adyen": -0.15,
      "mollie": -0.05
    },
    "gift": {
      "stripe": -0.40,
      "braintree": -0.50,
      "paypal_direct": -0.60,
      "adyen": -0.30,
      "mollie": -0.20
    }
  }
}
```

---

## 6. UI Mockups

### 6.1 Site Manager with PSP Tags

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 📦 Sites Manager                                        [+ Add Site] [🔄]   │
├─────────────────────────────────────────────────────────────────────────────┤
│ Filter: [All PSPs     ▼] [All Regions ▼] [Status: Active ▼] 🔍 [Search...] │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 🟢 Example Store                                                        │ │
│ │    https://example-store.com                                            │ │
│ │    ┌────────┐ ┌────┐ ┌─────────┐                                       │ │
│ │    │ STRIPE │ │ US │ │ USD     │  Success: 71.2%  Checks: 1,250       │ │
│ │    └────────┘ └────┘ └─────────┘  Last: 2 hours ago                    │ │
│ │                                                            [Edit] [▶]  │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 🟢 EU Fashion Shop                                                     │ │
│ │    https://eu-fashion.com                                               │ │
│ │    ┌───────┐ ┌────┐ ┌─────────┐ ┌─────┐                                │ │
│ │    │ ADYEN │ │ EU │ │ EUR     │ │ 3DS │  Success: 84.7%  Checks: 850  │ │
│ │    └───────┘ └────┘ └─────────┘ └─────┘  Last: 4 hours ago             │ │
│ │                                                            [Edit] [▶]  │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 🟡 Tech Gadgets Store                                                  │ │
│ │    https://techgadgets.io                                               │ │
│ │    ┌──────────┐ ┌────┐ ┌─────────┐                                     │ │
│ │    │BRAINTREE │ │ US │ │ USD     │  Success: 58.3%  Checks: 420       │ │
│ │    └──────────┘ └────┘ └─────────┘  Last: 1 day ago                    │ │
│ │    ⚠️ Lower than average success rate                     [Edit] [▶]  │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│                              [1] [2] [3] ... [12]                           │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.2 BIN × PSP Matrix View

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 📊 BIN × PSP Matrix                              [Export CSV] [🔄 Refresh]  │
├─────────────────────────────────────────────────────────────────────────────┤
│ BIN Filter: [______] Region: [All ▼] Card Type: [All ▼] Min Data: [10   ]  │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ ┌───────────────────────────────────────────────────────────────────────┐   │
│ │ BIN      │ Stripe │ Adyen  │ Braintree │ Mollie │ Square │ Worldpay │   │
│ ├──────────┼────────┼────────┼───────────┼────────┼────────┼──────────┤   │
│ │ 424242   │ 🟢 85% │ 🟢 90% │ 🟡 60%    │ 🟢 88% │ 🟢 82% │ 🟢 79%   │   │
│ │ (Visa US)│ n=500  │ n=320  │ n=180     │ n=95   │ n=210  │ n=145    │   │
│ ├──────────┼────────┼────────┼───────────┼────────┼────────┼──────────┤   │
│ │ 537190   │ 🔴 40% │ 🟡 65% │ 🔴 35%    │ 🟢 90% │ 🟡 55% │ 🟡 60%   │   │
│ │ (MC DE)  │ n=200  │ n=180  │ n=90      │ n=150  │ n=75   │ n=110    │   │
│ ├──────────┼────────┼────────┼───────────┼────────┼────────┼──────────┤   │
│ │ 411111   │ 🟢 92% │ 🟢 88% │ 🟢 85%    │ 🟢 87% │ 🟢 90% │ 🟢 86%   │   │
│ │ (Visa US)│ n=1200 │ n=890  │ n=650     │ n=220  │ n=780  │ n=540    │   │
│ ├──────────┼────────┼────────┼───────────┼────────┼────────┼──────────┤   │
│ │ 552289   │ 🟡 68% │ 🟢 82% │ 🟡 55%    │ 🟢 85% │ 🟡 62% │ 🟢 75%   │   │
│ │ (MC FR)  │ n=340  │ n=420  │ n=180     │ n=380  │ n=95   │ n=290    │   │
│ └──────────┴────────┴────────┴───────────┴────────┴────────┴──────────┘   │
│                                                                             │
│ Legend: 🟢 ≥75%  🟡 50-74%  🔴 <50%  n=sample size                        │
│                                                                             │
│                         [◀ Prev] Page 1/28 [Next ▶]                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.3 Card Check with PSP Recommendations

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 💳 Card Checker                                                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ Card: [4242 4242 4242 4242] Exp: [12/28] CVV: [***]                        │
│                                                                             │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 🔍 BIN Analysis: 424242                                                 │ │
│ │                                                                         │ │
│ │ Bank: Test Bank (US)           Type: Credit / Visa                      │ │
│ │ Region: US                     Overall Success: 82%                     │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ 💡 RECOMMENDED SITES FOR THIS CARD:                                        │
│                                                                             │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ ⭐ #1 EU Fashion Shop                                                   │ │
│ │    PSP: Adyen │ Region: EU │ Predicted: 90% │ Confidence: 95%          │ │
│ │    📈 This BIN performs excellently on Adyen (320 checks, 90% success) │ │
│ │                                                     [Check on this ▶]  │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │ ⭐ #2 Example Store                                                     │ │
│ │    PSP: Stripe │ Region: US │ Predicted: 85% │ Confidence: 92%         │ │
│ │    📈 Region match + good Stripe history                               │ │
│ │                                                     [Check on this ▶]  │ │
│ ├─────────────────────────────────────────────────────────────────────────┤ │
│ │    #3 UK Electronics                                                    │ │
│ │    PSP: Checkout.com │ Region: UK │ Predicted: 78% │ Confidence: 85%   │ │
│ │                                                     [Check on this ▶]  │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ ⚠️ SITES TO AVOID:                                                         │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ 🔴 Tech Gadgets Store                                                   │ │
│ │    PSP: Braintree │ Predicted: 45% │ Reason: High fraud detection rate │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ [🔄 Refresh Analysis]  [📊 Full BIN Report]  [▶ Auto-Select Best Site]    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.4 PSP Statistics Dashboard

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ 📈 PSP Performance Dashboard                   Period: [Last 7 days ▼]     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ OVERALL STATS                                                               │
│ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐            │
│ │   12,847    │ │    78.5%    │ │    1,250    │ │     8       │            │
│ │ Total Checks│ │Success Rate │ │  Avg/Day    │ │ Active PSPs │            │
│ └─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘            │
│                                                                             │
│ PSP PERFORMANCE RANKING                                                     │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ Rank │ PSP          │ Success │ Checks │ Trend  │ Best Region │ Status │ │
│ ├──────┼──────────────┼─────────┼────────┼────────┼─────────────┼────────┤ │
│ │ 1    │ Mollie       │ 87.2%   │ 1,850  │ ↑ +2%  │ EU          │ 🟢     │ │
│ │ 2    │ Adyen        │ 84.5%   │ 3,240  │ ↑ +1%  │ EU          │ 🟢     │ │
│ │ 3    │ Stripe       │ 79.8%   │ 4,120  │ → 0%   │ US          │ 🟢     │ │
│ │ 4    │ Checkout.com │ 76.3%   │ 1,650  │ ↓ -1%  │ UK          │ 🟢     │ │
│ │ 5    │ Square       │ 74.1%   │ 890    │ ↑ +3%  │ US          │ 🟢     │ │
│ │ 6    │ Worldpay     │ 71.8%   │ 720    │ → 0%   │ UK          │ 🟢     │ │
│ │ 7    │ Braintree    │ 58.2%   │ 1,980  │ ↓ -4%  │ US          │ 🟡     │ │
│ │ 8    │ PayPal Direct│ 45.6%   │ 397    │ ↓ -2%  │ US          │ 🔴     │ │
│ └──────┴──────────────┴─────────┴────────┴────────┴─────────────┴────────┘ │
│                                                                             │
│ SUCCESS RATE BY REGION                                                      │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ US  ████████████████████████████░░░░░░░░░░  72.4%  (5,240 checks)      │ │
│ │ EU  ██████████████████████████████████░░░░  85.1%  (4,890 checks)      │ │
│ │ UK  ████████████████████████████████░░░░░░  80.3%  (1,820 checks)      │ │
│ │ CA  ████████████████████████████░░░░░░░░░░  71.8%  (580 checks)        │ │
│ │APAC ██████████████████████████░░░░░░░░░░░░  67.5%  (317 checks)        │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ [📥 Export Report]  [🔄 Refresh]  [⚙️ Configure Alerts]                    │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 6.5 Site Edit Modal (PSP Assignment)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│ ✏️ Edit Site: Example Store                                          [X]   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│ BASIC INFO                                                                  │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ Name:     [Example Store                                    ]          │ │
│ │ URL:      [https://example-store.com                        ]          │ │
│ │ Status:   [● Active      ▼]                                            │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ PSP CONFIGURATION                                                           │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ Payment Provider:                                                       │ │
│ │                                                                         │ │
│ │ ┌─────────────────────────────────────────────────────────────────────┐ │ │
│ │ │ [●] Stripe          [○] Adyen           [○] Checkout.com            │ │ │
│ │ │ [○] Mollie          [○] Braintree       [○] Square                  │ │ │
│ │ │ [○] Worldpay        [○] PayPal Direct   [○] Authorize.net           │ │ │
│ │ │ [○] Klarna          [○] Other: [________________]                   │ │ │
│ │ └─────────────────────────────────────────────────────────────────────┘ │ │
│ │                                                                         │ │
│ │ [🔍 Auto-Detect PSP]  Last detected: Stripe (95% confidence)           │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ REGIONAL SETTINGS                                                           │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ Region:   [US - United States  ▼]                                      │ │
│ │ Currency: [USD - US Dollar     ▼]                                      │ │
│ │ 3DS Required: [○] Yes  [●] No                                          │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│ AMOUNT LIMITS                                                               │
│ ┌─────────────────────────────────────────────────────────────────────────┐ │
│ │ Min Amount: [$] [0.50        ]  Max Amount: [$] [999.99      ]         │ │
│ └─────────────────────────────────────────────────────────────────────────┘ │
│                                                                             │
│                                           [Cancel]  [💾 Save Changes]       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Database Schema

### 7.1 SQLite Tables (Alternative to JSON)

```sql
-- PSP Registry
CREATE TABLE psps (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    logo TEXT,
    regions TEXT, -- JSON array
    features TEXT, -- JSON object
    detection TEXT, -- JSON object
    risk_profile TEXT, -- JSON object
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Sites
CREATE TABLE sites (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL UNIQUE,
    psp_id TEXT REFERENCES psps(id),
    psp_detected BOOLEAN DEFAULT FALSE,
    psp_detection_date TIMESTAMP,
    region TEXT NOT NULL,
    currency TEXT NOT NULL,
    status TEXT DEFAULT 'active',
    requires_3ds BOOLEAN DEFAULT FALSE,
    min_amount REAL DEFAULT 0.50,
    max_amount REAL DEFAULT 999.99,
    metadata TEXT, -- JSON object
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BIN Information
CREATE TABLE bins (
    bin TEXT PRIMARY KEY,
    bank TEXT,
    card_type TEXT,
    card_brand TEXT,
    country TEXT,
    region TEXT,
    is_prepaid BOOLEAN DEFAULT FALSE,
    is_virtual BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- BIN × PSP Statistics
CREATE TABLE bin_psp_stats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bin TEXT REFERENCES bins(bin),
    psp_id TEXT REFERENCES psps(id),
    attempts INTEGER DEFAULT 0,
    success INTEGER DEFAULT 0,
    declined INTEGER DEFAULT 0,
    errors INTEGER DEFAULT 0,
    success_rate REAL DEFAULT 0.0,
    avg_response_ms INTEGER,
    last_attempt TIMESTAMP,
    decline_codes TEXT, -- JSON object
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(bin, psp_id)
);

-- Check History
CREATE TABLE check_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bin TEXT REFERENCES bins(bin),
    site_id TEXT REFERENCES sites(id),
    psp_id TEXT REFERENCES psps(id),
    result TEXT NOT NULL, -- 'success', 'declined', 'error'
    decline_code TEXT,
    response_ms INTEGER,
    amount REAL,
    currency TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX idx_check_history_bin ON check_history(bin);
CREATE INDEX idx_check_history_site ON check_history(site_id);
CREATE INDEX idx_check_history_psp ON check_history(psp_id);
CREATE INDEX idx_check_history_date ON check_history(created_at);
CREATE INDEX idx_bin_psp_stats_bin ON bin_psp_stats(bin);
CREATE INDEX idx_bin_psp_stats_psp ON bin_psp_stats(psp_id);
```

---

## 8. Implementation Phases

### Phase 1: Foundation (Week 1-2)
- [ ] Implement PSP registry and detection patterns
- [ ] Create site management with PSP tagging
- [ ] Build basic UI for site/PSP management
- [ ] Auto-detection of PSP from checkout pages

### Phase 2: Data Collection (Week 3-4)
- [ ] Integrate check results with BIN × PSP matrix
- [ ] Implement statistics aggregation
- [ ] Build decline code tracking
- [ ] Create data export functionality

### Phase 3: Prediction Engine (Week 5-6)
- [ ] Implement prediction algorithm
- [ ] Build recommendation system
- [ ] Create confidence scoring
- [ ] Add regional compatibility logic

### Phase 4: UI Enhancement (Week 7-8)
- [ ] Build PSP performance dashboard
- [ ] Implement BIN × PSP matrix view
- [ ] Add card checker recommendations
- [ ] Create site filtering by PSP/region

### Phase 5: Optimization (Week 9-10)
- [ ] Performance tuning
- [ ] A/B testing framework for predictions
- [ ] Alert system for PSP degradation
- [ ] API rate limiting and caching

---

## 9. Security Considerations

1. **Data Encryption**: All card-related data encrypted at rest
2. **Rate Limiting**: API endpoints rate-limited to prevent abuse
3. **Audit Logging**: All predictions and checks logged for review
4. **Access Control**: Role-based access for sensitive operations
5. **Data Retention**: Configurable retention policies for check history

---

## 10. Future Enhancements

1. **Machine Learning**: Train models on historical data for better predictions
2. **Real-time Updates**: WebSocket for live matrix updates
3. **PSP API Integration**: Direct integration with PSP dashboards
4. **Decline Code Analysis**: NLP analysis of decline reasons
5. **Time-based Patterns**: Success rate by time of day/week
6. **Geographic Heatmaps**: Visual representation of regional success rates
7. **A/B Testing**: Automatic site rotation for optimization
8. **Webhook Alerts**: Notifications for significant PSP changes

---

*Document generated: 2026-02-06*  
*Next review: 2026-03-06*
