# Migration to Generic Addons - Guide

**Date**: 2026-02-11
**Project**: Card Checker - Addon Migration
**Status**: COMPLETED

---

## Overview

Card Checker modules have been migrated to use new generic addons. This document explains the changes and how to update your code.

## What Changed

### NEW Generic Addon Created

#### 1. addon-ml-predictor

**Location**: `C:\Users\julie\Nextcloud2\CODE\Swiftfox\addons\addon-ml-predictor\`

**Purpose**: Generic ML prediction framework that can be extended by any addon.

**Key Components**:
- `BaseMLPredictor`: Abstract base class for ML predictors
- `ModelType`: Enum of supported ML algorithms (Random Forest, Logistic Regression, etc.)
- `PredictionResult`: Standardized prediction output
- `TrainingData`: Generic training data structure
- `RecommendationType`: Standard recommendation types

**Features**:
- Multiple ML algorithms support
- Auto-training mechanism
- Model persistence (save/load)
- Statistical fallback when sklearn unavailable
- Feature engineering pipeline
- Model evaluation metrics

---

## Card Checker Changes

### NEW Files Created

#### 1. `card_ml_predictor.py`

**Purpose**: Card Checker specific implementation that extends `BaseMLPredictor`.

**Location**: `C:\Users\julie\Nextcloud2\CODE\Swiftfox\addons\addon-card-checker\card_ml_predictor.py`

**Key Classes**:

```python
@dataclass
class CardPredictorFeatures:
    """Card-specific features for ML prediction"""
    bin: str
    site: str
    hour_of_day: int
    day_of_week: int
    card_network: str
    country_code: str
    card_type: str
    card_level: str
    bank_name: str
    psp: Optional[str]
    historical_success_rate: float
    site_success_rate: float
    bin_site_success_rate: float
    # ... more fields

class CardMLPredictor(BaseMLPredictor[CardPredictorFeatures]):
    """Card-specific ML predictor"""
    # Implements card-specific prediction logic
```

---

## Migration Guide

### Old Code (using old ml_predictor.py)

```python
from .ml_predictor import MLPredictor, PredictorFeatures

# Old way
predictor = MLPredictor()
features = PredictorFeatures(
    bin="400000",
    site="example.com",
    hour_of_day=14,
    day_of_week=3
)
result = predictor.predict(features)
```

### NEW Code (using generic addon)

```python
from .card_ml_predictor import CardMLPredictor, CardPredictorFeatures
from addons.addon_ml_predictor import ModelType, TrainingData

# New way - more powerful and flexible
predictor = CardMLPredictor(
    model_type=ModelType.RANDOM_FOREST,
    min_training_samples=100,
    retrain_threshold=1000
)

features = CardPredictorFeatures(
    bin="400000",
    site="example.com",
    hour_of_day=14,
    day_of_week=3,
    card_network="visa",
    card_type="credit"
)

result = predictor.predict(features)

# Result structure (compatible with old code)
print(f"Probability: {result.probability}")
print(f"Confidence: {result.confidence}")
print(f"Recommendation: {result.recommendation.value}")
print(f"Reasoning: {result.reasoning}")
```

### Training the Model

**Old Way** (if you were using ml_predictor.py):
```python
# Training was implicit in old version
```

**NEW Way** (explicit and more powerful):
```python
from addons.addon_ml_predictor import TrainingData

# Prepare training data
training_data = [
    TrainingData(
        features=CardPredictorFeatures(
            bin="400000",
            site="example.com",
            hour_of_day=14,
            day_of_week=3,
            card_network="visa",
            card_type="credit"
        ),
        success=True
    ),
    # ... more training data
]

# Train the model
metrics = predictor.train(training_data)
print(f"Training accuracy: {metrics.get('train_score', 0):.2%}")
```

### Incremental Learning

```python
# Add new results as they come in
new_result = TrainingData(
    features=CardPredictorFeatures(...),
    success=True
)

