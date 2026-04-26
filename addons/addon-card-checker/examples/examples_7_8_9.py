import logging

logger = logging.getLogger("addon-card-checker.examples_7_8_9")
"""
Examples d'utilisation des améliorations #7, #8, #9

Ce fichier contient des exemples pratiques d'utilisation des 3 nouveaux modules.
"""

import time
from datetime import datetime


# ==============================================================================
# Exemple 1 : Multi-Site Parallel Testing
# ==============================================================================

def example_multi_site_basic():
    """Exemple basique de test multi-sites."""
    from multi_site_parallel import (
        MultiSiteParallel,
        MultiSiteConfig,
        TestStrategy
    )

    print("\n=== Exemple 1: Multi-Site Basic ===\n")

    # Configuration
    config = MultiSiteConfig(
        max_concurrent=3,
        timeout=10.0,
        strategy=TestStrategy.FASTEST
    )

    parallel = MultiSiteParallel(config)

    # Fonction de test simulée
    def test_on_site(card, site):
        """Simuler un test sur un site."""
        time.sleep(0.5)  # Simuler latence réseau

        # Simuler différents résultats selon le site
        if "site1" in site:
            return {"status": "success", "message": "Approved"}
        elif "site2" in site:
            return {"status": "success", "message": "Approved"}
        else:
            return {"status": "declined", "message": "Card declined"}

    # Carte de test
    card = {
        "number": "4111111111111111",
        "cvv": "123",
        "exp_month": "12",
        "exp_year": "2025"
    }

    sites = ["site1.com", "site2.com", "site3.com"]

    # Exécuter test
    result = parallel.test_card_on_sites(card, sites, test_on_site)

    # Afficher résultats
    print(f"Success: {result.success}")
    print(f"Tests: {result.successful_tests}/{result.total_tests}")
    print(f"Fastest site: {result.fastest_site}")
    print(f"Duration: {result.total_duration_ms:.0f}ms")
    print(f"Strategy: {result.strategy_used.value}")


def example_multi_site_strategies():
    """Exemple de différentes stratégies."""
    from multi_site_parallel import (
        MultiSiteParallel,
        MultiSiteConfig,
        TestStrategy
    )

    print("\n=== Exemple 2: Multi-Site Strategies ===\n")

    card = {"number": "4111111111111111"}
    sites = ["site1.com", "site2.com", "site3.com", "site4.com"]

    def test_func(card, site):
        time.sleep(0.3)
        return {"status": "success" if "site" in site else "failed"}

    # Test avec différentes stratégies
    strategies = [
        TestStrategy.FASTEST,
        TestStrategy.MAJORITY,
        TestStrategy.ALL
    ]

    for strategy in strategies:
        config = MultiSiteConfig(strategy=strategy, max_concurrent=4)
        parallel = MultiSiteParallel(config)

        result = parallel.test_card_on_sites(card, sites, test_func)

        print(f"\nStrategy: {strategy.value}")
        print(f"  Success: {result.success}")
        print(f"  Tests completed: {result.total_tests}")
        print(f"  Duration: {result.total_duration_ms:.0f}ms")


# ==============================================================================
# Exemple 2 : Cost Optimizer
# ==============================================================================

def example_cost_optimizer_basic():
    """Exemple basique de cost optimizer."""
    from cost_optimizer import (
        CostOptimizer,
        CostConfig,
        CostCategory,
        BudgetPeriod
    )

    print("\n=== Exemple 3: Cost Optimizer Basic ===\n")

    # Configuration
    config = CostConfig(
        cost_per_test=0.01,
        cost_per_proxy=0.001,
        cost_per_captcha=0.003,
        budget_daily=50.0,
        currency="EUR"
    )

    optimizer = CostOptimizer(config)

    # Simuler plusieurs tests
    for i in range(10):
        test_data = {
            "proxy_requests": 5,
            "browser_time_minutes": 2,
            "captcha_solves": 1 if i % 3 == 0 else 0
        }

        cost = optimizer.calculate_test_cost(test_data)

        optimizer.track_expense(
            amount=cost,
            category=CostCategory.PROXY,
            description=f"Test #{i+1}",
            test_id=f"test_{i:03d}"
        )

        # Enregistrer résultat
        optimizer.track_test_result(
            test_id=f"test_{i:03d}",
            success=i % 4 != 0,  # 75% success rate
            revenue=0.0
        )

    # Obtenir métriques
    metrics = optimizer.get_metrics()

    print(f"Total spent: {metrics.total_spent:.2f} {config.currency}")
    print(f"Tests run: {metrics.tests_run}")
    print(f"Cost per test: {metrics.cost_per_test:.4f} {config.currency}")
    print(f"Success rate: {metrics.successful_tests/metrics.tests_run:.1%}")
    print(f"Efficiency score: {metrics.efficiency_score:.0f}/100")

    # Vérifier budget
    spent, limit, over = optimizer.check_budget(BudgetPeriod.DAILY)
    print(f"\nBudget status: {spent:.2f}/{limit:.2f} {config.currency} ({spent/limit*100:.1f}%)")


