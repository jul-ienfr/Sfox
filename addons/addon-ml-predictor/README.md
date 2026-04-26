# ML Predictor Addon

Generic machine learning framework for predictions in Swiftfox addons.

## Overview

This addon provides a reusable ML infrastructure that can be extended by any addon requiring predictive capabilities. It includes:

- **Base ML Framework**: Abstract base class for creating domain-specific predictors
- **Multiple Model Types**: Random Forest, Logistic Regression, Gradient Boosting, SVM
- **Auto-Training**: Automatic retraining after threshold of new samples
- **Model Persistence**: Save and load trained models
- **Statistical Fallback**: Works without sklearn using statistical methods
- **Feature Engineering**: Extensible feature extraction and enrichment

## Features

### Core Components

1. **BaseMLPredictor**: Abstract base class for all predictors
2. **ModelType**: Enum of supported ML algorithms
3. **PredictionResult**: Standardized prediction output
4. **TrainingData**: Generic training data structure
5. **RecommendationType**: Standard recommendation types

### Key Capabilities

- Train models on historical data
- Make predictions with confidence scores
- Auto-retrain after configurable sample threshold
- Save/load models to/from disk
- Evaluate model performance (accuracy, precision, recall, F1)
- Extract feature importance (for tree-based models)
- Graceful degradation when sklearn unavailable

## Installation

```bash
# This addon requires scikit-learn for full functionality
pip install scikit-learn numpy
```

If sklearn is not available, the addon falls back to statistical prediction methods.

## Usage

### 1. Create a Domain-Specific Predictor

```python
from dataclasses import dataclass
from typing import List
from addons.addon_ml_predictor import (
    BaseMLPredictor,
    ModelType,
    RecommendationType,
    TrainingData
)

@dataclass
class MyFeatures:
    """Your domain-specific features"""
    value1: float
    value2: float
    category: str

class MyPredictor(BaseMLPredictor[MyFeatures]):
    """Domain-specific predictor"""

    def _extract_feature_vector(self, features: MyFeatures) -> List[float]:
        """Convert features to numerical vector"""
        category_map = {"A": 1.0, "B": 2.0, "C": 3.0}
        return [
            features.value1,
            features.value2,
            category_map.get(features.category, 0.0)
        ]

    def _enrich_features(self, features: MyFeatures) -> MyFeatures:
        """Add historical/contextual data"""
        # Add any derived or historical features
        return features

    def _generate_recommendation(
        self,
        features: MyFeatures,
        probability: float,
        confidence: float
    ):
        """Generate domain-specific recommendations"""
        if probability > 0.7 and confidence > 0.7:
            return (
                RecommendationType.PROCEED,
                f"High success probability ({probability:.1%})",
                []
            )
        elif probability < 0.3:
            return (
                RecommendationType.AVOID,
                f"Low success probability ({probability:.1%})",
                ["Try different parameters"]
            )
        else:
            return (
                RecommendationType.CAUTION,
                f"Moderate probability ({probability:.1%})",
                []
            )
```

### 2. Train the Model

```python
# Create predictor
predictor = MyPredictor(
    model_type=ModelType.RANDOM_FOREST,
    min_training_samples=100,
    retrain_threshold=1000
)

# Prepare training data
training_data = [
    TrainingData(
        features=MyFeatures(value1=1.0, value2=2.0, category="A"),
        success=True
    ),
    TrainingData(
        features=MyFeatures(value1=3.0, value2=4.0, category="B"),
        success=False
    ),
    # ... more training data
]

# Train model
metrics = predictor.train(training_data)
print(f"Training complete: {metrics}")
```

### 3. Make Predictions

```python
# Create features for prediction
features = MyFeatures(value1=2.5, value2=3.5, category="A")

# Make prediction
result = predictor.predict(features)

print(f"Probability: {result.probability:.1%}")
print(f"Confidence: {result.confidence:.1%}")
print(f"Recommendation: {result.recommendation.value}")
print(f"Reasoning: {result.reasoning}")

if result.suggested_alternatives:
    print(f"Alternatives: {result.suggested_alternatives}")
```

### 4. Incremental Learning

```python
# Update with new results as they come in
new_result = TrainingData(
    features=MyFeatures(value1=1.5, value2=2.5, category="C"),
    success=True
)

predictor.update(new_result)
# Model will auto-retrain after retrain_threshold samples
```

### 5. Model Persistence

```python
# Save model
predictor.save_model(Path("my_model.pkl"))

# Load model later
predictor.load_model(Path("my_model.pkl"))
```

### 6. Evaluate Model

```python
# Evaluate on test data
test_data = [...]  # List of TrainingData
metrics = predictor.evaluate(test_data)

print(f"Accuracy: {metrics['accuracy']:.2%}")
print(f"Precision: {metrics['precision']:.2%}")
print(f"Recall: {metrics['recall']:.2%}")
print(f"F1 Score: {metrics['f1_score']:.2%}")
```

## API Reference

### BaseMLPredictor

