#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on CAPTCHA : intégration solveurs externes (2Captcha, Anti-Captcha, CapMonster Cloud).
reCAPTCHA v2 et v3 via 2Captcha, Anti-Captcha ou CapMonster Cloud (captcha_api_key, captcha_provider, recaptcha_version).
Charge data/addon_captcha_config.json si présent.
"""

import json
import os
import logging
from pathlib import Path

# Utilisation des utilitaires communs
from addons.common import get_addon_paths, load_config, save_config, setup_logger

_paths = get_addon_paths(__file__)
_ADDON_DIR = _paths["addon_dir"]
_BASE_DIR = _paths["base_dir"]
_DATA_DIR = _paths["data_dir"]
_CONFIG_PATH = _DATA_DIR / "addon_captcha_config.json"
_config = {}
_logger = setup_logger("addon-captcha")


def _load_file_config():
    """Charge data/addon_captcha_config.json. Retourne {} si absent ou invalide."""
    if not _CONFIG_PATH.exists():
        return {}
    try:
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {k: v for k, v in (data or {}).items() if not k.startswith("_")}
    except Exception as e:
        _logger.warning(f"[captcha] Erreur chargement config: {e}")
        return {}


def _on_config_loaded(config=None, **kwargs):
    global _config
    _config = dict(config or {})
    _config.setdefault("challenge_detection", {})
    # Fichier data/addon_captcha_config.json surcharge (captcha_api_key, captcha_provider)
    file_cfg = _load_file_config()
    for k, v in file_cfg.items():
        if v is not None and v != "":
            _config[k] = v


def _on_step_failure(profile_name=None, urls=None, step_name=None, phase=None, 
                     error_message=None, page=None, **kwargs):
    """Appelé quand une étape échoue ; peut être un CAPTCHA. Log et tente une résolution si configuré."""
    import logging
    logger = logging.getLogger("addon-captcha")
    
    # Log de l'échec pour analyse
    logger.info(f"[captcha] Step failure détecté - profile={profile_name}, step={step_name}, "
                f"phase={phase}, error={error_message}")
    
    # Tenter de détecter si c'est un CAPTCHA
    captcha_indicators = ["captcha", "recaptcha", "hcaptcha", "challenge", "robot", "verify"]
    is_captcha_related = False
    
    if error_message:
        error_lower = error_message.lower()
        is_captcha_related = any(ind in error_lower for ind in captcha_indicators)
    
    if step_name:
        step_lower = step_name.lower()
        is_captcha_related = is_captcha_related or any(ind in step_lower for ind in captcha_indicators)
    
    if is_captcha_related:
        logger.warning(f"[captcha] Échec probablement lié à un CAPTCHA - step={step_name}")
        
        # Si on a une page, essayer de détecter le type de CAPTCHA
        if page:
            try:
                sitekey_info = _get_sitekey_and_action(page)
                if sitekey_info and sitekey_info.get("sitekey"):
                    logger.info(f"[captcha] CAPTCHA détecté - sitekey={sitekey_info['sitekey'][:10]}...")
                    # Le solveur sera invoqué par le core si configuré
            except Exception as e:
                logger.debug(f"[captcha] Erreur détection sitekey: {e}")
    
    # Log métriques pour statistiques
    _log_failure_metric(profile_name, step_name, is_captcha_related)


def _log_failure_metric(profile_name: str, step_name: str, is_captcha: bool) -> None:
    """Log les métriques d'échec pour statistiques."""
    try:
        metrics_path = _BASE_DIR / "data" / "addon_captcha_metrics.json"
        metrics = {}
        
        if metrics_path.exists():
            with open(metrics_path, "r", encoding="utf-8") as f:
                metrics = json.load(f)
        
        if "failures" not in metrics:
            metrics["failures"] = []
        
        from datetime import datetime
        metrics["failures"].append({
            "profile": profile_name,
            "step": step_name,
            "is_captcha_related": is_captcha,
            "timestamp": datetime.now().isoformat()
        })
        
        # Limiter à 500 entrées
        metrics["failures"] = metrics["failures"][-500:]
        
        with open(metrics_path, "w", encoding="utf-8") as f:
            json.dump(metrics, f, ensure_ascii=False, indent=2)
    except Exception:
        pass  # Silently ignore metrics logging failures


