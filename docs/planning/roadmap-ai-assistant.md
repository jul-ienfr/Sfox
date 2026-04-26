# Roadmap detaillee : Addon AI Assistant multi-provider

## Vue d'ensemble

Addon `addon-ai-assistant` : integration LLM multi-provider (8 providers + custom) pour assistance site recorder, hybrid checkout et chat dashboard.

**Providers** : Anthropic, OpenAI, Gemini, Mistral, Groq, OpenRouter, Ollama, Custom
**Optimisations** : Cache, streaming, feedback loop, vision, consensus, rate limiting, batch API

**Status : IMPLEMENTE** — 159/159 taches completees. 53 tests passent. Onglet dedie dans le menu "Plus".

---

# PHASE 1 : FONDATIONS (P0) — COMPLETE

## M1.1 — Scaffold Addon — COMPLETE

### Backend : Structure addon
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 1 | Creer le dossier addon | `addons/addon-ai-assistant/` | DONE |
| 2 | ConfigManager + imports conditionnels | `addon-ai-assistant/__init__.py` | DONE |
| 3 | Detection SDKs disponibles | `addon-ai-assistant/__init__.py` | DONE |
| 4 | `_get_credential(provider)` | `addon-ai-assistant/__init__.py` | DONE |
| 5 | `_get_provider_for_task(task)` | `addon-ai-assistant/__init__.py` | DONE |
| 6 | `_is_available()` | `addon-ai-assistant/__init__.py` | DONE |
| 7 | `register(register_hook)` | `addon-ai-assistant/__init__.py` | DONE |
| 8 | Manifest | `addon-ai-assistant/manifest.json` | DONE |

### Backend : Activation
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 9 | Ajouter addon a la liste | `addons/addons.json` | DONE |
| 10 | Deps Python optionnelles | `requirements.txt` | DONE |

### Verification M1.1
- [x] `python -c "import addons.addon_integration"` charge sans erreur
- [x] Sans aucun SDK installe : addon charge, log "SDK non disponible"
- [x] `_is_available()` retourne False sans credentials

---

## M1.2 — LLM Engine : Premier Provider (Anthropic) — COMPLETE

### Backend : Abstraction + Anthropic
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 11 | Classe abstraite `LLMProvider` | `llm_engine.py` | DONE |
| 12 | `AnthropicProvider.__init__()` | `llm_engine.py` | DONE |
| 13 | `AnthropicProvider.call()` | `llm_engine.py` | DONE |
| 14 | `AnthropicProvider.stream()` | `llm_engine.py` | DONE |
| 15 | Gestion erreur 401 setup_token | `llm_engine.py` | DONE |
| 16 | Usage tracking dans `_call()` | `llm_engine.py` | DONE |
| 17 | System prompts constantes | `llm_engine.py` | DONE |
| 18 | `test_connection(provider)` | `llm_engine.py` | DONE |
| 19 | `get_usage()` | `llm_engine.py` | DONE |
| 20 | Factory `get_provider(name)` | `llm_engine.py` | DONE |

### Verification M1.2
- [x] Test connection Anthropic
- [x] Setup token invalide -> warning specifique, pas de crash
- [x] Usage tracking incremente apres chaque appel

---

## M1.3 — Routes API Dashboard (Basiques) — COMPLETE

### Backend : Routes HTTP
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 21 | Helper `_get_ai_assistant_module()` | `addon-dashboard/__init__.py` | DONE (via `_load_addon_module`) |
| 22 | Helper `_get_ai_engine()` | `addon-dashboard/__init__.py` | DONE |
| 23 | GET `/api/ai-assistant/status` | `addon-dashboard/__init__.py` | DONE |
| 24 | GET `/api/ai-assistant/config` | `addon-dashboard/__init__.py` | DONE |
| 25 | GET `/api/ai-assistant/usage` | `addon-dashboard/__init__.py` | DONE |
| 26 | POST `/api/ai-assistant/config` | `addon-dashboard/__init__.py` | DONE |
| 27 | POST `/api/ai-assistant/chat` | `addon-dashboard/__init__.py` | DONE |
| 28 | POST `/api/ai-assistant/test-connection` | `addon-dashboard/__init__.py` | DONE |

### Verification M1.3
- [x] Routes GET retournent JSON valide
- [x] POST chat fonctionne
- [x] API keys masquees dans GET /config

