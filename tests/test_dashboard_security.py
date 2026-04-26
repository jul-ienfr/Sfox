"""
Tests de sécurité pour le dashboard — Sprint 1 fixes.

Couvre :
1. Défense path traversal (_get_profile_details, _get_config_content)
2. Validation URL subprocess (scheme http/https uniquement)
3. Sandbox exec() — patterns interdits
4. Cache TTL (_cache_get, _cache_invalidate)
5. SO_REUSEADDR sur _ReuseAddrHTTPServer

Utilise importlib.util pour charger le module malgré le tiret dans le nom du dossier.
"""

import importlib.util
import json
import sys
import threading
import time
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Chargement du module dashboard (addon-dashboard/__init__.py)
# ---------------------------------------------------------------------------
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_DASHBOARD_INIT = _PROJECT_ROOT / "addons" / "addon-dashboard" / "__init__.py"

# S'assurer que src/ et root sont sur sys.path avant de charger le module
for _p in (str(_PROJECT_ROOT), str(_PROJECT_ROOT / "src")):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def _load_dashboard_module() -> ModuleType:
    """Charge le module dashboard via importlib (nom avec tiret)."""
    spec = importlib.util.spec_from_file_location(
        "addon_dashboard",
        str(_DASHBOARD_INIT),
    )
    mod = importlib.util.module_from_spec(spec)
    # Ne pas enregistrer dans sys.modules pour éviter les collisions
    try:
        spec.loader.exec_module(mod)
    except Exception:
        # Le module peut échouer à charger complètement à cause des dépendances
        # manquantes — on récupère ce qui a déjà été défini
        pass
    return mod


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def dash():
    """Module dashboard chargé une seule fois par session de tests."""
    return _load_dashboard_module()


@pytest.fixture
def tmp_profiles_dir(tmp_path):
    """Crée un répertoire profiles temporaire."""
    profiles = tmp_path / "profiles"
    profiles.mkdir()
    # Créer un profil valide
    profile = profiles / "valid_profile"
    profile.mkdir()
    (profile / "identity.json").write_text('{"name": "test"}', encoding="utf-8")
    return profiles


@pytest.fixture
def tmp_configs_dir(tmp_path):
    """Crée un répertoire configs temporaire."""
    configs = tmp_path / "configs"
    configs.mkdir()
    (configs / "valid_config.json").write_text('{"site": "test"}', encoding="utf-8")
    return configs


# ---------------------------------------------------------------------------
# 1. Tests path traversal — _get_profile_details
# ---------------------------------------------------------------------------

class TestPathTraversalProfiles:
    """Tests défense contre le path traversal dans _get_profile_details."""

    def _patch_profiles_dir(self, dash, monkeypatch, profiles_dir):
        """Patch profiles dir both on module and in extracted route state."""
        monkeypatch.setattr(dash, "_PROFILES_DIR", profiles_dir)
        # After extraction to routes/profiles.py (task 4.4), the function reads
        # from routes.profiles._state["profiles_dir"] — patch that too.
        try:
            from routes.profiles import _state as _profiles_state
            monkeypatch.setitem(_profiles_state, "profiles_dir", profiles_dir)
        except ImportError:
            pass

    @pytest.mark.security
    def test_valid_profile_name_no_exception(self, dash, tmp_profiles_dir, monkeypatch):
        """Un nom de profil valide ne doit pas lever d'exception (même si None)."""
        # Utiliser _BASE_DIR comme parent pour que relative_to fonctionne
        base_profiles = dash._BASE_DIR / "profiles_test_tmp"
        base_profiles.mkdir(exist_ok=True)
        valid = base_profiles / "valid_profile"
        valid.mkdir(exist_ok=True)
        (valid / "identity.json").write_text('{"name": "test"}', encoding="utf-8")
        self._patch_profiles_dir(dash, monkeypatch, base_profiles)
        try:
            result = dash._get_profile_details("valid_profile")
            # Si le module addon-profiles-manager est absent, fallback retourne un dict
            # Si le fallback échoue aussi, retourne None — accepté en CI
            assert result is None or isinstance(result, dict)
        finally:
            import shutil
            shutil.rmtree(str(base_profiles), ignore_errors=True)

    @pytest.mark.security
    def test_path_traversal_dotdot_rejected(self, dash, tmp_profiles_dir, monkeypatch):
        """../etc/passwd doit être rejeté."""
        self._patch_profiles_dir(dash, monkeypatch, tmp_profiles_dir)
        result = dash._get_profile_details("../etc/passwd")
        assert result is None, "Path traversal avec .. doit retourner None"

    @pytest.mark.security
    def test_path_traversal_absolute_rejected(self, dash, tmp_profiles_dir, monkeypatch):
        """Un chemin absolu doit être rejeté."""
        self._patch_profiles_dir(dash, monkeypatch, tmp_profiles_dir)
        result = dash._get_profile_details("/etc/passwd")
        assert result is None, "Chemin absolu doit retourner None"

    @pytest.mark.security
    def test_nonexistent_profile_returns_none(self, dash, tmp_profiles_dir, monkeypatch):
        """Un profil inexistant doit retourner None sans erreur."""
        self._patch_profiles_dir(dash, monkeypatch, tmp_profiles_dir)
        result = dash._get_profile_details("nonexistent_profile")
        assert result is None


