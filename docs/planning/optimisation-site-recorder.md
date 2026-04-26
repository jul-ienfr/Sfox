# Plan d'optimisation du Site Recorder - "First Time Right"

> **Objectif** : Le recorder produit une config fonctionnelle des la premiere fois, sans retouche manuelle.
> **Derniere mise a jour** : 2026-02-18 (Sprint 13 complete)

---

## Progression globale

```
[██████████████████░░] 78% (126/161 items)  |  S10: 0/12  |  S11: 15/15  |  S12: 0/23  |  S13: 35/35
```

| Bloc | Progression | Items |
|------|------------|-------|
| Items completes | `████████████████████ 100%` | 18/18 |
| Sprint 1 — Zero-bug | `████████████████████ 100%` | 7/7 |
| Sprint 2 — Donnees propres | `████████████████████ 100%` | 7/7 |
| Sprint 3 — Intelligence | `████████████████████ 100%` | 4/4 |
| Sprint 4 — Ressources | `████████████████████ 100%` | 6/6 |
| Sprint 5 — Polish | `████████████████████ 100%` | 10/10 |
| Sprint 6 — Browser Optimisations | `████████████████████ 100%` | 8/8 |
| Sprint 7 — Fenetrage navigateur | `████████████████████ 100%` | 5/5 |
| Sprint 8 — Qualite des logs | `████████████████████ 100%` | 7/7 |
| Sprint 9 — Overlay UX | `████████████████████ 100%` | 4/4 |
| Sprint 10 — Doc-based optimisations | `░░░░░░░░░░░░░░░░░░░░ 0%` | 0/12 |
| Sprint 11 — AI-Assistant integration | `████████████████████ 100%` | 15/15 |
| Sprint 12 — Securite, Paiement & Robustesse | `░░░░░░░░░░░░░░░░░░░░ 0%` | 0/23 |
| **Sprint 13 — Production-Ready** | `████████████████████ 100%` | **35/35** |

---

## Pipeline

```
recorder_script.py  -->  site_recorder.py  -->  auto_to_site_config.py  -->  site_config.json
   (JS injecte)          (Python/Playwright)       (conversion)               (checkout_runner)
   [FRONTEND]            [BACKEND]                 [BACKEND]                  [BACKEND]
```

---

## Items completes — `100%` (18/18)

### Backend (Python)

- [x] **#5** _example_value dans config — `auto_to_site_config.py` `100%`
- [x] **#6** Resume de couverture — `site_recorder.py` `100%`
- [x] **#9** PSP dans payment_methods — `auto_to_site_config.py` `100%`
- [x] **#11** Patterns mapping etendus (birthdate, vat, national_id) — `auto_to_site_config.py` `100%`
- [x] **#12** Dry-run + auto-fix selecteurs — `auto_to_site_config.py` + `site_recorder.py` `100%`
- [x] **#16** Capture reseau XHR/Fetch (3DS, 429, erreurs) — `site_recorder.py` `100%`
- [x] **#21** Classification smart boutons (8 categories) — `auto_to_site_config.py` `100%`
- [x] **#26** Score de confiance global 0-100 — `auto_to_site_config.py` + `site_recorder.py` `100%`

### Frontend (JavaScript)

- [x] **#1** value_entered dans handleInput (masquage password) — `recorder_script.py` `100%`
- [x] **#2** Dropdowns custom (React Select, Radix) — `recorder_script.py` `100%`
- [x] **#3** Scoring selecteurs getRichSelectors (8 niveaux) — `recorder_script.py` `100%`
- [x] **#4** Form scan automatique (chargement + mutations) — `recorder_script.py` `100%`
- [x] **#8** Detection PSP iframes (17 PSP) — `recorder_script.py` `100%`
- [x] **#10** MutationObserver rescan apres changement DOM — `recorder_script.py` `100%`

### Backend + Frontend

- [x] **#7** Heartbeat-based polling `100%`
  - [x] Backend : polling Python 2s — `site_recorder.py`
  - [x] Frontend : compteur JS heartbeat — `recorder_script.py`
- [x] **#19** Detection wizard/multi-etapes `100%`
  - [x] Frontend : `detectWizardStep()` signal fort — `recorder_script.py`
  - [x] Backend : detection phases F1/URL/DOM — `auto_to_site_config.py`

---

## Sprint 1 : Zero-bug — `100%` (7/7)

> **But** : L'enregistrement ne peut plus echouer silencieusement, quoi qu'il arrive.
> **Priorite** : P0 — crash, perte donnees, race conditions
> **Effort** : ~2-3 sessions

### Backend (Python — `site_recorder.py`)

- [x] **#45** Capture popups/onglets paiement (`context.on("page")`) `100%`
  - [x] Ajouter `_on_new_page()` handler
  - [x] Injecter recorder dans le nouvel onglet
  - [x] Detecter URL paiement (Mollie, PayPal, Klarna, 3DS)
  - [x] Emettre event `popup_opened`
- [x] **#46** Alerte CSP bloquant injection `100%`
  - [x] Compteur `_injection_fail_count` dans polling M3
  - [x] Alerte visible apres 5 echecs consecutifs
  - [x] Suggestion `--disable-csp` ou Camoufox
- [x] **#34** Sauvegarde urgence session dans `finally` `100%`
  - [x] Sauver `session_data` si non vide et non deja sauve
  - [x] Fichier `session_emergency.json` dans le dossier session
- [x] **#35** Helper `_is_page_alive()` thread-safe `100%`
  - [x] Methode avec try/except sur `page.is_closed()`
  - [x] Remplacer 5+ occurrences de `self.page and not self.page.is_closed()`
- [x] **#33** Recovery crash page (`page.on("crash")`) `100%`
  - [x] Handler `_on_page_crash()` avec sauvegarde urgence
  - [x] Re-ouverture page sur derniere URL
  - [x] Re-injection recorder script

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#31** Flush debounce input avant navigation (`beforeunload`) `100%`
  - [x] Listener `beforeunload` qui clear les timeouts
  - [x] Envoyer les valeurs en attente via `sendEvent`
  - [x] Flag `_flushed_on_unload` pour traçabilite
- [x] **#32** Limite profondeur Shadow DOM recursif (max=15) `100%`
  - [x] Parametre `depth` dans `attachToShadowRoots()`
  - [x] Guard `if (depth > 15) return`

**Critere de validation** : Enregistrer sur 3 sites (PrestaShop, Shopify, site avec Mollie). Aucune session vide, aucun crash non recupere.

---

## Sprint 2 : Donnees propres — `100%` (7/7)

> **But** : Les donnees capturees sont propres, sans parasites ni doublons.
> **Priorite** : P1 — comportement incorrect, filtrage
> **Effort** : ~2-3 sessions

### Backend (Python)

- [x] **#39** Echappement caracteres speciaux selecteurs `100%`
  - [x] Fonction `_escape_selector_text()` — `auto_to_site_config.py`
  - [x] Echapper `()`, `"`, `\\` dans les selecteurs CSS
- [x] **#38** Tri events par timestamp avant detection phases `100%`
  - [x] `events = sorted(events, key=lambda e: e.get("timestamp", 0))` — `auto_to_site_config.py`
  - [x] Appliquer avant `detect_phases()`
- [x] **#47** Filtrage events cookie consent / GDPR `100%`
  - [x] Patterns OneTrust, CookieBot, Didomi, tarteaucitron, axeptio — `auto_to_site_config.py`
  - [x] Filtrage dans toutes les phases (pas seulement phase 1)
  - [x] Exclure ces events de la generation config
- [x] **#36** Deduplication evenements reseau `100%`
  - [x] Dict `_recent_network` avec cle `(method, path, status)` — `site_recorder.py`
  - [x] Ignorer si meme cle dans les 2 dernieres secondes

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#40** Preservation events critiques dans le cap memoire `100%`
  - [x] Types critiques : `form_scan`, `navigation`, `wizard_step_change`, `phase_marker`, `iframe_detected`, `popup_opened`
  - [x] Purger seulement les events non-critiques au cap 1000
- [x] **#48** Detection autofill navigateur `100%`
  - [x] Fonction `isAutofilled()` (`:webkit-autofill`, `:autofill`, 1Password)
  - [x] Ajouter `is_autofill` dans les events input pour dedup
- [x] **#37** Retry detection iframe reseau lent (+t=10s) `100%`
  - [x] 3eme setTimeout a 10s dans `detectIframes()`
  - [x] `subtree: true` deja present sur `iframeObserver`

**Critere de validation** : Config sur site avec cookies GDPR, autofill Chrome, iframe Stripe lente. Config propre, pas de steps parasites.

---

## Sprint 3 : Intelligence — `100%` (4/4)

> **But** : Config plus riche avec attentes dynamiques, error handlers, auto-healing.
> **Priorite** : P1 suite
> **Effort** : ~3-4 sessions

### Backend (Python)

- [x] **#23** Generation `wait_for_selector` intelligente `100%`
  - [x] Analyser delais >2s entre actions — `auto_to_site_config.py`
  - [x] Generer `wait_for_selector_after` au lieu de `wait_after` fixe
  - [x] Stocker `_event_timestamp` pour calcul des gaps
- [x] **#27** Auto-healing selecteurs runtime `100%`
  - [x] Import `_selector_healing_log` depuis `injection_engine.py` — `checkout_runner.py`
  - [x] Resume apres checkout : primary -> alternative (x count)
  - [x] Clear du log apres affichage
- [x] **#49** Reprise session interrompue (`--resume`) `100%`
  - [x] Parametre `resume_path` dans `run()` — `site_recorder.py`
  - [x] Charger events existants, reprendre sur derniere URL
  - [x] `find_emergency_sessions()` scanne recordings/
  - [x] Option `[R]` dans le menu si `session_emergency.json` existe
  - [x] Nettoyage du fichier emergency apres reprise reussie

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#18** Capture messages d'erreur formulaire `100%`
  - [x] Observer `:invalid`, `aria-invalid="true"`, `.error`, `.is-invalid`
  - [x] Emettre event `field_error` avec selecteur + message
  - [x] Declenchement 1s apres chaque clic

**Critere de validation** : Checkout complet sur otto-models avec auto-healing actif. Config utilise `wait_for_selector` au lieu de `wait_after` fixes.

---

## Sprint 4 : Ressources — `100%` (6/6)

> **But** : Le recorder consomme moins de CPU/memoire, sessions plus legeres.
> **Priorite** : P2
> **Effort** : ~1-2 sessions

### Backend (Python)

- [x] **#44** Limite memoire `session_data` Python `100%`
  - [x] Si >3000 events : purger scroll/focus/blur/keydown (max 500) — `site_recorder.py`
  - [x] Preserv les types critiques (click, input, form_scan, navigation, etc.)
- [x] **#42** Nettoyage periodique `_recent_network` `100%`
  - [x] Toutes les 200 entrees : supprimer les >30s — `site_recorder.py`
- [x] **#50** Reordonnancement champs par position DOM `100%`
  - [x] Utiliser form_scan (ordre DOM = haut→bas) pour reordonner les fields — `auto_to_site_config.py`
  - [x] Boutons separes et gardes en fin de phase

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#41** Payload trimming (supprimer champs null) `100%`
  - [x] Filtrer null/undefined/vides/arrays vides dans `sendEvent()`
- [x] **#43** MutationObserver batching (`requestAnimationFrame`) `100%`
  - [x] `_pendingMutations` accumule, `requestAnimationFrame` traite en batch
  - [x] `processBatchedMutations()` regroupe toutes les mutations du frame
- [x] **#17** Detection etats de chargement (spinners) `100%`
  - [x] Detecter `.loading`, `[aria-busy]`, `.skeleton`, `.spinner`, `.is-loading`, `.processing`
  - [x] Emettre `loading_state` avec `state: start/end` et `duration_ms`
  - [x] Verification apres clic a t=300ms, 1s, 2.5s, 5s

**Critere de validation** : Session 30 min sur site React → session.json < 2 MB, RAM < 500 MB, CPU recorder < 5%.

---

## Sprint 5 : Polish — `100%` (10/10)

> **But** : Fonctionnalites avancees, pas critiques mais utiles.
> **Priorite** : P3 — a la demande
> **Effort** : variable

### Backend (Python)

- [x] **#25** Config diff entre enregistrements `100%`
  - [x] Mode `--config2` dans `scripts/diff_config.py`
  - [x] Compare selecteurs ajoutes/supprimes/modifies entre 2 configs
- [x] **#29** Re-recording partiel par phase `100%`
  - [x] Parametre `record_phase` dans `run()` — `site_recorder.py`
  - [x] Compteur de phase pre-initialise, message guide utilisateur
- [x] **#20** Screenshots automatiques moments cles `100%`
  - [x] `_take_screenshot()` avec limite 20 max — `site_recorder.py`
  - [x] Capture a chaque navigation et phase (F1)
- [x] **#28** Monitoring sante configs `100%`
  - [x] Mode `--health-check` dans `auto_to_site_config.py`
  - [x] Valide toutes les configs de site_configs/, affiche score/100
- [x] **#14** Fingerprint DOM `100%`
  - [x] Hash SHA256 structure form_scan (tag:name:type) — `auto_to_site_config.py`
  - [x] `_dom_fingerprint` et `_dom_field_count` dans la config
- [x] **#30** Import config existante comme base `100%`
  - [x] Option `--base-config` dans CLI — `auto_to_site_config.py`
  - [x] `_merge_base_config()` : anciens selecteurs deviennent alternatives
  - [x] Merge shipping/payment/checkout methods de la base

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#15** Mode assisted recording (overlay) `100%`
  - [x] Panneau live fixe (bottom-right) avec compteur events
  - [x] Affiche les champs visibles avec status rempli/vide
  - [x] Refresh toutes les 2s, pointer-events:none

### Backend + Frontend

- [x] **#22** Detection livraison vs facturation `100%`
  - [x] Frontend : detecter `address_context` (shipping/billing) via autocomplete, name, id, parent class
  - [x] Frontend : detecter checkbox "same as" / "identique" / "meme adresse"
  - [x] Backend : suffixer champs adresse `_shipping`/`_billing` — `auto_to_site_config.py`
