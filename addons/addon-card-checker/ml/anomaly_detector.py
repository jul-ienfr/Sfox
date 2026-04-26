
logger = logging.getLogger("addon-card-checker.anomaly_detector")
# -*- coding: utf-8 -*-
"""
Anomaly Detector - Détection d'anomalies dans les métriques
"""

import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import numpy as np

# Essayer d'importer sklearn
try:
    from sklearn.ensemble import IsolationForest
    from sklearn.neighbors import LocalOutlierFactor
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

import logging


class AlertSeverity(Enum):
    """Niveau de sévérité des alertes"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AnomalyType(Enum):
    """Types d'anomalies détectables"""
    SUDDEN_DROP = "sudden_drop"  # Chute soudaine du taux de succès
    SUDDEN_SPIKE = "sudden_spike"  # Pic soudain (potentiel problème)
    CONSISTENT_FAILURE = "consistent_failure"  # Échecs constants
    UNUSUAL_PATTERN = "unusual_pattern"  # Pattern inhabituel
    RATE_LIMIT = "rate_limit"  # Possible rate limiting
    BIN_BLOCKED = "bin_blocked"  # BIN potentiellement bloqué
    SITE_ISSUE = "site_issue"  # Problème avec un site


@dataclass
class Alert:
    """Représente une alerte d'anomalie"""
    alert_id: str
    anomaly_type: AnomalyType
    severity: AlertSeverity
    message: str
    details: Dict[str, Any]
    timestamp: float
    acknowledged: bool = False
    resolved: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            'alert_id': self.alert_id,
            'anomaly_type': self.anomaly_type.value,
            'severity': self.severity.value,
            'message': self.message,
            'details': self.details,
            'timestamp': self.timestamp,
            'acknowledged': self.acknowledged,
            'resolved': self.resolved
        }


@dataclass
class MetricSnapshot:
    """Snapshot de métriques à un instant T"""
    timestamp: float
    success_rate: float
    total_attempts: int
    failures: int
    avg_response_time: float
    unique_bins: int
    unique_sites: int
    metadata: Dict[str, Any] = field(default_factory=dict)


class SimpleAnomalyDetector:
    """
    Détecteur d'anomalies simple sans sklearn.
    Utilise des méthodes statistiques basiques.
    """
    
    def __init__(self, window_size: int = 50, threshold: float = 2.5):
        self.window_size = window_size
        self.threshold = threshold  # Nombre d'écarts-types
        self.history: List[np.ndarray] = []
    
    def fit(self, X: np.ndarray):
        """Entraîne sur les données historiques."""
        self.history = list(X)
        self._compute_stats()
    
    def _compute_stats(self):
        """Calcule les statistiques."""
        if len(self.history) < 2:
            self.mean = np.zeros(len(self.history[0]) if self.history else 1)
            self.std = np.ones_like(self.mean)
            return
        
        data = np.array(self.history[-self.window_size:])
        self.mean = np.mean(data, axis=0)
        self.std = np.std(data, axis=0) + 1e-8
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """
        Prédit si les points sont des anomalies.
        Retourne -1 pour anomalie, 1 pour normal.
        """
        if len(self.history) < 5:
            return np.ones(len(X))
        
        self._compute_stats()
        
        # Calculer le z-score
        z_scores = np.abs((X - self.mean) / self.std)
        
        # Une anomalie si le z-score dépasse le seuil sur au moins une dimension
        max_z = np.max(z_scores, axis=1) if len(z_scores.shape) > 1 else z_scores
        
        predictions = np.where(max_z > self.threshold, -1, 1)
        return predictions
    
    def add_point(self, point: np.ndarray):
        """Ajoute un point à l'historique."""
        self.history.append(point)
        if len(self.history) > self.window_size * 2:
            self.history = self.history[-self.window_size:]