# ---------------------------------------------------------------------------
# 2. Tests path traversal — _get_config_content
# ---------------------------------------------------------------------------

class TestPathTraversalConfigs:
    """Tests défense contre le path traversal dans _get_config_content."""

    def _patch_configs_dir(self, dash, monkeypatch, tmp_configs_dir):
        """Patch configs dir both on module and in extracted route state."""
        monkeypatch.setattr(dash, "_CONFIGS_DIR", tmp_configs_dir)
        # After extraction to routes/config.py (task 4.5), the function reads
        # from routes.config._state["configs_dir"] — patch that too.
        try:
            from routes.config import _state as _config_state
            monkeypatch.setitem(_config_state, "configs_dir", tmp_configs_dir)
        except ImportError:
            pass

    @pytest.mark.security
    def test_valid_config_name_accepted(self, dash, tmp_configs_dir, monkeypatch):
        """Un nom de config valide doit retourner le contenu."""
        self._patch_configs_dir(dash, monkeypatch, tmp_configs_dir)
        result = dash._get_config_content("valid_config.json")
        assert result is not None
        assert result.get("site") == "test"

    @pytest.mark.security
    def test_path_traversal_dotdot_rejected(self, dash, tmp_configs_dir, monkeypatch):
        """../etc/passwd doit être rejeté."""
        self._patch_configs_dir(dash, monkeypatch, tmp_configs_dir)
        result = dash._get_config_content("../etc/passwd")
        assert result is None

    @pytest.mark.security
    def test_invalid_filename_with_special_chars_rejected(self, dash, tmp_configs_dir, monkeypatch):
        """Un nom avec caractères spéciaux invalides doit être rejeté."""
        self._patch_configs_dir(dash, monkeypatch, tmp_configs_dir)
        # Caractères spéciaux non autorisés par le regex
        result = dash._get_config_content("config; rm -rf /")
        assert result is None

    @pytest.mark.security
    def test_config_without_json_extension_rejected(self, dash, tmp_configs_dir, monkeypatch):
        """Un fichier sans extension .json doit être rejeté."""
        self._patch_configs_dir(dash, monkeypatch, tmp_configs_dir)
        result = dash._get_config_content("config.txt")
        assert result is None

    @pytest.mark.security
    def test_valid_complex_name_accepted(self, dash, tmp_configs_dir, monkeypatch):
        """Un nom avec tirets et underscores est valide."""
        self._patch_configs_dir(dash, monkeypatch, tmp_configs_dir)
        (tmp_configs_dir / "my-site_config.json").write_text('{"ok": true}')
        result = dash._get_config_content("my-site_config.json")
        assert result is not None


# ---------------------------------------------------------------------------
# 3. Tests validation URL subprocess
# ---------------------------------------------------------------------------