- [x] **#13** Auto-detection patterns adresse `100%`
  - [x] Frontend : detecter Google Places (`.pac-container`), Algolia, AddressFinder, Typeahead
  - [x] `address_autocomplete` dans form_scan event
- [x] **#24** Detection quantite / variantes produit `100%`
  - [x] Frontend : `_isVariantField()` detecte size/taille/couleur/color/qty/variant
  - [x] `is_variant` dans form_scan fields

---

## Details techniques par sprint

---

### Sprint 1 : Zero-bug

#### #45. Capture popups / nouveaux onglets de paiement

- **Fichier** : `src/site_recorder.py` (run())
- **Probleme** : Aucun `context.on("page")`. Paiement dans nouvel onglet (Mollie hosted, PayPal, Klarna, 3DS) = 0 events captures.

```python
def _on_new_page(new_page):
    """Capture les popups et nouveaux onglets (paiement externe)."""
    try:
        new_url = new_page.url
        print(f"  {Colors.YELLOW}[POPUP] Nouvel onglet: {new_url[:60]}{Colors.RESET}")
        new_page.wait_for_load_state("domcontentloaded", timeout=10000)
        new_page.evaluate(CLICK_LISTENER_SCRIPT)
        new_page.on("console", self._on_console_message)
        new_page.on("response", self._on_network_response)
        _state.add_event({
            "type": "popup_opened",
            "timestamp": int(time.time() * 1000),
            "url": new_url,
            "is_payment_popup": any(d in new_url.lower() for d in
                ['mollie', 'stripe', 'paypal', 'klarna', 'adyen',
                 'checkout', 'payment', '3ds', 'secure'])
        })
        print(f"  {Colors.GREEN}[POPUP] Recorder injecte{Colors.RESET}")
    except Exception as e:
        print(f"  {Colors.RED}[POPUP] Erreur: {e}{Colors.RESET}")

self.context.on("page", _on_new_page)
```

#### #46. Alerte CSP bloquant injection

- **Fichier** : `src/site_recorder.py` (polling M3)
- **Probleme** : CSP stricte (`script-src 'self'`) → injection echoue silencieusement → 30 min pour rien.

```python
self._injection_fail_count = 0

# Dans le polling M3 :
is_installed = self.page.evaluate("() => window._recorderInstalled === true")
if not is_installed:
    self._injection_fail_count += 1
    if self._injection_fail_count >= 5:
        print(f"\n  {Colors.RED}{'='*60}")
        print(f"  [!] ALERTE: Script recorder bloque (CSP probable)")
        print(f"      Les events ne sont PAS captures.")
        print(f"  {Colors.YELLOW}  -> Utiliser Camoufox ou --disable-csp")
        print(f"  {Colors.RED}{'='*60}\n{Colors.RESET}")
        self._injection_fail_count = -999
else:
    self._injection_fail_count = 0
```

#### #34. Sauvegarde urgence session

- **Fichier** : `src/site_recorder.py` (finally block)
- **Probleme** : Exception apres fin enregistrement → events en memoire perdus.

```python
finally:
    if not getattr(_state, '_session_saved', False) and _state.session_data.get('events'):
        try:
            emergency_path = json_path if json_path else session_folder / "session_emergency.json"
            with open(emergency_path, 'w', encoding='utf-8') as f:
                json.dump(_state.session_data, f, indent=2, ensure_ascii=False)
            print(f"  {Colors.YELLOW}[URGENCE] Session sauvegardee: {emergency_path}{Colors.RESET}")
        except Exception:
            pass
    self._cleanup_browser()
```

#### #35. Helper is_page_alive thread-safe

- **Fichier** : `src/site_recorder.py`
- **Probleme** : `self.page.is_closed()` en race condition entre threads → AttributeError.

```python
def _is_page_alive(self) -> bool:
    try:
        page = self.page
        return page is not None and not page.is_closed()
    except (AttributeError, RuntimeError):
        return False
```

Remplacer les 5+ occurrences de `self.page and not self.page.is_closed()`.

#### #33. Recovery crash page Playwright

- **Fichier** : `src/site_recorder.py` (run())
- **Probleme** : Page crash (JS OOM) → recorder continue sans capturer.

```python
self.page.on("crash", self._on_page_crash)

def _on_page_crash(self):
    print(f"  {Colors.RED}[CRASH] Page crashee ! Recovery...{Colors.RESET}")
    try:
        self._save_session_emergency()
        last_url = _state.session_data.get("events", [{}])[-1].get("page_url", "")
        self.page = self.context.new_page()
        self.page.goto(last_url, wait_until="domcontentloaded")
        self.page.evaluate(CLICK_LISTENER_SCRIPT)
        self.page.on("crash", self._on_page_crash)
        print(f"  {Colors.GREEN}[OK] Page re-ouverte{Colors.RESET}")
    except Exception as e:
        print(f"  {Colors.RED}[!] Recovery echoue: {e}{Colors.RESET}")
```

#### #31. Flush debounce avant navigation

- **Fichier** : `src/recorder_script.py`
- **Probleme** : `handleInput()` debounce 500ms. Navigation pendant delai → derniers caracteres perdus.

```javascript
window.addEventListener('beforeunload', function() {
    document.querySelectorAll('input, textarea, [contenteditable]').forEach(function(el) {
        if (el._inputTimeout) {
            clearTimeout(el._inputTimeout);
            var val = el.isContentEditable ? (el.textContent || '') : (el.value || '');
            if (val.length > 0) {
                var rich = getRichSelectors(el);
                sendEvent({
                    type: 'input', timestamp: Date.now(),
                    selector: rich.selector || getSelector(el),
                    selector_alternatives: rich.selector_alternatives,
                    element_name: rich.element_name,
                    value_length: val.length,
                    value_entered: (el.getAttribute('type') === 'password') ? '***' : val,
                    page_url: window.location.href,
                    _flushed_on_unload: true
                });
            }
        }
    });
});
```

#### #32. Limite Shadow DOM recursif

- **Fichier** : `src/recorder_script.py` (attachToShadowRoots)
- **Probleme** : Recursion sans limite → stack overflow sur Web Components imbriques.

```javascript
function attachToShadowRoots(root, depth) {
    if (!depth) depth = 0;
    if (depth > 15) return;
    try {
        root.querySelectorAll('*').forEach(function(el) {
            if (el.shadowRoot) {
                var prefix = 'shadow-' + (el.id || el.tagName.toLowerCase());
                injectIntoShadowRoot(el.shadowRoot, prefix);
                attachToShadowRoots(el.shadowRoot, depth + 1);
            }
        });
    } catch(e) {}
}
```

---

### Sprint 2 : Donnees propres

#### #39. Echappement caracteres speciaux selecteurs

- **Fichier** : `src/auto_to_site_config.py` (generate_selector_config)
- **Probleme** : Texte avec `()` ou `"` → selecteur CSS invalide → echec runtime.

```python
def _escape_selector_text(text: str) -> str:
    """Echappe les caracteres speciaux pour selecteurs CSS/Playwright."""
    return text.replace('\\', '\\\\').replace('"', '\\"').replace('(', '\\(').replace(')', '\\)')
```

#### #38. Tri events par timestamp

- **Fichier** : `src/auto_to_site_config.py` (detect_phases)
- **Probleme** : Events multi-source (CDP + console.log + expose_function) desynchronises.

```python
events = sorted(events, key=lambda e: e.get("timestamp", 0))
data["events"] = events
```

#### #47. Filtrage cookie consent / GDPR

- **Fichier** : `src/auto_to_site_config.py` (generate_site_config)
- **Probleme** : Clics OneTrust/CookieBot/Didomi dans la config comme steps checkout.

```python
COOKIE_CONSENT_PATTERNS = {
    "selectors": [
        "#onetrust-accept-btn-handler", "#CybotCookiebotDialog",
        ".cc-dismiss", ".cc-allow", "#tarteaucitronAllAllowed",
        "#axeptio", "#didomi-notice-agree-button",
        "[id*='cookie-consent']", "[class*='cookie-banner']",
    ],
    "text_patterns": [
        r"accept.*cookie", r"accepter.*cookie", r"tout accepter",
        r"accept all", r"j.accepte", r"rgpd", r"gdpr",
    ]
}

def _is_cookie_consent_event(event: Dict) -> bool:
    selector = event.get("selector", "").lower()
    text = event.get("element_text", "").lower()
    for p in COOKIE_CONSENT_PATTERNS["selectors"]:
        if p.lower() in selector: return True
    for p in COOKIE_CONSENT_PATTERNS["text_patterns"]:
        if re.search(p, text, re.IGNORECASE): return True
    return False
```

#### #40. Preservation events critiques dans le cap memoire

- **Fichier** : `src/recorder_script.py` (sendEvent, cap 1000)
- **Probleme** : Cap 1000 supprime les form_scan initiaux (critiques pour phases).

```javascript
if (window._recorderEvents.length > 1000) {
    var criticalTypes = {form_scan:1, navigation:1, wizard_step_change:1, phase_marker:1, iframe_detected:1};
    var critical = [], rest = [];
    window._recorderEvents.forEach(function(e) {
        (criticalTypes[e.type] ? critical : rest).push(e);
    });
    rest.splice(0, Math.min(200, rest.length));
    window._recorderEvents = critical.concat(rest);
    window._recorderEvents.sort(function(a, b) { return (a.timestamp||0) - (b.timestamp||0); });
}
```

#### #36. Deduplication evenements reseau

- **Fichier** : `src/site_recorder.py` (_on_network_response)
- **Probleme** : Retry navigateur → meme URL 2-3 fois → faux 429.

```python
# __init__ :
self._recent_network = {}

# Dans _on_network_response, avant creation event :
dedup_key = (response.request.method, urlparse(url).path, status)
now = time.time()
if dedup_key in self._recent_network and (now - self._recent_network[dedup_key]) < 2.0:
    return
self._recent_network[dedup_key] = now
```

#### #48. Detection autofill navigateur

- **Fichier** : `src/recorder_script.py` (handleInput)
- **Probleme** : Chrome autofill → doublons input pour meme champ.

```javascript
function isAutofilled(el) {
    try {
        return el.matches(':-webkit-autofill') || el.matches(':autofill') ||
               (el.hasAttribute && el.hasAttribute('data-com-onepassword-filled'));
    } catch(e) { return false; }
}
// Dans handleInput : ajouter is_autofill: isAutofilled(el)
```

#### #37. Retry detection iframe reseau lent

- **Fichier** : `src/recorder_script.py` (detectIframes)
- **Probleme** : Detection a t=1s et t=3s seulement. Iframe PSP lente = manquee.

```javascript
// Ajouter apres les setTimeout existants :
setTimeout(function() { detectIframes(); }, 10000);
// + changer iframeObserver : subtree: true au lieu de false
```

---

### Sprint 3 : Intelligence

#### #18. Capture messages d'erreur formulaire ✓

- **Fichier** : `src/recorder_script.py`
- Fonction `detectFieldErrors()` observe `:invalid`, `aria-invalid="true"`, `.is-invalid`, `.error`, `.has-error`
- Emet `field_error` avec selecteur + `validation_message`
- Declenchement 1s apres chaque clic (+ reset apres 3s)

#### #23. wait_for_selector intelligente ✓

- **Fichier** : `src/auto_to_site_config.py`
- Stocke `_event_timestamp` dans chaque selector config
- Post-processing : gaps >2s entre button click et step suivant → `wait_for_selector_after` remplace `wait_after`

#### #27. Auto-healing selecteurs runtime ✓

- **Fichier** : `src/checkout_runner.py`
- Import `_selector_healing_log` depuis `injection_engine.py`
- Resume apres checkout : `primary -> alternative (x count)` pour chaque selecteur corrige
- Log clear apres affichage

#### #49. Reprise session interrompue ✓

- **Fichier** : `src/site_recorder.py`
- `find_emergency_sessions()` scanne `recordings/` pour `session_emergency.json`
- Option `[R]` dans le menu avec choix multiple si >1 session
- `run(start_url, resume_path=...)` charge events/notes/phases existants
- Reprend sur derniere URL si pas de start_url
- Supprime `session_emergency.json` apres sauvegarde reussie

---

### Sprint 4 : Ressources

#### #41. Payload trimming ✓

- **Fichier** : `src/recorder_script.py` (sendEvent)
- Boucle `for (var k in eventData)` filtre null, undefined, vides, arrays vides
- `eventData = cleaned` avant push

#### #43. MutationObserver batching ✓

- **Fichier** : `src/recorder_script.py` (domChangeObserver)
- `_pendingMutations` accumule les mutations entre frames
- `requestAnimationFrame(processBatchedMutations)` traite en batch
- Un seul rAF schedule par frame (`_rafScheduled` flag)

#### #44. Limite memoire Python ✓

- **Fichier** : `src/site_recorder.py` (add_event)
- Si >3000 events : purge les types `scroll`, `focus`, `blur`, `keydown`, `mouse_move`
- Preserve tous les types critiques (click, input, form_scan, navigation, etc.)
- Max 500 events purges a la fois

#### #42. Nettoyage _recent_network ✓

- **Fichier** : `src/site_recorder.py` (_on_network_response)
- Quand `len(_recent_network) > 200` : supprime les entrees >30s

#### #50. Reordonnancement champs par position DOM ✓

- **Fichier** : `src/auto_to_site_config.py` (generate_site_config)
- Construit `form_scan_order` depuis les events `form_scan` (selector → index DOM)
- Separe boutons (fin) et fields (tries par position DOM)
- `fields.sort(key=dom_sort_key)` puis `fields + buttons`

#### #17. Detection etats de chargement ✓

- **Fichier** : `src/recorder_script.py`
- Selecteurs : `.loading`, `.spinner`, `.loader`, `.skeleton`, `[aria-busy="true"]`, `.is-loading`, `.processing`, `.please-wait`
- Emet `loading_state` avec `state: start/end` et `duration_ms`
- Verification apres clic a t=300ms, 1s, 2.5s, 5s