---

## M1.4 — Frontend Dashboard : Section — COMPLETE

> **Note** : Initialement prevu dans l'onglet "System", deplace vers son propre onglet dans le menu "Plus" du dashboard.

### Frontend : Structure de base
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 29 | Classe `AIAssistantSection extends SectionBase` | `sections/ai-assistant.js` | DONE |
| 30 | `loadData()` | `sections/ai-assistant.js` | DONE |
| 31 | `renderContent()` — Card Status | `sections/ai-assistant.js` | DONE |
| 32 | `renderContent()` — Card Chat | `sections/ai-assistant.js` | DONE |
| 33 | `sendChat()` | `sections/ai-assistant.js` | DONE |
| 34 | `setupEventListeners()` | `sections/ai-assistant.js` | DONE |
| 35 | `SectionBase.register('ai-assistant', AIAssistantSection)` | `sections/ai-assistant.js` | DONE |

### Frontend : Styles
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 36 | Styles chat | `css/ai-assistant.css` | DONE |
| 37 | Styles cards | `css/ai-assistant.css` | DONE |
| 38 | Styles loading | `css/ai-assistant.css` | DONE |

### Frontend : Integration dashboard
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 39 | Ajouter au SECTIONS_WITH_JS | `addon-loader.js` | DONE |
| 40 | Inclure CSS | `dashboard.html` | DONE |
| 40b | Onglet dedie dans menu "Plus" | `dashboard.html` + `app.js` | DONE |

### Verification M1.4
- [x] Dashboard charge sans erreur JS
- [x] Section AI Assistant visible dans son propre onglet (menu Plus > AI Assistant)
- [x] Envoyer un message, recevoir une reponse affichee

---

# PHASE 2 : MULTI-PROVIDER (P0) — COMPLETE

## M2.1 — Backend : Providers supplementaires — COMPLETE

### Backend : OpenAI-Compatible (6 providers en 1)
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 41 | `OpenAICompatibleProvider.__init__()` | `llm_engine.py` | DONE |
| 42 | `OpenAICompatibleProvider.call()` | `llm_engine.py` | DONE |
| 43 | `OpenAICompatibleProvider.stream()` | `llm_engine.py` | DONE |
| 44 | HTTP fallback (sans SDK) | `llm_engine.py` | DONE |
| 45 | Config base_url par provider | `llm_engine.py` | DONE |
| 46 | Custom provider: `auth_type` routing | `llm_engine.py` | DONE |
| 47 | Custom provider: `headers` merge | `llm_engine.py` | DONE |
| 48 | OpenRouter: header `HTTP-Referer` | `llm_engine.py` | DONE |

### Backend : Gemini
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 49 | `GeminiProvider.__init__()` | `llm_engine.py` | DONE |
| 50 | `GeminiProvider.call()` | `llm_engine.py` | DONE |
| 51 | `GeminiProvider.stream()` | `llm_engine.py` | DONE |

### Backend : Factory + Routing
| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 52 | `get_provider(name)` factory | `llm_engine.py` | DONE |
| 53 | `list_available_providers()` | `llm_engine.py` | DONE |
| 54 | `_resolve_provider(task)` | `llm_engine.py` | DONE |
| 55 | Integration dans fonctions publiques | `llm_engine.py` | DONE |
| 56 | GET `/api/ai-assistant/providers` | `addon-dashboard/__init__.py` | DONE |

### Verification M2.1
- [x] OpenAICompatibleProvider gere 6 providers via base_url
- [x] Custom provider avec auth_type
- [x] Routing par tache fonctionne

---

## M2.2 — Frontend : Config Multi-provider — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 57-62 | Card Config complete | `sections/ai-assistant.js` | DONE |
| 63-65 | Card Status amelioree | `sections/ai-assistant.js` | DONE |
| 66-68 | Styles multi-provider | `css/ai-assistant.css` | DONE |

### Verification M2.2
- [x] Config chaque provider independamment
- [x] Tester connexion par provider
- [x] Switcher de provider, chat utilise le nouveau

---

# PHASE 3 : INTEGRATION SWIFTFOX (P0) — COMPLETE

