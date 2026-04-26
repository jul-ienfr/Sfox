"""
Generic ML Predictor Framework

This module provides a generic machine learning framework that can be extended for
domain-specific predictions. It includes:
- Base ML model infrastructure (train, predict, save, load)
- Auto-training mechanism
- Model persistence
- Feature engineering pipeline
- Statistical fallback when sklearn is unavailable

This is a generic addon that can be used by any other addon requiring ML predictions.

Author: Swiftfox Team
Version: 1.0.0
"""

import logging
import pickle
import json
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Generic, TypeVar
import math
from collections import defaultdict, deque

# Try to import scikit-learn, fallback to simple model
try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.svm import SVC
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split, cross_val_score
    import numpy as np
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logging.warning("scikit-learn not available, using statistical fallback model")

# Configure logging
logger = logging.getLogger(__name__)

# Type variable for generic features
TFeatures = TypeVar('TFeatures')


class ModelType(Enum):
    """Supported ML model types"""
    LOGISTIC_REGRESSION = "logistic_regression"
    RANDOM_FOREST = "random_forest"
    GRADIENT_BOOSTING = "gradient_boosting"
    SVM = "svm"
    STATISTICAL_FALLBACK = "statistical_fallback"


class RecommendationType(Enum):
    """Generic recommendation types"""
    PROCEED = "proceed"
    CAUTION = "caution"
    AVOID = "avoid"
    RETRY_LATER = "retry_later"
    USE_ALTERNATIVE = "use_alternative"
    INSUFFICIENT_DATA = "insufficient_data"


@dataclass
class PredictionResult:
    """
    Generic ML prediction result

    Attributes:
        probability: Predicted probability of success (0.0 to 1.0)
        confidence: Confidence level of prediction (0.0 to 1.0)
        recommendation: Recommended action
        reasoning: Explanation for the recommendation
        suggested_alternatives: Alternative suggestions
        metadata: Additional metadata about prediction
    """
    probability: float
    confidence: float
    recommendation: RecommendationType
    reasoning: str
    suggested_alternatives: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "probability": self.probability,
            "confidence": self.confidence,
            "recommendation": self.recommendation.value,
            "reasoning": self.reasoning,
            "suggested_alternatives": self.suggested_alternatives,
            "metadata": self.metadata
        }


