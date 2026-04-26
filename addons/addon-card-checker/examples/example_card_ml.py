"""
Example: Using CardMLPredictor for Card Testing

This example demonstrates how to use the new CardMLPredictor
which extends the generic addon-ml-predictor framework.
"""

from datetime import datetime
from pathlib import Path

from card_ml_predictor import CardMLPredictor, CardPredictorFeatures
from addons.addon_ml_predictor import ModelType, TrainingData


def main():
    """Example usage of CardMLPredictor"""
    print("=" * 80)
    print("Card ML Predictor Example")
    print("=" * 80)

    # Step 1: Create the predictor
    print("\n1. Creating CardMLPredictor...")
    predictor = CardMLPredictor(
        model_type=ModelType.RANDOM_FOREST,
        min_training_samples=20,  # Low for example
        retrain_threshold=100,
        confidence_threshold=0.7
    )
    print("   ✓ Predictor created with Random Forest algorithm")

    # Step 2: Prepare training data (simulated historical data)
    print("\n2. Preparing training data...")
    training_data = []

    # Simulate historical card test results
    test_results = [
        # BIN, site, hour, day, network, country, type, level, bank, psp, success
        ("400000", "amazon.com", 14, 2, "visa", "US", "credit", "gold", "Chase", "stripe", True),
        ("400000", "amazon.com", 15, 2, "visa", "US", "credit", "gold", "Chase", "stripe", True),
        ("510000", "ebay.com", 10, 1, "mastercard", "UK", "debit", "classic", "Barclays", "paypal", True),
        ("400000", "sketchy-site.com", 3, 6, "visa", "US", "credit", "gold", "Chase", "unknown", False),
        ("340000", "amazon.com", 14, 3, "amex", "US", "credit", "platinum", "Amex", "stripe", True),
        ("400000", "amazon.com", 16, 3, "visa", "US", "credit", "gold", "Chase", "stripe", True),
        ("510000", "walmart.com", 12, 4, "mastercard", "UK", "debit", "classic", "Barclays", "adyen", True),
        ("400000", "sketchy-site.com", 2, 0, "visa", "US", "credit", "gold", "Chase", "unknown", False),
        ("550000", "bestbuy.com", 15, 2, "mastercard", "CA", "credit", "platinum", "RBC", "stripe", True),
        ("400000", "target.com", 11, 1, "visa", "US", "credit", "gold", "Chase", "braintree", True),
        ("340000", "newegg.com", 14, 3, "amex", "US", "credit", "platinum", "Amex", "stripe", True),
        ("400000", "sketchy-site.com", 4, 6, "visa", "US", "credit", "gold", "Chase", "unknown", False),
        ("510000", "amazon.com", 13, 2, "mastercard", "UK", "debit", "classic", "Barclays", "stripe", True),
        ("400000", "amazon.com", 10, 4, "visa", "US", "credit", "gold", "Chase", "stripe", True),
        ("550000", "costco.com", 16, 5, "mastercard", "CA", "credit", "platinum", "RBC", "adyen", True),
        ("400000", "macys.com", 12, 2, "visa", "US", "credit", "gold", "Chase", "stripe", True),
        ("510000", "ebay.com", 14, 3, "mastercard", "UK", "debit", "classic", "Barclays", "paypal", True),
        ("400000", "bad-site.com", 1, 0, "visa", "US", "credit", "gold", "Chase", "unknown", False),
        ("340000", "homedepot.com", 11, 1, "amex", "US", "credit", "platinum", "Amex", "stripe", True),
        ("400000", "lowes.com", 15, 4, "visa", "US", "credit", "gold", "Chase", "braintree", True),
    ]

    for bin_num, site, hour, day, network, country, card_type, level, bank, psp, success in test_results:
        features = CardPredictorFeatures(
            bin=bin_num,
            site=site,
            hour_of_day=hour,
            day_of_week=day,
            card_network=network,
            country_code=country,
            card_type=card_type,
            card_level=level,
            bank_name=bank,
            psp=psp
        )
        training_data.append(TrainingData(features=features, success=success))

    print(f"   ✓ Created {len(training_data)} historical test results")

    # Step 3: Train the model
    print("\n3. Training model on historical data...")
    metrics = predictor.train(training_data)

    if metrics["success"]:
        print(f"   ✓ Training successful!")
        if "train_score" in metrics:
            print(f"   ✓ Training accuracy: {metrics['train_score']:.2%}")
        print(f"   ✓ Model type: {metrics['model_type']}")
    else:
        print(f"   ✗ Training failed: {metrics.get('reason', 'unknown')}")
        return

    # Step 4: Make predictions for different scenarios
    print("\n4. Making predictions for different test scenarios...")
    print("-" * 80)

    test_scenarios = [
        (
            "Known good: Chase Visa on Amazon (business hours)",
            CardPredictorFeatures(
                bin="400000",
                site="amazon.com",
                hour_of_day=14,
                day_of_week=2,
                card_network="visa",
                country_code="US",
                card_type="credit",
                card_level="gold",
                bank_name="Chase",
                psp="stripe"
            )
        ),
        (
            "Risky: Same card on sketchy site (night)",
            CardPredictorFeatures(
                bin="400000",
                site="sketchy-site.com",
                hour_of_day=3,
                day_of_week=6,
                card_network="visa",
                country_code="US",
                card_type="credit",
                card_level="gold",
                bank_name="Chase",
                psp="unknown"
            )
        ),
        (
            "Amex Platinum on Home Depot (business hours)",
            CardPredictorFeatures(
                bin="340000",
                site="homedepot.com",
                hour_of_day=11,
                day_of_week=3,
                card_network="amex",
                country_code="US",
                card_type="credit",
                card_level="platinum",
                bank_name="Amex",
                psp="stripe"
            )
        ),
        (
            "Unknown: New BIN on new site",
            CardPredictorFeatures(
                bin="999999",
                site="new-site.com",
                hour_of_day=12,
                day_of_week=2,
                card_network="visa",
                country_code="FR",
                card_type="credit",
                card_level="classic",
                bank_name="Unknown Bank",
                psp="stripe"
            )
        ),
    ]

    for description, features in test_scenarios:
        result = predictor.predict(features)

        print(f"\n{description}:")
        print(f"  Card: {features.card_network.upper()} {features.bin} ({features.card_level})")
        print(f"  Site: {features.site}")
        print(f"  Time: {features.hour_of_day}:00, {['Mon','Tue','Wed','Thu','Fri','Sat','Sun'][features.day_of_week]}")
        print(f"  PSP:  {features.psp}")
        print(f"\n  PREDICTION:")
        print(f"    Probability: {result.probability:.1%}")
        print(f"    Confidence:  {result.confidence:.1%}")
        print(f"    Recommendation: {result.recommendation.value.upper()}")
        print(f"    Reasoning: {result.reasoning}")

        if result.suggested_alternatives:
            print(f"\n  ALTERNATIVES:")
            for alt in result.suggested_alternatives:
                print(f"    • {alt}")

    # Step 5: Get BIN-specific recommendations
    print("\n" + "=" * 80)
    print("\n5. Getting BIN-specific recommendations...")
    print("-" * 80)

    bin_to_analyze = "400000"
    recommendations = predictor.get_bin_recommendations(bin_to_analyze)

    print(f"\nAnalysis for BIN {bin_to_analyze}:")
    print(f"  Success Rate: {recommendations['success_rate']:.1%}")
    print(f"  Total Attempts: {recommendations['total_attempts']}")

    if recommendations['recommendations']:
        print(f"\n  Recommendations:")
        for rec in recommendations['recommendations']:
            severity_emoji = {
                'high': '🔴',
                'medium': '🟡',
                'info': '🟢'
            }
            emoji = severity_emoji.get(rec['severity'], '•')
            print(f"    {emoji} {rec['message']}")
            if 'suggestion' in rec:
                print(f"       → {rec['suggestion']}")
            if 'sites' in rec:
                print(f"       Sites:")
                for site_info in rec['sites'][:3]:  # Top 3
                    print(f"         - {site_info['site']}: {site_info['success_rate']:.1%} "
                          f"({site_info['samples']} samples)")

    # Step 6: Get overall statistics
    print("\n" + "=" * 80)
    print("\n6. Model statistics:")
    print("-" * 80)

    stats = predictor.get_card_stats()

    print(f"\n  General:")
    print(f"    Model trained: {stats['is_trained']}")
    print(f"    Model type: {stats['model_type']}")
    print(f"    Total samples: {stats['total_samples']}")

    if 'overall_success_rate' in stats:
        print(f"    Overall success rate: {stats['overall_success_rate']:.1%}")

    print(f"\n  Tracking:")
    print(f"    BINs tracked: {stats['bins_tracked']}")
    print(f"    Sites tracked: {stats['sites_tracked']}")
    print(f"    BIN+Site combos: {stats['bin_site_combos']}")
    print(f"    Networks tracked: {stats['networks_tracked']}")

    if 'best_network' in stats:
        print(f"\n  Best Performing Network:")
        print(f"    Network: {stats['best_network']['network'].upper()}")
        print(f"    Success Rate: {stats['best_network']['success_rate']:.1%}")

    if stats.get('feature_importance'):
        print(f"\n  Feature Importance (Top 5):")
        for i, (feature, importance) in enumerate(
            sorted(stats['feature_importance'].items(), key=lambda x: x[1], reverse=True)[:5],
            1
        ):
            print(f"    {i}. {feature}: {importance:.3f}")

    # Step 7: Save the model
    print("\n" + "=" * 80)
    print("\n7. Saving model for later use...")

    model_path = Path("card_predictor_model.pkl")
    if predictor.save_model(model_path):
        print(f"   ✓ Model saved to {model_path}")

        # Demonstrate loading
        print(f"\n   Loading model back...")
        new_predictor = CardMLPredictor()
        if new_predictor.load_model(model_path):
            print(f"   ✓ Model loaded successfully")

            # Verify it works
            test_features = CardPredictorFeatures(
                bin="400000",
                site="amazon.com",
                hour_of_day=14,
                day_of_week=2,
                card_network="visa",
                card_type="credit"
            )
            result = new_predictor.predict(test_features)
            print(f"   ✓ Test prediction after reload: {result.probability:.1%}")
        else:
            print(f"   ✗ Failed to load model")
    else:
        print(f"   ✗ Failed to save model")

    # Step 8: Incremental learning example
    print("\n" + "=" * 80)
    print("\n8. Incremental learning (online updates)...")
    print("-" * 80)

    print("\n  Adding new test results...")

    new_results = [
        (CardPredictorFeatures(
            bin="400000", site="amazon.com", hour_of_day=15, day_of_week=3,
            card_network="visa", card_type="credit"
        ), True),
        (CardPredictorFeatures(
            bin="510000", site="ebay.com", hour_of_day=11, day_of_week=1,
            card_network="mastercard", card_type="debit"
        ), True),
    ]

    for features, success in new_results:
        result_data = TrainingData(features=features, success=success)
        predictor.update(result_data)
        status = "✓" if success else "✗"
        print(f"    {status} BIN {features.bin} on {features.site}: {'SUCCESS' if success else 'FAILED'}")

    print(f"\n  Pending updates: {len(predictor.pending_updates)}/{predictor.retrain_threshold}")
    print(f"  Will auto-retrain after {predictor.retrain_threshold} updates")

    # Summary
    print("\n" + "=" * 80)
    print("Example complete!")
    print("=" * 80)
    print("\nKey takeaways:")
    print("  • CardMLPredictor extends generic BaseMLPredictor")
    print("  • Maintains card-specific intelligence (BIN, site, network)")
    print("  • Supports multiple ML algorithms (Random Forest used here)")
    print("  • Auto-retraining after threshold")
    print("  • Model persistence for production use")
    print("  • Comprehensive statistics and recommendations")
    print("=" * 80)


if __name__ == "__main__":
    main()
