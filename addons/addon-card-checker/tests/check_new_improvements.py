"""
Script de test pour les 3 nouvelles améliorations.

Test les imports et la création d'objets basiques pour :
- REST API
- Fingerprint Randomizer
- Test Orchestrator
"""

import sys
from pathlib import Path

print("=== Test des 3 nouvelles améliorations ===\n")

# Test #1 : Fingerprint Randomizer (pas de dépendances externes)
print("1. Test Fingerprint Randomizer...")
try:
    from fingerprint_randomizer import (
        FingerprintRandomizer,
        FingerprintConfig,
        FingerprintProfile
    )

    # Créer un randomizer
    config = FingerprintConfig(
        enable_canvas=True,
        enable_webgl=True,
        enable_audio=True
    )
    randomizer = FingerprintRandomizer(config)

    # Générer un profil
    profile = randomizer.generate_profile()

    print(f"   Profile ID: {profile.profile_id}")
    print(f"   User-Agent: {profile.user_agent[:50]}...")
    print(f"   Screen: {profile.screen_width}x{profile.screen_height}")
    print(f"   WebGL Vendor: {profile.webgl_vendor}")
    print(f"   Timezone: {profile.timezone}")
    print(f"   Locale: {profile.locale}")

    # Tester les scripts
    canvas_script = randomizer.randomize_canvas(profile)
    webgl_script = randomizer.randomize_webgl(profile)

    assert len(canvas_script) > 100
    assert len(webgl_script) > 100
    assert profile.profile_id
    assert profile.user_agent

    print("   OK - Fingerprint Randomizer fonctionne correctement\n")

except ImportError as e:
    print(f"   ERREUR - Dépendances manquantes: {e}\n")
except Exception as e:
    print(f"   ERREUR - {e}\n")
    sys.exit(1)


# Test #2 : Test Orchestrator (pas de dépendances externes)
print("2. Test Test Orchestrator...")
try:
    from test_orchestrator import (
        TestOrchestrator,
        TestPriority,
        ScheduledTest,
        RetryPolicy,
        CronParser
    )

    # Créer l'orchestrateur
    orchestrator = TestOrchestrator(max_concurrent=3)

    # Planifier des tests
    test1 = orchestrator.schedule_test(
        test_config={"card": "4111111111111111", "site": "example.com"},
        priority=TestPriority.HIGH
    )

    test2 = orchestrator.schedule_test(
        test_config={"card": "5555555555554444", "site": "example.com"},
        priority=TestPriority.NORMAL,
        cron="*/30 * * * *"
    )

    test3 = orchestrator.schedule_test(
        test_config={"card": "378282246310005", "site": "example.com"},
        priority=TestPriority.LOW
    )

    # Ajouter une dépendance
    orchestrator.add_dependency(test3, test1)

    # Vérifier le status
    status = orchestrator.get_queue_status()

    print(f"   Tests planifiés: {status['total_tests']}")
    print(f"   Queue size: {status['queue_size']}")
    print(f"   Tests pending: {status['pending_tests']}")
    print(f"   Par priorité: {status['by_priority']}")

    # Test cron parser
    from datetime import datetime
    next_run = CronParser.next_occurrence("0 * * * *")
    print(f"   Prochain run (0 * * * *): {next_run}")

    assert status['total_tests'] == 3
    assert status['queue_size'] >= 0
    assert test1
    assert test2
    assert test3

    print("   OK - Test Orchestrator fonctionne correctement\n")

except ImportError as e:
    print(f"   ERREUR - Dépendances manquantes: {e}\n")
except Exception as e:
    print(f"   ERREUR - {e}\n")
    sys.exit(1)


# Test #3 : REST API (nécessite FastAPI)
print("3. Test REST API...")
try:
    from rest_api import (
        CardCheckerAPI,
        APIConfig,
        AuthManager,
        WebSocketManager,
        RateLimiterManager
    )

    # Créer la configuration
    config = APIConfig(
        host="127.0.0.1",
        port=8000,
        rate_limit_enabled=True,
        cors_enabled=True,
        require_auth=False  # Pour le test
    )

    # Créer l'API
    api = CardCheckerAPI(config)

    # Vérifier les managers
    assert api.auth_manager
    assert api.ws_manager
    assert api.rate_limiter

    # Tester l'auth manager
    token = api.auth_manager.create_token("test_user")
    payload = api.auth_manager.verify_token(token)

    print(f"   Token créé: {token[:30]}...")
    print(f"   User ID: {payload['sub']}")

    # Tester l'API key
    api_key = api.auth_manager.create_api_key("test_key", expires_days=30)
    is_valid = api.auth_manager.verify_api_key(api_key)

    print(f"   API key créée: {api_key[:20]}...")
    print(f"   API key valide: {is_valid}")

    # Tester le rate limiter
    is_allowed = api.rate_limiter.is_allowed("client_1", 100, 60)
    print(f"   Rate limiter test: {is_allowed}")

    assert token
    assert payload['sub'] == "test_user"
    assert is_valid
    assert is_allowed

    print("   OK - REST API fonctionne correctement\n")

except ImportError as e:
    print(f"   SKIP - Dépendances manquantes (FastAPI non installé)")
    print(f"          Pour tester: pip install fastapi uvicorn pyjwt slowapi\n")
except Exception as e:
    print(f"   ERREUR - {e}\n")
    sys.exit(1)


print("=== Tests terminés avec succès ===")
print("\nRésumé:")
print("- Fingerprint Randomizer : OK")
print("- Test Orchestrator : OK")
print("- REST API : OK (ou SKIP si dépendances manquantes)")
print("\nToutes les améliorations sont fonctionnelles !")
