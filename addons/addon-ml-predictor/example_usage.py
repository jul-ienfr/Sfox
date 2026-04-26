"""
Example usage of addon-ml-predictor

This example shows how to create a custom predictor using the generic ML framework.
"""

from dataclasses import dataclass
from typing import List, Tuple
from pathlib import Path

from predictor import (
    BaseMLPredictor,
    ModelType,
    RecommendationType,
    TrainingData,
    PredictionResult
)


# Step 1: Define your domain-specific features
@dataclass
class CustomFeatures:
    """Example: Predicting success of a task"""
    task_complexity: float  # 0-1
    user_experience: float  # 0-1
    time_available: float   # hours
    resource_quality: float # 0-1
    past_success_rate: float = 0.5


# Step 2: Create your custom predictor
class CustomPredictor(BaseMLPredictor[CustomFeatures]):
    """Example predictor for task success"""

    def _extract_feature_vector(self, features: CustomFeatures) -> List[float]:
        """Convert features to numerical vector"""
        return [
            features.task_complexity,
            features.user_experience,
            min(features.time_available / 10.0, 1.0),  # Normalize to 0-1
            features.resource_quality,
            features.past_success_rate
        ]

    def _enrich_features(self, features: CustomFeatures) -> CustomFeatures:
        """Add historical data to features"""
        # In a real implementation, you would look up historical data
        # For this example, we'll just return as-is
        return features

    def _generate_recommendation(
        self,
        features: CustomFeatures,
        probability: float,
        confidence: float
    ) -> Tuple[RecommendationType, str, List[str]]:
        """Generate recommendations based on prediction"""
        alternatives = []

        if probability >= 0.7 and confidence >= 0.7:
            return (
                RecommendationType.PROCEED,
                f"High success probability ({probability:.1%}), proceed",
                alternatives
            )

        if probability <= 0.3:
            if features.task_complexity > 0.7:
                alternatives.append("Reduce task complexity")
            if features.user_experience < 0.3:
                alternatives.append("Provide training or assign to experienced user")
            if features.time_available < 2:
                alternatives.append("Allocate more time for this task")

            return (
                RecommendationType.AVOID,
                f"Low success probability ({probability:.1%}), consider alternatives",
                alternatives
            )

        return (
            RecommendationType.CAUTION,
            f"Moderate success probability ({probability:.1%})",
            alternatives
        )


def main():
    """Example usage"""
    print("=" * 60)
    print("ML Predictor Example")
    print("=" * 60)

    # Create predictor
    print("\n1. Creating predictor...")
    predictor = CustomPredictor(
        model_type=ModelType.RANDOM_FOREST,
        min_training_samples=10,  # Low for example
        retrain_threshold=50,
        confidence_threshold=0.7
    )
    print("   ✓ Predictor created")

    # Prepare training data
    print("\n2. Preparing training data...")
    training_data = []

    # Simulate some training examples
    examples = [
        # (complexity, experience, time, resources, success)
        (0.3, 0.8, 5.0, 0.9, True),
        (0.8, 0.3, 2.0, 0.5, False),
        (0.5, 0.7, 4.0, 0.8, True),
        (0.9, 0.2, 1.0, 0.4, False),
        (0.2, 0.9, 6.0, 0.9, True),
        (0.7, 0.5, 3.0, 0.6, True),
        (0.4, 0.6, 5.0, 0.7, True),
        (0.9, 0.4, 2.0, 0.5, False),
        (0.3, 0.8, 4.0, 0.8, True),
        (0.6, 0.5, 3.0, 0.6, True),
        (0.8, 0.3, 2.0, 0.4, False),
        (0.2, 0.9, 5.0, 0.9, True),
    ]

    for complexity, experience, time, resources, success in examples:
        features = CustomFeatures(
            task_complexity=complexity,
            user_experience=experience,
            time_available=time,
            resource_quality=resources
        )
        training_data.append(TrainingData(features=features, success=success))

    print(f"   ✓ Created {len(training_data)} training examples")

    # Train model
    print("\n3. Training model...")
    metrics = predictor.train(training_data)

    if metrics["success"]:
        print(f"   ✓ Training successful!")
        if "train_score" in metrics:
            print(f"   ✓ Training accuracy: {metrics['train_score']:.2%}")
    else:
        print(f"   ✗ Training failed: {metrics.get('reason', 'unknown')}")
        return

    # Make predictions
    print("\n4. Making predictions...")
    print("-" * 60)

    test_cases = [
        ("Easy task, experienced user", CustomFeatures(0.2, 0.9, 5.0, 0.9)),
        ("Hard task, novice user", CustomFeatures(0.9, 0.2, 2.0, 0.4)),
        ("Medium task, average user", CustomFeatures(0.5, 0.5, 3.0, 0.6)),
    ]

    for description, features in test_cases:
        result = predictor.predict(features)

        print(f"\n{description}:")
        print(f"  Probability: {result.probability:.1%}")
        print(f"  Confidence:  {result.confidence:.1%}")
        print(f"  Recommendation: {result.recommendation.value}")
        print(f"  Reasoning: {result.reasoning}")

        if result.suggested_alternatives:
            print(f"  Alternatives:")
            for alt in result.suggested_alternatives:
                print(f"    - {alt}")

    # Save model
    print("\n5. Saving model...")
    model_path = Path("example_model.pkl")
    if predictor.save_model(model_path):
        print(f"   ✓ Model saved to {model_path}")
    else:
        print(f"   ✗ Failed to save model")

    # Load model
    print("\n6. Loading model...")
    new_predictor = CustomPredictor()
    if new_predictor.load_model(model_path):
        print(f"   ✓ Model loaded from {model_path}")

        # Verify it works
        test_features = CustomFeatures(0.3, 0.8, 4.0, 0.8)
        result = new_predictor.predict(test_features)
        print(f"   ✓ Prediction after reload: {result.probability:.1%}")
    else:
        print(f"   ✗ Failed to load model")

    # Get statistics
    print("\n7. Model statistics:")
    print("-" * 60)
    stats = predictor.get_stats()

    print(f"  Is trained: {stats['is_trained']}")
    print(f"  Model type: {stats['model_type']}")
    print(f"  Total samples: {stats['total_samples']}")
    print(f"  Success rate: {stats['success_rate']:.1%}")
    print(f"  Training count: {stats['training_count']}")

    if stats['feature_importance']:
        print(f"\n  Feature importance:")
        for feature, importance in sorted(
            stats['feature_importance'].items(),
            key=lambda x: x[1],
            reverse=True
        )[:5]:  # Top 5
            print(f"    {feature}: {importance:.3f}")

    # Incremental learning
    print("\n8. Incremental learning...")
    new_result = TrainingData(
        features=CustomFeatures(0.4, 0.7, 4.0, 0.8),
        success=True
    )
    predictor.update(new_result)
    print(f"   ✓ Added new result (pending: {len(predictor.pending_updates)})")
    print(f"   ✓ Will auto-retrain after {predictor.retrain_threshold} updates")

    print("\n" + "=" * 60)
    print("Example complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
