#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM Engine — Multi-provider abstraction for Swiftfox AI Assistant.

3 provider classes handle 8+ providers:
  - AnthropicProvider  (Anthropic)
  - GeminiProvider     (Google Gemini)
  - OpenAICompatibleProvider  (OpenAI, Mistral, Groq, OpenRouter, Ollama, Custom)
"""

import hashlib
import json
import logging
import os
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

_logger = logging.getLogger("addon-ai-assistant")

# ---------------------------------------------------------------------------
# System prompts
# ---------------------------------------------------------------------------

SYSTEM_SESSION_ANALYSIS = """Tu es un expert en automatisation web et test e-commerce.
Analyse cette session d'enregistrement (recording) et fournis:
1. Un résumé concis des actions effectuées
2. Les phases détectées (navigation, formulaire, paiement, confirmation)
3. Les problèmes potentiels (sélecteurs fragiles, steps manquants, timings)
4. Des recommandations pour améliorer la robustesse

Réponds en JSON avec les clés: summary, phases, issues (array of {type, severity, detail, selector?}), recommendations (array of strings).
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_STEP_FIX = """Tu es un expert en sélecteurs CSS/XPath et en automatisation Playwright.
Un step de checkout a échoué. Analyse le diagnostic, les candidats trouvés et le DOM, puis suggère un fix.

Réponds en JSON avec les clés: suggestion (texte court), selector (le sélecteur proposé), confidence (0-100), reasoning (explication).
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_CONFIG_REVIEW = """Tu es un expert en configuration de sites e-commerce pour l'automatisation.
Analyse cette configuration de site et évalue sa qualité.

Réponds en JSON avec les clés: score (0-100), issues (array of {type, severity, detail, fix?}), improvements (array of strings).
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_FIELD_INFERENCE = """Tu es un expert en formulaires web et e-commerce.
A partir du contexte d'un champ de formulaire (label, name, placeholder, type, autocomplete, position), identifie le type de champ standard.

Types valides: email, first_name, last_name, phone, address_line1, address_line2, city, state, postal_code, country, card_number, card_expiry, card_cvv, card_holder, company, vat_number, birthdate, password, username, gender, title, national_id, coupon_code, notes, other

Reponds en JSON: {field_type, confidence (0-100), reasoning}.
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_PSP_DETECTION = """Tu es un expert en systemes de paiement en ligne (PSP).
A partir du DOM d'une iframe de paiement, identifie le PSP utilise.

PSPs connus: stripe, adyen, braintree, paypal, mollie, klarna, worldpay, ingenico, checkout_com, square, sagepay, authorize_net, ngenius, 2checkout, hipay, paytr, iyzico, payu, razorpay, mercadopago

Reponds en JSON: {psp_name, confidence (0-100), indicators (array of strings)}.
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_PHASE_DETECTION = """Tu es un expert en parcours e-commerce (checkout flows).
A partir des evenements captures (navigations, clics, saisies) et des URLs, identifie les phases du checkout.

Phases standard: cart, shipping_info, shipping_method, billing, payment, review, confirmation

Reponds en JSON: {phases (array of {name, start_event_index, end_event_index, url_pattern, confidence}), flow_type ("single_page"|"multi_page"|"wizard")}.
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_CONFIG_FROM_URL = """Tu es un expert en configuration de sites e-commerce pour l'automatisation.
A partir d'une URL de site, genere un draft de configuration.

Reponds en JSON: {site_name, domain, site_type ("ecommerce"|"donation"|"booking"), probable_platform, probable_psp, phases_order (array), metadata}.
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_SELECTOR_SUGGESTION = """Tu es un expert en selecteurs CSS/XPath pour l'automatisation Playwright.
Un selecteur est casse. A partir du contexte (ancien selecteur, nom du champ, snapshot DOM), propose un nouveau selecteur robuste.

Privilegier: data-testid, aria-label, name, role + text, CSS stables.
Eviter: IDs dynamiques, nth-child fragiles, classes CSS generees.

Reponds en JSON: {selector, confidence (0-100), reasoning, alternatives (array of strings)}.
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_SESSION_SUMMARY = """Tu es un expert en automatisation e-commerce.
Genere un resume en langage naturel d'une session d'enregistrement.

Reponds en JSON: {summary (texte 2-3 phrases), strengths (array), weaknesses (array), recommendations (array), coverage_pct (0-100)}.
Ne mets PAS de markdown code blocks autour du JSON."""

SYSTEM_CHAT = """Tu es l'assistant IA de Swiftfox, un outil d'automatisation e-commerce.
Tu aides l'utilisateur avec:
- L'analyse de checkouts (succès/échecs)
- L'optimisation des configurations de sites
- Le debugging de sélecteurs et de steps
- Les bonnes pratiques d'automatisation web