def _get_sitekey_and_action(page):
    """Retourne (sitekey, action) depuis la page. action peut être None (v2) ou une chaîne (v3)."""
    try:
        return page.evaluate("""() => {
            const el = document.querySelector('[data-sitekey]');
            const sitekey = el ? el.getAttribute('data-sitekey') : null;
            const action = el && el.getAttribute('data-action') ? el.getAttribute('data-action') : null;
            if (sitekey) return { sitekey, action };
            const iframe = document.querySelector('iframe[src*="recaptcha"], iframe[src*="google.com/recaptcha"]');
            if (iframe && iframe.src) {
                const m = iframe.src.match(/[?&]k=([^&]+)/);
                if (m) return { sitekey: m[1], action: null };
            }
            return { sitekey: null, action: null };
        }""")
    except Exception as e:
        _logger.debug(f"[captcha] Erreur détection sitekey: {e}")
        return {"sitekey": None, "action": None}


def _2captcha_recaptcha_v2(api_key: str, page) -> str:
    """
    reCAPTCHA v2 via API 2Captcha (in.php userrecaptcha, res.php get).
    Retourne le token ou chaîne vide en cas d'échec.
    """
    import time
    import urllib.request
    import urllib.parse
    try:
        info = _get_sitekey_and_action(page)
        sitekey = info.get("sitekey") if isinstance(info, dict) else None
        if not sitekey:
            return ""
        pageurl = page.url
        params_in = {"key": api_key, "method": "userrecaptcha", "googlekey": sitekey, "pageurl": pageurl}
        url_in = "https://2captcha.com/in.php?" + urllib.parse.urlencode(params_in)
        req = urllib.request.Request(url_in)
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read().decode("utf-8", errors="ignore").strip()
        if not body.startswith("OK|"):
            return ""
        task_id = body.split("|", 1)[1].strip()
        for _ in range(24):
            time.sleep(5)
            params_res = {"key": api_key, "action": "get", "id": task_id}
            url_res = "https://2captcha.com/res.php?" + urllib.parse.urlencode(params_res)
            req_res = urllib.request.Request(url_res)
            with urllib.request.urlopen(req_res, timeout=15) as r2:
                body_res = r2.read().decode("utf-8", errors="ignore").strip()
            if body_res == "CAPCHA_NOT_READY":
                continue
            if body_res.startswith("OK|"):
                _logger.info("[captcha] 2Captcha v2 résolu avec succès")
                return body_res.split("|", 1)[1].strip()
            _logger.warning(f"[captcha] 2Captcha v2 échec: {body_res}")
            return ""
    except Exception as e:
        _logger.error(f"[captcha] Erreur 2Captcha v2: {e}")
        return ""


def _2captcha_recaptcha_v3(api_key: str, page, action: str = "verify") -> str:
    """
    reCAPTCHA v3 via API 2Captcha (version=v3, action).
    Retourne le token ou chaîne vide en cas d'échec.
    """
    import time
    import urllib.request
    import urllib.parse
    try:
        info = _get_sitekey_and_action(page)
        sitekey = info.get("sitekey") if isinstance(info, dict) else None
        if not sitekey:
            return ""
        act = (info.get("action") or action or "verify") if isinstance(info, dict) else (action or "verify")
        pageurl = page.url
        params_in = {
            "key": api_key,
            "method": "userrecaptcha",
            "googlekey": sitekey,
            "pageurl": pageurl,
            "version": "v3",
            "action": act,
        }
        url_in = "https://2captcha.com/in.php?" + urllib.parse.urlencode(params_in)
        req = urllib.request.Request(url_in)
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read().decode("utf-8", errors="ignore").strip()
        if not body.startswith("OK|"):
            return ""
        task_id = body.split("|", 1)[1].strip()
        for _ in range(24):
            time.sleep(5)
            params_res = {"key": api_key, "action": "get", "id": task_id}
            url_res = "https://2captcha.com/res.php?" + urllib.parse.urlencode(params_res)
            req_res = urllib.request.Request(url_res)
            with urllib.request.urlopen(req_res, timeout=15) as r2:
                body_res = r2.read().decode("utf-8", errors="ignore").strip()
            if body_res == "CAPCHA_NOT_READY":
                continue
            if body_res.startswith("OK|"):
                _logger.info("[captcha] 2Captcha v3 résolu avec succès")
                return body_res.split("|", 1)[1].strip()
            _logger.warning(f"[captcha] 2Captcha v3 échec: {body_res}")
            return ""
    except Exception as e:
        _logger.error(f"[captcha] Erreur 2Captcha v3: {e}")
        return ""