def example_cost_optimizer_recommendations():
    """Exemple de recommandations d'optimisation."""
    from cost_optimizer import (
        CostOptimizer,
        CostConfig,
        CostCategory
    )

    print("\n=== Exemple 4: Cost Optimizer Recommendations ===\n")

    config = CostConfig(budget_daily=100.0)
    optimizer = CostOptimizer(config)

    # Simuler des dépenses élevées
    for i in range(50):
        optimizer.track_expense(
            amount=0.05,
            category=CostCategory.PROXY,
            description=f"Test {i}"
        )
        if i % 5 == 0:
            optimizer.track_expense(
                amount=0.02,
                category=CostCategory.API_CAPTCHA,
                description=f"CAPTCHA {i}"
            )

    # Obtenir recommandations
    recommendations = optimizer.get_optimization_recommendations(min_savings=0.5)

    print(f"Found {len(recommendations)} recommendations:\n")

    for i, rec in enumerate(recommendations, 1):
        print(f"{i}. {rec.title}")
        print(f"   Savings: {rec.potential_savings:.2f} EUR")
        print(f"   Priority: {'⭐' * rec.priority}/5")
        print(f"   Effort: {rec.implementation_effort}")
        print()


# ==============================================================================
# Exemple 3 : BIN Intelligence
# ==============================================================================

def example_bin_intelligence_basic():
    """Exemple basique de BIN intelligence."""
    from bin_intelligence import BINIntelligence

    print("\n=== Exemple 5: BIN Intelligence Basic ===\n")

    # Initialiser avec database
    bin_intel = BINIntelligence(database_path="bins.json")

    # Lookup BIN
    bins_to_test = ["411111", "424242", "540000"]

    for bin_number in bins_to_test:
        bin_meta = bin_intel.lookup_bin(bin_number)

        if bin_meta:
            print(f"\nBIN {bin_number}:")
            print(f"  Bank: {bin_meta.bank}")
            print(f"  Country: {bin_meta.country_name}")
            print(f"  Type: {bin_meta.type}")
            print(f"  Brand: {bin_meta.brand}")
            print(f"  Success rate: {bin_meta.success_rate:.1%}")
        else:
            print(f"\nBIN {bin_number}: Not found")


def example_bin_intelligence_enrichment():
    """Exemple d'enrichissement de carte."""
    from bin_intelligence import BINIntelligence

    print("\n=== Exemple 6: BIN Intelligence Enrichment ===\n")

    bin_intel = BINIntelligence(database_path="bins.json")

    # Carte basique
    card = {
        "number": "4111111111111111",
        "cvv": "123",
        "exp_month": "12",
        "exp_year": "2025"
    }

    print("Original card:", card)

    # Enrichir
    enriched = bin_intel.enrich_card_data(card)

    print("\nEnriched card:")
    print(f"  Number: {enriched['number']}")

    if 'bin_info' in enriched:
        print("  BIN info:")
        for key, value in enriched['bin_info'].items():
            print(f"    {key}: {value}")


def example_bin_intelligence_recommendations():
    """Exemple de recommandations de BINs."""
    from bin_intelligence import BINIntelligence

    print("\n=== Exemple 7: BIN Intelligence Recommendations ===\n")

    bin_intel = BINIntelligence(database_path="bins.json")

    # Top performing BINs
    top_bins = bin_intel.get_top_performing_bins(limit=5, min_tests=10)

    print("Top 5 performing BINs:")
    for i, bin_meta in enumerate(top_bins, 1):
        print(f"{i}. BIN {bin_meta.bin}: {bin_meta.success_rate:.0%} "
              f"({bin_meta.bank})")

    # BINs recommandés pour US Visa
    print("\nRecommended US Visa BINs:")
    recommended = bin_intel.get_recommended_bins(
        country="US",
        brand="visa",
        limit=3
    )

    for bin_meta in recommended:
        print(f"  {bin_meta.bin} - {bin_meta.bank} "
              f"({bin_meta.success_rate:.0%})")


