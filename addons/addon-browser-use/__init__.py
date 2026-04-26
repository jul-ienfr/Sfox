#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Browser Use : self-healing de sélecteurs et auto-exploration checkout.

Utilise Browser Use (agent LLM + navigateur) pour :
1. Réparer automatiquement les sélecteurs CSS cassés (hook on_step_failure)
2. Explorer un nouveau site et générer un draft de site_config.json (--auto-explore)
3. Réparer proactivement une config existante quand le site change

Fonctionne sans browser-use installé (graceful degradation totale).
"""

import asyncio
import concurrent.futures
import json
import os
import threading
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from addons.common import (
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
_HEALINGS_PATH = _DATA_DIR / "browser_use_healings.json"

_logger = setup_logger("addon-browser-use")

# ---------------------------------------------------------------------------
# Addon name constants (évite les magic strings répétés)
# ---------------------------------------------------------------------------
_ADDON_AI = "ai-assistant"
_ADDON_COST = "cost-tracking"
_MAX_SELECTOR_LEN = 200  # Limite de longueur pour sanitization
_MAX_URL_LEN = 500

# ---------------------------------------------------------------------------
# SDK availability detection
# ---------------------------------------------------------------------------
_BU_AVAILABLE = False
_LANGCHAIN_AVAILABLE: Dict[str, bool] = {}

# Lock protège _HEALINGS_PATH en écriture concurrente
_healings_lock = threading.Lock()

# Pool global réutilisable (évite de créer un executor par appel)
_executor = concurrent.futures.ThreadPoolExecutor(max_workers=2, thread_name_prefix="bu-heal")

# Flag de session : activé par --browser-use (hybrid_checkout) ou browser_use_enabled dans config
_SESSION_BROWSER_USE_ENABLED = False


def set_session_enabled(enabled: bool) -> None:
    """Active ou désactive Browser Use pour la session courante (flag CLI --browser-use)."""
    global _SESSION_BROWSER_USE_ENABLED
    _SESSION_BROWSER_USE_ENABLED = bool(enabled)


def _detect_sdks() -> Dict[str, bool]:
    """Détecte browser-use et les providers LangChain disponibles."""
    sdks: Dict[str, bool] = {}
    try:
        import browser_use  # noqa: F401
        global _BU_AVAILABLE
        _BU_AVAILABLE = True
    except ImportError:
        pass
    try:
        import langchain_anthropic  # noqa: F401
        sdks["anthropic"] = True
    except ImportError:
        sdks["anthropic"] = False
    try:
        import langchain_openai  # noqa: F401
        sdks["openai"] = True
    except ImportError:
        sdks["openai"] = False
    return sdks


_LANGCHAIN_AVAILABLE = _detect_sdks()


# ---------------------------------------------------------------------------
# Availability check
# ---------------------------------------------------------------------------

def _is_available() -> bool:
    """
    Retourne True seulement si :
    1. browser-use SDK est installé
    2. Au moins un provider LangChain est disponible
    3. addon-ai-assistant est chargé et disponible (pour la config LLM)
    """
    if not _BU_AVAILABLE:
        return False
    if not any(_LANGCHAIN_AVAILABLE.values()):
        return False
    try:
        from addons_loader import addons_loader
        ai = addons_loader.get_addon(_ADDON_AI)
        if not ai or not ai.get("module"):
            return False
        mod = ai["module"]
        if hasattr(mod, "_is_available") and not mod._is_available():
            return False
    except Exception:
        return False
    return True


# ---------------------------------------------------------------------------
# Active provider helper
# ---------------------------------------------------------------------------

def _get_active_provider() -> str:
    """Retourne le nom du provider actif depuis addon-ai-assistant, ou 'unknown'."""
    try:
        from addons_loader import addons_loader
        ai = addons_loader.get_addon(_ADDON_AI)
        if ai and ai.get("module"):
            mod = ai["module"]
            if hasattr(mod, "_config"):
                return mod._config.get("default_provider", "anthropic")
    except Exception:
        pass
    return "anthropic"


# ---------------------------------------------------------------------------
# LangChain LLM factory
# ---------------------------------------------------------------------------

def _get_langchain_llm():
    """
    Retourne un LLM LangChain compatible browser-use.

    Lit la config du provider depuis addon-ai-assistant.
    Retourne None si aucun provider configuré ou SDK manquant.
    """
    try:
        from addons_loader import addons_loader
        ai = addons_loader.get_addon(_ADDON_AI)
        if not ai or not ai.get("module"):
            return None
        mod = ai["module"]
        if not hasattr(mod, "_config"):
            return None
        cfg = mod._config

        provider = cfg.get("default_provider", "anthropic")
        providers_cfg = cfg.get("providers", {})
        pcfg = providers_cfg.get(provider, {})

        # Résolution de la clé API : env en priorité, puis config
        env_map = {
            "anthropic": "ANTHROPIC_API_KEY",
            "openai": "OPENAI_API_KEY",
        }
        api_key = os.environ.get(env_map.get(provider, ""), "").strip()
        if not api_key:
            api_key = pcfg.get("api_key", "").strip()
        if not api_key:
            api_key = pcfg.get("setup_token", "").strip()

        if provider == "anthropic" and _LANGCHAIN_AVAILABLE.get("anthropic"):
            from langchain_anthropic import ChatAnthropic
            return ChatAnthropic(
                model="claude-3-5-sonnet-20241022",
                api_key=api_key or None,
            )

        if provider == "openai" and _LANGCHAIN_AVAILABLE.get("openai"):
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(
                model="gpt-4o-mini",
                api_key=api_key or None,
            )

        # Fallback : essaie l'autre provider si le principal échoue
        if _LANGCHAIN_AVAILABLE.get("anthropic"):
            fallback_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
            if not fallback_key:
                fallback_key = providers_cfg.get("anthropic", {}).get("api_key", "").strip()
            if fallback_key:
                from langchain_anthropic import ChatAnthropic
                return ChatAnthropic(
                    model="claude-3-5-sonnet-20241022",
                    api_key=fallback_key,
                )
        if _LANGCHAIN_AVAILABLE.get("openai"):
            fallback_key = os.environ.get("OPENAI_API_KEY", "").strip()
            if not fallback_key:
                fallback_key = providers_cfg.get("openai", {}).get("api_key", "").strip()
            if fallback_key:
                from langchain_openai import ChatOpenAI
                return ChatOpenAI(
                    model="gpt-4o-mini",
                    api_key=fallback_key,
                )

    except Exception:
        _logger.debug(f"[browser-use] _get_langchain_llm error: {traceback.format_exc()}")
    return None


# ---------------------------------------------------------------------------
# Cache lazy-loader (réutilise ResponseCache d'addon-ai-assistant)
# ---------------------------------------------------------------------------

def _get_cache():
    """Lazy-load ResponseCache depuis addon-ai-assistant."""
    try:
        from addons_loader import addons_loader
        ai = addons_loader.get_addon(_ADDON_AI)
        if ai and ai.get("module"):
            mod = ai["module"]
            if hasattr(mod, "_response_cache"):
                return mod._response_cache
        # Fallback : instancier un cache local
        import importlib.util
        ai_path = _ADDON_DIR.parent / "addon-ai-assistant" / "cache.py"
        if ai_path.exists():
            spec = importlib.util.spec_from_file_location(
                "addon_ai_assistant_cache_bu", ai_path
            )
            cache_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(cache_mod)
            return cache_mod.ResponseCache()
    except Exception:
        _logger.debug(f"[browser-use] _get_cache error: {traceback.format_exc()}")
    return None


# ---------------------------------------------------------------------------
# Rate limiter lazy-loader (réutilise RateLimiter d'addon-ai-assistant)
# ---------------------------------------------------------------------------

def _get_rate_limiter():
    """Lazy-load RateLimiter depuis addon-ai-assistant."""
    try:
        from addons_loader import addons_loader
        ai = addons_loader.get_addon(_ADDON_AI)
        if ai and ai.get("module"):
            mod = ai["module"]
            # L'engine d'addon-ai-assistant peut exposer un rate limiter
            if hasattr(mod, "_rate_limiter"):
                return mod._rate_limiter
        # Fallback : instancier un rate limiter local
        import importlib.util
        rl_path = _ADDON_DIR.parent / "addon-ai-assistant" / "rate_limiter.py"
        if rl_path.exists():
            spec = importlib.util.spec_from_file_location(
                "addon_ai_assistant_rl_bu", rl_path
            )
            rl_mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(rl_mod)
            return rl_mod.RateLimiter()
    except Exception:
        _logger.debug(f"[browser-use] _get_rate_limiter error: {traceback.format_exc()}")
    return None


# ---------------------------------------------------------------------------
# Core async healing logic
# ---------------------------------------------------------------------------

async def _heal_selector_async(
    page_url: str,
    failed_selector: str,
    step_description: str,
) -> Optional[str]:
    """
    Utilise un agent Browser Use pour trouver un sélecteur CSS de remplacement.

    Retourne le sélecteur trouvé ou None si l'agent échoue.
    """
    try:
        from browser_use import Agent

        llm = _get_langchain_llm()
        if llm is None:
            _logger.debug("[browser-use] Aucun LLM disponible pour l'agent")
            return None

        # Sanitize inputs avant injection dans le prompt LLM (anti prompt-injection)
        safe_url = str(page_url)[:_MAX_URL_LEN].replace("\n", " ").replace("\r", "")
        safe_selector = str(failed_selector)[:_MAX_SELECTOR_LEN].replace("\n", " ")
        safe_desc = str(step_description)[:200].replace("\n", " ").replace("\r", "")

        task = (
            "Task: find a CSS selector on a web page.\n"
            f"Page URL: {safe_url}\n"
            f"Element description: {safe_desc}\n"
            f"Previous broken selector: {safe_selector}\n"
            "Instructions: Return ONLY the CSS selector string, nothing else."
        )

        agent = Agent(task=task, llm=llm)
        result = await agent.run()

        if result is None:
            return None

        # browser-use retourne un AgentHistoryList ; final_result() donne le dernier message
        if hasattr(result, "final_result"):
            selector = result.final_result()
        elif hasattr(result, "final_answer"):
            selector = result.final_answer
        else:
            selector = str(result).strip()

        if selector and isinstance(selector, str):
            selector = selector.strip().strip("`\"'")
            return selector if selector else None

    except Exception:
        _logger.debug(f"[browser-use] _heal_selector_async error: {traceback.format_exc()}")
    return None


# ---------------------------------------------------------------------------
# Sync wrapper (pour appel depuis hooks synchrones)
# ---------------------------------------------------------------------------

def _run_async_in_thread(coro, timeout: int = 25):
    """
    Exécute une coroutine dans un thread dédié avec sa propre event loop.

    Évite le conflit avec une boucle asyncio déjà active dans le thread appelant
    (ex: Playwright). Utilise asyncio.new_event_loop() plutôt que asyncio.run().
    """
    def _thread_target():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()

    future = _executor.submit(_thread_target)
    try:
        return future.result(timeout=timeout)
    except Exception as e:
        _logger.debug(f"[browser-use] async thread error: {e}")
        return None


def _heal_selector_sync(
    page_url: str,
    failed_selector: str,
    step_description: str,
    timeout: int = 25,
) -> Optional[str]:
    """
    Wrapper synchrone autour de _heal_selector_async.
    Lance l'agent dans un thread dédié avec sa propre event loop.
    """
    return _run_async_in_thread(
        _heal_selector_async(page_url, failed_selector, step_description),
        timeout=timeout,
    )


# ---------------------------------------------------------------------------
# Cost tracking helper
# ---------------------------------------------------------------------------

def _track_cost(session_id: Optional[str], description: str, amount_usd: float = 0.05) -> None:
    """Enregistre le coût d'un appel browser-use via addon-cost-tracking si disponible."""
    try:
        from addons_loader import addons_loader
        ct = addons_loader.get_addon(_ADDON_COST)
        if ct and ct.get("module"):
            tracker = ct["module"].get_tracker()
            tracker.record_cost(
                session_id=session_id or "browser-use",
                cost_type="other",
                amount=amount_usd,
                description=description,
                metadata={"addon": "browser-use"},
            )
    except Exception:
        _logger.debug(f"[browser-use] _track_cost error: {traceback.format_exc()}")