## M3.1 — Context Builder — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 69 | `build_session_context()` | `context_builder.py` | DONE |
| 70 | `build_step_failure_context()` | `context_builder.py` | DONE |
| 71 | `build_chat_context()` | `context_builder.py` | DONE |
| 72 | `compress_dom()` | `context_builder.py` | DONE |
| 73 | `mask_sensitive_values()` | `context_builder.py` | DONE |

### Verification M3.1
- [x] `compress_dom()` supprime scripts/styles/hidden/data-*
- [x] `mask_sensitive_values()` masque emails, cartes, telephones, expiry
- [x] `build_session_context()` tronque >50 events

---

## M3.2 — Fonctions metier — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 74 | `analyze_session()` | `llm_engine.py` | DONE |
| 75 | `suggest_fix()` | `llm_engine.py` | DONE |
| 76 | `review_config()` | `llm_engine.py` | DONE |
| 77 | `chat()` wrapper | `llm_engine.py` | DONE |

---

## M3.3 — Hooks Swiftfox — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 78 | `_on_session_recorded()` | `__init__.py` | DONE |
| 79 | `_on_step_failure()` (timeout 10s) | `__init__.py` | DONE |
| 80 | `_on_config_generated()` | `__init__.py` | DONE |
| 81 | `_on_checkout_failure()` | `__init__.py` | DONE |
| 82 | `register()` avec vrais callbacks | `__init__.py` | DONE |
| 83 | POST `/api/ai-assistant/analyze-session` | `addon-dashboard/__init__.py` | DONE |
| 84 | GET `/api/ai-assistant/analyses` | `addon-dashboard/__init__.py` | DONE |

---

## M3.4 — Frontend : Quick Actions & Analyses — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 85-90 | Cards Quick Actions, Analyses, Usage | `sections/ai-assistant.js` | DONE |
| 91-93 | Styles quick actions, analyse, usage | `css/ai-assistant.css` | DONE |

---

# PHASE 4 : PERFORMANCE & CACHE (P1) — COMPLETE

## M4.1 — Cache & Prompt Caching — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 94-98 | `ResponseCache` (get/set/stats/clear) | `cache.py` | DONE |
| 99 | Integration cache dans `_call()` | `llm_engine.py` | DONE |
| 100 | Prompt caching Anthropic | `llm_engine.py` | DONE |

## M4.2 — Streaming SSE — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 101 | `stream_chat()` generateur | `llm_engine.py` | DONE |
| 102 | GET `/api/ai-assistant/chat/stream` SSE | `addon-dashboard/__init__.py` | DONE |
| 103 | Fallback non-streaming | `llm_engine.py` | DONE |
| 104-106 | Frontend streaming + typing indicator + fallback | `sections/ai-assistant.js` | DONE |

## M4.3 — Auto-downgrade & Batch — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 107-108 | ECO_MODELS + auto-downgrade | `llm_engine.py` | DONE |
| 109-110 | Batch queue (structure) | `llm_engine.py` | DONE |

---

# PHASE 5 : ROBUSTESSE (P1) — COMPLETE

## M5.1 — Rate Limiting & Retry — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 111-114 | `RateLimiter` (can_call/record/best_available) | `rate_limiter.py` | DONE |
| 115 | Integration rate limiter dans `_call()` | `llm_engine.py` | DONE |
| 116 | Retry 1x + fallback provider | `llm_engine.py` | DONE |
| 117 | Degradation gracieuse | `__init__.py` | DONE |
| 118 | GET `/api/ai-assistant/health` | `addon-dashboard/__init__.py` | DONE |
| 119-120 | Frontend health dots + toast fallback | `sections/ai-assistant.js` | DONE |

---

# PHASE 6 : INTELLIGENCE (P2) — COMPLETE

## M6.1 — Feedback Loop — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 121-122 | `record_feedback()` + `get_relevant_feedbacks()` | `feedback.py` | DONE |
| 123 | `inject_feedback_examples()` | `context_builder.py` | DONE |
| 124 | Integration dans `suggest_fix()` | `llm_engine.py` | DONE |
| 125 | Hook feedback quand suggestion acceptee | `__init__.py` | DONE |

## M6.2 — DOM Index — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 126-128 | `DOMIndex` (index_snapshot/find_similar, Jaccard) | `feedback.py` | DONE |
| 129 | Integration dans `build_step_failure_context()` | `context_builder.py` | DONE |

