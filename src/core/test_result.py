#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests pour le pattern Result<T, E>.

Usage:
    python -m core.test_result
"""

import sys
from pathlib import Path

# Ajouter le parent au path pour les imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.result import Result, Ok, Err, wrap_exception, collect_results, partition_results
from core.exceptions import CheckoutError, ConfigurationError


def test_ok_basic():
    """Test basique de Ok."""
    result = Ok(42)
    assert result.is_ok() == True
    assert result.is_err() == False
    assert result.unwrap() == 42
    assert result.unwrap_or(0) == 42
    print("[OK] test_ok_basic")


def test_err_basic():
    """Test basique de Err."""
    error = "Something went wrong"
    result = Err(error)
    assert result.is_ok() == False
    assert result.is_err() == True
    assert result.unwrap_err() == error
    assert result.unwrap_or(42) == 42
    print("[OK] test_err_basic")


def test_map_ok():
    """Test de map() sur Ok."""
    result = Ok(5).map(lambda x: x * 2)
    assert result.is_ok()
    assert result.unwrap() == 10
    print("[OK] test_map_ok")


def test_map_err():
    """Test de map() sur Err (ne change rien)."""
    result = Err("error").map(lambda x: x * 2)
    assert result.is_err()
    assert result.unwrap_err() == "error"
    print("[OK] test_map_err")


def test_and_then_ok():
    """Test de and_then() avec chaînage Ok."""
    def add_one(x):
        return Ok(x + 1)
    
    def double(x):
        return Ok(x * 2)
    
    result = Ok(5).and_then(add_one).and_then(double)
    assert result.is_ok()
    assert result.unwrap() == 12  # (5 + 1) * 2
    print("[OK] test_and_then_ok")


def test_and_then_err():
    """Test de and_then() avec chaînage Err (arrête au premier Err)."""
    def add_one(x):
        return Ok(x + 1)
    
    def fail(x):
        return Err("Erreur")
    
    def double(x):
        return Ok(x * 2)
    
    result = Ok(5).and_then(add_one).and_then(fail).and_then(double)
    assert result.is_err()
    assert result.unwrap_err() == "Erreur"
    print("[OK] test_and_then_err")


def test_unwrap_or_else():
    """Test de unwrap_or_else()."""
    err_result = Err("error")
    value = err_result.unwrap_or_else(lambda e: 999)
    assert value == 999
    
    ok_result = Ok(42)
    value = ok_result.unwrap_or_else(lambda e: 999)
    assert value == 42
    print("[OK] test_unwrap_or_else")


def test_expect():
    """Test de expect()."""
    ok_result = Ok(42)
    assert ok_result.expect("Should not fail") == 42
    
    err_result = Err("error")
    try:
        err_result.expect("This should fail")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "This should fail" in str(e)
    print("[OK] test_expect")


def test_wrap_exception():
    """Test du décorateur wrap_exception."""
    @wrap_exception
    def divide(a: int, b: int) -> float:
        return a / b
    
    result = divide(10, 2)
    assert result.is_ok()
    assert result.unwrap() == 5.0
    
    result = divide(10, 0)
    assert result.is_err()
    assert isinstance(result.unwrap_err(), ZeroDivisionError)
    print("[OK] test_wrap_exception")


def test_collect_results():
    """Test de collect_results()."""
    results = [Ok(1), Ok(2), Ok(3)]
    collected = collect_results(results)
    assert collected.is_ok()
    assert collected.unwrap() == [1, 2, 3]
    
    results = [Ok(1), Err("e1"), Ok(3)]
    collected = collect_results(results)
    assert collected.is_err()
    assert collected.unwrap_err() == "e1"
    print("[OK] test_collect_results")


def test_partition_results():
    """Test de partition_results()."""
    results = [Ok(1), Err("e1"), Ok(2), Err("e2")]
    oks, errs = partition_results(results)
    assert oks == [1, 2]
    assert errs == ["e1", "e2"]
    print("[OK] test_partition_results")


def test_checkout_integration():
    """Test d'intégration avec CheckoutError."""
    def validate_url(url: str) -> Result[str, CheckoutError]:
        if not url.startswith("https://"):
            return Err(ConfigurationError(
                f"URL invalide: {url}",
                {"url": url}
            ))
        return Ok(url)
    
    result = validate_url("https://example.com")
    assert result.is_ok()
    assert result.unwrap() == "https://example.com"
    
    result = validate_url("http://example.com")
    assert result.is_err()
    assert isinstance(result.unwrap_err(), ConfigurationError)
    print("[OK] test_checkout_integration")


def test_pattern_matching():
    """Test du pattern matching (Python 3.10+)."""
    result = Ok(42)
    
    # Pattern matching par type
    match result:
        case Ok() if result.is_ok():
            assert result.unwrap() == 42
        case _:
            assert False, "Should be Ok"
    
    result = Err("error")
    match result:
        case Err() if result.is_err():
            assert result.unwrap_err() == "error"
        case _:
            assert False, "Should be Err"
    
    print("[OK] test_pattern_matching")


def run_all_tests():
    """Exécute tous les tests."""
    tests = [
        test_ok_basic,
        test_err_basic,
        test_map_ok,
        test_map_err,
        test_and_then_ok,
        test_and_then_err,
        test_unwrap_or_else,
        test_expect,
        test_wrap_exception,
        test_collect_results,
        test_partition_results,
        test_checkout_integration,
        test_pattern_matching,
    ]
    
    print(f"\n{'='*50}")
    print(f"Running {len(tests)} tests for Result<T, E> pattern")
    print(f"{'='*50}\n")
    
    for test in tests:
        try:
            test()
        except AssertionError as e:
            print(f"[FAIL] {test.__name__} FAILED: {e}")
            return False
        except Exception as e:
            print(f"[ERROR] {test.__name__} ERROR: {e}")
            return False
    
    print(f"\n{'='*50}")
    print(f"All {len(tests)} tests passed!")
    print(f"{'='*50}\n")
    return True


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
