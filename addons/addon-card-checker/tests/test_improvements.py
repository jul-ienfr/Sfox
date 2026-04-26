"""
Unit Tests for Card Checker Improvements

Basic test suite to validate the three new modules:
- Proxy Rotation Manager
- ML Predictor
- Database Backend

Run with: python -m pytest test_improvements.py

Author: Swiftfox Team
Version: 1.0.0
"""

import sys
from pathlib import Path

# Ensure addon directory is on path
_addon_dir = Path(__file__).parent.parent
if str(_addon_dir) not in sys.path:
    sys.path.insert(0, str(_addon_dir))

import asyncio
import pytest
from datetime import datetime
import tempfile
import os

# Import modules to test - skip entire module if dependencies missing
try:
    from proxy_rotation_manager import (
        ProxyRotationManager,
        ProxyConfig,
        ProxyType,
        RotationStrategy,
        ProxyStats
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
    _DEPS_AVAILABLE = True
except ImportError as _import_err:
    _DEPS_AVAILABLE = False

pytestmark = pytest.mark.skipif(
    not _DEPS_AVAILABLE,
    reason=f"Optional dependencies not installed"
)


# ============================================================================
# PROXY ROTATION MANAGER TESTS
# ============================================================================

class TestProxyRotationManager:
    """Test suite for Proxy Rotation Manager"""

    @pytest.fixture
    def proxy_manager(self):
        """Create proxy manager for testing"""
        return ProxyRotationManager(
            strategy=RotationStrategy.ROUND_ROBIN,
            enable_auto_health_check=False
        )

    @pytest.fixture
    def sample_proxy_config(self):
        """Sample proxy configuration"""
        return ProxyConfig(
            url="http://proxy1.example.com:8080",
            proxy_type=ProxyType.HTTP
        )

    def test_proxy_config_creation(self):
        """Test ProxyConfig dataclass creation"""
        config = ProxyConfig(
            url="http://proxy.example.com:8080",
            proxy_type=ProxyType.HTTP,
            auth="user:pass"
        )

        assert config.url == "http://proxy.example.com:8080"
        assert config.proxy_type == ProxyType.HTTP
        assert config.auth == "user:pass"
        assert config.enabled is True

    def test_proxy_config_with_auth(self):
        """Test ProxyConfig with authentication"""
        config = ProxyConfig(
            url="http://proxy.example.com:8080",
            proxy_type=ProxyType.HTTP,
            auth="username:password"
        )

        proxy_url = config.get_proxy_url()
        assert "username:password" in proxy_url

    def test_proxy_config_invalid_url(self):
        """Test ProxyConfig with invalid URL"""
        with pytest.raises(ValueError):
            ProxyConfig(url="invalid-url", proxy_type=ProxyType.HTTP)

    def test_add_proxy(self, proxy_manager, sample_proxy_config):
        """Test adding a proxy"""
        proxy_manager.add_proxy(sample_proxy_config)
        assert sample_proxy_config.url in proxy_manager._proxies

    def test_add_duplicate_proxy(self, proxy_manager, sample_proxy_config):
        """Test adding duplicate proxy raises error"""
        proxy_manager.add_proxy(sample_proxy_config)

        with pytest.raises(ValueError):
            proxy_manager.add_proxy(sample_proxy_config)

    def test_remove_proxy(self, proxy_manager, sample_proxy_config):
        """Test removing a proxy"""
        proxy_manager.add_proxy(sample_proxy_config)
        result = proxy_manager.remove_proxy(sample_proxy_config.url)

        assert result is True
        assert sample_proxy_config.url not in proxy_manager._proxies

    def test_remove_nonexistent_proxy(self, proxy_manager):
        """Test removing non-existent proxy"""
        result = proxy_manager.remove_proxy("http://nonexistent.com:8080")
        assert result is False

    def test_enable_disable_proxy(self, proxy_manager, sample_proxy_config):
        """Test enabling/disabling proxy"""
        proxy_manager.add_proxy(sample_proxy_config)

        # Disable
        result = proxy_manager.enable_proxy(sample_proxy_config.url, False)
        assert result is True
        assert proxy_manager._proxies[sample_proxy_config.url].enabled is False

        # Enable
        result = proxy_manager.enable_proxy(sample_proxy_config.url, True)
        assert result is True
        assert proxy_manager._proxies[sample_proxy_config.url].enabled is True

    @pytest.mark.asyncio
    async def test_get_next_proxy_round_robin(self, proxy_manager):
        """Test round-robin proxy selection"""
        # Add multiple proxies
        for i in range(3):
            config = ProxyConfig(
                url=f"http://proxy{i}.example.com:8080",
                proxy_type=ProxyType.HTTP
            )
            proxy_manager.add_proxy(config)

        # Get proxies and verify round-robin
        proxy1, _ = await proxy_manager.get_next_proxy()
        await proxy_manager.release_proxy(proxy1.url)

        proxy2, _ = await proxy_manager.get_next_proxy()
        await proxy_manager.release_proxy(proxy2.url)

        proxy3, _ = await proxy_manager.get_next_proxy()
        await proxy_manager.release_proxy(proxy3.url)

        # Fourth call should return first proxy again
        proxy4, _ = await proxy_manager.get_next_proxy()

        assert proxy1.url != proxy2.url
        assert proxy2.url != proxy3.url
        # Round-robin should cycle back
        assert proxy4.url == proxy1.url

    @pytest.mark.asyncio
    async def test_mark_proxy_success(self, proxy_manager, sample_proxy_config):
        """Test marking proxy as successful"""
        proxy_manager.add_proxy(sample_proxy_config)

        await proxy_manager.mark_proxy_success(sample_proxy_config.url, 100.5)

        stats = proxy_manager._stats[sample_proxy_config.url]
        assert stats.total_requests == 1
        assert stats.successful_requests == 1
        assert stats.failures == 0
        assert stats.avg_latency_ms == 100.5

    @pytest.mark.asyncio
    async def test_mark_proxy_failed(self, proxy_manager, sample_proxy_config):
        """Test marking proxy as failed"""
        proxy_manager.add_proxy(sample_proxy_config)

        await proxy_manager.mark_proxy_failed(sample_proxy_config.url, "timeout")

        stats = proxy_manager._stats[sample_proxy_config.url]
        assert stats.total_requests == 1
        assert stats.failures == 1
        assert stats.consecutive_failures == 1

    @pytest.mark.asyncio
    async def test_proxy_blacklist(self, proxy_manager, sample_proxy_config):
        """Test proxy blacklisting after threshold failures"""
        proxy_manager.add_proxy(sample_proxy_config)

        # Mark failed multiple times to trigger blacklist
        for _ in range(proxy_manager.blacklist_threshold):
            await proxy_manager.mark_proxy_failed(sample_proxy_config.url)

        stats = proxy_manager._stats[sample_proxy_config.url]
        assert stats.is_blacklisted is True

    def test_get_statistics(self, proxy_manager, sample_proxy_config):
        """Test getting global statistics"""
        proxy_manager.add_proxy(sample_proxy_config)

        stats = proxy_manager.get_statistics()

        assert "global" in stats
        assert "proxies" in stats
        assert stats["global"]["total_proxies"] == 1
        assert sample_proxy_config.url in stats["proxies"]

    def test_proxy_stats_success_rate(self):
        """Test ProxyStats success rate calculation"""
        stats = ProxyStats(
            total_requests=100,
            successful_requests=75,
            failures=25
        )

        assert stats.success_rate == 75.0
        assert stats.failure_rate == 25.0


# ============================================================================
# ML PREDICTOR TESTS
# ============================================================================

class TestMLPredictor:
    """Test suite for ML Predictor"""

    @pytest.fixture
    def ml_predictor(self):
        """Create ML predictor for testing"""
        return MLPredictor(
            model_type=ModelType.STATISTICAL_FALLBACK,
            min_training_samples=5
        )

    @pytest.fixture
    def sample_features(self):
        """Sample predictor features"""
        return PredictorFeatures(
            bin="424242",
            site="example.com",
            hour_of_day=14,
            day_of_week=2,
            card_network="visa"
        )

    def test_predictor_features_creation(self):
        """Test PredictorFeatures creation"""
        features = PredictorFeatures(
            bin="424242",
            site="example.com",
            hour_of_day=14,
            day_of_week=2
        )

        assert features.bin == "424242"
        assert features.site == "example.com"
        assert features.hour_of_day == 14
        assert features.day_of_week == 2

    def test_predictor_features_validation(self):
        """Test PredictorFeatures validation"""
        # Invalid BIN
        with pytest.raises(ValueError):
            PredictorFeatures(
                bin="123",  # Too short
                site="example.com",
                hour_of_day=14,
                day_of_week=2
            )

        # Invalid hour
        with pytest.raises(ValueError):
            PredictorFeatures(
                bin="424242",
                site="example.com",
                hour_of_day=25,  # Invalid hour
                day_of_week=2
            )

        # Invalid day
        with pytest.raises(ValueError):
            PredictorFeatures(
                bin="424242",
                site="example.com",
                hour_of_day=14,
                day_of_week=7  # Invalid day
            )

    def test_predictor_features_to_vector(self, sample_features):
        """Test feature vector conversion"""
        vector = sample_features.to_feature_vector()

        assert isinstance(vector, list)
        assert len(vector) > 0
        # All values should be normalized between 0 and 1
        assert all(0 <= v <= 1 for v in vector)

    def test_predict_with_fallback(self, ml_predictor, sample_features):
        """Test prediction with statistical fallback"""
        result = ml_predictor.predict(sample_features)

        assert result.probability >= 0.0
        assert result.probability <= 1.0
        assert result.confidence >= 0.0
        assert result.confidence <= 1.0
        assert isinstance(result.recommendation, RecommendationType)

    def test_prediction_result_to_dict(self, ml_predictor, sample_features):
        """Test PredictionResult to dict conversion"""
        result = ml_predictor.predict(sample_features)
        result_dict = result.to_dict()

        assert "probability" in result_dict
        assert "confidence" in result_dict
        assert "recommendation" in result_dict
        assert "reasoning" in result_dict

    def test_update_training_data(self, ml_predictor, sample_features):
        """Test updating with new training data"""
        training_data = TrainingData(
            features=sample_features,
            success=True
        )

        ml_predictor.update(training_data)

        assert len(ml_predictor.training_data) == 1
        assert len(ml_predictor.pending_updates) == 1

    def test_train_insufficient_data(self, ml_predictor):
        """Test training with insufficient data"""
        # Try to train with less than min_training_samples
        training_data = [
            TrainingData(
                features=PredictorFeatures(
                    bin="424242",
                    site="example.com",
                    hour_of_day=14,
                    day_of_week=2
                ),
                success=True
            )
        ]

        result = ml_predictor.train(training_data)

        assert result["success"] is False
        assert "insufficient" in result["reason"].lower()

    def test_get_recommendations(self, ml_predictor):
        """Test getting recommendations"""
        recommendations = ml_predictor.get_recommendations("424242", "example.com")

        assert isinstance(recommendations, list)
        # May be empty with no data, but should be a list

    def test_model_save_load(self, ml_predictor, tmp_path):
        """Test model persistence"""
        model_path = tmp_path / "test_model.pkl"

        # Add some data
        training_data = TrainingData(
            features=PredictorFeatures(
                bin="424242",
                site="example.com",
                hour_of_day=14,
                day_of_week=2
            ),
            success=True
        )
        ml_predictor.update(training_data)

        # Save
        ml_predictor.model_path = model_path
        save_result = ml_predictor.save_model()
        assert save_result is True
        assert model_path.exists()

        # Load in new instance
        new_predictor = MLPredictor(model_type=ModelType.STATISTICAL_FALLBACK)
        new_predictor.model_path = model_path
        load_result = new_predictor.load_model()

        assert load_result is True
        assert len(new_predictor.training_data) > 0


# ============================================================================
# DATABASE BACKEND TESTS
# ============================================================================

class TestDatabaseBackend:
    """Test suite for Database Backend"""

    @pytest.fixture
    def db_config(self, tmp_path):
        """Create temporary SQLite database config"""
        db_path = tmp_path / "test.db"
        return DatabaseConfig(
            db_type=DatabaseType.SQLITE,
            database=str(db_path)
        )

    @pytest.fixture
    def db_backend(self, db_config):
        """Create and connect database backend"""
        backend = DatabaseBackend(db_config)
        backend.connect()
        yield backend
        backend.disconnect()

    def test_database_config_creation(self):
        """Test DatabaseConfig creation"""
        config = DatabaseConfig(
            db_type=DatabaseType.SQLITE,
            database="test.db"
        )

        assert config.db_type == DatabaseType.SQLITE
        assert config.database == "test.db"

    def test_database_config_connection_url(self):
        """Test connection URL generation"""
        # SQLite
        config_sqlite = DatabaseConfig(
            db_type=DatabaseType.SQLITE,
            database="test.db"
        )
        url = config_sqlite.get_connection_url()
        assert "sqlite:///" in url

        # PostgreSQL
        config_pg = DatabaseConfig(
            db_type=DatabaseType.POSTGRESQL,
            host="localhost",
            port=5432,
            database="testdb",
            username="user",
            password="pass"
        )
        url = config_pg.get_connection_url()
        assert "postgresql" in url
        assert "user:pass" in url

    def test_database_connect(self, db_backend):
        """Test database connection"""
        assert db_backend.is_connected is True
        assert db_backend.engine is not None

    def test_save_card(self, db_backend):
        """Test saving card to database"""
        card_data = {
            "number": "4242424242424242",
            "bin": "424242",
            "network": "visa",
            "card_type": "credit",
            "exp_month": 12,
            "exp_year": 2025,
            "cvv": "123"
        }

        card_id = db_backend.save_card(card_data)

        assert card_id is not None
        assert isinstance(card_id, int)

        # Saving same card should return same ID
        card_id2 = db_backend.save_card(card_data)
        assert card_id == card_id2

    def test_save_site(self, db_backend):
        """Test saving site to database"""
        site_data = {
            "name": "example.com",
            "url": "https://example.com",
            "site_type": "ecommerce",
            "is_active": True
        }

        site_id = db_backend.save_site(site_data)

        assert site_id is not None
        assert isinstance(site_id, int)

    def test_save_test_result(self, db_backend):
        """Test saving test result to database"""
        # First save card and site
        card_id = db_backend.save_card({
            "number": "4242424242424242",
            "bin": "424242",
            "network": "visa"
        })

        site_id = db_backend.save_site({
            "name": "example.com",
            "url": "https://example.com"
        })

        # Save test result
        result_data = {
            "card_id": card_id,
            "site_id": site_id,
            "status": "success",
            "response_code": "00",
            "duration_ms": 1250.5
        }

        result_id = db_backend.save_test_result(result_data)

        assert result_id is not None
        assert isinstance(result_id, int)

    def test_query_results(self, db_backend):
        """Test querying test results"""
        # Save test data
        card_id = db_backend.save_card({
            "number": "4242424242424242",
            "bin": "424242",
            "network": "visa"
        })

        site_id = db_backend.save_site({
            "name": "example.com",
            "url": "https://example.com"
        })

        db_backend.save_test_result({
            "card_id": card_id,
            "site_id": site_id,
            "status": "success",
            "duration_ms": 1000.0
        })

        # Query
        results = db_backend.query_results(
            filters={"status": "success"},
            limit=10
        )

        assert len(results) > 0
        assert results[0]["status"] == "success"

    def test_get_statistics(self, db_backend):
        """Test getting database statistics"""
        # Add some test data
        card_id = db_backend.save_card({
            "number": "4242424242424242",
            "bin": "424242",
            "network": "visa"
        })

        site_id = db_backend.save_site({
            "name": "example.com",
            "url": "https://example.com"
        })

        db_backend.save_test_result({
            "card_id": card_id,
            "site_id": site_id,
            "status": "success",
            "duration_ms": 1000.0
        })

        # Get stats
        stats = db_backend.get_statistics()

        assert "total_tests" in stats
        assert "successful_tests" in stats
        assert "success_rate" in stats
        assert stats["total_tests"] >= 1

    def test_get_session(self, db_backend):
        """Test getting database session"""
        session = db_backend.get_session()

        assert session is not None
        session.close()


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestIntegration:
    """Integration tests for all three modules"""

    @pytest.mark.asyncio
    async def test_full_workflow(self, tmp_path):
        """Test complete workflow with all three modules"""
        # Setup
        proxy_manager = ProxyRotationManager(
            enable_auto_health_check=False
        )
        proxy_manager.add_proxy(ProxyConfig(
            url="http://proxy.example.com:8080",
            proxy_type=ProxyType.HTTP
        ))
        await proxy_manager.start()

        ml_predictor = MLPredictor(
            model_type=ModelType.STATISTICAL_FALLBACK
        )

        db_config = DatabaseConfig(
            db_type=DatabaseType.SQLITE,
            database=str(tmp_path / "test.db")
        )
        db_backend = DatabaseBackend(db_config)
        db_backend.connect()

        try:
            # 1. Get ML prediction
            features = PredictorFeatures(
                bin="424242",
                site="example.com",
                hour_of_day=14,
                day_of_week=2
            )
            prediction = ml_predictor.predict(features)
            assert prediction.probability >= 0.0

            # 2. Get proxy
            proxy, stats = await proxy_manager.get_next_proxy()
            assert proxy is not None

            # 3. Save to database
            card_id = db_backend.save_card({
                "number": "4242424242424242",
                "bin": "424242",
                "network": "visa"
            })
            assert card_id is not None

            # 4. Update statistics
            await proxy_manager.mark_proxy_success(proxy.url, 100.0)
            ml_predictor.update(TrainingData(features, True))

            # All steps successful
            assert True

        finally:
            await proxy_manager.stop()
            db_backend.disconnect()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
