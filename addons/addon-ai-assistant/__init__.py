#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on AI Assistant : intégration LLM multi-provider pour Swiftfox.

Providers supportés : Anthropic, OpenAI, Gemini, Mistral, Groq, OpenRouter, Ollama, Custom.
Fonctionnalités : analyse post-recording, assistance hybrid checkout, chat dashboard,
                  review config, feedback loop, consensus multi-provider, vision mode.
"""

import json
import logging
import os
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from addons.common import (
    ConfigManager,
    get_addon_paths,
    load_json_file,
    save_json_file,
    setup_logger,
)

# ---------------------------------------------------------------------------
# Paths & logger
# ---------------------------------------------------------------------------
_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_ANALYSES_DIR = _DATA_DIR / "ai_analyses"
_logger = setup_logger("addon-ai-assistant")

# ---------------------------------------------------------------------------
# SDK availability detection
# ---------------------------------------------------------------------------
_available_sdks: Dict[str, bool] = {}

def _detect_sdks() -> Dict[str, bool]:
    sdks = {}
    try:
        import anthropic  # noqa: F401
        sdks["anthropic"] = True
    except ImportError:
        sdks["anthropic"] = False
    try:
        import openai  # noqa: F401
        sdks["openai"] = True
    except ImportError:
        sdks["openai"] = False
    try:
        import google.genai  # noqa: F401
        sdks["gemini"] = True
    except ImportError:
        sdks["gemini"] = False
    return sdks

_available_sdks = _detect_sdks()

# Providers that rely on the openai SDK or HTTP direct (no dedicated SDK needed)
_OPENAI_COMPAT_PROVIDERS = {"openai", "mistral", "groq", "openrouter", "ollama", "custom"}

# ---------------------------------------------------------------------------
# Default configuration
# ---------------------------------------------------------------------------
_DEFAULT_CONFIG: Dict[str, Any] = {
    "default_provider": "anthropic",
    "task_providers": {
        "analyze_session": None,
        "suggest_fix": None,
        "review_config": None,
        "chat": None,
    },
    "providers": {
        "anthropic": {
            "api_key": "",
            "setup_token": "",
            "model": "claude-sonnet-4-5-20250929",
            "max_tokens": 4096,
        },
        "openai": {
            "api_key": "",
            "model": "gpt-4o",
            "max_tokens": 4096,
        },
        "gemini": {
            "api_key": "",
            "model": "gemini-2.0-flash",
            "max_tokens": 4096,
        },
        "mistral": {
            "api_key": "",
            "model": "mistral-large-latest",
            "max_tokens": 4096,
        },
        "groq": {
            "api_key": "",
            "model": "llama-3.3-70b-versatile",
            "max_tokens": 4096,
        },
        "openrouter": {
            "api_key": "",
            "model": "auto",
            "max_tokens": 4096,
        },
        "ollama": {
            "base_url": "http://localhost:11434",
            "model": "llama3",
            "max_tokens": 4096,
        },
        "custom": {
            "base_url": "",
            "api_key": "",
            "model": "",
            "max_tokens": 4096,
            "auth_type": "openai",
            "headers": {},
        },
    },
    "temperature": 0.3,
    "auto_analyze_sessions": True,
    "auto_assist_hybrid": True,
    "optimizations": {
        "prompt_caching": True,
        "response_cache_ttl_min": 60,
        "streaming_chat": True,
        "auto_downgrade_model": True,
        "context_compression": True,
        "vision_mode": "auto",
        "feedback_loop": True,
        "consensus_mode": False,
        "consensus_providers": [],
        "batch_api": True,
        "rate_limit_buffer_pct": 20,
        "retry_fallback_providers": [],
    },
    "usage": {
        "total_calls": 0,
        "total_input_tokens": 0,
        "total_output_tokens": 0,
    },
}

# ---------------------------------------------------------------------------
# Config manager (singleton)
# ---------------------------------------------------------------------------
_config_path = _DATA_DIR / "addon_ai_assistant_config.json"
_config = ConfigManager(config_path=_config_path, defaults=_DEFAULT_CONFIG, logger=_logger)

# ---------------------------------------------------------------------------
# Environment variable names per provider
# ---------------------------------------------------------------------------
_ENV_VARS: Dict[str, str] = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GOOGLE_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "groq": "GROQ_API_KEY",
    "openrouter": "OPENROUTER_API_KEY",
}

# ---------------------------------------------------------------------------
# Credential resolution
# ---------------------------------------------------------------------------

def _get_credential(provider: str) -> Optional[Tuple[str, str]]:
    """
    Resolve credential for *provider*.

    Returns ``(type, value)`` where *type* is one of
    ``"env"``, ``"api_key"``, ``"setup_token"`` — or ``None`` if nothing found.
    """
    # 1) Environment variable
    env_var = _ENV_VARS.get(provider)
    if env_var:
        val = os.environ.get(env_var, "").strip()
        if val:
            return ("env", val)

    providers_cfg = _config.get("providers", {})
    pcfg = providers_cfg.get(provider, {})

    # 2) Config api_key
    api_key = pcfg.get("api_key", "").strip()
    if api_key:
        return ("api_key", api_key)

    # 3) Anthropic-specific: setup_token from config
    if provider == "anthropic":
        setup_token = pcfg.get("setup_token", "").strip()
        if setup_token:
            return ("setup_token", setup_token)

    # 4) Ollama needs no auth
    if provider == "ollama":
        return ("none", "")

    # 5) Custom: may need no auth
# 5) Custom: l'API Key est optionnelle même pour openai/anthropic
    if provider == "custom":
        auth_type = pcfg.get("auth_type", "openai")
        return (auth_type if auth_type != "none" else "none", "")

    return None


def _get_provider_for_task(task: str) -> str:
    """Return the provider name for *task*, falling back to default_provider."""
    task_providers = _config.get("task_providers", {})
    provider = task_providers.get(task)
    if provider and _provider_is_ready(provider):
        return provider
    return _config.get("default_provider", "anthropic")


def _provider_has_sdk(provider: str) -> bool:
    """Check if the SDK for *provider* is installed."""
    if provider in _OPENAI_COMPAT_PROVIDERS:
        # These work with openai SDK OR http direct — always available
        return True
    return _available_sdks.get(provider, False)


def _provider_is_ready(provider: str) -> bool:
    """Check if *provider* has its SDK AND a valid credential."""
    if not _provider_has_sdk(provider):
        return False
    cred = _get_credential(provider)
    return cred is not None


def _is_available() -> bool:
    """True if at least one provider is fully ready (SDK + credential)."""
    all_providers = list(_DEFAULT_CONFIG["providers"].keys())
    return any(_provider_is_ready(p) for p in all_providers)


def get_config() -> Dict[str, Any]:
    """Return the current config (keys unmasked for frontend display)."""
    cfg = json.loads(json.dumps(_config.config))
    return cfg


def update_config(updates: Dict[str, Any]) -> Dict[str, Any]:
    """Merge *updates* into the config and save."""
    # Deep-merge providers
    if "providers" in updates:
        current_providers = _config.get("providers", {})
        for pname, pcfg in updates["providers"].items():
            if pname in current_providers:
                current_providers[pname].update(pcfg)
            else:
                current_providers[pname] = pcfg
        _config.set("providers", current_providers)
        del updates["providers"]

    if "optimizations" in updates:
        current_opts = _config.get("optimizations", {})
        current_opts.update(updates["optimizations"])
        _config.set("optimizations", current_opts)
        del updates["optimizations"]

    if "usage" in updates:
        del updates["usage"]  # Read-only

    for k, v in updates.items():
        _config.set(k, v)

    _config.save()
    # Invalidate engine caches
    try:
        from addons.common import load_json_file  # noqa: F811
        engine = _get_engine()
        if engine and hasattr(engine, "_clear_caches"):
            engine._clear_caches()
    except Exception:
        pass
    return get_config()


def get_status() -> Dict[str, Any]:
    """Return addon status for the dashboard."""
    providers_status = {}
    all_providers = list(_DEFAULT_CONFIG["providers"].keys())
    for pname in all_providers:
        providers_status[pname] = {
            "sdk_installed": _provider_has_sdk(pname),
            "has_credential": _get_credential(pname) is not None,
            "model": _config.get("providers", {}).get(pname, {}).get("model", ""),
            "ready": _provider_is_ready(pname),
        }
    return {
        "available": _is_available(),
        "active_provider": _config.get("default_provider", "anthropic"),
        "providers_status": providers_status,
        "sdks": _available_sdks.copy(),
        "auto_analyze_sessions": _config.get("auto_analyze_sessions", True),
        "auto_assist_hybrid": _config.get("auto_assist_hybrid", True),
    }


def ai_check_status() -> Optional[Dict[str, Any]]:
    """Quick check if AI is available. Returns status dict or None."""
    if not _is_available():
        return None
    return {"available": True, "provider": _config.get("default_provider", "anthropic")}


def get_usage() -> Dict[str, Any]:
    """Return usage statistics with per-provider/model breakdown."""
    engine = _get_engine()
    if engine and hasattr(engine, "get_usage_stats"):
        return engine.get_usage_stats(_config.config)
    usage = _config.get("usage", {})
    return {
        "total_calls": usage.get("total_calls", 0),
        "total_input_tokens": usage.get("total_input_tokens", 0),
        "total_output_tokens": usage.get("total_output_tokens", 0),
        "by_provider": usage.get("by_provider", {}),
    }


# ---------------------------------------------------------------------------
# Engine accessor (lazy import to avoid circular deps)
# ---------------------------------------------------------------------------
_engine_module = None

def _get_engine():
    """Lazy-import llm_engine module."""
    global _engine_module
    if _engine_module is None:
        try:
            from addons import __path__ as _  # noqa: F401
        except Exception:
            pass
        import importlib.util
        engine_path = _ADDON_DIR / "llm_engine.py"
        if engine_path.exists():
            spec = importlib.util.spec_from_file_location(
                "addon_ai_assistant_llm_engine", engine_path
            )
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _engine_module = mod
    return _engine_module


# ---------------------------------------------------------------------------
# Thread pool for async hook work
# ---------------------------------------------------------------------------
_executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="ai-assist")


def _increment_usage(input_tokens: int = 0, output_tokens: int = 0):
    """Thread-safe usage counter increment."""
    usage = _config.get("usage", {})
    usage["total_calls"] = usage.get("total_calls", 0) + 1
    usage["total_input_tokens"] = usage.get("total_input_tokens", 0) + input_tokens
    usage["total_output_tokens"] = usage.get("total_output_tokens", 0) + output_tokens
    _config.set("usage", usage)
    try:
        _config.save()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Hook callbacks
# ---------------------------------------------------------------------------

def _on_session_recorded(**kwargs):
    """Analyse a recorded session in background if auto_analyze is on."""
    if not _config.get("auto_analyze_sessions", True):
        return
    if not _is_available():
        return
    session_data = kwargs.get("session_data")
    if not session_data:
        return
    _executor.submit(_analyze_session_async, session_data)


def _analyze_session_async(session_data: Any):
    """Run session analysis in a worker thread."""
    try:
        engine = _get_engine()
        if not engine:
            return
        result = engine.analyze_session(session_data, _config.config)
        if result:
            _ANALYSES_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            site = ""
            if isinstance(session_data, dict):
                site = session_data.get("site", session_data.get("start_url", ""))
            fname = f"{ts}_{site[:30].replace('/', '_')}.json" if site else f"{ts}.json"
            save_json_file(
                _ANALYSES_DIR / fname,
                {"timestamp": ts, "site": site, "analysis": result},
                _logger,
            )
            _logger.info(f"[ai-assistant] Session analysée: {fname}")
    except Exception:
        _logger.warning(f"[ai-assistant] Erreur analyse session: {traceback.format_exc()}")


def _on_step_failure(**kwargs):
    """Suggest a fix when a checkout step fails (non-blocking, 10s timeout)."""
    if not _config.get("auto_assist_hybrid", True):
        return
    if not _is_available():
        return

    step_name = kwargs.get("step_name", "")
    phase = kwargs.get("phase", "")
    diagnostic = kwargs.get("diagnostic", {})
    candidates = kwargs.get("candidates", [])
    dom_snippet = kwargs.get("dom_snippet", "")
    config_excerpt = kwargs.get("config_excerpt", {})
    page = kwargs.get("page")
    logger = kwargs.get("logger", _logger)

    def _do_suggest():
        try:
            engine = _get_engine()
            if not engine:
                return
            # Vision: capture screenshot if available and enabled
            screenshot_b64 = None
            vision_mode = _config.get("optimizations", {}).get("vision_mode", "auto")
            if vision_mode != "never" and page:
                try:
                    screenshot_bytes = page.screenshot(type="png")
                    import base64
                    screenshot_b64 = base64.b64encode(screenshot_bytes).decode("ascii")
                except Exception:
                    pass

            result = engine.suggest_fix(
                step_name=step_name,
                phase=phase,
                diagnostic=diagnostic,
                candidates=candidates,
                dom_snippet=dom_snippet,
                config_excerpt=config_excerpt,
                config=_config.config,
                screenshot_b64=screenshot_b64,
            )
            if result:
                logger.info(
                    f"[ai-assistant] Suggestion pour {step_name}: "
                    f"{result.get('suggestion', '')} "
                    f"(confiance: {result.get('confidence', 'N/A')})"
                )
                # Record feedback placeholder (accepted later if user retries)
                _store_pending_suggestion(step_name, phase, result)
        except Exception:
            logger.debug(f"[ai-assistant] Erreur suggest_fix: {traceback.format_exc()}")

    try:
        future = _executor.submit(_do_suggest)
        future.result(timeout=10)
    except FuturesTimeoutError:
        _logger.debug("[ai-assistant] suggest_fix timeout (10s), checkout continues")
    except Exception:
        pass


def _store_pending_suggestion(step_name: str, phase: str, result: Dict):
    """Store suggestion for later feedback recording."""
    pending_path = _DATA_DIR / "ai_pending_suggestions.json"
    pending = load_json_file(pending_path, [], _logger) or []
    pending.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "step_name": step_name,
        "phase": phase,
        "suggestion": result,
    })
    # Keep last 50
    if len(pending) > 50:
        pending = pending[-50:]
    save_json_file(pending_path, pending, _logger)


def _on_config_generated(**kwargs):
    """Review a generated config in background."""
    if not _is_available():
        return
    config_data = kwargs.get("config")
    if not config_data:
        return
    _executor.submit(_review_config_async, config_data)


def _review_config_async(config_data: Any):
    """Run config review in a worker thread."""
    try:
        engine = _get_engine()
        if not engine:
            return
        result = engine.review_config(config_data, _config.config)
        if result:
            _logger.info(
                f"[ai-assistant] Config review: score={result.get('score', 'N/A')}, "
                f"issues={len(result.get('issues', []))}"
            )
    except Exception:
        _logger.debug(f"[ai-assistant] Erreur review_config: {traceback.format_exc()}")


def _on_checkout_failure(**kwargs):
    """Post-mortem analysis of checkout failure."""
    if not _is_available():
        return
    profile_name = kwargs.get("profile_name", "")
    urls = kwargs.get("urls", [])
    _executor.submit(_postmortem_async, profile_name, urls)


def _postmortem_async(profile_name: str, urls: List[str]):
    """Run post-mortem in a worker thread."""
    try:
        engine = _get_engine()
        if not engine:
            return
        message = (
            f"Analyse cet échec de checkout. Profil: {profile_name}. "
            f"URL: {urls[0] if urls else 'N/A'}. "
            f"Donne les causes probables et des suggestions."
        )
        result = engine.chat(
            messages=[{"role": "user", "content": message}],
            context=None,
            config=_config.config,
        )
        if result:
            _logger.info(
                f"[ai-assistant] Post-mortem {profile_name}: "
                f"{result.get('response', '')[:200]}"
            )
    except Exception:
        _logger.debug(f"[ai-assistant] Erreur post-mortem: {traceback.format_exc()}")


# ---------------------------------------------------------------------------
# Public API for other addons / dashboard sections
# ---------------------------------------------------------------------------

def ai_chat(message: str, history: Optional[List[Dict]] = None, context: Optional[Dict] = None) -> Dict:
    """
    Public chat endpoint usable by any addon or dashboard section.
    Returns ``{response, usage, provider}`` or ``{error}``.
    """
    if not _is_available():
        return {"error": "AI Assistant non disponible (aucun provider configuré)"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    messages = []
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": message})
    try:
        return engine.chat(messages=messages, context=context, config=_config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_analyze_session(session_data: Any) -> Dict:
    """Public session analysis endpoint."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.analyze_session(session_data, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_review_config(config_data: Any) -> Dict:
    """Public config review endpoint."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.review_config(config_data, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_suggest_fix(**kwargs) -> Dict:
    """Public fix suggestion endpoint."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        kwargs["config"] = _config.config
        return engine.suggest_fix(**kwargs)
    except Exception as e:
        return {"error": str(e)}