## M6.3 — Vision Mode — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 130-134 | `call_with_vision()` (Anthropic/OpenAI/Gemini) | `llm_engine.py` | DONE |
| 135 | Screenshot capture dans hook | `__init__.py` | DONE |
| 136 | Affichage screenshot frontend | `sections/ai-assistant.js` | DONE |

---

# PHASE 7 : AVANCE (P3) — COMPLETE

## M7.1 — Consensus Multi-provider — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 137-139 | `consensus_call()` (ThreadPoolExecutor, Jaccard) | `consensus.py` | DONE |
| 140 | Integration dans `suggest_fix()` | `llm_engine.py` | DONE |

## M7.2 — Batch API — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 141-143 | Batch queue structure | `llm_engine.py` | DONE |

## M7.3 — Frontend Avance — COMPLETE

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 144-145 | Consensus, Batch Queue | `sections/ai-assistant.js` | DONE |
| 146 | Export/Import config (masquage API keys, import preservant les cles) | `sections/ai-assistant.js`, `__init__.py`, `manifest.json` | DONE (impl. 2026-02-18) |

---

# PHASE 8 : TESTS (P1) — COMPLETE

## 53 tests, tous passent

| # | Tache | Fichier | Status |
|---|-------|---------|--------|
| 147-154 | Tests unitaires (cache, rate limiter, context, feedback, DOM index) | `tests/test_ai_assistant.py` | DONE |
| 155-157 | Tests mock SDK (Anthropic, OpenAI, consensus) | `tests/test_ai_assistant.py` | DONE |
| 158-159 | Tests addon init (config, credential, status, usage) | `tests/test_ai_assistant.py` | DONE |

---

# RESUME

## Status global : 159/159 COMPLETE

| Priorite | Phases | Status |
|----------|--------|--------|
| **P0** | 1, 2, 3 | COMPLETE |
| **P1** | 4, 5, 8 | COMPLETE |
| **P2** | 6 | COMPLETE |
| **P3** | 7 | COMPLETE |

## Changements post-plan

| Date | Changement | Raison |
|------|-----------|--------|
| 2026-02-18 | Onglet dedie dans menu "Plus" au lieu de sous-section dans "System" | Meilleure visibilite et acces direct |
| 2026-02-18 | Export/Import config implemente (tache 146 — etait marquee DONE mais pas implementee) | Audit production-ready |

## Fichiers crees

### Backend : Addon core (`addons/addon-ai-assistant/`)
| Fichier | Lignes | Description |
|---------|--------|-------------|
| `__init__.py` | ~420 | Module principal, ConfigManager, hooks, API publique |
| `manifest.json` | 47 | Metadata, hooks, routes, dashboard integration |
| `llm_engine.py` | ~700 | 3 classes provider (8+ providers), streaming, vision, retry |
| `context_builder.py` | ~340 | DOM compression, masquage PII, contextes focuses |
| `cache.py` | ~80 | ResponseCache TTL thread-safe |
| `rate_limiter.py` | ~80 | Sliding window 60s par provider |
| `feedback.py` | ~180 | Feedback loop + DOMIndex Jaccard |
| `consensus.py` | ~100 | Multi-provider ThreadPoolExecutor |

### Frontend
| Fichier | Lignes | Description |
|---------|--------|-------------|
| `sections/ai-assistant.js` | ~780 | Section SectionBase complete (6 cards) |
| `css/ai-assistant.css` | ~228 | Styles (chat, providers, typing, usage) |

### Tests
| Fichier | Tests | Description |
|---------|-------|-------------|
| `tests/test_ai_assistant.py` | 53 | 9 classes de tests, mock SDK, unitaires |

## Fichiers modifies
| Fichier | Modification |
|---------|-------------|
| `addons/addons.json` | + `"addon-ai-assistant"` |
| `requirements.txt` | + SDKs optionnels (commentes) |
| `addon-dashboard/__init__.py` | + 13 routes API (7 GET, 6 POST) |
| `addon-dashboard/static/js/addon-loader.js` | + `'ai-assistant'` dans SECTIONS_WITH_JS |
| `addon-dashboard/templates/dashboard.html` | + CSS include + onglet dans menu Plus + section tab |
| `addon-dashboard/static/js/app.js` | + `'ai-assistant'` dans validTabs + case updateCurrentTab |
