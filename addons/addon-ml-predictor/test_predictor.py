"""
Basic tests for addon-ml-predictor

Run with: python test_predictor.py
"""

import sys
from dataclasses import dataclass
from typing import List, Tuple
from pathlib import Path

# Import the predictor
from predictor import (
    BaseMLPredictor,
    ModelType,
    RecommendationType,
    TrainingData,
    PredictionResult
)


@dataclass
class TestFeatures:
    """Simple test features"""
    value1: float
    value2: float
    category: str = "A"


class TestPredictor(BaseMLPredictor[TestFeatures]):
    """Simple test predictor"""

    def _extract_feature_vector(self, features: TestFeatures) -> List[float]:
        category_map = {"A": 1.0, "B": 2.0, "C": 3.0}
        return [
            features.value1,
            features.value2,
            category_map.get(features.category, 0.0)
        ]

    def _enrich_features(self, features: TestFeatures) -> TestFeatures:
        return features

    def _generate_recommendation(
        self,
        features: TestFeatures,
        probability: float,
        confidence: float
    ) -> Tuple[RecommendationType, str, List[str]]:
        if probability > 0.7:
            return RecommendationType.PROCEED, "High probability", []
        elif probability < 0.3:
            return RecommendationType.AVOID, "Low probability", ["Try different approach"]
        else:
            return RecommendationType.CAUTION, "Medium probability", []


def test_basic_prediction():
    """Test basic prediction"""
    print("Test 1: Basic prediction... ", end="")
    try:
        predictor = TestPredictor(model_type=ModelType.STATISTICAL_FALLBACK)
        features = TestFeatures(value1=0.5, value2=0.5, category="A")
        result = predictor.predict(features)

        assert isinstance(result, PredictionResult)
        assert 0 <= result.probability <= 1
        assert 0 <= result.confidence <= 1
        assert isinstance(result.recommendation, RecommendationType)
        print("✓ PASS")
        return True
    except Exception as e:
        print(f"✗ FAIL: {e}")
        return False


def test_training():
    """Test model training"""
    print("Test 2: Model training... ", end="")
    try:
        predictor = TestPredictor(
            model_type=ModelType.STATISTICAL_FALLBACK,
            min_training_samples=5
        )

        # Create training data
        training_data = [
            TrainingData(features=TestFeatures(0.2, 0.3, "A"), success=True),
            TrainingData(features=TestFeatures(0.8, 0.9, "B"), success=False),
            TrainingData(features=TestFeatures(0.3, 0.4, "A"), success=True),
            TrainingData(features=TestFeatures(0.7, 0.8, "B"), success=False),
            TrainingData(features=TestFeatures(0.4, 0.5, "C"), success=True),
        ]

        metrics = predictor.train(training_data)
        assert metrics["success"] == True
        assert predictor.is_trained == True
        print("✓ PASS")
        return True
    except Exception as e:
        print(f"✗ FAIL: {e}")
        return False


def test_incremental_update():
    """Test incremental learning"""
    print("Test 3: Incremental update... ", end="")
    try:
        predictor = TestPredictor(
            model_type=ModelType.STATISTICAL_FALLBACK,
            min_training_samples=5,
            retrain_threshold=10
        )

        # Train first
        training_data = [
            TrainingData(features=TestFeatures(0.5, 0.5, "A"), success=True)
            for _ in range(5)
        ]
        predictor.train(training_data)

        # Add incremental update
        new_result = TrainingData(features=TestFeatures(0.6, 0.6, "B"), success=True)
        predictor.update(new_result)

        assert len(predictor.pending_updates) == 1
        print("✓ PASS")
        return True
    except Exception as e:
        print(f"✗ FAIL: {e}")
        return False


def test_model_persistence():
    """Test save/load model"""
    print("Test 4: Model persistence... ", end="")
    try:
        # Create and train predictor
        predictor = TestPredictor(
            model_type=ModelType.STATISTICAL_FALLBACK,
            min_training_samples=3
        )

        training_data = [
            TrainingData(features=TestFeatures(0.5, 0.5, "A"), success=True),
            TrainingData(features=TestFeatures(0.6, 0.6, "B"), success=False),
            TrainingData(features=TestFeatures(0.7, 0.7, "C"), success=True),
        ]
        predictor.train(training_data)

        # Save
        model_path = Path("test_model.pkl")
        save_success = predictor.save_model(model_path)
        assert save_success == True

        # Load
        new_predictor = TestPredictor()
        load_success = new_predictor.load_model(model_path)
        assert load_success == True
        assert new_predictor.is_trained == True

        # Clean up
        if model_path.exists():
            model_path.unlink()

        print("✓ PASS")
        return True
    except Exception as e:
        print(f"✗ FAIL: {e}")
        # Clean up on error
        if Path("test_model.pkl").exists():
            Path("test_model.pkl").unlink()
        return False


def test_statistics():
    """Test statistics tracking"""
    print("Test 5: Statistics tracking... ", end="")
    try:
        predictor = TestPredictor(
            model_type=ModelType.STATISTICAL_FALLBACK,
            min_training_samples=3
        )

        training_data = [
            TrainingData(features=TestFeatures(0.5, 0.5, "A"), success=True),
            TrainingData(features=TestFeatures(0.6, 0.6, "B"), success=False),
            TrainingData(features=TestFeatures(0.7, 0.7, "C"), success=True),
        ]
        predictor.train(training_data)

        stats = predictor.get_stats()
        assert "is_trained" in stats
        assert "total_samples" in stats
        assert "success_rate" in stats
        assert stats["total_samples"] == 3
        print("✓ PASS")
        return True
    except Exception as e:
        print(f"✗ FAIL: {e}")
        return False


def test_recommendation_generation():
    """Test recommendation generation"""
    print("Test 6: Recommendation generation... ", end="")
    try:
        predictor = TestPredictor(model_type=ModelType.STATISTICAL_FALLBACK)

        # High probability case
        features_high = TestFeatures(0.9, 0.9, "A")
        result_high = predictor.predict(features_high)
        # Should get some recommendation
        assert result_high.recommendation in [
            RecommendationType.PROCEED,
            RecommendationType.CAUTION,
            RecommendationType.AVOID
        ]

        print("✓ PASS")
        return True
    except Exception as e:
        print(f"✗ FAIL: {e}")
        return False


def main():
    """Run all tests"""
    print("=" * 60)
    print("Running addon-ml-predictor tests")
    print("=" * 60)
    print()

    tests = [
        test_basic_prediction,
        test_training,
        test_incremental_update,
        test_model_persistence,
        test_statistics,
        test_recommendation_generation,
    ]

    results = []
    for test in tests:
        results.append(test())

    print()
    print("=" * 60)
    passed = sum(results)
    total = len(results)
    print(f"Results: {passed}/{total} tests passed")

    if passed == total:
        print("✓ All tests passed!")
        return 0
    else:
        print(f"✗ {total - passed} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
