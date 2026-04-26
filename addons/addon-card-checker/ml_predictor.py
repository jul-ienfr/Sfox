"""
ML Predictor for Card Checker

This module provides a machine learning prediction system for card testing:
- Predicts probability of successful card tests
- Uses features like BIN, site, time of day, historical success rates
- Auto-training on new test results
- Model persistence with pickle
- Intelligent recommendations based on predictions
- Fallback to statistical model if scikit-learn unavailable

Features:
    - PredictorFeatures: Feature dataclass for ML input
    - PredictionResult: Prediction output with confidence and recommendations
    - MLPredictor: Main ML model manager
    - Support for Logistic Regression and Random Forest
    - Incremental learning from new results
    - Feature engineering and normalization

Author: Swiftfox Team
Version: 1.0.0
"""

import logging
import pickle
import json
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import math
from collections import defaultdict, deque

# Try to import scikit-learn, fallback to simple model
try:
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    import numpy as np
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False
    logging.warning("scikit-learn not available, using statistical fallback model")

# Configure logging
logger = logging.getLogger(__name__)


class ModelType(Enum):
    """Supported ML model types"""
    LOGISTIC_REGRESSION = "logistic_regression"
    RANDOM_FOREST = "random_forest"
    STATISTICAL_FALLBACK = "statistical_fallback"


class RecommendationType(Enum):
    """Types of recommendations"""
    PROCEED = "proceed"
    CAUTION = "caution"
    AVOID = "avoid"
    RETRY_LATER = "retry_later"
    CHANGE_SITE = "change_site"


@dataclass
class PredictorFeatures:
    """
    Features for ML prediction

    Attributes:
        bin: First 6 digits of card number (BIN)
        site: Target site identifier
        hour_of_day: Hour (0-23) when test is performed
        day_of_week: Day of week (0=Monday, 6=Sunday)
        card_network: Card network (visa, mastercard, amex, etc.)
        country_code: Country code from BIN
        card_type: Card type (credit, debit, prepaid)
        historical_success_rate: Historical success rate for this BIN
        site_success_rate: Overall success rate for this site
        recent_attempts: Number of recent attempts on this site
        time_since_last_attempt: Minutes since last attempt on this site
        avg_response_time: Average response time for this site
    """
    bin: str
    site: str
    hour_of_day: int
    day_of_week: int
    card_network: str = "unknown"
    country_code: str = "unknown"
    card_type: str = "credit"
    historical_success_rate: float = 0.5
    site_success_rate: float = 0.5
    recent_attempts: int = 0
    time_since_last_attempt: float = 999999.0
    avg_response_time: float = 5000.0

    def __post_init__(self):
        """Validate features"""
        if len(self.bin) != 6 or not self.bin.isdigit():
            raise ValueError(f"BIN must be 6 digits, got: {self.bin}")

        if not 0 <= self.hour_of_day <= 23:
            raise ValueError(f"Hour must be 0-23, got: {self.hour_of_day}")

        if not 0 <= self.day_of_week <= 6:
            raise ValueError(f"Day of week must be 0-6, got: {self.day_of_week}")

    def to_feature_vector(self) -> List[float]:
        """
        Convert features to numerical vector for ML

        Returns:
            List of numerical features
        """
        # Network encoding (one-hot style)
        network_map = {
            "visa": 1.0,
            "mastercard": 2.0,
            "amex": 3.0,
            "discover": 4.0,
            "unknown": 0.0
        }

        # Type encoding
        type_map = {
            "credit": 1.0,
            "debit": 2.0,
            "prepaid": 3.0,
            "unknown": 0.0
        }

        # BIN numerical value (normalized)
        bin_numeric = int(self.bin) / 999999.0

        # Site hash (simple hash for numerical representation)
        site_hash = hash(self.site) % 10000 / 10000.0

        return [
            bin_numeric,
            site_hash,
            self.hour_of_day / 23.0,
            self.day_of_week / 6.0,
            network_map.get(self.card_network.lower(), 0.0) / 4.0,
            type_map.get(self.card_type.lower(), 0.0) / 3.0,
            self.historical_success_rate,
            self.site_success_rate,
            min(self.recent_attempts / 100.0, 1.0),
            min(self.time_since_last_attempt / 1440.0, 1.0),  # Normalize to days
            min(self.avg_response_time / 10000.0, 1.0)
        ]