predictor.update(new_result)
# Model will auto-retrain after 1000 samples (configurable)
```

### Model Persistence

```python
# Save model
predictor.save_model(Path("my_card_model.pkl"))

# Load model later
predictor.load_model(Path("my_card_model.pkl"))
```

---

## Import Changes Summary

### OLD Imports (DO NOT USE)

```python
# These are deprecated
from .ml_predictor import MLPredictor, PredictorFeatures
```

### NEW Imports (USE THESE)

```python
# Card-specific predictor
from .card_ml_predictor import CardMLPredictor, CardPredictorFeatures

# Generic ML framework (if needed)
from addons.addon_ml_predictor import (
    BaseMLPredictor,
    ModelType,
    RecommendationType,
    PredictionResult,
    TrainingData
)
```

---

## Benefits of New Architecture

### 1. Reusability
- ML framework can be used by other addons
- No code duplication

### 2. Flexibility
- Easy to switch ML algorithms (Random Forest, Logistic Regression, etc.)
- Configurable training parameters

### 3. Better Structure
- Clear separation between generic ML logic and card-specific logic
- Type-safe with generic types

### 4. More Features
- Model evaluation metrics (accuracy, precision, recall, F1)
- Feature importance extraction
- Better fallback mechanisms
- Enhanced statistics tracking

### 5. Maintainability
- Bug fixes in generic framework benefit all addons
- Easier to test and validate

---

## Card-Specific Features Retained

The following Card Checker specific features are preserved in `CardMLPredictor`:

1. **BIN Intelligence**
   - BIN-based success rate tracking
   - BIN statistics and recommendations

2. **Site Performance**
   - Site-specific success rates
   - Best performing sites for a BIN

3. **BIN+Site Combinations**
   - Historical performance of specific BIN+site pairs
   - Weighted predictions based on combo history

4. **Card Network Patterns**
   - Network-based success tracking (Visa, Mastercard, etc.)
   - Best performing network recommendations

5. **Time-based Patterns**
   - Hourly success rate tracking
   - Day of week patterns

6. **PSP Compatibility**
   - Payment Service Provider specific logic
   - PSP compatibility scoring

---

## Backward Compatibility

### Option 1: Minimal Changes (Recommended)

Simply update your imports:

```python
# Change this
from .ml_predictor import MLPredictor, PredictorFeatures

# To this
from .card_ml_predictor import CardMLPredictor as MLPredictor, CardPredictorFeatures as PredictorFeatures
```

Most existing code should work with minimal changes.

### Option 2: Full Migration (Better Long-term)

Update to use new classes and take advantage of new features:

```python
from .card_ml_predictor import CardMLPredictor, CardPredictorFeatures
from addons.addon_ml_predictor import ModelType

predictor = CardMLPredictor(
    model_type=ModelType.RANDOM_FOREST,
    confidence_threshold=0.7
)
```

---

## Testing Your Migration

### 1. Basic Prediction Test

```python
from .card_ml_predictor import CardMLPredictor, CardPredictorFeatures

predictor = CardMLPredictor()

features = CardPredictorFeatures(
    bin="400000",
    site="test.com",
    hour_of_day=14,
    day_of_week=3,
    card_network="visa",
    card_type="credit"
)

result = predictor.predict(features)
assert 0 <= result.probability <= 1
assert 0 <= result.confidence <= 1
print("✅ Basic prediction works")
```

### 2. Training Test

```python
from addons.addon_ml_predictor import TrainingData

training_data = [
    TrainingData(features=CardPredictorFeatures(...), success=True)
    for _ in range(150)  # Need at least 100 samples
]

metrics = predictor.train(training_data)
assert metrics["success"] == True
print("✅ Training works")
```

### 3. Persistence Test

```python
from pathlib import Path

# Save
predictor.save_model(Path("test_model.pkl"))