class AnomalyDetector:
    """
    Détecteur d'anomalies pour les métriques du card checker.
    """
    
    def __init__(
        self,
        window_size: int = 100,
        contamination: float = 0.1,
        sensitivity: float = 1.0
    ):
        """
        Args:
            window_size: Taille de la fenêtre historique
            contamination: Proportion attendue d'anomalies
            sensitivity: Facteur de sensibilité (1.0 = normal)
        """
        self.window_size = window_size
        self.contamination = contamination
        self.sensitivity = sensitivity
        
        # Historique des métriques
        self.metric_history: List[MetricSnapshot] = []
        
        # Alertes actives
        self.alerts: Dict[str, Alert] = {}
        self._alert_counter = 0
        
        # Seuils
        self.thresholds = {
            'success_rate_drop': 0.2,  # Chute de 20%
            'success_rate_min': 0.1,   # Minimum 10%
            'failure_streak': 10,       # 10 échecs consécutifs
            'response_time_spike': 3.0, # 3x le temps normal
        }
        
        # Modèle de détection
        self._detector = None
        self._last_trained = 0
        self._train_interval = 3600  # Réentraîner toutes les heures
    
    def detect(self, metrics: Dict[str, Any]) -> List[Alert]:
        """
        Détecte les anomalies dans les métriques.
        
        Args:
            metrics: Dictionnaire de métriques actuelles
            
        Returns:
            Liste des nouvelles alertes
        """
        # Créer un snapshot
        snapshot = MetricSnapshot(
            timestamp=time.time(),
            success_rate=metrics.get('success_rate', 0.5),
            total_attempts=metrics.get('total_attempts', 0),
            failures=metrics.get('failures', 0),
            avg_response_time=metrics.get('avg_response_time', 0.0),
            unique_bins=metrics.get('unique_bins', 0),
            unique_sites=metrics.get('unique_sites', 0),
            metadata=metrics.get('metadata', {})
        )
        
        new_alerts = []
        
        # 1. Détection par règles
        rule_alerts = self._detect_by_rules(snapshot)
        new_alerts.extend(rule_alerts)
        
        # 2. Détection par ML si assez de données
        if len(self.metric_history) >= 20:
            ml_alerts = self._detect_by_ml(snapshot)
            new_alerts.extend(ml_alerts)
        
        # Ajouter au historique
        self.metric_history.append(snapshot)
        
        # Limiter la taille de l'historique
        if len(self.metric_history) > self.window_size * 2:
            self.metric_history = self.metric_history[-self.window_size:]
        
        # Enregistrer les nouvelles alertes
        for alert in new_alerts:
            self.alerts[alert.alert_id] = alert
        
        # Nettoyer les alertes résolues anciennes
        self._cleanup_old_alerts()
        
        return new_alerts
    
    def _detect_by_rules(self, snapshot: MetricSnapshot) -> List[Alert]:
        """Détection basée sur des règles simples."""
        alerts = []
        
        if not self.metric_history:
            return alerts
        
        # Moyenne récente
        recent = self.metric_history[-10:]
        avg_success_rate = sum(s.success_rate for s in recent) / len(recent)
        
        # 1. Chute soudaine du taux de succès
        if (len(recent) >= 5 and 
            snapshot.success_rate < avg_success_rate - self.thresholds['success_rate_drop']):
            alerts.append(self._create_alert(
                AnomalyType.SUDDEN_DROP,
                AlertSeverity.WARNING,
                f"Chute du taux de succès: {snapshot.success_rate*100:.1f}% "
                f"(moyenne: {avg_success_rate*100:.1f}%)",
                {
                    'current_rate': snapshot.success_rate,
                    'average_rate': avg_success_rate,
                    'drop': avg_success_rate - snapshot.success_rate
                }
            ))
        
        # 2. Taux de succès critique
        if snapshot.success_rate < self.thresholds['success_rate_min']:
            alerts.append(self._create_alert(
                AnomalyType.CONSISTENT_FAILURE,
                AlertSeverity.CRITICAL,
                f"Taux de succès critique: {snapshot.success_rate*100:.1f}%",
                {'current_rate': snapshot.success_rate}
            ))
        
        # 3. Série d'échecs
        failure_streak = self._count_failure_streak()
        if failure_streak >= self.thresholds['failure_streak']:
            alerts.append(self._create_alert(
                AnomalyType.CONSISTENT_FAILURE,
                AlertSeverity.WARNING,
                f"Série de {failure_streak} échecs consécutifs",
                {'streak': failure_streak}
            ))
        
        # 4. Pic de temps de réponse
        if len(recent) >= 5:
            avg_response_time = sum(s.avg_response_time for s in recent) / len(recent)
            if (avg_response_time > 0 and
                snapshot.avg_response_time > avg_response_time * self.thresholds['response_time_spike']):
                alerts.append(self._create_alert(
                    AnomalyType.RATE_LIMIT,
                    AlertSeverity.WARNING,
                    f"Temps de réponse anormal: {snapshot.avg_response_time:.1f}s "
                    f"(normal: {avg_response_time:.1f}s)",
                    {
                        'current_time': snapshot.avg_response_time,
                        'average_time': avg_response_time
                    }
                ))
        
        # 5. Patterns spécifiques aux sites/BINs dans metadata
        metadata = snapshot.metadata
        
        # BIN potentiellement bloqué
        if metadata.get('bin_failure_rate', 0) > 0.9:
            alerts.append(self._create_alert(
                AnomalyType.BIN_BLOCKED,
                AlertSeverity.WARNING,
                f"BIN {metadata.get('bin', 'unknown')} potentiellement bloqué",
                {'bin': metadata.get('bin'), 'failure_rate': metadata.get('bin_failure_rate')}
            ))
        
        # Problème avec un site
        if metadata.get('site_failure_rate', 0) > 0.9:
            alerts.append(self._create_alert(
                AnomalyType.SITE_ISSUE,
                AlertSeverity.WARNING,
                f"Site {metadata.get('site', 'unknown')} semble avoir des problèmes",
                {'site': metadata.get('site'), 'failure_rate': metadata.get('site_failure_rate')}
            ))
        
        return alerts
    
    def _detect_by_ml(self, snapshot: MetricSnapshot) -> List[Alert]:
        """Détection basée sur ML."""
        alerts = []
        
        # Convertir en vecteur de features
        feature_vector = self._snapshot_to_features(snapshot)
        
        # Entraîner/réentraîner le modèle si nécessaire
        if (self._detector is None or 
            time.time() - self._last_trained > self._train_interval):
            self._train_detector()
        
        if self._detector is None:
            return alerts
        
        # Prédire
        try:
            prediction = self._detector.predict(feature_vector.reshape(1, -1))
            
            if prediction[0] == -1:  # Anomalie détectée
                # Identifier le type d'anomalie
                anomaly_type, severity = self._classify_anomaly(snapshot, feature_vector)
                
                alerts.append(self._create_alert(
                    anomaly_type,
                    severity,
                    f"Anomalie ML détectée: pattern inhabituel",
                    {
                        'features': {
                            'success_rate': snapshot.success_rate,
                            'attempts': snapshot.total_attempts,
                            'response_time': snapshot.avg_response_time
                        }
                    }
                ))
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
        return alerts
    
    def _train_detector(self):
        """Entraîne le détecteur ML."""
        if len(self.metric_history) < 20:
            return
        
        # Préparer les données
        X = np.array([
            self._snapshot_to_features(s)
            for s in self.metric_history
        ])
        
        if SKLEARN_AVAILABLE:
            self._detector = IsolationForest(
                contamination=self.contamination,
                random_state=42,
                n_estimators=100
            )
            self._detector.fit(X)
        else:
            self._detector = SimpleAnomalyDetector(
                window_size=self.window_size,
                threshold=2.5 / self.sensitivity
            )
            self._detector.fit(X)
        
        self._last_trained = time.time()
    
    def _snapshot_to_features(self, snapshot: MetricSnapshot) -> np.ndarray:
        """Convertit un snapshot en vecteur de features."""
        return np.array([
            snapshot.success_rate,
            snapshot.total_attempts / 100,  # Normaliser
            snapshot.failures / max(snapshot.total_attempts, 1),
            snapshot.avg_response_time / 10,  # Normaliser
            snapshot.unique_bins / 50,  # Normaliser
            snapshot.unique_sites / 20  # Normaliser
        ])
    
    def _classify_anomaly(
        self,
        snapshot: MetricSnapshot,
        features: np.ndarray
    ) -> Tuple[AnomalyType, AlertSeverity]:
        """Classifie le type d'anomalie détectée."""
        # Comparer aux moyennes
        if len(self.metric_history) < 5:
            return AnomalyType.UNUSUAL_PATTERN, AlertSeverity.INFO
        
        recent = self.metric_history[-10:]
        avg_success = sum(s.success_rate for s in recent) / len(recent)
        
        # Chute du taux de succès
        if snapshot.success_rate < avg_success * 0.7:
            if snapshot.success_rate < 0.1:
                return AnomalyType.SUDDEN_DROP, AlertSeverity.CRITICAL
            return AnomalyType.SUDDEN_DROP, AlertSeverity.WARNING
        
        # Pic (taux anormalement élevé peut indiquer un faux positif)
        if snapshot.success_rate > avg_success * 1.5:
            return AnomalyType.SUDDEN_SPIKE, AlertSeverity.INFO
        
        # Par défaut
        return AnomalyType.UNUSUAL_PATTERN, AlertSeverity.INFO
    
    def _count_failure_streak(self) -> int:
        """Compte la série d'échecs consécutifs."""
        streak = 0
        
        for snapshot in reversed(self.metric_history):
            if snapshot.success_rate < 0.1:  # Considéré comme échec
                streak += 1
            else:
                break
        
        return streak
    
    def _create_alert(
        self,
        anomaly_type: AnomalyType,
        severity: AlertSeverity,
        message: str,
        details: Dict[str, Any]
    ) -> Alert:
        """Crée une nouvelle alerte."""
        self._alert_counter += 1
        
        return Alert(
            alert_id=f"alert_{self._alert_counter}_{int(time.time())}",
            anomaly_type=anomaly_type,
            severity=severity,
            message=message,
            details=details,
            timestamp=time.time()
        )
    
    def _cleanup_old_alerts(self, max_age: float = 86400):
        """Nettoie les alertes anciennes."""
        now = time.time()
        
        to_remove = [
            alert_id
            for alert_id, alert in self.alerts.items()
            if alert.resolved and now - alert.timestamp > max_age
        ]
        
        for alert_id in to_remove:
            del self.alerts[alert_id]
    
    def get_alerts(
        self,
        include_resolved: bool = False,
        severity: Optional[AlertSeverity] = None
    ) -> List[Alert]:
        """
        Retourne les alertes actives.
        
        Args:
            include_resolved: Inclure les alertes résolues
            severity: Filtrer par sévérité
            
        Returns:
            Liste d'alertes
        """
        alerts = list(self.alerts.values())
        
        if not include_resolved:
            alerts = [a for a in alerts if not a.resolved]
        
        if severity:
            alerts = [a for a in alerts if a.severity == severity]
        
        # Trier par timestamp décroissant
        alerts.sort(key=lambda a: a.timestamp, reverse=True)
        
        return alerts
    
    def acknowledge_alert(self, alert_id: str) -> bool:
        """Marque une alerte comme acquittée."""
        if alert_id in self.alerts:
            self.alerts[alert_id].acknowledged = True
            return True
        return False
    
    def resolve_alert(self, alert_id: str) -> bool:
        """Marque une alerte comme résolue."""
        if alert_id in self.alerts:
            self.alerts[alert_id].resolved = True
            return True
        return False
    
    def get_stats(self) -> Dict[str, Any]:
        """Retourne les statistiques du détecteur."""
        active_alerts = [a for a in self.alerts.values() if not a.resolved]
        
        return {
            'total_alerts': len(self.alerts),
            'active_alerts': len(active_alerts),
            'critical_alerts': len([a for a in active_alerts if a.severity == AlertSeverity.CRITICAL]),
            'warning_alerts': len([a for a in active_alerts if a.severity == AlertSeverity.WARNING]),
            'info_alerts': len([a for a in active_alerts if a.severity == AlertSeverity.INFO]),
            'history_size': len(self.metric_history),
            'detector_trained': self._detector is not None,
            'last_trained': self._last_trained,
            'sklearn_available': SKLEARN_AVAILABLE
        }
    
    def set_threshold(self, name: str, value: float) -> bool:
        """Configure un seuil."""
        if name in self.thresholds:
            self.thresholds[name] = value
            return True
        return False
    
    def get_thresholds(self) -> Dict[str, float]:
        """Retourne les seuils configurés."""
        return self.thresholds.copy()
