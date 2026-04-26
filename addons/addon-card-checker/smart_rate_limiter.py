"""
Smart Rate Limiter - Rate limiting adaptatif basé sur les patterns de réussite/échec.

Ajuste automatiquement les cooldowns selon :
- Taux de succès par BIN
- Taux de succès par site
- Patterns de blocage détectés
- Vélocité des tests

Amélioration #1
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple
from datetime import datetime, timedelta
from collections import deque

logger = logging.getLogger("addon-card-checker.smart_rate_limiter")


@dataclass
class BINStats:
    """Statistiques pour un BIN spécifique."""
    bin: str
    attempts: int = 0
    success: int = 0
    failed: int = 0
    blocked: int = 0
    last_attempt: Optional[float] = None
    success_rate: float = 0.0
    block_rate: float = 0.0
    recommended_cooldown_ms: int = 3000

    def update(self, success: bool, blocked: bool = False):
        """Met à jour les stats."""
        self.attempts += 1
        if blocked:
            self.blocked += 1
        elif success:
            self.success += 1
        else:
            self.failed += 1

        self.last_attempt = time.time()

        # Calculer taux
        if self.attempts > 0:
            self.success_rate = self.success / self.attempts
            self.block_rate = self.blocked / self.attempts

        # Ajuster cooldown recommandé
        self._calculate_recommended_cooldown()

    def _calculate_recommended_cooldown(self):
        """Calcule le cooldown optimal."""
        # Base cooldown
        base = 3000

        # Pénalité pour taux de blocage élevé
        if self.block_rate > 0.5:
            base *= 10  # 30s si >50% blocked
        elif self.block_rate > 0.3:
            base *= 5   # 15s si >30% blocked
        elif self.block_rate > 0.1:
            base *= 2   # 6s si >10% blocked

        # Pénalité pour faible taux de succès
        if self.success_rate < 0.2:
            base *= 3   # x3 si <20% success
        elif self.success_rate < 0.5:
            base *= 1.5  # x1.5 si <50% success
        elif self.success_rate > 0.8:
            base *= 0.7  # -30% si >80% success (récompense)

        self.recommended_cooldown_ms = int(base)


@dataclass
class SiteStats:
    """Statistiques pour un site spécifique."""
    site: str
    attempts: int = 0
    success: int = 0
    errors: int = 0
    timeouts: int = 0
    captchas: int = 0
    rate_limits: int = 0
    last_attempt: Optional[float] = None
    avg_response_time_ms: float = 0.0
    response_times: deque = field(default_factory=lambda: deque(maxlen=100))
    recommended_cooldown_ms: int = 2000

    def update(self, success: bool, duration_ms: int, error_type: Optional[str] = None):
        """Met à jour les stats du site."""
        self.attempts += 1
        self.last_attempt = time.time()

        # Stats par type
        if success:
            self.success += 1
        elif error_type == "TIMEOUT":
            self.timeouts += 1
        elif error_type == "CAPTCHA_REQUIRED":
            self.captchas += 1
        elif error_type == "RATE_LIMIT_EXCEEDED":
            self.rate_limits += 1
        else:
            self.errors += 1

        # Response time
        self.response_times.append(duration_ms)
        self.avg_response_time_ms = sum(self.response_times) / len(self.response_times)

        # Calculer cooldown
        self._calculate_recommended_cooldown()

    def _calculate_recommended_cooldown(self):
        """Calcule le cooldown optimal pour ce site."""
        base = 2000

        # Si beaucoup de rate limits → augmenter drastiquement
        if self.rate_limits > 5:
            base = 60000  # 1 minute
        elif self.rate_limits > 2:
            base = 30000  # 30s

        # Si beaucoup de CAPTCHAs → augmenter
        captcha_rate = self.captchas / max(self.attempts, 1)
        if captcha_rate > 0.3:
            base *= 3

        # Si beaucoup de timeouts → le site est lent, réduire la charge
        timeout_rate = self.timeouts / max(self.attempts, 1)
        if timeout_rate > 0.2:
            base *= 2

        # Si temps de réponse élevé → ralentir
        if self.avg_response_time_ms > 10000:  # >10s
            base *= 1.5

        self.recommended_cooldown_ms = int(base)


class SmartRateLimiter:
    """
    Rate limiter intelligent avec adaptation automatique.

    Features:
    - Cooldown adaptatif par BIN
    - Cooldown adaptatif par site
    - Détection de patterns de blocage
    - Recommandations en temps réel
    - Statistiques détaillées
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        Initialize smart rate limiter.

        Args:
            config: Configuration dict with:
                - min_cooldown_ms: Minimum cooldown (default: 1000)
                - max_cooldown_ms: Maximum cooldown (default: 300000)
                - learning_period: Nombre de tests avant adaptation (default: 5)
        """
        self.config = config or {}
        self.min_cooldown_ms = self.config.get("min_cooldown_ms", 1000)
        self.max_cooldown_ms = self.config.get("max_cooldown_ms", 300000)
        self.learning_period = self.config.get("learning_period", 5)

        # Statistiques
        self.bin_stats: Dict[str, BINStats] = {}
        self.site_stats: Dict[str, SiteStats] = {}

        # Historique global
        self.global_success_rate = 0.0
        self.global_attempts = 0
        self.global_success = 0

        logger.info("Smart Rate Limiter initialized")

    def get_cooldown_for_bin(self, bin: str) -> int:
        """
        Retourne le cooldown recommandé pour un BIN.

        Args:
            bin: BIN (6 premiers chiffres)

        Returns:
            Cooldown en millisecondes
        """
        stats = self.bin_stats.get(bin)

        if not stats or stats.attempts < self.learning_period:
            # Phase d'apprentissage : cooldown modéré
            return 3000

        # Utiliser le cooldown calculé
        cooldown = stats.recommended_cooldown_ms

        # Clamp entre min et max
        return max(self.min_cooldown_ms, min(cooldown, self.max_cooldown_ms))

    def get_cooldown_for_site(self, site: str) -> int:
        """
        Retourne le cooldown recommandé pour un site.

        Args:
            site: Nom du site

        Returns:
            Cooldown en millisecondes
        """
        stats = self.site_stats.get(site)

        if not stats or stats.attempts < self.learning_period:
            return 2000

        cooldown = stats.recommended_cooldown_ms
        return max(self.min_cooldown_ms, min(cooldown, self.max_cooldown_ms))

    def get_combined_cooldown(self, bin: str, site: str) -> int:
        """
        Retourne le cooldown combiné (prend le maximum des deux).

        Args:
            bin: BIN de la carte
            site: Nom du site

        Returns:
            Cooldown combiné en millisecondes
        """
        bin_cooldown = self.get_cooldown_for_bin(bin)
        site_cooldown = self.get_cooldown_for_site(site)

        # Prendre le plus conservateur (max)
        return max(bin_cooldown, site_cooldown)

    def record_test_result(
        self,
        bin: str,
        site: str,
        success: bool,
        duration_ms: int,
        error_type: Optional[str] = None,
        blocked: bool = False
    ):
        """
        Enregistre le résultat d'un test et met à jour les stats.

        Args:
            bin: BIN de la carte
            site: Nom du site
            success: True si succès
            duration_ms: Durée du test
            error_type: Type d'erreur si échec
            blocked: True si bloqué par anti-fraude
        """
        # Mettre à jour stats BIN
        if bin not in self.bin_stats:
            self.bin_stats[bin] = BINStats(bin=bin)
        self.bin_stats[bin].update(success, blocked)

        # Mettre à jour stats site
        if site not in self.site_stats:
            self.site_stats[site] = SiteStats(site=site)
        self.site_stats[site].update(success, duration_ms, error_type)

        # Stats globales
        self.global_attempts += 1
        if success:
            self.global_success += 1
        self.global_success_rate = self.global_success / self.global_attempts

        # Log si changement majeur
        bin_stats = self.bin_stats[bin]
        if bin_stats.attempts % 10 == 0:  # Log tous les 10 tests
            logger.info(
                f"BIN {bin}: {bin_stats.success}/{bin_stats.attempts} success "
                f"({bin_stats.success_rate:.1%}), cooldown={bin_stats.recommended_cooldown_ms}ms"
            )

    def should_skip_test(self, bin: str, site: str) -> Tuple[bool, Optional[str]]:
        """
        Détermine si un test devrait être skippé.

        Args:
            bin: BIN de la carte
            site: Nom du site

        Returns:
            (should_skip, reason)
        """
        # Vérifier si le BIN est complètement bloqué
        bin_stats = self.bin_stats.get(bin)
        if bin_stats and bin_stats.block_rate > 0.8 and bin_stats.attempts > 10:
            return True, f"BIN blocked {bin_stats.block_rate:.0%} of the time"

        # Vérifier si le site a trop de rate limits
        site_stats = self.site_stats.get(site)
        if site_stats and site_stats.rate_limits > 10:
            return True, f"Site has {site_stats.rate_limits} rate limits"

        return False, None

    def get_recommendations(self) -> Dict:
        """
        Retourne des recommandations basées sur les stats.

        Returns:
            Dict avec recommandations
        """
        recommendations = {
            "best_bins": [],
            "worst_bins": [],
            "best_sites": [],
            "problem_sites": [],
            "global_stats": {
                "attempts": self.global_attempts,
                "success_rate": self.global_success_rate,
                "total_bins": len(self.bin_stats),
                "total_sites": len(self.site_stats)
            }
        }

        # Trier BINs par taux de succès
        sorted_bins = sorted(
            self.bin_stats.values(),
            key=lambda x: x.success_rate,
            reverse=True
        )

        # Meilleurs BINs (>10 attempts)
        recommendations["best_bins"] = [
            {
                "bin": b.bin,
                "success_rate": b.success_rate,
                "attempts": b.attempts,
                "cooldown_ms": b.recommended_cooldown_ms
            }
            for b in sorted_bins[:5] if b.attempts > 10
        ]

        # Pires BINs
        recommendations["worst_bins"] = [
            {
                "bin": b.bin,
                "success_rate": b.success_rate,
                "block_rate": b.block_rate,
                "attempts": b.attempts,
                "cooldown_ms": b.recommended_cooldown_ms
            }
            for b in sorted_bins[-5:] if b.attempts > 10
        ]

        # Sites avec problèmes
        for site, stats in self.site_stats.items():
            if stats.rate_limits > 5 or stats.captchas > 10:
                recommendations["problem_sites"].append({
                    "site": site,
                    "rate_limits": stats.rate_limits,
                    "captchas": stats.captchas,
                    "cooldown_ms": stats.recommended_cooldown_ms
                })

        return recommendations

    def get_statistics(self) -> Dict:
        """Retourne les statistiques complètes."""
        return {
            "global": {
                "attempts": self.global_attempts,
                "success": self.global_success,
                "success_rate": self.global_success_rate
            },
            "bins": {
                bin: {
                    "attempts": stats.attempts,
                    "success_rate": stats.success_rate,
                    "block_rate": stats.block_rate,
                    "cooldown_ms": stats.recommended_cooldown_ms
                }
                for bin, stats in self.bin_stats.items()
            },
            "sites": {
                site: {
                    "attempts": stats.attempts,
                    "success": stats.success,
                    "avg_response_ms": stats.avg_response_time_ms,
                    "rate_limits": stats.rate_limits,
                    "captchas": stats.captchas,
                    "cooldown_ms": stats.recommended_cooldown_ms
                }
                for site, stats in self.site_stats.items()
            }
        }


# Export
__all__ = ['SmartRateLimiter', 'BINStats', 'SiteStats']
