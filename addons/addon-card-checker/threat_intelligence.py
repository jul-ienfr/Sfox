"""
Threat Intelligence - Système de détection de fraude et gestion de menaces.

Détecte les patterns suspects, gère les blacklists, calcule les scores de menace,
et génère des alertes en temps réel pour les activités frauduleuses.

Features :
- Détection de fraude patterns (trop de tests, séquences BIN, etc.)
- Blacklist management (IP, BIN, emails, fingerprints)
- Threat scoring avec niveaux (LOW, MEDIUM, HIGH, CRITICAL)
- Alertes en temps réel
- IP reputation checking
- Géolocalisation incohérente
- Pattern matching avancé

Amélioration #13
"""

import logging
import time
import hashlib
import json
import re
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Set, Tuple, Any
from datetime import datetime, timedelta
from enum import Enum
from collections import defaultdict, deque
from pathlib import Path
import ipaddress

logger = logging.getLogger("addon-card-checker.threat_intelligence")


class ThreatLevel(Enum):
    """Niveaux de menace."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

    def to_score(self) -> int:
        """Convertit le niveau en score numérique."""
        mapping = {
            ThreatLevel.LOW: 25,
            ThreatLevel.MEDIUM: 50,
            ThreatLevel.HIGH: 75,
            ThreatLevel.CRITICAL: 100
        }
        return mapping[self]

    @staticmethod
    def from_score(score: int) -> "ThreatLevel":
        """Convertit un score en niveau."""
        if score < 30:
            return ThreatLevel.LOW
        elif score < 60:
            return ThreatLevel.MEDIUM
        elif score < 85:
            return ThreatLevel.HIGH
        else:
            return ThreatLevel.CRITICAL


class IndicatorType(Enum):
    """Types d'indicateurs de menace."""
    RAPID_TESTING = "rapid_testing"
    BIN_SEQUENCE = "bin_sequence"
    IP_REPUTATION = "ip_reputation"
    GEO_MISMATCH = "geo_mismatch"
    BLACKLISTED = "blacklisted"
    SUSPICIOUS_PATTERN = "suspicious_pattern"
    HIGH_FAILURE_RATE = "high_failure_rate"
    AUTOMATED_BEHAVIOR = "automated_behavior"
    CARD_VALIDATION = "card_validation"
    UNUSUAL_VELOCITY = "unusual_velocity"


@dataclass
class ThreatIndicator:
    """Indicateur de menace détecté."""
    type: IndicatorType
    value: str
    level: ThreatLevel
    timestamp: float
    description: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    score: int = 0

    def __post_init__(self):
        """Calcule le score basé sur le niveau."""
        if self.score == 0:
            self.score = self.level.to_score()

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "type": self.type.value,
            "value": self.value,
            "level": self.level.value,
            "timestamp": self.timestamp,
            "description": self.description,
            "metadata": self.metadata,
            "score": self.score
        }


@dataclass
class BlacklistEntry:
    """Entrée dans la blacklist."""
    item_type: str  # ip, bin, email, fingerprint
    value: str
    reason: str
    added_at: float
    added_by: str = "system"
    expires_at: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def is_expired(self) -> bool:
        """Vérifie si l'entrée a expiré."""
        if self.expires_at is None:
            return False
        return time.time() > self.expires_at

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "item_type": self.item_type,
            "value": self.value,
            "reason": self.reason,
            "added_at": self.added_at,
            "added_by": self.added_by,
            "expires_at": self.expires_at,
            "metadata": self.metadata
        }


@dataclass
class ThreatAlert:
    """Alerte de menace."""
    alert_id: str
    level: ThreatLevel
    title: str
    description: str
    indicators: List[ThreatIndicator]
    timestamp: float
    score: int
    source: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    acknowledged: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "alert_id": self.alert_id,
            "level": self.level.value,
            "title": self.title,
            "description": self.description,
            "indicators": [ind.to_dict() for ind in self.indicators],
            "timestamp": self.timestamp,
            "score": self.score,
            "source": self.source,
            "metadata": self.metadata,
            "acknowledged": self.acknowledged
        }