# ---------------------------------------------------------------------------
# Healing history persistence
# ---------------------------------------------------------------------------

def _save_healing(
    site: str,
    failed_selector: str,
    new_selector: Optional[str],
    step_name: str,
) -> None:
    """
    Sauvegarde l'entrée de healing dans data/browser_use_healings.json.

    Structure :
    {
      "healings": [
        {
          "timestamp": "...",
          "site": "...",
          "step_name": "...",
          "failed_selector": "...",
          "new_selector": "...",
          "success": true
        }
      ]
    }
    """
    try:
        with _healings_lock:
            data = load_json_file(_HEALINGS_PATH, {"healings": []}, _logger) or {"healings": []}
            if not isinstance(data, dict) or "healings" not in data:
                data = {"healings": []}

            entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "site": site,
                "step_name": step_name,
                "failed_selector": failed_selector,
                "new_selector": new_selector,
                "success": new_selector is not None,
            }
            data["healings"].append(entry)

            # Garder les 500 dernières entrées
            if len(data["healings"]) > 500:
                data["healings"] = data["healings"][-500:]

            save_json_file(_HEALINGS_PATH, data, _logger)
    except Exception:
        _logger.debug(f"[browser-use] _save_healing error: {traceback.format_exc()}")


# ---------------------------------------------------------------------------
# Hook : on_step_failure
# ---------------------------------------------------------------------------

