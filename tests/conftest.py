"""Shared fixtures for Swiftfox test suite."""
import os
import sys
import json
import http.server
import threading
import pytest
from pathlib import Path
from unittest.mock import MagicMock

# Ensure src/ is on the path for imports
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ---------- HTML server for integration tests ----------

class _FixtureHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(FIXTURES_DIR), **kwargs)

    def log_message(self, format, *args):
        pass  # silence logs during tests


@pytest.fixture(scope="session")
def html_server():
    """Start a local HTTP server serving tests/fixtures/ HTML files.
    Returns the base URL (e.g. http://127.0.0.1:PORT).
    """
    server = http.server.HTTPServer(("127.0.0.1", 0), _FixtureHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{port}"
    server.shutdown()


# ---------- Mock Playwright Page ----------

@pytest.fixture
def mock_page():
    """Return a MagicMock mimicking a Playwright Page object."""
    page = MagicMock()
    page.url = "https://example.com/checkout"
    page.evaluate = MagicMock(return_value=None)
    page.locator = MagicMock(return_value=MagicMock())
    page.frame_locator = MagicMock(return_value=MagicMock())
    page.wait_for_selector = MagicMock()
    return page


# ---------- Mock Logger ----------

@pytest.fixture
def mock_logger():
    """Return a MagicMock mimicking the project Logger."""
    logger = MagicMock()
    logger.write = MagicMock()
    return logger


# ---------- Profile data ----------

@pytest.fixture
def mock_profile_data():
    """A realistic profile with identity + payment data."""
    return {
        "identity": {
            "first_name": "Jean",
            "last_name": "Dupont",
            "email": "jean.dupont@example.com",
            "phone": "+33612345678",
            "address": "12 Rue de la Paix",
            "city": "Paris",
            "zip": "75001",
            "country": "FR",
            "state": "",
            "site_passwords": {},
        },
        "payment": {
            "card_number": "4111111111111111",
            "card_expiry": "12/28",
            "card_cvv": "123",
            "card_holder": "Jean Dupont",
        },
    }


# ---------- Minimal site config ----------

@pytest.fixture
def mock_config():
    """A minimal valid site_config for testing."""
    return {
        "domains": ["example.com"],
        "phases_order": ["phase_1_info", "phase_2_payment"],
        "injection_phases": {
            "phase_1_info": ["email", "first_name", "last_name", "phone", "address"],
            "phase_2_payment": ["card_number", "card_expiry", "card_cvv"],
        },
        "selectors": {
            "email": {"selector": "#email", "interaction": "fill"},
            "first_name": {"selector": "#first_name", "interaction": "fill"},
            "last_name": {"selector": "#last_name", "interaction": "fill"},
            "phone": {"selector": "#phone", "interaction": "fill"},
            "address": {"selector": "#address", "interaction": "fill"},
            "card_number": {"selector": "#card_number", "interaction": "fill"},
            "card_expiry": {"selector": "#card_expiry", "interaction": "fill"},
            "card_cvv": {"selector": "#card_cvv", "interaction": "fill"},
        },
        "settings": {},
        "execution_settings": {"max_field_retries": 3},
        "engine_settings": {"timeouts": {}},
        "typing_behavior": {"delay_min_ms": 30, "delay_max_ms": 80},
    }


# ---------- Merged config ----------

@pytest.fixture
def mock_merged_config(mock_config):
    """A merged_config dict suitable for injection functions."""
    return {
        **mock_config,
        "_is_mobile": False,
        "typing_behavior": {"delay_min_ms": 30, "delay_max_ms": 80},
        "click_behavior": {
            "before_click_min_ms": 50, "before_click_max_ms": 150,
            "after_click_min_ms": 50, "after_click_max_ms": 150,
        },
        "global_settings": {},
    }


# ---------- Country codes ----------

@pytest.fixture
def country_codes():
    """A subset of country codes for testing."""
    return {
        "FR": "France",
        "US": "United States",
        "DE": "Germany",
        "GB": "United Kingdom",
        "TR": "Turkey",
        "ES": "Spain",
        "IT": "Italy",
    }
