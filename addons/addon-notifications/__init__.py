#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Notifications : webhooks et alertes (Discord, email) sur succès/échec checkout.
"""

import json
import os
import urllib.request
import urllib.error
from pathlib import Path

_ADDON_DIR = Path(__file__).resolve().parent
_BASE_DIR = _ADDON_DIR.parent.parent
_CONFIG_PATH = _BASE_DIR / "data" / "addon_notifications_config.json"
_config = {"webhook_url": "", "discord_webhook": "", "on_success": True, "on_failure": True}


def _load_config():
    global _config
    if _CONFIG_PATH.exists():
        try:
            with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
                _config.update(json.load(f))
        except Exception:
            pass
    _config["webhook_url"] = _config.get("webhook_url") or os.environ.get("CHECKOUT_WEBHOOK_URL", "")
    _config["discord_webhook"] = _config.get("discord_webhook") or os.environ.get("DISCORD_WEBHOOK_URL", "")


def _send_webhook(url, payload):
    if not url:
        return
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10)
    except Exception:
        pass


def _notify(success, profile_name=None, urls=None, **kwargs):
    _load_config()
    if success and not _config.get("on_success", True):
        return
    if not success and not _config.get("on_failure", True):
        return
    payload = {"event": "checkout_success" if success else "checkout_failure", "profile": profile_name, "urls": urls or []}
    webhook = _config.get("webhook_url")
    if webhook:
        _send_webhook(webhook, payload)
    discord = _config.get("discord_webhook")
    if discord:
        status = "OK" if success else "ÉCHEC"
        text = f"Checkout **{status}** - {profile_name}" + (f" - {len(urls or [])} URL(s)" if urls else "")
        _send_webhook(discord, {"content": text})


def _on_success(profile_name=None, urls=None, **kwargs):
    _notify(True, profile_name=profile_name, urls=urls, **kwargs)


def _on_failure(profile_name=None, urls=None, **kwargs):
    _notify(False, profile_name=profile_name, urls=urls, **kwargs)


def register(register_hook):
    register_hook("on_checkout_success", _on_success)
    register_hook("on_checkout_failure", _on_failure)