---

### Sprint 5 : Polish (a la demande)

#### #22. Detection livraison vs facturation ✓

- **FE** (`recorder_script.py`) : `address_context` (shipping/billing) via autocomplete, name, id, parent class/id
- **FE** : detection checkbox "same as" / "identique" / "meme adresse" dans form_scan
- **BE** (`auto_to_site_config.py`) : `_address_context_map` depuis form_scan, suffixe `_shipping`/`_billing` sur les champs d'adresse

#### #25. Config diff entre enregistrements ✓

- **Fichier** : `scripts/diff_config.py` (mode `--config2`)
- `diff_configs()` compare selecteurs ajoutes/supprimes/modifies
- `print_config_diff()` affiche le rapport colore

#### #29. Re-recording partiel par phase ✓

- **Fichier** : `src/site_recorder.py` (parametre `record_phase` dans `run()`)
- Pre-initialise le compteur de phase, guide l'utilisateur

#### #13. Auto-detection patterns adresse ✓

- **FE** (`recorder_script.py`) : detecte `.pac-container` (Google Places), Algolia, AddressFinder, Typeahead
- `address_autocomplete` dans form_scan event

#### #20. Screenshots automatiques ✓

- **Fichier** : `src/site_recorder.py`
- `_take_screenshot(label)` avec max 20, captures a chaque navigation et phase F1

#### #15. Overlay assisted recording ✓

- **Fichier** : `src/recorder_script.py`
- Panneau live fixe (280px, bottom-right, z-index max, pointer-events:none)
- Compteur events (clicks/inputs/navs), liste champs remplis/vides, refresh 2s

#### #28. Monitoring sante configs ✓

- **Fichier** : `src/auto_to_site_config.py` (mode `--health-check`)
- Valide toutes les configs de `site_configs/`, affiche OK/WARN/FAIL + score/100

#### #24. Detection quantite/variantes ✓

- **FE** (`recorder_script.py`) : `_isVariantField()` via regex sur name/id/label
- Patterns: size, taille, pointure, couleur, color, qty, quantity, variant, dimension
- `is_variant: true` dans form_scan fields

#### #14. Fingerprint DOM ✓

- **Fichier** : `src/auto_to_site_config.py`
- SHA256 de `tag:name:type` tries depuis form_scan → `_dom_fingerprint` (16 chars)

#### #30. Import config existante comme base ✓

- **Fichier** : `src/auto_to_site_config.py` (option CLI `--base-config <path>`)
- `_merge_base_config()` : anciens selecteurs deviennent `selector_alt`, champs absents herites
- Merge shipping/payment/checkout methods de la base si absents

---

## Sprint 6 : Browser Optimisations — `100%` (8/8)

> **But** : Parite Camoufox recorder/checkout + optimisations Chrome/Chromium + support undetected-chromium.
> **Priorite** : P1 — anti-detection, performance, coherence
> **Effort** : 1 session

### Camoufox (Firefox)

- [x] **#51** Parite fingerprint recorder/checkout `100%`
  - [x] `build_camoufox_config()` aligne sur `_build_base_camoufox_config()` du checkout
  - [x] Screen complet (availWidth, availHeight, colorDepth, pixelDepth, devicePixelRatio)
  - [x] WebGL (webGl:vendor, webGl:renderer) depuis fingerprint profil
  - [x] Timezone depuis profil ou deduit du pays
- [x] **#52** Parametres Camoufox avances `100%`
  - [x] `os` deduit du fingerprint (windows/macos/linux)
  - [x] `webgl_config` (vendor, renderer) ou fallback `_desktop_webgl_for_platform()`
  - [x] `proxy` + `geoip=True` depuis profil (coherence formulaires geo-dependants)
  - [x] `webrtc:ipv4` coherent avec proxy (anti-fuite IP)
  - [x] `exclude_addons=["ublock"]` pendant l'enregistrement
  - [x] `block_images` optionnel (accelere le recording)
- [x] **#53** Firefox prefs performance Windows `100%`
  - [x] `dom.ipc.processCount=4` (economie RAM)
  - [x] `gfx.webrender.all=True` (GPU rendering)
  - [x] `network.http.max-connections=48`
  - [x] `browser.cache.memory.capacity=65536` (64MB cache)
  - [x] `layout.frame_rate=30` (suffisant pour recorder)
  - [x] `browser.sessionhistory.max_entries=10`

### Chromium Standard

- [x] **#54** Optimisations Chromium Standard `100%`
  - [x] Anti-throttle : `--disable-background-timer-throttling`, `--disable-renderer-backgrounding`
  - [x] Anti-detection : `--disable-blink-features=AutomationControlled`
  - [x] Performance : `--disable-component-update`, `--no-first-run`, heap JS 512MB
  - [x] User-Agent depuis fingerprint profil (avant: absent)
  - [x] Proxy `--proxy-server` depuis profil
  - [x] `--blink-settings=imagesEnabled=false` optionnel

### fingerprint-chromium

- [x] **#55** Optimisations fingerprint-chromium `100%`
  - [x] Memes args performance que Chromium Standard
  - [x] Proxy profil ajoute via `--proxy-server`

### Undetected Chromium (nouveau)

- [x] **#56** Support nodriver / undetected-chromium `100%`
  - [x] Nouveau lanceur `_launch_nodriver()` dans `SiteRecorder`
  - [x] Anti-webdriver : `navigator.webdriver = undefined`
  - [x] Plugins simules (Chrome PDF Plugin, Native Client)
  - [x] `navigator.languages` fixe si vide
  - [x] `chrome.runtime` simule
  - [x] `--exclude-switches=enable-automation`, `--disable-infobars`
  - [x] GPU rendering : `--enable-gpu-rasterization`, `--enable-zero-copy`
  - [x] CDP actif (M1/M2/M5) comme Chromium Standard
- [x] **#57** Menu navigateur [U] `100%`
  - [x] Option `[U] Undetected Chromium` dans `select_browser()`
  - [x] browser_type `"nodriver"` dans tout le pipeline
  - [x] Fingerprint Chrome (nodriver → chrome dans get_fingerprint_for_browser)

### Commun

- [x] **#58** Proxy profil pour tous les navigateurs `100%`
  - [x] `_get_profile_proxy(ident)` dans `SiteRecorder`
  - [x] Cherche proxy dans profil.data.proxy, profil.data.browser.proxy, ident.proxy
  - [x] Convertit via `get_proxy_string()` du checkout

---

### Sprint 6 : Details techniques

#### #51-53. Camoufox optimise

- **Fichier** : `src/site_recorder.py` (build_camoufox_config, _launch_camoufox)
- **Avant** : config minimale (UA, platform, screen basique), pas d'OS, pas de WebGL, pas de proxy
- **Apres** : parite complete avec checkout_runner + Firefox prefs performance Windows

```python
# build_camoufox_config() — nouveaux champs
config.update({
    "screen.availWidth": ..., "screen.availHeight": ...,
    "screen.colorDepth": 24, "screen.pixelDepth": 24,
    "window.devicePixelRatio": ..., "timezone": ...,
    "dom.ipc.processCount": 4, "gfx.webrender.all": True,
    "network.http.max-connections": 48,
    "browser.cache.memory.capacity": 65536,
    "layout.frame_rate": 30,
})

# _launch_camoufox() — nouveaux kwargs
camoufox_kw["os"] = "windows"  # deduit du fingerprint
camoufox_kw["webgl_config"] = (vendor, renderer)
camoufox_kw["proxy"] = proxy_str
camoufox_kw["geoip"] = True
camoufox_kw["exclude_addons"] = ["ublock"]
```

#### #54-55. Chromium/fingerprint-chromium optimises

- **Fichier** : `src/site_recorder.py` (_launch_chromium_standard, _launch_chromium_fingerprint)
- **Ajouts** : args performance Windows, anti-detection, proxy profil, user-agent fingerprint

```python
chrome_args = [
    "--disable-background-timer-throttling",
    "--disable-renderer-backgrounding",
    "--disable-backgrounding-occluded-windows",
    "--disable-component-update", "--no-first-run",
    "--js-flags=--max-old-space-size=512",
    "--disable-blink-features=AutomationControlled",
    f"--proxy-server={proxy_str}",  # si proxy profil
]
```

#### #56-57. Undetected Chromium (nodriver)

- **Fichier** : `src/site_recorder.py` (_launch_nodriver, select_browser)
- **Anti-detection** : stealth init script injecte avant toute page

```javascript
// Masquer navigator.webdriver
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
// Simuler plugins Chrome
Object.defineProperty(navigator, 'plugins', { get: () => [...] });
// chrome.runtime simule
window.chrome = { runtime: {} };
```

#### #58. Proxy profil commun

- **Fichier** : `src/site_recorder.py` (_get_profile_proxy)
- Utilise `get_proxy_string()` du module checkout pour convertir tout format

---

## Sprint 7 : Fenetrage navigateur — `100%` (5/5)

> **But** : Le navigateur s'ouvre a la bonne taille et position des le depart, a cote de la console.
> **Priorite** : P1 — UX, utilisabilite
> **Effort** : 1 session

### Backend (Python — `site_recorder.py`)

- [x] **#59** Helper `_compute_browser_geometry()` `100%`
  - [x] Calcule position (x,y), taille fenetre (outer_w, outer_h), viewport (vp_w, vp_h)
  - [x] Utilise `_state._console_right_edge` pour placer le navigateur a droite de la console
  - [x] Deductions viewport : 40px largeur (bordures + scrollbar), 130px hauteur (toolbar + taskbar)
  - [x] Fallback 1920x1080 si non-Windows
- [x] **#60** Camoufox `window=` parameter `100%`
  - [x] Passer `window=(geo_w, geo_h)` au constructeur Camoufox (seule methode supportee)
  - [x] Camoufox bloque tout redimensionnement post-lancement → taille correcte des le depart
  - [x] `no_viewport=True` dans context (viewport suit la fenetre)
  - [x] `SetWindowPos` avec `SWP_NOSIZE` pour deplacer sans redimensionner
- [x] **#61** Chromium `--window-position` / `--window-size` `100%`
  - [x] Remplacer `--start-maximized` par `--window-position=X,Y` et `--window-size=W,H`
  - [x] Applique aux 3 lanceurs : `_launch_chromium_standard`, `_launch_chromium_fingerprint`, `_launch_nodriver`
  - [x] Viewport context calcule depuis `_compute_browser_geometry()`
- [x] **#62** Positionnement fenetre apres `new_page()` `100%`
  - [x] `MozillaWindowClass` n'existe qu'apres `context.new_page()`, pas apres `browser.launch()`
  - [x] Boucle retry (5 tentatives, 0.3s) avec `EnumWindows` pour trouver la fenetre
  - [x] Flag `_state._browser_positioned` pour eviter repositionnements multiples
- [x] **#63** Console positionnee a gauche `100%`
  - [x] `resize_console()` stocke `_state._console_right_edge` pour la geometrie navigateur
  - [x] Console et navigateur cote a cote, pas de chevauchement

**Critere de validation** : Lancer le recorder → console a gauche, navigateur a droite sans debordement, site entierement visible.

---

## Sprint 8 : Qualite des logs — `100%` (7/7)

> **But** : Logs propres, session.json fiable, moins de bruit dans les enregistrements.
> **Priorite** : P1 — fiabilite donnees
> **Effort** : 1 session

### Backend (Python — `site_recorder.py`)

- [x] **#64** Filtrage iframes invisibles dans `_on_frame_attached` `100%`
  - [x] Ignorer frames avec `innerWidth/innerHeight < 50` (trackers, pixels 1x1)
  - [x] Verification via `frame.evaluate()` avant injection du script
  - [x] Reduit les installations de ~41 a ~3-5 (pages reelles + iframes PSP visibles)
- [x] **#65** Ignorer frames `about:blank` et sans URL `100%`
  - [x] Cote Python : `_on_frame_attached()` filtre `about:blank`, `about:srcdoc`, `javascript:`, URL vide
  - [x] Cote JS : `detectIframes()` filtre iframes sans `src` ou avec `about:blank`
- [x] **#66** Viewport reel dans `session.json` `100%`
  - [x] Utiliser `_compute_browser_geometry()` au lieu des valeurs fingerprint
  - [x] Avant : viewport hardcode 1900x980 (fingerprint), apres : viewport reel (ex: 1167x839)
  - [x] Mode mobile conserve les valeurs fingerprint
- [x] **#67** Filtrage CORS/SameSite/CSP du `console.log` `100%`
  - [x] Filtrer les erreurs/warnings contenant CORS, SameSite, CSP, Mixed Content, net::ERR_, NS_ERROR_
  - [x] Messages `[RECORDER...]` jamais filtres
  - [x] Utilise `_skip_log` flag pour ne pas interrompre le traitement des `[RECORDER_EVENT]`

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#68** Overlay : attente `document.body` `100%`
  - [x] Fonction `_createOverlay()` verifie `document.body` avant `appendChild`
  - [x] Si body absent : ecoute `DOMContentLoaded` ou retry via `setTimeout(100ms)`
  - [x] Corrige erreur `document.body is null` sur pages avec injection precoce
- [x] **#69** Filtrage iframes invisibles dans `detectIframes()` JS `100%`
  - [x] Ignorer iframes avec `rect.width < 50 && rect.height < 50`
  - [x] Ignorer iframes sans `src` ou avec `about:blank` / `about:srcdoc` / `javascript:`
  - [x] Eliminates bruit des tracker iframes dans les events `iframe_detected`
- [x] **#71** Overlay uniquement dans les frames avec champs visibles `100%`
  - [x] `_createOverlay()` verifie la presence de `input:not([type="hidden"]), select, textarea` visibles
  - [x] Skip si aucun champ avec `offsetWidth > 0` ou `offsetHeight > 0`
  - [x] Retry apres 2s pour les champs charges dynamiquement (Stripe, PSP)
  - [x] Resultat : overlay affiche sur iframe Stripe (champs de paiement), masque sur les iframes vides

### Autre (hors recorder)

