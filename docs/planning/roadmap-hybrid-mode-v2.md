# Roadmap Mode Hybride v2 - Site Recorder + Auto-Fill

> Base: `site_recorder.py` (recorder principal) + `auto_executor.py` (nouveau) + `hybrid_checkout.py` (session + review) + `recording_engine.py` + `supervised_recorder.js`
> Objectif: Le checkout hybride = site recorder augmente avec auto-remplissage des champs connus
> Derniere MAJ: 2026-02-18 | v13.3 : paiement avance, anti-detection & resilience

---

## Contexte

### Nouvelle vision (v13)

Le checkout hybride doit etre **exactement comme le site recorder**, avec en plus l'auto-remplissage des champs deja connus (site_config + learned items).

**Flow :**
1. Ouvrir le navigateur exactement comme le site recorder (meme fenetrage, meme capture)
2. Auto-remplir les champs connus apres chaque chargement de page
3. Laisser l'utilisateur completer/corriger avec toute la puissance de capture du recorder

**Architecture recorder-first :**
- Console a gauche (`resize_console(100, 35)`) + navigateur a droite (`_compute_browser_geometry()`) — identique au site recorder
- Capture d'evenements via JS injection, heartbeat, gestion iframes — identique au site recorder
- 4 types de navigateurs supportes (camoufox, chromium, chromium-fp, nodriver) — identique au site recorder
- En plus : `AutoExecutor` injecte apres chaque navigation pour remplir les champs connus

### Ancien modele (v1-v12, deprecie)

L'ancien mode hybride etait **injection-first** : le bot pilotait le checkout via `execute_profile()` / `run_injection()`, et l'utilisateur intervenait uniquement quand une etape echouait. Les 44 taches P0-P3 ci-dessous ont ete implementees sur ce modele. La v13 change l'architecture fondamentale mais conserve les composants utiles (HybridSession, recording_engine, learned items, review interactive, merge).

### Tache v13 : Refonte recorder-first

**Principe :** remplir autant que possible automatiquement les infos connues, laisser l'utilisateur remplir le reste manuellement.

---

#### 1. Nouveau module : `src/auto_executor.py` (~200 lignes)

Utilitaire autonome : scanner la page phase par phase et remplir les champs connus. Pas de navigateur, pas de boucle.

```python
class AutoExecutor:
    def __init__(self, site_config, data_map, learned_items, logger, merged_config,
                 auto_click_buttons=False)

    def try_fill_page(self, page) -> dict
        # {filled: [], skipped: [], errors: []}
        # 1. detect_visible_phase() pour trouver la phase courante
        # 2. Pour chaque step de la phase :
        #    - Si input + valeur dans data_map → secure_fill_input()
        #    - Si dropdown + valeur → handle_dropdown_input()
        #    - Si checkbox dans config.checkboxes → auto-check
        #    - Si bouton → PAS de clic (sauf si auto_click_buttons=True, et jamais paiement final)
        #    - Si pas de valeur → skip (l'utilisateur remplit)
        # 3. Mettre a jour l'overlay avec le status

    def _set_auto_flag(self, page, on: bool)
        # page.evaluate("window._swiftfoxAutoFilling = true/false")
        # Le recorder JS tague les events avec _auto_filled quand ce flag est True

    def _try_fill_step(self, page, step_name, s_data, value) -> bool
        # Wrapper autour de secure_fill_input / handle_dropdown_input
        # try/except : echec = non-fatal, on log et skip

    def _try_click_step(self, page, step_name, s_data) -> bool
        # Wrapper autour de human_click
        # Desactive par defaut (auto_click_buttons=False)
        # Si active : jamais d'auto-clic sur boutons paiement final
        # (keywords: payer, pay, purchase, place order, valider la commande)

def build_data_map(pm, config, country_codes) -> dict
    # Extrait de injection_engine.py:4049-4076
    # Construit {field_name: value} depuis le profil
```

**Fonctions reutilisees de `injection_engine.py` (import, PAS reimplementer) :**

| Fonction | Ligne | Usage dans AutoExecutor |
|----------|-------|------------------------|
| `secure_fill_input()` | 2127 | Remplissage input avec comportement humain |
| `handle_dropdown_input()` | 2404 | Selection dropdown natif/custom |
| `human_click()` | 2534 | Clic bouton (si auto_click_buttons=True) |
| `get_field_value()` | 1465 | Resolution valeur pour un champ |
| `_effective_selectors()` | 737 | Selecteur mobile/desktop |
| `detect_visible_phase()` | 1814 | Detection phase courante par visibilite |
| `_get_current_field_value()` | 3277 | Verifier si champ deja rempli |

**Fonctions reutilisees de `checkout_phases.py` :**

| Fonction | Usage |
|----------|-------|
| `get_phases_order()` | Ordre des phases |
| `get_phase_steps()` | Etapes d'une phase |

---

#### 2. Modifier `src/recorder_script.py` (3 lignes)

Dans `sendEvent()`, ajouter le tag `_auto_filled` :

```javascript
if (window._swiftfoxAutoFilling) {
    eventData._auto_filled = true;
}
```

Les events auto-remplis sont tagges et filtres cote Python (pas dans learned items).

---

#### 3. Modifier `src/site_recorder.py` (~25 lignes)