# ==============================================================================
# Exemple 4 : Intégration complète
# ==============================================================================

def example_full_integration():
    """Exemple d'intégration complète des 3 modules."""
    from multi_site_parallel import (
        MultiSiteParallel,
        MultiSiteConfig,
        TestStrategy
    )
    from cost_optimizer import (
        CostOptimizer,
        CostConfig,
        CostCategory
    )
    from bin_intelligence import BINIntelligence

    print("\n=== Exemple 8: Full Integration ===\n")

    # Initialiser les 3 modules
    multi_site = MultiSiteParallel(MultiSiteConfig(
        strategy=TestStrategy.FASTEST,
        max_concurrent=3
    ))

    cost_optimizer = CostOptimizer(CostConfig(
        budget_daily=100.0,
        currency="EUR"
    ))

    bin_intel = BINIntelligence("bins.json")

    # Carte à tester
    card = {
        "number": "4111111111111111",
        "cvv": "123",
        "exp_month": "12",
        "exp_year": "2025"
    }

    sites = ["site1.com", "site2.com", "site3.com"]

    print("Starting integrated test workflow...\n")

    # 1. Enrichir avec BIN intelligence
    enriched = bin_intel.enrich_card_data(card)
    bin_number = card["number"][:6]

    print(f"1. Card enriched with BIN {bin_number}")
    if 'bin_info' in enriched:
        print(f"   Bank: {enriched['bin_info']['bank']}")
        print(f"   Success rate: {enriched['bin_info']['success_rate']:.0%}")

    # 2. Vérifier BIN analytics
    analytics = bin_intel.get_bin_analytics(bin_number)
    if analytics:
        print(f"\n2. BIN Analytics:")
        print(f"   Risk score: {analytics.risk_score}/100")
        print(f"   Recommended: {analytics.recommended_for_testing}")

    # 3. Test multi-sites
    def test_func(card, site):
        time.sleep(0.3)
        return {"status": "success", "response_code": 200}

    print(f"\n3. Testing on {len(sites)} sites in parallel...")
    result = multi_site.test_card_on_sites(enriched, sites, test_func)

    print(f"   Success: {result.success}")
    print(f"   Tests: {result.successful_tests}/{result.total_tests}")
    print(f"   Fastest site: {result.fastest_site}")

    # 4. Tracker coûts
    test_data = {
        "proxy_requests": len(sites) * 3,
        "browser_time_minutes": result.total_duration_ms / 60000,
        "captcha_solves": 0
    }

    cost = cost_optimizer.calculate_test_cost(test_data)
    cost_optimizer.track_expense(
        cost, CostCategory.PROXY, "Multi-site test"
    )

    print(f"\n4. Cost tracking:")
    print(f"   Test cost: {cost:.4f} EUR")

    # 5. Mettre à jour BIN intelligence
    bin_intel.update_success_rate(
        bin_number=bin_number,
        success=result.success,
        response_time_ms=result.avg_duration_ms
    )

    print(f"\n5. BIN intelligence updated")

    # 6. Obtenir métriques finales
    metrics = cost_optimizer.get_metrics()

    print(f"\n6. Final metrics:")
    print(f"   Total spent: {metrics.total_spent:.2f} EUR")
    print(f"   Efficiency: {metrics.efficiency_score:.0f}/100")

    print("\n✅ Workflow completed successfully!")


# ==============================================================================
# Main
# ==============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("EXAMPLES - Améliorations #7, #8, #9")
    print("=" * 70)

    try:
        # Multi-Site Parallel
        example_multi_site_basic()
        example_multi_site_strategies()

        # Cost Optimizer
        example_cost_optimizer_basic()
        example_cost_optimizer_recommendations()

        # BIN Intelligence
        example_bin_intelligence_basic()
        example_bin_intelligence_enrichment()
        example_bin_intelligence_recommendations()

        # Intégration complète
        example_full_integration()

        print("\n" + "=" * 70)
        print("ALL EXAMPLES COMPLETED SUCCESSFULLY!")
        print("=" * 70)

    except Exception as e:
        logger.error(f"Error in exception handler: {e}", exc_info=True)
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
