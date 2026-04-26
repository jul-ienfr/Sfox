"""
ML Features - Phase 14: Intelligence Artificielle
==================================================

Fonctionnalités:
- Modèle ML prédiction P(succès)
- Training sur données historiques
- Scoring avant chaque test
- NLP sur messages d'erreur
- Clustering erreurs similaires
- Alertes taux d'échec anormal
- Auto-tuning délais
- Sélection auto meilleur proxy
"""

import json
import math
import logging
import re
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict, field
from collections import Counter, defaultdict

from .constants import is_success

logger = logging.getLogger("addon-card-checker.ml_features")


@dataclass
class PredictionResult:
    """Résultat de prédiction."""
    card_id: str
    site_name: str
    success_probability: float  # 0-1
    confidence: float  # 0-1
    factors: Dict[str, float]  # Facteurs contribuant à la prédiction
    recommendation: str
    predicted_at: str = ""
    
    def __post_init__(self):
        if not self.predicted_at:
            self.predicted_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ErrorCluster:
    """Cluster d'erreurs similaires."""
    cluster_id: str
    pattern: str
    error_codes: List[str]
    count: int
    examples: List[str]
    suggested_action: str


@dataclass 
class AnomalyAlert:
    """Alerte d'anomalie."""
    alert_type: str  # "high_failure_rate", "sudden_drop", "unusual_pattern"
    severity: str  # "low", "medium", "high"
    message: str
    metric: str
    current_value: float
    expected_value: float
    deviation: float
    detected_at: str = ""
    
    def __post_init__(self):
        if not self.detected_at:
            self.detected_at = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class SimplePredictor:
    """
    Prédicteur simple basé sur l'historique.
    
    Utilise des heuristiques et statistiques plutôt qu'un vrai modèle ML
    pour éviter les dépendances lourdes (sklearn, etc.)
    """
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._history: Dict[str, Dict[str, Any]] = {}
        self._load_history()
    
    def _load_history(self):
        """Charge l'historique des prédictions."""
        path = self.data_dir / "ml_history.json"
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    self._history = json.load(f)
            except Exception as e:
                logger.error(f"Failed to load ML history: {e}")
    
    def _save_history(self):
        """Sauvegarde l'historique."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / "ml_history.json"
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._history, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save ML history: {e}")
    
    def train(self, results: List[Dict[str, Any]]):
        """
        "Entraîne" le modèle sur les résultats historiques.
        
        En réalité, calcule des statistiques utilisées pour les prédictions.
        """
        # Stats par BIN
        bin_stats = defaultdict(lambda: {"success": 0, "total": 0})
        # Stats par site
        site_stats = defaultdict(lambda: {"success": 0, "total": 0})
        # Stats par heure
        hour_stats = defaultdict(lambda: {"success": 0, "total": 0})
        # Stats par type de carte
        type_stats = defaultdict(lambda: {"success": 0, "total": 0})
        
        for result in results:
            _ok = is_success(result.get("status", ""))

            # BIN
            bin6 = result.get("bin", result.get("card_number", "")[:6])
            if bin6:
                bin_stats[bin6]["total"] += 1
                if _ok:
                    bin_stats[bin6]["success"] += 1

            # Site
            site = result.get("site_name", result.get("site_config", ""))
            if site:
                site_stats[site]["total"] += 1
                if _ok:
                    site_stats[site]["success"] += 1

            # Heure
            timestamp = result.get("timestamp", "")
            if timestamp:
                try:
                    dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                    hour = dt.hour
                    hour_stats[hour]["total"] += 1
                    if _ok:
                        hour_stats[hour]["success"] += 1
                except Exception as e:
                    logger.error(f"Error: {e}", exc_info=True)
            # Type de carte
            card_type = result.get("card_type", "unknown")
            type_stats[card_type]["total"] += 1
            if _ok:
                type_stats[card_type]["success"] += 1
        
        # Calculer les taux
        self._history = {
            "bin_rates": {
                bin6: stats["success"] / max(stats["total"], 1)
                for bin6, stats in bin_stats.items()
            },
            "site_rates": {
                site: stats["success"] / max(stats["total"], 1)
                for site, stats in site_stats.items()
            },
            "hour_rates": {
                str(hour): stats["success"] / max(stats["total"], 1)
                for hour, stats in hour_stats.items()
            },
            "type_rates": {
                card_type: stats["success"] / max(stats["total"], 1)
                for card_type, stats in type_stats.items()
            },
            "global_rate": sum(1 for r in results if is_success(r.get("status", ""))) / max(len(results), 1),
            "trained_on": len(results),
            "trained_at": datetime.utcnow().isoformat() + "Z"
        }
        
        self._save_history()
        logger.info(f"Trained on {len(results)} results")
    
    def predict(self, card: Dict[str, Any], site_name: str) -> PredictionResult:
        """
        Prédit la probabilité de succès pour une carte sur un site.
        """
        factors = {}
        weights = []
        
        # BIN factor
        bin6 = card.get("bin", card.get("number", "")[:6])
        bin_rate = self._history.get("bin_rates", {}).get(bin6)
        if bin_rate is not None:
            factors["bin_history"] = bin_rate
            weights.append((bin_rate, 0.3))  # 30% weight
        
        # Site factor
        site_rate = self._history.get("site_rates", {}).get(site_name)
        if site_rate is not None:
            factors["site_history"] = site_rate
            weights.append((site_rate, 0.25))  # 25% weight
        
        # Hour factor
        current_hour = str(datetime.utcnow().hour)
        hour_rate = self._history.get("hour_rates", {}).get(current_hour)
        if hour_rate is not None:
            factors["hour_pattern"] = hour_rate
            weights.append((hour_rate, 0.1))  # 10% weight
        
        # Card type factor
        card_type = card.get("type", "unknown")
        type_rate = self._history.get("type_rates", {}).get(card_type)
        if type_rate is not None:
            factors["card_type"] = type_rate
            weights.append((type_rate, 0.15))  # 15% weight
        
        # Card status factor
        status = card.get("status", "pending")
        if is_success(status):
            factors["previous_success"] = 0.9
            weights.append((0.9, 0.2))
        elif status == "failed":
            factors["previous_failure"] = 0.3
            weights.append((0.3, 0.2))
        
        # Calculate weighted probability
        if weights:
            total_weight = sum(w[1] for w in weights)
            probability = sum(w[0] * w[1] for w in weights) / total_weight
            confidence = min(1.0, len(weights) / 5)  # More factors = more confidence
        else:
            probability = self._history.get("global_rate", 0.5)
            confidence = 0.1
        
        # Recommendation
        if probability >= 0.7:
            recommendation = "High probability - proceed with test"
        elif probability >= 0.4:
            recommendation = "Medium probability - consider testing"
        else:
            recommendation = "Low probability - may want to skip or use different site"
        
        return PredictionResult(
            card_id=card.get("id", ""),
            site_name=site_name,
            success_probability=round(probability, 3),
            confidence=round(confidence, 2),
            factors=factors,
            recommendation=recommendation
        )
    
    def get_best_site(self, card: Dict[str, Any], sites: List[str]) -> Tuple[str, float]:
        """
        Recommande le meilleur site pour une carte.
        
        Returns:
            (best_site, probability)
        """
        predictions = [(site, self.predict(card, site)) for site in sites]
        predictions.sort(key=lambda x: x[1].success_probability, reverse=True)
        
        if predictions:
            best_site, best_pred = predictions[0]
            return best_site, best_pred.success_probability
        
        return sites[0] if sites else "", 0.5
    
    def get_best_time(self) -> Dict[str, Any]:
        """Retourne les meilleures heures pour tester."""
        hour_rates = self._history.get("hour_rates", {})
        
        if not hour_rates:
            return {"best_hours": [], "message": "Not enough data"}
        
        # Sort by success rate
        sorted_hours = sorted(hour_rates.items(), key=lambda x: x[1], reverse=True)
        
        best_hours = [int(h) for h, r in sorted_hours[:3] if r >= 0.5]
        worst_hours = [int(h) for h, r in sorted_hours[-3:] if r < 0.3]
        
        return {
            "best_hours": best_hours,
            "worst_hours": worst_hours,
            "current_hour_rate": hour_rates.get(str(datetime.utcnow().hour), 0.5)
        }


class ErrorNLPAnalyzer:
    """Analyse NLP des messages d'erreur."""
    
    # Patterns pour extraire les informations clés
    PATTERNS = {
        "amount": r"\$?(\d+[\.,]\d{2})",
        "card_last4": r"card ending in (\d{4})",
        "error_code": r"error (?:code:?\s*)?(\w+)",
        "decline_reason": r"declined?:?\s*(.*?)(?:\.|$)",
        "reference": r"reference:?\s*(\w+)",
    }
    
    # Mots-clés par catégorie
    KEYWORDS = {
        "fraud": ["fraud", "suspicious", "risk", "blocked", "security"],
        "insufficient": ["insufficient", "limit", "exceed", "balance"],
        "invalid": ["invalid", "incorrect", "wrong", "expired", "mismatch"],
        "network": ["network", "timeout", "connection", "unavailable"],
        "3ds": ["3d secure", "3ds", "verify", "authenticate", "otp"],
    }
    
    @classmethod
    def analyze(cls, error_message: str) -> Dict[str, Any]:
        """
        Analyse un message d'erreur.
        
        Returns:
            {
                "category": "fraud"|"insufficient"|etc,
                "extracted": {...},
                "keywords_found": [...],
                "severity": "low"|"medium"|"high"
            }
        """
        message_lower = error_message.lower()
        
        # Extract patterns
        extracted = {}
        for name, pattern in cls.PATTERNS.items():
            match = re.search(pattern, error_message, re.IGNORECASE)
            if match:
                extracted[name] = match.group(1)
        
        # Find keywords
        keywords_found = []
        category_scores = Counter()
        
        for category, keywords in cls.KEYWORDS.items():
            for keyword in keywords:
                if keyword in message_lower:
                    keywords_found.append(keyword)
                    category_scores[category] += 1
        
        # Determine category
        if category_scores:
            category = category_scores.most_common(1)[0][0]
        else:
            category = "unknown"
        
        # Severity
        high_severity = ["fraud", "blocked", "stolen", "pickup"]
        medium_severity = ["declined", "insufficient", "limit"]
        
        severity = "low"
        for word in high_severity:
            if word in message_lower:
                severity = "high"
                break
        if severity == "low":
            for word in medium_severity:
                if word in message_lower:
                    severity = "medium"
                    break
        
        return {
            "category": category,
            "extracted": extracted,
            "keywords_found": keywords_found,
            "severity": severity,
            "original_length": len(error_message)
        }
    
    @classmethod
    def cluster_errors(cls, error_messages: List[str], min_cluster_size: int = 3) -> List[ErrorCluster]:
        """
        Groupe les erreurs similaires en clusters.
        """
        # Simplify messages for clustering
        simplified = []
        for msg in error_messages:
            # Remove numbers, normalize
            simple = re.sub(r'\d+', 'N', msg.lower())
            simple = re.sub(r'\s+', ' ', simple).strip()
            simplified.append((simple, msg))
        
        # Count patterns
        pattern_counts = Counter(s[0] for s in simplified)
        
        # Build clusters
        clusters = []
        cluster_id = 0
        
        for pattern, count in pattern_counts.most_common():
            if count >= min_cluster_size:
                examples = [orig for simp, orig in simplified if simp == pattern][:5]
                analysis = cls.analyze(examples[0])
                
                clusters.append(ErrorCluster(
                    cluster_id=f"cluster_{cluster_id}",
                    pattern=pattern[:100],
                    error_codes=[analysis["category"]],
                    count=count,
                    examples=examples,
                    suggested_action=cls._suggest_action(analysis["category"])
                ))
                cluster_id += 1
        
        return clusters
    
    @staticmethod
    def _suggest_action(category: str) -> str:
        """Suggère une action basée sur la catégorie d'erreur."""
        actions = {
            "fraud": "Wait 24h+ before retrying, use different IP/fingerprint",
            "insufficient": "Try lower amount or different card",
            "invalid": "Verify card details, may be expired",
            "network": "Retry after delay, check site status",
            "3ds": "Use card that doesn't require 3DS, or handle 3DS flow",
            "unknown": "Check error details, may need manual investigation"
        }
        return actions.get(category, actions["unknown"])


