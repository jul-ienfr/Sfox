# Step-03 Analysis — browser-use-integration

## Fichiers critiques
| Chemin | Lignes | Domaine | Pertinent pour |
|---|---|---|---|
| addons/addon-ai-assistant/__init__.py | ~730 | Addon pattern | Template exact à reproduire |
| addons/addon-ai-assistant/cache.py | ~80 | Cache LRU TTL | Réutilisation directe |
| addons/addon-ai-assistant/rate_limiter.py | ~100 | Rate limiting | Réutilisation directe |
| src/checkout_runner.py:1722 | - | Hook émetteur | emit_hook("on_step_failure", page, ...) |
| src/auto_to_site_config.py:610 | - | Fusion sessions | merge_sessions() → ajouter merge_browser_use_draft() |
| src/site_health.py:437 | - | Détection UI | detect_ui_changes(url, previous_hash) → (hash, bool) |
| addons/addon-cost-tracking/__init__.py | - | Cost tracking | get_tracker().record_cost() |

## Points d'injection
| Fichier | Ligne | Signature |
|---|---|---|
| checkout_runner.py | 1722 | _emit_step_failure(page, step_name, phase, s_data, config, merged_config, logger) |
| auto_to_site_config.py | 77 | _try_ai() pattern déjà présent — reproduire comme _try_browser_use() |
| auto_to_site_config.py | 610 | merge_sessions() — ajouter merge_browser_use_draft() à proximité |
| site_health.py | 437 | detect_ui_changes(url, previous_hash) → (hash, bool_changed) |

## APIs réutilisables
| API | Import | Usage |
|---|---|---|
| ResponseCache.get(key, ttl_min=60) | addon-ai-assistant/cache.py | Cache sélecteurs healed |
| ResponseCache.set(key, value) | addon-ai-assistant/cache.py | Stocker résultat healing |
| RateLimiter.can_call(provider) | addon-ai-assistant/rate_limiter.py | Budget LLM |
| get_tracker().record_cost(...) | addon-cost-tracking | Log coût LLM |

## Acceptance criteria
- [ ] Sans browser-use installé → 0 impact sur les tests existants
- [ ] _is_available() retourne False si browser-use absent OU pas de LLM
- [ ] _try_browser_use() absorbe toutes les exceptions → retourne None
- [ ] Cache hit évite tout appel LLM
- [ ] Rate limit dépassé → skip silencieux, flow normal
- [ ] Tous les coûts LLM trackés via addon-cost-tracking