def _on_step_failure(**kwargs) -> Optional[Dict[str, Any]]:
    """
    Hook appelé par le core quand une étape de checkout échoue.

    Tente de trouver un sélecteur CSS de remplacement via Browser Use.
    Retourne {"healed_selector": "..."} ou None.
    Ne lève jamais d'exception.
    """
    try:
        if not _is_available():
            return None

        page = kwargs.get("page")
        s_data = kwargs.get("s_data", {}) or {}
        step_name = kwargs.get("step_name", "unknown")
        config = kwargs.get("config", {}) or {}

        # Vérifier que Browser Use est activé pour cette session
        # (flag CLI --browser-use ou clé browser_use_enabled dans le config de site)
        if not _SESSION_BROWSER_USE_ENABLED and not config.get("browser_use_enabled", False):
            return None

        failed_selector = (
            s_data.get("selector")
            or s_data.get("css_selector")
            or s_data.get("field")
        )
        if not failed_selector:
            return None

        try:
            page_url = page.url if page else ""
        except Exception:
            page_url = ""

        if not page_url:
            return None

        site_name = config.get("site", "unknown")
        step_desc = s_data.get("description") or s_data.get("label") or step_name

        # 1. Check cache
        cache = _get_cache()
        cache_key = f"heal:{site_name}:{failed_selector}"
        if cache:
            cached = cache.get(cache_key, ttl_min=60)
            if cached:
                _logger.info(
                    f"[browser-use] Cache hit pour {failed_selector} "
                    f"→ {cached.get('selector')}"
                )
                return {"healed_selector": cached.get("selector")}

        # 2. Rate limit
        rl = _get_rate_limiter()
        provider = _get_active_provider()
        if rl and not rl.can_call(provider):
            _logger.debug(f"[browser-use] Rate limit atteint pour {provider}")
            return None

        # 3. Heal
        _logger.info(f"[browser-use] Tentative healing: {failed_selector} sur {page_url}")
        import time
        start = time.time()
        new_selector = _heal_selector_sync(page_url, failed_selector, step_desc)
        elapsed = time.time() - start

        if new_selector:
            _logger.info(
                f"[browser-use] Healed en {elapsed:.1f}s: "
                f"{failed_selector} -> {new_selector}"
            )
            if cache:
                cache.set(cache_key, {"selector": new_selector})
            _track_cost(site_name, f"heal:{step_name}", 0.05)
            _save_healing(site_name, failed_selector, new_selector, step_name)
            return {"healed_selector": new_selector}

        _logger.debug(f"[browser-use] Healing echoue pour {failed_selector}")
        _save_healing(site_name, failed_selector, None, step_name)
        return None

    except Exception:
        _logger.debug(f"[browser-use] _on_step_failure error: {traceback.format_exc()}")
        return None