def _anticaptcha_recaptcha_v2(api_key: str, page) -> str:
    """
    reCAPTCHA v2 via API Anti-Captcha (createTask RecaptchaV2TaskProxyless, getTaskResult).
    Retourne le token (solution.gRecaptchaResponse) ou chaîne vide en cas d'échec.
    """
    import time
    import urllib.request
    try:
        info = _get_sitekey_and_action(page)
        sitekey = info.get("sitekey") if isinstance(info, dict) else None
        if not sitekey:
            return ""
        pageurl = page.url
        create_payload = {
            "clientKey": api_key,
            "task": {
                "type": "RecaptchaV2TaskProxyless",
                "websiteURL": pageurl,
                "websiteKey": sitekey,
            },
        }
        req = urllib.request.Request(
            "https://api.anti-captcha.com/createTask",
            data=json.dumps(create_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        if data.get("errorId") != 0 or "taskId" not in data:
            return ""
        task_id = data["taskId"]
        for _ in range(24):
            time.sleep(5)
            res_payload = {"clientKey": api_key, "taskId": task_id}
            req_res = urllib.request.Request(
                "https://api.anti-captcha.com/getTaskResult",
                data=json.dumps(res_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_res, timeout=15) as r2:
                res_data = json.loads(r2.read().decode("utf-8", errors="ignore"))
            if res_data.get("errorId") != 0:
                return ""
            if res_data.get("status") == "ready":
                sol = res_data.get("solution") or {}
                _logger.info("[captcha] Anti-Captcha v2 résolu avec succès")
                return (sol.get("gRecaptchaResponse") or "").strip()
        _logger.warning("[captcha] Anti-Captcha v2 timeout")
        return ""
    except Exception as e:
        _logger.error(f"[captcha] Erreur Anti-Captcha v2: {e}")
        return ""


def _anticaptcha_recaptcha_v3(api_key: str, page, action: str = "verify", min_score: float = 0.3) -> str:
    """
    reCAPTCHA v3 via API Anti-Captcha (RecaptchaV3TaskProxyless).
    Retourne le token ou chaîne vide en cas d'échec.
    """
    import time
    import urllib.request
    try:
        info = _get_sitekey_and_action(page)
        sitekey = info.get("sitekey") if isinstance(info, dict) else None
        if not sitekey:
            return ""
        act = (info.get("action") or action or "verify") if isinstance(info, dict) else (action or "verify")
        pageurl = page.url
        create_payload = {
            "clientKey": api_key,
            "task": {
                "type": "RecaptchaV3TaskProxyless",
                "websiteURL": pageurl,
                "websiteKey": sitekey,
                "pageAction": act,
                "minScore": min_score,
            },
        }
        req = urllib.request.Request(
            "https://api.anti-captcha.com/createTask",
            data=json.dumps(create_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        if data.get("errorId") != 0 or "taskId" not in data:
            return ""
        task_id = data["taskId"]
        for _ in range(24):
            time.sleep(5)
            res_payload = {"clientKey": api_key, "taskId": task_id}
            req_res = urllib.request.Request(
                "https://api.anti-captcha.com/getTaskResult",
                data=json.dumps(res_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_res, timeout=15) as r2:
                res_data = json.loads(r2.read().decode("utf-8", errors="ignore"))
            if res_data.get("errorId") != 0:
                return ""
            if res_data.get("status") == "ready":
                sol = res_data.get("solution") or {}
                _logger.info("[captcha] Anti-Captcha v3 résolu avec succès")
                return (sol.get("gRecaptchaResponse") or "").strip()
        _logger.warning("[captcha] Anti-Captcha v3 timeout")
        return ""
    except Exception as e:
        _logger.error(f"[captcha] Erreur Anti-Captcha v3: {e}")
        return ""


_CAPMONSTER_BASE = "https://api.capmonster.cloud"


def _capmonster_recaptcha_v2(api_key: str, page) -> str:
    """
    reCAPTCHA v2 via API CapMonster Cloud (RecaptchaV2TaskProxyless).
    Retourne le token ou chaîne vide en cas d'échec.
    """
    import time
    import urllib.request
    try:
        info = _get_sitekey_and_action(page)
        sitekey = info.get("sitekey") if isinstance(info, dict) else None
        if not sitekey:
            return ""
        pageurl = page.url
        create_payload = {
            "clientKey": api_key,
            "task": {
                "type": "RecaptchaV2TaskProxyless",
                "websiteURL": pageurl,
                "websiteKey": sitekey,
            },
        }
        req = urllib.request.Request(
            _CAPMONSTER_BASE + "/createTask",
            data=json.dumps(create_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        if data.get("errorId") != 0 or "taskId" not in data:
            return ""
        task_id = data["taskId"]
        for _ in range(24):
            time.sleep(5)
            res_payload = {"clientKey": api_key, "taskId": task_id}
            req_res = urllib.request.Request(
                _CAPMONSTER_BASE + "/getTaskResult",
                data=json.dumps(res_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_res, timeout=15) as r2:
                res_data = json.loads(r2.read().decode("utf-8", errors="ignore"))
            if res_data.get("errorId") != 0:
                return ""
            if res_data.get("status") == "ready":
                sol = res_data.get("solution") or {}
                _logger.info("[captcha] CapMonster v2 résolu avec succès")
                return (sol.get("gRecaptchaResponse") or "").strip()
        _logger.warning("[captcha] CapMonster v2 timeout")
        return ""
    except Exception as e:
        _logger.error(f"[captcha] Erreur CapMonster v2: {e}")
        return ""


def _capmonster_recaptcha_v3(api_key: str, page, action: str = "verify", min_score: float = 0.3) -> str:
    """
    reCAPTCHA v3 via API CapMonster Cloud (RecaptchaV3TaskProxyless).
    Retourne le token ou chaîne vide en cas d'échec.
    """
    import time
    import urllib.request
    try:
        info = _get_sitekey_and_action(page)
        sitekey = info.get("sitekey") if isinstance(info, dict) else None
        if not sitekey:
            return ""
        act = (info.get("action") or action or "verify") if isinstance(info, dict) else (action or "verify")
        pageurl = page.url
        create_payload = {
            "clientKey": api_key,
            "task": {
                "type": "RecaptchaV3TaskProxyless",
                "websiteURL": pageurl,
                "websiteKey": sitekey,
                "pageAction": act,
                "minScore": min_score,
            },
        }
        req = urllib.request.Request(
            _CAPMONSTER_BASE + "/createTask",
            data=json.dumps(create_payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read().decode("utf-8", errors="ignore"))
        if data.get("errorId") != 0 or "taskId" not in data:
            return ""
        task_id = data["taskId"]
        for _ in range(24):
            time.sleep(5)
            res_payload = {"clientKey": api_key, "taskId": task_id}
            req_res = urllib.request.Request(
                _CAPMONSTER_BASE + "/getTaskResult",
                data=json.dumps(res_payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_res, timeout=15) as r2:
                res_data = json.loads(r2.read().decode("utf-8", errors="ignore"))
            if res_data.get("errorId") != 0:
                return ""
            if res_data.get("status") == "ready":
                sol = res_data.get("solution") or {}
                _logger.info("[captcha] CapMonster v3 résolu avec succès")
                return (sol.get("gRecaptchaResponse") or "").strip()
        _logger.warning("[captcha] CapMonster v3 timeout")
        return ""
    except Exception as e:
        _logger.error(f"[captcha] Erreur CapMonster v3: {e}")
        return ""


def get_solver():
    """
    Retourne une fonction solve(config, page) -> True si token injecté, False sinon.
    Supporte 2Captcha, Anti-Captcha et CapMonster Cloud ; reCAPTCHA v2 et v3. recaptcha_version : "v2" | "v3" | "auto".
    """
    fc = _load_file_config()
    api_key = os.environ.get("CAPTCHA_API_KEY") or _config.get("captcha_api_key") or fc.get("captcha_api_key") or ""
    provider = (os.environ.get("CAPTCHA_PROVIDER") or _config.get("captcha_provider") or fc.get("captcha_provider") or "2captcha").lower()
    version_cfg = (os.environ.get("RECAPTCHA_VERSION") or _config.get("recaptcha_version") or fc.get("recaptcha_version") or "auto").lower()
    action_default = _config.get("recaptcha_v3_action") or fc.get("recaptcha_v3_action") or "verify"
    anticaptcha_min_score = _config.get("anticaptcha_min_score") or fc.get("anticaptcha_min_score") or 0.3
    capmonster_min_score = _config.get("capmonster_min_score") or fc.get("capmonster_min_score") or 0.3
    try:
        anticaptcha_min_score = float(anticaptcha_min_score)
    except (TypeError, ValueError):
        anticaptcha_min_score = 0.3
    try:
        capmonster_min_score = float(capmonster_min_score)
    except (TypeError, ValueError):
        capmonster_min_score = 0.3

    def _solve(config, page):
        if not api_key:
            return False
        use_v3 = version_cfg == "v3"
        if version_cfg == "auto":
            info = _get_sitekey_and_action(page)
            use_v3 = bool(info.get("action")) if isinstance(info, dict) else False
        if provider == "2captcha":
            if use_v3:
                token = _2captcha_recaptcha_v3(api_key, page, action=action_default)
            else:
                token = _2captcha_recaptcha_v2(api_key, page)
        elif provider == "anticaptcha":
            if use_v3:
                token = _anticaptcha_recaptcha_v3(api_key, page, action=action_default, min_score=anticaptcha_min_score)
            else:
                token = _anticaptcha_recaptcha_v2(api_key, page)
        elif provider in ("capmonster", "capmonster_cloud"):
            if use_v3:
                token = _capmonster_recaptcha_v3(api_key, page, action=action_default, min_score=capmonster_min_score)
            else:
                token = _capmonster_recaptcha_v2(api_key, page)
        else:
            return False
        if not token:
            return False
        try:
            injected = page.evaluate("""(token) => {
                const textarea = document.querySelector('#g-recaptcha-response, [name="g-recaptcha-response"]');
                if (textarea) {
                    textarea.innerHTML = token;
                    textarea.value = token;
                    textarea.dispatchEvent(new Event('input', { bubbles: true }));
                    textarea.dispatchEvent(new Event('change', { bubbles: true }));
                }
                try {
                    if (window.___grecaptcha_cfg && window.___grecaptcha_cfg.clients) {
                        const clients = window.___grecaptcha_cfg.clients;
                        for (let i = 0; i < clients.length; i++) {
                            const c = clients[i];
                            if (c && c.l && typeof c.l.callback === 'function') {
                                c.l.callback(token);
                                return true;
                            }
                        }
                    }
                } catch (e) {}
                const form = textarea ? textarea.closest('form') : null;
                if (form) form.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
                return !!textarea;
            }""", token)
            return bool(injected)
        except Exception:
            return False

    return _solve


def register(register_hook):
    register_hook("config_loaded", _on_config_loaded)
    register_hook("on_step_failure", _on_step_failure)