@dataclass
class TrainingData(Generic[TFeatures]):
    """
    Generic training data point

    Attributes:
        features: Feature object (type defined by subclass)
        success: Whether the outcome was successful
        timestamp: When the event occurred
        metadata: Additional metadata
    """
    features: TFeatures
    success: bool
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseMLPredictor(ABC, Generic[TFeatures]):
    """
    Base class for ML predictors

    This abstract class provides the core ML infrastructure:
    - Model training and evaluation
    - Prediction with confidence scores
    - Auto-retraining mechanism
    - Model persistence (save/load)
    - Statistical fallback when sklearn unavailable

    Subclasses must implement:
    - _extract_feature_vector: Convert domain features to numerical vector
    - _enrich_features: Add historical/contextual data to features
    - _generate_recommendation: Create domain-specific recommendations
    """

    def __init__(
        self,
        model_type: ModelType = ModelType.RANDOM_FOREST,
        model_path: Optional[Path] = None,
        min_training_samples: int = 100,
        retrain_threshold: int = 1000,
        confidence_threshold: float = 0.7,
        auto_save: bool = True
    ):
        """
        Initialize Base ML Predictor

        Args:
            model_type: Type of ML model to use
            model_path: Path to save/load model
            min_training_samples: Minimum samples needed for training
            retrain_threshold: Retrain after this many new samples
            confidence_threshold: Threshold for high-confidence predictions
            auto_save: Auto-save model after training
        """
        self.model_type = model_type
        self.model_path = model_path or Path("ml_predictor_model.pkl")
        self.min_training_samples = min_training_samples
        self.retrain_threshold = retrain_threshold
        self.confidence_threshold = confidence_threshold
        self.auto_save = auto_save

        # Model components
        self.model: Optional[Any] = None
        self.scaler: Optional[Any] = None

        # Training data storage
        self.training_data: List[TrainingData[TFeatures]] = []
        self.pending_updates: deque = deque(maxlen=retrain_threshold)

        # Statistics tracking (generic)
        self.global_stats: Dict[str, Any] = {
            "total": 0,
            "successes": 0,
            "failures": 0,
            "avg_confidence": 0.0
        }

        # Model metadata
        self.training_history: List[Dict] = []
        self.is_trained: bool = False
        self.last_training: Optional[datetime] = None
        self.feature_importance: Dict[str, float] = {}

        # Initialize model
        self._initialize_model()

        logger.info(
            f"BaseMLPredictor initialized with model_type={model_type.value}, "
            f"sklearn_available={SKLEARN_AVAILABLE}"
        )

    def _initialize_model(self) -> None:
        """Initialize the ML model based on type"""
        if not SKLEARN_AVAILABLE:
            self.model_type = ModelType.STATISTICAL_FALLBACK
            logger.warning("Forcing statistical fallback model (sklearn not available)")
            return

        if self.model_type == ModelType.LOGISTIC_REGRESSION:
            self.model = LogisticRegression(
                max_iter=1000,
                random_state=42,
                class_weight='balanced'
            )
            self.scaler = StandardScaler()
        elif self.model_type == ModelType.RANDOM_FOREST:
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                class_weight='balanced',
                n_jobs=-1
            )
            self.scaler = StandardScaler()
        elif self.model_type == ModelType.GRADIENT_BOOSTING:
            self.model = GradientBoostingClassifier(
                n_estimators=100,
                max_depth=5,
                random_state=42
            )
            self.scaler = StandardScaler()
        elif self.model_type == ModelType.SVM:
            self.model = SVC(
                kernel='rbf',
                probability=True,
                random_state=42,
                class_weight='balanced'
            )
            self.scaler = StandardScaler()
        else:
            # Statistical fallback doesn't need sklearn
            pass

        logger.info(f"Model initialized: {self.model_type.value}")

    @abstractmethod
    def _extract_feature_vector(self, features: TFeatures) -> List[float]:
        """
        Extract numerical feature vector from domain features

        This must be implemented by subclasses to convert their specific
        feature objects into a list of numerical values for ML.

        Args:
            features: Domain-specific features object

        Returns:
            List of numerical features
        """
        pass

    @abstractmethod
    def _enrich_features(self, features: TFeatures) -> TFeatures:
        """
        Enrich features with historical/contextual data

        This should add any historical statistics, derived features, or
        contextual information to the feature object.

        Args:
            features: Original features

        Returns:
            Enriched features
        """
        pass

    @abstractmethod
    def _generate_recommendation(
        self,
        features: TFeatures,
        probability: float,
        confidence: float
    ) -> Tuple[RecommendationType, str, List[str]]:
        """
        Generate domain-specific recommendation

        Args:
            features: Input features
            probability: Predicted probability
            confidence: Confidence level

        Returns:
            Tuple of (recommendation_type, reasoning, alternatives)
        """
        pass

    def predict(self, features: TFeatures) -> PredictionResult:
        """
        Predict probability of success for given features

        Args:
            features: Input features for prediction

        Returns:
            PredictionResult with probability and recommendations
        """
        # Enrich features
        features = self._enrich_features(features)

        # Get prediction
        if self.is_trained and self.model_type != ModelType.STATISTICAL_FALLBACK:
            probability, confidence = self._ml_predict(features)
        else:
            probability, confidence = self._statistical_predict(features)

        # Generate recommendation
        recommendation, reasoning, alternatives = self._generate_recommendation(
            features, probability, confidence
        )

        result = PredictionResult(
            probability=probability,
            confidence=confidence,
            recommendation=recommendation,
            reasoning=reasoning,
            suggested_alternatives=alternatives,
            metadata={
                "model_type": self.model_type.value,
                "is_trained": self.is_trained,
                "sklearn_available": SKLEARN_AVAILABLE
            }
        )

        logger.debug(
            f"Prediction: prob={probability:.3f}, conf={confidence:.3f}, "
            f"rec={recommendation.value}"
        )

        return result

    def train(self, training_data: List[TrainingData[TFeatures]]) -> Dict[str, Any]:
        """
        Train the ML model on provided data

        Args:
            training_data: List of training data points

        Returns:
            Dictionary with training metrics
        """
        if len(training_data) < self.min_training_samples:
            logger.warning(
                f"Insufficient training data: {len(training_data)} < "
                f"{self.min_training_samples}"
            )
            return {
                "success": False,
                "reason": "insufficient_data",
                "samples": len(training_data)
            }

        self.training_data.extend(training_data)

        # Update global statistics
        for data in training_data:
            self.global_stats["total"] += 1
            if data.success:
                self.global_stats["successes"] += 1
            else:
                self.global_stats["failures"] += 1

        # Train model
        if self.model_type == ModelType.STATISTICAL_FALLBACK or not SKLEARN_AVAILABLE:
            # Statistical model doesn't need explicit training
            self.is_trained = True
            self.last_training = datetime.now()

            metrics = {
                "success": True,
                "model_type": "statistical_fallback",
                "samples": len(self.training_data),
                "timestamp": datetime.now().isoformat()
            }
        else:
            metrics = self._train_sklearn_model()

        self.training_history.append(metrics)

        # Auto-save if enabled
        if self.auto_save and metrics.get("success"):
            self.save_model()

        logger.info(f"Training complete: {metrics}")

        return metrics

    def update(self, result: TrainingData[TFeatures]) -> None:
        """
        Incremental update with new result

        Args:
            result: New result to learn from
        """
        self.pending_updates.append(result)
        self.training_data.append(result)

        # Update stats
        self.global_stats["total"] += 1
        if result.success:
            self.global_stats["successes"] += 1
        else:
            self.global_stats["failures"] += 1

        # Check if should retrain
        if len(self.pending_updates) >= self.retrain_threshold:
            logger.info(
                f"Retraining threshold reached ({self.retrain_threshold}), "
                "retraining model"
            )
            self.train(list(self.pending_updates))
            self.pending_updates.clear()

    def save_model(self, path: Optional[Path] = None) -> bool:
        """
        Save model to disk

        Args:
            path: Optional custom path

        Returns:
            True if saved successfully
        """
        save_path = path or self.model_path

        try:
            model_data = {
                "model_type": self.model_type.value,
                "model": self.model,
                "scaler": self.scaler,
                "global_stats": self.global_stats,
                "training_history": self.training_history,
                "is_trained": self.is_trained,
                "last_training": self.last_training.isoformat() if self.last_training else None,
                "training_samples": len(self.training_data),
                "feature_importance": self.feature_importance
            }

            with open(save_path, 'wb') as f:
                pickle.dump(model_data, f)

            logger.info(f"Model saved to {save_path}")
            return True

        except Exception as e:
            logger.error(f"Failed to save model: {e}")
            return False

    def load_model(self, path: Optional[Path] = None) -> bool:
        """
        Load model from disk

        Args:
            path: Optional custom path

        Returns:
            True if loaded successfully
        """
        load_path = path or self.model_path

        if not load_path.exists():
            logger.warning(f"Model file not found: {load_path}")
            return False

        try:
            with open(load_path, 'rb') as f:
                model_data = pickle.load(f)

            self.model_type = ModelType(model_data["model_type"])
            self.model = model_data["model"]
            self.scaler = model_data["scaler"]
            self.global_stats = model_data["global_stats"]
            self.training_history = model_data["training_history"]
            self.is_trained = model_data["is_trained"]
            self.feature_importance = model_data.get("feature_importance", {})

            if model_data["last_training"]:
                self.last_training = datetime.fromisoformat(model_data["last_training"])

            logger.info(
                f"Model loaded from {load_path} "
                f"(samples={model_data['training_samples']})"
            )
            return True

        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False

    def get_stats(self) -> Dict[str, Any]:
        """
        Get model statistics

        Returns:
            Dictionary with statistics
        """
        success_rate = (
            self.global_stats["successes"] / self.global_stats["total"]
            if self.global_stats["total"] > 0 else 0.0
        )

        return {
            "is_trained": self.is_trained,
            "model_type": self.model_type.value,
            "total_samples": len(self.training_data),
            "pending_updates": len(self.pending_updates),
            "success_rate": success_rate,
            "last_training": self.last_training.isoformat() if self.last_training else None,
            "training_count": len(self.training_history),
            "feature_importance": self.feature_importance
        }

    def _ml_predict(self, features: TFeatures) -> Tuple[float, float]:
        """Make prediction using ML model"""
        if not self.is_trained or self.model is None:
            return self._statistical_predict(features)

        try:
            feature_vector = self._extract_feature_vector(features)

            if SKLEARN_AVAILABLE:
                X = np.array([feature_vector])
                if self.scaler:
                    X = self.scaler.transform(X)

                # Get probability
                probabilities = self.model.predict_proba(X)[0]
                probability = probabilities[1]  # Probability of success class

                # Calculate confidence based on probability distance from 0.5
                confidence = abs(probability - 0.5) * 2

                return probability, confidence
            else:
                return self._statistical_predict(features)

        except Exception as e:
            logger.error(f"ML prediction failed: {e}, falling back to statistical")
            return self._statistical_predict(features)

    def _statistical_predict(self, features: TFeatures) -> Tuple[float, float]:
        """
        Fallback statistical prediction

        Default implementation uses global success rate.
        Subclasses should override for domain-specific logic.
        """
        if self.global_stats["total"] > 0:
            probability = (
                self.global_stats["successes"] / self.global_stats["total"]
            )
            confidence = min(self.global_stats["total"] / 100.0, 1.0)
        else:
            probability = 0.5
            confidence = 0.1

        return probability, confidence

    def _train_sklearn_model(self) -> Dict[str, Any]:
        """Train sklearn model"""
        try:
            # Prepare training data
            X = []
            y = []

            for data in self.training_data:
                X.append(self._extract_feature_vector(data.features))
                y.append(1 if data.success else 0)

            if SKLEARN_AVAILABLE:
                X = np.array(X)
                y = np.array(y)

                # Scale features
                if self.scaler:
                    X = self.scaler.fit_transform(X)

                # Train model
                self.model.fit(X, y)

                # Calculate metrics
                train_score = self.model.score(X, y)

                # Extract feature importance if available
                if hasattr(self.model, 'feature_importances_'):
                    self.feature_importance = {
                        f"feature_{i}": float(imp)
                        for i, imp in enumerate(self.model.feature_importances_)
                    }

                self.is_trained = True
                self.last_training = datetime.now()

                return {
                    "success": True,
                    "model_type": self.model_type.value,
                    "samples": len(self.training_data),
                    "train_score": train_score,
                    "timestamp": datetime.now().isoformat(),
                    "feature_importance": self.feature_importance
                }
            else:
                raise ImportError("sklearn not available")

        except Exception as e:
            logger.error(f"Training failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

    def evaluate(self, test_data: List[TrainingData[TFeatures]]) -> Dict[str, Any]:
        """
        Evaluate model on test data

        Args:
            test_data: Test data points

        Returns:
            Dictionary with evaluation metrics
        """
        if not self.is_trained:
            return {"error": "Model not trained"}

        correct = 0
        total = 0
        true_positives = 0
        false_positives = 0
        true_negatives = 0
        false_negatives = 0

        for data in test_data:
            prediction = self.predict(data.features)
            predicted_success = prediction.probability >= 0.5
            actual_success = data.success

            total += 1
            if predicted_success == actual_success:
                correct += 1

            if actual_success and predicted_success:
                true_positives += 1
            elif not actual_success and predicted_success:
                false_positives += 1
            elif not actual_success and not predicted_success:
                true_negatives += 1
            elif actual_success and not predicted_success:
                false_negatives += 1

        accuracy = correct / total if total > 0 else 0
        precision = (
            true_positives / (true_positives + false_positives)
            if (true_positives + false_positives) > 0 else 0
        )
        recall = (
            true_positives / (true_positives + false_negatives)
            if (true_positives + false_negatives) > 0 else 0
        )
        f1_score = (
            2 * (precision * recall) / (precision + recall)
            if (precision + recall) > 0 else 0
        )

        return {
            "accuracy": accuracy,
            "precision": precision,
            "recall": recall,
            "f1_score": f1_score,
            "true_positives": true_positives,
            "false_positives": false_positives,
            "true_negatives": true_negatives,
            "false_negatives": false_negatives,
            "total_samples": total
        }


__all__ = [
    "ModelType",
    "RecommendationType",
    "PredictionResult",
    "TrainingData",
    "BaseMLPredictor",
    "SKLEARN_AVAILABLE"
]
