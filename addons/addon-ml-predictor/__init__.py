"""
ML Predictor Addon

Generic machine learning framework for predictions in Swiftfox.

This addon provides:
- Base ML predictor infrastructure
- Multiple model types (Random Forest, Logistic Regression, Gradient Boosting, SVM)
- Auto-training mechanism
- Model persistence
- Statistical fallback when sklearn unavailable
- Feature engineering pipeline

Usage:
    from addons.addon_ml_predictor import BaseMLPredictor, PredictionResult

    class MyPredictor(BaseMLPredictor[MyFeatures]):
        def _extract_feature_vector(self, features):
            return [features.value1, features.value2]

        def _enrich_features(self, features):
            # Add historical data
            return features

        def _generate_recommendation(self, features, probability, confidence):
            if probability > 0.7:
                return RecommendationType.PROCEED, "High success rate", []
            return RecommendationType.CAUTION, "Uncertain", []

Author: Swiftfox Team
Version: 1.0.0
"""

from .predictor import (
    BaseMLPredictor,
    ModelType,
    RecommendationType,
    PredictionResult,
    TrainingData,
    SKLEARN_AVAILABLE
)

__version__ = "1.0.0"

__all__ = [
    "BaseMLPredictor",
    "ModelType",
    "RecommendationType",
    "PredictionResult",
    "TrainingData",
    "SKLEARN_AVAILABLE"
]