Réponds de manière concise et actionnable en français. Si tu reçois du contexte Swiftfox (métriques, erreurs, configs), utilise-le dans ta réponse."""

# ---------------------------------------------------------------------------
# Eco-models for auto-downgrade
# ---------------------------------------------------------------------------

ECO_MODELS: Dict[str, str] = {
    "anthropic": "claude-haiku-4-5-20251001",
    "openai": "gpt-4o-mini",
    "gemini": "gemini-2.0-flash",
    "mistral": "mistral-small-latest",
    "groq": "llama-3.1-8b-instant",
    "openrouter": "auto",
}

# Vision-capable providers
VISION_CAPABLE = {"anthropic", "openai", "gemini", "openrouter"}

# Base URLs for OpenAI-compatible providers
PROVIDER_BASE_URLS: Dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "mistral": "https://api.mistral.ai/v1",
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}

# Cost per 1M tokens (input, output) in USD — approximate
MODEL_COSTS: Dict[str, Tuple[float, float]] = {
    "claude-sonnet-4-5-20250929": (3.0, 15.0),
    "claude-haiku-4-5-20251001": (0.80, 4.0),
    "gpt-4o": (2.50, 10.0),
    "gpt-4o-mini": (0.15, 0.60),
    "gemini-2.0-flash": (0.075, 0.30),
    "mistral-large-latest": (2.0, 6.0),
    "mistral-small-latest": (0.20, 0.60),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "llama-3.1-8b-instant": (0.05, 0.08),
}


# ---------------------------------------------------------------------------
# Abstract base provider
# ---------------------------------------------------------------------------

class LLMProvider(ABC):
    """Abstract LLM provider interface."""

    name: str = ""

    @abstractmethod
    def call(
        self,
        system: str,
        messages: List[Dict],
        max_tokens: int = 4096,
        temperature: float = 0.3,
        image_b64: Optional[str] = None,
        prompt_caching: bool = False,
    ) -> Dict[str, Any]:
        """
        Call the LLM.

        Returns: {text, usage: {input_tokens, output_tokens}, model, stop_reason}
        """
        raise NotImplementedError

    def stream(
        self,
        system: str,
        messages: List[Dict],
        max_tokens: int = 4096,
        temperature: float = 0.3,
    ) -> Generator[Dict, None, None]:
        """Stream response. Yields {delta, done, usage?}. Default: non-streaming fallback."""
        result = self.call(system, messages, max_tokens, temperature)
        yield {"delta": result.get("text", ""), "done": True, "usage": result.get("usage")}

    def supports_vision(self) -> bool:
        return self.name in VISION_CAPABLE


# ---------------------------------------------------------------------------
# Anthropic OAuth token refresh
# ---------------------------------------------------------------------------

_ANTHROPIC_OAUTH_CLIENT_ID = "9d1c250a-e61b-44d9-88ed-5944d1962f5e"
_ANTHROPIC_TOKEN_ENDPOINT = "https://console.anthropic.com/v1/oauth/token"
_TOKEN_REFRESH_BUFFER_S = 600  # Refresh 10 min before expiry


class _OAuthTokenManager:
    """Manage Anthropic OAuth access/refresh tokens (like OpenClaw)."""

    def __init__(self, access_token: str, refresh_token: str = "",
                 expires_at: float = 0, on_refresh=None):
        self.access_token = access_token
        self.refresh_token = refresh_token
        self.expires_at = expires_at  # unix timestamp (seconds)
        self._on_refresh = on_refresh  # callback to persist new tokens
        self._lock = threading.Lock()

    @classmethod
    def from_claude_credentials(cls, on_refresh=None) -> Optional["_OAuthTokenManager"]:
        """Try to load tokens from ~/.claude/.credentials.json."""
        creds_path = Path.home() / ".claude" / ".credentials.json"
        if not creds_path.exists():
            return None
        try:
            data = json.loads(creds_path.read_text(encoding="utf-8"))
            oauth = data.get("claudeAiOauth", data)
            at = oauth.get("accessToken", "")
            rt = oauth.get("refreshToken", "")
            ea = oauth.get("expiresAt", 0)
            if not at:
                return None
            # expiresAt is in milliseconds in the credentials file
            expires_at_s = ea / 1000 if ea > 1e12 else ea
            return cls(access_token=at, refresh_token=rt,
                       expires_at=expires_at_s, on_refresh=on_refresh)
        except Exception as e:
            _logger.debug(f"[oauth] Cannot read credentials: {e}")
            return None

    def is_expired(self) -> bool:
        if not self.expires_at:
            return False  # No expiry known, assume valid
        return time.time() > (self.expires_at - _TOKEN_REFRESH_BUFFER_S)

    def ensure_valid(self) -> str:
        """Return a valid access token, refreshing if needed."""
        if not self.is_expired():
            return self.access_token
        if not self.refresh_token:
            _logger.warning("[oauth] Token expired but no refresh_token available")
            return self.access_token
        with self._lock:
            # Double-check after lock
            if not self.is_expired():
                return self.access_token
            self._refresh()
        return self.access_token

    def _refresh(self):
        """Exchange refresh_token for new access_token."""
        _logger.info("[oauth] Refreshing Anthropic OAuth token...")
        body = urllib.parse.urlencode({
            "grant_type": "refresh_token",
            "refresh_token": self.refresh_token,
            "client_id": _ANTHROPIC_OAUTH_CLIENT_ID,
        }).encode("utf-8")
        req = urllib.request.Request(
            _ANTHROPIC_TOKEN_ENDPOINT,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            new_at = data.get("access_token", "")
            new_rt = data.get("refresh_token", self.refresh_token)
            expires_in = data.get("expires_in", 86400)
            if new_at:
                self.access_token = new_at
                self.refresh_token = new_rt
                self.expires_at = time.time() + expires_in
                _logger.info(f"[oauth] Token refreshed, expires in {expires_in}s")
                self._persist()
            else:
                _logger.error("[oauth] Refresh response missing access_token")
        except Exception as e:
            _logger.error(f"[oauth] Token refresh failed: {e}")

    def _persist(self):
        """Save refreshed tokens back."""
        # 1) Update ~/.claude/.credentials.json
        creds_path = Path.home() / ".claude" / ".credentials.json"
        try:
            if creds_path.exists():
                data = json.loads(creds_path.read_text(encoding="utf-8"))
            else:
                data = {}
            oauth = data.get("claudeAiOauth", data)
            oauth["accessToken"] = self.access_token
            oauth["refreshToken"] = self.refresh_token
            oauth["expiresAt"] = int(self.expires_at * 1000)  # back to ms
            if "claudeAiOauth" in data:
                data["claudeAiOauth"] = oauth
            creds_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            _logger.debug(f"[oauth] Cannot update credentials file: {e}")
        # 2) Notify callback (to update addon config)
        if self._on_refresh:
            try:
                self._on_refresh(self.access_token, self.refresh_token, self.expires_at)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Anthropic Provider
# ---------------------------------------------------------------------------

class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str, credential_type: str = "api_key",
                 token_manager: Optional[_OAuthTokenManager] = None,
                 base_url: Optional[str] = None):
        self._credential_type = credential_type
        self._token_manager = token_manager
        self._base_url = base_url
        try:
            import anthropic
            kwargs: Dict[str, Any] = {}
            if base_url:
                kwargs["base_url"] = base_url
            if credential_type == "setup_token":
                token = token_manager.ensure_valid() if token_manager else api_key
                self._client = anthropic.Anthropic(auth_token=token, **kwargs)
            else:
                self._client = anthropic.Anthropic(api_key=api_key, **kwargs)
        except ImportError:
            raise ImportError("SDK 'anthropic' non installé")

    def _refresh_client_if_needed(self):
        """Refresh the client's auth token before API calls."""
        if self._token_manager and self._credential_type == "setup_token":
            if self._token_manager.is_expired():
                new_token = self._token_manager.ensure_valid()
                import anthropic
                kwargs: Dict[str, Any] = {}
                if self._base_url:
                    kwargs["base_url"] = self._base_url
                self._client = anthropic.Anthropic(auth_token=new_token, **kwargs)

    def call(self, system, messages, max_tokens=4096, temperature=0.3,
             image_b64=None, prompt_caching=False):
        import anthropic
        self._refresh_client_if_needed()

        # Build messages with optional vision
        api_messages = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "user" and image_b64:
                api_messages.append({
                    "role": "user",
                    "content": [
                        {"type": "image", "source": {
                            "type": "base64", "media_type": "image/png", "data": image_b64
                        }},
                        {"type": "text", "text": content},
                    ],
                })
                image_b64 = None  # Only attach to first user message
            else:
                api_messages.append({"role": role, "content": content})

        # System prompt with optional caching
        system_param = system
        if prompt_caching:
            system_param = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]

        try:
            response = self._client.messages.create(
                model=self._model if hasattr(self, "_model") else "claude-sonnet-4-5-20250929",
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_param,
                messages=api_messages,
            )
        except anthropic.AuthenticationError as e:
            if self._credential_type == "setup_token":
                _logger.warning(
                    "[ai-assistant] Setup token rejeté (401). "
                    "Utilisez une API key standard: https://console.anthropic.com/settings/keys"
                )
            raise

        text = ""
        if response.content:
            text = response.content[0].text

        return {
            "text": text,
            "usage": {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            },
            "model": response.model,
            "stop_reason": response.stop_reason,
        }

    def stream(self, system, messages, max_tokens=4096, temperature=0.3):
        self._refresh_client_if_needed()
        # Use plain string for system if using a custom base_url proxy (cache_control may not be supported)
        base_url = getattr(self, "_base_url", None) or getattr(self._client, "base_url", None)
        is_custom_proxy = base_url and "anthropic.com" not in str(base_url)
        if is_custom_proxy:
            system_param = system
        else:
            system_param = [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]

        api_messages = [{"role": m.get("role", "user"), "content": m.get("content", "")}
                        for m in messages]

        try:
            with self._client.messages.stream(
                model=self._model if hasattr(self, "_model") else "claude-sonnet-4-5-20250929",
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_param,
                messages=api_messages,
            ) as stream:
                for text in stream.text_stream:
                    yield {"delta": text, "done": False}
                final = stream.get_final_message()
                yield {
                    "delta": "",
                    "done": True,
                    "usage": {
                        "input_tokens": final.usage.input_tokens,
                        "output_tokens": final.usage.output_tokens,
                    },
                }
        except Exception as e:
            yield {"delta": "", "done": True, "error": str(e)}