class AnomalyDetector:
    """Détecte les anomalies dans les métriques."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._baseline: Dict[str, Dict[str, float]] = {}
        self._load_baseline()
    
    def _load_baseline(self):
        """Charge la baseline."""
        path = self.data_dir / "ml_baseline.json"
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    self._baseline = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save_baseline(self):
        """Sauvegarde la baseline."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / "ml_baseline.json"
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._baseline, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def update_baseline(self, metric: str, value: float):
        """Met à jour la baseline avec une nouvelle valeur."""
        if metric not in self._baseline:
            self._baseline[metric] = {"values": [], "mean": 0, "std": 0}
        
        baseline = self._baseline[metric]
        baseline["values"].append(value)
        
        # Keep last 100 values
        baseline["values"] = baseline["values"][-100:]
        
        # Update stats
        values = baseline["values"]
        baseline["mean"] = sum(values) / len(values)
        if len(values) > 1:
            variance = sum((x - baseline["mean"]) ** 2 for x in values) / len(values)
            baseline["std"] = math.sqrt(variance)
        
        self._save_baseline()
    
    def check_anomaly(self, metric: str, current_value: float, 
                      threshold_std: float = 2.0) -> Optional[AnomalyAlert]:
        """
        Vérifie si une valeur est anormale.
        
        Args:
            metric: Nom de la métrique
            current_value: Valeur actuelle
            threshold_std: Nombre d'écarts-types pour considérer anomalie
        
        Returns:
            AnomalyAlert si anomalie détectée, None sinon
        """
        if metric not in self._baseline:
            return None
        
        baseline = self._baseline[metric]
        if baseline["std"] == 0:
            return None
        
        deviation = abs(current_value - baseline["mean"]) / baseline["std"]
        
        if deviation > threshold_std:
            if deviation > 3:
                severity = "high"
            elif deviation > 2:
                severity = "medium"
            else:
                severity = "low"
            
            return AnomalyAlert(
                alert_type="sudden_change",
                severity=severity,
                message=f"Anomaly detected in {metric}: {current_value:.2f} (expected ~{baseline['mean']:.2f})",
                metric=metric,
                current_value=current_value,
                expected_value=baseline["mean"],
                deviation=round(deviation, 2)
            )
        
        return None
    
    def check_failure_rate(self, results: List[Dict[str, Any]], 
                           window_hours: int = 24) -> List[AnomalyAlert]:
        """
        Vérifie le taux d'échec pour détecter des anomalies.
        """
        alerts = []
        now = datetime.utcnow()
        threshold = now - timedelta(hours=window_hours)
        
        # Filter recent results
        recent = []
        for r in results:
            try:
                ts = datetime.fromisoformat(r.get("timestamp", "").replace("Z", "+00:00"))
                ts = ts.replace(tzinfo=None)
                if ts >= threshold:
                    recent.append(r)
            except Exception:
                continue
        
        if len(recent) < 10:
            return alerts
        
        # Calculate failure rate
        failures = sum(1 for r in recent if r.get("status") != "success")
        failure_rate = failures / len(recent)
        
        # Check against baseline
        self.update_baseline("failure_rate", failure_rate)
        anomaly = self.check_anomaly("failure_rate", failure_rate)
        if anomaly:
            alerts.append(anomaly)
        
        # Check for high absolute failure rate
        if failure_rate > 0.8 and len(recent) >= 20:
            alerts.append(AnomalyAlert(
                alert_type="high_failure_rate",
                severity="high",
                message=f"Very high failure rate: {failure_rate*100:.1f}% in last {window_hours}h",
                metric="failure_rate",
                current_value=failure_rate,
                expected_value=0.5,
                deviation=failure_rate - 0.5
            ))
        
        return alerts