# ---------------------------------------------------------------------------
# Public API : heal selector (sans page Playwright — pour site_health proactif)
# ---------------------------------------------------------------------------

def browser_use_heal_selector(
    page_url: str,
    failed_selector: str,
    step_description: str = "",
    site_name: str = "unknown",
) -> Optional[Dict[str, Any]]:
    """
    Répare un sélecteur cassé à partir d'une URL (sans page Playwright active).
    Utilisé par site_health pour le healing proactif.

    Returns:
        {"healed_selector": "..."} ou None
    """
    if not _is_available():
        return None
    if not page_url or not failed_selector:
        return None

    cache = _get_cache()
    cache_key = f"heal:{site_name}:{failed_selector}"
    if cache:
        cached = cache.get(cache_key, ttl_min=60)
        if cached:
            return {"healed_selector": cached.get("selector")}

    rl = _get_rate_limiter()
    if rl and not rl.can_call(_get_active_provider()):
        return None

    new_selector = _heal_selector_sync(page_url, failed_selector, step_description or failed_selector)
    if new_selector:
        if cache:
            cache.set(cache_key, {"selector": new_selector})
        _track_cost(site_name, f"proactive-heal:{failed_selector[:50]}", 0.05)
        _save_healing(site_name, failed_selector, new_selector, "proactive")
        return {"healed_selector": new_selector}

    _save_healing(site_name, failed_selector, None, "proactive")
    return None


