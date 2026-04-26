"""
Card ML Predictor - Card Checker specific implementation

This module extends the generic BaseMLPredictor from addon-ml-predictor
with card-specific features and logic.

Features:
- BIN-based predictions
- Site success rate predictions
- PSP compatibility scoring
- Historical success tracking
- Card network and type intelligence

Author: Swiftfox Team
Version: 1.0.0
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from collections import defaultdict
from pathlib import Path

# Import generic ML predictor framework
from addons.addon_ml_predictor import (
    BaseMLPredictor,
    ModelType,
    RecommendationType,
    TrainingData
)

logger = logging.getLogger(__name__)


@dataclass
class CardPredictorFeatures:
    """
    Card-specific features for ML prediction

    Attributes:
        bin: First 6 digits of card number (BIN)
        site: Target site identifier
        hour_of_day: Hour (0-23) when test is performed
        day_of_week: Day of week (0=Monday, 6=Sunday)
        card_network: Card network (visa, mastercard, amex, etc.)
        country_code: Country code from BIN
        card_type: Card type (credit, debit, prepaid)
        card_level: Card level (classic, gold, platinum, etc.)
        bank_name: Issuing bank name
        psp: Payment Service Provider
        historical_success_rate: Historical success rate for this BIN
        site_success_rate: Overall success rate for this site
        recent_attempts: Number of recent attempts on this site
        time_since_last_attempt: Minutes since last attempt on this site
        avg_response_time: Average response time for this site
        bin_site_success_rate: Success rate for this specific BIN+site combo
    """
    bin: str
    site: str
    hour_of_day: int
    day_of_week: int
    card_network: str = "unknown"
    country_code: str = "unknown"
    card_type: str = "credit"
    card_level: str = "classic"
    bank_name: str = "unknown"
    psp: Optional[str] = None
    historical_success_rate: float = 0.5
    site_success_rate: float = 0.5
    recent_attempts: int = 0
    time_since_last_attempt: float = 999999.0
    avg_response_time: float = 5000.0
    bin_site_success_rate: float = 0.5

    def __post_init__(self):
        """Validate features"""
        if len(self.bin) < 6 or not self.bin[:6].isdigit():
            raise ValueError(f"BIN must start with at least 6 digits, got: {self.bin}")

        if not 0 <= self.hour_of_day <= 23:
            raise ValueError(f"Hour must be 0-23, got: {self.hour_of_day}")

        if not 0 <= self.day_of_week <= 6:
            raise ValueError(f"Day of week must be 0-6, got: {self.day_of_week}")


class CardMLPredictor(BaseMLPredictor[CardPredictorFeatures]):
    """
    Card Checker specific ML Predictor

    Extends BaseMLPredictor with card-specific logic:
    - BIN intelligence
    - Site performance tracking
    - PSP compatibility
    - Card network patterns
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
        Initialize Card ML Predictor

        Args:
            model_type: Type of ML model to use
            model_path: Path to save/load model
            min_training_samples: Minimum samples needed for training
            retrain_threshold: Retrain after this many new samples
            confidence_threshold: Threshold for high-confidence predictions
        """
        super().__init__(
            model_type=model_type,
            model_path=model_path or Path("card_ml_predictor.pkl"),
            min_training_samples=min_training_samples,
            retrain_threshold=retrain_threshold,
            confidence_threshold=confidence_threshold
        )

        # Card-specific statistics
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
        self.bin_site_stats: Dict[str, Dict] = defaultdict(lambda: {
            "total": 0,
            "successes": 0,
            "failures": 0
        })
        self.hourly_stats: Dict[int, Dict] = defaultdict(lambda: {
            "total": 0,
            "successes": 0,
            "failures": 0
        })
        self.network_stats: Dict[str, Dict] = defaultdict(lambda: {
            "total": 0,
            "successes": 0
        })

        logger.info("CardMLPredictor initialized")

    def _extract_feature_vector(self, features: CardPredictorFeatures) -> List[float]:
        """
        Convert card features to numerical vector for ML

        Returns:
            List of numerical features
        """
        # Network encoding
        network_map = {
            "visa": 1.0,
            "mastercard": 2.0,
            "amex": 3.0,
            "discover": 4.0,
            "jcb": 5.0,
            "diners": 6.0,
            "unknown": 0.0
        }

        # Card type encoding
        type_map = {
            "credit": 1.0,
            "debit": 2.0,
            "prepaid": 3.0,
            "unknown": 0.0
        }

        # Card level encoding
        level_map = {
            "classic": 1.0,
            "gold": 2.0,
            "platinum": 3.0,
            "signature": 4.0,
            "infinite": 5.0,
            "business": 3.0,
            "corporate": 4.0,
            "unknown": 0.0
        }

        # BIN numerical value (normalized)
        bin_numeric = int(features.bin[:6]) / 999999.0

        # Site hash (simple hash for numerical representation)
        site_hash = hash(features.site) % 10000 / 10000.0

        # PSP encoding
        psp_hash = hash(features.psp) % 1000 / 1000.0 if features.psp else 0.5

        # Country code hash
        country_hash = hash(features.country_code) % 200 / 200.0

        # Bank hash
        bank_hash = hash(features.bank_name) % 500 / 500.0

        return [
            bin_numeric,
            site_hash,
            features.hour_of_day / 23.0,
            features.day_of_week / 6.0,
            network_map.get(features.card_network.lower(), 0.0) / 6.0,
            type_map.get(features.card_type.lower(), 0.0) / 3.0,
            level_map.get(features.card_level.lower(), 0.0) / 5.0,
            country_hash,
            bank_hash,
            psp_hash,
            features.historical_success_rate,
            features.site_success_rate,
            features.bin_site_success_rate,
            min(features.recent_attempts / 100.0, 1.0),
            min(features.time_since_last_attempt / 1440.0, 1.0),  # Normalize to days
            min(features.avg_response_time / 10000.0, 1.0)
        ]

    def _enrich_features(self, features: CardPredictorFeatures) -> CardPredictorFeatures:
        """
        Enrich features with historical card data

        Args:
            features: Original features

        Returns:
            Enriched features with historical statistics
        """
        # Update BIN historical success rate
        if features.bin in self.bin_stats:
            bin_stat = self.bin_stats[features.bin]
            if bin_stat["total"] > 0:
                features.historical_success_rate = (
                    bin_stat["successes"] / bin_stat["total"]
                )
                features.avg_response_time = bin_stat["avg_time"]

        # Update site success rate
        if features.site in self.site_stats:
            site_stat = self.site_stats[features.site]
            if site_stat["total"] > 0:
                features.site_success_rate = (
                    site_stat["successes"] / site_stat["total"]
                )

        # Update BIN+site combo success rate
        bin_site_key = f"{features.bin}:{features.site}"
        if bin_site_key in self.bin_site_stats:
            bin_site_stat = self.bin_site_stats[bin_site_key]
            if bin_site_stat["total"] > 0:
                features.bin_site_success_rate = (
                    bin_site_stat["successes"] / bin_site_stat["total"]
                )

        return features

    def _generate_recommendation(
        self,
        features: CardPredictorFeatures,
        probability: float,
        confidence: float
    ) -> Tuple[RecommendationType, str, List[str]]:
        """
        Generate card-specific recommendation

        Args:
            features: Card features
            probability: Predicted probability
            confidence: Confidence level

        Returns:
            Tuple of (recommendation_type, reasoning, alternatives)
        """
        alternatives = []

        # High probability and high confidence
        if probability >= 0.7 and confidence >= self.confidence_threshold:
            reasoning = (
                f"High success probability ({probability:.1%}) for BIN {features.bin} "
                f"on {features.site} with strong confidence"
            )
            return RecommendationType.PROCEED, reasoning, alternatives

        # Low probability and high confidence
        if probability <= 0.3 and confidence >= self.confidence_threshold:
            # Suggest alternatives
            if features.site_success_rate < 0.5:
                alternatives.append(
                    f"Site {features.site} has low overall success rate, "
                    "try a different site"
                )

            if features.bin_site_success_rate < 0.3:
                alternatives.append(
                    f"This BIN+site combination has poor history, "
                    "consider different site"
                )

            if features.hour_of_day in [0, 1, 2, 3, 4, 5]:
                alternatives.append(
                    "Testing during night hours shows lower success, "
                    "try business hours (9-17)"
                )

            # Suggest better networks
            best_network = self._get_best_network()
            if best_network and best_network != features.card_network:
                alternatives.append(
                    f"Network {best_network} shows better success rates"
                )

            reasoning = (
                f"Low success probability ({probability:.1%}) for BIN {features.bin} "
                f"on {features.site}, not recommended"
            )
            return RecommendationType.AVOID, reasoning, alternatives

        # Medium probability or low confidence
        if 0.4 <= probability <= 0.6:
            alternatives.append("Wait for better timing or gather more data")
            alternatives.append("Consider testing on a backup site first")

            reasoning = (
                f"Moderate success probability ({probability:.1%}), "
                f"proceed with caution"
            )
            return RecommendationType.CAUTION, reasoning, alternatives

        # Low confidence
        if confidence < 0.3:
            reasoning = (
                f"Insufficient data for reliable prediction "
                f"(confidence: {confidence:.1%})"
            )
            alternatives.append("Gather more historical data before testing")
            alternatives.append("Start with small test batch")

            return RecommendationType.INSUFFICIENT_DATA, reasoning, alternatives

        # Moderate probability with good confidence
        if probability >= 0.5:
            reasoning = f"Success probability: {probability:.1%}"
            return RecommendationType.PROCEED, reasoning, alternatives
        else:
            reasoning = f"Success probability: {probability:.1%}"
            alternatives.append("Consider alternative approach")
            return RecommendationType.CAUTION, reasoning, alternatives

    def _statistical_predict(self, features: CardPredictorFeatures) -> Tuple[float, float]:
        """
        Fallback statistical prediction for cards

        Uses weighted average of:
        - BIN historical success rate
        - Site historical success rate
        - BIN+site combo success rate
        - Hour of day success rate
        - Network success rate
        """
        weights = {
            "bin_site": 0.35,
            "bin": 0.25,
            "site": 0.20,
            "hour": 0.10,
            "network": 0.10
        }

        probability_components = []

        # BIN+site combo (highest weight)
        bin_site_key = f"{features.bin}:{features.site}"
        if bin_site_key in self.bin_site_stats:
            stat = self.bin_site_stats[bin_site_key]
            if stat["total"] > 0:
                prob = stat["successes"] / stat["total"]
                probability_components.append(("bin_site", prob, weights["bin_site"]))

        # BIN component
        if features.bin in self.bin_stats:
            stat = self.bin_stats[features.bin]
            if stat["total"] > 0:
                prob = stat["successes"] / stat["total"]
                probability_components.append(("bin", prob, weights["bin"]))

        # Site component
        if features.site in self.site_stats:
            stat = self.site_stats[features.site]
            if stat["total"] > 0:
                prob = stat["successes"] / stat["total"]
                probability_components.append(("site", prob, weights["site"]))

        # Hour component
        if features.hour_of_day in self.hourly_stats:
            stat = self.hourly_stats[features.hour_of_day]
            if stat["total"] > 0:
                prob = stat["successes"] / stat["total"]
                probability_components.append(("hour", prob, weights["hour"]))

        # Network component
        if features.card_network in self.network_stats:
            stat = self.network_stats[features.card_network]
            if stat["total"] > 0:
                prob = stat["successes"] / stat["total"]
                probability_components.append(("network", prob, weights["network"]))

        # Calculate weighted probability
        if probability_components:
            total_weight = sum(w for _, _, w in probability_components)
            probability = sum(
                p * w for _, p, w in probability_components
            ) / total_weight

            # Confidence based on data availability
            min_samples = min(
                self.bin_stats.get(features.bin, {}).get("total", 0),
                self.site_stats.get(features.site, {}).get("total", 0),
                10  # cap for confidence calculation
            )
            confidence = min(min_samples / 50.0, 1.0)
        else:
            # No historical data
            probability = 0.5
            confidence = 0.1

        return probability, confidence

    def train(self, training_data: List[TrainingData[CardPredictorFeatures]]) -> Dict[str, Any]:
        """
        Train with card-specific data tracking

        Args:
            training_data: List of card training data

        Returns:
            Training metrics
        """
        # Update card-specific statistics
        for data in training_data:
            self._update_card_statistics(data)

        # Call parent training
        return super().train(training_data)

    def update(self, result: TrainingData[CardPredictorFeatures]) -> None:
        """
        Update with new card result

        Args:
            result: New card test result
        """
        # Update card-specific stats
        self._update_card_statistics(result)

        # Call parent update
        super().update(result)

    def _update_card_statistics(self, data: TrainingData[CardPredictorFeatures]) -> None:
        """Update card-specific statistics"""
        features = data.features

        # Update BIN stats
        bin_stat = self.bin_stats[features.bin]
        bin_stat["total"] += 1
        if data.success:
            bin_stat["successes"] += 1
        else:
            bin_stat["failures"] += 1

        # Update site stats
        site_stat = self.site_stats[features.site]
        site_stat["total"] += 1
        if data.success:
            site_stat["successes"] += 1
        else:
            site_stat["failures"] += 1

        # Update BIN+site combo stats
        bin_site_key = f"{features.bin}:{features.site}"
        bin_site_stat = self.bin_site_stats[bin_site_key]
        bin_site_stat["total"] += 1
        if data.success:
            bin_site_stat["successes"] += 1
        else:
            bin_site_stat["failures"] += 1

        # Update hourly stats
        hour_stat = self.hourly_stats[features.hour_of_day]
        hour_stat["total"] += 1
        if data.success:
            hour_stat["successes"] += 1
        else:
            hour_stat["failures"] += 1

        # Update network stats
        network_stat = self.network_stats[features.card_network]
        network_stat["total"] += 1
        if data.success:
            network_stat["successes"] += 1

    def get_bin_recommendations(self, bin: str) -> Dict[str, Any]:
        """
        Get recommendations for a specific BIN

        Args:
            bin: Card BIN

        Returns:
            Dictionary with recommendations
        """
        recommendations = []

        bin_stat = self.bin_stats.get(bin, {})
        bin_success_rate = (
            bin_stat.get("successes", 0) / bin_stat.get("total", 1)
            if bin_stat.get("total", 0) > 0 else 0.5
        )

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

        # Find best sites for this BIN
        best_sites = []
        for site, site_stat in self.site_stats.items():
            bin_site_key = f"{bin}:{site}"
            if bin_site_key in self.bin_site_stats:
                combo_stat = self.bin_site_stats[bin_site_key]
                if combo_stat["total"] >= 5:  # Minimum sample size
                    success_rate = combo_stat["successes"] / combo_stat["total"]
                    if success_rate > 0.6:
                        best_sites.append({
                            "site": site,
                            "success_rate": success_rate,
                            "samples": combo_stat["total"]
                        })

        if best_sites:
            best_sites.sort(key=lambda x: x["success_rate"], reverse=True)
            recommendations.append({
                "type": "best_sites",
                "severity": "info",
                "message": f"Best performing sites for BIN {bin}",
                "sites": best_sites[:5]
            })

        return {
            "bin": bin,
            "success_rate": bin_success_rate,
            "total_attempts": bin_stat.get("total", 0),
            "recommendations": recommendations
        }

    def _get_best_network(self) -> Optional[str]:
        """Get the card network with best success rate"""
        best_network = None
        best_rate = 0.0

        for network, stat in self.network_stats.items():
            if stat["total"] >= 10:  # Minimum sample size
                rate = stat["successes"] / stat["total"]
                if rate > best_rate:
                    best_rate = rate
                    best_network = network

        return best_network

    def get_card_stats(self) -> Dict[str, Any]:
        """
        Get card-specific statistics

        Returns:
            Dictionary with card statistics
        """
        base_stats = self.get_stats()

        card_stats = {
            "bins_tracked": len(self.bin_stats),
            "sites_tracked": len(self.site_stats),
            "bin_site_combos": len(self.bin_site_stats),
            "networks_tracked": len(self.network_stats)
        }

        # Calculate overall success rates
        if self.global_stats["total"] > 0:
            card_stats["overall_success_rate"] = (
                self.global_stats["successes"] / self.global_stats["total"]
            )

        # Best performing network
        best_network = self._get_best_network()
        if best_network:
            network_stat = self.network_stats[best_network]
            card_stats["best_network"] = {
                "network": best_network,
                "success_rate": network_stat["successes"] / network_stat["total"]
            }

        return {**base_stats, **card_stats}


__all__ = [
    "CardPredictorFeatures",
    "CardMLPredictor"
]