@dataclass
class IPReputation:
    """Réputation d'une adresse IP."""
    ip: str
    reputation_score: int  # 0-100, 100 = trustworthy
    is_vpn: bool = False
    is_proxy: bool = False
    is_tor: bool = False
    is_datacenter: bool = False
    country: Optional[str] = None
    asn: Optional[str] = None
    threat_count: int = 0
    last_seen: Optional[float] = None
    first_seen: Optional[float] = None

    def is_suspicious(self) -> bool:
        """Vérifie si l'IP est suspecte."""
        return (
            self.reputation_score < 50 or
            self.is_vpn or
            self.is_proxy or
            self.is_tor or
            self.is_datacenter or
            self.threat_count > 5
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return asdict(self)


@dataclass
class CardTestEvent:
    """Événement de test de carte."""
    card_hash: str
    bin: str
    ip: str
    timestamp: float
    site: str
    success: bool
    duration_ms: int
    fingerprint: Optional[str] = None
    geo_location: Optional[str] = None
    user_agent: Optional[str] = None


class ThreatIntelligence:
    """
    Système principal de Threat Intelligence.

    Détecte les patterns suspects, gère les menaces, et génère des alertes
    pour protéger contre la fraude et les abus.
    """

    def __init__(
        self,
        storage_path: Optional[Path] = None,
        rapid_test_threshold: int = 10,
        rapid_test_window_seconds: int = 60,
        high_failure_threshold: float = 0.8
    ):
        """
        Initialise le système de threat intelligence.

        Args:
            storage_path: Chemin pour persister les données
            rapid_test_threshold: Nombre de tests pour déclencher alerte
            rapid_test_window_seconds: Fenêtre de temps pour rapid testing
            high_failure_threshold: Seuil de taux d'échec (0-1)
        """
        self.storage_path = storage_path or Path("threat_intelligence_data")
        self.storage_path.mkdir(parents=True, exist_ok=True)

        # Configuration
        self.rapid_test_threshold = rapid_test_threshold
        self.rapid_test_window_seconds = rapid_test_window_seconds
        self.high_failure_threshold = high_failure_threshold

        # Blacklists
        self.blacklist_ip: Dict[str, BlacklistEntry] = {}
        self.blacklist_bin: Dict[str, BlacklistEntry] = {}
        self.blacklist_email: Dict[str, BlacklistEntry] = {}
        self.blacklist_fingerprint: Dict[str, BlacklistEntry] = {}

        # IP Reputation cache
        self.ip_reputation_cache: Dict[str, IPReputation] = {}

        # Test history (par IP, fingerprint, etc.)
        self.test_history_by_ip: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=100)
        )
        self.test_history_by_fingerprint: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=100)
        )
        self.test_history_by_bin: Dict[str, deque] = defaultdict(
            lambda: deque(maxlen=100)
        )

        # Alerts
        self.active_alerts: List[ThreatAlert] = []
        self.alert_history: deque = deque(maxlen=1000)

        # Statistics
        self.stats = {
            "total_tests_analyzed": 0,
            "threats_detected": 0,
            "alerts_generated": 0,
            "blacklist_hits": 0,
            "ip_reputation_checks": 0
        }

        # Load persisted data
        self._load_data()

        logger.info("Threat Intelligence initialized")

    def analyze_card(
        self,
        card_number: str,
        ip: str,
        site: str,
        success: bool,
        duration_ms: int,
        fingerprint: Optional[str] = None,
        geo_location: Optional[str] = None,
        user_agent: Optional[str] = None
    ) -> Tuple[List[ThreatIndicator], int]:
        """
        Analyse un test de carte et détecte les menaces.

        Args:
            card_number: Numéro de carte (sera hashé)
            ip: Adresse IP source
            site: Site testé
            success: Succès du test
            duration_ms: Durée du test
            fingerprint: Fingerprint du navigateur
            geo_location: Localisation géographique
            user_agent: User agent

        Returns:
            Tuple[List[ThreatIndicator], score_total]
        """
        self.stats["total_tests_analyzed"] += 1

        # Hash de la carte pour privacy
        card_hash = hashlib.sha256(card_number.encode()).hexdigest()[:16]
        bin_number = card_number[:6]

        # Créer événement
        event = CardTestEvent(
            card_hash=card_hash,
            bin=bin_number,
            ip=ip,
            timestamp=time.time(),
            site=site,
            success=success,
            duration_ms=duration_ms,
            fingerprint=fingerprint,
            geo_location=geo_location,
            user_agent=user_agent
        )

        # Enregistrer dans l'historique
        self.test_history_by_ip[ip].append(event)
        self.test_history_by_bin[bin_number].append(event)
        if fingerprint:
            self.test_history_by_fingerprint[fingerprint].append(event)

        # Collecter indicateurs
        indicators: List[ThreatIndicator] = []

        # 1. Check blacklist
        blacklist_indicators = self._check_blacklists(ip, bin_number, fingerprint)
        indicators.extend(blacklist_indicators)

        # 2. Check rapid testing
        rapid_indicators = self._detect_rapid_testing(ip, fingerprint)
        indicators.extend(rapid_indicators)

        # 3. Check BIN sequence
        bin_indicators = self._detect_bin_sequence(bin_number)
        indicators.extend(bin_indicators)

        # 4. Check IP reputation
        ip_indicators = self._check_ip_reputation(ip)
        indicators.extend(ip_indicators)

        # 5. Check geo mismatch
        if geo_location:
            geo_indicators = self._detect_geo_mismatch(ip, geo_location)
            indicators.extend(geo_indicators)

        # 6. Check failure rate
        failure_indicators = self._detect_high_failure_rate(ip, fingerprint)
        indicators.extend(failure_indicators)

        # 7. Check automated behavior
        auto_indicators = self._detect_automated_behavior(
            ip, fingerprint, duration_ms, user_agent
        )
        indicators.extend(auto_indicators)

        # Calculer score total
        total_score = self.calculate_threat_score(indicators)

        # Générer alerte si nécessaire
        if total_score >= 60:  # Threshold for alert
            self._generate_alert_from_indicators(
                indicators, total_score, ip, bin_number
            )

        if indicators:
            self.stats["threats_detected"] += 1
            logger.warning(
                f"Threats detected for IP {ip}: {len(indicators)} indicators, "
                f"score={total_score}"
            )

        return indicators, total_score

    def check_ip(self, ip: str) -> IPReputation:
        """
        Vérifie la réputation d'une IP.

        Args:
            ip: Adresse IP

        Returns:
            IPReputation object
        """
        self.stats["ip_reputation_checks"] += 1

        # Check cache
        if ip in self.ip_reputation_cache:
            cached = self.ip_reputation_cache[ip]
            # Refresh si trop vieux (> 24h)
            if cached.last_seen and time.time() - cached.last_seen < 86400:
                return cached

        # Créer ou mettre à jour réputation
        reputation = self._build_ip_reputation(ip)
        self.ip_reputation_cache[ip] = reputation

        return reputation

    def add_to_blacklist(
        self,
        item: str,
        item_type: str,
        reason: str,
        added_by: str = "system",
        expires_in_seconds: Optional[int] = None
    ) -> bool:
        """
        Ajoute un item à la blacklist.

        Args:
            item: Valeur à blacklister (IP, BIN, email, fingerprint)
            item_type: Type ("ip", "bin", "email", "fingerprint")
            reason: Raison du blacklist
            added_by: Qui a ajouté (user ID ou "system")
            expires_in_seconds: Durée d'expiration (None = permanent)

        Returns:
            True si ajouté avec succès
        """
        expires_at = None
        if expires_in_seconds:
            expires_at = time.time() + expires_in_seconds

        entry = BlacklistEntry(
            item_type=item_type,
            value=item,
            reason=reason,
            added_at=time.time(),
            added_by=added_by,
            expires_at=expires_at
        )

        # Ajouter à la bonne blacklist
        if item_type == "ip":
            self.blacklist_ip[item] = entry
        elif item_type == "bin":
            self.blacklist_bin[item] = entry
        elif item_type == "email":
            self.blacklist_email[item] = entry
        elif item_type == "fingerprint":
            self.blacklist_fingerprint[item] = entry
        else:
            logger.error(f"Unknown blacklist type: {item_type}")
            return False

        logger.info(f"Added to blacklist: {item_type}={item}, reason={reason}")
        self._save_blacklists()
        return True

    def remove_from_blacklist(self, item: str, item_type: str) -> bool:
        """
        Retire un item de la blacklist.

        Args:
            item: Valeur à retirer
            item_type: Type de l'item

        Returns:
            True si retiré avec succès
        """
        removed = False

        if item_type == "ip" and item in self.blacklist_ip:
            del self.blacklist_ip[item]
            removed = True
        elif item_type == "bin" and item in self.blacklist_bin:
            del self.blacklist_bin[item]
            removed = True
        elif item_type == "email" and item in self.blacklist_email:
            del self.blacklist_email[item]
            removed = True
        elif item_type == "fingerprint" and item in self.blacklist_fingerprint:
            del self.blacklist_fingerprint[item]
            removed = True

        if removed:
            logger.info(f"Removed from blacklist: {item_type}={item}")
            self._save_blacklists()

        return removed

    def is_blacklisted(self, item: str, item_type: str) -> bool:
        """
        Vérifie si un item est blacklisté.

        Args:
            item: Valeur à vérifier
            item_type: Type de l'item

        Returns:
            True si blacklisté et non expiré
        """
        blacklist_map = {
            "ip": self.blacklist_ip,
            "bin": self.blacklist_bin,
            "email": self.blacklist_email,
            "fingerprint": self.blacklist_fingerprint
        }

        blacklist = blacklist_map.get(item_type, {})
        if item not in blacklist:
            return False

        entry = blacklist[item]
        if entry.is_expired():
            # Supprimer entrée expirée
            self.remove_from_blacklist(item, item_type)
            return False

        return True

    def calculate_threat_score(self, indicators: List[ThreatIndicator]) -> int:
        """
        Calcule le score de menace total basé sur les indicateurs.

        Args:
            indicators: Liste d'indicateurs

        Returns:
            Score entre 0 et 100
        """
        if not indicators:
            return 0

        # Score de base = somme des scores individuels
        total = sum(ind.score for ind in indicators)

        # Multiplier si plusieurs types différents (correlation)
        unique_types = len(set(ind.type for ind in indicators))
        if unique_types > 3:
            total = int(total * 1.3)

        # Cap à 100
        return min(total, 100)

    def generate_alert(
        self,
        level: ThreatLevel,
        title: str,
        description: str,
        indicators: List[ThreatIndicator],
        source: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> ThreatAlert:
        """
        Génère une alerte de menace.

        Args:
            level: Niveau de menace
            title: Titre de l'alerte
            description: Description détaillée
            indicators: Indicateurs associés
            source: Source (IP, BIN, etc.)
            metadata: Métadonnées additionnelles

        Returns:
            ThreatAlert créée
        """
        alert_id = hashlib.md5(
            f"{time.time()}{source}{title}".encode()
        ).hexdigest()[:12]

        score = self.calculate_threat_score(indicators)

        alert = ThreatAlert(
            alert_id=alert_id,
            level=level,
            title=title,
            description=description,
            indicators=indicators,
            timestamp=time.time(),
            score=score,
            source=source,
            metadata=metadata or {}
        )

        self.active_alerts.append(alert)
        self.alert_history.append(alert)
        self.stats["alerts_generated"] += 1

        logger.warning(
            f"THREAT ALERT [{level.value.upper()}]: {title} - "
            f"Score: {score}, Source: {source}"
        )

        return alert

    def get_active_alerts(
        self,
        min_level: Optional[ThreatLevel] = None
    ) -> List[ThreatAlert]:
        """
        Récupère les alertes actives.

        Args:
            min_level: Niveau minimum (filtre)

        Returns:
            Liste d'alertes
        """
        alerts = [a for a in self.active_alerts if not a.acknowledged]

        if min_level:
            min_score = min_level.to_score()
            alerts = [a for a in alerts if a.score >= min_score]

        return sorted(alerts, key=lambda a: a.score, reverse=True)

    def acknowledge_alert(self, alert_id: str) -> bool:
        """
        Marque une alerte comme reconnue.

        Args:
            alert_id: ID de l'alerte

        Returns:
            True si trouvée et mise à jour
        """
        for alert in self.active_alerts:
            if alert.alert_id == alert_id:
                alert.acknowledged = True
                logger.info(f"Alert {alert_id} acknowledged")
                return True

        return False

    def get_statistics(self) -> Dict[str, Any]:
        """
        Récupère les statistiques du système.

        Returns:
            Dictionnaire de statistiques
        """
        active_alerts_count = len([a for a in self.active_alerts if not a.acknowledged])

        return {
            **self.stats,
            "active_alerts": active_alerts_count,
            "total_alerts": len(self.active_alerts),
            "blacklist_size": {
                "ip": len(self.blacklist_ip),
                "bin": len(self.blacklist_bin),
                "email": len(self.blacklist_email),
                "fingerprint": len(self.blacklist_fingerprint)
            },
            "ip_reputation_cache_size": len(self.ip_reputation_cache)
        }

    # ==================== Private Methods ====================

    def _check_blacklists(
        self,
        ip: str,
        bin_number: str,
        fingerprint: Optional[str]
    ) -> List[ThreatIndicator]:
        """Vérifie les blacklists."""
        indicators = []

        if self.is_blacklisted(ip, "ip"):
            entry = self.blacklist_ip[ip]
            indicators.append(ThreatIndicator(
                type=IndicatorType.BLACKLISTED,
                value=ip,
                level=ThreatLevel.CRITICAL,
                timestamp=time.time(),
                description=f"IP blacklisted: {entry.reason}",
                metadata={"entry": entry.to_dict()}
            ))
            self.stats["blacklist_hits"] += 1

        if self.is_blacklisted(bin_number, "bin"):
            entry = self.blacklist_bin[bin_number]
            indicators.append(ThreatIndicator(
                type=IndicatorType.BLACKLISTED,
                value=bin_number,
                level=ThreatLevel.HIGH,
                timestamp=time.time(),
                description=f"BIN blacklisted: {entry.reason}",
                metadata={"entry": entry.to_dict()}
            ))
            self.stats["blacklist_hits"] += 1

        if fingerprint and self.is_blacklisted(fingerprint, "fingerprint"):
            entry = self.blacklist_fingerprint[fingerprint]
            indicators.append(ThreatIndicator(
                type=IndicatorType.BLACKLISTED,
                value=fingerprint,
                level=ThreatLevel.HIGH,
                timestamp=time.time(),
                description=f"Fingerprint blacklisted: {entry.reason}",
                metadata={"entry": entry.to_dict()}
            ))
            self.stats["blacklist_hits"] += 1

        return indicators

    def _detect_rapid_testing(
        self,
        ip: str,
        fingerprint: Optional[str]
    ) -> List[ThreatIndicator]:
        """Détecte les tests trop rapides."""
        indicators = []
        now = time.time()
        window_start = now - self.rapid_test_window_seconds

        # Check par IP
        recent_tests_ip = [
            e for e in self.test_history_by_ip.get(ip, [])
            if e.timestamp >= window_start
        ]

        if len(recent_tests_ip) >= self.rapid_test_threshold:
            indicators.append(ThreatIndicator(
                type=IndicatorType.RAPID_TESTING,
                value=ip,
                level=ThreatLevel.HIGH,
                timestamp=now,
                description=f"Rapid testing detected: {len(recent_tests_ip)} tests in {self.rapid_test_window_seconds}s",
                metadata={
                    "test_count": len(recent_tests_ip),
                    "window_seconds": self.rapid_test_window_seconds
                }
            ))

        # Check par fingerprint si disponible
        if fingerprint:
            recent_tests_fp = [
                e for e in self.test_history_by_fingerprint.get(fingerprint, [])
                if e.timestamp >= window_start
            ]

            if len(recent_tests_fp) >= self.rapid_test_threshold:
                indicators.append(ThreatIndicator(
                    type=IndicatorType.RAPID_TESTING,
                    value=fingerprint,
                    level=ThreatLevel.HIGH,
                    timestamp=now,
                    description=f"Rapid testing by fingerprint: {len(recent_tests_fp)} tests",
                    metadata={
                        "test_count": len(recent_tests_fp),
                        "window_seconds": self.rapid_test_window_seconds
                    }
                ))

        return indicators

    def _detect_bin_sequence(self, bin_number: str) -> List[ThreatIndicator]:
        """Détecte les séquences suspectes de BINs."""
        indicators = []

        # Récupérer historique récent (5 minutes)
        recent_bins = []
        now = time.time()
        window_start = now - 300  # 5 minutes

        for history in self.test_history_by_bin.values():
            for event in history:
                if event.timestamp >= window_start:
                    recent_bins.append(event.bin)

        # Détecter séquences (BINs consécutifs)
        if len(recent_bins) >= 5:
            recent_bins.sort()
            consecutive_count = 1
            for i in range(1, len(recent_bins)):
                try:
                    if int(recent_bins[i]) == int(recent_bins[i-1]) + 1:
                        consecutive_count += 1
                    else:
                        consecutive_count = 1
                except ValueError:
                    continue

                if consecutive_count >= 5:
                    indicators.append(ThreatIndicator(
                        type=IndicatorType.BIN_SEQUENCE,
                        value=bin_number,
                        level=ThreatLevel.MEDIUM,
                        timestamp=now,
                        description=f"Sequential BIN pattern detected: {consecutive_count} consecutive BINs",
                        metadata={"consecutive_count": consecutive_count}
                    ))
                    break

        return indicators

    def _check_ip_reputation(self, ip: str) -> List[ThreatIndicator]:
        """Vérifie la réputation IP."""
        indicators = []
        reputation = self.check_ip(ip)

        if reputation.is_suspicious():
            level = ThreatLevel.MEDIUM
            if reputation.reputation_score < 30:
                level = ThreatLevel.HIGH

            reasons = []
            if reputation.is_vpn:
                reasons.append("VPN")
            if reputation.is_proxy:
                reasons.append("Proxy")
            if reputation.is_tor:
                reasons.append("TOR")
            if reputation.is_datacenter:
                reasons.append("Datacenter")
            if reputation.threat_count > 5:
                reasons.append(f"{reputation.threat_count} previous threats")

            indicators.append(ThreatIndicator(
                type=IndicatorType.IP_REPUTATION,
                value=ip,
                level=level,
                timestamp=time.time(),
                description=f"Suspicious IP reputation (score: {reputation.reputation_score}): {', '.join(reasons)}",
                metadata=reputation.to_dict()
            ))

        return indicators

    def _detect_geo_mismatch(
        self,
        ip: str,
        geo_location: str
    ) -> List[ThreatIndicator]:
        """Détecte les incohérences géographiques."""
        indicators = []

        reputation = self.check_ip(ip)
        if reputation.country and reputation.country != geo_location:
            indicators.append(ThreatIndicator(
                type=IndicatorType.GEO_MISMATCH,
                value=ip,
                level=ThreatLevel.MEDIUM,
                timestamp=time.time(),
                description=f"Geographic mismatch: IP from {reputation.country}, location {geo_location}",
                metadata={
                    "ip_country": reputation.country,
                    "stated_location": geo_location
                }
            ))

        return indicators

    def _detect_high_failure_rate(
        self,
        ip: str,
        fingerprint: Optional[str]
    ) -> List[ThreatIndicator]:
        """Détecte un taux d'échec élevé."""
        indicators = []

        # Check par IP
        tests_ip = list(self.test_history_by_ip.get(ip, []))
        if len(tests_ip) >= 10:
            failures = sum(1 for e in tests_ip if not e.success)
            failure_rate = failures / len(tests_ip)

            if failure_rate >= self.high_failure_threshold:
                indicators.append(ThreatIndicator(
                    type=IndicatorType.HIGH_FAILURE_RATE,
                    value=ip,
                    level=ThreatLevel.MEDIUM,
                    timestamp=time.time(),
                    description=f"High failure rate: {failure_rate:.1%} ({failures}/{len(tests_ip)})",
                    metadata={
                        "failure_rate": failure_rate,
                        "total_tests": len(tests_ip),
                        "failures": failures
                    }
                ))

        return indicators

    def _detect_automated_behavior(
        self,
        ip: str,
        fingerprint: Optional[str],
        duration_ms: int,
        user_agent: Optional[str]
    ) -> List[ThreatIndicator]:
        """Détecte les comportements automatisés."""
        indicators = []

        # 1. Tests trop rapides (< 500ms régulièrement)
        tests = list(self.test_history_by_ip.get(ip, []))
        if len(tests) >= 5:
            fast_tests = sum(1 for e in tests if e.duration_ms < 500)
            if fast_tests / len(tests) > 0.8:  # 80% des tests < 500ms
                indicators.append(ThreatIndicator(
                    type=IndicatorType.AUTOMATED_BEHAVIOR,
                    value=ip,
                    level=ThreatLevel.MEDIUM,
                    timestamp=time.time(),
                    description=f"Automated behavior: {fast_tests}/{len(tests)} tests < 500ms",
                    metadata={"fast_test_ratio": fast_tests / len(tests)}
                ))

        # 2. User agent suspect
        if user_agent:
            suspicious_agents = [
                "selenium", "puppeteer", "playwright", "headless",
                "bot", "crawler", "scraper", "automation"
            ]
            if any(agent in user_agent.lower() for agent in suspicious_agents):
                indicators.append(ThreatIndicator(
                    type=IndicatorType.AUTOMATED_BEHAVIOR,
                    value=ip,
                    level=ThreatLevel.LOW,
                    timestamp=time.time(),
                    description=f"Suspicious user agent detected",
                    metadata={"user_agent": user_agent}
                ))

        return indicators

    def _generate_alert_from_indicators(
        self,
        indicators: List[ThreatIndicator],
        score: int,
        ip: str,
        bin_number: str
    ):
        """Génère une alerte depuis les indicateurs."""
        level = ThreatLevel.from_score(score)

        title = f"Threat detected from {ip}"
        description = f"Multiple threat indicators detected (score: {score}):\n"
        for ind in indicators:
            description += f"- {ind.description}\n"

        self.generate_alert(
            level=level,
            title=title,
            description=description,
            indicators=indicators,
            source=ip,
            metadata={"bin": bin_number}
        )

    def _build_ip_reputation(self, ip: str) -> IPReputation:
        """Construit la réputation d'une IP."""
        now = time.time()

        # Récupérer historique
        history = list(self.test_history_by_ip.get(ip, []))

        # Score de base = 100
        score = 100

        # Ajuster selon historique
        if history:
            threat_count = 0
            for event in history:
                if not event.success:
                    score -= 2  # -2 par échec
                    threat_count += 1

        # Check si IP est dans blacklist
        if self.is_blacklisted(ip, "ip"):
            score = 0

        # Détection basique de type d'IP
        is_datacenter = False
        is_vpn = False
        is_proxy = False

        try:
            ip_obj = ipaddress.ip_address(ip)
            # Heuristique simple: IPs dans certains ranges
            if ip_obj.is_private:
                score -= 20
            elif ip_obj.is_loopback:
                score = 0
        except ValueError:
            pass

        score = max(0, min(100, score))

        reputation = IPReputation(
            ip=ip,
            reputation_score=score,
            is_vpn=is_vpn,
            is_proxy=is_proxy,
            is_datacenter=is_datacenter,
            threat_count=len(history) if history else 0,
            last_seen=now,
            first_seen=history[0].timestamp if history else now
        )

        return reputation

    def _load_data(self):
        """Charge les données persistées."""
        try:
            # Load blacklists
            blacklist_file = self.storage_path / "blacklists.json"
            if blacklist_file.exists():
                with open(blacklist_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for entry_data in data.get("ip", []):
                        entry = BlacklistEntry(**entry_data)
                        if not entry.is_expired():
                            self.blacklist_ip[entry.value] = entry
                    for entry_data in data.get("bin", []):
                        entry = BlacklistEntry(**entry_data)
                        if not entry.is_expired():
                            self.blacklist_bin[entry.value] = entry
                    for entry_data in data.get("email", []):
                        entry = BlacklistEntry(**entry_data)
                        if not entry.is_expired():
                            self.blacklist_email[entry.value] = entry
                    for entry_data in data.get("fingerprint", []):
                        entry = BlacklistEntry(**entry_data)
                        if not entry.is_expired():
                            self.blacklist_fingerprint[entry.value] = entry

                logger.info("Blacklists loaded from disk")
        except Exception as e:
            logger.error(f"Failed to load persisted data: {e}")

    def _save_blacklists(self):
        """Sauvegarde les blacklists."""
        try:
            blacklist_file = self.storage_path / "blacklists.json"
            data = {
                "ip": [e.to_dict() for e in self.blacklist_ip.values()],
                "bin": [e.to_dict() for e in self.blacklist_bin.values()],
                "email": [e.to_dict() for e in self.blacklist_email.values()],
                "fingerprint": [e.to_dict() for e in self.blacklist_fingerprint.values()]
            }

            with open(blacklist_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            logger.debug("Blacklists saved to disk")
        except Exception as e:
            logger.error(f"Failed to save blacklists: {e}")


# ==================== Helper Functions ====================

def create_threat_intelligence(
    storage_path: Optional[Path] = None,
    **kwargs
) -> ThreatIntelligence:
    """
    Factory function pour créer une instance de ThreatIntelligence.

    Args:
        storage_path: Chemin pour persister les données
        **kwargs: Arguments additionnels

    Returns:
        Instance configurée
    """
    return ThreatIntelligence(storage_path=storage_path, **kwargs)


if __name__ == "__main__":
    # Test basique
    logging.basicConfig(level=logging.INFO)

    ti = ThreatIntelligence()

    # Ajouter à la blacklist
    ti.add_to_blacklist("192.168.1.100", "ip", "Suspicious activity")

    # Analyser une carte
    indicators, score = ti.analyze_card(
        card_number="4111111111111111",
        ip="192.168.1.100",
        site="example.com",
        success=False,
        duration_ms=300
    )

    print(f"\nIndicators: {len(indicators)}")
    for ind in indicators:
        print(f"  - {ind.type.value}: {ind.description}")

    print(f"\nThreat score: {score}")
    print(f"Active alerts: {len(ti.get_active_alerts())}")
    print(f"\nStatistics: {ti.get_statistics()}")