def ai_infer_field_type(field_context: Dict) -> Dict:
    """Infer field type from label, name, placeholder, etc. Returns {field_type, confidence}."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.infer_field_type(field_context, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_detect_psp(iframe_context: Dict) -> Dict:
    """Detect PSP from iframe DOM context. Returns {psp_name, confidence}."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.detect_psp(iframe_context, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_detect_phases(events_context: Dict) -> Dict:
    """Detect checkout phases from events. Returns {phases, confidence}."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.detect_phases(events_context, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_generate_config_from_url(target_url: str) -> Dict:
    """Generate a draft site_config from a URL. Returns {config, confidence}."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.generate_config_from_url(target_url, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_suggest_selector(selector_context: Dict) -> Dict:
    """Suggest a replacement selector. Returns {selector, confidence, reasoning}."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.suggest_selector(selector_context, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_summarize_session(session_data: Any) -> Dict:
    """Generate a natural-language session summary. Returns {summary, strengths, weaknesses, recommendations}."""
    if not _is_available():
        return {"error": "AI Assistant non disponible"}
    engine = _get_engine()
    if not engine:
        return {"error": "LLM engine non chargé"}
    try:
        return engine.summarize_session(session_data, _config.config)
    except Exception as e:
        return {"error": str(e)}


def ai_test_connection(provider: Optional[str] = None, config_override: Optional[Dict] = None) -> Dict:
    """Test connection to a specific provider or the default one.

    config_override : dict optionnel avec les valeurs courantes du formulaire
    (base_url, api_key, model, auth_type) — permet de tester sans sauvegarder d'abord.
    """
    engine = _get_engine()
    if not engine:
        return {"ok": False, "error": "LLM engine non chargé"}
    prov = provider or _config.get("default_provider", "anthropic")
    try:
        test_config = _config.config
        if config_override:
            import copy
            test_config = copy.deepcopy(_config.config)
            test_config.setdefault("providers", {}).setdefault(prov, {}).update(config_override)
        return engine.test_connection(prov, test_config)
    except Exception as e:
        return {"ok": False, "error": str(e), "provider": prov}


def ai_stream_chat(message: str, history: Optional[List[Dict]] = None, context: Optional[Dict] = None):
    """
    Streaming chat generator. Yields ``{delta, done, usage?}`` dicts.
    Usable by dashboard SSE endpoint.
    """
    if not _is_available():
        yield {"delta": "", "done": True, "error": "AI Assistant non disponible"}
        return
    engine = _get_engine()
    if not engine:
        yield {"delta": "", "done": True, "error": "LLM engine non chargé"}
        return
    messages = []
    if history:
        messages.extend(history)
    messages.append({"role": "user", "content": message})
    try:
        yield from engine.stream_chat(messages=messages, context=context, config=_config.config)
    except Exception as e:
        yield {"delta": "", "done": True, "error": str(e)}


def list_analyses() -> List[Dict]:
    """List saved analyses from data/ai_analyses/."""
    if not _ANALYSES_DIR.exists():
        return []
    analyses = []
    for f in sorted(_ANALYSES_DIR.glob("*.json"), reverse=True):
        try:
            data = load_json_file(f, None, _logger)
            if data:
                analyses.append({
                    "filename": f.name,
                    "timestamp": data.get("timestamp", ""),
                    "site": data.get("site", ""),
                    "summary": data.get("analysis", {}).get("summary", ""),
                })
        except Exception:
            pass
    return analyses[:50]


def export_config() -> Dict[str, Any]:
    """Export AI Assistant configuration (API keys masked)."""
    cfg = _config.config.copy()
    safe_providers = {}
    for pname, pconf in cfg.get("providers", {}).items():
        safe_conf = pconf.copy()
        safe_conf.pop("api_key", None)
        safe_conf.pop("setup_token", None)
        safe_providers[pname] = safe_conf
    cfg["providers"] = safe_providers
    cfg["_exported_at"] = datetime.now(timezone.utc).isoformat() if "timezone" in dir() else datetime.now().isoformat()
    cfg["_version"] = "1.0"
    return cfg


def import_config(data: Dict[str, Any]) -> Dict[str, Any]:
    """Import AI Assistant configuration. Preserves existing API keys."""
    if not isinstance(data, dict):
        return {"success": False, "error": "Invalid config format"}

    current = _config.config.copy()

    # Merge provider settings but preserve existing API keys
    for pname, pconf in data.get("providers", {}).items():
        if pname in current.get("providers", {}):
            existing_key = current["providers"][pname].get("api_key", "")
            existing_token = current["providers"][pname].get("setup_token", "")
            current["providers"][pname].update(pconf)
            if not pconf.get("api_key"):
                current["providers"][pname]["api_key"] = existing_key
            if not pconf.get("setup_token"):
                current["providers"][pname]["setup_token"] = existing_token

    # Merge non-provider keys
    for key in ("temperature", "auto_analyze_sessions", "auto_assist_hybrid",
                "task_providers", "optimizations", "default_provider"):
        if key in data:
            current[key] = data[key]

    _config.update(current)
    return {"success": True, "config": export_config()}


def get_health() -> Dict[str, Any]:
    """Provider health status for dashboard."""
    engine = _get_engine()
    health = {}
    all_providers = list(_DEFAULT_CONFIG["providers"].keys())
    for pname in all_providers:
        if not _provider_is_ready(pname):
            health[pname] = {"status": "red", "reason": "non configuré"}
            continue
        if engine and hasattr(engine, "get_provider_health"):
            health[pname] = engine.get_provider_health(pname, _config.config)
        else:
            health[pname] = {"status": "green" if _provider_is_ready(pname) else "red"}
    return health


def record_feedback(task: str, context_hash: str, suggestion: Dict, accepted: bool) -> bool:
    """Record user feedback on a suggestion."""
    try:
        fb_mod_path = _ADDON_DIR / "feedback.py"
        if fb_mod_path.exists():
            import importlib.util
            spec = importlib.util.spec_from_file_location("addon_ai_assistant_feedback", fb_mod_path)
            fb_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(fb_mod)
            fb_mod.record_feedback(
                task=task,
                problem_context=context_hash,
                suggestion=suggestion,
                accepted=accepted,
                data_dir=_DATA_DIR,
            )
            return True
    except Exception:
        _logger.debug(f"[ai-assistant] Erreur record_feedback: {traceback.format_exc()}")
    return False


# ---------------------------------------------------------------------------
# Addon registration
# ---------------------------------------------------------------------------

def register(register_hook):
    """Register AI Assistant hooks with Swiftfox addon system."""
    sdk_list = [k for k, v in _available_sdks.items() if v]
    available = _is_available()

    if not sdk_list:
        _logger.info("[ai-assistant] Aucun SDK LLM installé (anthropic, openai, google-genai). "
                      "L'addon est chargé mais inactif.")
    elif not available:
        _logger.info(f"[ai-assistant] SDK détectés: {sdk_list}. "
                      f"Aucun credential configuré — configurez via le dashboard.")
    else:
        _logger.info(f"[ai-assistant] Prêt. SDKs: {sdk_list}. "
                      f"Provider: {_config.get('default_provider', 'anthropic')}")

    register_hook("on_session_recorded", _on_session_recorded)
    register_hook("on_config_generated", _on_config_generated)
    register_hook("on_step_failure", _on_step_failure)
    register_hook("on_checkout_failure", _on_checkout_failure)

    _logger.info("[ai-assistant] v1.0.0 registered")