**Constructor Parameters:**
- `model_type`: Type of ML model (default: RANDOM_FOREST)
- `model_path`: Path for model persistence
- `min_training_samples`: Minimum samples for training (default: 100)
- `retrain_threshold`: Auto-retrain after N samples (default: 1000)
- `confidence_threshold`: Threshold for high confidence (default: 0.7)
- `auto_save`: Auto-save after training (default: True)

**Methods:**
- `predict(features)`: Make prediction
- `train(training_data)`: Train model
- `update(result)`: Incremental update
- `save_model(path)`: Save to disk
- `load_model(path)`: Load from disk
- `evaluate(test_data)`: Evaluate performance
- `get_stats()`: Get model statistics

**Abstract Methods (must implement):**
- `_extract_feature_vector(features)`: Convert features to numerical vector
- `_enrich_features(features)`: Add historical/contextual data
- `_generate_recommendation(features, probability, confidence)`: Generate recommendations

### ModelType

Available model types:
- `LOGISTIC_REGRESSION`: Simple linear model
- `RANDOM_FOREST`: Ensemble of decision trees (recommended)
- `GRADIENT_BOOSTING`: Gradient boosting classifier
- `SVM`: Support Vector Machine
- `STATISTICAL_FALLBACK`: Simple statistics (auto-used if sklearn unavailable)

### RecommendationType

Standard recommendation types:
- `PROCEED`: High confidence, proceed
- `CAUTION`: Moderate confidence, proceed with caution
- `AVOID`: Low confidence, avoid action
- `RETRY_LATER`: Try again later
- `USE_ALTERNATIVE`: Consider alternatives
- `INSUFFICIENT_DATA`: Not enough data for prediction

## Architecture

### Generic Framework Benefits

1. **Reusability**: One ML framework for all addons
2. **Consistency**: Standardized prediction interface
3. **Maintainability**: Bug fixes benefit all predictors
4. **Flexibility**: Easy to switch model types
5. **Robustness**: Automatic fallback mechanisms

### Design Patterns

- **Template Method**: BaseMLPredictor defines algorithm structure
- **Strategy Pattern**: Swappable ML algorithms via ModelType
- **Generic Types**: Type-safe feature handling
- **Graceful Degradation**: Statistical fallback

## Examples

### Card Checker Integration

```python
from addons.addon_ml_predictor import BaseMLPredictor, ModelType

@dataclass
class CardFeatures:
    bin: str
    site: str
    hour_of_day: int
    historical_success_rate: float

class CardPredictor(BaseMLPredictor[CardFeatures]):
    def _extract_feature_vector(self, features):
        return [
            int(features.bin) / 999999.0,
            hash(features.site) % 10000 / 10000.0,
            features.hour_of_day / 23.0,
            features.historical_success_rate
        ]
    # ... implement other methods
```

### Site Checker Integration

```python
@dataclass
class SiteFeatures:
    url: str
    response_time: float
    error_rate: float

class SitePredictor(BaseMLPredictor[SiteFeatures]):
    # Similar implementation
```

## Advanced Features

### Custom Statistical Prediction

Override `_statistical_predict` for custom fallback logic:

```python
def _statistical_predict(self, features):
    # Your custom statistical logic
    probability = calculate_custom_probability(features)
    confidence = calculate_custom_confidence(features)
    return probability, confidence
```

### Feature Importance

For tree-based models, get feature importance:

```python
stats = predictor.get_stats()
print(stats['feature_importance'])
```

### Training History

Track training over time:

```python
for entry in predictor.training_history:
    print(f"Trained at {entry['timestamp']}")
    print(f"Score: {entry['train_score']}")
```

## Dependencies

**Required:**
- Python 3.8+
- Standard library (pickle, json, collections, dataclasses, etc.)

**Optional (recommended):**
- scikit-learn >= 0.24.0
- numpy >= 1.19.0

## Performance Considerations

- **Model Choice**: Random Forest balances accuracy and speed
- **Training Frequency**: Adjust `retrain_threshold` based on data velocity
- **Feature Complexity**: Keep feature vectors under 50 dimensions
- **Auto-Save**: Disable for high-frequency updates

## Testing

```python
# Unit tests
pytest tests/test_ml_predictor.py

# Integration tests with specific predictor
pytest tests/test_my_predictor.py
```

## Troubleshooting

### sklearn not available

If sklearn is not installed, the addon automatically uses statistical fallback. For full functionality:

```bash
pip install scikit-learn numpy
```

### Low prediction accuracy

- Ensure sufficient training data (>1000 samples recommended)
- Check feature quality and relevance
- Try different model types
- Increase model complexity (max_depth, n_estimators)

### Memory issues

- Limit `retrain_threshold` to avoid storing too many samples
- Use `auto_save=True` to persist and clear memory
- Consider incremental learning approaches

## Version History

### 1.0.0 (2026-02-11)
- Initial release
- Support for multiple ML algorithms
- Auto-training mechanism
- Statistical fallback
- Model persistence

## License

Part of Swiftfox framework.

## Contributing

This is a generic addon. When adding features, ensure they remain domain-agnostic and useful across multiple addons.

## Support

For issues or questions, refer to the Swiftfox documentation.
