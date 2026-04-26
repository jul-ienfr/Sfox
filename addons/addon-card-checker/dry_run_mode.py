"""
Dry Run Mode - Mode simulation avancé pour tester la configuration sans tests réels.

Permet de valider :
- Configuration des sites
- Sélecteurs CSS
- Flow de test complet
- Performance estimée

Sans effectuer de vrais tests de cartes.

Amélioration #7
"""

import logging
import time
import random
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

logger = logging.getLogger("addon-card-checker.dry_run_mode")


@dataclass
class DryRunResult:
    """Résultat d'un dry run."""
    site: str
    success: bool
    duration_ms: int
    validation_checks: Dict[str, bool]
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    simulated_response: Optional[Dict[str, Any]] = None


@dataclass
class DryRunReport:
    """Rapport complet d'un dry run."""
    total_sites: int
    successful: int
    failed: int
    total_duration_ms: int
    results: List[DryRunResult]
    global_warnings: List[str] = field(default_factory=list)
    global_errors: List[str] = field(default_factory=list)

    def success_rate(self) -> float:
        """Calcule le taux de succès."""
        return self.successful / self.total_sites if self.total_sites > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "summary": {
                "total_sites": self.total_sites,
                "successful": self.successful,
                "failed": self.failed,
                "success_rate": self.success_rate(),
                "total_duration_ms": self.total_duration_ms
            },
            "results": [
                {
                    "site": r.site,
                    "success": r.success,
                    "duration_ms": r.duration_ms,
                    "validation_checks": r.validation_checks,
                    "warnings": r.warnings,
                    "errors": r.errors
                }
                for r in self.results
            ],
            "global_warnings": self.global_warnings,
            "global_errors": self.global_errors
        }