**Approche callback generique** (SiteRecorder reste agnostique de l'AutoExecutor) :

- `__init__()` (ligne 575) — Ajouter parametre `on_post_navigation=None` (callback)
- `on_navigation()` (ligne 903) — Apres injection du recorder JS (ligne ~976), appeler `self._on_post_navigation(self.page)` avec delai ~1.5s pour stabilisation DOM
- `_process_event()` — Filtrer les events avec `_auto_filled: true` (ne pas ajouter aux events session)

---

#### 4. Modifier `src/hybrid_checkout.py` (~100 lignes)

**Nouvelle fonction `_run_recorder_first()` :**
- Charge le profil, construit `data_map` via `build_data_map()`
- Cree l'`AutoExecutor`
- Cree un callback `on_post_nav(page)` qui appelle `auto_exec.try_fill_page(page)`
- Lance `SiteRecorder(on_post_navigation=on_post_nav)` → le recorder gere tout le fenetrage
- Apres fermeture du navigateur : `_extract_manual_actions()` convertit les events manuels du recorder en learned items

**Remplacement dans `main()` (ligne 2698) :**
```python
# Ancien : execute_profile(profile_name, urls, device_key, on_step_failed_callback=learn_mode_callback)
# Nouveau : _run_recorder_first(profile_name, device_key, urls, config, _active_session, args)
```

**Suppression du positionnement console duplique (lignes 2513-2560)** : SiteRecorder gere via `resize_console(100, 35)` + `_compute_browser_geometry()`.

**Conservation telle quelle :**
- `HybridSession` (session persistence, learned_items, diagnostics)
- Revue interactive (lignes 2810-2920 : accept/reject/edit)
- `merge_learned_into_config()` (merge dans site_config)
- `_build_learned_item()`, `_auto_name_step()` (enrichissement events)

---

#### 5. Logique de remplissage par type de step

| Type | Condition | Action |
|------|-----------|--------|
| `interaction: "input"` | Valeur dans data_map | `secure_fill_input()` |
| `interaction: "dropdown"` | Valeur dans data_map | `handle_dropdown_input()` |
| Step dans `checkboxes` | Defini dans config | Auto-check si pas deja coche |
| `interaction: "button"` | `auto_click_buttons=False` (defaut) | **Skip** — l'utilisateur clique |
| `interaction: "button"` | `auto_click_buttons=True` + bouton safe | `human_click()` |
| `interaction: "button"` | Bouton paiement final | **Jamais auto-clic** |
| Pas de valeur / inconnu | — | Skip — l'utilisateur remplit |

**Option `auto_click_buttons`** (defaut: `False`) :
- Configurable via CLI `--auto-click` ou `data/settings.json: hybrid.auto_click_buttons`
- Si activee → auto-clic sur boutons de transition (continuer, next, valider adresse)
- Meme activee → jamais d'auto-clic sur boutons paiement final

---

#### 6. Securites

- `window._swiftfoxAutoFilling = true` pendant chaque auto-fill → events tagges `_auto_filled`
- Pas d'ecrasement de champs deja remplis (verifier `_get_current_field_value()` avant)
- Echecs non-fatals : si un champ ne peut pas etre rempli, on skip et l'utilisateur fait manuellement
- Overlay dans le navigateur : "5 champs remplis, 2 en attente manuelle"

---

#### 7. Flow complet

```
1. main() charge config, cree HybridSession
2. _run_recorder_first() :
   a. Charge profil, construit data_map
   b. Cree AutoExecutor
   c. Lance SiteRecorder(on_post_navigation=auto_fill_callback)
   d. SiteRecorder ouvre le navigateur (console 100x35 gauche, browser droite)
   e. Navigate vers URL

3. A chaque navigation (on_navigation) :
   a. Injection recorder JS (existant)
   b. Callback post-navigation (delai 1.5s stabilisation DOM) :
      - detect_visible_phase() → phase courante
      - Pour chaque step de la phase :
        - window._swiftfoxAutoFilling = true
        - Si input + valeur → secure_fill_input()
        - Si dropdown + valeur → handle_dropdown_input()
        - Si checkbox → auto-check
        - Boutons → skip (sauf si --auto-click)
        - window._swiftfoxAutoFilling = false
      - Overlay : "5 champs remplis, 2 en attente"

4. L'utilisateur remplit les champs manquants, navigue, clique les boutons
   → Le recorder JS capture tout (events manuels)
   → Les events auto-filled sont tagges et filtres

5. L'utilisateur ferme le navigateur (ESC ou fermeture)

6. _extract_manual_actions() :
   - Filtre les events _auto_filled
   - Filtre les events correspondant a des selectors connus dans la config
   - Convertit le reste en learned items (via _build_learned_item + _auto_name_step)

7. Revue interactive existante (accepter/refuser/editer)
8. merge_learned_into_config() (existant)
```

---

#### 8. Ordre d'implementation

1. [ ] Creer `src/auto_executor.py` (AutoExecutor + build_data_map)
2. [ ] Modifier `src/recorder_script.py` (flag `_auto_filled` dans sendEvent)
3. [ ] Modifier `src/site_recorder.py` (callback `on_post_navigation` + filtre events auto)
4. [ ] Modifier `src/hybrid_checkout.py` (`_run_recorder_first()` + `_extract_manual_actions()` + suppression console duplique)
5. [ ] Tester sur xpay + otto-models

**Fichiers impactes v13 :**

| Fichier | Action |
|---------|--------|
| `src/auto_executor.py` | **NOUVEAU** (~200 lignes) — AutoExecutor + build_data_map |
| `src/recorder_script.py` | MODIFIER (3 lignes) — flag `_auto_filled` |
| `src/site_recorder.py` | MODIFIER (~25 lignes) — callback on_post_navigation + filtre events |
| `src/hybrid_checkout.py` | MODIFIER (~100 lignes) — `_run_recorder_first()` + extraction learned items |

---

## Ameliorations v13.1 — Optimisations basees sur documentations (13 taches) `[0%]`

> **Source** : Analyse croisee des documentations Camoufox (v146+), Playwright Python (v1.44+), nodriver (v0.48+).
> **Objectif** : Exploiter les capacites avancees non utilisees pour renforcer anti-detection, robustesse et qualite du mode hybride.
> **Derniere MAJ** : 2026-02-18

### Progression v13.1

| Priorite | Taches | Completes | Progression |
|----------|--------|-----------|-------------|
| P0 - Anti-detection critique | 4 | 0 | **0%** |
| P1 - Robustesse | 6 | 0 | **0%** |
| P2 - Intelligence nodriver | 3 | 0 | **0%** |

---

### #43 - `humanize=True` curseur C++ pour auto-fill `[0%]`

**Priorite** : P0 | **Fichiers** : `src/site_recorder.py`, `src/auto_executor.py`
> Camoufox expose un curseur C++ natif (`humanize=True`) avec trajectoires distance-aware, rendu hors du contexte de la page (indetectable par JS). L'AutoExecutor utilise `human_click()` en JS — le curseur C++ est fondamentalement superieur car opere au niveau du rendu, pas du DOM.

**Backend** :
- [ ] Passer `humanize=True` (ou `humanize=2.0` pour max 2s) au constructeur `Camoufox()` quand `auto_execute=True`
- [ ] Verifier que `secure_fill_input()` et `human_click()` beneficient du curseur natif
- [ ] Option configurable : `execution_settings.humanize_cursor` (defaut `True` en hybride)

**Impact** : Mouvements de souris indistinguables d'un humain pendant l'auto-remplissage — anti-detection maximale

---

### #44 - `disable_coop=True` pour iframes PSP cross-origin `[0%]`

**Priorite** : P0 | **Fichiers** : `src/site_recorder.py`
> Cross-Origin-Opener-Policy (COOP) bloque l'interaction avec certains iframes PSP (Stripe, Adyen) et Cloudflare Turnstile. Camoufox expose `disable_coop=True` pour desactiver cette restriction. Requis pour `page.frame_locator()` chaine sur iframes cross-origin.

**Backend** :
- [ ] Ajouter `disable_coop=True` au constructeur `Camoufox()` dans `_launch_camoufox()` quand mode hybride ou recorder
- [ ] Tester sur sites avec Cloudflare Turnstile + iframe Stripe cross-origin
- [ ] Documenter dans la console : "COOP desactive pour interaction iframes PSP"

**Impact** : Deblocage des iframes PSP cross-origin sans intervention manuelle — critique pour Stripe/Adyen/Turnstile

---

### #45 - `bypass_csp=True` sur context Chromium `[0%]`

**Priorite** : P0 | **Fichiers** : `src/site_recorder.py`
> Playwright offre `bypass_csp=True` sur `browser.new_context()` qui bypass toute Content-Security-Policy. Remplace l'alerte CSP (#46 recorder) par une resolution automatique pour Chromium/fingerprint-chromium. Plus besoin de suggerer `--disable-csp` ou Camoufox.

**Backend** :
- [ ] Ajouter `bypass_csp=True` a `browser.new_context()` dans `_launch_chromium_standard()` et `_launch_chromium_fingerprint()`
- [ ] Pour Camoufox : verifier si `disable_coop` couvre deja les cas CSP, sinon ajouter pref Firefox equivalente
- [ ] Conserver l'alerte CSP (#46) uniquement comme fallback informatif si bypass echoue

**Impact** : Injection JS garantie sur tous les sites en Chromium — plus de sessions vides a cause de CSP

---

### #46b - `add_locator_handler()` auto-dismiss overlays reactif `[0%]`

**Priorite** : P0 | **Fichiers** : `src/hybrid_checkout.py`, `src/auto_executor.py`
> Playwright v1.44+ offre `add_locator_handler()` qui dismiss automatiquement les overlays/popups chaque fois qu'une action Playwright est bloquee. Remplace l'approche polling de `try_close_overlay()` (#7) par une approche reactive — le handler se declenche uniquement quand un obstacle est detecte, sans polling periodique.

**Backend** :
- [ ] Apres `context.new_page()`, enregistrer des handlers pour les patterns courants :
  - Cookie consent : `#onetrust-accept-btn-handler`, `[class*='cookie-banner']`, `.cc-dismiss`
  - Newsletter popup : `[class*='newsletter']`, `[class*='popup'] button[class*='close']`
  - Modal overlay : `.modal-backdrop`, `[class*='overlay'] [class*='close']`
- [ ] Utiliser `COOKIE_CONSENT_PATTERNS` de `auto_to_site_config.py` pour generer les handlers dynamiquement
- [ ] Option `no_wait_after=True` pour ne pas bloquer en attente de disparition
- [ ] Conserver `try_close_overlay()` comme fallback pour les patterns non couverts par Playwright
- [ ] Parametrer `times=1` pour les overlays ponctuels (newsletter), illimite pour cookies recurrents

**Impact** : Resolution reactive des obstacles — plus de faux positifs, ~50% d'echecs en moins vs polling

---

### #47b - `press_sequentially()` typing realiste champs sensibles `[0%]`

**Priorite** : P1 | **Fichiers** : `src/auto_executor.py`
> Playwright offre `locator.press_sequentially(text, delay=100)` qui tape caractere par caractere avec delai realiste. `fill()` injecte la valeur instantanement — detectable par les WAF qui mesurent la vitesse de saisie. Les champs sensibles (email, nom, adresse, telephone, carte) doivent etre remplis humainement.

**Backend** :
- [ ] Dans `AutoExecutor._try_fill_step()`, utiliser `press_sequentially()` au lieu de `fill()` pour les champs sensibles (types : email, name, address, phone, card)
- [ ] Delai configurable : `execution_settings.typing_delay_ms` (defaut 80ms)
- [ ] Pour les champs non-sensibles (hidden, select, quantity) : garder `fill()` pour la vitesse
- [ ] Randomiser le delai entre 60-120ms pour chaque caractere (distribution naturelle)

**Impact** : Typing indistinguable d'un humain — anti-detection renforcee sur les formulaires

---

### #48b - `enable_cache=True` pour navigation arriere `[0%]`

**Priorite** : P1 | **Fichiers** : `src/site_recorder.py`
> Le cache est desactive par defaut dans Camoufox, ce qui empeche `page.go_back()`/`page.go_forward()`. Le mode hybride recorder-first necessite la navigation arriere — l'utilisateur peut revenir corriger un champ ou reprendre une etape precedente.

**Backend** :
- [ ] Passer `enable_cache=True` au constructeur `Camoufox()` quand `auto_execute=True`
- [ ] Pour Chromium : le cache est actif par defaut (pas de changement)
- [ ] Tester la navigation arriere/avant sur un checkout multi-etapes
- [ ] Reinjecter le recorder JS apres `go_back()` (le script est perdu au changement de page)

**Impact** : L'utilisateur peut naviguer librement pendant le mode hybride

---

### #49b - `route_from_har()` replay deterministe `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`, `src/auto_executor.py`
> Playwright offre `route_from_har()` pour enregistrer et rejouer le trafic reseau. La tache #10 (replay) rejoue les clics/inputs mais les reponses serveur peuvent changer. Le HAR rend le replay deterministe — meme les API calls retournent les memes reponses.

**Backend** :
- [ ] Pendant la session hybride : `page.route_from_har(f"data/hybrid_har/{domain}_{session_id}.har", url="**/api/**", update=True)` — enregistre le trafic
- [ ] Option `--replay` : `page.route_from_har(har_path, update=False)` — rejoue le trafic exact
- [ ] Limiter l'enregistrement HAR aux requetes API (pas images/CSS) via pattern URL `**/api/**`
- [ ] Rotation : garder les 5 derniers HAR par domaine

**Impact** : Replay 100% deterministe meme si le serveur change — validation fiable des configs

---

### #50b - `storage_state(indexed_db=True)` reprise session complete `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`
> Playwright peut sauvegarder cookies + localStorage + IndexedDB via `context.storage_state(indexed_db=True)`. Combine avec l'autosave (#1) pour une reprise de session sans re-login et sans perdre le panier.

**Backend** :
- [ ] En fin de session hybride : `context.storage_state(path=f"data/hybrid_sessions/{session_id}_state.json", indexed_db=True)`
- [ ] Au demarrage avec `--resume` : `browser.new_context(storage_state=state_path)`
- [ ] Nettoyage du state file avec la session (meme retention que #37)
- [ ] Stocker le path dans `HybridSession.storage_state_path`

**Impact** : Reprise de session sans re-login, panier conserve — zero perte de contexte

---

### #51b - `route_web_socket()` monitoring PSP `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`, `src/auto_executor.py`
> Certains PSP (Adyen, Stripe) utilisent des WebSockets pour le statut de paiement temps reel. Playwright offre `context.route_web_socket()` pour intercepter ces echanges — detecter les echecs paiement via WS avant le timeout HTTP.

**Backend** :
- [ ] `context.route_web_socket("**/ws/**", ws_handler)` au lancement du mode hybride
- [ ] Logger les messages WS pertinents (payment_status, 3ds_result, error)
- [ ] Emettre `hybrid_ws_event` via WebSocket dashboard (#20) pour monitoring
- [ ] Detecter les echecs paiement via WS avant le timeout HTTP

**Impact** : Visibilite temps reel sur le statut de paiement via WebSocket PSP

---

### #52b - `geoip=True` coherence geo automatique `[0%]`

**Priorite** : P1 | **Fichiers** : `src/auto_executor.py`, `src/site_recorder.py`
> Camoufox avec `geoip=True` + proxy auto-configure longitude/latitude/timezone/langue depuis l'IP du proxy. L'AutoExecutor doit verifier la coherence entre `data_map` (pays, langue du profil) et geoip detecte — les WAF anti-fraude comparent l'IP du proxy avec l'adresse de livraison.

**Backend** :
- [ ] Verifier que `geoip=True` est passe dans `_launch_camoufox()` quand un proxy est configure
- [ ] Dans `AutoExecutor.try_fill_page()` : si pays du data_map != pays geoip detecte, logger un warning
- [ ] Option `--geo-strict` : refuser l'auto-fill si incoherence geo detectee
- [ ] Ajouter le pays geoip dans les diagnostics de session

**Impact** : Coherence geographique automatique — reduit les faux positifs anti-fraude

---

### #53b - CDP Fetch proxy authentifie nodriver `[0%]`

**Priorite** : P2 | **Fichiers** : `src/site_recorder.py`
> Le lanceur nodriver (#56) utilise `--proxy-server` en CLI qui ne supporte pas l'authentification proxy. nodriver expose `cdp.fetch.AuthRequired` + `cdp.fetch.continue_with_auth()` pour gerer les proxys authentifies nativement via CDP — bien plus fiable que les CLI args.

**Backend** :
- [ ] Dans `_launch_nodriver()` : si proxy avec username/password, utiliser CDP Fetch au lieu de `--proxy-server`
- [ ] Enregistrer handlers `fetch.AuthRequired` et `fetch.RequestPaused` avant `fetch.enable(handle_auth_requests=True)`
- [ ] Utiliser `asyncio.create_task()` pour les reponses (eviter blocage de toutes les requetes)
- [ ] Fallback sur `--proxy-server` si proxy sans auth

**Impact** : Support proxy authentifie complet pour nodriver — parite avec Camoufox/Chromium

---

### #54b - `get_frame_tree()` detection iframes nodriver `[0%]`

**Priorite** : P2 | **Fichiers** : `src/site_recorder.py`, `src/auto_executor.py`
> Au lieu d'ecouter `frameattached` puis filtrer (taches #9 et #64), nodriver offre `tab.get_frame_tree()` qui retourne l'arbre complet des frames en une seule commande CDP. Plus fiable pour scanner les iframes PSP au moment de l'auto-fill.

**Backend** :
- [ ] Pour le lanceur nodriver : utiliser `tab.get_frame_tree()` dans l'AutoExecutor pour scanner les iframes PSP
- [ ] Comparer avec l'approche `FrameInjector` existante pour les autres navigateurs
- [ ] Filtrer les iframes invisibles (<50px) directement depuis l'arbre
- [ ] Logger l'arbre des frames dans les diagnostics de session

**Impact** : Detection iframes plus fiable et instantanee en mode nodriver

---

### #55b - `verify_cf()` bypass Cloudflare nodriver `[0%]`

**Priorite** : P2 | **Fichiers** : `src/site_recorder.py`, `src/auto_executor.py`
> nodriver offre `page.verify_cf()` qui resout les challenges Cloudflare automatiquement (necessite OpenCV). L'AutoExecutor peut detecter la page de challenge CF et appeler cette methode avant de tenter l'auto-fill.

**Backend** :
- [ ] Detecter la page de challenge Cloudflare (titre "Just a moment..." ou selecteur `.cf-challenge`, `#challenge-running`)
- [ ] Si nodriver : appeler `page.verify_cf()` automatiquement
- [ ] Si autre navigateur : logger un warning "Challenge CF detecte — utiliser nodriver ou resoudre manuellement"
- [ ] Timeout configurable pour le challenge (defaut 30s)
- [ ] Prerequis optionnel : `pip install opencv-python` dans requirements.txt

**Impact** : Bypass automatique Cloudflare en mode nodriver — plus de blocage au demarrage

---

### Fichiers impactes v13.1

| Fichier | Modifications |
|---------|--------------|
| `src/site_recorder.py` | `humanize`, `disable_coop`, `bypass_csp`, `enable_cache`, `geoip`, CDP Fetch nodriver, `get_frame_tree` |
| `src/auto_executor.py` | `press_sequentially`, `add_locator_handler`, `route_web_socket`, `geoip` coherence, `verify_cf` |
| `src/hybrid_checkout.py` | `route_from_har`, `storage_state`, `add_locator_handler` |

### Ordre d'implementation v13.1

1. **Sprint A** : #43 (humanize) + #44 (disable_coop) + #45 (bypass_csp) + #46b (add_locator_handler) — anti-detection + robustesse immediate, parametres de constructeur
2. **Sprint B** : #47b (press_sequentially) + #48b (enable_cache) + #52b (geoip) — auto-fill ameliore
3. **Sprint C** : #49b (HAR replay) + #50b (storage_state) + #51b (route_web_socket) — persistence + monitoring
4. **Sprint D** : #53b (CDP Fetch nodriver) + #54b (get_frame_tree) + #55b (verify_cf) — ameliorations nodriver

**Dependances :**
- v13.1 depend de v13 (auto_executor et callback on_post_navigation doivent exister)
- Sprint A est independant de B/C/D
- Sprint D est independant de B/C (nodriver-only)

---

## Ameliorations v13.2 — Integration addon AI-Assistant (10 taches) `[0%]`

> **Source** : Analyse croisee du [roadmap-ai-assistant.md](roadmap-ai-assistant.md) (159 taches, 8 phases).
> **Objectif** : Exploiter l'addon AI pour ameliorer la qualite de l'auto-fill, du diagnostic d'erreurs, et de la generation de config — tout en garantissant un fonctionnement complet sans AI (pas de cle API, addon desactive, ou service indisponible).
> **Principe** : `_try_ai()` — wrapper graceful degradation. L'AI est un **bonus**, jamais un prerequis.
> **Derniere MAJ** : 2026-02-18

### Pattern de degradation gracieuse

```python
def _try_ai(func_name, *args, **kwargs):
    """Try AI assistance, return None if unavailable."""
    try:
        from src.addons_loader import AddonsLoader
        loader = AddonsLoader.instance() if hasattr(AddonsLoader, 'instance') else None
        if not loader:
            return None
        ai = loader.get_addon("ai-assistant")
        if not ai or not ai.get("module"):
            return None
        module = ai["module"]
        if hasattr(module, '_is_available') and not module._is_available():
            return None
        func = getattr(module, func_name, None)
        if not func:
            return None
        return func(*args, **kwargs)
    except Exception:
        return None  # AI failure never blocks the flow
```

### Progression v13.2

| Priorite | Taches | Completes | Progression |
|----------|--------|-----------|-------------|
| P0 | 3 | 0 | `░░░░░░░░░░░░░░░░░░░░ 0%` |
| P1 | 4 | 0 | `░░░░░░░░░░░░░░░░░░░░ 0%` |
| P2 | 3 | 0 | `░░░░░░░░░░░░░░░░░░░░ 0%` |
| **Total** | **10** | **0** | `░░░░░░░░░░░░░░░░░░░░ 0%` |

---

### #56 - AI-assisted step failure diagnosis `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`, `src/hybrid_checkout.py`
> Quand `try_fill_page()` echoue sur un champ (selecteur introuvable, valeur rejetee, dropdown vide), envoyer le contexte DOM comprime a `suggest_fix()` de l'addon AI. L'AI retourne un correctif (selecteur alternatif, valeur adaptee, action prerequise). **Sans AI** : comportement actuel — log l'erreur et skip.

**Backend** :
- [ ] Apres echec d'un `_try_fill_step()`, collecter le contexte : HTML du champ parent, selecteur tente, erreur
- [ ] Appeler `_try_ai("suggest_fix", context)` — retourne `{fix_type, selector, value, explanation}` ou `None`
- [ ] Si fix retourne : tenter une seconde fois avec le correctif AI
- [ ] Logger le resultat (AI fix applied / AI fix failed / AI unavailable)
- [ ] **Sans AI** : aucun retry supplementaire, comportement identique a v13.1

**Impact** : Auto-healing intelligent des echecs de remplissage — +15-25% de champs remplis avec succes

**Ref AI roadmap** : M3.2 `suggest_fix()` (#75), M3.3 `_on_step_failure` (#79)

---

### #57 - AI-assisted selector suggestion `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`
> Quand un selecteur de `site_config` ne trouve aucun element sur la page, l'AI peut analyser le DOM et suggerer un selecteur alternatif base sur le contexte semantique. **Sans AI** : skip le champ comme aujourd'hui.

**Backend** :
- [ ] Detecter les selecteurs "dead" (querySelector retourne null)
- [ ] Envoyer le DOM comprime + le nom du champ + l'ancien selecteur a `_try_ai("suggest_selector", context)`
- [ ] Si suggestion retournee et l'element existe : utiliser pour ce fill, ajouter `_ai_suggested: true` dans les metadata
- [ ] Proposer la mise a jour du site_config dans le rapport de session (pas de modification auto)
- [ ] **Sans AI** : skip silencieux, le champ apparait dans le resume des champs manquants

**Impact** : Resilience face aux changements de DOM des sites marchands

**Ref AI roadmap** : M6.2 DOM Index (#133-#137), M3.2 `suggest_fix()` (#75)

---

### #58 - AI-assisted field value inference `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`
> Quand un champ est detecte mais qu'aucune valeur n'est disponible dans `data_map` (champ non standard, format specifique au site), l'AI peut inferer la valeur depuis le label/placeholder et le profil. **Sans AI** : le champ est skip et l'utilisateur remplit manuellement.

**Backend** :
- [ ] Detecter les champs visibles sans valeur dans `data_map` (candidats a l'inference)
- [ ] Collecter le contexte : label, placeholder, type, attributs `name`/`id`, autocomplete
- [ ] Appeler `_try_ai("infer_field_value", field_context, profile_data)` — retourne `{value, confidence, reasoning}`
- [ ] Seuil de confiance configurable (defaut 0.8) — en dessous, ne pas remplir
- [ ] Marquer les champs remplis par AI inference dans les metadata session
- [ ] **Sans AI** : champ skip, l'utilisateur remplit manuellement (pas de regression)

**Impact** : Remplissage de champs non-standard (ex: "Raison sociale", "Code NAF", formats d'adresse locaux)

**Ref AI roadmap** : M3.1 Context builder (#68-#72), M3.2 core functions (#73-#76)

---

### #59 - AI config review avant auto-fill `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`
> Avant de lancer l'auto-fill, soumettre le `site_config` + le DOM de la page a `review_config()` pour detecter les incoherences (phases obsoletes, selecteurs suspects, steps manquants). **Sans AI** : le config est utilise tel quel.

**Backend** :
- [ ] Au demarrage de la session hybride, appeler `_try_ai("review_config", site_config, dom_snapshot)`
- [ ] Si avertissements retournes : afficher dans l'overlay (icone ⚠) et logger
- [ ] Si corrections suggerees : les stocker pour application optionnelle (pas d'auto-apply)
- [ ] Timeout court (5s max) pour ne pas retarder le demarrage
- [ ] **Sans AI** : aucun review, demarrage immediat comme aujourd'hui

**Impact** : Detection precoce de configs obsoletes avant de perdre du temps en remplissage

**Ref AI roadmap** : M3.2 `review_config()` (#76), M3.3 `_on_config_generated` (#80)

---

### #60 - AI post-session analysis report `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`
> A la fin de la session hybride, envoyer la session complete a `analyze_session()` pour obtenir un rapport qualite : patterns appris, selecteurs fragiles, suggestions d'amelioration. **Sans AI** : rapport standard existant (resume de couverture).

**Backend** :
- [ ] Hook `_on_session_recorded` : appeler `_try_ai("analyze_session", session_data)`
- [ ] Fusionner le rapport AI avec le rapport standard (sections additionnelles, pas de remplacement)
- [ ] Inclure : selecteurs fragiles identifies, patterns de navigation, suggestions de phases
- [ ] Sauvegarder le rapport AI dans `session_data["ai_analysis"]` (optionnel)
- [ ] **Sans AI** : rapport standard inchange, pas de section AI

**Impact** : Feedback intelligent post-session pour ameliorer les futurs enregistrements

**Ref AI roadmap** : M3.2 `analyze_session()` (#73), M3.3 `_on_session_recorded` (#78), M6.1 Feedback loop (#127-#131)

---

### #61 - AI-assisted pattern recognition pour learned items `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`, `src/auto_executor.py`
> Utiliser l'AI pour analyser les champs remplis manuellement par l'utilisateur et en deduire des patterns reutilisables pour les sessions futures (learned items enrichis). **Sans AI** : learned items base sur le matching exact (comportement actuel).

**Backend** :
- [ ] Apres que l'utilisateur remplisse un champ manuellement, capturer le contexte complet
- [ ] En fin de session, envoyer les champs manuels a `_try_ai("extract_patterns", manual_fields)`
- [ ] L'AI retourne des mappings generalises (ex: "Raison sociale" → `company_name`, pattern `*social*`)
- [ ] Stocker les patterns comme learned items avec `source: "ai_inferred"` et `confidence`
- [ ] **Sans AI** : learned items bases sur le nom exact du champ (comportement v13)

**Impact** : Apprentissage accelere — les champs remplis manuellement une fois sont auto-remplis les fois suivantes

**Ref AI roadmap** : M6.1 Feedback loop (#127-#131), M6.2 DOM Index (#133-#137)

---

### #62 - Vision-based failure analysis `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`
> Quand l'auto-fill echoue sur une page et que le mode vision est disponible, envoyer un screenshot a l'AI pour analyse visuelle (captcha non detecte, popup non fermee, erreur visuelle). **Sans AI** : pas d'analyse visuelle.

**Backend** :
- [ ] Apres echec `try_fill_page()` avec >50% de champs en erreur, capturer un screenshot
- [ ] Appeler `_try_ai("analyze_screenshot", screenshot_base64, context)`
- [ ] L'AI retourne : type de blocage (captcha, overlay, erreur formulaire, page inattendue)
- [ ] Logger l'analyse et afficher un hint dans l'overlay si applicable
- [ ] Prerequis : mode vision active dans la config AI (`vision_enabled: true`)
- [ ] **Sans AI** : pas de screenshot analysis, l'utilisateur diagnostique visuellement

**Impact** : Diagnostic automatique des blocages visuels — l'utilisateur sait immediatement quoi faire

**Ref AI roadmap** : M6.3 Vision mode (#138-#142)

---

### #63 - AI-assisted PSP detection et 3DS handling `[0%]`

**Priorite** : P2 | **Fichiers** : `src/auto_executor.py`
> Utiliser l'AI pour identifier le PSP de la page de paiement (Stripe, Adyen, PayPal, etc.) quand la detection par regles (#8 du recorder) echoue. Adapter l'auto-fill en consequence. **Sans AI** : detection PSP par patterns regex uniquement.

**Backend** :
- [ ] Si la detection PSP standard retourne `unknown`, envoyer le DOM de la page paiement a `_try_ai("detect_psp", dom_snapshot)`
- [ ] L'AI retourne : `{psp_name, confidence, iframe_selectors, known_quirks}`
- [ ] Si confiance > 0.7 : utiliser les quirks PSP retournes pour adapter le remplissage
- [ ] Logger la detection AI dans les metadata de session
- [ ] **Sans AI** : detection par patterns regex existante (#8), pas de regression

**Impact** : Detection PSP elargie — support de PSP rares ou customises

**Ref AI roadmap** : M3.1 Context builder (#68-#72), M6.2 DOM Index (#133-#137)

---

### #64 - AI chat assistant dans l'overlay hybride `[0%]`

**Priorite** : P2 | **Fichiers** : `src/recording_engine.py`, `src/supervised_recorder.js`
> Ajouter un bouton chat dans l'overlay hybride qui permet a l'utilisateur de poser des questions contextuelles a l'AI ("pourquoi ce champ n'est pas rempli ?", "quel PSP est utilise ?"). **Sans AI** : bouton cache, pas d'interface chat.

**Backend + Frontend** :
- [ ] Ajouter un bouton "AI" dans l'overlay (visible uniquement si `_try_ai("ping")` retourne `True`)
- [ ] Au clic : ouvrir un mini-chat en bas de l'overlay (3-4 lignes max)
- [ ] Chaque question envoie le contexte page + session a `_try_ai("chat", question, context)`
- [ ] Reponse affichee inline dans l'overlay
- [ ] **Sans AI** : bouton absent, interface inchangee

**Impact** : Assistance interactive pendant le checkout hybride

**Ref AI roadmap** : M3.2 `chat()` (#77), M4.1 Chat interface (#82-#85)

---

### #65 - AI-assisted config generation depuis URL `[0%]`

**Priorite** : P2 | **Fichiers** : `src/hybrid_checkout.py`
> Avant la premiere session hybride sur un nouveau site (pas de site_config), proposer de generer un site_config de base via l'AI en analysant l'URL cible. **Sans AI** : pas de pre-generation, l'utilisateur fait un enregistrement recorder complet d'abord.

**Backend** :
- [ ] Au lancement hybride sans site_config : appeler `_try_ai("generate_config_from_url", url)`
- [ ] Si config retourne : la proposer a l'utilisateur (preview dans l'overlay, bouton Accept/Reject)
- [ ] Si acceptee : sauvegarder comme site_config temporaire et lancer l'auto-fill
- [ ] Si rejetee ou pas d'AI : basculer en mode recorder pur (pas d'auto-fill)
- [ ] **Sans AI** : message "Pas de site_config — mode recorder actif", comportement identique au site recorder

**Impact** : Zero-config pour un premier checkout — l'AI genere une base utilisable immediatement

**Ref AI roadmap** : M3.2 core functions (#73-#76), M3.3 `_on_config_generated` (#80)

---

### Fichiers impactes v13.2

| Fichier | Modifications |
|---------|--------------|
| `src/auto_executor.py` | `_try_ai()` wrapper, #56 step failure, #57 selector suggestion, #58 field inference, #63 PSP detection |
| `src/hybrid_checkout.py` | #59 config review, #60 post-session, #61 patterns, #62 vision, #65 config generation |
| `src/recording_engine.py` | #64 chat button dans overlay |
| `src/supervised_recorder.js` | #64 mini-chat UI dans overlay |

### Ordre d'implementation v13.2

1. **Sprint E** : #56 (step failure) + #57 (selector suggestion) + #58 (field inference) — impact immediat sur qualite auto-fill, P0
2. **Sprint F** : #59 (config review) + #60 (post-session) + #61 (patterns) + #62 (vision) — intelligence post/pre session, P1
3. **Sprint G** : #63 (PSP detection) + #64 (chat overlay) + #65 (config generation) — fonctionnalites avancees, P2

**Dependances :**
- v13.2 depend de v13 (auto_executor et callback architecture doivent exister)
- v13.2 est independant de v13.1 (peut etre implemente en parallele)
- L'addon `ai-assistant` doit etre installe (Phase 1-3 du roadmap-ai-assistant.md minimum)
- **Aucune tache v13.2 ne bloque les fonctionnalites existantes** — tout fonctionne sans AI

---

## Ameliorations v13.3 — Paiement avance, Anti-detection & Resilience (15 taches) `[0%]`

> **Source** : Analyse codebase (edge cases paiement, hardcoded values), Playwright v1.45-v1.57 (Clock API, ARIA snapshots, mouse steps), anti-detection 2025/2026 (TLS/HTTP2 fingerprinting, cross-layer consistency), session replay patterns (rrweb incremental save).
> **Objectif** : Supporter les flows de paiement modernes (3DS2, iframes PSP, CAPTCHA, Apple/Google Pay), renforcer l'anti-detection et la resilience de l'auto-fill.
> **Derniere MAJ** : 2026-02-18

### Progression v13.3

| Priorite | Taches | Completes | Progression |
|----------|--------|-----------|-------------|
| P0 | 4 | 0 | `░░░░░░░░░░░░░░░░░░░░ 0%` |
| P1 | 5 | 0 | `░░░░░░░░░░░░░░░░░░░░ 0%` |
| P2 | 6 | 0 | `░░░░░░░░░░░░░░░░░░░░ 0%` |
| **Total** | **15** | **0** | `░░░░░░░░░░░░░░░░░░░░ 0%` |

---

### #66 - 3DS2 challenge handling `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`, `src/hybrid_checkout.py`
> Detecter les iframes ACS (Access Control Server) pour 3D Secure 2, pause l'auto-fill, alerter l'utilisateur pour saisie OTP, reprendre apres le challenge. Pattern human-in-the-loop.

**Backend** :
- [ ] Detecter les iframes 3DS : patterns URL `acs.*.com`, `3ds.*.com`, `secure.*.com`, `authentication.*.com`
- [ ] Quand iframe ACS detectee : pause `AutoExecutor`, afficher dans l'overlay "⏸ 3DS Challenge — entrez le code OTP"
- [ ] Surveiller la disparition de l'iframe ACS (redirect retour merchant) pour reprendre l'auto-fill
- [ ] Timeout configurable (defaut 120s) — si depasse, logger echec 3DS
- [ ] Capturer le type de challenge (OTP SMS, app push, biometric) si detectable depuis le DOM

**Impact** : Checkout complet avec SCA/PSD2 sans intervention manuelle complexe

---

### #67 - Payment iframe fill (Stripe/Adyen/PayPal) `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`
> Les formulaires de paiement modernes sont dans des iframes cross-origin (Stripe Elements, Adyen Drop-in, PayPal). L'AutoExecutor doit naviguer dans ces iframes pour remplir les champs carte.

**Backend** :
- [ ] Detecter les iframes PSP par URL : `js.stripe.com`, `checkoutshopper*.adyen.com`, `*.paypal.com`
- [ ] Utiliser `page.frame_locator("iframe[src*='stripe']")` + inner locator pour acceder aux champs
- [ ] Mapper les champs PSP connus : `cardnumber`, `exp-date`, `cvc` (Stripe), `encryptedCardNumber` (Adyen)
- [ ] Prerequis : `disable_coop=True` (#44) pour acceder aux iframes cross-origin
- [ ] Si iframe inaccessible (sandboxed) : logger warning, laisser l'utilisateur remplir manuellement

**Impact** : Auto-fill des champs carte dans les iframes PSP — couvre 80%+ des sites e-commerce

---

### #68b - Apple Pay / Google Pay detection `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`, `src/hybrid_checkout.py`
> Apple Pay utilise un modal natif OS (`ApplePaySession`) non-automatisable. Google Pay ouvre un popup cross-origin. L'AutoExecutor doit detecter ces cas et adapter son comportement.

**Backend** :
- [ ] Detecter Apple Pay : intercepter `window.ApplePaySession` via JS inject, ou detecter bouton `.apple-pay-button`
- [ ] Si Apple Pay detecte : marquer `payment_method: "apple_pay"`, afficher "⚠ Apple Pay — intervention manuelle requise"
- [ ] Detecter Google Pay : bouton `.gpay-button`, `[aria-label*="Google Pay"]`
- [ ] Si Google Pay : cliquer le bouton, attendre le popup, detecter la completion via `page.on("popup")`
- [ ] Stocker le type de paiement detecte dans `session_data["payment_method_detected"]`

**Impact** : Gestion propre des wallets digitaux — pas de tentative de fill sur modal natif

---

### #69b - CAPTCHA detection + auto-pause `[0%]`

**Priorite** : P0 | **Fichiers** : `src/auto_executor.py`
> Detecter les CAPTCHAs presents sur la page de checkout et pause l'auto-fill jusqu'a resolution manuelle (ou via service tiers si addon captcha actif).

**Backend** :
- [ ] Detecter : `.g-recaptcha`, `[data-sitekey]`, `iframe[src*='hcaptcha']`, `iframe[src*='challenges.cloudflare']`, `.cf-turnstile`
- [ ] Si CAPTCHA detecte : pause auto-fill, afficher dans l'overlay "⏸ CAPTCHA detecte — resolvez puis appuyez Entree"
- [ ] Tenter integration avec `addon-captcha` si disponible : `_try_addon("captcha", "solve", captcha_element)`
- [ ] Apres resolution (element disparu ou iframe changee) : reprendre l'auto-fill
- [ ] Logger le type de CAPTCHA et le temps de resolution dans la session

**Impact** : Le checkout ne tente pas de remplir par-dessus un CAPTCHA — plus de fills perdus

---

### #70b - ARIA snapshot validation avant auto-fill `[0%]`

**Priorite** : P1 | **Fichiers** : `src/auto_executor.py`, `src/hybrid_checkout.py`
> Avant de lancer l'auto-fill sur une page, comparer l'ARIA snapshot actuel avec celui enregistre dans le site_config. Si la structure a significativement change, avertir l'utilisateur.

**Backend** :
- [ ] Au demarrage auto-fill : capturer `page.locator("form").aria_snapshot()` (Playwright v1.49+)
- [ ] Comparer avec `site_config["_aria_snapshot"][phase]` si present
- [ ] Score de similarite structurelle (diff YAML) : > 80% = OK, 50-80% = warning, < 50% = "Site modifie significativement"
- [ ] Si warning/erreur : afficher dans l'overlay, continuer l'auto-fill (best effort)
- [ ] **Sans ARIA snapshot dans config** : skip la validation, comportement normal

**Impact** : Detection precoce des sites qui ont change leur checkout — evite des fills sur mauvais champs

---

### #71b - Multi-selector fallback chain `[0%]`

**Priorite** : P1 | **Fichiers** : `src/auto_executor.py`
> `try_fill_step()` teste actuellement un seul selecteur CSS. Implementer une chaine de fallback : role → label → testid → CSS, en utilisant les multi-selectors captures par le recorder (#105 Sprint 12).

**Backend** :
- [ ] Lire `step["selectors"]` (array) au lieu de `step["selector"]` (string)
- [ ] Tester dans l'ordre de stabilite : `page.get_by_role()`, `page.get_by_label()`, `page.get_by_test_id()`, `page.query_selector(css)`
- [ ] Premier match visible = selecteur utilise
- [ ] Logger quel selecteur a matche (pour feedback qualite)
- [ ] Backward-compatible : si `selectors` absent, utiliser `selector` (string) comme fallback

**Impact** : Resilience x3-4 face aux changements de DOM — le checkout fonctionne meme si le CSS change

---

### #72b - Smart wait avant auto-fill `[0%]`

**Priorite** : P1 | **Fichiers** : `src/auto_executor.py`
> Detecter les spinners/loaders visibles sur la page et attendre leur disparition avant de remplir les champs. Evite les fills sur une page encore en chargement.

**Backend** :
- [ ] Avant `try_fill_page()` : scanner les indicateurs de chargement courants
  - Selecteurs : `.spinner`, `.loading`, `.loader`, `[aria-busy="true"]`, `.skeleton`
  - Attributs : `disabled` sur les inputs
- [ ] Si loader detecte : attendre sa disparition (max 10s) via `locator.wait_for(state="hidden")`
- [ ] Si timeout : log warning et tenter le fill quand meme (best effort)
- [ ] Utiliser les wait conditions inferees (#106 Sprint 12) si disponibles dans le site_config

**Impact** : Plus de fills sur des champs disabled/loading — +10-15% de succes auto-fill

---

### #73b - Network response validation post-submit `[0%]`

**Priorite** : P1 | **Fichiers** : `src/auto_executor.py`, `src/hybrid_checkout.py`
> Apres soumission d'un formulaire, verifier la reponse API pour detecter success/erreur/validation failure. Adapter le comportement en consequence.

**Backend** :
- [ ] Intercepter les reponses reseau apres clic bouton submit : `page.on("response")`
- [ ] Classifier : 200/201 = success, 422/400 = validation error, 500 = server error, 302 = redirect
- [ ] Si validation error (422) : parser le body pour extraire les messages d'erreur, afficher dans l'overlay
- [ ] Si success + redirect : suivre la redirection, detecter la phase suivante
- [ ] Logger le status et le body (tronque) dans les metadata de session

**Impact** : Feedback immediat apres soumission — l'utilisateur sait si le fill a reussi ou non

---

### #74b - Clock API session keep-alive `[0%]`

**Priorite** : P1 | **Fichiers** : `src/hybrid_checkout.py`
> Utiliser le Clock API de Playwright (v1.45+) pour geler le temps cote navigateur et empecher l'expiration de session pendant un checkout lent ou une pause manuelle.

**Backend** :
- [ ] Au demarrage de la session hybride : `page.clock.install()`
- [ ] Geler le temps : `page.clock.set_fixed_time(datetime.now())` quand l'utilisateur est idle > 60s
- [ ] Reprendre le temps reel quand l'utilisateur interagit
- [ ] Desactiver automatiquement avant la phase paiement (timestamps critiques pour les tokens)
- [ ] Configurable : `hybrid_freeze_clock: true` dans settings (defaut false)

**Impact** : Plus d'expiration de session pendant les pauses reflexion — UX fluide

---

### #75b - HTTP/2 fingerprint coherence `[0%]`

**Priorite** : P2 | **Fichiers** : `src/site_recorder.py`, `src/hybrid_checkout.py`
> S'assurer que toutes les requetes HTTP hors-navigateur (verification proxy, API calls internes) ne trahissent pas l'empreinte. Utiliser `curl_cffi` ou router par le navigateur.

**Backend** :
- [ ] Auditer les requetes `requests.get()`/`requests.post()` dans le code (proxy check, API calls)
- [ ] Remplacer par `curl_cffi.requests` qui reproduit les fingerprints TLS/HTTP2 du navigateur
- [ ] Ou router via `page.evaluate(() => fetch(...))` pour utiliser le network stack du browser
- [ ] Ajouter `curl_cffi` dans `requirements.txt` (optionnel, fallback sur `requests` si absent)

**Impact** : Coherence cross-layer — les anti-bots ne detectent plus de requetes "robot" a cote du navigateur humain

---

### #76b - Mouse movement steps humanisation `[0%]`

**Priorite** : P2 | **Fichiers** : `src/auto_executor.py`
> Playwright v1.56+ : `locator.click(steps=N)` genere N mousemove intermediaires. Rend les clics de l'AutoExecutor plus humains.

**Backend** :
- [ ] Dans `_try_click_step()` : utiliser `locator.click(steps=random.randint(8, 15))`
- [ ] Dans `_try_fill_step()` : ajouter un hover prealable avec `locator.hover(steps=5)`
- [ ] Combine avec `humanize=True` de Camoufox (#43) pour double couverture
- [ ] Configurable : `auto_fill_mouse_steps: true` dans settings (defaut true)

**Impact** : Anti-detection amelioree — les patterns de clic sont indistinguables d'un humain

---

### #77b - Fingerprint self-test au demarrage `[0%]`

**Priorite** : P2 | **Fichiers** : `src/site_recorder.py`, `src/hybrid_checkout.py`
> Au demarrage, naviguer vers un endpoint interne qui verifie la coherence de l'empreinte (User-Agent, platform, WebGL, Canvas) et alerter si des inconsistances sont detectees.

**Backend** :
- [ ] Creer un endpoint `/api/recorder/fingerprint-check` dans le dashboard
- [ ] Le navigateur y accede au demarrage et execute un script JS de verification :
  - `navigator.userAgent` vs UA attendu
  - `navigator.platform` vs OS attendu
  - `WebGLRenderingContext.getParameter(UNMASKED_RENDERER)` vs GPU attendu
  - Canvas fingerprint hash vs hash attendu
- [ ] Logger les inconsistances comme warnings (pas bloquant)
- [ ] Afficher un resume dans la console : "Fingerprint check: 4/4 OK" ou "⚠ 2 inconsistances detectees"

**Impact** : Detection proactive des failles d'empreinte avant de se faire bloquer par un anti-bot

---

### #78b - Incremental session save `[0%]`

**Priorite** : P2 | **Fichiers** : `src/hybrid_checkout.py`
> Auto-save la session hybride (events, filled fields, learned items) toutes les 60 secondes. Permet de reprendre apres un crash sans tout perdre.

**Backend** :
- [ ] Timer async (ou dans le heartbeat) : save toutes les 60s vers `hybrid_session_autosave.json`
- [ ] Inclure : events captures, champs remplis, learned items mis a jour, phase courante
- [ ] Au redemarrage : detecter l'autosave et proposer "Reprendre la session precedente ?"
- [ ] Supprimer l'autosave apres completion normale
- [ ] Fusionner avec le mecanisme du recorder (#107 Sprint 12) pour eviter la duplication

**Impact** : Zero perte de donnees en cas de crash — la session reprend la ou elle s'est arretee

---

### #79b - Cross-domain redirect tracking `[0%]`

**Priorite** : P2 | **Fichiers** : `src/hybrid_checkout.py`, `src/auto_executor.py`
> Tracker les chaines de redirect entre domaines (merchant → PSP → 3DS ACS → merchant) et stocker la sequence dans la session pour diagnostic et replay.

**Backend** :
- [ ] Intercepter `page.on("framenavigated")` et `page.on("response")` pour les redirects 301/302/303
- [ ] Construire un graph de navigation : `[{from_url, to_url, status, timestamp}]`
- [ ] Stocker dans `session_data["redirect_chain"]`
- [ ] Detecter les boucles de redirect (merchant → PSP → merchant → PSP) comme anomalie
- [ ] Utile pour le debug des echecs 3DS et les flows multi-domaines

**Impact** : Visibilite complete du parcours de paiement — debug 10x plus rapide

---

### #80b - Form validation error detection `[0%]`

**Priorite** : P2 | **Fichiers** : `src/auto_executor.py`, `src/supervised_recorder.js`
> Playwright v1.49+ : `toHaveAccessibleErrorMessage()` detecte les erreurs formulaire ARIA. L'overlay affiche quels champs sont en erreur apres un fill.

**Backend + Frontend** :
- [ ] Apres `try_fill_page()` : scanner les champs pour `aria-invalid="true"`, `aria-errormessage`, `.error`, `.is-invalid`
- [ ] Collecter les messages d'erreur associes (aria-errormessage, `.error-message`, `::after` content)
- [ ] Afficher dans l'overlay : "⚠ 2 champs en erreur : Email (format invalide), Tel (requis)"
- [ ] Stocker dans `session_data["fill_errors"]` pour diagnostic
- [ ] Permet a l'utilisateur de corriger immediatement les champs problematiques

**Impact** : Feedback visuel immediat sur les erreurs de remplissage — plus besoin de deviner quel champ pose probleme

---

### Fichiers impactes v13.3

| Fichier | Modifications |
|---------|--------------|
| `src/auto_executor.py` | #66 3DS pause, #67 PSP iframe fill, #68b wallet detection, #69b CAPTCHA pause, #70b ARIA validation, #71b multi-selector, #72b smart wait, #73b response validation, #76b mouse steps, #80b error detection |
| `src/hybrid_checkout.py` | #66 3DS orchestration, #68b wallet detection, #73b response validation, #74b Clock API, #75b HTTP/2, #77b fingerprint test, #78b incremental save, #79b redirect tracking |
| `src/supervised_recorder.js` | #80b error display dans overlay |
| `src/site_recorder.py` | #75b HTTP/2 coherence, #77b fingerprint self-test |

### Ordre d'implementation v13.3

1. **Sprint H** : #66 (3DS2) + #67 (PSP iframe fill) + #68b (Apple/Google Pay) + #69b (CAPTCHA) — paiement complet, P0
2. **Sprint I** : #70b (ARIA validation) + #71b (multi-selector) + #72b (smart wait) + #73b (response validation) + #74b (Clock API) — qualite auto-fill, P1
3. **Sprint J** : #75b (HTTP/2) + #76b (mouse steps) + #77b (fingerprint test) + #78b (incremental save) + #79b (redirect tracking) + #80b (error detection) — anti-detection + resilience, P2

**Dependances :**
- v13.3 depend de v13 (auto_executor doit exister)
- #67 (PSP iframe) depend de #44 (disable_coop) de v13.1
- #71b (multi-selector) depend de #105 (Sprint 12 recorder) pour avoir les multi-selectors dans le site_config
- #70b (ARIA snapshot) depend de #104 (Sprint 12 recorder) pour avoir les snapshots
- v13.3 est independant de v13.2 (peut etre implemente en parallele)

---

## Historique v1-v12 (44/44 taches completees)

Les taches suivantes ont ete implementees sur l'ancien modele injection-first. Les composants reutilisables (HybridSession, recording_engine, overlay, keyboard, etc.) sont conserves dans la v13.

**Modules existants a reutiliser (pas reimplementer) :**

| Module existant | Fichier | Ce qu'il fait |
|----------------|---------|---------------|
| `ScreenshotManager` | `checkout/session_utils.py:24-93` | Capture, rotation, nommage |
| `pre_checkout_validation()` | `checkout/validation.py` | Pre-scan des selectors dans le DOM |
| `try_close_overlay()` | `checkout/field_safety.py:216-245` | Detection + fermeture modales/overlays |
| `calculate_confidence_score()` | `auto_to_site_config.py:2302+` | Scoring qualite des selectors |
| `FIELD_MAPPING_PATTERNS` | `field_patterns.py:41-100+` | Inference type de champ (FR/EN/DE/ES) |
| `AUTOCOMPLETE_MAP` | `field_patterns.py:15-38` | Mapping HTML autocomplete → noms |
| `CheckoutStateMachine` | `checkout/advanced.py:24-98` | Detection phase via DOM |
| `_selector_healing_log` | `injection_engine.py:65,2160` | Log auto-healing des selectors |
| `RecorderState._seen_events` | `site_recorder.py:78-125` | Dedup O(1) par set |
| `_on_frame_attached()` | `site_recorder.py:1971-1993` | Injection recorder dans iframes |
| `scan_page_fields()` | `universal_field_scanner.py:521-585` | Scan semantique champs visibles |
| `scan_page_buttons()` | `universal_field_scanner.py:588-624` | Scan boutons avec intent |
| `generate_site_config_from_session()` | `site_recorder.py:176-304` | Session → site_config |
| `broadcast_to_channel()` | `websocket_handler.py:57-71` | WebSocket temps reel |
| `supervised_recorder.js` | `src/supervised_recorder.js` | Capture bot vs humain (516 lignes) |
| `addon-recorder` | `addons/addon-recorder/__init__.py` | API REST sessions (453 lignes) |

---

## Progression globale

```
[█████████████████████] 100% (44/44 taches)
```

| Priorite | Taches | Completes | Progression |
|----------|--------|-----------|-------------|
| P0 - Fondation critique | 9 | 9 | **100%** |
| P1 - Impact fort | 14 | 14 | **100%** |
| P2 - Intelligence | 11 | 11 | **100%** |
| P3 - Polish | 10 | 10 | **100%** |

---

## P0 - Fondation critique (9 taches) `[100%]`

---

### #0 - Refactoring : classe HybridSession `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `src/hybrid_checkout.py`
> **Prerequis de tout le reste.** Les 5 variables globales (`_learned_items`, `_steps_to_remove`, `_user_choice`, `_add_mode`, `_undo_requested`) empechent le multi-session, l'autosave, le batch et le dashboard. Refactorer en classe serialisable.

**Backend** (Python - hybrid_checkout.py) :
- [x] Creer classe `HybridSession` avec attributs d'instance (remplace les globales lignes 38-42)
- [x] Attributs : `session_id` (UUID), `domain`, `url`, `profile`, `learned_items`, `steps_to_remove`, `status`
- [x] Methodes : `save()` → `data/hybrid_sessions/{session_id}.json`, `load(session_id)`, `to_dict()`
- [x] Refactorer `learn_mode_callback()` pour recevoir la session en parametre au lieu de toucher des globales
- [x] Refactorer `main()` pour creer et piloter une instance `HybridSession`
- [x] Extraire `_resolve_field_value()` de `supervised_mode.py` vers `src/checkout/field_utils.py`

**Schema JSON de session** :
```json
{
  "session_id": "uuid",
  "domain": "example.com",
  "start_url": "https://...",
  "profile_name": "profil_1",
  "status": "in_progress|paused|merged|abandoned",
  "started_at": "ISO-8601",
  "last_update": "ISO-8601",
  "learned_items": [
    {
      "step_name": "...",
      "phase": "phase_2",
      "selector": "...",
      "selector_alt": [],
      "element_tag": "BUTTON",
      "element_text": "...",
      "interaction_type": "click|input|dropdown|checkbox",
      "value_entered": null,
      "field_type": null,
      "confidence_score": 85,
      "screenshot_path": null,
      "timestamp": 1234567890,
      "event": {}
    }
  ],
  "steps_to_remove": ["step_a", "step_b"],
  "healing_log": {},
  "diagnostics": []
}
```

**Impact** : Debloque #1 (autosave), #8 (dashboard), #15 (multi-URL), #10 (cross-session)

---

### #0b - Extraction recording_engine.py (module partage) `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `src/recording_engine.py` (nouveau), `src/site_recorder.py`, `src/hybrid_checkout.py`
> `site_recorder.py` et `hybrid_checkout.py` dupliquent ~200 lignes de logique identique (dedup events, keyboard polling Win32, injection iframes, gestion crash/page fermee). Plutot que fusionner les deux fichiers (roles fondamentalement differents), extraire les composants partages dans un module reutilisable.

**Architecture** : 7 composants extraits (~300 lignes), importes par les deux fichiers :

```
recording_engine.py
├── EventCapture        # Dedup O(1) par set, normalisation events, cle (timestamp, type, selector[:30])
│                        # Source: RecorderState._seen_events (site_recorder.py:78-125)
├── KeyboardListener    # Thread polling Win32 GetAsyncKeyState, debounce, configurable keys
│                        # Source: keyboard_listener_thread() (site_recorder.py:410-458)
│                        #       + _check_keys_win32() (hybrid_checkout.py:44-70)
├── FrameInjector       # Injection JS dans page + iframes, listener frameattached, cross-origin safe
│                        # Source: _on_frame_attached() (site_recorder.py:1971-1993)
├── DialogHandler       # page.on("dialog") auto-accept/log, gestion alert/confirm/prompt
│                        # GAP: n'existe nulle part actuellement
├── PageHealthCheck     # Heartbeat (page.evaluate), detection crash, recovery callback
│                        # Source: _on_page_crash() (site_recorder.py:1886-1924)
│                        #       + check_page_alive() (checkout/robustness.py)
├── MemoryGuard         # Monitoring memoire, alerte seuils, emergency save callback
│                        # Source: _memory_monitor() (site_recorder.py)
└── OverlayManager      # Injection/update/hide overlay JS, status bar API
                         # Source: logique d'injection partagee entre les deux fichiers
```

**Backend** (Python - recording_engine.py) :
- [x] Creer `src/recording_engine.py` avec les 7 classes ci-dessus
- [x] `EventCapture` : `__init__(dedup_key_fn)`, `is_duplicate(event) → bool`, `register(event)`, `clear()`
- [x] `KeyboardListener` : `__init__(key_map: dict[int, str], callback: Callable, debounce_ms=300)`, `start()`, `stop()`, `is_running`
- [x] `FrameInjector` : `inject_all(page, script)`, `setup_auto_inject(page, script)`, `_on_frame_attached(frame, script)`
- [x] `DialogHandler` : `install(page, on_dialog_cb=None)`, `auto_accept_all(page)`
- [x] `PageHealthCheck` : `check_alive(page) → bool`, `start_heartbeat(page, interval_ms, on_dead_cb)`, `stop_heartbeat()`
- [x] `MemoryGuard` : `check_memory() → dict`, `check_and_purge(events)`
- [x] `OverlayManager` : `inject(page, html_template)`, `update_status(page, msg, type)`, `highlight(page, selector)`, `hide(page)`
- [x] Refactorer `site_recorder.py` pour importer depuis `recording_engine` (remplacer code inline)
- [x] Refactorer `hybrid_checkout.py` pour importer depuis `recording_engine` (remplacer code inline)
- [x] Tests unitaires : 47 tests passent (chaque composant teste avec mock Page)

**Impact** : Simplifie massivement #4 (keyboard→import), #6 (dedup→import), #7 (dialog→import), #9 (iframes→import). Le site_recorder perd ~200 lignes inline, le hybrid_checkout gagne la robustesse du recorder sans duplication.

---

### #1 - Autosave session pendant apprentissage `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `src/hybrid_checkout.py`
> Depend de #0. Sauvegarder incrementalement via `HybridSession.save()`.
> **Implemente dans Sprint 0** : `HybridSession.add_learned_item()` et `add_step_to_remove()` appellent `save()` automatiquement. `main()` utilise `find_pending(domain)` pour proposer la reprise. Status passe a `merged` apres revue.

**Backend** (Python - hybrid_checkout.py) :
- [x] Appeler `session.save()` apres chaque ajout a `learned_items` ou `steps_to_remove`
- [x] Au demarrage de `main()`, scanner `data/hybrid_sessions/` pour sessions `status: in_progress`
- [x] Si session pendante trouvee : proposer de reprendre (charger les items deja appris)
- [x] Nettoyage automatique du fichier apres merge reussi (`status → merged`)
- [x] Gestion conflit : si session pendante + nouveau run meme domaine → proposer ecrasement ou reprise

**Impact** : Zero perte d'apprentissage meme en cas de crash navigateur

---

### #2 - Capture valeurs d'input dans l'apprentissage `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `src/hybrid_checkout.py`
> Le callback `learn_mode_callback` capture les clics mais pas les valeurs saisies.
> **Sprint 2** : `on_console` capture `[SUPERVISED_EVENT]` (human_click, human_correction, human_paste). `_build_learned_item()` enrichit chaque item avec `value_entered`, `field_type`, `interaction_type`. Masquage des valeurs sensibles via `SENSITIVE_FIELD_TYPES`. Merge genere `verify_as` et `interaction`.

**Backend** (Python - hybrid_checkout.py) :
- [x] Etendre `on_console` / `_recorder_cb` : capturer `[SUPERVISED_EVENT]` (input, change, click avec valeurs)
- [x] Dans `learned_items`, ajouter `value_entered`, `field_type`, `interaction_type` via `_build_learned_item()`
- [x] Utiliser `field_patterns.FIELD_MAPPING_PATTERNS` + `AUTOCOMPLETE_MAP` via `_infer_field_type()`
- [x] `merge_learned_into_config()` : generer `verify_as` et `interaction` depuis `interaction_type` et `field_type`
- [x] Distinguer action clic vs saisie vs dropdown vs checkbox dans la revue (score colore + details)
- [x] Pour les champs sensibles (card, cvv, password) : masquer la valeur → `[card_number]`

**Impact** : Le mode hybride apprend les champs a remplir, pas seulement les boutons a cliquer

---

### #3 - Overlay visuel sur la page `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `src/supervised_recorder.js` (etendu), `src/hybrid_checkout.py`
> `supervised_recorder.js` (516→670 lignes) etendu avec overlay visuel, highlight pulse, keydown listener.
> **Sprint 2** : Bandeau fixe SWIFTFOX en haut avec status + compteur + raccourcis F-keys. `_hybridHighlight()` avec label flottant + pulse animation. Python injecte le script et met a jour le status/highlight via `page.evaluate()`. Masquage dans le finally.

**Backend** (Python - hybrid_checkout.py) :
- [x] `_load_supervised_script()` : charge et cache `supervised_recorder.js`
- [x] Injecte le script enrichi dans `learn_mode_callback()` apres le recorder de base
- [x] `page.evaluate("_hybridShowStatus(...)")` : affiche le step echoue + phase
- [x] `page.evaluate("_hybridHighlight(...)")` : highlight le selecteur cible en orange
- [x] `page.evaluate("_hybridHideOverlay()")` dans le finally block
- [x] `page.evaluate("_hybridUpdateCount(n)")` quand un event est capture

**Frontend** (JavaScript - supervised_recorder.js, section ajoutee) :
- [x] Bandeau fixe en haut : SWIFTFOX | status | compteur appris | raccourcis F-keys
- [x] `_hybridHighlight(selector, color, label)` : border + label flottant + pulse 600ms
- [x] `_hybridShowStatus(msg, type)` : 4 types (info/warn/error/ok) avec couleurs
- [x] `_hybridUpdateCount(n)` : flash jaune→vert sur le compteur
- [x] `_hybridHideOverlay()` : cleanup complet (overlay + highlights + pulse + margin)
- [x] Style non-intrusif : rgba(15,15,25,0.92), z-index max, pointer-events:none sur texte
- [x] `document.body.style.marginTop` ajuste pour ne pas masquer le contenu

**Impact** : L'utilisateur comprend ce qui se passe. Reutilise 516 lignes existantes.

---

### #4 - Commandes clavier robustes + cross-platform `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `src/hybrid_checkout.py`, `src/supervised_recorder.js`
> **Sprint 1** : Backend Python (`on_console` parse `[HYBRID_CMD]:{key}`, `KeyboardListener` fallback Win32).
> **Sprint 2** : Frontend JS (`keydown` listener F2-F9 avec `preventDefault`, raccourcis affiches dans le bandeau overlay).

**Backend** (Python - hybrid_checkout.py) :
- [x] Importer `KeyboardListener` de `recording_engine` pour le fallback Win32
- [x] `on_console()` parse `[HYBRID_CMD]:{key}` avec `_HYBRID_CMD_MAP`
- [x] Mapping F2=retry, F3=pass, F5=stop, F6=drop, F8=add_mode, F9=undo + lettres R/S/D/A/U/P

**Frontend** (JavaScript - supervised_recorder.js) :
- [x] Listener `keydown` (capture phase) : envoie `[HYBRID_CMD]:{key}` en console.log
- [x] F-keys : F2=retry, F3=pass, F5=stop, F6=drop, F8=add_mode, F9=undo
- [x] `e.preventDefault()` + `e.stopPropagation()` pour eviter les conflits
- [x] Raccourcis affiches dans le bandeau overlay

**Impact** : Commandes fiables sans conflit avec la saisie utilisateur dans les champs

---

### #5 - Smart suggestions via universal_field_scanner `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `src/hybrid_checkout.py`, `src/universal_field_scanner.py` (existant)
> `universal_field_scanner.py` (754 lignes) fait deja la detection semantique des champs. L'utiliser directement au lieu de reimplementer.
> **Sprint 3** : `_suggest_candidates()` appelle `scan_page_fields()` + `scan_page_buttons()` a chaque echec, filtre par pertinence (bonus nom + mots communs), affiche les 3 meilleurs en console + overlay JS cliquable. `_show_suggestions_in_overlay()` injecte un bandeau sous l'overlay principal avec boutons colores + onclick scroll+click. `_cleanup_suggestions_overlay()` nettoie dans le finally.

**Backend** (Python - hybrid_checkout.py) :
- [x] A l'echec d'un step, appeler `scan_page_fields(page)` de `universal_field_scanner.py` (ligne 521)
- [x] Filtrer les candidats par proximite avec le step echoue (nom, type, mots communs)
- [x] Score de pertinence : confidence + bonus nom (+30) + bonus mots communs (+15/mot)
- [x] Afficher les 3 meilleurs candidats dans la console ET dans l'overlay (#3)
- [x] Si un candidat est clique dans l'overlay, scroll + click automatique

**Frontend** (JavaScript - injecte via page.evaluate) :
- [x] Bandeau `#_hybrid_suggestions` sous l'overlay : boutons colores par pertinence
- [x] Clic sur un candidat = scrollIntoView + click automatique
- [x] Cleanup dans finally via `_cleanup_suggestions_overlay()`

**Impact** : Reutilise 754 lignes existantes au lieu de reimplementer le scan

---

### #6 - Listener console robuste avec dedup `[100%]` ✓

**Priorite** : CRITIQUE | **Fichier** : `src/hybrid_checkout.py`
> **Simplifie par #0b** : `EventCapture` et `PageHealthCheck` de `recording_engine.py` fournissent dedup + heartbeat. Il reste a brancher sur le listener hybride.
> **Sprint 0** : `EventCapture` branche dans `_recorder_cb` et `on_console`. **Sprint 1** : `PageHealthCheck.start_heartbeat()` branche dans la wait loop, timeout configurable 120s avec countdown, `page_dead` Event pour arret propre.

**Backend** (Python - hybrid_checkout.py) :
- [x] Importer `EventCapture` de `recording_engine` : remplace la dedup manuelle par `capture.is_duplicate(event)`
- [x] Importer `PageHealthCheck` de `recording_engine` : `health.start_heartbeat(page, 5000, on_dead)` dans la boucle d'attente
- [x] Timeout configurable : `execution_settings.hybrid_timeout_sec` (defaut 120s via `DEFAULT_HYBRID_TIMEOUT_SEC`)
- [x] Countdown affiche toutes les 10s quand <30s restantes, auto-skip a expiration
- [x] Reset timer quand un event est capture (l'utilisateur est actif)
- [x] Gerer la desinscription des listeners (try/finally + `health.stop_heartbeat()`)
- [x] Dedup M6/M7 : si callback direct + console arrivent, `EventCapture` filtre automatiquement
- [x] `page_dead` threading.Event : heartbeat callback set l'event → boucle sort proprement

**Impact** : Plus de doublons, plus de hang sur page fermee

---

### #7 - Detection et fermeture obstacles (overlay + popup + dialog) `[100%]` ✓

**Priorite** : CRITIQUE | **Fichiers** : `src/hybrid_checkout.py`, `checkout/field_safety.py` (existant)
> Fusionne les anciennes taches #12 (diagnostic echec) et #37 (popup/modal). Utilise `try_close_overlay()` existant.
> **Sprint 3** : `_diagnose_failure()` analyse la cause d'echec (absent/invisible/overlay/iframe/timing) avant l'apprentissage. Appelle `try_close_overlay()` si overlay detecte (auto-resolution). `DialogHandler.auto_accept_all(page)` installe au debut du callback. Diagnostic stocke dans `session.diagnostics` et affiche dans la console + overlay.

**Backend** (Python - hybrid_checkout.py) :
- [x] `_diagnose_failure(page, step_name, s_data, logger)` → dict {cause, detail, auto_resolved}
- [x] Causes detectees : no_selector, absent, invisible, overlay, in_iframe, timing
- [x] Si overlay detecte : appeler `try_close_overlay(page, logger)` + `is_element_clickable(page, el)`
- [x] Si element dans iframe : identifier l'iframe et logger l'URL
- [x] `DialogHandler.auto_accept_all(page)` installe au debut de `learn_mode_callback()`
- [x] Diagnostic affiche dans la console (DIAG) et dans l'overlay status (cause)
- [x] Diagnostic stocke dans `session.diagnostics[]` avec timestamp

**Impact** : Resolution automatique de ~30% des echecs sans intervention humaine

---

## P1 - Impact fort (14 taches) `[100%]`

---

### #8 - Integration dashboard via addon-recorder `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `addons/addon-recorder/__init__.py` (etendre), `addons/addon-dashboard/static/js/sections/recorder.js`
> `addon-recorder/` (453 lignes) a deja `start_recording()` en subprocess et les routes REST. Etendre avec des routes `/api/recorder/hybrid/*`.
> **Architecture** : subprocess (comme le recorder actuel), communication via fichier JSON session (#0) + WebSocket (#20).

**Backend** (Python - addon-recorder/__init__.py) :
- [x] Route `/api/recorder/hybrid/start` : lance `hybrid_checkout.py` en subprocess (reutiliser `start_recording()` ligne 176)
- [x] Route `/api/recorder/hybrid/status` : lit `data/hybrid_sessions/{id}.json` (schema de #0)
- [x] Route `/api/recorder/hybrid/stop` : envoie signal d'arret (meme pattern que recorder stop)
- [x] Route `/api/recorder/hybrid/session` : retourne la session d'apprentissage en cours
- [x] Arguments CLI : `--url`, `--profile`, `--device-key`, `--session-id`

**Frontend** (JavaScript - recorder.js, etendre) :
- [x] Bouton "Checkout Assiste" dans la section Recorder du dashboard
- [x] Selecteur URL + profil (identique au recorder existant)
- [x] Panel de monitoring : phase courante, etape, actions apprises, timer
- [x] Log live des evenements d'apprentissage (polling status ou WebSocket #20)

**Impact** : Accessible depuis le dashboard sans toucher a la CLI

---

### #9 - Injection recorder dans les iframes `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `src/hybrid_checkout.py`
> **Simplifie par #0b** : `FrameInjector` de `recording_engine.py` encapsule toute la logique (extraction de `site_recorder._on_frame_attached()` ligne 1971).

**Backend** :
- [x] Importer `FrameInjector` de `recording_engine`
- [x] Appeler `frame_injector.inject_all(page, recorder_script)` apres injection dans la page principale
- [x] Appeler `frame_injector.setup_auto_inject(page, recorder_script)` pour les frames futures
- [x] Configurer la blocklist (frames de tracking, analytics) si necessaire

**Impact** : Capture d'actions dans les iframes de paiement (Stripe, Adyen, etc.)

---

### #10 - Replay des actions apprises `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Fonction `replay_learned_session(page, session: HybridSession)` : rejoue chaque action apprise
- [x] Pour chaque action : trouver l'element, verifier visibilite, simuler clic/input
- [x] Retourner un rapport : `{step: {found: bool, clickable: bool, result: ok|fail}}`
- [x] Option `--replay {session_id}` dans le CLI pour rejouer une session
- [x] Comparer selecteur primaire vs alternatives pour scorer la config

**Impact** : Validation automatique des apprentissages

---

### #11 - Apprentissage cross-session `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Fichier `data/hybrid_learning_{domain}.json` : historique d'apprentissage par site
- [x] Tracker les selectors qui echouent souvent (compteur d'echecs)
- [x] Tracker les selectors appris qui reussissent (compteur de succes)
- [x] Proposer de promouvoir un `selector_alt` en `selector` apres N succes
- [x] Proposer de supprimer un step apres N echecs consecutifs sans apprentissage

**Impact** : Le systeme s'ameliore avec le temps

---

### #12 - Mode step-by-step (pas-a-pas) `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`
> Depend de #3 (overlay) pour afficher chaque action.

**Backend** :
- [x] Option `--step-by-step` : pause apres chaque action reussie (pas seulement echec)
- [x] Afficher l'action effectuee + resultat dans l'overlay (#3)
- [x] Touches : `Enter/F2` = continuer, `E` = editer le selecteur, `F3` = skip
- [x] En mode step-by-step, l'utilisateur valide chaque action → confiance 100%
- [x] Speed profile automatique `lent` en step-by-step

**Impact** : Construction de config ultra-fiable pour les sites critiques

---

### #13 - Revue interactive amelioree `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Au debut de la revue : "Tout accepter ? [A/item par item]"
- [x] Grouper par phase dans la revue (pas une liste plate)
- [x] Afficher : selecteur, alternatives, type d'interaction, phase, score confiance (via `calculate_confidence_score()`)
- [x] Option `[E]` pour editer le nom du step ou le selecteur
- [x] Option `[T]` pour tester le selecteur live (verifier s'il fonctionne encore)
- [x] Option `[V]` pour voir le contexte (DOM autour de l'element)

**Impact** : Revue plus rapide et plus informee

---

### #14 - Diff de config avant merge `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Avant `merge_learned_into_config()`, calculer et afficher le diff (ajouts/modifications/suppressions)
- [x] Colorer : vert=ajout, jaune=modification, rouge=suppression
- [x] Sauvegarder un backup `{config_name}.bak.json` avant merge
- [x] Option `--rollback` pour restaurer le backup

**Impact** : Transparence totale sur les modifications

---

### #15 - Gestion multi-URL en hybride `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`
> Depend de #0 (HybridSession) pour accumuler l'etat sur plusieurs URLs.
> `--urls` argument CLI pour batch multi-URL. Boucle multi-URL avec compteur URL N/total, accumulation learned_items sur session partagee, revue unifiee en fin de batch. Mode interactif : confirmation avant les URLs suivantes. Mode `--urls` : execution automatique de toutes les URLs.

**Backend** :
- [x] Apres la premiere URL, proposer de continuer avec les URLs suivantes du meme domaine
- [x] Accumuler `session.learned_items` et `session.steps_to_remove` sur toutes les URLs
- [x] Revue unifiee a la fin du batch
- [x] Si un step a ete appris sur URL1, le tester automatiquement sur URL2

**Impact** : Construction de config robuste en une seule session

---

### #16 - Timeout intelligent avec countdown `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Timeout par defaut : 120s, affiche un countdown dans la console et l'overlay (#3)
- [x] Si l'utilisateur clique (event capte), reset le timer a 120s
- [x] A 30s restantes : beep (`winsound.Beep(800,200)` / `\a`) + overlay rouge
- [x] A expiration : auto-skip avec log
- [x] Configurable via `execution_settings.hybrid_timeout_sec`

**Impact** : Pas de session bloquee indefiniment

---

### #17 - Integration healing + screenshots existants `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `src/hybrid_checkout.py`, `src/injection_engine.py`, `checkout/session_utils.py`
> Fusionne les anciennes taches #18 (screenshots), #19 (auto-healing) et #35 (healing cumule). Utilise `ScreenshotManager` et `_selector_healing_log` existants.
> **Sprint 3** : `ScreenshotManager` instancie au debut du callback, `on_error()` capture un screenshot sur echec, chemin attache au learned_item. Healing log lu depuis `injection_engine._selector_healing_log` apres le run, stocke dans `session.healing_log`, candidats promotion affiches si healing >= 3x.

**Backend** :
- [x] Instancier `ScreenshotManager` de `checkout/session_utils.py` au debut de `learn_mode_callback()`
- [x] Appeler `screenshot_manager.on_error(page, phase, step)` au debut du callback
- [x] Attacher `screenshot_path` au learned_item (add mode + retry mode)
- [x] Lire `_selector_healing_log` de `injection_engine.py` apres `execute_profile()`
- [x] Stocker dans `session.healing_log` et sauvegarder
- [x] Si un selector est healed >= 3x : afficher comme candidat promotion en primaire
- [x] Rapport healing en fin de session : champ, selecteur primaire → alternatif, compteur

**Impact** : Debug visuel des echecs, apprentissage cumule du healing

---

### #18 - Apprentissage des checkboxes `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Detecter les clics sur `input[type=checkbox]` et `input[type=radio]`
- [x] Pour les checkbox : generer un entry dans `checkboxes` du config (pas dans `selectors`)
- [x] Capturer `checked` state apres le clic
- [x] Generer `verification_method: "visual"` ou `"attribute"` selon le type
- [x] `merge_learned_into_config()` : section separee pour les checkboxes

**Impact** : Les CGV et consentements sont correctement appris

---

### #19 - Apprentissage des dropdowns `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Capturer les `change` events sur `<select>` avec `selectedIndex` et `selectedValue`
- [x] Pour les custom dropdowns (Select2, React Select) : utiliser `detectCustomDropdownSelection()` du recorder_script
- [x] Generer `interaction: "dropdown"` dans le config
- [x] Capturer le texte de l'option selectionnee pour les logic_rules
- [x] Supporter les dropdowns multi-etapes (pays → region)

**Impact** : Les selections dans les formulaires sont correctement apprises

---

### #20 - WebSocket live feed vers dashboard `[100%]` ✓

**Priorite** : HAUTE | **Fichiers** : `addons/addon-dashboard/websocket_handler.py` (existant), `src/hybrid_checkout.py`
> `broadcast_to_channel()` (ligne 57) et `broadcast_checkout_update()` (ligne 84) existent deja. Ajouter un channel `hybrid`.

**Backend** :
- [x] Dans `learn_mode_callback()` : appeler `broadcast_to_channel("hybrid", "step_failed", {...})`
- [x] Emettre `hybrid_action_learned` quand une action est capturee
- [x] Emettre `hybrid_session_complete` avec resume en fin de session
- [x] Emettre `hybrid_progress` a chaque changement de phase/etape
- [x] Rate limiting : max 5 messages/seconde pour eviter la surcharge

**Frontend** (recorder.js) :
- [x] Panel live dans la section recorder : flux d'evenements en temps reel
- [x] Compteur d'actions apprises en temps reel
- [x] Boutons de controle (Stop, Skip) accessibles depuis le dashboard

**Impact** : Monitoring a distance du processus d'apprentissage

---

### #21 - Verification granulaire post-injection `[100%]` ✓

**Priorite** : HAUTE | **Fichier** : `src/hybrid_checkout.py`

**Backend** :
- [x] Parser `verification_failed:field1,field2,field3` en liste individuelle
- [x] Pour chaque champ echoue : proposer les candidats (via `scan_page_fields()` comme #5) separement
- [x] Option de corriger un seul champ sans relancer toute la verification
- [x] Distinguer "champ pas rempli" vs "champ rempli avec mauvaise valeur"

**Impact** : Corrections chirurgicales au lieu de tout reprendre

---

## P2 - Intelligence (11 taches) `[100%]`

---

### #22 - Scoring + inference type de champ `[100%]` ✓

**Priorite** : MOYENNE | **Fichiers** : `src/hybrid_checkout.py`, `src/field_patterns.py` (existant)
> Fusionne les anciennes taches #25 (confidence scoring) et #26 (inference type).
> **Sprint 2** : `_score_selector()` score 0-100 selon le type de selecteur + malus chiffres dynamiques + bonus alternatives. `_infer_field_type()` utilise `AUTOCOMPLETE_MAP` + `FIELD_MAPPING_PATTERNS` regex. Les deux sont integres dans `_build_learned_item()` et affiches dans la revue et le log.

**Backend** :
- [x] `_score_selector(selector, event)` : data-testid=100, #id=80, [name]=75, [autocomplete]=70, nth=30, unknown=10
- [x] Malus -20 pour chiffres dynamiques (>=4 digits), bonus +5 pour alternatives
- [x] `_infer_field_type(event)` : AUTOCOMPLETE_MAP (priorite) → FIELD_MAPPING_PATTERNS regex (name, id, placeholder)
- [x] Afficher le score colore dans la revue : `[95%]` vert / `[60%]` jaune / `[30%]` rouge
- [x] Nom suggere via inference lors de l'ajout (`[A]`) : "Nom de la nouvelle etape [email] : "
- [x] Alerte si score <50% : "Selecteur fragile - risque d'echec sur prochain run"
- [x] `merge_learned_into_config()` genere `verify_as` et `interaction` depuis les items enrichis

---

### #23 - Detection automatique de la phase courante `[100%]` ✓

**Priorite** : MOYENNE | **Fichiers** : `src/hybrid_checkout.py`, `checkout/advanced.py` (existant)
> Utilise `CheckoutStateMachine.detect_current_state(page)` qui existe deja (lignes 24-98).
> `_detect_current_phase()` (ligne 918) importe `CheckoutStateMachine`, appelle `detect_current_state(page)` et mappe via `_STATE_TO_PHASE`. Integre dans le callback (ligne 1718) et stocke dans diagnostics + learned_items.

**Backend** :
- [x] Appeler `detect_current_state(page)` de `checkout/advanced.py` pendant l'apprentissage
- [x] Mapper l'etat detecte (`CART`, `SHIPPING_INFO`, `PAYMENT`...) vers le nom de phase de la config
- [x] Afficher la phase courante dans l'overlay (#3)
- [x] Si nouvelle phase detectee : log + proposer de marquer la frontiere

---

### #24 - Fusion hybride + supervise : mode "Assisted" `[100%]` ✓

**Priorite** : MOYENNE | **Fichiers** : `src/hybrid_checkout.py`, `src/supervised_mode.py`
> **Deplace de P0 a P2** : les deux modes doivent fonctionner individuellement (P0-P1) avant fusion.
> `_make_assisted_callbacks()` (ligne 2255) cree un `on_step_success` callback qui importe `SupervisedSession`, injecte le script supervise, et appelle `collect_human_corrections()` apres chaque action reussie. Detecte corrections, nouveaux champs et clics humains. CLI `--mode assisted` (ligne 2365).

**Backend** :
- [x] Dans `learn_mode_callback` : apres echec injection, activer `SupervisedSession.collect_human_corrections()`
- [x] Quand le bot remplit un champ, si l'utilisateur le corrige → capturer automatiquement la correction
- [x] Ajouter un parametre `--mode assisted` pour activer le mode unifie
- [x] Le mode assisted = bot remplit + correction humaine auto-detectee + apprentissage sur echec
- [x] Utiliser `_resolve_field_value()` depuis le module partage (extrait en #0)
- [x] Conserver `supervised_mode.py` en standalone pour usage via `universal_checkout.py`

**Impact** : Un seul mode coherent, sans casser les usages existants

---

### #25 - A/B test selector : primaire vs appris `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> `_ab_test_selectors()` (ligne 941) compare le selecteur primaire vs l'appris (depuis cross-session history). Teste visibilite des deux, promotionne l'appris si seul fonctionnel, restaure le primaire si OK a nouveau. Resultats sauvegardes dans `hybrid_learning_{domain}.json`.

**Backend** :
- [x] Au prochain run : tester d'abord le selecteur primaire, puis l'appris
- [x] Si primaire fonctionne a nouveau : le garder et logguer "selecteur original restaure"
- [x] Si seul l'appris fonctionne : promouvoir l'appris en primaire
- [x] Tracker les resultats dans `data/hybrid_learning_{domain}.json`

---

### #26 - Apprentissage timing + metriques `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> Fusionne les anciennes taches #29 (waits/timing) et #47 (metriques temps).
> `_track_timing_recommendations()` (ligne 1007) mesure `reaction_time_sec` depuis `_callback_start_time`. Suggestions `wait_before` si >3s, `wait_after` si delai post-action >2s. Appele dans les rapports P2 (ligne 2653).

**Backend** :
- [x] Timer entre l'affichage de l'alerte et l'action utilisateur
- [x] Si temps reaction >3s : suggerer d'augmenter `wait_before` pour ce step
- [x] Mesurer le temps entre l'action et la disponibilite du step suivant
- [x] Si >2s : suggerer `wait_after` pour ce step
- [x] Stocker les timings dans `session.learned_items[i]` pour le merge
- [x] Si temps moyen >30s : suggerer de passer en mode observation
- [x] Si temps moyen <3s : suggerer de desactiver le mode hybride (config suffisante)

---

### #27 - Pattern learning : enchainements recurrents `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> `_detect_patterns()` (ligne 1046) analyse les sequences d'evenements par phase. Detecte 2+ actions consecutives comme patterns (selector chains). Reporte les enchainements. Appele dans les rapports P2 (ligne 2656).

**Backend** :
- [x] Analyser les sequences d'evenements captures
- [x] Detecter les patterns : meme enchainement de selectors sur differentes pages
- [x] Proposer d'ajouter les patterns comme "macro" dans le config
- [x] Enrichir `injection_phases` avec l'ordre appris

---

### #28 - Detection de navigation post-action `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> `_detect_navigation_after_action()` (ligne 1093) surveille `page.url` pendant 3s apres un clic. Detecte les navigations classiques et SPA (comparaison DOM). Set `wait_after_navigation` flag, reinjecte le recorder JS. Integre dans le callback (ligne 1930).

**Backend** :
- [x] Apres capture d'un clic, surveiller `page.url` pendant 3s
- [x] Si navigation detectee : ajouter `wait_after_navigation: true` au step appris
- [x] Si SPA (pas de navigation URL mais DOM change) : ajouter `wait_for_selector` du prochain element
- [x] Reinjecter le recorder JS apres navigation (perdu lors du changement de page)

---

### #29 - Nommage auto via field_patterns `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> Utilise `field_patterns.FIELD_MAPPING_PATTERNS` et `AUTOCOMPLETE_MAP` existants.
> `_auto_name_step()` (ligne 1136) analyse autocomplete, name/id, tag+texte. Priorite : autocomplete > name/id > tag+text. Applique lors de l'ajout [A] (ligne 1980).

**Backend** :
- [x] Quand [A] ajoute un step : analyser les attributs (name, id, placeholder, autocomplete, label)
- [x] Proposer un nom : "Nom suggere : `email` — Confirmer ou saisir un autre nom :"
- [x] Fallback : nom base sur le tag + texte (ex: `btn_continuer`, `input_code_postal`)
- [x] Utiliser `supervised_mode._guess_field_name()` (ligne 294) comme reference

---

### #30 - Suggestion de phases manquantes `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> `_suggest_missing_phases()` (ligne 1178) analyse le taux d'echec par phase (>50% = alerte obsolete), detecte les learned items orphelins (sans phase correspondante), suggere de creer des nouvelles phases. Appele dans les rapports P2 (ligne 2659).

**Backend** :
- [x] Compter les echecs par phase
- [x] Si >50% des steps d'une phase echouent : alerter "Phase {name} semble obsolete"
- [x] Si des steps appris n'appartiennent a aucune phase : proposer de creer une nouvelle phase
- [x] Utiliser `detect_phases()` de `auto_to_site_config.py` (ligne 880) pour deviner le nom

---

### #31 - Snapshot DOM + export rapport `[100%]` ✓

**Priorite** : MOYENNE | **Fichier** : `src/hybrid_checkout.py`
> Fusionne les anciennes taches #36 (snapshot DOM) et #38 (export rapport).
> `_snapshot_dom()` (ligne 1238) capture `page.content()`, sauvegarde en HTML dans `HYBRID_DOM_DIR`, rotation 10 derniers. `_export_session_report()` (ligne 1273) genere un rapport JSON + resume texte console. Appele dans le callback (ligne 1731).

**Backend** :
- [x] `page.content()` au debut de `learn_mode_callback()` → `data/hybrid_dom/{domain}_{step}_{date}.html`
- [x] Limiter a 500KB (tronquer si plus gros), rotation 10 derniers par domaine
- [x] Rapport JSON de session : `data/hybrid_reports/{domain}_{date}.json`
- [x] Contenu : URL, profil, phases executees, steps OK/echoue/appris/supprimes, timings, screenshots, DOM
- [x] Version texte formatee dans la console en fin de session
- [x] Accessible depuis le dashboard via route `/api/recorder/hybrid/reports`

---

### #32 - Pre-scan selectors avant execution `[100%]` ✓

**Priorite** : MOYENNE | **Fichiers** : `src/hybrid_checkout.py`, `checkout/validation.py` (existant)
> `pre_checkout_validation()` existe et est deja complete. Juste l'appeler + agir sur le resultat.
> `_pre_scan_selectors()` (ligne 1333) appelle `pre_checkout_validation()`, scanne tous les selectors de la config, retourne stats {total, found, missing, rate, recommendation}. Affiche les manquants dans la console. Appele dans le callback (ligne 1736).

**Backend** :
- [x] Appeler `pre_checkout_validation(page, config)` de `checkout/validation.py` avant le checkout
- [x] Afficher les selectors manquants dans la console
- [x] Proposer de passer en mode step-by-step si >30% de selectors absents
- [x] Si 100% absents : proposer d'enregistrer depuis zero (lancer `site_recorder.py`)

---

## P3 - Polish (10 taches) `[100%]`

---

### #33 - Coloration console enrichie `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/hybrid_checkout.py`
> `_print_section()` (separateurs visuels), `_print_phase_summary()` (resume compact), `_log_learned_item()` (score colore). Utilisation coherente de `Colors` dans tout `main()`.

**Backend** :
- [x] Utiliser `Colors` de core.py de facon coherente
- [x] Code couleur : VERT=OK, JAUNE=attente, ROUGE=echec, CYAN=info, MAGENTA=apprentissage
- [x] Encadrer les sections avec des separateurs visuels
- [x] Afficher un resume compact apres chaque phase

---

### #34 - Mode silencieux (zero interruption) `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/hybrid_checkout.py`
> `--silent` / `--no-interrupt` dans argparse. `session._silent_mode` flag verifie dans `learn_mode_callback()` pour auto-skip. Rapport detaille en fin de session avec diagnostic par echec.

**Backend** :
- [x] Option `--silent` ou `--no-interrupt`
- [x] Tous les echecs sont auto-skip (comme P)
- [x] Log detaille de chaque echec pour revue posterieure
- [x] Rapport en fin de session avec tous les echecs

---

### #35 - Theming overlay + compteur actions `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/supervised_recorder.js`
> `_detectTheme()` via prefers-color-scheme + luminance body background. `_getOverlayStyles()` retourne dark/light palettes. `_toggleMinimize()` bascule bandeau/badge. `_hybridUpdateCount()` avec flash jaune→vert + badge flottant +1.

**Frontend** :
- [x] Detecter le theme du site (clair/sombre) via `prefers-color-scheme` et background color
- [x] Adapter les couleurs de l'overlay en consequence
- [x] Option minimisee : juste un petit badge au lieu du bandeau complet
- [x] Badge : "3 actions apprises" dans le coin de l'overlay
- [x] Animation +1 quand une nouvelle action est capturee

---

### #36 - Raccourcis clavier configurables `[100%]` ✓

**Priorite** : FAIBLE | **Fichiers** : `src/hybrid_checkout.py`, `src/supervised_recorder.js`
> `_load_hybrid_keybindings()` lit `hybrid_keybindings` depuis `data/settings.json`. Python envoie via `page.evaluate("_hybridSetKeybindings(...)")`. JS `_hybridSetKeybindings()` met a jour le keydown map + l'affichage overlay.

**Backend** :
- [x] Config dans `data/settings.json` : `hybrid_keybindings: {retry: "F2", skip: "F3", ...}`
- [x] Charger les keybindings au demarrage
- [x] Afficher les raccourcis configures dans l'overlay

---

### #37 - Nettoyage auto des sessions anciennes `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/hybrid_checkout.py`
> `_cleanup_old_sessions()` appelee au demarrage de `main()`. Retention configurable via `hybrid_session_retention_days` dans settings.json. 5 tests dedies.

**Backend** :
- [x] Au demarrage de `main()` : supprimer les sessions `status: abandoned` > 7 jours
- [x] Garder les sessions `status: merged` avec leur rapport
- [x] Supprimer les sessions `status: in_progress` > 24h (probablement crashees)
- [x] Configurable : `hybrid_session_retention_days: 7`

---

### #38 - Support tactile dans l'overlay `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/supervised_recorder.js`
> Detection mobile via `ontouchstart` + `maxTouchPoints`. Overlay positionne en bas sur mobile (top:0 → bottom:0). Padding augmente (10px), font-size 14px. Listeners `touchstart` sur brand + global.

**Frontend** :
- [x] Boutons assez grands (min 44px touch target)
- [x] Listener `touchstart` en plus de `click`
- [x] Position adaptee : bas de l'ecran sur mobile, haut sur desktop

---

### #39 - Tooltips d'aide contextuels `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/supervised_recorder.js`
> `_tooltipTexts` dict avec description par action. `_getKeysDisplay(true)` genere des spans HTML avec `title` tooltip. Message d'aide au premier lancement avec fade-out 5s.

**Frontend** :
- [x] Tooltip sur chaque bouton : "Reprendre : applique l'action capturee et continue le checkout"
- [x] Message d'aide au premier lancement : "Cliquez sur l'element attendu puis appuyez sur F2"

---

### #40 - Tests de non-regression `[100%]` ✓

**Priorite** : FAIBLE | **Fichiers** : `tests/test_hybrid_checkout.py`
> 46 tests couvrant HybridSession, scoring, inference, merge, remove, cleanup, keybindings, console helpers, silent mode, regression, cross-session. 153 tests recording_engine. Suite complete : 658 tests passed.

**Backend** :
- [x] Test unitaire `HybridSession` : creation, save, load, to_dict
- [x] Test unitaire `merge_learned_into_config()` : ajout, modification, suppression
- [x] Test unitaire `remove_steps_from_config()` : suppression correcte des steps
- [x] Test integration : `learn_mode_callback()` avec mock page + events → items appris
- [x] Test regression : verifier que `execute_profile()` fonctionne sans `on_step_failed_callback`

---

### #41 - Documentation inline du mode assisted `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/hybrid_checkout.py`
> `argparse` avec description, epilog et `RawDescriptionHelpFormatter`. Chaque option documentee avec help text. Exemples d'utilisation dans l'epilog.

**Backend** :
- [x] `--help` : description complete du mode assisted
- [x] Expliquer chaque option : `--step-by-step`, `--replay`, `--silent`, `--observe`
- [x] Exemples d'utilisation courants

---

### #42 - Observation mode (wrapper site_recorder) `[100%]` ✓

**Priorite** : FAIBLE | **Fichier** : `src/hybrid_checkout.py`
> `--observe` delegue a `site_recorder.main()` via manipulation de `sys.argv`. Passe `--url`, `--profile`, `--device-key`. Le site_recorder genere le site_config en fin de session.

**Backend** :
- [x] Option `--observe` : lance le navigateur avec le recorder injecte, sans injection automatique
- [x] En fin d'observation : appeler `generate_site_config_from_session()` de `site_recorder.py` (ligne 176)
- [x] Proposer de generer un site_config depuis la session

---

## Fichiers principaux impactes

| Fichier | Modifications |
|---------|--------------|
| `src/recording_engine.py` | **Nouveau** — module partage extrait de site_recorder (#0b) |
| `src/hybrid_checkout.py` | Coeur du plan — refactoring classe + quasi toutes les taches |
| `src/site_recorder.py` | Refactoring : remplacer code inline par imports recording_engine (#0b) |
| `src/supervised_recorder.js` | Etendre avec overlay UI (#3, #4, #5, #35, #38, #39) |
| `src/supervised_mode.py` | Extraction `_resolve_field_value()` (#0), fusion tardive (#24) |
| `addons/addon-recorder/__init__.py` | Routes API hybride (#8) |
| `addons/addon-dashboard/static/js/sections/recorder.js` | UI dashboard (#8, #20) |
| `tests/test_hybrid_checkout.py` | Tests (#40) — nouveau fichier |
| `tests/test_recording_engine.py` | Tests unitaires composants partages (#0b) — nouveau fichier |

**Fichiers utilises (lecture seule / import) :**

| Fichier | Usage |
|---------|-------|
| `checkout/session_utils.py` | `ScreenshotManager` (#17) |
| `checkout/validation.py` | `pre_checkout_validation()` (#32) |
| `checkout/field_safety.py` | `try_close_overlay()` (#7) |
| `checkout/advanced.py` | `CheckoutStateMachine` (#23) |
| `checkout/robustness.py` | `check_page_alive()` → absorbe dans `recording_engine.PageHealthCheck` (#0b) |
| `src/injection_engine.py` | `_selector_healing_log` (#17) |
| `src/field_patterns.py` | `FIELD_MAPPING_PATTERNS`, `AUTOCOMPLETE_MAP` (#2, #5, #22, #29) |
| `src/auto_to_site_config.py` | `calculate_confidence_score()`, `detect_phases()` (#22, #30) |
| `src/universal_field_scanner.py` | `scan_page_fields()`, `classify_field()` (#5) |
| `src/site_recorder.py` | Source d'extraction pour `recording_engine.py` (#0b), `generate_site_config_from_session()` (#42) |
| `addons/addon-dashboard/websocket_handler.py` | `broadcast_to_channel()` (#20) |

---

## Ordre d'implementation recommande

1. **Sprint 0** : #0 (refactoring HybridSession) + #0b (extraction recording_engine.py) — prerequis critiques, parallelisables
2. **Sprint 1** ✓ : #1 (autosave, deja fait dans Sprint 0) + #6 (heartbeat + timeout 120s) + #4 (handler [HYBRID_CMD] backend, JS reste pour Sprint 2) — fondations fiables
3. **Sprint 2** ✓ : #3 (overlay bandeau + highlight pulse) + #2 (capture input/change/supervised + masquage sensible) + #22 (scoring 0-100 + inference type) + #4 frontend (keydown F-keys) — visibilite et capture complete
4. **Sprint 3** ✓ : #7 (diagnostic obstacles + try_close_overlay + DialogHandler) + #5 (suggestions scan_page_fields/buttons + overlay cliquable) + #17 (ScreenshotManager + healing_log + promotion candidats) — intelligence
5. **Sprint 4** ✓ : #8 (dashboard) + #20 (websocket) + #9 (iframes, simplifie par #0b) — integration UI
6. **Sprint 5** ✓ : #10 (replay) + #11 (cross-session) + #12 (step-by-step) — modes avances
7. **Sprint 6** ✓ : #13 (revue) + #14 (diff) + #15 (multi-URL + --urls) + #16 (timeout) + #18 (checkboxes) + #19 (dropdowns) + #21 (verif granulaire) — unification
8. **Sprint 7** ✓ : P2 (#23-#32) — intelligence complete (#23 phase detection, #24 assisted mode, #25 A/B test, #26 timing, #27 patterns, #28 navigation, #29 auto-naming, #30 phases manquantes, #31 DOM snapshot + rapport, #32 pre-scan)
9. **Sprint 8** ✓ : P3 (#33-#42) — polish complet

**Dependances critiques :**
- #0 → #1, #8, #15 (HybridSession prerequis)
- #0b → #4, #6, #7, #9 (recording_engine simplifie ces taches)
- #0 et #0b sont parallelisables (pas de dependance entre eux)
- #3 → #4, #5, #12, #16 (overlay prerequis pour affichage)
- P0+P1 → #24 (fusion seulement apres que les deux modes marchent)

---

## Verification

- [x] `recording_engine.py` : chaque composant testable independamment avec mock Page (153 tests)
- [x] `site_recorder.py` : apres refactoring, fonctionne identiquement avec imports recording_engine
- [x] `HybridSession` : creer, sauvegarder, charger, serialiser/deserialiser correctement
- [x] Tests unitaires : `pytest tests/test_recording_engine.py` → 153/153 passed
- [x] Suite complete : `pytest tests/` → 658/658 passed, 0 regression
- [x] Audit code P0 : 9/9 taches verifiees production-ready (commit 6f116e3)
- [x] Audit code P1 : 14/14 taches verifiees (y compris #15 multi-URL apres completion)
- [x] Audit code P2 : 11/11 taches verifiees (fonctions presentes et integrees dans le callback)
- [x] Audit code P3 : 10/10 taches verifiees
- [ ] [QA manuelle] Lancer un checkout hybride CLI → verifier autosave + overlay + capture input
- [ ] [QA manuelle] Provoquer un crash navigateur → verifier reprise de session via `status: in_progress`
- [ ] [QA manuelle] Tester les suggestions (via universal_field_scanner) quand un step echoue
- [ ] [QA manuelle] Lancer depuis le dashboard → verifier monitoring WebSocket
- [ ] [QA manuelle] Lancer en mode step-by-step → verifier chaque pause avec overlay
- [ ] [QA manuelle] Verifier le diff de config avant merge
- [ ] [QA manuelle] Tester le replay des actions apprises
- [ ] [QA manuelle] Tester --urls batch multi-URL
- [ ] [QA manuelle] Tester --mode assisted avec corrections humaines
- [ ] [QA manuelle] Verifier que le checkout normal (sans `on_step_failed_callback`) n'est pas casse

---

## Changelog plan

| Date | Changement |
|------|-----------|
| 2026-02-17 | v1 : 52 taches initiales |
| 2026-02-17 | v2 : audit codebase → 43 taches. Ajout #0 (refactoring classe). Fusions : #12+#37→#7, #18+#19+#35→#17, #25+#26→#22, #29+#47→#26, #36+#38→#31. Suppressions : #20 (existe), #34 (=site_recorder), #46/#49/#50 (trop niche), #51 (merge dans #8). Deplacement #4 fusion→P2. Integration modules existants documentes. |
| 2026-02-17 | v3 : ajout #0b (extraction `recording_engine.py` — module partage ~300 lignes, 7 composants). Simplification de #4 (KeyboardListener), #6 (EventCapture + PageHealthCheck), #7 (DialogHandler), #9 (FrameInjector) en imports. Sprint 0 elargi (#0 + #0b parallelisables). Total : 44 taches. |
| 2026-02-17 | **Sprint 0 implemente** : #0 (HybridSession classe) + #0b (recording_engine.py) + extraction field_utils.py + refactoring site_recorder.py. 47 tests unitaires. 506 tests globaux passent sans regression. |
| 2026-02-17 | **Sprint 1 implemente** : #1 (deja fait dans Sprint 0) + #6 (PageHealthCheck heartbeat 5s + timeout configurable 120s + countdown + page_dead Event) + #4 backend (handler `[HYBRID_CMD]` dans on_console, mapping F2-F9 + lettres R/S/D/A/U/P). 60 tests recording_engine, 519 tests globaux, 0 regression. |
| 2026-02-18 | **Sprint 2 implemente** : #3 (overlay bandeau SWIFTFOX + highlight pulse + label flottant dans supervised_recorder.js, 516→670 lignes), #2 (capture [SUPERVISED_EVENT] human_click/correction/paste + `_build_learned_item()` avec value/type/interaction + masquage SENSITIVE_FIELD_TYPES + merge genere verify_as/interaction), #22 (`_score_selector()` 0-100 + `_infer_field_type()` AUTOCOMPLETE_MAP+regex + score colore dans revue + alerte fragile), #4 frontend (keydown F2-F9 avec preventDefault dans supervised_recorder.js). 85 tests recording_engine, 544 tests globaux, 0 regression. |
| 2026-02-18 | **Sprint 3 implemente** : #7 (`_diagnose_failure()` analyse cause echec — absent/invisible/overlay/iframe/timing + `try_close_overlay()` auto-resolution + `is_element_clickable()` + `DialogHandler.auto_accept_all()` + diagnostics stockes en session), #5 (`_suggest_candidates()` via `scan_page_fields()`+`scan_page_buttons()` + score pertinence nom+mots communs + top 3 console+overlay cliquable + `_show_suggestions_in_overlay()` bandeau JS + `_cleanup_suggestions_overlay()`), #17 (`ScreenshotManager` instancie dans callback + `on_error()` capture + `screenshot_path` attache au learned_item + healing_log lu depuis `injection_engine._selector_healing_log` + rapport healing fin de session + promotion candidats >=3x). 111 tests recording_engine, 570 tests globaux, 0 regression. P0 a 100%. |
| 2026-02-18 | **Sprint 4 implemente** : #9 (`FrameInjector.inject_all()` + `setup_auto_inject()` integres dans `learn_mode_callback()` apres injection recorder — capture dans iframes PSP), #8 (backend addon-recorder : `start_hybrid()` subprocess + `get_hybrid_status()` lecture session + `get_hybrid_session()` details + 4 routes Flask `/api/recorder/hybrid/*` start/status/session/stop), #20 (`_broadcast_hybrid()` avec rate limiting 5 msg/sec + 3 points emission : `step_failed` apres diagnostic, `action_learned` apres capture, `session_complete` en fin de session — channel WebSocket "hybrid"). 123 tests recording_engine, 582 tests globaux, 0 regression. P1 a 29%. |
| 2026-02-18 | **P0 commite en production** : audit complet des 9 taches P0 — code verifie, 153 tests dedies + 612 tests globaux, 0 regression. Commit `6f116e3` (7 fichiers, 6998 insertions, 976 suppressions). |
| 2026-02-18 | **P3 complet** : 10/10 taches Polish implementees. #33 (`_print_section`, `_print_phase_summary`, Colors coherent), #34 (`--silent` auto-skip + rapport), #35 (`_detectTheme()` light/dark + `_toggleMinimize()` badge + `_hybridUpdateCount()` animation +1), #36 (`_load_hybrid_keybindings()` settings.json + `_hybridSetKeybindings()` JS), #37 (`_cleanup_old_sessions()` retention configurable), #38 (touch targets 44px + bottom overlay mobile + touchstart listeners), #39 (`_tooltipTexts` avec title attrs HTML + aide premier lancement fade-out), #40 (46 tests `test_hybrid_checkout.py` + 153 tests recording_engine), #41 (argparse epilog + help chaque option), #42 (`--observe` delegue a site_recorder). 658 tests globaux, 0 regression. |
| 2026-02-18 | **P1 audit** : 13/14 taches verifiees dans le code. #10 replay, #11 cross-session, #12 step-by-step, #13 revue interactive, #14 diff/backup/rollback, #16 timeout countdown, #18 checkboxes, #19 dropdowns, #21 verification granulaire — tous presents. #8 routes backend + frontend recorder.js OK. #20 backend broadcast + frontend WebSocket OK. **#15 multi-URL : NON implemente** (etait marque 100% par erreur, aucun code de batch URL trouve). P1 corrige a 93% (13/14). |
| 2026-02-18 | **100% production ready** : audit complet 44/44 taches. #15 complete (`--urls` argument CLI + boucle multi-URL avec compteur + accumulation session partagee). P2 audit : 10/11 taches deja implementees (#23 `_detect_current_phase()`, #24 `_make_assisted_callbacks()`, #25 `_ab_test_selectors()`, #26 `_track_timing_recommendations()`, #27 `_detect_patterns()`, #28 `_detect_navigation_after_action()`, #29 `_auto_name_step()`, #30 `_suggest_missing_phases()`, #31 `_snapshot_dom()` + `_export_session_report()`, #32 `_pre_scan_selectors()`). 658 tests, 0 regression. |
| 2026-02-18 | **P2 integration production** : cablage des 10 fonctions P2 standalone dans le workflow. `learn_mode_callback()` : #23 phase detection, #31 DOM snapshot, #32+#25 pre-scan+AB test (premiere invocation), #26+#28 timing+navigation post-action, `_enrich_item()` enrichit les learned items. `main()` : #26 timing recommendations, #27 pattern detection, #30 missing phases, #31 export rapport. #24 `--mode assisted` avec `_make_assisted_callbacks()`. #31 routes `/hybrid/reports` dans addon-recorder. Fix bugs : `keybindings` NameError (reference avant assignation), `session` used before assignment. 78 tests (26 nouveaux P2 + 52 existants), 0 regression. |
| 2026-02-18 | **v13 : refonte architecture recorder-first.** L'ancien modele injection-first (bot pilote, utilisateur intervient sur echec) est remplace par un modele recorder-first (site recorder identique + auto-remplissage des champs connus). Nouveau module `auto_executor.py`, `SiteRecorder` etendu avec callback `on_post_navigation`, `hybrid_checkout.py` main() reecrit pour utiliser SiteRecorder. Fenetrage identique au recorder (console 100x35 gauche, navigateur droite via `_compute_browser_geometry()`). Les 44 taches v1-v12 sont conservees comme composants reutilisables. |
| 2026-02-18 | **v13 finalise.** Decisions cles : (1) Boutons PAS auto-cliques par defaut, option `--auto-click` pour activer. (2) SiteRecorder reste generique via callback `on_post_navigation` (pas de couplage avec AutoExecutor). (3) Flag `window._swiftfoxAutoFilling` + tag `_auto_filled` dans recorder_script.py pour distinguer auto vs manuel. (4) Extraction learned items = events manuels du recorder filtres (pas `_auto_filled`, pas dans selectors connus). (5) Revue interactive et merge conserves tels quels. |
| 2026-02-18 | **v13.1 : optimisations basees sur documentations.** 13 taches issues de l'analyse croisee Camoufox (v146+), Playwright (v1.44+), nodriver (v0.48+). P0 : `humanize=True` curseur C++, `disable_coop=True` iframes PSP, `bypass_csp=True` context Chromium, `add_locator_handler()` auto-dismiss overlays. P1 : `press_sequentially()` typing realiste, `enable_cache=True` navigation, `route_from_har()` replay HAR, `storage_state(indexed_db)` reprise session, `route_web_socket()` monitoring PSP, `geoip=True` coherence geo. P2 : CDP Fetch proxy auth nodriver, `get_frame_tree()` iframes nodriver, `verify_cf()` Cloudflare nodriver. |

---

## Verification v13

- [ ] Site recorder standalone → fonctionne exactement comme avant (pas de regression)
- [ ] Checkout hybride → navigateur s'ouvre comme le recorder (console gauche 100x35, navigateur droite)
- [ ] Checkout hybride → champs connus auto-remplis apres chaque navigation
- [ ] Checkout hybride → champs inconnus non touches, l'utilisateur remplit manuellement
- [ ] Checkout hybride → l'utilisateur peut agir manuellement (capture identique au recorder)
- [ ] Events auto-filled → tagges `_auto_filled`, pas dans les learned items
- [ ] Events manuels → captures et proposes en review a la fin
- [ ] Boutons → PAS auto-cliques par defaut, option `--auto-click` pour changer
- [ ] Boutons paiement final → JAMAIS auto-cliques (meme avec `--auto-click`)
- [ ] Checkout normal (sans hybride) → pas de regression
- [ ] Tests existants → `pytest tests/` passe sans regression

### Verification v13.1

- [ ] `humanize=True` → mouvements de souris fluides pendant auto-fill Camoufox
- [ ] `disable_coop=True` → interaction avec iframes Stripe/Adyen cross-origin OK
- [ ] `bypass_csp=True` → injection JS sur sites avec CSP stricte en Chromium
- [ ] `add_locator_handler()` → cookie banner dismiss automatique pendant auto-fill
- [ ] `press_sequentially()` → typing caractere par caractere sur champs email/nom
- [ ] `enable_cache=True` → navigation arriere/avant fonctionne en mode hybride
- [ ] `route_from_har()` → HAR enregistre pendant session, replay OK avec `--replay`
- [ ] `storage_state()` → reprise session avec cookies/localStorage/IndexedDB preserves
- [ ] `route_web_socket()` → messages WS PSP logues dans les diagnostics
- [ ] `geoip=True` → warning si pays profil != pays proxy detecte
- [ ] CDP Fetch nodriver → proxy authentifie fonctionne en mode nodriver
- [ ] `get_frame_tree()` nodriver → arbre iframes complet dans diagnostics
- [ ] `verify_cf()` nodriver → challenge Cloudflare resolu automatiquement

---

## Voir aussi

- **Roadmap checkout runner** : [plans/roadmap-checkout-runner.md](roadmap-checkout-runner.md)
- **Optimisations site recorder** : [plans/optimisation-site-recorder.md](optimisation-site-recorder.md)
- **Docs ameliorations recorder** : [docs/IMPROVEMENTS_SITE_RECORDER.md](../docs/IMPROVEMENTS_SITE_RECORDER.md)
- **AI Assistant** : [plans/roadmap-ai-assistant.md](roadmap-ai-assistant.md) (addon AI multi-provider, v13.2 utilise M3.2-M3.3 + M6.1-M6.3)