# ---------------------------------------------------------------------------
# OpenAI-Compatible Provider (handles 6 providers)
# ---------------------------------------------------------------------------

class OpenAICompatibleProvider(LLMProvider):

    def __init__(self, name: str, base_url: str, api_key: str = "",
                 auth_type: str = "openai", extra_headers: Optional[Dict] = None):
        self.name = name
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._auth_type = auth_type
        self._extra_headers = extra_headers or {}
        self._client = None

        # Try to use openai SDK if available
        try:
            import openai
            kwargs = {"base_url": self._base_url}
            hdr = dict(extra_headers) if extra_headers else {}

            if auth_type == "anthropic" and api_key:
                # Anthropic-style auth: send x-api-key header, not Bearer
                kwargs["api_key"] = "not-needed"
                hdr["x-api-key"] = api_key
                hdr["anthropic-version"] = "2023-06-01"
            elif api_key:
                kwargs["api_key"] = api_key
            else:
                kwargs["api_key"] = "not-needed"

            # OpenRouter specific headers
            if name == "openrouter":
                hdr["HTTP-Referer"] = "https://swiftfox.app"
                hdr["X-Title"] = "Swiftfox"

            if hdr:
                kwargs["default_headers"] = hdr
            self._client = openai.OpenAI(**kwargs)
        except ImportError:
            pass  # Will use HTTP direct

    def call(self, system, messages, max_tokens=4096, temperature=0.3,
             image_b64=None, prompt_caching=False):
        api_messages = [{"role": "system", "content": system}]
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "user" and image_b64:
                api_messages.append({
                    "role": "user",
                    "content": [
                        {"type": "text", "text": content},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/png;base64,{image_b64}"
                        }},
                    ],
                })
                image_b64 = None
            else:
                api_messages.append({"role": role, "content": content})

        if self._client:
            return self._call_sdk(api_messages, max_tokens, temperature)
        return self._call_http(api_messages, max_tokens, temperature)

    def _call_sdk(self, api_messages, max_tokens, temperature):
        response = self._client.chat.completions.create(
            model=self._model if hasattr(self, "_model") else "gpt-4o",
            messages=api_messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        choice = response.choices[0]
        usage = response.usage
        return {
            "text": choice.message.content or "",
            "usage": {
                "input_tokens": usage.prompt_tokens if usage else 0,
                "output_tokens": usage.completion_tokens if usage else 0,
            },
            "model": response.model,
            "stop_reason": choice.finish_reason,
        }

    def _call_http(self, api_messages, max_tokens, temperature):
        """HTTP fallback when openai SDK is not installed."""
        url = f"{self._base_url}/chat/completions"
        headers = {"Content-Type": "application/json"}

        if self._auth_type == "openai" and self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        elif self._auth_type == "anthropic" and self._api_key:
            headers["x-api-key"] = self._api_key
            headers["anthropic-version"] = "2023-06-01"

        if self.name == "openrouter":
            headers["HTTP-Referer"] = "https://swiftfox.app"
            headers["X-Title"] = "Swiftfox"

        headers.update(self._extra_headers)

        payload = {
            "model": self._model if hasattr(self, "_model") else "gpt-4o",
            "messages": api_messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"HTTP {e.code}: {body[:500]}") from e

        choice = data.get("choices", [{}])[0]
        usage = data.get("usage", {})
        return {
            "text": choice.get("message", {}).get("content", ""),
            "usage": {
                "input_tokens": usage.get("prompt_tokens", 0),
                "output_tokens": usage.get("completion_tokens", 0),
            },
            "model": data.get("model", ""),
            "stop_reason": choice.get("finish_reason", ""),
        }

    def stream(self, system, messages, max_tokens=4096, temperature=0.3):
        if not self._client:
            # Fallback: non-streaming
            result = self.call(system, messages, max_tokens, temperature)
            yield {"delta": result.get("text", ""), "done": True, "usage": result.get("usage")}
            return

        api_messages = [{"role": "system", "content": system}]
        for msg in messages:
            api_messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})

        try:
            stream_resp = self._client.chat.completions.create(
                model=self._model if hasattr(self, "_model") else "gpt-4o",
                messages=api_messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True,
            )
            for chunk in stream_resp:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield {"delta": chunk.choices[0].delta.content, "done": False}
            yield {"delta": "", "done": True}
        except Exception as e:
            yield {"delta": "", "done": True, "error": str(e)}

    def supports_vision(self):
        return self.name in VISION_CAPABLE


# ---------------------------------------------------------------------------
# Gemini Provider
# ---------------------------------------------------------------------------

class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str):
        try:
            from google import genai
            self._client = genai.Client(api_key=api_key)
        except ImportError:
            raise ImportError("SDK 'google-genai' non installé")

    def call(self, system, messages, max_tokens=4096, temperature=0.3,
             image_b64=None, prompt_caching=False):
        from google.genai import types

        contents = []
        for msg in messages:
            role = "user" if msg.get("role") == "user" else "model"
            parts = []
            if role == "user" and image_b64:
                import base64
                parts.append(types.Part.from_bytes(
                    data=base64.b64decode(image_b64),
                    mime_type="image/png",
                ))
                image_b64 = None
            parts.append(types.Part.from_text(text=msg.get("content", "")))
            contents.append(types.Content(role=role, parts=parts))

        model_name = self._model if hasattr(self, "_model") else "gemini-2.0-flash"

        response = self._client.models.generate_content(
            model=model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=max_tokens,
                temperature=temperature,
            ),
        )

        text = response.text or ""
        usage_meta = response.usage_metadata
        return {
            "text": text,
            "usage": {
                "input_tokens": usage_meta.prompt_token_count if usage_meta else 0,
                "output_tokens": usage_meta.candidates_token_count if usage_meta else 0,
            },
            "model": model_name,
            "stop_reason": "end_turn",
        }

    def stream(self, system, messages, max_tokens=4096, temperature=0.3):
        from google.genai import types

        contents = []
        for msg in messages:
            role = "user" if msg.get("role") == "user" else "model"
            contents.append(types.Content(
                role=role,
                parts=[types.Part.from_text(text=msg.get("content", ""))],
            ))

        model_name = self._model if hasattr(self, "_model") else "gemini-2.0-flash"

        try:
            for chunk in self._client.models.generate_content_stream(
                model=model_name,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    max_output_tokens=max_tokens,
                    temperature=temperature,
                ),
            ):
                if chunk.text:
                    yield {"delta": chunk.text, "done": False}
            yield {"delta": "", "done": True}
        except Exception as e:
            yield {"delta": "", "done": True, "error": str(e)}

    def supports_vision(self):
        return True