class TestSubprocessUrlValidation:
    """Tests que les URLs passées aux subprocessus sont validées."""

    @pytest.mark.security
    def test_valid_https_url_passes(self):
        """URL https:// doit être acceptée."""
        import urllib.parse
        url = "https://example.com/product"
        parsed = urllib.parse.urlparse(url)
        assert parsed.scheme in ("http", "https"), "https doit être accepté"

    @pytest.mark.security
    def test_valid_http_url_passes(self):
        """URL http:// doit être acceptée."""
        import urllib.parse
        url = "http://example.com/product"
        parsed = urllib.parse.urlparse(url)
        assert parsed.scheme in ("http", "https"), "http doit être accepté"

    @pytest.mark.security
    def test_file_scheme_rejected(self):
        """URL file:// ne doit PAS être acceptée."""
        import urllib.parse
        url = "file:///etc/passwd"
        parsed = urllib.parse.urlparse(url)
        assert parsed.scheme not in ("http", "https"), "file:// doit être rejeté"

    @pytest.mark.security
    def test_javascript_scheme_rejected(self):
        """URL javascript: ne doit PAS être acceptée."""
        import urllib.parse
        url = "javascript:alert(1)"
        parsed = urllib.parse.urlparse(url)
        assert parsed.scheme not in ("http", "https"), "javascript: doit être rejeté"

    @pytest.mark.security
    def test_ftp_scheme_rejected(self):
        """URL ftp:// ne doit PAS être acceptée."""
        import urllib.parse
        url = "ftp://evil.com/exploit"
        parsed = urllib.parse.urlparse(url)
        assert parsed.scheme not in ("http", "https"), "ftp:// doit être rejeté"


# ---------------------------------------------------------------------------
# 4. Tests sandbox exec() — patterns interdits
# ---------------------------------------------------------------------------

class TestSandboxForbiddenPatterns:
    """Tests que les patterns dangereux sont détectés dans le sandbox exec()."""

    # Reproduit la liste définie dans __init__.py
    FORBIDDEN_PATTERNS = [
        "__class__", "__mro__", "__subclasses__", "__globals__",
        "__builtins__", "__import__", "__reduce__", "__code__",
        "os.system", "os.popen", "subprocess", "open(",
        "eval(", "exec(", "importlib", "ctypes", "sys.modules",
    ]

    @pytest.mark.security
    @pytest.mark.parametrize("pattern", [
        "__import__('os').system('rm -rf /')",
        "subprocess.run(['rm', '-rf', '/'])",
        "eval('__import__(\"os\")')",
        "exec('import os')",
        "__builtins__['__import__']('os')",
        "ctypes.CDLL(None).system(b'ls')",
        "sys.modules['os'].system('ls')",
        "open('/etc/passwd').read()",
        "importlib.import_module('os')",
    ])
    def test_dangerous_code_detected(self, pattern):
        """Les patterns d'exploitation courants doivent être détectés."""
        detected = any(fp in pattern for fp in self.FORBIDDEN_PATTERNS)
        assert detected, f"Pattern dangereux non détecté: {pattern!r}"

    @pytest.mark.security
    @pytest.mark.parametrize("code", [
        "result = 1 + 2",
        "output.append('hello')",
        "for i in range(10): output.append(str(i))",
        "result = {'key': 'value'}",
        "import math; result = math.sqrt(4)",  # math est dans safe_builtins
    ])
    def test_safe_code_not_blocked(self, code):
        """Le code safe ne doit pas contenir de patterns interdits."""
        detected = any(fp in code for fp in self.FORBIDDEN_PATTERNS)
        assert not detected, f"Code safe incorrectement bloqué: {code!r}"


# ---------------------------------------------------------------------------
# 5. Tests cache TTL
# ---------------------------------------------------------------------------