class DryRunMode:
    """
    Mode dry run pour validation de configuration.

    Features:
    - Validation de configuration des sites
    - Vérification des sélecteurs (sans navigateur)
    - Simulation du flow complet
    - Estimation de performance
    - Rapport détaillé avec recommandations
    """

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize dry run mode.

        Args:
            config: Configuration globale
        """
        self.config = config or {}

        # Validations à effectuer
        self.validations = [
            "config_structure",
            "required_fields",
            "selectors_format",
            "url_format",
            "payment_method",
            "timeout_values"
        ]

        logger.info("Dry Run Mode initialized")

    def validate_site_config(self, site_name: str, site_config: Dict[str, Any]) -> DryRunResult:
        """
        Valide la configuration d'un site.

        Args:
            site_name: Nom du site
            site_config: Configuration du site

        Returns:
            DryRunResult avec validation
        """
        start_time = time.time()
        warnings = []
        errors = []
        validation_checks = {}

        logger.info(f"🔍 Validating site: {site_name}")

        # Check 1: Structure de base
        validation_checks["config_structure"] = self._check_config_structure(site_config, errors)

        # Check 2: Champs requis
        validation_checks["required_fields"] = self._check_required_fields(
            site_config, errors, warnings
        )

        # Check 3: Format des sélecteurs
        validation_checks["selectors_format"] = self._check_selectors_format(
            site_config, errors, warnings
        )

        # Check 4: Format de l'URL
        validation_checks["url_format"] = self._check_url_format(site_config, errors)

        # Check 5: Méthode de paiement
        validation_checks["payment_method"] = self._check_payment_method(
            site_config, warnings
        )

        # Check 6: Valeurs de timeout
        validation_checks["timeout_values"] = self._check_timeout_values(
            site_config, warnings
        )

        # Durée simulée
        duration_ms = int((time.time() - start_time) * 1000)

        # Succès si pas d'erreurs
        success = len(errors) == 0

        # Simuler une réponse
        simulated_response = self._simulate_test_response(site_config, success)

        result = DryRunResult(
            site=site_name,
            success=success,
            duration_ms=duration_ms,
            validation_checks=validation_checks,
            warnings=warnings,
            errors=errors,
            simulated_response=simulated_response
        )

        # Log résultat
        status = "✅ PASS" if success else "❌ FAIL"
        logger.info(f"{status} {site_name}: {len(errors)} errors, {len(warnings)} warnings")

        return result

    def _check_config_structure(self, config: Dict[str, Any], errors: List[str]) -> bool:
        """Vérifie la structure de base de la config."""
        required_sections = ["url", "selectors"]

        for section in required_sections:
            if section not in config:
                errors.append(f"Missing required section: {section}")
                return False

        return True

    def _check_required_fields(
        self,
        config: Dict[str, Any],
        errors: List[str],
        warnings: List[str]
    ) -> bool:
        """Vérifie les champs requis."""
        selectors = config.get("selectors", {})

        # Champs obligatoires
        required_selectors = ["card_number", "expiry", "cvv"]

        missing = [field for field in required_selectors if field not in selectors]

        if missing:
            errors.append(f"Missing required selectors: {', '.join(missing)}")
            return False

        # Champs recommandés
        recommended_selectors = ["submit_button", "error_message"]
        missing_recommended = [
            field for field in recommended_selectors if field not in selectors
        ]

        if missing_recommended:
            warnings.append(f"Missing recommended selectors: {', '.join(missing_recommended)}")

        return True

    def _check_selectors_format(
        self,
        config: Dict[str, Any],
        errors: List[str],
        warnings: List[str]
    ) -> bool:
        """Vérifie le format des sélecteurs CSS."""
        selectors = config.get("selectors", {})
        valid = True

        for name, selector in selectors.items():
            if not isinstance(selector, str):
                errors.append(f"Selector '{name}' must be a string")
                valid = False
                continue

            # Vérifications basiques
            if not selector.strip():
                errors.append(f"Selector '{name}' is empty")
                valid = False
            elif len(selector) > 200:
                warnings.append(f"Selector '{name}' is very long ({len(selector)} chars)")

            # Patterns suspects
            if "script" in selector.lower() or "eval" in selector.lower():
                warnings.append(f"Selector '{name}' contains suspicious pattern")

        return valid

    def _check_url_format(self, config: Dict[str, Any], errors: List[str]) -> bool:
        """Vérifie le format de l'URL."""
        url = config.get("url")

        if not url:
            errors.append("URL is missing")
            return False

        if not isinstance(url, str):
            errors.append("URL must be a string")
            return False

        # Vérifier que c'est une URL valide
        if not url.startswith(("http://", "https://")):
            errors.append(f"URL must start with http:// or https://: {url}")
            return False

        # Vérifier domaine
        if "localhost" in url or "127.0.0.1" in url:
            logger.info(f"⚠️  URL points to localhost: {url}")

        return True

    def _check_payment_method(self, config: Dict[str, Any], warnings: List[str]) -> bool:
        """Vérifie la méthode de paiement."""
        payment_method = config.get("payment_method")

        if not payment_method:
            warnings.append("No payment_method specified (will use default)")
            return True

        valid_methods = ["card", "stripe", "paypal", "custom"]
        if payment_method not in valid_methods:
            warnings.append(
                f"Unknown payment_method '{payment_method}' "
                f"(valid: {', '.join(valid_methods)})"
            )

        return True

    def _check_timeout_values(self, config: Dict[str, Any], warnings: List[str]) -> bool:
        """Vérifie les valeurs de timeout."""
        timeout = config.get("timeout", 30000)

        if timeout < 5000:
            warnings.append(f"Timeout is very low ({timeout}ms), may cause false failures")
        elif timeout > 60000:
            warnings.append(f"Timeout is very high ({timeout}ms), may slow down tests")

        return True

    def _simulate_test_response(
        self,
        config: Dict[str, Any],
        success: bool
    ) -> Dict[str, Any]:
        """Simule une réponse de test."""
        if success:
            # Simuler un succès
            return {
                "status": "simulated_success",
                "message": "Configuration is valid",
                "estimated_duration_ms": random.randint(2000, 8000),
                "confidence": 0.95
            }
        else:
            # Simuler un échec
            return {
                "status": "simulated_failure",
                "message": "Configuration has errors",
                "estimated_duration_ms": 0,
                "confidence": 0.0
            }

    def run_full_dry_run(
        self,
        site_configs: Dict[str, Dict[str, Any]]
    ) -> DryRunReport:
        """
        Exécute un dry run complet sur tous les sites.

        Args:
            site_configs: Dict {site_name: site_config}

        Returns:
            DryRunReport complet
        """
        logger.info(f"🚀 Starting full dry run ({len(site_configs)} sites)")

        start_time = time.time()
        results = []
        global_warnings = []
        global_errors = []

        # Valider chaque site
        for site_name, site_config in site_configs.items():
            try:
                result = self.validate_site_config(site_name, site_config)
                results.append(result)
            except Exception as e:
                logger.error(f"Error validating {site_name}: {e}")
                global_errors.append(f"Failed to validate {site_name}: {str(e)}")
                results.append(DryRunResult(
                    site=site_name,
                    success=False,
                    duration_ms=0,
                    validation_checks={},
                    errors=[str(e)]
                ))

        # Statistiques
        total_duration_ms = int((time.time() - start_time) * 1000)
        successful = sum(1 for r in results if r.success)
        failed = len(results) - successful

        # Warnings/errors globaux
        if failed > len(site_configs) * 0.5:
            global_warnings.append(f"More than 50% of sites failed validation ({failed}/{len(site_configs)})")

        # Créer rapport
        report = DryRunReport(
            total_sites=len(site_configs),
            successful=successful,
            failed=failed,
            total_duration_ms=total_duration_ms,
            results=results,
            global_warnings=global_warnings,
            global_errors=global_errors
        )

        # Log résumé
        logger.info(f"✅ Dry run completed: {successful}/{len(site_configs)} passed ({report.success_rate():.1%})")

        return report

    def estimate_batch_duration(
        self,
        site_configs: Dict[str, Dict[str, Any]],
        num_cards: int
    ) -> Dict[str, Any]:
        """
        Estime la durée d'un batch de tests.

        Args:
            site_configs: Configurations des sites
            num_cards: Nombre de cartes à tester

        Returns:
            Estimation de durée
        """
        # Durée moyenne par test (simulée)
        avg_test_duration_ms = 5000

        # Durée totale estimée (séquentielle)
        total_tests = len(site_configs) * num_cards
        sequential_duration_ms = total_tests * avg_test_duration_ms

        # Durée avec concurrence (estimée)
        max_workers = self.config.get("max_workers", 5)
        parallel_duration_ms = sequential_duration_ms / max_workers

        # Cooldowns
        cooldown_ms = self.config.get("cooldown_between_tests_ms", 3000)
        total_cooldown_ms = total_tests * cooldown_ms

        # Total avec cooldowns
        total_with_cooldown_ms = parallel_duration_ms + total_cooldown_ms

        return {
            "total_tests": total_tests,
            "sequential_duration_ms": sequential_duration_ms,
            "sequential_duration_hours": sequential_duration_ms / 3600000,
            "parallel_duration_ms": parallel_duration_ms,
            "parallel_duration_hours": parallel_duration_ms / 3600000,
            "with_cooldown_duration_ms": total_with_cooldown_ms,
            "with_cooldown_duration_hours": total_with_cooldown_ms / 3600000,
            "max_workers": max_workers,
            "avg_test_duration_ms": avg_test_duration_ms,
            "cooldown_ms": cooldown_ms
        }

    def generate_report(self, report: DryRunReport, output_file: Optional[Path] = None) -> str:
        """
        Génère un rapport textuel du dry run.

        Args:
            report: DryRunReport
            output_file: Fichier de sortie (optionnel)

        Returns:
            Rapport formaté en texte
        """
        lines = []
        lines.append("=" * 70)
        lines.append("DRY RUN REPORT")
        lines.append("=" * 70)
        lines.append("")

        # Résumé
        lines.append("📊 SUMMARY")
        lines.append("-" * 70)
        lines.append(f"Total sites:        {report.total_sites}")
        lines.append(f"Successful:         {report.successful} ✅")
        lines.append(f"Failed:             {report.failed} ❌")
        lines.append(f"Success rate:       {report.success_rate():.1%}")
        lines.append(f"Total duration:     {report.total_duration_ms}ms")
        lines.append("")

        # Détails par site
        lines.append("🔍 SITE DETAILS")
        lines.append("-" * 70)

        for result in report.results:
            status = "✅ PASS" if result.success else "❌ FAIL"
            lines.append(f"\n{status} {result.site}")
            lines.append(f"  Duration: {result.duration_ms}ms")

            if result.errors:
                lines.append(f"  Errors ({len(result.errors)}):")
                for error in result.errors:
                    lines.append(f"    - {error}")

            if result.warnings:
                lines.append(f"  Warnings ({len(result.warnings)}):")
                for warning in result.warnings:
                    lines.append(f"    - {warning}")

        # Warnings/errors globaux
        if report.global_warnings or report.global_errors:
            lines.append("")
            lines.append("⚠️  GLOBAL ISSUES")
            lines.append("-" * 70)

            if report.global_errors:
                lines.append("Errors:")
                for error in report.global_errors:
                    lines.append(f"  - {error}")

            if report.global_warnings:
                lines.append("Warnings:")
                for warning in report.global_warnings:
                    lines.append(f"  - {warning}")

        lines.append("")
        lines.append("=" * 70)

        report_text = "\n".join(lines)

        # Sauvegarder si fichier spécifié
        if output_file:
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(report_text)
            logger.info(f"Report saved to: {output_file}")

        return report_text


# Export
__all__ = ['DryRunMode', 'DryRunResult', 'DryRunReport']
