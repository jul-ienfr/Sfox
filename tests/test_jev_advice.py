#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests unitaires pour jev_advice.py (second avis JEV / SystemOne, opt-in).

À lancer depuis la racine du projet : python -m unittest discover -s tests -p test_*.py
Convention miroir de test_core_modules.py : sys.path sur src, imports locaux
dans chaque test, skipTest si module manquant.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))


class TestValidateQuestions(unittest.TestCase):
    """Validation locale du payload (évite les 400/422 avant appel)."""

    @classmethod
    def setUpClass(cls):
        try:
            from jev_advice import JevApiError, validate_questions
            cls.JevApiError = JevApiError
            cls.validate_questions = staticmethod(validate_questions)
        except ImportError as e:
            raise unittest.SkipTest(f"jev_advice indisponible: {e}")

    def test_valid_noul(self):
        self.validate_questions({"go": {"type": "noul", "instructions": "go?"}})

    def test_valid_choice(self):
        self.validate_questions({
            "tier": {"type": "choice", "instructions": "tier?",
                     "criteria": {"fast": "m", "balanced": "b", "deep": "d"}},
        })

    def test_valid_score(self):
        self.validate_questions({
            "effort": {"type": "score", "instructions": "effort?",
                       "criteria": ["almost none", "some", "a lot"]},
        })

    def test_empty_rejected(self):
        with self.assertRaises(self.JevApiError):
            self.validate_questions({})

    def test_unknown_type_rejected(self):
        with self.assertRaises(self.JevApiError):
            self.validate_questions({"q": {"type": "chat", "instructions": "x"}})

    def test_missing_instructions_rejected(self):
        with self.assertRaises(self.JevApiError):
            self.validate_questions({"q": {"type": "noul"}})

    def test_choice_criteria_must_be_dict(self):
        with self.assertRaises(self.JevApiError):
            self.validate_questions({"q": {"type": "choice", "instructions": "x", "criteria": "bad"}})

    def test_score_criteria_must_be_list(self):
        with self.assertRaises(self.JevApiError):
            self.validate_questions({"q": {"type": "score", "instructions": "x", "criteria": {"a": "b"}}})


class TestBuildErrorStateText(unittest.TestCase):
    """State texte pur, sans PII (pas d'URL, pas de HTML)."""

    @classmethod
    def setUpClass(cls):
        try:
            from jev_advice import build_error_state_text
            cls.build_error_state_text = staticmethod(build_error_state_text)
        except ImportError as e:
            raise unittest.SkipTest(f"jev_advice indisponible: {e}")

    def test_contains_classification(self):
        text = self.build_error_state_text("timeout", "phase_3", "email", "timed out", 1, 3)
        self.assertIn("timeout", text)
        self.assertIn("phase_3", text)
        self.assertIn("1/3", text)

    def test_truncates_long_message(self):
        text = self.build_error_state_text("unknown", "p", "s", "x" * 1000, 1, 3)
        self.assertLessEqual(len(text), 600)


class TestBuildJevErrorRoutePayload(unittest.TestCase):
    """Payload pur : mock client OK + échec fail-open."""

    @classmethod
    def setUpClass(cls):
        try:
            from jev_advice import JevApiError, build_jev_error_route_payload
            cls.JevApiError = JevApiError
            cls.build = staticmethod(build_jev_error_route_payload)
        except ImportError as e:
            raise unittest.SkipTest(f"jev_advice indisponible: {e}")

    class FakeClient:
        def __init__(self, model="jev-1.13-free", base_url="http://x"):
            self.model = model
            self.base_url = base_url
        def evaluate(self, state, questions):
            return {
                "model": self.model,
                "answers": {"route": {"type": "choice", "choice": "retry",
                                      "confidence": 0.9,
                                      "probabilities": {"retry": 0.9, "skip": 0.1}}},
                "usage": {"input_tokens": 100, "output_tokens": 5},
                "cost": 0,
            }

    class FailingClient:
        model = "jev-1.13-free"
        base_url = "http://x"
        def evaluate(self, state, questions):
            from jev_advice import JevApiError
            raise JevApiError("jev_pool_unavailable: free pool intermittent")

    def test_ok_payload(self):
        payload = self.build("some state", client=self.FakeClient())
        self.assertEqual(payload["status"], "ok")
        self.assertEqual(payload["route"]["choice"], "retry")
        self.assertEqual(payload["route"]["confidence"], 0.9)

    def test_fail_open_on_jev_error(self):
        payload = self.build("some state", client=self.FailingClient())
        self.assertEqual(payload["status"], "error")
        self.assertIn("jev_pool_unavailable", payload["error"])


class TestIsJevEnabled(unittest.TestCase):
    """OFF par défaut : byte-identical sans opt-in."""

    @classmethod
    def setUpClass(cls):
        try:
            from jev_advice import is_jev_enabled
            cls.is_jev_enabled = staticmethod(is_jev_enabled)
        except ImportError as e:
            raise unittest.SkipTest(f"jev_advice indisponible: {e}")

    def test_off_by_default(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SFOX_JEV", None)
            self.assertFalse(self.is_jev_enabled({}))
            self.assertFalse(self.is_jev_enabled(None))

    def test_on_via_env(self):
        with patch.dict(os.environ, {"SFOX_JEV": "1"}):
            self.assertTrue(self.is_jev_enabled({}))

    def test_on_via_config(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SFOX_JEV", None)
            self.assertTrue(self.is_jev_enabled({"jev": {"enabled": True}}))


class TestErrorHandlerJevHook(unittest.TestCase):
    """Baseline souveraine : OFF → action inchangée et aucun avis enregistré."""

    @classmethod
    def setUpClass(cls):
        try:
            from checkout.error_handler import ErrorAction, ErrorHandler
            cls.ErrorAction = ErrorAction
            cls.ErrorHandler = ErrorHandler
        except ImportError as e:
            raise unittest.SkipTest(f"error_handler indisponible: {e}")

    def test_off_by_default_byte_identical(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SFOX_JEV", None)
            h = self.ErrorHandler(logger=None, config={})
            action = h.handle_error("some timeout error", phase="p1", step="email")
            self.assertEqual(action, self.ErrorAction.RETRY)
            self.assertEqual(len(h.error_history), 1)
            self.assertNotIn("jev_advice", h.error_history[0].context_data)

    def test_fatal_scope_none(self):
        # 'checkout' classifié fatal → STOP, jamais questionner le paiement irréversible.
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("SFOX_JEV", None)
            h = self.ErrorHandler(logger=None, config={})
            action = h.handle_error("fatal crash", phase="payment", step="submit")
            self.assertEqual(action, self.ErrorAction.STOP)


if __name__ == "__main__":
    unittest.main()