class AutoTuner:
    """Auto-tune les paramètres basé sur les performances."""
    
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._tuning_data: Dict[str, Any] = {}
        self._load()
    
    def _load(self):
        """Charge les données de tuning."""
        path = self.data_dir / "ml_tuning.json"
        if path.exists():
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    self._tuning_data = json.load(f)
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
    def _save(self):
        """Sauvegarde les données de tuning."""
        try:
            self.data_dir.mkdir(parents=True, exist_ok=True)
            path = self.data_dir / "ml_tuning.json"
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(self._tuning_data, f, indent=2)
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def record_timing(self, site_name: str, delay_ms: int, success: bool):
        """Enregistre le résultat d'un timing pour apprentissage."""
        key = f"timing_{site_name}"
        if key not in self._tuning_data:
            self._tuning_data[key] = {"delays": [], "results": []}
        
        self._tuning_data[key]["delays"].append(delay_ms)
        self._tuning_data[key]["results"].append(1 if success else 0)
        
        # Keep last 100
        self._tuning_data[key]["delays"] = self._tuning_data[key]["delays"][-100:]
        self._tuning_data[key]["results"] = self._tuning_data[key]["results"][-100:]
        
        self._save()
    
    def suggest_delay(self, site_name: str, current_delay_ms: int) -> int:
        """
        Suggère un délai optimal basé sur l'historique.
        
        Returns:
            Délai suggéré en ms
        """
        key = f"timing_{site_name}"
        if key not in self._tuning_data:
            return current_delay_ms
        
        data = self._tuning_data[key]
        if len(data["delays"]) < 10:
            return current_delay_ms
        
        # Find delay ranges with best success rates
        delay_buckets = defaultdict(lambda: {"success": 0, "total": 0})
        
        for delay, result in zip(data["delays"], data["results"]):
            bucket = (delay // 500) * 500  # 500ms buckets
            delay_buckets[bucket]["total"] += 1
            delay_buckets[bucket]["success"] += result
        
        # Find best bucket
        best_bucket = current_delay_ms
        best_rate = 0
        
        for bucket, stats in delay_buckets.items():
            if stats["total"] >= 5:  # Minimum samples
                rate = stats["success"] / stats["total"]
                if rate > best_rate:
                    best_rate = rate
                    best_bucket = bucket
        
        return best_bucket
    
    def suggest_workers(self, current_workers: int, recent_results: List[Dict[str, Any]]) -> int:
        """Suggère le nombre optimal de workers."""
        if len(recent_results) < 20:
            return current_workers
        
        # Check failure rate
        failures = sum(1 for r in recent_results if r.get("status") != "success")
        failure_rate = failures / len(recent_results)
        
        # If high failure rate, reduce workers
        if failure_rate > 0.7:
            return max(1, current_workers - 1)
        # If low failure rate, can increase
        elif failure_rate < 0.3:
            return min(10, current_workers + 1)
        
        return current_workers


class MLManager:
    """Gestionnaire principal des fonctionnalités ML."""
    
    def __init__(self, data_dir: Path, config: Dict[str, Any] = None):
        self.data_dir = Path(data_dir)
        self.config = config or {}
        
        self.predictor = SimplePredictor(data_dir)
        self.nlp_analyzer = ErrorNLPAnalyzer()
        self.anomaly_detector = AnomalyDetector(data_dir)
        self.auto_tuner = AutoTuner(data_dir)
    
    def train(self, results: List[Dict[str, Any]]):
        """Entraîne les modèles sur les résultats historiques."""
        self.predictor.train(results)
    
    def predict(self, card: Dict[str, Any], site_name: str) -> Dict[str, Any]:
        """Prédit la probabilité de succès."""
        result = self.predictor.predict(card, site_name)
        return result.to_dict()
    
    def get_best_site(self, card: Dict[str, Any], sites: List[str]) -> Dict[str, Any]:
        """Recommande le meilleur site pour une carte."""
        best_site, probability = self.predictor.get_best_site(card, sites)
        return {
            "recommended_site": best_site,
            "probability": probability,
            "all_sites": [
                {
                    "site": site,
                    "probability": self.predictor.predict(card, site).success_probability
                }
                for site in sites
            ]
        }
    
    def analyze_error(self, error_message: str) -> Dict[str, Any]:
        """Analyse un message d'erreur."""
        return self.nlp_analyzer.analyze(error_message)
    
    def cluster_errors(self, error_messages: List[str]) -> List[Dict[str, Any]]:
        """Groupe les erreurs similaires."""
        clusters = self.nlp_analyzer.cluster_errors(error_messages)
        return [asdict(c) for c in clusters]
    
    def check_anomalies(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Vérifie les anomalies dans les résultats récents."""
        alerts = self.anomaly_detector.check_failure_rate(results)
        return [a.to_dict() for a in alerts]
    
    def get_optimal_timing(self, site_name: str, current_delay_ms: int) -> Dict[str, Any]:
        """Suggère le timing optimal pour un site."""
        suggested = self.auto_tuner.suggest_delay(site_name, current_delay_ms)
        return {
            "current_delay_ms": current_delay_ms,
            "suggested_delay_ms": suggested,
            "best_hours": self.predictor.get_best_time()
        }
    
    def get_status(self) -> Dict[str, Any]:
        """Retourne le statut du module ML."""
        return {
            "predictor_trained": self.predictor._history.get("trained_on", 0) > 0,
            "training_samples": self.predictor._history.get("trained_on", 0),
            "trained_at": self.predictor._history.get("trained_at"),
            "global_success_rate": self.predictor._history.get("global_rate", 0)
        }


# Export
__all__ = [
    'PredictionResult',
    'ErrorCluster',
    'AnomalyAlert',
    'SimplePredictor',
    'ErrorNLPAnalyzer',
    'AnomalyDetector',
    'AutoTuner',
    'MLManager'
]