@dataclass
class PredictionResult:
    """
    ML prediction result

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
class TrainingData:
    """
    Training data point

    Attributes:
        features: Feature vector
        success: Whether the test was successful
        timestamp: When the test occurred
        metadata: Additional metadata
    """
    features: PredictorFeatures
    success: bool
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


class MLPredictor:
    """
    Machine Learning Predictor for card test success

    This class manages:
    - Training ML models on historical data
    - Making predictions for new tests
    - Incremental learning from new results
    - Model persistence
    - Feature engineering
    - Intelligent recommendations
    """

    def __init__(
        self,
        model_type: ModelType = ModelType.RANDOM_FOREST,
        model_path: Optional[Path] = None,
        min_training_samples: int = 100,
        retrain_threshold: int = 1000,
        confidence_threshold: float = 0.7
    ):
        """
        Initialize ML Predictor

        Args:
            model_type: Type of ML model to use
            model_path: Path to save/load model
            min_training_samples: Minimum samples needed for training
            retrain_threshold: Retrain after this many new samples
            confidence_threshold: Threshold for high-confidence predictions
        """
        self.model_type = model_type
        self.model_path = model_path or Path("ml_predictor_model.pkl")
        self.min_training_samples = min_training_samples
        self.retrain_threshold = retrain_threshold
        self.confidence_threshold = confidence_threshold

        # Model components
        self.model: Optional[Any] = None
        self.scaler: Optional[Any] = None

        # Training data storage
        self.training_data: List[TrainingData] = []
        self.pending_updates: deque = deque(maxlen=retrain_threshold)

        # Statistics tracking
        self.bin_stats: Dict[str, Dict] = defaultdict(lambda: {
            "total": 0,
            "successes": 0,
            "failures": 0,
            "avg_time": 0.0
        })
        self.site_stats: Dict[str, Dict] = defaultdict(lambda: {
            "total": 0,
            "successes": 0,
            "failures": 0,
            "avg_time": 0.0
        })
        self.hourly_stats: Dict[int, Dict] = defaultdict(lambda: {
            "total": 0,
            "successes": 0,
            "failures": 0
        })

        # Model metadata
        self.training_history: List[Dict] = []
        self.is_trained: bool = False
        self.last_training: Optional[datetime] = None

        # Initialize model
        self._initialize_model()

        logger.info(
            f"MLPredictor initialized with model_type={model_type.value}, "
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
        else:
            # Statistical fallback doesn't need sklearn
            pass

        logger.info(f"Model initialized: {self.model_type.value}")

    def predict(self, features: PredictorFeatures) -> PredictionResult:
        """
        Predict probability of success for given features

        Args:
            features: Input features for prediction

        Returns:
            PredictionResult with probability and recommendations
        """
        # Update features with historical data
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
                "features": asdict(features)
            }
        )

        logger.debug(
            f"Prediction: bin={features.bin}, site={features.site}, "
            f"prob={probability:.3f}, conf={confidence:.3f}, rec={recommendation.value}"
        )

        return result

    def train(self, training_data: List[TrainingData]) -> Dict[str, Any]:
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

        # Update statistics
        for data in training_data:
            self._update_statistics(data)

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
        logger.info(f"Training complete: {metrics}")

        return metrics

    def update(self, result: TrainingData) -> None:
        """
        Incremental update with new test result

        Args:
            result: New test result to learn from
        """
        self.pending_updates.append(result)
        self.training_data.append(result)
        self._update_statistics(result)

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
                "bin_stats": dict(self.bin_stats),
                "site_stats": dict(self.site_stats),
                "hourly_stats": dict(self.hourly_stats),
                "training_history": self.training_history,
                "is_trained": self.is_trained,
                "last_training": self.last_training.isoformat() if self.last_training else None,
                "training_samples": len(self.training_data)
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
            self.bin_stats = defaultdict(
                lambda: {"total": 0, "successes": 0, "failures": 0, "avg_time": 0.0},
                model_data["bin_stats"]
            )
            self.site_stats = defaultdict(
                lambda: {"total": 0, "successes": 0, "failures": 0, "avg_time": 0.0},
                model_data["site_stats"]
            )
            self.hourly_stats = defaultdict(
                lambda: {"total": 0, "successes": 0, "failures": 0},
                model_data["hourly_stats"]
            )
            self.training_history = model_data["training_history"]
            self.is_trained = model_data["is_trained"]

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

    def get_recommendations(
        self,
        bin: str,
        site: str
    ) -> List[Dict[str, Any]]:
        """
        Get intelligent recommendations for BIN and site combination

        Args:
            bin: Card BIN
            site: Target site

        Returns:
            List of recommendations
        """
        recommendations = []

        # Get current stats
        bin_stat = self.bin_stats.get(bin, {})
        site_stat = self.site_stats.get(site, {})

        bin_success_rate = (
            bin_stat.get("successes", 0) / bin_stat.get("total", 1)
            if bin_stat.get("total", 0) > 0 else 0.5
        )
        site_success_rate = (
            site_stat.get("successes", 0) / site_stat.get("total", 1)
            if site_stat.get("total", 0) > 0 else 0.5
        )

        # BIN-based recommendations
        if bin_success_rate < 0.3:
            recommendations.append({
                "type": "bin_warning",
                "severity": "high",
                "message": f"BIN {bin} has low success rate ({bin_success_rate:.1%})",
                "suggestion": "Consider using a different BIN or card"
            })
        elif bin_success_rate > 0.7:
            recommendations.append({
                "type": "bin_good",
                "severity": "info",
                "message": f"BIN {bin} has high success rate ({bin_success_rate:.1%})",
                "suggestion": "Good choice for testing"
            })

        # Site-based recommendations
        if site_success_rate < 0.3:
            recommendations.append({
                "type": "site_warning",
                "severity": "high",
                "message": f"Site {site} has low success rate ({site_success_rate:.1%})",
                "suggestion": "Site may have strong fraud detection"
            })

        # Time-based recommendations
        current_hour = datetime.now().hour
        hourly_stat = self.hourly_stats.get(current_hour, {})
        hourly_success_rate = (
            hourly_stat.get("successes", 0) / hourly_stat.get("total", 1)
            if hourly_stat.get("total", 0) > 0 else 0.5
        )

        if hourly_success_rate < 0.4:
            recommendations.append({
                "type": "timing_warning",
                "severity": "medium",
                "message": f"Hour {current_hour} has lower success rate ({hourly_success_rate:.1%})",
                "suggestion": "Consider testing at different time"
            })

        # Find best performing sites
        best_sites = sorted(
            [(s, st) for s, st in self.site_stats.items() if st.get("total", 0) > 10],
            key=lambda x: x[1].get("successes", 0) / max(x[1].get("total", 1), 1),
            reverse=True
        )[:3]

        if best_sites and site not in [s[0] for s in best_sites]:
            recommendations.append({
                "type": "alternative_sites",
                "severity": "info",
                "message": "Better performing sites available",
                "suggestion": f"Try: {', '.join(s[0] for s in best_sites)}"
            })

        return recommendations

    def _enrich_features(self, features: PredictorFeatures) -> PredictorFeatures:
        """Enrich features with historical data"""
        # Update historical success rate
        if features.bin in self.bin_stats:
            bin_stat = self.bin_stats[features.bin]
            if bin_stat["total"] > 0:
                features.historical_success_rate = (
                    bin_stat["successes"] / bin_stat["total"]
                )

        # Update site success rate
        if features.site in self.site_stats:
            site_stat = self.site_stats[features.site]
            if site_stat["total"] > 0:
                features.site_success_rate = (
                    site_stat["successes"] / site_stat["total"]
                )
                features.avg_response_time = site_stat["avg_time"]

        return features

    def _ml_predict(self, features: PredictorFeatures) -> Tuple[float, float]:
        """Make prediction using ML model"""
        if not self.is_trained or self.model is None:
            return self._statistical_predict(features)

        try:
            feature_vector = features.to_feature_vector()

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

    def _statistical_predict(self, features: PredictorFeatures) -> Tuple[float, float]:
        """Fallback statistical prediction"""
        # Weighted average of different factors
        weights = {
            "bin": 0.4,
            "site": 0.3,
            "hour": 0.2,
            "day": 0.1
        }

        probability_components = []

        # BIN component
        if features.bin in self.bin_stats:
            bin_stat = self.bin_stats[features.bin]
            if bin_stat["total"] > 0:
                bin_prob = bin_stat["successes"] / bin_stat["total"]
                probability_components.append(("bin", bin_prob, weights["bin"]))

        # Site component
        if features.site in self.site_stats:
            site_stat = self.site_stats[features.site]
            if site_stat["total"] > 0:
                site_prob = site_stat["successes"] / site_stat["total"]
                probability_components.append(("site", site_prob, weights["site"]))

        # Hour component
        if features.hour_of_day in self.hourly_stats:
            hour_stat = self.hourly_stats[features.hour_of_day]
            if hour_stat["total"] > 0:
                hour_prob = hour_stat["successes"] / hour_stat["total"]
                probability_components.append(("hour", hour_prob, weights["hour"]))

        # Calculate weighted probability
        if probability_components:
            total_weight = sum(w for _, _, w in probability_components)
            probability = sum(
                p * w for _, p, w in probability_components
            ) / total_weight

            # Confidence based on number of data points
            min_samples = min(
                self.bin_stats.get(features.bin, {}).get("total", 0),
                self.site_stats.get(features.site, {}).get("total", 0)
            )
            confidence = min(min_samples / 100.0, 1.0)
        else:
            # No historical data, use defaults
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
                X.append(data.features.to_feature_vector())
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

                self.is_trained = True
                self.last_training = datetime.now()

                return {
                    "success": True,
                    "model_type": self.model_type.value,
                    "samples": len(self.training_data),
                    "train_score": train_score,
                    "timestamp": datetime.now().isoformat()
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

    def _update_statistics(self, data: TrainingData) -> None:
        """Update statistics with new data point"""
        # Update BIN stats
        bin_stat = self.bin_stats[data.features.bin]
        bin_stat["total"] += 1
        if data.success:
            bin_stat["successes"] += 1
        else:
            bin_stat["failures"] += 1

        # Update site stats
        site_stat = self.site_stats[data.features.site]
        site_stat["total"] += 1
        if data.success:
            site_stat["successes"] += 1
        else:
            site_stat["failures"] += 1

        # Update hourly stats
        hour_stat = self.hourly_stats[data.features.hour_of_day]
        hour_stat["total"] += 1
        if data.success:
            hour_stat["successes"] += 1
        else:
            hour_stat["failures"] += 1

    def _generate_recommendation(
        self,
        features: PredictorFeatures,
        probability: float,
        confidence: float
    ) -> Tuple[RecommendationType, str, List[str]]:
        """Generate recommendation based on prediction"""
        alternatives = []

        # High probability and high confidence
        if probability >= 0.7 and confidence >= self.confidence_threshold:
            return (
                RecommendationType.PROCEED,
                f"High success probability ({probability:.1%}) with strong confidence",
                alternatives
            )

        # Low probability and high confidence
        if probability <= 0.3 and confidence >= self.confidence_threshold:
            # Suggest alternatives
            if features.site_success_rate < 0.5:
                alternatives.append("Try a different site with better success rate")

            if features.hour_of_day in [0, 1, 2, 3, 4, 5]:
                alternatives.append("Consider testing during business hours")

            return (
                RecommendationType.AVOID,
                f"Low success probability ({probability:.1%}), not recommended",
                alternatives
            )

        # Medium probability or low confidence
        if probability >= 0.4 and probability <= 0.6:
            alternatives.append("Wait for better timing or more data")

            return (
                RecommendationType.CAUTION,
                f"Moderate success probability ({probability:.1%}), proceed with caution",
                alternatives
            )

        # Low confidence
        if confidence < 0.3:
            return (
                RecommendationType.CAUTION,
                "Insufficient data for reliable prediction",
                ["Gather more historical data before testing"]
            )

        # Default
        return (
            RecommendationType.CAUTION,
            f"Success probability: {probability:.1%}",
            alternatives
        )


__all__ = [
    "ModelType",
    "RecommendationType",
    "PredictorFeatures",
    "PredictionResult",
    "TrainingData",
    "MLPredictor"
]