# ---------------------------------------------------------------------------
# Provider factory
# ---------------------------------------------------------------------------
_provider_instances: Dict[str, LLMProvider] = {}


def _get_credential_for(provider: str, config: Dict) -> Optional[Tuple[str, str]]:
    """Resolve credential from env or config."""
    env_vars = {
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "gemini": "GOOGLE_API_KEY",
        "mistral": "MISTRAL_API_KEY",
        "groq": "GROQ_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
    }
    env_var = env_vars.get(provider)
    if env_var:
        val = os.environ.get(env_var, "").strip()
        if val:
            return ("env", val)

    pcfg = config.get("providers", {}).get(provider, {})
    api_key = pcfg.get("api_key", "").strip()
    if api_key:
        return ("api_key", api_key)

    if provider == "anthropic":
        st = pcfg.get("setup_token", "").strip()
        if st:
            return ("setup_token", st)

    if provider == "ollama":
        return ("none", "")
    if provider == "custom" and pcfg.get("auth_type") == "none":
        return ("none", "")

    return None


def get_provider(name: str, config: Dict) -> LLMProvider:
    """
    Get or create a provider instance.
    Provider instances are cached.
    """
    cache_key = f"{name}_{id(config)}"
    if cache_key in _provider_instances:
        return _provider_instances[cache_key]

    cred = _get_credential_for(name, config)
    if cred is None and name not in ("ollama", "custom"):
        raise ValueError(f"Aucun credential pour le provider '{name}'")

    pcfg = config.get("providers", {}).get(name, {})
    model = pcfg.get("model", "")

    provider: LLMProvider

    if name == "anthropic":
        cred_type, cred_val = cred
        token_mgr = None
        if cred_type == "setup_token":
            # Try to build a token manager with refresh capability
            token_mgr = _OAuthTokenManager.from_claude_credentials()
            if token_mgr is None:
                # No credentials file — use token as-is without refresh
                token_mgr = _OAuthTokenManager(access_token=cred_val)
            elif token_mgr.access_token != cred_val:
                # Config token differs from credentials file — prefer config
                token_mgr.access_token = cred_val
        provider = AnthropicProvider(
            api_key=cred_val, credential_type=cred_type, token_manager=token_mgr,
        )
        provider._model = model or "claude-sonnet-4-5-20250929"

    elif name == "gemini":
        _, cred_val = cred
        provider = GeminiProvider(api_key=cred_val)
        provider._model = model or "gemini-2.0-flash"

    elif name in ("openai", "mistral", "groq", "openrouter"):
        _, cred_val = cred if cred else ("", "")
        base_url = PROVIDER_BASE_URLS.get(name, "https://api.openai.com/v1")
        provider = OpenAICompatibleProvider(
            name=name, base_url=base_url, api_key=cred_val,
        )
        defaults = {"openai": "gpt-4o", "mistral": "mistral-large-latest",
                     "groq": "llama-3.3-70b-versatile", "openrouter": "auto"}
        provider._model = model or defaults.get(name, "gpt-4o")

    elif name == "ollama":
        base_url = pcfg.get("base_url", "http://localhost:11434")
        # Ollama supports /v1/chat/completions (OpenAI compat)
        provider = OpenAICompatibleProvider(
            name="ollama",
            base_url=f"{base_url.rstrip('/')}/v1",
            api_key="ollama",
            auth_type="none",
        )
        provider._model = model or "llama3"

    elif name == "custom":
        base_url = pcfg.get("base_url", "")
        if not base_url:
            raise ValueError("Custom provider: base_url requis")
        auth_type = pcfg.get("auth_type", "openai")
        _, cred_val = cred if cred else ("", "")

        if auth_type == "anthropic":
            # Custom provider speaking Anthropic API (/v1/messages format)
            provider = AnthropicProvider(
                api_key=cred_val,
                credential_type="api_key",
                base_url=base_url,
            )
            provider._model = model or "claude-sonnet-4-5-20250929"
        else:
            extra_headers = pcfg.get("headers", {})
            provider = OpenAICompatibleProvider(
                name="custom",
                base_url=base_url,
                api_key=cred_val,
                auth_type=auth_type,
                extra_headers=extra_headers,
            )
            provider._model = model or "default"

    else:
        raise ValueError(f"Provider inconnu: {name}")

    _provider_instances[cache_key] = provider
    return provider


def _clear_caches():
    """Clear provider instance cache (called on config change)."""
    _provider_instances.clear()


def list_available_providers(config: Dict) -> Dict[str, Dict]:
    """Return status of all providers."""
    result = {}
    all_names = list(config.get("providers", {}).keys())
    for name in all_names:
        pcfg = config.get("providers", {}).get(name, {})
        has_sdk = True
        if name == "anthropic":
            try:
                import anthropic  # noqa: F401
            except ImportError:
                has_sdk = False
        elif name == "gemini":
            try:
                import google.genai  # noqa: F401
            except ImportError:
                has_sdk = False
        cred = _get_credential_for(name, config)
        result[name] = {
            "sdk_installed": has_sdk,
            "has_credential": cred is not None,
            "model": pcfg.get("model", ""),
            "ready": has_sdk and cred is not None,
        }
    return result


# ---------------------------------------------------------------------------
# Provider resolution for tasks
# ---------------------------------------------------------------------------

def _resolve_provider(task: str, config: Dict) -> str:
    """Resolve provider name for a given task."""
    task_providers = config.get("task_providers", {})
    override = task_providers.get(task)
    if override:
        cred = _get_credential_for(override, config)
        if cred is not None:
            return override
    return config.get("default_provider", "anthropic")


def _should_downgrade(task: str, max_tokens: int, config: Dict) -> bool:
    """Check if we should use an eco model for this call."""
    opts = config.get("optimizations", {})
    if not opts.get("auto_downgrade_model", True):
        return False
    # Simple tasks get eco models
    simple_tasks = {"validate_selector", "classify_phase"}
    if task in simple_tasks:
        return True
    if max_tokens < 500:
        return True
    return False


# ---------------------------------------------------------------------------
# Response cache integration
# ---------------------------------------------------------------------------