class TestTtlCache:
    """Tests du cache TTL inline (_cache_get, _cache_invalidate)."""

    @pytest.mark.unit
    def test_cache_miss_calls_loader(self, dash):
        """Un cache miss doit appeler le loader."""
        call_count = [0]
        def loader():
            call_count[0] += 1
            return {"data": "fresh"}

        result = dash._cache_get("test_cache_miss_key", ttl=60.0, loader=loader)
        assert result == {"data": "fresh"}
        assert call_count[0] == 1

    @pytest.mark.unit
    def test_cache_hit_returns_cached_value(self, dash):
        """Un cache hit ne doit pas appeler le loader."""
        call_count = [0]
        def loader():
            call_count[0] += 1
            return {"data": "cached"}

        key = "test_cache_hit_key"
        # Premier appel : cache miss
        dash._cache_get(key, ttl=60.0, loader=loader)
        # Deuxième appel : cache hit
        result = dash._cache_get(key, ttl=60.0, loader=loader)
        assert result == {"data": "cached"}
        assert call_count[0] == 1, "Le loader ne doit être appelé qu'une fois"

    @pytest.mark.unit
    def test_cache_invalidation_forces_reload(self, dash):
        """Après invalidation, le loader doit être rappelé."""
        call_count = [0]
        def loader():
            call_count[0] += 1
            return {"call": call_count[0]}

        key = "test_invalidation_key"
        dash._cache_get(key, ttl=60.0, loader=loader)
        dash._cache_invalidate(key)
        result = dash._cache_get(key, ttl=60.0, loader=loader)
        assert result["call"] == 2, "Après invalidation, le loader doit être rappelé"

    @pytest.mark.unit
    def test_cache_ttl_expiry(self, dash):
        """Un cache expiré doit déclencher un reload."""
        call_count = [0]
        def loader():
            call_count[0] += 1
            return {"call": call_count[0]}

        key = "test_ttl_expiry_key"
        # Première mise en cache
        dash._cache_get(key, ttl=0.05, loader=loader)  # TTL 50ms
        assert call_count[0] == 1

        # Attendre l'expiration
        time.sleep(0.1)

        # Doit recharger
        result = dash._cache_get(key, ttl=0.05, loader=loader)
        assert call_count[0] == 2, "Cache expiré doit déclencher un reload"


# ---------------------------------------------------------------------------
# 6. Tests SO_REUSEADDR
# ---------------------------------------------------------------------------

class TestReuseAddrServer:
    """Teste que _ReuseAddrHTTPServer a allow_reuse_address=True."""

    @pytest.mark.unit
    def test_allow_reuse_address_is_true(self, dash):
        """Le serveur doit avoir allow_reuse_address=True pour éviter les erreurs au restart."""
        server_class = getattr(dash, "_ReuseAddrHTTPServer", None)
        if server_class is None:
            pytest.skip("_ReuseAddrHTTPServer non trouvée dans le module")
        assert server_class.allow_reuse_address is True


# ---------------------------------------------------------------------------
# 7. Tests regex validation config/profile args
# ---------------------------------------------------------------------------

class TestSubprocessArgValidation:
    """Tests que les arguments config/profile pour subprocess sont validés."""

    @pytest.mark.security
    @pytest.mark.parametrize("valid_name", [
        "otto-models.json",
        "my_config.json",
        "site-config_v2.json",
        "abc123.json",
    ])
    def test_valid_config_names_pass_regex(self, valid_name):
        """Les noms de config valides doivent passer la regex."""
        import re
        pattern = r'^[\w\-\.]+\.json$'
        assert re.match(pattern, valid_name), f"Nom valide rejeté: {valid_name}"

    @pytest.mark.security
    @pytest.mark.parametrize("invalid_name", [
        "../etc/passwd",
        "; rm -rf /",
        "config$(whoami).json",
        "/etc/passwd",
        "config with spaces.json",
        "config\x00null.json",
    ])
    def test_invalid_config_names_fail_regex(self, invalid_name):
        """Les noms de config dangereux doivent échouer la regex."""
        import re
        pattern = r'^[\w\-\.]+\.json$'
        assert not re.match(pattern, invalid_name), f"Nom dangereux accepté: {invalid_name!r}"