# ---------------------------------------------------------------------------
# Public API : explore site
# ---------------------------------------------------------------------------

def browser_use_explore_site(url: str, test_card: Optional[Dict] = None) -> Dict[str, Any]:
    """
    Navigue un site checkout avec Browser Use et retourne les steps capturés.

    Args:
        url: URL de la page checkout à explorer.
        test_card: Optionnel, données de carte de test à utiliser.

    Returns:
        {"steps": [...], "url": url, "error": None}  ou  {"error": "..."}
    """
    if not _is_available():
        return {"error": "Browser Use non disponible (SDK manquant ou LLM non configuré)"}

    async def _explore() -> Dict[str, Any]:
        try:
            from browser_use import Agent

            llm = _get_langchain_llm()
            if llm is None:
                return {"error": "Aucun LLM configuré pour Browser Use"}

            safe_url = str(url)[:_MAX_URL_LEN].replace("\n", " ").replace("\r", "")
            # Ne jamais transmettre de données de carte au LLM
            card_hint = " Use a test card if prompted." if test_card else ""

            task = (
                f"Navigate the checkout page at: {safe_url}.{card_hint}\n"
                "Identify each form field (CSS selector, label, field type).\n"
                "Return a JSON array of steps, each with keys: "
                "step_name, selector, field_type, label, action."
            )

            agent = Agent(task=task, llm=llm)
            result = await agent.run()

            raw = None
            if result is not None:
                if hasattr(result, "final_result"):
                    raw = result.final_result()
                elif hasattr(result, "final_answer"):
                    raw = result.final_answer
                else:
                    raw = str(result).strip()

            steps: List[Dict] = []
            if raw:
                # Tenter de parser du JSON dans la réponse
                try:
                    # Cherche un bloc JSON entre crochets
                    start_idx = raw.find("[")
                    end_idx = raw.rfind("]")
                    if start_idx != -1 and end_idx != -1:
                        steps = json.loads(raw[start_idx : end_idx + 1])
                except Exception:
                    # Retourner la réponse brute si le JSON est invalide
                    steps = [{"raw": raw}]

            return {"steps": steps, "url": url, "error": None}

        except Exception:
            _logger.debug(f"[browser-use] explore error: {traceback.format_exc()}")
            return {"error": f"Erreur exploration: {traceback.format_exc().splitlines()[-1]}"}

    result = _run_async_in_thread(_explore(), timeout=120)
    if result is None:
        return {"error": "Timeout ou erreur exploration"}
    return result