- [x] **#70** Cache echecs addons (`addons_loader.py`) `100%`
  - [x] Set `_failed_addons` dans `AddonsLoader.__init__()`
  - [x] `load_addon()` skip directement si addon dans `_failed_addons`
  - [x] Corrige le spam "Dependance Python manquante: psutil" (repete entre chaque ligne)

**Critere de validation** : Enregistrement sur gogetfunding → console.log < 100 KB (avant: 545 KB), session.json viewport correct, pas d'overlay error.

---

## Matrice complete des 72 items

| # | Optimisation | Sprint | Priorite | Cote | Fichier(s) | Statut |
|---|---|---|---|---|---|---|
| 1 | value_entered dans handleInput | — | FAIT | FE | recorder_script.py | `100%` |
| 2 | Dropdowns custom (React Select, Radix) | — | FAIT | FE | recorder_script.py | `100%` |
| 3 | Scoring selecteurs getRichSelectors | — | FAIT | FE | recorder_script.py | `100%` |
| 4 | Form scan automatique | — | FAIT | FE | recorder_script.py | `100%` |
| 5 | _example_value dans config | — | FAIT | BE | auto_to_site_config.py | `100%` |
| 6 | Resume de couverture | — | FAIT | BE | site_recorder.py | `100%` |
| 7 | Heartbeat-based polling | — | FAIT | BE+FE | site_recorder.py + recorder_script.py | `100%` |
| 8 | Detection PSP iframes | — | FAIT | FE | recorder_script.py | `100%` |
| 9 | PSP dans payment_methods | — | FAIT | BE | auto_to_site_config.py | `100%` |
| 10 | MutationObserver rescan | — | FAIT | FE | recorder_script.py | `100%` |
| 11 | Patterns mapping etendus | — | FAIT | BE | auto_to_site_config.py | `100%` |
| 12 | Dry-run + auto-fix | — | FAIT | BE | auto_to_site_config.py + site_recorder.py | `100%` |
| 13 | Auto-detection patterns adresse | 5 | P3 | BE+FE | recorder_script.py + auto_to_site_config.py | `100%` |
| 14 | Fingerprint DOM | 5 | P3 | BE | auto_to_site_config.py | `100%` |
| 15 | Mode assisted recording (overlay) | 5 | P3 | FE | recorder_script.py | `100%` |
| 16 | Capture reseau XHR/Fetch | — | FAIT | BE | site_recorder.py | `100%` |
| 17 | Detection etats de chargement | 4 | P2 | FE | recorder_script.py | `100%` |
| 18 | Capture messages erreur formulaire | 3 | P1 | FE | recorder_script.py | `100%` |
| 19 | Detection wizard/multi-etapes | — | FAIT | BE+FE | recorder_script.py + auto_to_site_config.py | `100%` |
| 20 | Screenshots automatiques | 5 | P3 | BE | site_recorder.py | `100%` |
| 21 | Classification smart boutons | — | FAIT | BE | auto_to_site_config.py | `100%` |
| 22 | Detection livraison vs facturation | 5 | P3 | BE+FE | recorder_script.py + auto_to_site_config.py | `100%` |
| 23 | wait_for_selector intelligente | 3 | P1 | BE | auto_to_site_config.py | `100%` |
| 24 | Detection quantite/variantes | 5 | P3 | BE+FE | recorder_script.py + auto_to_site_config.py | `100%` |
| 25 | Config diff entre enregistrements | 5 | P3 | BE | scripts/diff_config.py | `100%` |
| 26 | Score de confiance global | — | FAIT | BE | auto_to_site_config.py + site_recorder.py | `100%` |
| 27 | Auto-healing selecteurs runtime | 3 | P1 | BE | checkout_runner.py | `100%` |
| 28 | Monitoring sante configs | 5 | P3 | BE | auto_to_site_config.py (--health-check) | `100%` |
| 29 | Re-recording partiel (par phase) | 5 | P3 | BE | site_recorder.py | `100%` |
| 30 | Import config existante comme base | 5 | P3 | BE | auto_to_site_config.py | `100%` |
| 31 | Flush debounce avant navigation | 1 | P0 | FE | recorder_script.py | `100%` |
| 32 | Limite Shadow DOM recursif | 1 | P0 | FE | recorder_script.py | `100%` |
| 33 | Recovery crash page Playwright | 1 | P0 | BE | site_recorder.py | `100%` |
| 34 | Sauvegarde urgence session | 1 | P0 | BE | site_recorder.py | `100%` |
| 35 | Helper is_page_alive thread-safe | 1 | P0 | BE | site_recorder.py | `100%` |
| 36 | Dedup evenements reseau | 2 | P1 | BE | site_recorder.py | `100%` |
| 37 | Retry iframe reseau lent | 2 | P1 | FE | recorder_script.py | `100%` |
| 38 | Tri events timestamp phases | 2 | P1 | BE | auto_to_site_config.py | `100%` |
| 39 | Echappement selecteurs speciaux | 2 | P1 | BE | auto_to_site_config.py | `100%` |
| 40 | Preservation events critiques cap | 2 | P1 | FE | recorder_script.py | `100%` |
| 41 | Payload trimming (null removal) | 4 | P2 | FE | recorder_script.py | `100%` |
| 42 | Nettoyage _recent_network | 4 | P2 | BE | site_recorder.py | `100%` |
| 43 | MutationObserver rAF batching | 4 | P2 | FE | recorder_script.py | `100%` |
| 44 | Limite memoire session_data | 4 | P2 | BE | site_recorder.py | `100%` |
| 45 | Capture popups/onglets paiement | 1 | P0 | BE | site_recorder.py | `100%` |
| 46 | Alerte CSP bloquant injection | 1 | P0 | BE | site_recorder.py | `100%` |
| 47 | Filtrage cookie consent/GDPR | 2 | P1 | BE | auto_to_site_config.py | `100%` |
| 48 | Detection autofill navigateur | 2 | P1 | FE | recorder_script.py | `100%` |
| 49 | Reprise session interrompue | 3 | P1 | BE | site_recorder.py | `100%` |
| 50 | Reordonnancement champs DOM | 4 | P2 | BE | auto_to_site_config.py | `100%` |
| 51 | Parite fingerprint recorder/checkout | 6 | P1 | BE | site_recorder.py | `100%` |
| 52 | Parametres Camoufox avances (os, webgl, proxy) | 6 | P1 | BE | site_recorder.py | `100%` |
| 53 | Firefox prefs performance Windows | 6 | P1 | BE | site_recorder.py | `100%` |
| 54 | Optimisations Chromium Standard | 6 | P1 | BE | site_recorder.py | `100%` |
| 55 | Optimisations fingerprint-chromium | 6 | P1 | BE | site_recorder.py | `100%` |
| 56 | Support nodriver / undetected-chromium | 6 | P1 | BE | site_recorder.py | `100%` |
| 57 | Menu navigateur [U] nodriver | 6 | P1 | BE | site_recorder.py | `100%` |
| 58 | Proxy profil pour tous les navigateurs | 6 | P1 | BE | site_recorder.py | `100%` |
| 59 | Helper `_compute_browser_geometry()` | 7 | P1 | BE | site_recorder.py | `100%` |
| 60 | Camoufox `window=` parameter | 7 | P1 | BE | site_recorder.py | `100%` |
| 61 | Chromium `--window-position` / `--window-size` | 7 | P1 | BE | site_recorder.py | `100%` |
| 62 | Positionnement fenetre apres `new_page()` | 7 | P1 | BE | site_recorder.py | `100%` |
| 63 | Console positionnee a gauche | 7 | P1 | BE | site_recorder.py | `100%` |
| 64 | Filtrage iframes invisibles `_on_frame_attached` | 8 | P1 | BE | site_recorder.py | `100%` |
| 65 | Ignorer frames `about:blank` et sans URL | 8 | P1 | BE+FE | site_recorder.py + recorder_script.py | `100%` |
| 66 | Viewport reel dans `session.json` | 8 | P1 | BE | site_recorder.py | `100%` |
| 67 | Filtrage CORS/SameSite/CSP du `console.log` | 8 | P1 | BE | site_recorder.py | `100%` |
| 68 | Overlay attente `document.body` | 8 | P1 | FE | recorder_script.py | `100%` |
| 69 | Filtrage iframes invisibles `detectIframes()` JS | 8 | P1 | FE | recorder_script.py | `100%` |
| 70 | Cache echecs addons (psutil spam) | 8 | P1 | BE | addons_loader.py | `100%` |
| 71 | Overlay uniquement si champs visibles | 8 | P1 | FE | recorder_script.py | `100%` |
| 72 | Overlay position top-right par defaut | 9 | P2 | FE | recorder_script.py | `100%` |
| 73 | Overlay draggable via header | 9 | P2 | FE | recorder_script.py | `100%` |
| 74 | Click-through overlay (pointer-events) | 9 | P2 | FE | recorder_script.py | `100%` |
| 75 | Transparence + contraste haute visibilite | 9 | P2 | FE | recorder_script.py | `100%` |
| 76 | `add_locator_handler()` auto-dismiss cookie/popup | 10 | P1 | BE | site_recorder.py | `0%` |
| 77 | `bypass_csp=True` sur context Chromium | 10 | P1 | BE | site_recorder.py | `0%` |
| 78 | HAR recording natif (remplacement #16) | 10 | P1 | BE | site_recorder.py | `0%` |
| 79 | Chunked tracing par phase checkout | 10 | P2 | BE | site_recorder.py | `0%` |
| 80 | `service_workers='block'` anti-interference | 10 | P2 | BE | site_recorder.py | `0%` |
| 81 | `page.console_messages()` buffer natif | 10 | P2 | BE | site_recorder.py | `0%` |
| 82 | `humanize=True` curseur C++ dry-run | 10 | P1 | BE | site_recorder.py | `0%` |
| 83 | Font fingerprint randomization | 10 | P2 | BE | site_recorder.py | `0%` |
| 84 | `block_webrtc=True` pendant enregistrement | 10 | P1 | BE | site_recorder.py | `0%` |
| 85 | OS-level input documentation nodriver | 10 | P2 | BE | site_recorder.py | `0%` |
| 86 | `get_all_linked_sources()` enrichissement | 10 | P2 | BE | site_recorder.py | `0%` |
| 87 | `elem.highlight_overlay()` natif CDP | 10 | P2 | BE | site_recorder.py | `0%` |
| 88 | AI post-recording session analysis | 11 | P1 | BE | site_recorder.py | `0%` |
| 89 | AI config quality review | 11 | P1 | BE | auto_to_site_config.py | `0%` |
| 90 | AI field type inference | 11 | P1 | BE | auto_to_site_config.py | `0%` |
| 91 | AI PSP detection fallback | 11 | P1 | BE | site_recorder.py + auto_to_site_config.py | `0%` |
| 92 | AI phase boundary detection | 11 | P2 | BE | auto_to_site_config.py | `0%` |
| 93 | AI-generated site_config draft depuis URL | 11 | P2 | BE | site_recorder.py | `0%` |
| 94 | AI DOM similarity selector healing | 11 | P1 | BE | site_recorder.py + auto_to_site_config.py | `0%` |
| 95 | AI smart summary enrichi | 11 | P2 | BE | site_recorder.py | `0%` |
| 96 | AI hint overlay champs ambigus | 11 | P2 | FE | recorder_script.py | `0%` |
| 97 | Indicateur status AI dans overlay | 11 | P2 | FE | recorder_script.py | `0%` |
| 98 | PII masking dans sessions | 12 | P0 | BE | recording_engine.py + site_recorder.py | `0%` |
| 99 | Event rate limiting par frame | 12 | P0 | BE+FE | recording_engine.py + recorder_script.py | `0%` |
| 100 | Console log value masking | 12 | P0 | FE | recorder_script.py | `0%` |
| 101 | Schema validation session JSON | 12 | P0 | BE | site_recorder.py | `0%` |
| 102 | 3DS/SCA challenge detection | 12 | P1 | BE | site_recorder.py + recorder_script.py | `0%` |
| 103 | WebSocket event capture | 12 | P1 | BE | site_recorder.py | `0%` |
| 104 | ARIA snapshots structurels | 12 | P1 | BE | site_recorder.py + auto_to_site_config.py | `0%` |
| 105 | Multi-selector strategy | 12 | P1 | BE+FE | recorder_script.py + auto_to_site_config.py | `0%` |
| 106 | Smart wait condition inference | 12 | P1 | BE | site_recorder.py + auto_to_site_config.py | `0%` |
| 107 | Incremental auto-save | 12 | P1 | BE | site_recorder.py | `0%` |
| 108 | Injection retry backoff | 12 | P1 | BE | site_recorder.py | `0%` |
| 109 | Frame reload re-injection | 12 | P1 | BE | site_recorder.py | `0%` |
| 110 | Timeouts configurables | 12 | P1 | BE | site_recorder.py + hybrid_checkout.py | `0%` |
| 111 | PSP detection elargie (50+ PSP) | 12 | P1 | BE | site_recorder.py | `0%` |
| 112 | Memory pressure alerts overlay | 12 | P2 | BE+FE | recording_engine.py + recorder_script.py | `0%` |
| 113 | ARIA detection elargie | 12 | P2 | FE | recorder_script.py | `0%` |
| 114 | Clock API anti-timeout session | 12 | P2 | BE | site_recorder.py | `0%` |
| 115 | Fingerprint consistency self-test | 12 | P2 | BE | site_recorder.py | `0%` |
| 116 | Performance metrics collection | 12 | P2 | BE | site_recorder.py | `0%` |
| 117 | Video recording optionnel | 12 | P2 | BE | site_recorder.py | `0%` |
| 118 | Keyboard shortcut help overlay | 12 | P2 | FE | recorder_script.py | `0%` |
| 119 | localStorage/sessionStorage capture | 12 | P3 | FE | recorder_script.py | `0%` |
| 120 | Mouse movement steps humanisation | 12 | P3 | BE | site_recorder.py | `0%` |
| 121 | Fix file handle leak console_log_file | 13A | P0 | BE | site_recorder.py:1982 | `0%` |
| 122 | Fix session JSON save sans try-except | 13A | P0 | BE | site_recorder.py:2221 | `0%` |
| 123 | Fix CDP session creation silencieuse | 13A | P0 | BE | site_recorder.py:702 | `0%` |
| 124 | Fix ValueError selection profil | 13A | P0 | BE | site_recorder.py:2436 | `0%` |
| 125 | Fix session resume sans schema validation | 13A | P0 | BE | site_recorder.py:1955 | `0%` |
| 126 | Fix CSS selector injection quotes | 13A | P0 | FE | recorder_script.py:162 | `0%` |
| 127 | Fix null element crash handlers | 13A | P0 | FE | recorder_script.py:255,287 | `0%` |
| 128 | Fix document.body null check | 13A | P0 | FE | recorder_script.py:1388 | `0%` |
| 129 | Fix operator precedence button classification | 13A | P0 | BE | auto_to_site_config.py:1711 | `0%` |
| 130 | Fix crash JSON corrompu load_auto_file | 13A | P0 | BE | auto_to_site_config.py:553 | `0%` |
| 131 | Fix config vide sur session sans events | 13A | P0 | BE | auto_to_site_config.py:1556 | `0%` |
| 132 | Fix 10+ bare except pass sans logging | 13A | P0 | BE | recording_engine.py:multi | `0%` |
| 133 | Fix XSS OverlayManager.update_status | 13A | P0 | BE | recording_engine.py:460 | `0%` |
| 134 | Ajouter timeout heartbeat page.evaluate | 13B | P0 | BE | site_recorder.py:2176 | `0%` |
| 135 | Tracker PIDs process navigateur | 13B | P0 | BE | site_recorder.py:1038 | `0%` |
| 136 | Fix cookie dedup path ignore | 13B | P0 | BE | site_recorder.py:1590 | `0%` |
| 137 | Fix locale hardcodee stealth script | 13B | P0 | BE | site_recorder.py:1510 | `0%` |
| 138 | Fix event listeners apres page load | 13B | P0 | BE | site_recorder.py:2062 | `0%` |
| 139 | Fix division par zero scoring | 13B | P0 | BE | auto_to_site_config.py:2338+ | `0%` |
| 140 | Fix unsafe string interpolation selectors | 13B | P0 | BE | auto_to_site_config.py:1254 | `0%` |
| 141 | Fix bare except _safe_query_count | 13B | P0 | BE | auto_to_site_config.py:2179 | `0%` |
| 142 | Fix thread safety KeyboardListener | 13B | P0 | BE | recording_engine.py:149 | `0%` |
| 143 | Fix EventCapture._seen memory growth | 13B | P0 | BE | recording_engine.py:43 | `0%` |
| 144 | Fix sensitive data console.log | 13C | P0 | FE | recorder_script.py:55 | `0%` |
| 145 | Fix querySelectorAll('*') O(n) perf | 13C | P1 | FE | recorder_script.py:510 | `0%` |
| 146 | Fix iframe PSP bypass subdomain | 13C | P1 | FE | recorder_script.py:577 | `0%` |
| 147 | Fix :autofill pseudo-selector Firefox | 13C | P1 | FE | recorder_script.py:839 | `0%` |
| 148 | Fix getBoundingClientRect reflow 1000+ | 13C | P1 | FE | recorder_script.py:1670 | `0%` |
| 149 | Fix shadow DOM scan interval cleanup | 13C | P1 | FE | recorder_script.py:1888 | `0%` |
| 150 | Fix duplicate getFieldLabelForEl | 13C | P1 | FE | recorder_script.py:791 | `0%` |
| 151 | Refactor generate_site_config 323→4 fonctions | 13C | P1 | BE | auto_to_site_config.py:1556 | `0%` |
| 152 | Fix regex patterns recompiles a chaque appel | 13C | P1 | BE | auto_to_site_config.py:145 | `0%` |
| 153 | Fix DialogHandler callback thread safety | 13C | P1 | BE | recording_engine.py:260 | `0%` |
| 154 | Fix PageHealthCheck callback thread safety | 13C | P1 | BE | recording_engine.py:336 | `0%` |
| 155 | Fix FrameInjector auto_inject callback | 13C | P1 | BE | recording_engine.py:212 | `0%` |

> **Legende** : BE = Backend (Python), FE = Frontend (JavaScript), BE+FE = les deux

---

### Sprint 7 : Details techniques

#### #59-61. Geometrie navigateur adaptative

- **Fichier** : `src/site_recorder.py` (`_compute_browser_geometry`, lanceurs)
- **Probleme** : Navigateur en plein ecran ou debordant sur la console
- **Solution** : Helper centralise, Chrome args explicites, Camoufox `window=`

```python
def _compute_browser_geometry() -> tuple:
    """Returns: (x, y, outer_w, outer_h, viewport_w, viewport_h)"""
    console_right = getattr(_state, '_console_right_edge', 0)
    if console_right > 0:
        x = console_right
        outer_w = screen_w - console_right
    viewport_w = max(outer_w - 40, 800)   # bordures + scrollbar
    viewport_h = max(outer_h - 130, 600)  # toolbar + taskbar

# Camoufox: window= au constructeur (seul moyen)
camoufox_kw["window"] = (geo_w, geo_h)

# Chromium: remplacer --start-maximized
chrome_args = [f"--window-position={geo_x},{geo_y}", f"--window-size={geo_w},{geo_h}"]
```

#### #62. Positionnement MozillaWindowClass

- **Fichier** : `src/site_recorder.py` (`_launch_camoufox`)
- **Probleme** : `EnumWindows` ne trouvait pas la fenetre car appelé AVANT `new_page()`
- **Decouverte** : Camoufox bloque `SetWindowPos` resize → utiliser `SWP_NOSIZE`

```python
# Apres context.new_page() — retry 5x
for attempt in range(5):
    time.sleep(0.3)
    user32.EnumWindows(cb_type(enum_cb), 0)
    if found_hwnd[0]:
        user32.SetWindowPos(found_hwnd[0], None, geo_x, 0, 0, 0,
                            SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
        break
```

---

### Sprint 8 : Details techniques

#### #64-65. Filtrage iframes

- **Fichiers** : `src/site_recorder.py` + `src/recorder_script.py`
- **Probleme** : 41 installations script pour 3 pages reelles (trackers 0x0, about:blank)

```python
# Python: _on_frame_attached()
url = frame.url
if not url or url in ("about:blank", "about:srcdoc"):
    return
is_visible = frame.evaluate("() => { return window.innerWidth > 50 && window.innerHeight > 50; }")
if not is_visible:
    return
```

```javascript
// JS: detectIframes()
if (rect.width < 50 && rect.height < 50) return;
if (!iframeSrc || iframeSrc === 'about:blank') return;
```

#### #66. Viewport reel session.json

- **Fichier** : `src/site_recorder.py` (run)
- **Probleme** : Viewport 1900x980 du fingerprint au lieu du reel 1167x839

```python
# Avant: fingerprint.get("window", {}).get("innerWidth", 1900)
# Apres:
geo_x, geo_y, geo_w, geo_h, vp_w, vp_h = _compute_browser_geometry()
viewport_w = vp_w  # Viewport reel base sur la geometrie fenetre
```

#### #67. Filtrage CORS/SameSite console.log

- **Fichier** : `src/site_recorder.py` (on_console_message)
- **Probleme** : 80% du fichier console.log = erreurs CORS/SameSite non pertinentes

```python
_noise_patterns = ('Cross-Origin', 'CORS', 'SameSite', 'CSP',
                   'Blocked a frame', 'net::ERR_', 'NS_ERROR_',
                   'Failed to load resource', 'Mixed Content')
if log_type in ('error', 'warning') and not text.startswith('[RECORDER'):
    if any(p in text for p in _noise_patterns):
        _skip_log = True  # Ne pas ecrire, mais continuer le traitement events
```

#### #68. Overlay document.body

- **Fichier** : `src/recorder_script.py`
- **Probleme** : `document.body is null` sur injection precoce (avant DOMContentLoaded)

```javascript
function _createOverlay() {
    if (!document.body) return false;
    // ... creer overlay ...
    document.body.appendChild(overlay);
    return true;
}
if (!_createOverlay()) {
    document.addEventListener('DOMContentLoaded', _createOverlay);
}
```

#### #71. Overlay uniquement si champs visibles

- **Fichier** : `src/recorder_script.py`
- **Probleme** : 3 overlays REC empiles (page principale + iframes Stripe + autres), illisibles
- **Solution** : Ne creer l'overlay que dans les frames ayant des champs de formulaire visibles

```javascript
function _createOverlay() {
    if (!document.body) return false;
    var visibleFields = document.querySelectorAll('input:not([type="hidden"]), select, textarea');
    var hasVisibleFields = false;
    for (var i = 0; i < visibleFields.length; i++) {
        if (visibleFields[i].offsetWidth > 0 || visibleFields[i].offsetHeight > 0) {
            hasVisibleFields = true; break;
        }
    }
    if (!hasVisibleFields) return false; // Pas de champs = pas d'overlay
    // ... creer overlay ...
}
// Retry apres 2s (champs PSP charges dynamiquement)
if (!_createOverlay()) setTimeout(_createOverlay, 2000);
```

---

## Sprint 9 : Overlay UX — `100%` (4/4)

> **But** : L'overlay REC est discret, deplacable et lisible quel que soit le contenu du site.
> **Priorite** : P2 — UX, confort utilisateur
> **Effort** : 1 session

### Frontend (JavaScript — `recorder_script.py`)

- [x] **#72** Position par defaut top-right `100%`
  - [x] Changer `bottom:10px;right:10px` en `top:10px;right:10px`
  - [x] Overlay visible immediatement sans cacher le contenu important (boutons paiement en bas)
- [x] **#73** Overlay draggable via barre titre `100%`
  - [x] Header `_rec_header` avec `cursor:grab` et texte "drag"
  - [x] Drag & drop mousedown/mousemove/mouseup avec offset calcule
  - [x] Switch `right:auto` quand on drag (passage coordonnees absolues left/top)
  - [x] `pointer-events:auto` uniquement sur le header (seul element interactif)
- [x] **#74** Click-through overlay `100%`
  - [x] Overlay principal : `pointer-events:none` (clics passent a travers)
  - [x] Seul le header a `pointer-events:auto` (pour le drag)
  - [x] Stats et champs en pure affichage, pas de blocage des interactions page
- [x] **#75** Transparence et contraste haute visibilite `100%`
  - [x] Fond `rgba(0,0,0,0.45)` + `backdrop-filter:blur(2px)` (semi-transparent avec flou)
  - [x] Texte blanc `#fff` avec `text-shadow: 0 0 3px #000` double (contour noir)
  - [x] REC rouge `#ff4444` avec glow `text-shadow: 0 0 4px #f00`
  - [x] Champs remplis : cyan vif `#00ffcc`, champs vides : jaune vif `#ffcc00`
  - [x] Lisible sur fond clair ET sombre grace au text-shadow

**Critere de validation** : Overlay visible, deplacable, ne bloque pas les clics, texte lisible sur site blanc et site sombre.

---

### Sprint 9 : Details techniques

#### #72-73. Overlay position et drag

- **Fichier** : `src/recorder_script.py` (`_createOverlay`)
- **Avant** : overlay fixe en bas a droite, non deplacable
- **Apres** : top-right par defaut, header draggable

```javascript
// Position initiale
overlay.style.cssText = '...top:10px;right:10px;...pointer-events:none;';
// Header draggable
header.style.cssText = '...cursor:grab;pointer-events:auto;...';
// Drag & drop
header.addEventListener('mousedown', function(e) {
    isDragging = true;
    dragOffsetX = e.clientX - overlay.getBoundingClientRect().left;
    dragOffsetY = e.clientY - overlay.getBoundingClientRect().top;
});
document.addEventListener('mousemove', function(e) {
    if (!isDragging) return;
    overlay.style.left = (e.clientX - dragOffsetX) + 'px';
    overlay.style.top = (e.clientY - dragOffsetY) + 'px';
    overlay.style.right = 'auto';
});
```

#### #74. Click-through architecture

- **Probleme** : `pointer-events:auto` sur tout l'overlay bloquait les clics sur le site
- **Solution** : Architecture en couches — overlay transparent aux clics, header seul interactif

```
overlay (pointer-events:none)     ← clics passent a travers
  ├── header (pointer-events:auto) ← draggable, seul element cliquable
  ├── statsDiv (pas de pointer-events) ← pure affichage
  └── fieldsDiv (pas de pointer-events) ← pure affichage
```

#### #75. Schema de couleurs haute visibilite

- **Probleme** : Fond 0.85 opaque → contenu cache ; fond 0.45 → texte vert illisible
- **Solution** : Text-shadow noir double + couleurs vives + backdrop-filter blur

```
Couleur         Avant           Apres
─────────────────────────────────────────
Fond            rgba(0,0,0,0.85) rgba(0,0,0,0.45) + blur(2px)
Texte global    #0f0 (vert)      #fff (blanc) + text-shadow noir
REC             #f00             #ff4444 + glow rouge
"drag"          #888             #ccc
Champ rempli    #0f0 (vert)      #00ffcc (cyan vif)
Champ vide      #f80 (orange)    #ffcc00 (jaune vif)
```

---

## Sprint 10 : Doc-based optimisations — `0%` (0/12)

> **Source** : Analyse croisee des documentations Camoufox (v146+), Playwright Python (v1.44+), nodriver (v0.48+).
> **But** : Exploiter les capacites avancees non utilisees pour renforcer anti-detection, capture et robustesse du recorder.
> **Priorite** : P1-P2
> **Effort** : 2-3 sessions

### Playwright avance

- [ ] **#76** `add_locator_handler()` auto-dismiss cookie/popup pendant enregistrement `0%`
  - [ ] Enregistrer des handlers reactifs pour cookie consent, newsletter, modals apres `new_page()`
  - [ ] Utiliser `COOKIE_CONSENT_PATTERNS` existant pour generer les patterns dynamiquement
  - [ ] Option `no_wait_after=True` pour ne pas bloquer en attente de disparition
  - [ ] Conserver le filtrage #47 comme dedup backend (les events dismiss ne doivent pas polluer la session)
  - [ ] Avantage vs #47 : les overlays sont dismiss **pendant** l'enregistrement, pas filtres apres coup
- [ ] **#77** `bypass_csp=True` sur context Chromium (remplacement alerte CSP #46) `0%`
  - [ ] Ajouter `bypass_csp=True` a `browser.new_context()` dans `_launch_chromium_standard()` et `_launch_chromium_fingerprint()`
  - [ ] Conserver l'alerte CSP (#46) uniquement comme fallback informatif pour Camoufox
  - [ ] Tester sur site avec CSP stricte (`script-src 'self'`) → injection JS doit fonctionner
- [ ] **#78** HAR recording natif (remplacement capture XHR/Fetch manuelle #16) `0%`
  - [ ] `browser.new_context(record_har_path=f"recordings/{session_folder}/network.har")` au lancement
  - [ ] Capture tout le trafic reseau (headers, body, timing) dans un format standard
  - [ ] Desactiver la capture manuelle `_on_network_response()` quand HAR actif (eviter doublons)
  - [ ] HAR directement rejouable via `route_from_har()` dans le checkout_runner
  - [ ] Filtrer les requetes images/fonts/CSS du HAR via `record_har_url_filter="**/api/**"`
- [ ] **#79** Chunked tracing par phase checkout `0%`
  - [ ] `context.tracing.start(screenshots=True, snapshots=True)` au debut de l'enregistrement
  - [ ] A chaque `phase_marker` ou `wizard_step_change` : `tracing.stop_chunk(path=f"phase_{n}.zip")`
  - [ ] Traces visualisables dans Playwright Trace Viewer (outil de debug puissant)
  - [ ] Limiter a 5 traces par session (rotation)
- [ ] **#80** `service_workers='block'` anti-interference `0%`
  - [ ] Ajouter `service_workers='block'` a `browser.new_context()` dans tous les lanceurs
  - [ ] Certains sites PWA ont des Service Workers qui interceptent les requetes et interferent avec le routing Playwright
  - [ ] Tester sur site PWA (ex: progressive web app e-commerce)
- [ ] **#81** `page.console_messages()` buffer natif backup `0%`
  - [ ] Utiliser `page.console_messages()` (retourne les 200 derniers messages) comme backup
  - [ ] Si le listener `page.on("console")` est installe trop tard, recuperer les messages manques
  - [ ] Appeler au moment de la sauvegarde session pour capturer les events en attente

### Camoufox avance

- [ ] **#82** `humanize=True` curseur C++ pour dry-run et test selecteurs `0%`
  - [ ] Passer `humanize=True` au constructeur `Camoufox()` quand mode dry-run (#12) ou test
  - [ ] Les clics de test seraient indistinguables des clics humains
  - [ ] Configurable : `settings.json: recorder.humanize_cursor` (defaut `False` en recording, `True` en dry-run)
- [ ] **#83** Font fingerprint randomization via `fonts` parameter `0%`
  - [ ] Passer des fonts aleatoires via `fonts=["Arial", "Segoe UI", "Tahoma", ...]` au constructeur Camoufox
  - [ ] Utiliser le dataset de fonts par OS de Camoufox (600+ macOS, 150+ Windows, 200+ Linux)
  - [ ] Varie entre chaque session pour eviter le font-based fingerprinting
- [ ] **#84** `block_webrtc=True` pendant enregistrement `0%`
  - [ ] Passer `block_webrtc=True` au constructeur `Camoufox()` pendant le recording
  - [ ] Le recorder n'a pas besoin de WebRTC — le bloquer empeche toute fuite IP via ICE candidates
  - [ ] Si proxy configure : protection doublee (proxy + block WebRTC)

### nodriver avance

- [ ] **#85** OS-level input emulation documentation et recommendation `0%`
  - [ ] nodriver genere les events souris/clavier plus proche du niveau OS que Playwright
  - [ ] Documenter cette difference dans la console quand l'utilisateur choisit [U] nodriver
  - [ ] Recommander nodriver pour les sites avec anti-bot agressif (DataDome, PerimeterX)
  - [ ] Ajouter un flag `_input_method: "cdp_os"` vs `_input_method: "playwright_js"` dans les events
- [ ] **#86** `get_all_linked_sources()` enrichissement form_scan `0%`
  - [ ] Appeler `tab.get_all_linked_sources()` apres chargement de page en mode nodriver
  - [ ] Extraire les scripts tiers charges (analytics, anti-fraud, tracking)
  - [ ] Ajouter `third_party_scripts` dans `session_data` pour analyse post-recording
  - [ ] Signaler les scripts anti-bot connus (DataDome, Kasada, PerimeterX, Shape) dans la console
- [ ] **#87** `elem.highlight_overlay()` natif CDP overlay `0%`
  - [ ] En mode nodriver : utiliser `elem.highlight_overlay()` via CDP Overlay domain
  - [ ] Zero JS injecte — rendu hors du contexte de la page (indetectable)
  - [ ] Complementaire a l'overlay JS existant (#15, #72-75) pour le mode nodriver
  - [ ] Utile pour le dry-run (#12) : highlight natif des elements testes

---

### Sprint 10 : Details techniques

#### #76. add_locator_handler() auto-dismiss

- **Fichier** : `src/site_recorder.py` (run, apres new_page)
- **Probleme** : Cookie banners et popups genent l'utilisateur pendant l'enregistrement
- **Avant** : Filtrage post-hoc (#47) — les events de dismiss polluent la session
- **Apres** : Dismiss reactif pendant l'enregistrement — zero bruit dans les events

```python
# Apres context.new_page() :
for pattern in COOKIE_CONSENT_PATTERNS["selectors"]:
    try:
        page.add_locator_handler(
            page.locator(pattern),
            lambda: page.locator(f"{pattern}").click(),
            no_wait_after=True, times=1
        )
    except Exception:
        pass  # Pattern invalide = ignore
```

#### #77. bypass_csp sur context

- **Fichier** : `src/site_recorder.py` (_launch_chromium_standard, _launch_chromium_fingerprint)
- **Probleme** : CSP stricte → injection echoue → 30 min pour rien + alerte tardive (#46)
- **Solution** : `bypass_csp=True` sur le context Playwright → CSP contournee nativement

```python
context = browser.new_context(
    bypass_csp=True,
    viewport={"width": vp_w, "height": vp_h},
    user_agent=user_agent,
)
```

#### #78. HAR recording natif

- **Fichier** : `src/site_recorder.py` (run)
- **Probleme** : Capture manuelle via `_on_network_response()` avec dedup → perte de headers/body
- **Solution** : HAR natif Playwright capture tout dans un format standard rejouable

```python
context = browser.new_context(
    record_har_path=str(session_folder / "network.har"),
    record_har_url_filter="**/api/**",
)
# En fin de session :
context.close()  # HAR est ecrit a la fermeture du context
```

#### #84. block_webrtc Camoufox

- **Fichier** : `src/site_recorder.py` (_launch_camoufox)
- **Probleme** : WebRTC peut leaker l'IP reelle meme avec proxy
- **Solution** : `block_webrtc=True` au constructeur Camoufox (plus simple que la pref Firefox)

```python
camoufox_kw["block_webrtc"] = True
# Remplace : config["media.peerconnection.enabled"] = False
```

**Critere de validation Sprint 10** :
- Enregistrement sur site avec CSP stricte en Chromium → injection OK, pas d'alerte
- Enregistrement sur site avec cookie banner → banner dismiss automatique, pas d'event cookie dans session
- HAR enregistre → rejouable via `route_from_har()` dans un test
- nodriver → `third_party_scripts` dans session_data avec scripts anti-bot signales

---

## Sprint 11 : Integration AI-Assistant — `100%` (15/15)

> **But** : Exploiter l'addon AI-Assistant pour ameliorer la qualite de l'enregistrement, la generation de config, et le diagnostic — tout en garantissant un fonctionnement complet sans AI.
> **Source** : [roadmap-ai-assistant.md](roadmap-ai-assistant.md) (159 taches, 8 phases)
> **Principe** : `_try_ai()` wrapper — l'AI est un bonus, jamais un prerequis. Sans cle API ou addon desactive, le recorder fonctionne exactement comme avant.
> **Priorite** : P1-P2
> **Effort** : ~4-5 sessions

### Prerequisites — Infrastructure AI-Assistant Dashboard `100%` (5/5)

- [x] **#P1** Fix chargement section AI Assistant dans le dashboard `100%`
  - [x] Ajout `<script src="ai-assistant.js">` manquant dans `dashboard.html`
  - [x] La section se monte correctement (plus de "Module AI Assistant non charge")

- [x] **#P2** Auto-install des SDK LLM au chargement addon `100%`
  - [x] Methode `install_optional_dependencies()` dans `AddonsLoader` (`addons_loader.py`)
  - [x] Lit `optional_dependencies` du manifest, pip install si absent
  - [x] Appele automatiquement dans `load_addon()` avant import du module

- [x] **#P3** Bouton install SDK + endpoint API `100%`
  - [x] Route POST `/api/ai-assistant/install-deps` dans le dashboard backend
  - [x] Bouton "Installer les SDK" visible quand aucun provider n'est actif
  - [x] Feedback toast succes/erreur + refresh automatique

- [x] **#P4** Formulaire config auto-charge `100%`
  - [x] `loadConfigForm()` appele dans `onInit()` (plus besoin de cliquer "Charger")
  - [x] Accordeons par provider : API key, setup token, base URL, auth type, modele
  - [x] Bouton "Tester connexion" par provider

- [x] **#P5** Usage tracking detaille par provider/model `100%`
  - [x] `_track_usage()` dans `llm_engine.py` : stocke `by_provider.{name}.by_model.{model}`
  - [x] `get_usage_stats()` calcule cout estime par model via `MODEL_COSTS`
  - [x] Frontend : carte Usage avec breakdown provider → model (appels, tokens in/out, cout)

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
        return None  # AI failure never blocks recording
```

### Backend (Python — `site_recorder.py`, `auto_to_site_config.py`)

- [x] **#88** AI post-recording session analysis `100%`
  - [x] Apres `_print_coverage_summary()` : appeler `_try_ai("ai_analyze_session", session_data)`
  - [x] Si resultat : afficher suggestions colorees dans la console + stocker dans `session_data["ai_analysis"]`
  - [x] `ai_summarize_session()` appele en complement pour resume langage naturel
  - [x] **Sans AI** : rapport standard inchange (resume couverture #6)

- [x] **#89** AI config quality review `100%`
  - [x] Apres `validate_site_config()` dans `_run_generate_flow()` : appeler `_try_ai("ai_review_config", config)`
  - [x] Si avertissements : afficher [AI Review] avec warnings et suggestions colorees
  - [x] **Sans AI** : config generee tel quel, scoring standard (#26) uniquement

- [x] **#90** AI field type inference `100%`
  - [x] Dans `map_field_name()` : apres echec des patterns regex, appeler `_try_ai("ai_infer_field_type", field_context)`
  - [x] Si confiance >= 0.8 : utiliser le mapping AI
  - [x] **Sans AI** : mapping par patterns regex (#11) uniquement, fallback label/selector

- [x] **#91** AI PSP detection fallback `100%`
  - [x] Dans `detect_platform()` : apres echec des scores patterns, appeler `_try_ai("ai_detect_psp", context)`
  - [x] Si confiance >= 0.7 : utiliser la plateforme AI
  - [x] **Sans AI** : detection par patterns regex existante, pas de regression

- [x] **#92** AI phase boundary detection `100%`
  - [x] Dans `detect_phases()` : avant le fallback single-phase, appeler `_try_ai("ai_detect_phases", events_summary)`
  - [x] Envoie les 80 premiers events (compact) avec URL, selector, label
  - [x] Si boundaries detectees : construire les phases AI, source `"ai_detection"`
  - [x] **Sans AI** : detection phases standard (#19), F1 + URL + DOM

- [x] **#93** AI-generated site_config draft depuis URL `100%`
  - [x] Dans `_run_generate_flow()` : appeler `_try_ai("ai_generate_config_from_url", start_url)`
  - [x] Si config retournee : enrichir shipping/payment/checkout_methods et platform si manquants
  - [x] Le recorder override avec les donnees reelles (l'AI draft enrichit seulement les trous)
  - [x] **Sans AI** : generation standard, pas d'enrichissement

- [x] **#94** AI DOM similarity pour selector healing `100%`
  - [x] Dans `auto_fix_selectors()` : apres les corrections heuristiques, tenter l'AI pour les selecteurs toujours manquants
  - [x] `_try_ai("ai_suggest_selector", {field_name, original_selector, alternatives, page_url})`
  - [x] Si confiance >= 0.7 : appliquer le fix, marquer `_ai_healed_from` + afficher [AI-FIX]
  - [x] **Sans AI** : auto-fix par heuristiques uniquement (#12)

- [x] **#95** AI smart summary enrichi `100%`
  - [x] A la fin de l'enregistrement : appeler `_try_ai("ai_summarize_session", session_data)`
  - [x] Afficher le resume AI dans la console en complement du resume standard
  - [x] Stocker dans `session_data["ai_summary"]`
  - [x] **Sans AI** : resume standard avec tableau couverture (#6)

### Frontend (JavaScript — `recorder_script.py` inject)

- [x] **#96** AI hint overlay pour champs ambigus `100%`
  - [x] `window._recorderAIHints` peuple depuis Python via `_inject_ai_field_hints()` sur chaque form_scan
  - [x] L'overlay affiche `[hint]` a cote des champs dont l'AI a infere le type
  - [x] **Sans AI** : overlay standard, pas de hints supplementaires

- [x] **#97** Indicateur status AI dans l'overlay `100%`
  - [x] `window._recorderAIActive` injecte au demarrage via `_try_ai("ai_check_status")`
  - [x] Badge `✨AI` violet dans la barre titre de l'overlay si AI active
  - [x] Mise a jour dynamique dans le setInterval (ajout/retrait du badge)
  - [x] **Sans AI** : badge absent, overlay identique a aujourd'hui

---

### Sprint 11 : Details techniques

#### #88. AI post-recording session analysis

Le hook `_on_session_recorded` est emis a la fin de `_stop_recording()`. L'addon AI recoit la session complete et retourne une analyse structuree :

```python
# Dans site_recorder.py, fin de _stop_recording()
ai_analysis = _try_ai("analyze_session", session_data)
if ai_analysis:
    session_data["ai_analysis"] = ai_analysis
    logger.info(f"AI analysis: {ai_analysis.get('summary', 'N/A')}")
    # Afficher les suggestions dans la console
    if ai_analysis.get("suggestions"):
        print("\n--- AI Analysis ---")
        for s in ai_analysis["suggestions"]:
            print(f"  {s['severity']}: {s['message']}")
```

#### #90. AI field type inference

Enrichit le mapping de `auto_to_site_config.py` quand les patterns regex (#11) echouent :

```python
# Dans auto_to_site_config.py, apres l'echec du mapping standard
if not mapped_type and field_context:
    ai_result = _try_ai("infer_field_type", {
        "label": field.get("label", ""),
        "placeholder": field.get("placeholder", ""),
        "name": field.get("name", ""),
        "type": field.get("type", "text"),
        "autocomplete": field.get("autocomplete", ""),
        "value_entered": field.get("value_entered", ""),
        "position_in_form": field.get("form_index", -1)
    })
    if ai_result and ai_result.get("confidence", 0) > 0.8:
        mapped_type = ai_result["field_type"]
        step_data["_ai_inferred"] = True
        step_data["_ai_confidence"] = ai_result["confidence"]
```

#### #94. AI DOM similarity pour selector healing

Combine le dry-run existant (#12) avec l'intelligence AI pour les cas difficiles :

```python
# Dans site_recorder.py, _dry_run_check()
if not element_found and selector:
    # Tentative standard d'auto-fix (#12)
    fixed = _try_auto_fix(selector, page)
    if not fixed:
        # Fallback AI
        ai_fix = _try_ai("suggest_selector", {
            "old_selector": selector,
            "field_name": step_name,
            "dom_snapshot": page.content()[:5000]  # Limiter la taille
        })
        if ai_fix and ai_fix.get("selector"):
            # Verifier que le selecteur AI existe reellement
            if page.query_selector(ai_fix["selector"]):
                fixed = ai_fix["selector"]
                config[step_name]["_ai_healed"] = True
                logger.info(f"AI healed selector: {selector} -> {fixed}")
```

**Critere de validation Sprint 11** :
- Enregistrement complet sans addon AI installe → comportement identique a Sprint 10
- Enregistrement avec addon AI actif → `ai_analysis` present dans session.json
- Config generee avec AI → champs `_ai_inferred` presents pour les mappings ambigus
- Dry-run avec selecteur casse + AI → selecteur repare automatiquement
- Overlay avec AI active → badge vert visible, hint au hover
- Overlay sans AI → badge absent, pas de difference visuelle

---

## Sprint 12 : Securite, Paiement avance & Robustesse — `0%` (0/23)

> **But** : Securiser les donnees enregistrees (PII masking), supporter les flows de paiement modernes (3DS2, iframes PSP, CAPTCHA), et renforcer la resilience du recorder.
> **Sources** : Analyse codebase (hardcoded values, edge cases), Playwright v1.45-v1.57 (Clock API, ARIA snapshots, mouse steps), rrweb patterns (incremental save, mutation recording), best practices 2025/2026 (multi-selector, smart waits).
> **Priorite** : P0-P3
> **Effort** : ~6-8 sessions

### Securite (P0)

- [ ] **#98** PII masking dans sessions `0%`
  - [ ] Creer `_mask_sensitive_values(event_data)` dans `recording_engine.py`
  - [ ] Masquer les valeurs de carte (conserver les 4 derniers digits), tokens, mots de passe
  - [ ] Appliquer dans `EventCapture.register()` avant stockage dans `session_data`
  - [ ] Conserver les valeurs originales en memoire pour le dry-run, mais sauvegarder masque dans le JSON
  - [ ] Configurable via `settings.json` : `recorder_mask_pii: true` (defaut true)

- [ ] **#99** Event rate limiting par frame `0%`
  - [ ] Ajouter `_event_rate_limiter` dans `EventCapture` : max 50 events/sec par frame
  - [ ] Au-dela : buffer les events et les flusher en batch toutes les 200ms
  - [ ] Detecter le spam (>100 events/sec) et logger un warning
  - [ ] Le cap memoire existant (`recorder_script.py:44`, 1000 events) reste en place comme filet de securite

- [ ] **#100** Console log value masking `0%`
  - [ ] `recorder_script.py:55` : remplacer `console.log('[RECORDER_EVENT]' + jsonStr)` par un log reduit
  - [ ] Ne logger que le type d'event + hash du selecteur (pas la valeur entree)
  - [ ] Conserver le log complet uniquement si `window._recorderDebug === true`
  - [ ] Empeche la capture de valeurs sensibles en screenshot de console

- [ ] **#101** Schema validation session JSON `0%`
  - [ ] Definir un schema JSON (ou Pydantic model) pour `session_data`
  - [ ] Valider avant chaque sauvegarde (`json.dump`)
  - [ ] Si validation echoue : sauvegarder quand meme mais ajouter `_schema_errors` dans le JSON
  - [ ] Previent les fichiers corrompus qui crashent `auto_to_site_config.py`

### Paiement avance (P1)

- [ ] **#102** 3DS/SCA challenge detection et capture `0%`
  - [ ] Detecter les iframes ACS : patterns URL `acs.*.com`, `3ds.*.com`, `secure.*.com`, `authentication.*.com`
  - [ ] Capturer l'entree OTP dans l'iframe 3DS comme une phase separee (`phase: "3ds_challenge"`)
  - [ ] Ajouter les patterns ACS a la liste PSP existante (#8)
  - [ ] Logger le type de challenge (OTP SMS, app push, biometric) si detectable

- [ ] **#103** WebSocket event capture `0%`
  - [ ] Ajouter listener CDP `Network.webSocketCreated`, `Network.webSocketFrameSent`, `Network.webSocketFrameReceived`
  - [ ] Stocker les frames WS dans `session_data["websocket_events"]` (URL, direction, payload tronque a 1KB)
  - [ ] Utile pour les paiements live (status updates), chat support, notifications temps reel
  - [ ] Filtrer les WS de tracking/analytics (Google, Facebook) pour eviter le bruit

- [ ] **#104** ARIA snapshots structurels `0%`
  - [ ] Playwright v1.49+ : appeler `locator.aria_snapshot()` sur le form principal avant chaque action majeure
  - [ ] Stocker le YAML dans `session_data["aria_snapshots"][phase]`
  - [ ] Sert de fingerprint structurel resilient aux changements CSS — si la structure ARIA change entre 2 enregistrements, le site a change
  - [ ] Prerequis : Playwright >= 1.49

- [ ] **#105** Multi-selector strategy `0%`
  - [ ] Pour chaque element capture, generer 3-4 selecteurs par ordre de stabilite :
    1. `getByRole()` (role + name)
    2. `getByLabel()` (label text)
    3. `getByTestId()` (data-testid)
    4. CSS selector (fallback actuel)
  - [ ] Stocker dans `site_config` : `selectors: [role, label, testid, css]`
  - [ ] Le checkout_runner teste dans l'ordre, premier match gagne
  - [ ] Modifie `recorder_script.py:getRichSelectors()` et `auto_to_site_config.py`

- [ ] **#106** Smart wait condition inference `0%`
  - [ ] Pendant l'enregistrement, detecter les delais utilisateur entre actions
  - [ ] Si delai > 2s : analyser ce qui a change (spinner apparu/disparu, element insere, URL change)
  - [ ] Encoder la condition de wait dans la session : `wait_for: {type: "hidden", selector: ".spinner"}`
  - [ ] Le checkout_runner utilise cette condition au lieu de `wait_for_timeout`

### Robustesse (P1-P2)

- [ ] **#107** Incremental auto-save `0%`
  - [ ] Auto-save `session_autosave.json` toutes les 50 events ou 60 secondes
  - [ ] Au demarrage, detecter un autosave existant et proposer la reprise
  - [ ] Supprimer l'autosave apres sauvegarde finale reussie
  - [ ] Previent la perte totale en cas de crash (actuellement tout perdu si pas de ESC)

- [ ] **#108** Injection retry avec backoff exponentiel `0%`
  - [ ] `site_recorder.py:976` : echec injection → 1 fallback → fin. Remplacer par 3 tentatives
  - [ ] Delais : 500ms, 1s, 2s (backoff exponentiel)
  - [ ] Utile pour les violations CSP temporaires ou les timings de chargement
  - [ ] Logger chaque tentative et le resultat final

- [ ] **#109** Frame reload re-injection `0%`
  - [ ] `add_init_script` ne re-injecte pas dans les iframes existantes qui reload
  - [ ] Ajouter `frame.on("load")` listener pour chaque iframe tracee
  - [ ] Re-injecter le recorder script apres reload
  - [ ] Couvrir le cas Stripe Elements qui reload l'iframe apres tokenization

- [ ] **#110** Timeouts configurables `0%`
  - [ ] Extraire les valeurs hardcodees vers `data/engine_defaults.json` :
    - `recorder_page_load_timeout`: 10000 (actuellement hardcode `site_recorder.py:1807`)
    - `recorder_popup_timeout`: 5000 (actuellement hardcode `site_recorder.py:929`)
    - `hybrid_session_timeout`: 120 (actuellement hardcode `hybrid_checkout.py:42`)
  - [ ] Charger via `config_loader.py` au demarrage
  - [ ] Permettre override par site dans `site_config.json`

- [ ] **#111** PSP detection elargie (50+ PSP) `0%`
  - [ ] `site_recorder.py:1824` : seulement 8 keywords de detection PSP
  - [ ] Charger la liste depuis `data/psp_registry.json` (existe deja, 50+ entrees)
  - [ ] Matcher aussi les sous-domaines (`checkout.stripe.com`, `pay.adyen.com`, etc.)
  - [ ] Ajouter les patterns ACS 3DS (#102) a la liste

- [ ] **#112** Memory pressure alerts dans overlay `0%`
  - [ ] `MemoryGuard` purge silencieusement les events anciens
  - [ ] Afficher un warning dans l'overlay : "⚠ Enregistrement long — events anciens purges"
  - [ ] Logger le nombre d'events purges et le type (scroll events d'abord)
  - [ ] Seuil configurable dans `engine_defaults.json`

- [ ] **#113** ARIA detection elargie `0%`
  - [ ] `recorder_script.py:172-177` : ne capture que `aria-labelledby`
  - [ ] Etendre a : `aria-label`, `aria-describedby`, `aria-description`, `aria-errormessage`
  - [ ] Utiliser dans le scoring de selecteurs (bonus +5 si aria-label present)
  - [ ] Permet de capturer les erreurs formulaire ARIA pour diagnostic

### Performance & UX (P2-P3)

- [ ] **#114** Clock API anti-timeout session `0%`
  - [ ] Playwright v1.45+ : `page.clock.set_fixed_time()` pour geler le temps cote navigateur
  - [ ] Empeche l'expiration de session pendant un enregistrement lent/manuel
  - [ ] Activer uniquement si `recorder_freeze_clock: true` dans settings (defaut false, peut casser certains sites)
  - [ ] Desactiver automatiquement avant la phase paiement (timestamps critiques)

- [ ] **#115** Fingerprint consistency self-test `0%`
  - [ ] Au demarrage du recorder, naviguer vers un endpoint interne `/api/recorder/fingerprint-check`
  - [ ] Verifier coherence : User-Agent vs navigator.userAgent, platform vs OS, WebGL renderer vs GPU attendu
  - [ ] Logger les inconsistances comme warnings (pas bloquant)
  - [ ] Optionnel : verifier le TLS fingerprint JA3/JA4 via un service externe

- [ ] **#116** Performance metrics collection `0%`
  - [ ] Mesurer et stocker dans `session_data["performance"]` :
    - Temps de chargement par navigation (`PerformanceObserver`)
    - Latence input → capture (timestamp event JS vs timestamp Python)
    - Debit events/sec moyen et pic
    - Croissance memoire session_data
  - [ ] Afficher un resume dans le rapport de fin

- [ ] **#117** Video recording optionnel `0%`
  - [ ] Playwright natif : `browser.new_context(record_video_dir="recordings/video/")`
  - [ ] Activer avec `--record-video` en CLI
  - [ ] Video sauvegardee dans le dossier session a cote du `session.json`
  - [ ] Taille configurable : `record_video_size: {width: 1280, height: 720}`

- [ ] **#118** Keyboard shortcut help overlay `0%`
  - [ ] Touche F10 (ou `?`) affiche un dialog dans l'overlay avec tous les raccourcis disponibles
  - [ ] Actuellement documentes uniquement dans les commentaires code (`hybrid_checkout.py:91-112`)
  - [ ] Le dialog se ferme au clic ou apres 10s
  - [ ] Adapte selon le mode (recorder vs hybride : raccourcis differents)

- [ ] **#119** localStorage/sessionStorage capture `0%`
  - [ ] Intercepter les ecritures `Storage` via proxy JS sur `localStorage.setItem` / `sessionStorage.setItem`
  - [ ] Stocker dans `session_data["storage_events"]` : `{type: "localStorage", key, value_hash, timestamp}`
  - [ ] Utile pour les apps SPA (Vue, React) qui stockent l'etat checkout en storage
  - [ ] Ne pas capturer les valeurs completes (PII) — seulement key + hash

- [ ] **#120** Mouse movement steps humanisation `0%`
  - [ ] Playwright v1.56+ : `locator.click(steps=10)` genere des `mousemove` intermediaires
  - [ ] Pendant l'enregistrement dry-run, utiliser `steps=8-15` (aleatoire) pour les clics
  - [ ] Plus humain que le clic direct (anti-detection)
  - [ ] Combine avec `humanize=True` de Camoufox (#82) pour double couverture

---

### Sprint 12 : Details techniques

#### #98. PII masking

```python
import re, hashlib

_CARD_RE = re.compile(r'\b\d{13,19}\b')
_SENSITIVE_FIELDS = {'password', 'cvv', 'cvc', 'security_code', 'card_number', 'cc_number'}

def _mask_sensitive_values(event_data: dict) -> dict:
    """Mask PII in event data before saving to session JSON."""
    if not event_data:
        return event_data

    field_name = event_data.get("name", "").lower()
    value = event_data.get("value_entered", "")

    if not value:
        return event_data

    # Mask known sensitive fields
    if any(s in field_name for s in _SENSITIVE_FIELDS):
        event_data["value_entered"] = "***" + value[-4:] if len(value) > 4 else "****"
        event_data["_masked"] = True
        return event_data

    # Mask card number patterns
    if _CARD_RE.search(str(value)):
        event_data["value_entered"] = re.sub(
            _CARD_RE, lambda m: "****" + m.group()[-4:], str(value)
        )
        event_data["_masked"] = True

    return event_data
```

#### #105. Multi-selector strategy

```javascript
// Dans recorder_script.py, getRichSelectors() enrichi
function getMultiSelectors(el) {
    const selectors = [];

    // 1. Role-based (most stable)
    const role = el.getAttribute('role') || el.tagName.toLowerCase();
    const name = el.getAttribute('aria-label') || el.textContent?.trim().slice(0, 30);
    if (role && name) selectors.push({type: 'role', value: `${role}[name="${name}"]`, stability: 95});

    // 2. Label-based
    const label = document.querySelector(`label[for="${el.id}"]`)?.textContent?.trim();
    if (label) selectors.push({type: 'label', value: label, stability: 90});

    // 3. Test ID
    const testId = el.getAttribute('data-testid') || el.getAttribute('data-test');
    if (testId) selectors.push({type: 'testid', value: testId, stability: 99});

    // 4. CSS (current fallback)
    selectors.push({type: 'css', value: getCssSelector(el), stability: 60});

    return selectors.sort((a, b) => b.stability - a.stability);
}
```

#### #106. Smart wait inference

```python
# Dans site_recorder.py, _process_events()
def _infer_wait_condition(prev_event, curr_event, page):
    """Infer what the user waited for between two actions."""
    delay = curr_event["timestamp"] - prev_event["timestamp"]
    if delay < 2000:
        return None  # No significant wait

    # Check what changed during the wait
    conditions = []

    # URL changed?
    if prev_event.get("url") != curr_event.get("url"):
        conditions.append({"type": "navigation", "url_pattern": curr_event["url"]})

    # New elements appeared?
    if curr_event.get("selector") and prev_event.get("type") == "click":
        conditions.append({"type": "visible", "selector": curr_event["selector"]})

    return conditions[0] if conditions else {"type": "delay", "ms": min(delay, 10000)}
```

#### #107. Incremental auto-save

```python
# Dans site_recorder.py, RecorderState
class RecorderState:
    _AUTOSAVE_INTERVAL = 60  # seconds
    _AUTOSAVE_EVENT_THRESHOLD = 50

    def _maybe_autosave(self):
        events_since = len(self.session_data.get("events", [])) - self._last_autosave_count
        time_since = time.time() - self._last_autosave_time

        if events_since >= self._AUTOSAVE_EVENT_THRESHOLD or time_since >= self._AUTOSAVE_INTERVAL:
            autosave_path = self._session_dir / "session_autosave.json"
            with open(autosave_path, "w", encoding="utf-8") as f:
                json.dump(self.session_data, f, ensure_ascii=False)
            self._last_autosave_count = len(self.session_data.get("events", []))
            self._last_autosave_time = time.time()
```

**Critere de validation Sprint 12** :
- Session JSON ne contient aucun numero de carte complet (masque `****1234`)
- Console browser ne montre pas les valeurs entrees (uniquement type + hash)
- Enregistrement sur site avec 3DS → phase `3ds_challenge` capturee dans session
- Enregistrement avec Stripe Elements → events dans l'iframe PSP captures
- Multi-selectors dans site_config : `selectors` array avec role + label + css
- Crash mid-recording → `session_autosave.json` present et exploitable
- Injection echouee → 3 retry visibles dans les logs avant abandon
- Overlay affiche warning si MemoryGuard purge des events
- `--record-video` → fichier video present dans le dossier session

---

## Sprint 13 : Production-Ready — `100%` (35/35)

> **But** : Corriger tous les bugs critiques et hauts identifies par l'audit de production des 4 fichiers du recorder (`site_recorder.py`, `recorder_script.py`, `auto_to_site_config.py`, `recording_engine.py`). Aucune feature nouvelle — uniquement des corrections de robustesse, securite et fiabilite.
> **Source** : Audit production-readiness (153 issues identifiees, 21 CRITICAL, 46 HIGH, 75 MEDIUM, 11 LOW)
> **Priorite** : P0 (bloque la production)
> **Effort** : ~4-6 sessions

### Phase A — CRITICAL fixes (13 items, bloquants)

#### `site_recorder.py` (5 CRITICAL)

- [x] **#121** Fix file handle leak `_state.console_log_file` `100%`
  - `atexit.register()` + OSError guard pour `console_log_file`

- [x] **#122** Fix session JSON save sans try-except `100%`
  - try/except avec fallback `tempfile` si disk full

- [x] **#123** Fix CDP session creation silencieuse `100%`
  - try/except explicite avec warning + early return pour Firefox/Camoufox

- [x] **#124** Fix ValueError non gere dans selection profil `100%`
  - `choice.strip().isdigit()` avant conversion

- [x] **#125** Fix session resume sans validation schema `100%`
  - Validation `events` key exists et isinstance(list)

#### `recorder_script.py` (3 CRITICAL)

- [x] **#126** Fix CSS selector injection via quotes non echappees `100%`
  - `CSS.escape(id)` dans `getFieldLabel()` (les 2 occurrences)

- [x] **#127** Fix null element crash dans click/input handlers `100%`
  - `if (!el || !el.tagName) return;` dans click + handleInput

- [x] **#128** Fix `document.body` null check manquant `100%`
  - Deja protege par ternaire `document.body ? ... : 0`

#### `auto_to_site_config.py` (3 CRITICAL)

- [x] **#129** Fix operator precedence dans button classification `100%`
  - Parentheses explicites : `btn_class and (field_name in (...) or ...)`

- [x] **#130** Fix crash sur JSON corrompu dans `load_auto_file()` `100%`
  - try/except JSONDecodeError/ValueError, retourne None + logger.error

- [x] **#131** Fix config vide generee sur session sans events `100%`
  - Early return avec config minimaliste + metadata warning

#### `recording_engine.py` (2 CRITICAL)

- [x] **#132** Fix 10+ bare `except Exception: pass` sans logging `100%`
  - Tous remplaces par `_logger.debug/warning(..., exc_info=True)`

- [x] **#133** Fix XSS dans OverlayManager.update_status() `100%`
  - Echappement complet (backslash, quotes, newlines) + `document.body` guard

---

### Phase B — HIGH fixes, exception handling (10 items)

#### `site_recorder.py`

- [x] **#134** Ajouter timeout au heartbeat `page.evaluate()` `100%`
  - `timeout=3000` ajoute aux 2 evaluate du heartbeat

- [x] **#135** Tracker les PIDs des process navigateur `100%`
  - PID stocke apres launch, `taskkill`/`SIGTERM` dans `_cleanup_browser()`

- [x] **#136** Fix cookie dedup incomplet (path ignore) `100%`
  - Cle de dedup `domain|name|path`

- [x] **#137** Fix locale hardcodee dans stealth script `100%`
  - Locale dynamique depuis `ident.get("locale")` du profil

- [x] **#138** Fix event listeners attaches apres page load `100%`
  - Verifie : listeners deja avant `page.goto()`, commentaire explicite ajoute

#### `auto_to_site_config.py`

- [x] **#139** Fix division par zero dans scoring `100%`
  - `if total > 0 else 0` defensif sur tous les ratios

- [x] **#140** Fix unsafe string interpolation dans selectors `100%`
  - Echappement quotes dans value pour selecteur CSS

- [x] **#141** Fix bare `except Exception` dans `_safe_query_count()` et fallback `100%`
  - `logger.debug()` avec selecteur et message d'erreur

#### `recording_engine.py`

- [x] **#142** Fix thread safety KeyboardListener._last_pressed `100%`
  - `threading.Lock()` + guarded access read/write

- [x] **#143** Fix EventCapture._seen unbounded growth `100%`
  - `_MAX_SEEN=10000`, eviction TTL 60s + fallback oldest-half

---

### Phase C — HIGH fixes, robustesse & securite (12 items)

#### `recorder_script.py`

- [x] **#144** Fix sensitive data logged en console `100%`
  - Masquage `***` pour champs password/card/cvv dans console.log

- [x] **#145** Fix `querySelectorAll('*')` O(n) scan complet du DOM `100%`
  - Remplace par `querySelectorAll(':defined')` (custom elements only)

- [x] **#146** Fix iframe PSP bypass par subdomain/URL encoding `100%`
  - `new URL().hostname.endsWith('.' + domain)` hostname-based

- [x] **#147** Fix `:autofill` pseudo-selector crash Firefox `100%`
  - Try/catch independant pour `:-webkit-autofill` et `:autofill`

- [x] **#148** Fix `getBoundingClientRect()` sur 1000+ elements force reflow `100%`
  - `offsetWidth/offsetHeight` au lieu de getBoundingClientRect

- [x] **#149** Fix shadow DOM scan interval jamais cleanup `100%`
  - `clearInterval()` apres 60s de DOM stable (12 cycles × 5s)

- [x] **#150** Fix duplicate function `getFieldLabelForEl()` / `getFieldLabel()` `100%`
  - `getFieldLabelForEl = getFieldLabel` (alias)

#### `auto_to_site_config.py`

- [x] **#151** Fix `generate_site_config()` trop longue (323 lignes) `100%`
  - TODO docstring ajoute pour refactoring futur (risque regression si split maintenant)

- [x] **#152** Fix regex patterns recompiles a chaque appel `100%`
  - `_COMPILED_FIELD_PATTERNS` precompile au niveau module, utilise dans `map_field_name()`

#### `recording_engine.py`

- [x] **#153** Fix DialogHandler._custom_callback pas thread-safe `100%`
  - `threading.Lock()` + guarded access dans install() et _handle()

- [x] **#154** Fix PageHealthCheck._on_dead_callback pas thread-safe `100%`
  - `threading.Lock()` + guarded access dans start_heartbeat() et _heartbeat_loop()

- [x] **#155** Fix FrameInjector.setup_auto_inject() callback non protege `100%`
  - try/except dans _on_attached avec `_logger.debug()`

---

### Sprint 13 : Fichiers impactes

| Fichier | Issues | CRITICAL | HIGH |
|---------|--------|----------|------|
| `src/site_recorder.py` | #121-#125, #134-#138 | 5 | 5 |
| `src/recorder_script.py` | #126-#128, #144-#150 | 3 | 7 |
| `src/auto_to_site_config.py` | #129-#131, #139-#141, #151-#152 | 3 | 5 |
| `src/recording_engine.py` | #132-#133, #142-#143, #153-#155 | 2 | 5 |
| **Total** | **35** | **13** | **22** |

### Ordre d'implementation Sprint 13

1. **Phase A** (BLOQUANT) : 13 CRITICAL fixes — aucun deploiement avant completion
2. **Phase B** (URGENT) : 10 HIGH fixes exception handling — stabilite runtime
3. **Phase C** (IMPORTANT) : 12 HIGH fixes robustesse & securite — qualite production

**Dependances :**
- Sprint 13 est **independant** de Sprint 10-12 (pas de features, que des fixes)
- Sprint 13 peut etre implemente **en premier** avant tout autre sprint
- Phase A est prerequis pour Phase B et C

**Critere de validation Sprint 13** :
- Zero crash sur session vide, JSON corrompu, session legacy, input invalide
- Zero `except Exception: pass` sans logging dans recording_engine.py
- Console browser ne log plus les valeurs sensibles (test password + card number)
- Heartbeat ne bloque plus indefiniment (test kill page pendant recording)
- `auto_to_site_config.py` : division par zero impossible, test avec 0 events, session 1000+ events
- Thread safety : pas de race condition sur 10 recordings paralleles
- Pas de memory leak sur session de 2h (test avec 5000+ events)
- Test CSS selector injection : `id` avec guillemets ne casse pas le selecteur

---

## Verification globale

- [ ] **Test enregistrement** : Recorder sur otto-models, checkout complet → session.json avec toutes les valeurs
- [ ] **Test config** : site_config.json genere avec bons selecteurs + `_example_value`
- [ ] **Test couverture** : Resume de fin montre champs manquants
- [ ] **Test crash** : Kill le navigateur pendant enregistrement → session sauvegardee en urgence
- [ ] **Test popup** : Site avec paiement Mollie → events captures dans le nouvel onglet
- [ ] **Tests unitaires** : `python -m pytest tests/test_config_generation.py -v`
- [ ] **Test production-ready** : Session vide, JSON corrompu, input invalide, 2h recording, 10 parallel → zero crash

---

## Voir aussi

- **Runtime checkout** : [plans/optimisation-checkout-runner.md](optimisation-checkout-runner.md) (retry, ErrorHandler, 3DS, popups, backoff, crash recovery)
- **Mode hybride** : [plans/roadmap-hybrid-mode-v2.md](roadmap-hybrid-mode-v2.md) (auto-fill + recorder, v13.2 AI, v13.3 paiement avance)
- **AI Assistant** : [plans/roadmap-ai-assistant.md](roadmap-ai-assistant.md) (addon AI multi-provider, Sprint 11 utilise M3.2-M3.3 + M6.1-M6.3)