_response_cache = None

def _get_cache():
    global _response_cache
    if _response_cache is None:
        try:
            import importlib.util
            from pathlib import Path
            cache_path = Path(__file__).parent / "cache.py"
            if cache_path.exists():
                spec = importlib.util.spec_from_file_location("addon_ai_assistant_cache", cache_path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _response_cache = mod.ResponseCache()
        except Exception:
            pass
    return _response_cache


def _cache_key(provider: str, model: str, system: str, messages: List[Dict]) -> str:
    raw = json.dumps({"p": provider, "m": model, "s": system, "msgs": messages}, sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Rate limiter integration
# ---------------------------------------------------------------------------

_rate_limiter = None

def _get_rate_limiter():
    global _rate_limiter
    if _rate_limiter is None:
        try:
            import importlib.util
            from pathlib import Path
            rl_path = Path(__file__).parent / "rate_limiter.py"
            if rl_path.exists():
                spec = importlib.util.spec_from_file_location("addon_ai_assistant_rl", rl_path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _rate_limiter = mod.RateLimiter()
        except Exception:
            pass
    return _rate_limiter


# ---------------------------------------------------------------------------
# Feedback integration
# ---------------------------------------------------------------------------

_feedback_module = None

def _get_feedback_module():
    global _feedback_module
    if _feedback_module is None:
        try:
            import importlib.util
            from pathlib import Path
            fb_path = Path(__file__).parent / "feedback.py"
            if fb_path.exists():
                spec = importlib.util.spec_from_file_location("addon_ai_assistant_fb", fb_path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _feedback_module = mod
        except Exception:
            pass
    return _feedback_module


# ---------------------------------------------------------------------------
# Context builder integration
# ---------------------------------------------------------------------------

_context_builder = None

def _get_context_builder():
    global _context_builder
    if _context_builder is None:
        try:
            import importlib.util
            from pathlib import Path
            cb_path = Path(__file__).parent / "context_builder.py"
            if cb_path.exists():
                spec = importlib.util.spec_from_file_location("addon_ai_assistant_cb", cb_path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _context_builder = mod
        except Exception:
            pass
    return _context_builder


# ---------------------------------------------------------------------------
# Core call with cache, rate limiting, retry, fallback
# ---------------------------------------------------------------------------

def _call(
    provider_name: str,
    system: str,
    messages: List[Dict],
    config: Dict,
    max_tokens: int = 4096,
    image_b64: Optional[str] = None,
    task: str = "",
    skip_cache: bool = False,
) -> Dict[str, Any]:
    """
    Core call with full pipeline:
    cache check -> rate limit -> provider call -> retry -> fallback -> cache store -> usage track
    """
    temperature = config.get("temperature", 0.3)
    opts = config.get("optimizations", {})
    pcfg = config.get("providers", {}).get(provider_name, {})
    model = pcfg.get("model", "")

    # Auto-downgrade
    if _should_downgrade(task, max_tokens, config):
        eco = ECO_MODELS.get(provider_name)
        if eco:
            model = eco

    # Cache check
    cache = _get_cache()
    cache_k = None
    if cache and not skip_cache and not image_b64:
        ttl = opts.get("response_cache_ttl_min", 60)
        cache_k = _cache_key(provider_name, model, system, messages)
        cached = cache.get(cache_k, ttl_min=ttl)
        if cached is not None:
            return cached

    # Rate limit check
    rl = _get_rate_limiter()
    if rl:
        buffer_pct = opts.get("rate_limit_buffer_pct", 20)
        if not rl.can_call(provider_name, buffer_pct):
            _logger.info(f"[ai-assistant] Rate limit atteint pour {provider_name}")
            # Try fallback
            fallbacks = opts.get("retry_fallback_providers", [])
            for fb in fallbacks:
                if rl.can_call(fb, buffer_pct) and _get_credential_for(fb, config):
                    _logger.info(f"[ai-assistant] Basculement vers {fb}")
                    provider_name = fb
                    pcfg = config.get("providers", {}).get(provider_name, {})
                    model = pcfg.get("model", "")
                    break

    # Get provider
    provider = get_provider(provider_name, config)
    if model:
        provider._model = model

    prompt_caching = opts.get("prompt_caching", True) and provider_name == "anthropic"

    # Call with retry
    last_error = None
    for attempt in range(2):
        try:
            result = provider.call(
                system=system,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                image_b64=image_b64,
                prompt_caching=prompt_caching,
            )
            # Record rate limit
            if rl:
                rl.record_call(provider_name)

            # Cache store
            if cache and cache_k and not image_b64:
                cache.set(cache_k, result)

            # Usage tracking
            usage = result.get("usage", {})
            _track_usage(usage.get("input_tokens", 0), usage.get("output_tokens", 0),
                         provider=provider_name, model=model)

            result["provider"] = provider_name
            result["model"] = model
            return result

        except Exception as e:
            last_error = e
            if attempt == 0:
                _logger.debug(f"[ai-assistant] Retry après erreur: {e}")
                time.sleep(1)

    # Fallback to another provider
    fallbacks = opts.get("retry_fallback_providers", [])
    for fb_name in fallbacks:
        if fb_name == provider_name:
            continue
        if not _get_credential_for(fb_name, config):
            continue
        try:
            _logger.info(f"[ai-assistant] Fallback vers {fb_name}")
            fb_provider = get_provider(fb_name, config)
            fb_pcfg = config.get("providers", {}).get(fb_name, {})
            fb_model = fb_pcfg.get("model", "")
            if fb_model:
                fb_provider._model = fb_model

            result = fb_provider.call(
                system=system, messages=messages, max_tokens=max_tokens,
                temperature=temperature, image_b64=image_b64,
            )
            if rl:
                rl.record_call(fb_name)
            usage = result.get("usage", {})
            _track_usage(usage.get("input_tokens", 0), usage.get("output_tokens", 0),
                         provider=fb_name, model=fb_model)
            result["provider"] = fb_name
            result["model"] = fb_model
            result["fallback"] = True
            return result
        except Exception:
            continue

    raise last_error or RuntimeError("Tous les providers ont échoué")


import threading as _threading
_usage_lock = _threading.Lock()


def _track_usage(input_tokens: int, output_tokens: int,
                  provider: str = "", model: str = ""):
    """Increment global + per-provider/model usage counters (thread-safe)."""
    try:
        from pathlib import Path
        data_dir = Path(__file__).resolve().parent.parent.parent / "data"
        config_path = data_dir / "addon_ai_assistant_config.json"
        with _usage_lock:
            if config_path.exists():
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
            else:
                cfg = {}
            usage = cfg.get("usage", {})
            usage["total_calls"] = usage.get("total_calls", 0) + 1
            usage["total_input_tokens"] = usage.get("total_input_tokens", 0) + input_tokens
            usage["total_output_tokens"] = usage.get("total_output_tokens", 0) + output_tokens

            # Per-provider/model breakdown
            if provider:
                by_provider = usage.get("by_provider", {})
                p = by_provider.get(provider, {})
                p["calls"] = p.get("calls", 0) + 1
                p["input_tokens"] = p.get("input_tokens", 0) + input_tokens
                p["output_tokens"] = p.get("output_tokens", 0) + output_tokens
                if model:
                    by_model = p.get("by_model", {})
                    m = by_model.get(model, {})
                    m["calls"] = m.get("calls", 0) + 1
                    m["input_tokens"] = m.get("input_tokens", 0) + input_tokens
                    m["output_tokens"] = m.get("output_tokens", 0) + output_tokens
                    by_model[model] = m
                    p["by_model"] = by_model
                by_provider[provider] = p
                usage["by_provider"] = by_provider

            cfg["usage"] = usage
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Parse JSON from LLM response (handles markdown code blocks)
# ---------------------------------------------------------------------------

def _parse_json_response(text: str) -> Dict:
    """Parse JSON from LLM response, stripping markdown fences if present."""
    text = text.strip()
    # Strip ```json ... ``` or ``` ... ```
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```json or ```)
        lines = lines[1:]
        # Remove last line if it's ```
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to extract JSON from the text
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        return {"raw_text": text, "parse_error": True}


# ---------------------------------------------------------------------------
# Public API functions
# ---------------------------------------------------------------------------

def analyze_session(session_data: Any, config: Dict) -> Dict:
    """Analyse a recorded session."""
    provider_name = _resolve_provider("analyze_session", config)
    cb = _get_context_builder()
    context_str = ""
    if cb:
        context_str = cb.build_session_context(session_data)
    else:
        context_str = json.dumps(session_data, ensure_ascii=False, default=str)[:8000]

    messages = [{"role": "user", "content": context_str}]
    pcfg = config.get("providers", {}).get(provider_name, {})
    result = _call(provider_name, SYSTEM_SESSION_ANALYSIS, messages, config,
                   max_tokens=pcfg.get("max_tokens", 4096), task="analyze_session")
    parsed = _parse_json_response(result.get("text", ""))
    parsed["provider"] = result.get("provider", provider_name)
    parsed["usage"] = result.get("usage", {})
    return parsed


def suggest_fix(
    step_name: str = "",
    phase: str = "",
    diagnostic: Any = None,
    candidates: Any = None,
    dom_snippet: str = "",
    config_excerpt: Any = None,
    config: Dict = None,
    screenshot_b64: Optional[str] = None,
) -> Dict:
    """Suggest a fix for a failed checkout step."""
    config = config or {}
    provider_name = _resolve_provider("suggest_fix", config)

    cb = _get_context_builder()
    if cb:
        context_str = cb.build_step_failure_context(
            step_name, phase, diagnostic, candidates, dom_snippet, config_excerpt, config
        )
    else:
        context_str = json.dumps({
            "step": step_name, "phase": phase,
            "diagnostic": diagnostic, "candidates": candidates[:5] if candidates else [],
            "dom_snippet": dom_snippet[:3000], "config": config_excerpt,
        }, ensure_ascii=False, default=str)

    # Inject feedback examples
    fb = _get_feedback_module()
    if fb and config.get("optimizations", {}).get("feedback_loop", True):
        from pathlib import Path
        data_dir = Path(__file__).resolve().parent.parent.parent / "data"
        examples = fb.get_relevant_feedbacks(
            task="suggest_fix",
            domain=step_name,
            step_type=phase,
            data_dir=data_dir,
        )
        if examples:
            context_str += "\n\nExemples de solutions acceptées précédemment:\n"
            for ex in examples[:3]:
                context_str += f"- Problème: {ex.get('context', '')} → Solution: {ex.get('suggestion', '')}\n"

    messages = [{"role": "user", "content": context_str}]

    # Consensus mode
    opts = config.get("optimizations", {})
    if opts.get("consensus_mode", False) and opts.get("consensus_providers"):
        try:
            import importlib.util
            from pathlib import Path
            cons_path = Path(__file__).parent / "consensus.py"
            if cons_path.exists():
                spec = importlib.util.spec_from_file_location("addon_ai_assistant_cons", cons_path)
                cons_mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(cons_mod)
                cons_result = cons_mod.consensus_call(
                    task="suggest_fix",
                    system=SYSTEM_STEP_FIX,
                    messages=messages,
                    providers_list=opts["consensus_providers"],
                    config=config,
                    get_provider_fn=get_provider,
                )
                if cons_result.get("consensus"):
                    return cons_result.get("best_result", {})
                return cons_result
        except Exception:
            _logger.debug(f"[ai-assistant] Consensus fallback: {traceback.format_exc()}")

    pcfg = config.get("providers", {}).get(provider_name, {})
    result = _call(
        provider_name, SYSTEM_STEP_FIX, messages, config,
        max_tokens=min(pcfg.get("max_tokens", 4096), 1024),
        image_b64=screenshot_b64,
        task="suggest_fix",
    )
    parsed = _parse_json_response(result.get("text", ""))
    parsed["provider"] = result.get("provider", provider_name)
    parsed["usage"] = result.get("usage", {})
    return parsed


def review_config(config_data: Any, config: Dict) -> Dict:
    """Review a site configuration."""
    provider_name = _resolve_provider("review_config", config)
    context_str = json.dumps(config_data, ensure_ascii=False, default=str)[:6000]
    messages = [{"role": "user", "content": f"Analyse cette configuration de site:\n\n{context_str}"}]
    pcfg = config.get("providers", {}).get(provider_name, {})
    result = _call(provider_name, SYSTEM_CONFIG_REVIEW, messages, config,
                   max_tokens=pcfg.get("max_tokens", 4096), task="review_config")
    parsed = _parse_json_response(result.get("text", ""))
    parsed["provider"] = result.get("provider", provider_name)
    parsed["usage"] = result.get("usage", {})
    return parsed


def chat(messages: List[Dict], context: Optional[Dict], config: Dict) -> Dict:
    """Multi-turn chat with Swiftfox context."""
    provider_name = _resolve_provider("chat", config)

    system = SYSTEM_CHAT
    cb = _get_context_builder()
    if cb and context:
        ctx_str = cb.build_chat_context(
            metrics=context.get("metrics"),
            recent_errors=context.get("recent_errors"),
            sites=context.get("sites"),
        )
        if ctx_str:
            system += f"\n\nContexte Swiftfox actuel:\n{ctx_str}"

    pcfg = config.get("providers", {}).get(provider_name, {})
    result = _call(provider_name, system, messages, config,
                   max_tokens=pcfg.get("max_tokens", 4096), task="chat")
    return {
        "response": result.get("text", ""),
        "usage": result.get("usage", {}),
        "provider": result.get("provider", provider_name),
        "model": result.get("model", ""),
    }


def stream_chat(messages: List[Dict], context: Optional[Dict], config: Dict) -> Generator:
    """Streaming chat. Yields {delta, done, usage?, error?}."""
    provider_name = _resolve_provider("chat", config)

    system = SYSTEM_CHAT
    cb = _get_context_builder()
    if cb and context:
        ctx_str = cb.build_chat_context(
            metrics=context.get("metrics"),
            recent_errors=context.get("recent_errors"),
            sites=context.get("sites"),
        )
        if ctx_str:
            system += f"\n\nContexte Swiftfox actuel:\n{ctx_str}"

    try:
        provider = get_provider(provider_name, config)
        pcfg = config.get("providers", {}).get(provider_name, {})
        model = pcfg.get("model", "")
        if model:
            provider._model = model
        yield from provider.stream(
            system=system, messages=messages,
            max_tokens=pcfg.get("max_tokens", 4096),
            temperature=config.get("temperature", 0.3),
        )
    except Exception as e:
        yield {"delta": "", "done": True, "error": str(e)}


def _json_task(system: str, user_content: str, config: Dict, task: str = "") -> Dict:
    """Helper: call LLM with a system prompt and parse JSON response."""
    provider_name = _resolve_provider(task or "chat", config)
    result = _call(provider_name, system,
                   [{"role": "user", "content": user_content}],
                   config, max_tokens=2048, task=task)
    text = result.get("text", "")
    # Strip markdown fences if present
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = {"raw": text}
    parsed["_provider"] = result.get("provider", provider_name)
    parsed["_model"] = result.get("model", "")
    return parsed


def infer_field_type(field_context: Dict, config: Dict) -> Dict:
    """Infer field type from context."""
    content = json.dumps(field_context, ensure_ascii=False, indent=1)
    return _json_task(SYSTEM_FIELD_INFERENCE, content, config, "suggest_fix")


def detect_psp(iframe_context: Dict, config: Dict) -> Dict:
    """Detect PSP from iframe DOM."""
    content = json.dumps(iframe_context, ensure_ascii=False, indent=1)
    return _json_task(SYSTEM_PSP_DETECTION, content, config, "analyze_session")


def detect_phases(events_context: Dict, config: Dict) -> Dict:
    """Detect checkout phases from events."""
    content = json.dumps(events_context, ensure_ascii=False, indent=1)
    return _json_task(SYSTEM_PHASE_DETECTION, content, config, "analyze_session")


def generate_config_from_url(target_url: str, config: Dict) -> Dict:
    """Generate draft config from URL."""
    return _json_task(SYSTEM_CONFIG_FROM_URL,
                      f"URL du site: {target_url}", config, "review_config")


def suggest_selector(selector_context: Dict, config: Dict) -> Dict:
    """Suggest replacement selector."""
    content = json.dumps(selector_context, ensure_ascii=False, indent=1)
    return _json_task(SYSTEM_SELECTOR_SUGGESTION, content, config, "suggest_fix")


def summarize_session(session_data, config: Dict) -> Dict:
    """Generate NL session summary."""
    # Trim large session data to avoid token explosion
    trimmed = session_data if isinstance(session_data, dict) else {"data": str(session_data)[:5000]}
    if isinstance(trimmed, dict) and "events" in trimmed:
        events = trimmed["events"]
        if len(events) > 50:
            trimmed = {**trimmed, "events": events[:25] + [{"_note": f"...{len(events)-50} events omitted..."}] + events[-25:]}
    content = json.dumps(trimmed, ensure_ascii=False, indent=1)
    return _json_task(SYSTEM_SESSION_SUMMARY, content, config, "analyze_session")


def _raw_http_probe(base_url: str, api_key: str, auth_type: str) -> Dict:
    """Sonde HTTP brute (urllib, sans SDK) — retourne tous les détails."""
    import urllib.request, urllib.error, json as _json, socket
    result = {"base_url": base_url, "auth_type": auth_type}
    # Déterminer le endpoint à tester
    if auth_type == "anthropic":
        url = base_url.rstrip("/") + "/v1/messages"
        payload = _json.dumps({"model": "test", "max_tokens": 1,
                               "messages": [{"role": "user", "content": "hi"}]}).encode()
        headers = {"Content-Type": "application/json",
                   "x-api-key": api_key, "anthropic-version": "2023-06-01"}
    else:
        url = base_url.rstrip("/") + "/v1/chat/completions"
        payload = _json.dumps({"model": "test", "max_tokens": 1,
                               "messages": [{"role": "user", "content": "hi"}]}).encode()
        headers = {"Content-Type": "application/json",
                   "Authorization": f"Bearer {api_key}"}
    result["url_tested"] = url
    try:
        req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=8) as resp:
            body = resp.read().decode("utf-8", errors="replace")[:500]
            result["http_status"] = resp.status
            result["http_body"] = body
            result["tcp_ok"] = True
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:500]
        result["http_status"] = e.code
        result["http_body"] = body
        result["tcp_ok"] = True
        result["http_error"] = str(e)
    except urllib.error.URLError as e:
        result["tcp_ok"] = False
        result["url_error"] = str(e.reason)
        if isinstance(e.reason, ConnectionRefusedError):
            result["diagnosis"] = f"CONNEXION REFUSEE: rien n'ecoute sur {base_url}"
        elif isinstance(e.reason, socket.timeout):
            result["diagnosis"] = f"TIMEOUT: le serveur ne repond pas apres 8s"
        else:
            result["diagnosis"] = f"ERREUR RESEAU: {e.reason}"
    except Exception as e:
        result["tcp_ok"] = False
        result["exception"] = f"{type(e).__name__}: {e}"
    return result


def _extract_full_error(err: Exception, cfg: dict) -> str:
    """Extrait TOUS les détails d'une exception : type, message, cause, HTTP, traceback."""
    lines = []
    base_url = cfg.get("base_url", "?")
    auth_type = cfg.get("auth_type", "?")
    model_name = cfg.get("model", "?")
    lines.append("=== DIAGNOSTIC CONNEXION CUSTOM PROVIDER ===")
    lines.append(f"URL: {base_url}  |  auth: {auth_type}  |  model: {model_name}")
    lines.append(f"Exception: {type(err).__name__}: {str(err)}")

    # Réponse HTTP si disponible
    resp = getattr(err, "response", None)
    if resp is not None:
        try:
            body = resp.text[:500] if hasattr(resp, "text") else repr(resp.content[:500])
            lines.append(f"HTTP status: {resp.status_code}")
            lines.append(f"HTTP body: {body}")
        except Exception as re:
            lines.append(f"HTTP response (erreur lecture): {re}")

    if hasattr(err, "status_code") and resp is None:
        lines.append(f"Status code: {err.status_code}")

    # Chaîne de causes
    cause = getattr(err, "__cause__", None) or getattr(err, "__context__", None)
    depth = 0
    while cause and depth < 5:
        lines.append(f"  Causé par [{depth+1}]: {type(cause).__name__}: {cause}")
        if isinstance(cause, ConnectionRefusedError):
            lines.append(f"  → Port {base_url} inaccessible (connexion refusée)")
        if isinstance(cause, OSError) and getattr(cause, "errno", None):
            import errno as _errno
            lines.append(f"  → OSError errno={cause.errno} ({_errno.errorcode.get(cause.errno, '?')})")
        cause = getattr(cause, "__cause__", None) or getattr(cause, "__context__", None)
        depth += 1

    # Traceback complet
    tb = traceback.format_exc()
    if tb and tb.strip() != "NoneType: None":
        lines.append(f"Traceback:\n{tb[-800:]}")

    return "\n".join(lines)


def test_connection(provider_name: str, config: Dict) -> Dict:
    """Test connection to a provider. Returns {ok, provider, model, latency_ms, error?}."""
    start = time.time()
    pcfg = config.get("providers", {}).get(provider_name, {})
    model = pcfg.get("model", "")
    probe = None

    # Sonde brute en premier pour avoir le vrai diagnostic
    if provider_name == "custom":
        base_url = pcfg.get("base_url", "")
        auth_type = pcfg.get("auth_type", "openai")
        _, api_key = _get_credential_for(provider_name, config) or ("", "")
        probe = _raw_http_probe(base_url, api_key or "", auth_type)
        _logger.info("[test_connection] Sonde brute custom: %s", probe)
        # Si TCP échoue, retourner immédiatement avec diagnostic complet
        if not probe.get("tcp_ok"):
            return {
                "ok": False, "provider": provider_name, "model": model,
                "latency_ms": int((time.time() - start) * 1000),
                "error": (
                    f"DIAGNOSTIC: {probe.get('diagnosis', probe.get('exception', 'inconnu'))}\n"
                    f"URL testée: {probe.get('url_tested', base_url)}\n"
                    f"Détail: {probe.get('url_error', probe.get('exception', ''))}"
                ),
                "probe": probe,
            }

    try:
        # Clear cached provider so we get a fresh one
        cache_key = f"{provider_name}_{id(config)}"
        _provider_instances.pop(cache_key, None)

        provider = get_provider(provider_name, config)
        if model:
            provider._model = model
        result = provider.call(
            system="Respond with OK.",
            messages=[{"role": "user", "content": "ping"}],
            max_tokens=10,
            temperature=0,
        )
        latency = int((time.time() - start) * 1000)
        fmt = "anthropic" if isinstance(provider, AnthropicProvider) else "openai"
        return {
            "ok": True,
            "provider": provider_name,
            "model": result.get("model", model),
            "latency_ms": latency,
            "api_format": fmt,
        }
    except Exception as first_err:
        second_err_info = None
        # For custom providers with auth_type=anthropic, try the alternate format
        if provider_name == "custom" and pcfg.get("auth_type") == "anthropic":
            try:
                cache_key = f"{provider_name}_{id(config)}"
                _provider_instances.pop(cache_key, None)
                base_url = pcfg.get("base_url", "")
                _, cred_val = _get_credential_for("custom", config) or ("", "")
                # First attempt used AnthropicProvider → try OpenAI format
                alt = OpenAICompatibleProvider(
                    name="custom",
                    base_url=base_url,
                    api_key=cred_val,
                    auth_type="anthropic",
                    extra_headers=pcfg.get("headers", {}),
                )
                alt._model = model or "default"
                result = alt.call(
                    system="Respond with OK.",
                    messages=[{"role": "user", "content": "ping"}],
                    max_tokens=10,
                    temperature=0,
                )
                latency = int((time.time() - start) * 1000)
                # Cache the working provider
                _provider_instances[cache_key] = alt
                return {
                    "ok": True,
                    "provider": provider_name,
                    "model": result.get("model", model),
                    "latency_ms": latency,
                    "api_format": "openai",
                }
            except Exception as second_err:
                _logger.error("[test_connection] Fallback OpenAI aussi échoué: %s", traceback.format_exc())
                second_err_info = f"Fallback (format OpenAI /v1/chat/completions) aussi échoué:\n{type(second_err).__name__}: {second_err}"

        latency = int((time.time() - start) * 1000)
        full_error = _extract_full_error(first_err, pcfg)
        if second_err_info:
            full_error += f"\n\n{second_err_info}"
        if probe and probe.get("tcp_ok"):
            full_error += f"\n\nSonde HTTP directe: status={probe.get('http_status', '?')} | body={probe.get('http_body', '')[:300]}"
        _logger.error("[test_connection] %s", full_error)

        return {
            "ok": False,
            "provider": provider_name,
            "model": model,
            "latency_ms": latency,
            "error": full_error,
        }


def _estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    """Estimate cost in USD for a given model and token counts."""
    costs = MODEL_COSTS.get(model, (3.0, 15.0))
    return round(
        (input_tokens / 1_000_000 * costs[0]) + (output_tokens / 1_000_000 * costs[1]),
        6,
    )


def get_usage_stats(config: Dict) -> Dict:
    """Return usage statistics with estimated costs, broken down by provider/model."""
    usage = config.get("usage", {})
    input_tokens = usage.get("total_input_tokens", 0)
    output_tokens = usage.get("total_output_tokens", 0)

    # Global cost estimate
    default_provider = config.get("default_provider", "anthropic")
    default_model = config.get("providers", {}).get(default_provider, {}).get("model", "")
    total_cost = _estimate_cost(default_model, input_tokens, output_tokens)

    # Per-provider breakdown
    by_provider = {}
    for pname, pdata in usage.get("by_provider", {}).items():
        p_in = pdata.get("input_tokens", 0)
        p_out = pdata.get("output_tokens", 0)
        p_entry = {
            "calls": pdata.get("calls", 0),
            "input_tokens": p_in,
            "output_tokens": p_out,
            "models": {},
        }
        p_cost = 0.0
        for mname, mdata in pdata.get("by_model", {}).items():
            m_in = mdata.get("input_tokens", 0)
            m_out = mdata.get("output_tokens", 0)
            m_cost = _estimate_cost(mname, m_in, m_out)
            p_cost += m_cost
            p_entry["models"][mname] = {
                "calls": mdata.get("calls", 0),
                "input_tokens": m_in,
                "output_tokens": m_out,
                "estimated_cost_usd": m_cost,
            }
        p_entry["estimated_cost_usd"] = round(p_cost, 6)
        by_provider[pname] = p_entry
        total_cost = max(total_cost, sum(p.get("estimated_cost_usd", 0) for p in by_provider.values()))

    return {
        "total_calls": usage.get("total_calls", 0),
        "total_input_tokens": input_tokens,
        "total_output_tokens": output_tokens,
        "estimated_cost_usd": round(total_cost, 4),
        "by_provider": by_provider,
    }


def get_provider_health(provider_name: str, config: Dict) -> Dict:
    """Get health status of a provider for dashboard display."""
    rl = _get_rate_limiter()
    if not rl:
        cred = _get_credential_for(provider_name, config)
        return {"status": "green" if cred else "red"}

    buffer_pct = config.get("optimizations", {}).get("rate_limit_buffer_pct", 20)
    remaining = rl.get_remaining_pct(provider_name)

    if remaining > 50:
        status = "green"
    elif remaining > 10:
        status = "orange"
    else:
        status = "red"

    return {
        "status": status,
        "quota_remaining_pct": remaining,
    }