# ---------------------------------------------------------------------------
# Public API : history
# ---------------------------------------------------------------------------

def browser_use_get_history() -> Dict[str, Any]:
    """
    Retourne l'historique des healings depuis data/browser_use_healings.json.

    Returns:
        {"healings": [...], "count": int}  ou  {"error": "..."}
    """
    try:
        data = load_json_file(_HEALINGS_PATH, {"healings": []}, _logger) or {"healings": []}
        if not isinstance(data, dict):
            data = {"healings": []}
        healings = data.get("healings", [])
        # Retourner les 100 derniers, les plus récents en premier
        return {
            "healings": list(reversed(healings[-100:])),
            "count": len(healings),
        }
    except Exception:
        _logger.debug(f"[browser-use] get_history error: {traceback.format_exc()}")
        return {"error": "Impossible de charger l'historique"}


# ---------------------------------------------------------------------------
# Public API : status
# ---------------------------------------------------------------------------

def browser_use_get_status() -> Dict[str, Any]:
    """
    Retourne le statut complet de l'addon.

    Returns:
        dict avec available, browser_use_sdk, langchain_sdks, cached_healings,
        history_count, active_provider.
    """
    try:
        history_count = 0
        try:
            data = load_json_file(_HEALINGS_PATH, {"healings": []}, _logger)
            if isinstance(data, dict):
                history_count = len(data.get("healings", []))
        except Exception:
            pass

        cache = _get_cache()
        cached_healings = 0
        if cache and hasattr(cache, "stats"):
            stats = cache.stats()
            cached_healings = stats.get("size", 0)

        return {
            "available": _is_available(),
            "browser_use_sdk": _BU_AVAILABLE,
            "langchain_sdks": dict(_LANGCHAIN_AVAILABLE),
            "cached_healings": cached_healings,
            "history_count": history_count,
            "active_provider": _get_active_provider(),
        }
    except Exception:
        _logger.debug(f"[browser-use] get_status error: {traceback.format_exc()}")
        return {
            "available": False,
            "browser_use_sdk": _BU_AVAILABLE,
            "langchain_sdks": dict(_LANGCHAIN_AVAILABLE),
            "cached_healings": 0,
            "history_count": 0,
            "active_provider": "unknown",
        }


# ---------------------------------------------------------------------------
# Addon registration
# ---------------------------------------------------------------------------

def register(register_hook) -> None:
    """
    Enregistre les hooks de l'addon browser-use dans le système Swiftfox.

    Ne lève jamais d'exception.
    """
    try:
        if not _BU_AVAILABLE:
            _logger.info(
                "[browser-use] browser-use SDK non installe — addon inactif. "
                "Installez : pip install browser-use langchain-anthropic"
            )
            return

        lc_ready = [p for p, ok in _LANGCHAIN_AVAILABLE.items() if ok]
        if not lc_ready:
            _logger.info(
                "[browser-use] Aucun provider LangChain disponible "
                "(langchain-anthropic ou langchain-openai requis) — addon inactif."
            )
            return

        register_hook("on_step_failure", _on_step_failure)
        _logger.info(
            f"[browser-use] v1.0.0 charge. "
            f"LangChain providers: {lc_ready}. "
            f"Hook on_step_failure active."
        )

    except Exception:
        _logger.debug(f"[browser-use] register error: {traceback.format_exc()}")
