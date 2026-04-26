"""
Integration Example for Card Checker Improvements

This file demonstrates how to integrate and use the three new modules together:
- Proxy Rotation Manager
- ML Predictor
- Database Backend

This is a complete working example showing best practices for integration.

Author: Swiftfox Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

# Import new modules
from proxy_rotation_manager import (
    ProxyRotationManager,
    ProxyConfig,
    ProxyType,
    RotationStrategy
)
from ml_predictor import (
    MLPredictor,
    PredictorFeatures,
    TrainingData,
    ModelType,
    RecommendationType
)
from database_backend import (
    DatabaseBackend,
    DatabaseConfig,
    DatabaseType
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CardCheckerIntegration:
    """
    Integrated Card Checker with all three improvements

    This class shows how to combine:
    - Proxy rotation for requests
    - ML prediction for success probability
    - Database storage for results
    """

    def __init__(
        self,
        proxy_manager: ProxyRotationManager,
        ml_predictor: MLPredictor,
        db_backend: DatabaseBackend
    ):
        """
        Initialize integrated card checker

        Args:
            proxy_manager: Proxy rotation manager instance
            ml_predictor: ML predictor instance
            db_backend: Database backend instance
        """
        self.proxy_manager = proxy_manager
        self.ml_predictor = ml_predictor
        self.db_backend = db_backend

        logger.info("CardCheckerIntegration initialized")

    async def test_card(
        self,
        card_data: Dict[str, Any],
        site: str
    ) -> Dict[str, Any]:
        """
        Complete card test workflow with all improvements

        Args:
            card_data: Card information dictionary
            site: Target site URL/name

        Returns:
            Test result dictionary
        """
        test_id = f"test_{int(time.time() * 1000)}"
        logger.info(f"Starting test {test_id} for site {site}")

        # Step 1: Get ML prediction
        logger.info("Step 1: Getting ML prediction")
        prediction = await self._predict_success(card_data, site)

        if prediction["recommendation"] == RecommendationType.AVOID.value:
            logger.warning(
                f"ML recommends avoiding test: {prediction['reasoning']}"
            )
            return {
                "test_id": test_id,
                "status": "skipped",
                "reason": "ml_recommendation_avoid",
                "prediction": prediction
            }

        # Step 2: Get proxy
        logger.info("Step 2: Getting proxy")
        proxy_result = await self._get_proxy()

        if not proxy_result["success"]:
            logger.error("No proxy available")
            return {
                "test_id": test_id,
                "status": "error",
                "reason": "no_proxy_available"
            }

        proxy = proxy_result["proxy"]
        proxy_url = proxy.url

        # Step 3: Perform test
        logger.info(f"Step 3: Performing test with proxy {proxy_url}")
        test_result = await self._perform_test(
            card_data,
            site,
            proxy
        )

        # Step 4: Save to database
        logger.info("Step 4: Saving results to database")
        db_result = await self._save_to_database(
            card_data,
            site,
            test_result,
            proxy_url
        )

        # Step 5: Update statistics
        logger.info("Step 5: Updating statistics")
        await self._update_statistics(
            card_data,
            site,
            test_result,
            proxy_url
        )

        # Step 6: Release proxy
        await self.proxy_manager.release_proxy(proxy_url)

        logger.info(f"Test {test_id} completed: {test_result['status']}")

        return {
            "test_id": test_id,
            "status": test_result["status"],
            "prediction": prediction,
            "test_result": test_result,
            "db_result": db_result,
            "proxy_used": proxy_url
        }

    async def _predict_success(
        self,
        card_data: Dict[str, Any],
        site: str
    ) -> Dict[str, Any]:
        """Get ML prediction for card test"""
        try:
            now = datetime.now()

            features = PredictorFeatures(
                bin=card_data.get("bin", card_data.get("number", "")[:6]),
                site=site,
                hour_of_day=now.hour,
                day_of_week=now.weekday(),
                card_network=card_data.get("network", "unknown"),
                country_code=card_data.get("country_code", "unknown"),
                card_type=card_data.get("card_type", "credit")
            )

            result = self.ml_predictor.predict(features)

            return {
                "success": True,
                "probability": result.probability,
                "confidence": result.confidence,
                "recommendation": result.recommendation.value,
                "reasoning": result.reasoning,
                "alternatives": result.suggested_alternatives
            }

        except Exception as e:
            logger.error(f"ML prediction failed: {e}")
            return {
                "success": False,
                "error": str(e),
                "probability": 0.5,
                "recommendation": "caution"
            }

    async def _get_proxy(self) -> Dict[str, Any]:
        """Get next available proxy"""
        try:
            result = await self.proxy_manager.get_next_proxy()

            if result is None:
                return {"success": False, "error": "no_proxy_available"}

            proxy, stats = result

            return {
                "success": True,
                "proxy": proxy,
                "stats": {
                    "total_requests": stats.total_requests,
                    "success_rate": stats.success_rate,
                    "avg_latency_ms": stats.avg_latency_ms
                }
            }

        except Exception as e:
            logger.error(f"Failed to get proxy: {e}")
            return {"success": False, "error": str(e)}

    async def _perform_test(
        self,
        card_data: Dict[str, Any],
        site: str,
        proxy: ProxyConfig
    ) -> Dict[str, Any]:
        """
        Perform actual card test

        NOTE: This is a mock implementation.
        Replace with actual card testing logic.
        """
        start_time = time.time()

        try:
            # Mock test - replace with actual implementation
            logger.info(f"Testing card on {site} via {proxy.url}")

            # Simulate network delay
            await asyncio.sleep(0.5)

            # Mock success/failure (50/50 for demo)
            import random
            success = random.choice([True, False])

            duration_ms = (time.time() - start_time) * 1000

            if success:
                return {
                    "status": "success",
                    "response_code": "00",
                    "response_message": "Approved",
                    "duration_ms": duration_ms,
                    "timestamp": datetime.now(),
                    "avs_result": "Y",
                    "cvv_result": "M"
                }
            else:
                return {
                    "status": "failure",
                    "response_code": "05",
                    "response_message": "Declined",
                    "duration_ms": duration_ms,
                    "timestamp": datetime.now(),
                    "error_type": "declined"
                }

        except asyncio.TimeoutError:
            duration_ms = (time.time() - start_time) * 1000
            return {
                "status": "timeout",
                "response_message": "Request timeout",
                "duration_ms": duration_ms,
                "timestamp": datetime.now(),
                "error_type": "timeout"
            }

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            return {
                "status": "error",
                "response_message": str(e),
                "duration_ms": duration_ms,
                "timestamp": datetime.now(),
                "error_type": "exception"
            }

    async def _save_to_database(
        self,
        card_data: Dict[str, Any],
        site: str,
        test_result: Dict[str, Any],
        proxy_url: str
    ) -> Dict[str, Any]:
        """Save test results to database"""
        try:
            # Save card
            card_id = self.db_backend.save_card({
                "number": card_data.get("number", ""),
                "bin": card_data.get("bin", card_data.get("number", "")[:6]),
                "network": card_data.get("network", "unknown"),
                "card_type": card_data.get("card_type", "credit"),
                "country_code": card_data.get("country_code"),
                "exp_month": card_data.get("exp_month"),
                "exp_year": card_data.get("exp_year"),
                "cvv": card_data.get("cvv", ""),
                "metadata": card_data.get("metadata", {})
            })

            if not card_id:
                logger.error("Failed to save card")
                return {"success": False, "error": "card_save_failed"}

            # Save site
            site_id = self.db_backend.save_site({
                "name": site,
                "url": site,
                "site_type": "ecommerce",
                "is_active": True
            })

            if not site_id:
                logger.error("Failed to save site")
                return {"success": False, "error": "site_save_failed"}

            # Save test result
            result_id = self.db_backend.save_test_result({
                "card_id": card_id,
                "site_id": site_id,
                "status": test_result["status"],
                "response_code": test_result.get("response_code"),
                "response_message": test_result.get("response_message"),
                "duration_ms": test_result.get("duration_ms"),
                "proxy_used": proxy_url,
                "avs_result": test_result.get("avs_result"),
                "cvv_result": test_result.get("cvv_result"),
                "threeds_result": test_result.get("threeds_result"),
                "error_type": test_result.get("error_type"),
                "metadata": {
                    "test_timestamp": test_result["timestamp"].isoformat()
                }
            })

            if not result_id:
                logger.error("Failed to save test result")
                return {"success": False, "error": "result_save_failed"}

            return {
                "success": True,
                "card_id": card_id,
                "site_id": site_id,
                "result_id": result_id
            }

        except Exception as e:
            logger.error(f"Database save failed: {e}")
            return {"success": False, "error": str(e)}

    async def _update_statistics(
        self,
        card_data: Dict[str, Any],
        site: str,
        test_result: Dict[str, Any],
        proxy_url: str
    ) -> None:
        """Update ML and proxy statistics"""
        try:
            # Update proxy statistics
            if test_result["status"] == "success":
                await self.proxy_manager.mark_proxy_success(
                    proxy_url,
                    test_result.get("duration_ms", 0.0)
                )
            else:
                await self.proxy_manager.mark_proxy_failed(
                    proxy_url,
                    test_result.get("error_type", "unknown")
                )

            # Update ML model
            now = datetime.now()
            features = PredictorFeatures(
                bin=card_data.get("bin", card_data.get("number", "")[:6]),
                site=site,
                hour_of_day=now.hour,
                day_of_week=now.weekday(),
                card_network=card_data.get("network", "unknown"),
                country_code=card_data.get("country_code", "unknown"),
                card_type=card_data.get("card_type", "credit")
            )

            training_data = TrainingData(
                features=features,
                success=(test_result["status"] == "success"),
                timestamp=datetime.now(),
                metadata=test_result
            )

            self.ml_predictor.update(training_data)

            logger.debug("Statistics updated successfully")

        except Exception as e:
            logger.error(f"Failed to update statistics: {e}")


async def main():
    """
    Main example demonstrating complete integration
    """
    logger.info("Starting Card Checker Integration Example")

    # 1. Initialize Proxy Manager
    logger.info("Initializing Proxy Manager...")
    proxy_manager = ProxyRotationManager(
        strategy=RotationStrategy.FASTEST,
        health_check_interval=300,
        blacklist_threshold=3,
        enable_auto_health_check=False  # Disable for demo
    )

    # Add some example proxies
    proxy_manager.add_proxy(ProxyConfig(
        url="http://proxy1.example.com:8080",
        proxy_type=ProxyType.HTTP,
        priority=1
    ))

    proxy_manager.add_proxy(ProxyConfig(
        url="http://proxy2.example.com:8080",
        proxy_type=ProxyType.HTTP,
        priority=2
    ))

    await proxy_manager.start()

    # 2. Initialize ML Predictor
    logger.info("Initializing ML Predictor...")
    ml_predictor = MLPredictor(
        model_type=ModelType.STATISTICAL_FALLBACK,  # Use fallback for demo
        model_path=Path("models/predictor.pkl"),
        min_training_samples=10
    )

    # Try to load existing model
    if not ml_predictor.load_model():
        logger.info("No existing model found, will train on the fly")

    # 3. Initialize Database Backend
    logger.info("Initializing Database Backend...")
    db_config = DatabaseConfig(
        db_type=DatabaseType.SQLITE,
        database="card_checker_demo.db"
    )

    db_backend = DatabaseBackend(db_config)
    db_backend.connect()

    # 4. Create integrated checker
    logger.info("Creating integrated Card Checker...")
    checker = CardCheckerIntegration(
        proxy_manager=proxy_manager,
        ml_predictor=ml_predictor,
        db_backend=db_backend
    )

    # 5. Run test examples
    logger.info("Running test examples...")

    test_cards = [
        {
            "number": "4242424242424242",
            "bin": "424242",
            "network": "visa",
            "card_type": "credit",
            "exp_month": 12,
            "exp_year": 2025,
            "cvv": "123"
        },
        {
            "number": "5555555555554444",
            "bin": "555555",
            "network": "mastercard",
            "card_type": "credit",
            "exp_month": 6,
            "exp_year": 2026,
            "cvv": "456"
        }
    ]

    test_sites = [
        "example-shop.com",
        "test-merchant.com"
    ]

    results = []

    for card in test_cards:
        for site in test_sites:
            logger.info(f"\n{'='*60}")
            logger.info(f"Testing card {card['bin']}... on {site}")
            logger.info(f"{'='*60}\n")

            result = await checker.test_card(card, site)
            results.append(result)

            # Small delay between tests
            await asyncio.sleep(1)

    # 6. Display results
    logger.info("\n" + "="*60)
    logger.info("TEST RESULTS SUMMARY")
    logger.info("="*60)

    for i, result in enumerate(results, 1):
        logger.info(f"\nTest {i}:")
        logger.info(f"  Status: {result['status']}")
        if "prediction" in result:
            logger.info(f"  ML Probability: {result['prediction'].get('probability', 0):.1%}")
            logger.info(f"  Recommendation: {result['prediction'].get('recommendation', 'N/A')}")
        if "proxy_used" in result:
            logger.info(f"  Proxy: {result['proxy_used']}")

    # 7. Get statistics
    logger.info("\n" + "="*60)
    logger.info("PROXY STATISTICS")
    logger.info("="*60)

    proxy_stats = proxy_manager.get_statistics()
    logger.info(f"Total proxies: {proxy_stats['global']['total_proxies']}")
    logger.info(f"Healthy proxies: {proxy_stats['global']['healthy_proxies']}")
    logger.info(f"Total requests: {proxy_stats['global']['total_requests']}")
    logger.info(f"Success rate: {proxy_stats['global']['overall_success_rate']:.1f}%")

    logger.info("\n" + "="*60)
    logger.info("DATABASE STATISTICS")
    logger.info("="*60)

    db_stats = db_backend.get_statistics()
    logger.info(f"Total tests: {db_stats.get('total_tests', 0)}")
    logger.info(f"Successful: {db_stats.get('successful_tests', 0)}")
    logger.info(f"Failed: {db_stats.get('failed_tests', 0)}")
    logger.info(f"Success rate: {db_stats.get('success_rate', 0):.1f}%")

    # 8. Save ML model
    logger.info("\nSaving ML model...")
    ml_predictor.save_model()

    # 9. Cleanup
    logger.info("\nCleaning up...")
    await proxy_manager.stop()
    db_backend.disconnect()

    logger.info("\nIntegration example completed successfully!")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("\nExample interrupted by user")
    except Exception as e:
        logger.error(f"\nExample failed with error: {e}", exc_info=True)