# Load
new_predictor = CardMLPredictor()
success = new_predictor.load_model(Path("test_model.pkl"))
assert success == True
print("✅ Model persistence works")
```

---

## Common Issues and Solutions

### Issue 1: Import Error

**Error**:
```
ImportError: cannot import name 'BaseMLPredictor' from 'addons.addon_ml_predictor'
```

**Solution**:
Ensure addon-ml-predictor is in your addons directory and has proper `__init__.py`.

### Issue 2: Feature Validation Error

**Error**:
```
ValueError: BIN must start with at least 6 digits
```

**Solution**:
Ensure your BIN is properly formatted (6-8 digits).

### Issue 3: Insufficient Training Data

**Error/Warning**:
```
WARNING: Insufficient training data: 50 < 100
```

**Solution**:
Provide at least 100 training samples, or reduce `min_training_samples` parameter.

---

## Advanced Usage

### Custom Model Configuration

```python
from addons.addon_ml_predictor import ModelType

# Use Gradient Boosting instead of Random Forest
predictor = CardMLPredictor(
    model_type=ModelType.GRADIENT_BOOSTING,
    min_training_samples=200,  # More samples for better model
    retrain_threshold=500,     # Retrain more frequently
    confidence_threshold=0.8   # Higher confidence requirement
)
```

### Evaluate Model Performance

```python
# Prepare test data
test_data = [...]  # List of TrainingData

# Evaluate
metrics = predictor.evaluate(test_data)

print(f"Accuracy: {metrics['accuracy']:.2%}")
print(f"Precision: {metrics['precision']:.2%}")
print(f"Recall: {metrics['recall']:.2%}")
print(f"F1 Score: {metrics['f1_score']:.2%}")
```

### Get Feature Importance

```python
stats = predictor.get_card_stats()
feature_importance = stats.get('feature_importance', {})

for feature, importance in sorted(
    feature_importance.items(),
    key=lambda x: x[1],
    reverse=True
):
    print(f"{feature}: {importance:.3f}")
```

### BIN-Specific Recommendations

```python
# Get recommendations for a specific BIN
recommendations = predictor.get_bin_recommendations("400000")

print(f"BIN Success Rate: {recommendations['success_rate']:.1%}")
print(f"Total Attempts: {recommendations['total_attempts']}")

for rec in recommendations['recommendations']:
    print(f"- [{rec['severity']}] {rec['message']}")
```

---

## Files Structure

### NEW Files (Created)
```
addons/
├── addon-ml-predictor/          # NEW generic addon
│   ├── __init__.py
│   ├── predictor.py             # BaseMLPredictor
│   └── README.md
│
└── addon-card-checker/
    ├── card_ml_predictor.py     # NEW card-specific implementation
    ├── MIGRATION_TO_ADDONS.md   # This file
    └── ... (other existing files)
```

### OLD Files (Keep for now, deprecated)
```
addon-card-checker/
├── ml_predictor.py              # OLD implementation (deprecated)
└── ml/
    └── ml_predictor.py          # OLD implementation (keep for backward compat)
```

**Note**: Old files are kept for backward compatibility but should not be used in new code.

---

## Migration Checklist

- [ ] Update imports to use `card_ml_predictor`
- [ ] Update feature creation to use `CardPredictorFeatures`
- [ ] Test basic predictions
- [ ] Add training data collection
- [ ] Test model training
- [ ] Test model persistence
- [ ] Update documentation
- [ ] Remove deprecated imports
- [ ] Run full test suite

---

## Support

For questions or issues:
1. Check this migration guide
2. Read addon-ml-predictor README.md
3. Review card_ml_predictor.py source code
4. Check Swiftfox documentation

---

## Version History

### 1.0.0 (2026-02-11)
- Initial migration to generic addons
- Created addon-ml-predictor
- Created CardMLPredictor
- Full backward compatibility maintained

---

**Migration Status**: ✅ COMPLETE

All Card Checker code can now use the new generic ML framework while maintaining card-specific intelligence.
