import json
from urllib.parse import unquote

def handle_ai_assistant_request(self, method, path_part, params=None, body=None, client_ip=None):
    """
    Gère toutes les requêtes /api/ai-assistant/*
    Retourne True si la requête a été gérée, False sinon.
    """
    from ..__init__ import (
        _send_json_response, _load_addon_module,
        _logger, _DATA_DIR, _BASE_DIR, _SERVER_START_TIME, _check_rate_limit,
        _parse_multipart_file
    )
    
    if method == "GET":
        if path_part == "/api/ai-assistant/debug-log":
            # Retourne le dernier log de diagnostic test-connection (fichier local)
            try:
                _dbg_path = _DATA_DIR / "debug_ai_test.json"
                if _dbg_path.exists():
                    _send_json_response(self, json.loads(_dbg_path.read_text(encoding="utf-8")))
                else:
                    _send_json_response(self, {"error": "Pas encore de log — cliquez 'Tester connexion' d'abord"})
            except Exception as _de:
                _send_json_response(self, {"error": f"{type(_de).__name__}: {_de}"})
        
        elif path_part == "/api/ai-assistant/diagnose":
            # Diagnostic endpoint — lit config custom + sonde le port
            import urllib.request as _ureq2, urllib.error as _uerr2
            result2 = {"version": _SERVER_START_TIME, "config": {}, "probe": {}}
            try:
                _ai_cfg_path2 = _BASE_DIR / "data" / "addon_ai_assistant_config.json"
                if _ai_cfg_path2.exists():
                    _ai_cfg2 = json.loads(_ai_cfg_path2.read_text(encoding="utf-8"))
                    pcfg2 = _ai_cfg2.get("providers", {}).get("custom", {})
                    result2["config"] = {
                        "base_url": pcfg2.get("base_url", ""),
                        "auth_type": pcfg2.get("auth_type", ""),
                        "model": pcfg2.get("model", ""),
                    }
                    burl2 = (pcfg2.get("base_url") or "").rstrip("/")
                    atype2 = pcfg2.get("auth_type", "openai")
                    if burl2:
                        probe_url2 = burl2 + ("/v1/messages" if atype2 == "anthropic" else "/v1/chat/completions")
                        pl2 = json.dumps({"model": pcfg2.get("model", "test"), "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]}).encode()
                        hdrs2 = ({"Content-Type": "application/json", "x-api-key": pcfg2.get("api_key", "x"), "anthropic-version": "2023-06-01"} if atype2 == "anthropic"
                                 else {"Content-Type": "application/json", "Authorization": f"Bearer {pcfg2.get('api_key', 'x')}"})
                        try:
                            req2 = _ureq2.Request(probe_url2, data=pl2, headers=hdrs2, method="POST")
                            with _ureq2.urlopen(req2, timeout=8) as r2:
                                result2["probe"] = {"url": probe_url2, "status": r2.status, "body": r2.read(300).decode("utf-8", errors="replace")}
                        except _uerr2.HTTPError as he2:
                            result2["probe"] = {"url": probe_url2, "status": he2.code, "body": he2.read(300).decode("utf-8", errors="replace")}
                        except Exception as pe2:
                            result2["probe"] = {"url": probe_url2, "error": f"{type(pe2).__name__}: {pe2}"}
            except Exception as ex2:
                result2["error"] = f"{type(ex2).__name__}: {ex2}"
            _send_json_response(self, result2)
        
        elif path_part == "/api/ai-assistant/status":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.get_status())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "available": False})
        
        elif path_part == "/api/ai-assistant/config":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.get_config())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/ai-assistant/usage":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.get_usage())
            except Exception as e:
                _send_json_response(self, {"error": str(e), "total_calls": 0})
        
        elif path_part == "/api/ai-assistant/providers":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                engine = ai_mod._get_engine()
                if engine:
                    _send_json_response(self, {"providers": engine.list_available_providers(ai_mod._config.config)})
                else:
                    _send_json_response(self, {"providers": {}, "error": "Engine non chargé"})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "providers": {}})
        
        elif path_part == "/api/ai-assistant/analyses":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, {"analyses": ai_mod.list_analyses()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "analyses": []})
        
        elif path_part == "/api/ai-assistant/health":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, {"health": ai_mod.get_health()})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "health": {}})
        
        elif path_part == "/api/ai-assistant/export":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                _send_json_response(self, ai_mod.export_config())
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/ai-assistant/suggestions":
            try:
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                site = params.get("site", [""])[0]
                # Return pending suggestions for the given site
                pending_path = _DATA_DIR / "ai_pending_suggestions.json"
                if pending_path.exists():
                    with open(pending_path, "r", encoding="utf-8") as f:
                        pending = json.load(f)
                    if site:
                        pending = [s for s in pending if site.lower() in s.get("step_name", "").lower()]
                    _send_json_response(self, {"suggestions": pending[-20:]})
                else:
                    _send_json_response(self, {"suggestions": []})
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/ai-assistant/chat/stream":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                parsed = urlparse(self.path)
                params = parse_qs(parsed.query)
                message = params.get("message", [""])[0]
                history_raw = params.get("history", ["[]"])[0]
                try:
                    history = json.loads(history_raw)
                except Exception:
                    history = []
        
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("Access-Control-Allow-Origin", _get_allowed_origin(self.headers.get("Origin")))
                self.end_headers()
        
                for chunk in ai_mod.ai_stream_chat(message=message, history=history):
                    data = json.dumps(chunk, ensure_ascii=False)
                    self.wfile.write(f"data: {data}\n\n".encode("utf-8"))
                    self.wfile.flush()
            except Exception as e:
                try:
                    err_data = json.dumps({"error": str(e), "done": True}, ensure_ascii=False)
                    self.wfile.write(f"data: {err_data}\n\n".encode("utf-8"))
                    self.wfile.flush()
                except Exception:
                    pass
        
        # === Browser Use API (GET) ===
        return True

    elif method == "POST":
        if path_part == "/api/ai-assistant/chat":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                message = body.get("message", "") if body else ""
                history = body.get("history", []) if body else []
                context = body.get("context") if body else None
                result = ai_mod.ai_chat(message=message, history=history, context=context)
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/ai-assistant/config":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                result = ai_mod.update_config(body or {})
                _send_json_response(self, {"success": True, "config": result})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/ai-assistant/test-connection":
            try:
                provider = body.get("provider") if body else None
                config_override = body.get("config_override") if body else None
                # IMPORTANT: _probe_info doit être défini AVANT tout print() pour éviter
                # NameError dans le bloc except si stdout est cassé (BrokenPipeError)
                _probe_info = None
                try:
                    print(f"[DIAG] test-connection provider={provider!r} config_override_keys={list((config_override or {}).keys())}", flush=True)
                except Exception:
                    pass
        
                # ── Sonde directe (stdlib pur, indépendante du moteur LLM) ──────────
                # Pour le provider custom, on sonde le port AVANT d'appeler le SDK.
                # Fonctionne avec ou sans config_override (fallback sur la config disque).
                _probe_cfg = config_override or {}
                if provider == "custom" and not _probe_cfg.get("base_url"):
                    # Pas de config_override — lire la config sauvegardée sur disque
                    try:
                        _ai_cfg_path = _BASE_DIR / "data" / "addon_ai_assistant_config.json"
                        if _ai_cfg_path.exists():
                            _ai_cfg = json.loads(_ai_cfg_path.read_text(encoding="utf-8"))
                            _probe_cfg = _ai_cfg.get("providers", {}).get("custom", {})
                    except Exception:
                        pass
                if provider == "custom" and _probe_cfg:
                    import urllib.request as _ureq, urllib.error as _uerr, socket as _sock
                    _burl = (_probe_cfg.get("base_url") or "").rstrip("/")
                    _atype = _probe_cfg.get("auth_type", "openai")
                    _akey = _probe_cfg.get("api_key", "") or ""
                    _model = _probe_cfg.get("model", "test")
                    if _burl:
                        _probe_url = _burl + ("/v1/messages" if _atype == "anthropic" else "/v1/chat/completions")
                        _headers = {"Content-Type": "application/json"}
                        if _atype == "anthropic":
                            _headers["x-api-key"] = _akey
                            _headers["anthropic-version"] = "2023-06-01"
                            _payload = json.dumps({"model": _model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}).encode()
                        else:
                            _headers["Authorization"] = f"Bearer {_akey}"
                            _payload = json.dumps({"model": _model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}).encode()
                        try: print(f"[DIAG] Sonde sur {_probe_url} (auth_type={_atype!r})", flush=True)
                        except Exception: pass
                        try:
                            _req = _ureq.Request(_probe_url, data=_payload, headers=_headers, method="POST")
                            with _ureq.urlopen(_req, timeout=8) as _r:
                                _body_txt = _r.read(500).decode("utf-8", errors="replace")
                                _status = _r.status
                            _probe_info = f"Sonde HTTP: status={_status}\nRéponse: {_body_txt[:300]}"
                            try: print(f"[DIAG] Sonde OK: status={_status} body={_body_txt[:200]!r}", flush=True)
                            except Exception: pass
                        except _uerr.HTTPError as _he:
                            _body_txt = _he.read(500).decode("utf-8", errors="replace")
                            _probe_info = f"Sonde HTTP: status={_he.code}\nRéponse: {_body_txt[:300]}"
                            try: print(f"[DIAG] Sonde HTTPError: status={_he.code} body={_body_txt[:200]!r}", flush=True)
                            except Exception: pass
                        except _uerr.URLError as _ue:
                            _reason = str(_ue.reason)
                            try: print(f"[DIAG] Sonde URLError: {type(_ue.reason).__name__}: {_reason}", flush=True)
                            except Exception: pass
                            _diag = (
                                f"CONNEXION REFUSÉE — rien n'écoute sur {_burl}" if isinstance(_ue.reason, ConnectionRefusedError)
                                else f"TIMEOUT (8s) — serveur ne répond pas" if isinstance(_ue.reason, _sock.timeout)
                                else f"ERREUR RÉSEAU: {_reason}"
                            )
                            _send_json_response(self, {
                                "ok": False,
                                "provider": provider,
                                "error": (
                                    f"DIAGNOSTIC (sonde directe):\n"
                                    f"{_diag}\n\n"
                                    f"URL testée: {_probe_url}\n"
                                    f"Détail: {_reason}"
                                ),
                            })
                            return
                        except Exception as _pe:
                            _probe_info = f"Sonde: {type(_pe).__name__}: {_pe}"
                            try: print(f"[DIAG] Sonde Exception: {type(_pe).__name__}: {_pe}", flush=True)
                            except Exception: pass
        
                # ── Appel au moteur LLM (avec rechargement forcé) ────────────────────
                ai_mod = _load_addon_module("addon-ai-assistant")
                if hasattr(ai_mod, "_engine_module"):
                    ai_mod._engine_module = None
                result = ai_mod.ai_test_connection(provider, config_override=config_override)
        
                # Toujours inclure la probe info dans la réponse (succès ou échec)
                if _probe_info:
                    if result.get("ok"):
                        result["probe"] = _probe_info
                    else:
                        result["error"] = f"{result.get('error', 'Échec')}\n\n── Sonde directe ──\n{_probe_info}"
        
                # ── Log fichier pour diagnostic (lisible sans console) ───────────────
                try:
                    _dbg = {
                        "server_version": _SERVER_START_TIME,
                        "provider": provider,
                        "config_override_keys": list((config_override or {}).keys()),
                        "probe_info": _probe_info,
                        "result_ok": result.get("ok"),
                        "result_error": result.get("error", ""),
                        "result_error_length": len(result.get("error", "")),
                    }
                    (_DATA_DIR / "debug_ai_test.json").write_text(
                        json.dumps(_dbg, indent=2, default=str), encoding="utf-8"
                    )
                except Exception:
                    pass
        
                _send_json_response(self, result)
            except Exception as e:
                import traceback as _tb
                _err_str = f"{type(e).__name__}: {e}"
                if _probe_info:
                    _err_str += f"\n\n── Sonde directe ──\n{_probe_info}"
                # Log l'erreur dans le fichier debug
                try:
                    _dbg_err = {
                        "server_version": _SERVER_START_TIME,
                        "exception": _err_str,
                        "traceback": _tb.format_exc()[-1000:],
                    }
                    (_DATA_DIR / "debug_ai_test.json").write_text(
                        json.dumps(_dbg_err, indent=2, default=str), encoding="utf-8"
                    )
                except Exception:
                    pass
                _send_json_response(self, {"ok": False, "error": _err_str})
        
        elif path_part == "/api/ai-assistant/analyze-session":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                session_path = body.get("session_path", "") if body else ""
                session_data = body.get("session_data") if body else None
                if not session_data and session_path:
                    from pathlib import Path as _Path
                    sp = _Path(session_path).resolve()
                    # Validate path is within project directory
                    if str(sp).startswith(str(_BASE_DIR.resolve())) and sp.exists():
                        with open(sp, "r", encoding="utf-8") as f:
                            session_data = json.load(f)
                if not session_data:
                    # Try last recording
                    last_rec_path = _DATA_DIR / "last_recorder.json"
                    if last_rec_path.exists():
                        with open(last_rec_path, "r", encoding="utf-8") as f:
                            last_rec = json.load(f)
                        rec_dir = last_rec.get("recording_dir", "")
                        if rec_dir:
                            sess_file = _Path(rec_dir) / "session.json"
                            if sess_file.exists():
                                with open(sess_file, "r", encoding="utf-8") as f:
                                    session_data = json.load(f)
                if session_data:
                    result = ai_mod.ai_analyze_session(session_data)
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, {"error": "Aucune session trouvée"}, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/ai-assistant/review-config":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                config_data = body.get("config") if body else None
                config_name = body.get("config_name", "") if body else ""
                if not config_data and config_name:
                    cfg_path = _CONFIGS_DIR / config_name
                    if cfg_path.exists():
                        with open(cfg_path, "r", encoding="utf-8") as f:
                            config_data = json.load(f)
                if config_data:
                    result = ai_mod.ai_review_config(config_data)
                    _send_json_response(self, result)
                else:
                    _send_json_response(self, {"error": "Aucune config fournie"}, 400)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        elif path_part == "/api/ai-assistant/feedback":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                task = body.get("task", "") if body else ""
                context_hash = body.get("context_hash", "") if body else ""
                suggestion = body.get("suggestion", {}) if body else {}
                accepted = body.get("accepted", False) if body else False
                ok = ai_mod.record_feedback(task, context_hash, suggestion, accepted)
                _send_json_response(self, {"success": ok})
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/ai-assistant/import":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                result = ai_mod.import_config(body or {})
                _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/ai-assistant/install-deps":
            try:
                from src.addons_loader import AddonsLoader
                loader = AddonsLoader()
                manifest = loader.load_manifest("ai-assistant")
                if not manifest:
                    _send_json_response(self, {"error": "Manifest non trouvé", "success": False})
                else:
                    results = loader.install_optional_dependencies(manifest)
                    all_ok = any(results.values()) if results else False
                    _send_json_response(self, {
                        "success": all_ok,
                        "results": results,
                        "message": "Dépendances installées" if all_ok else "Aucune dépendance installée"
                    })
            except Exception as e:
                _send_json_response(self, {"error": str(e), "success": False})
        
        elif path_part == "/api/ai-assistant/analyze-page":
            try:
                ai_mod = _load_addon_module("addon-ai-assistant")
                target_url = body.get("url", "") if body else ""
                analysis_type = body.get("type", "all") if body else "all"
                if not target_url:
                    _send_json_response(self, {"error": "URL requise"}, 400)
                else:
                    # Use suggest_selector with URL context
                    result = ai_mod.ai_suggest_selector({
                        "url": target_url,
                        "analysis_type": analysis_type,
                        "source": "dashboard",
                    })
                    _send_json_response(self, result)
            except Exception as e:
                _send_json_response(self, {"error": str(e)})
        
        # === Browser Use API (POST) ===
        return True

    elif method == "DELETE":
        pass

    return False  # Route non reconnue
