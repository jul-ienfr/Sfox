# Plan d'optimisation du Checkout Runner - Fiabilite Runtime

## Contexte

Apres audit complet de `checkout_runner.py`, `injection_engine.py`, `checkout_phases.py` et `checkout/error_handler.py`, voici les lacunes critiques identifiees et les optimisations proposees pour la fiabilite du pipeline d'execution.

---

## Constat : ce qui fonctionne deja

- Fallback selecteurs : primaire -> selector_alt -> iframe search (bien fait)
- ErrorHandler framework : classification timeout/not_found/network/fatal (excellent mais pas integre partout)
- Navigation retry : 3 tentatives configurables avec reload fallback
- Anti-bot : Cloudflare FlareSolverr, reCAPTCHA audio, Turnstile 2captcha
- Detection phases : polling avec reload smart si selecteurs critiques absents
- Filtrage popups email : modals/newsletters/Klaviyo detectes et evites
- Session timeout : 600s max configurable
- Speed profiles : timeouts configurables par profil

---

## Resilience Runtime (#1-15)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 1 | Field-level retry effectif | CRITIQUE | `injection_engine.py` | `max_field_retries=3` existe mais n'est PAS UTILISE. Implanter une boucle retry reelle autour de fill_field |
| 2 | Integration ErrorHandler dans fill_field | CRITIQUE | `injection_engine.py` | Le framework ErrorHandler est excellent mais les decisions d'erreur sont hardcodees au lieu d'utiliser la matrice |
| 3 | Detection et handling 3DS | CRITIQUE | `injection_engine.py`, `checkout/phases/payment.py` | TODO dans le code. Detecter redirect 3DS, attendre iframe OTP, saisir code si possible |
| 4 | Handling popups/onglets paiement | CRITIQUE | `checkout_runner.py` | `page.expect_popup()` autour des boutons paiement. Gerer switch vers nouvel onglet et retour |
| 5 | Wait navigation apres payment submit | HAUTE | `injection_engine.py` | Ajouter `page.expect_navigation()` apres soumission paiement. Attendre confirmation ou redirect |
| 6 | Exponential backoff sur retries | HAUTE | `checkout_runner.py` | Remplacer delai fixe 2s par backoff exponentiel : 1s, 2s, 4s, 8s (cap 30s) |
| 7 | Detection page crash/blank | HAUTE | `checkout_runner.py` | Heartbeat page : `page.evaluate("1+1")` periodique. Si echoue -> relancer navigateur + reprendre |
| 8 | Circuit breaker pattern | MOYENNE | `checkout_runner.py` | Apres N erreurs consecutives sur le meme site : suspendre, alerter, eviter de boucler inutilement |
| 9 | Detection erreur HTTP specifique | MOYENNE | `checkout_runner.py`, `site_recorder.py` | Distinguer 403 (bloque), 429 (rate limit), 500 (serveur), 502 (proxy). Adapter la strategie de retry |
| 10 | OTP/SMS confirmation handler | MOYENNE | `injection_engine.py` | Hook addon pour recevoir code SMS (via API email/SMS), saisir automatiquement dans le champ OTP |
| 11 | Timeouts adaptatifs | MOYENNE | `injection_engine.py` | Mesurer les temps de reponse reels du site. Si page lente (>3s), augmenter les timeouts automatiquement |
| 12 | Recovery apres crash navigateur | MOYENNE | `checkout_runner.py` | Detecter process crash, sauvegarder etat, relancer navigateur avec cookies, reprendre a la derniere phase |
| 13 | Validation pre-checkout | HAUTE | `checkout_runner.py` | Avant le vrai run : verifier que le produit est en stock, les selecteurs principaux existent, la session est valide |
| 14 | Post-checkout verification | HAUTE | `checkout_runner.py` | Apres le dernier clic paiement : detecter page confirmation vs page erreur. Parser numero de commande si possible |
| 15 | Fallback navigateur automatique | FAIBLE | `checkout_runner.py` | Si Camoufox echoue (crash, detection), basculer sur Chromium-FP. Si aussi echoue, tenter Chromium standard |
| 16 | Auto-healing selecteurs runtime | CRITIQUE | `injection_engine.py` | Si primaire echoue, tester selector_alt auto, logger la substitution, proposer mise a jour config |

---

## Details des optimisations

---

### 1. Field-level retry effectif

- **Fichier** : `src/injection_engine.py` (~ligne 2040, fonction `fill_field`)
- **Impact** : CRITIQUE - c'est la lacune la plus importante

Actuellement `max_field_retries = 3` est lu depuis la config mais JAMAIS utilise.
Implementer :
```python
for retry in range(max_field_retries):
    try:
        el = find_element_with_fallback(page, selector, selector_alt)
        if el:
            result = inject_value(el, value, interaction_type)
            if result.success:
                break
    except (SelectorNotFound, ElementNotVisible) as e:
        if retry < max_field_retries - 1:
            logger.write("RETRY", f"{field_name}: tentative {retry+2}/{max_field_retries}", "YELLOW")
            time.sleep(0.5 * (retry + 1))  # Backoff lineaire
            page.wait_for_load_state("domcontentloaded", timeout=3000)
        else:
            error_handler.handle(e, field_name, phase_name)
```

---

### 2. Integration ErrorHandler dans fill_field

- **Fichier** : `src/injection_engine.py`
- **Impact** : CRITIQUE - le framework existe mais n'est pas utilise

Le module `src/checkout/error_handler.py` a une excellente matrice de decisions :
- timeout -> RETRY 1x puis SKIP
- not_found -> SKIP (si optionnel)
- iframe -> RETRY 3x puis STOP
- network -> RETRY 3x puis STOP
- fatal -> STOP

Mais `fill_field()` gere les erreurs avec des if/else ad-hoc au lieu d'appeler `error_handler.handle()`.
Refactorer pour que chaque erreur passe par ErrorHandler.

---

### 3. Detection et handling 3DS

- **Fichiers** : `src/injection_engine.py`, `src/checkout/phases/payment.py`
- **Impact** : CRITIQUE - beaucoup de paiements echouent a cause de 3DS

Detection :
- Apres soumission du formulaire de paiement, surveiller :
  - Nouvelle iframe apparue (`MutationObserver` ou polling)
  - URL contenant `3ds`, `secure`, `authenticate`, `challenge`
  - Redirect vers domaine PSP (Stripe, Adyen, etc.)

Handling :
```python
# Apres clic bouton paiement
page.wait_for_timeout(2000)

# Chercher iframe 3DS
tds_selectors = [
    "iframe[src*='3ds']", "iframe[src*='secure']",
    "iframe[src*='challenge']", "iframe[src*='authenticate']",
    "#challengeFrame", ".cardinal-modal iframe",
    "[data-testid='3ds-iframe']"
]
for sel in tds_selectors:
    frame = page.frame_locator(sel)
    if frame:
        # Detecter le type de challenge
        # - OTP input -> attendre saisie manuelle ou addon SMS
        # - Bouton "Continuer" -> cliquer
        # - Abandon -> timeout configurable
        break
```

---

### 4. Handling popups/onglets paiement

- **Fichier** : `src/checkout_runner.py`
- **Impact** : CRITIQUE - PayPal, certaines banques ouvrent un nouvel onglet

```python
# Avant clic bouton paiement
with page.expect_popup(timeout=15000) as popup_info:
    page.click(payment_button_selector)

popup_page = popup_info.value
# Interagir dans le popup (login PayPal, validation banque)
# ...
# Attendre fermeture du popup et retour sur la page principale
popup_page.wait_for_event("close", timeout=120000)
# Verifier la page principale
page.wait_for_load_state("networkidle", timeout=15000)
```

---

### 5. Wait navigation apres payment submit

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE

Apres le clic sur le bouton de paiement final :
```python
# Combiner wait_for_navigation + wait_for_selector
try:
    with page.expect_navigation(timeout=30000, wait_until="domcontentloaded"):
        page.click(submit_selector)
except TimeoutError:
    pass  # Pas de navigation = SPA, verifier le DOM

# Chercher la page de confirmation
confirmation_selectors = config.get("execution_settings", {}).get(
    "final_phase_wait", {}
).get("confirmation_selectors", [])

for sel in confirmation_selectors:
    if element_exists_fast(page, sel):
        return CheckoutResult.SUCCESS
```

---

### 6. Exponential backoff sur retries

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - evite le rate limiting

```python
def retry_with_backoff(func, max_attempts=3, base_delay=1.0, max_delay=30.0):
    for attempt in range(max_attempts):
        try:
            return func()
        except (TimeoutError, NetworkError) as e:
            if attempt < max_attempts - 1:
                delay = min(base_delay * (2 ** attempt), max_delay)
                # Ajouter jitter pour eviter thundering herd
                delay += random.uniform(0, delay * 0.3)
                logger.write("RETRY", f"Tentative {attempt+2}/{max_attempts} dans {delay:.1f}s", "YELLOW")
                time.sleep(delay)
            else:
                raise
```

---

### 7. Detection page crash/blank

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE

```python
def check_page_alive(page, timeout_ms=3000):
    """Verifie que la page repond. Retourne False si crash/blank."""
    try:
        result = page.evaluate("() => document.readyState", timeout=timeout_ms)
        if result not in ("complete", "interactive", "loading"):
            return False
        # Verifier que le body n'est pas vide (page blanche)
        body_length = page.evaluate("() => (document.body?.innerHTML || '').length", timeout=timeout_ms)
        return body_length > 100
    except Exception:
        return False
```

Appeler periodiquement dans la boucle de checkout. Si False : sauvegarder cookies, relancer navigateur, naviguer a la derniere URL connue.

---

### 8. Circuit breaker pattern

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE

```python
class CircuitBreaker:
    def __init__(self, failure_threshold=5, reset_timeout=300):
        self.failures = 0
        self.threshold = failure_threshold
        self.reset_timeout = reset_timeout
        self.last_failure = 0
        self.state = "CLOSED"  # CLOSED -> OPEN -> HALF_OPEN

    def record_failure(self):
        self.failures += 1
        self.last_failure = time.time()
        if self.failures >= self.threshold:
            self.state = "OPEN"
            logger.write("CIRCUIT", f"OPEN apres {self.failures} echecs consecutifs", "RED")

    def can_proceed(self):
        if self.state == "CLOSED":
            return True
        if self.state == "OPEN" and time.time() - self.last_failure > self.reset_timeout:
            self.state = "HALF_OPEN"
            return True  # Tenter une fois
        return False
```

---

### 9. Detection erreur HTTP specifique

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE

```python
page.on("response", lambda response: handle_http_response(response))

def handle_http_response(response):
    status = response.status
    url = response.url
    if status == 403:
        logger.write("BLOCK", f"403 Forbidden: {url[:60]} - probablement bloque", "RED")
    elif status == 429:
        retry_after = response.headers.get("retry-after", "60")
        logger.write("RATE", f"429 Rate limited: attendre {retry_after}s", "YELLOW")
    elif status >= 500:
        logger.write("ERROR", f"{status} Server error: {url[:60]}", "RED")
```

---

### 10. OTP/SMS confirmation handler

- **Fichier** : `src/injection_engine.py`, hook addon
- **Impact** : MOYENNE

Interface addon :
```python
# Hook: attendre un code OTP (3DS, verification email, SMS)
def wait_for_otp(timeout_seconds=120):
    """
    Strategies possibles :
    1. Email API (Gmail, Outlook) -> parser le code
    2. SMS API (Twilio, provider) -> recevoir le code
    3. Mode supervise -> demander a l'utilisateur
    4. TOTP -> generer depuis secret
    """
    # Fallback: mode supervise (afficher prompt terminal)
    code = input(f"[OTP] Entrez le code recu (timeout {timeout_seconds}s) : ")
    return code
```

---

### 11. Timeouts adaptatifs

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE

```python
class AdaptiveTimeouts:
    def __init__(self, base_timeout_ms=5000):
        self.base = base_timeout_ms
        self.measurements = []

    def record_response_time(self, duration_ms):
        self.measurements.append(duration_ms)
        # Garder les 20 dernieres mesures
        self.measurements = self.measurements[-20:]

    def get_timeout(self):
        if not self.measurements:
            return self.base
        avg = sum(self.measurements) / len(self.measurements)
        p95 = sorted(self.measurements)[int(len(self.measurements) * 0.95)]
        # Timeout = P95 + 50% marge, minimum = base
        return max(self.base, int(p95 * 1.5))
```

---

### 12. Recovery apres crash navigateur

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE

```python
class CheckoutState:
    """Sauvegarde l'etat du checkout pour recovery."""
    def __init__(self):
        self.current_phase = 0
        self.completed_fields = []
        self.cookies = []
        self.last_url = ""
        self.cart_confirmed = False

    def save(self, path):
        with open(path, 'w') as f:
            json.dump(self.__dict__, f)

    def load(self, path):
        with open(path) as f:
            self.__dict__.update(json.load(f))
```

Si crash detecte :
1. Sauvegarder CheckoutState
2. Fermer/relancer navigateur
3. Charger cookies
4. Naviguer a `last_url`
5. Reprendre a `current_phase` en sautant `completed_fields`

---

### 13. Validation pre-checkout

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - evite de gaspiller du temps sur un checkout voue a l'echec

Avant de lancer le checkout :
1. Ouvrir le site headless, verifier que la page charge (pas 403/429/500)
2. Naviguer vers l'URL produit, verifier que le bouton "ajouter au panier" existe
3. Verifier que les 5 premiers selecteurs de la config existent dans le DOM
4. Si >30% de selecteurs manquants : avertir et demander confirmation

```python
def pre_checkout_validation(page, config):
    results = {"ok": 0, "missing": 0, "errors": []}
    for name, sel_config in config.get("selectors", {}).items():
        selector = sel_config.get("selector", "")
        if element_exists_fast(page, selector):
            results["ok"] += 1
        else:
            # Tester les alternatives
            found_alt = False
            for alt in sel_config.get("selector_alt", []):
                if element_exists_fast(page, alt):
                    results["ok"] += 1
                    found_alt = True
                    break
            if not found_alt:
                results["missing"] += 1
                results["errors"].append(name)
    return results
```

---

### 14. Post-checkout verification

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - confirmer que la commande est passee

Apres le dernier clic :
```python
def verify_checkout_success(page, config):
    """Verifie si le checkout a reussi."""
    confirmation_selectors = config.get("execution_settings", {}).get(
        "final_phase_wait", {}
    ).get("confirmation_selectors", [])

    # 1. Chercher un selecteur de confirmation
    for sel in confirmation_selectors:
        if element_exists_fast(page, sel):
            return {"status": "SUCCESS", "confirmation_element": sel}

    # 2. Chercher un numero de commande dans la page
    order_patterns = [
        r'(order|commande|confirmation)[\s:#]*(\d{4,})',
        r'(ref|reference)[\s:#]*([A-Z0-9-]{6,})',
    ]
    page_text = page.text_content("body")[:5000]
    for pattern in order_patterns:
        match = re.search(pattern, page_text, re.IGNORECASE)
        if match:
            return {"status": "SUCCESS", "order_id": match.group(2)}

    # 3. Chercher des erreurs
    error_patterns = ["declined", "refused", "echec", "erreur", "failed"]
    for pattern in error_patterns:
        if pattern in page_text.lower():
            return {"status": "FAILED", "reason": pattern}

    return {"status": "UNKNOWN"}
```

---

### 15. Fallback navigateur automatique

- **Fichier** : `src/checkout_runner.py`
- **Impact** : FAIBLE

Si le navigateur principal echoue (crash, detection anti-bot) :
1. Tenter Camoufox (recommande)
2. Si echec -> Chromium-FP (anti-detection)
3. Si echec -> Chromium standard (capture fiable)

```python
BROWSER_FALLBACK_ORDER = ["camoufox", "chromium-fp", "chromium"]

for browser_type in BROWSER_FALLBACK_ORDER:
    try:
        result = run_checkout(browser_type, config)
        if result.status == "SUCCESS":
            return result
    except BrowserCrashError:
        logger.write("FALLBACK", f"{browser_type} crash, essai suivant", "YELLOW")
        continue
```

---

### 16. Auto-healing selecteurs runtime

- **Fichier** : `src/injection_engine.py`
- **Impact** : CRITIQUE - resilience au runtime

Si `page.query_selector(selector)` echoue :
1. Tester chaque `selector_alt` dans l'ordre
2. Si un alt fonctionne : l'utiliser et logger `[HEAL] {field}: {selector} -> {alt}`
3. En fin de run : proposer de mettre a jour la config avec les substitutions
4. Metriques : compteur de healings par config pour detecter la degradation

---

## Performance & Vitesse d'injection (#17-19)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 17 | Recherche parallele dans les iframes | HAUTE | `injection_engine.py` | `find_element()` cherche sequentiellement dans chaque iframe. Paralleliser avec threads/asyncio, timeout individuel par iframe (800ms) |
| 18 | Prefetch selecteurs phase N+1 | MOYENNE | `injection_engine.py` | Pendant remplissage phase N, pre-verifier en background que les selecteurs de phase N+1 existent dans le DOM |
| 19 | Cache elements trouves par phase | MOYENNE | `injection_engine.py` | Memoriser l'index de l'iframe ou un element a ete trouve pour eviter de re-scanner toutes les iframes |

---

### 17. Recherche parallele dans les iframes

- **Fichier** : `src/injection_engine.py` (~ligne 1267, fonction `find_element`)
- **Impact** : HAUTE - reduction du temps de recherche de 3-5x sur les sites avec beaucoup d'iframes

Actuellement `find_element()` cherche dans la page principale puis dans chaque iframe sequentiellement. Si le site a 5+ iframes (Stripe, analytics, tracking), chaque recherche d'element est lente.

```python
import concurrent.futures

def find_element_parallel(page, selector, timeout_ms=1500, iframe_timeout_ms=800):
    """Cherche un element dans la page et toutes les iframes en parallele."""
    # 1. Chercher dans la page principale (prioritaire)
    main_result = page.query_selector(selector)
    if main_result and main_result.is_visible():
        return main_result

    # 2. Chercher dans toutes les iframes en parallele
    frames = page.frames[1:]  # Exclure le main frame
    if not frames:
        return None

    def search_frame(frame):
        try:
            locator = frame.locator(selector)
            if locator.count() > 0 and locator.first.is_visible(timeout=iframe_timeout_ms):
                return locator.first
        except Exception:
            pass
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(frames), 5)) as executor:
        futures = {executor.submit(search_frame, f): f for f in frames}
        for future in concurrent.futures.as_completed(futures, timeout=timeout_ms / 1000):
            result = future.result()
            if result:
                return result

    return None
```

---

### 18. Prefetch selecteurs phase N+1

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - anticipe les problemes

Pendant le remplissage de la phase courante, lancer un check en background :
```python
import threading

def prefetch_next_phase(page, next_phase_selectors, results_dict):
    """Verifie en background que les selecteurs de la phase suivante existent."""
    for name, sel_config in next_phase_selectors.items():
        selector = sel_config.get("selector", "")
        try:
            exists = page.query_selector(selector) is not None
            results_dict[name] = {"found": exists, "selector": selector}
            if not exists:
                # Tester les alternatives
                for alt in sel_config.get("selector_alt", []):
                    if page.query_selector(alt):
                        results_dict[name] = {"found": True, "selector": alt, "healed": True}
                        break
        except Exception:
            results_dict[name] = {"found": False, "error": True}

# Usage dans run_injection()
prefetch_results = {}
prefetch_thread = threading.Thread(
    target=prefetch_next_phase,
    args=(page, phases[current_phase + 1]["selectors"], prefetch_results)
)
prefetch_thread.start()
# ... remplir phase courante ...
prefetch_thread.join(timeout=5)
if prefetch_results:
    missing = [n for n, r in prefetch_results.items() if not r["found"]]
    if missing:
        logger.write("PREFETCH", f"Phase {current_phase+2}: {len(missing)} selecteurs manquants", "YELLOW")
```

---

### 19. Cache elements trouves par phase

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - evite les recherches repetitives

```python
class FrameCache:
    """Memorise dans quelle iframe un selecteur a ete trouve."""
    def __init__(self):
        self._cache = {}  # selector -> frame_index

    def get_frame_hint(self, selector):
        return self._cache.get(selector)

    def record(self, selector, frame_index):
        self._cache[selector] = frame_index

    def invalidate_phase(self):
        """Vider le cache quand on change de phase (le DOM peut avoir change)."""
        self._cache.clear()

# Usage dans find_element()
hint = frame_cache.get_frame_hint(selector)
if hint is not None:
    # Essayer d'abord dans l'iframe memorisee
    frame = page.frames[hint]
    result = frame.query_selector(selector)
    if result and result.is_visible():
        return result
# Sinon recherche normale...
```

---

## Qualite des donnees injectees (#20-22)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 20 | Validation pre-injection des valeurs | HAUTE | `injection_engine.py` | Valider email/phone/zip/carte avant injection pour eviter les rejets serveur |
| 21 | Formatage adaptatif par pays | MOYENNE | `injection_engine.py`, `checkout_runner.py` | Adapter le format telephone/zip au pays selectionne dans le formulaire |
| 22 | Nettoyage champs pre-remplis | HAUTE | `injection_engine.py` | Detecter et vider les champs deja remplis (autofill) avant injection |

---

### 20. Validation pre-injection des valeurs

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - evite d'envoyer un formulaire avec des donnees invalides

Avant d'injecter une valeur dans un champ, valider qu'elle correspond au type attendu :

```python
import re

VALIDATORS = {
    "email": lambda v: bool(re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', v)),
    "phone": lambda v: bool(re.match(r'^[\+]?[\d\s\-\(\)]{7,20}$', v)),
    "zip_code": lambda v: bool(re.match(r'^[\w\s\-]{3,10}$', v)),
    "card_number": lambda v: luhn_check(v.replace(" ", "")),
    "card_expiry": lambda v: bool(re.match(r'^\d{2}\s?/\s?\d{2,4}$', v)),
    "card_cvc": lambda v: bool(re.match(r'^\d{3,4}$', v)),
}

def luhn_check(number):
    """Algorithme de Luhn pour valider un numero de carte."""
    digits = [int(d) for d in number if d.isdigit()]
    if len(digits) < 13:
        return False
    checksum = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        checksum += d
    return checksum % 10 == 0

def validate_before_injection(field_name, value, field_type=None):
    """Valide une valeur avant injection. Retourne (ok, message)."""
    # Detecter le type via le nom du champ si pas specifie
    if not field_type:
        for vtype, validator in VALIDATORS.items():
            if vtype in field_name.lower():
                field_type = vtype
                break
    if field_type and field_type in VALIDATORS:
        if not VALIDATORS[field_type](value):
            return False, f"Valeur invalide pour {field_type}: '{value[:20]}...'"
    return True, ""
```

---

### 21. Formatage adaptatif par pays

- **Fichier** : `src/injection_engine.py`, `src/checkout_runner.py`
- **Impact** : MOYENNE - evite les rejets de format par le site

Le telephone et le code postal doivent etre formates selon le pays du formulaire :

```python
PHONE_FORMATS = {
    "FR": {"prefix": "+33", "length": 10, "format": lambda p: f"+33{p[-9:]}"},
    "US": {"prefix": "+1", "length": 10, "format": lambda p: f"+1{p[-10:]}"},
    "UK": {"prefix": "+44", "length": 11, "format": lambda p: f"+44{p[-10:]}"},
    "DE": {"prefix": "+49", "length": 11, "format": lambda p: f"+49{p[-10:]}"},
    "TR": {"prefix": "+90", "length": 10, "format": lambda p: f"+90{p[-10:]}"},
}

ZIP_FORMATS = {
    "FR": r'^\d{5}$',
    "US": r'^\d{5}(-\d{4})?$',
    "UK": r'^[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}$',
    "DE": r'^\d{5}$',
    "CA": r'^[A-Z]\d[A-Z]\s?\d[A-Z]\d$',
}

def format_phone_for_country(phone, country_code):
    """Formate un numero de telephone selon le pays."""
    fmt = PHONE_FORMATS.get(country_code)
    if fmt:
        digits = re.sub(r'[^\d]', '', phone)
        return fmt["format"](digits)
    return phone

def detect_selected_country(page):
    """Detecte le pays selectionne dans le formulaire."""
    country_selectors = [
        "select[name*='country']", "select[name*='pays']",
        "select[id*='country']", "[data-field='country']",
    ]
    for sel in country_selectors:
        el = page.query_selector(sel)
        if el:
            value = el.evaluate("el => el.value")
            if value:
                return value.upper()[:2]
    return None
```

---

### 22. Nettoyage champs pre-remplis

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - autofill navigateur ou session precedente

Certains sites pre-remplissent des champs. Si on injecte par-dessus, la valeur peut etre concatenee ou ignoree.

```python
def clear_field_before_injection(page, element, expected_value):
    """Vide un champ s'il contient deja une valeur differente."""
    current_value = element.evaluate("el => el.value || el.textContent || ''")
    if current_value and current_value.strip() != expected_value.strip():
        logger.write("CLEAR", f"Champ pre-rempli: '{current_value[:30]}' -> nettoyage", "YELLOW")
        # Methode 1 : triple-click + Delete (le plus fiable)
        element.click(click_count=3)
        page.keyboard.press("Delete")
        page.wait_for_timeout(100)
        # Verifier
        new_value = element.evaluate("el => el.value || ''")
        if new_value:
            # Methode 2 : Ctrl+A + Delete
            element.click()
            page.keyboard.press("Control+a")
            page.keyboard.press("Delete")
            page.wait_for_timeout(100)
    return True

def verify_after_injection(element, expected_value):
    """Verifie que la valeur injectee est bien celle attendue."""
    actual = element.evaluate("el => el.value || ''")
    if actual.strip() != expected_value.strip():
        logger.write("WARN", f"Valeur injectee incorrecte: attendu '{expected_value[:20]}', obtenu '{actual[:20]}'", "RED")
        return False
    return True
```

---

## Gestion des flux de paiement complexes (#23-25)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 23 | Strategie par PSP | CRITIQUE | `injection_engine.py` | Handler specifique par PSP (Stripe/Adyen/PayPal/Mollie/Square/Braintree) avec timeouts et methodes adaptes |
| 24 | Gestion tokens paiement | MOYENNE | `checkout_runner.py` | Detecter tokens de session expirables, re-generer si necessaire |
| 25 | Detection redirections PSP | HAUTE | `checkout_runner.py` | Surveiller `framenavigated` pour detecter redirect vers page hosted PSP et attendre le retour |

---

### 23. Strategie par PSP (Payment Service Provider)

- **Fichier** : `src/injection_engine.py`
- **Impact** : CRITIQUE - chaque PSP a ses particularites

Chaque PSP gere les iframes et le paiement differemment. Le `detected_psp` du recorder (deja capture) doit piloter la strategie d'injection :

```python
PSP_STRATEGIES = {
    "stripe": {
        "iframe_pattern": "__privateStripeFrame",
        "fields_separate": True,  # card, expiry, cvc dans des iframes distinctes
        "submit_method": "token",  # Stripe cree un token cote client
        "timeout_ms": 5000,
        "wait_after_submit_ms": 3000,
    },
    "adyen": {
        "iframe_pattern": "adyen-checkout",
        "fields_separate": False,  # iframe unique
        "shadow_dom": True,  # champs dans shadow DOM
        "submit_method": "redirect",
        "timeout_ms": 8000,
        "wait_after_submit_ms": 5000,
    },
    "paypal": {
        "type": "popup",  # ouvre un nouvel onglet
        "popup_timeout_ms": 120000,
        "requires_login": True,
        "submit_method": "redirect_back",
    },
    "mollie": {
        "type": "redirect",  # redirect vers page hosted Mollie
        "redirect_timeout_ms": 60000,
        "submit_method": "hosted_page",
    },
    "square": {
        "iframe_pattern": "sq-payment-form",
        "fields_separate": False,
        "submit_method": "nonce",
        "timeout_ms": 6000,
    },
    "braintree": {
        "iframe_pattern": "braintree-hosted-field",
        "fields_separate": True,  # comme Stripe
        "submit_method": "nonce",
        "timeout_ms": 6000,
    },
}

def get_psp_strategy(config):
    """Recupere la strategie PSP depuis la config ou la detection."""
    psp = config.get("payment_methods", [{}])[0].get("psp", "").lower()
    if not psp:
        psp = config.get("_detected_psp", "").lower()
    return PSP_STRATEGIES.get(psp, {})

def inject_payment_with_strategy(page, config, payment_data, strategy):
    """Injecte les donnees de paiement selon la strategie PSP."""
    psp_type = strategy.get("type", "iframe")

    if psp_type == "popup":
        # PayPal et similaires : gerer le popup
        return handle_payment_popup(page, config, payment_data, strategy)
    elif psp_type == "redirect":
        # Mollie et similaires : attendre la redirect et interagir
        return handle_payment_redirect(page, config, payment_data, strategy)
    else:
        # Stripe, Adyen, etc. : injection dans iframe(s)
        timeout = strategy.get("timeout_ms", DEFAULT_TIMEOUT_MS)
        if strategy.get("fields_separate"):
            return inject_separate_iframe_fields(page, payment_data, strategy, timeout)
        else:
            return inject_single_iframe_fields(page, payment_data, strategy, timeout)
```

---

### 24. Gestion tokens paiement

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - sessions longues

Certains sites utilisent des tokens de session qui expirent :

```python
def check_payment_token_validity(page):
    """Verifie si les tokens de paiement sont encore valides."""
    # Chercher les input hidden de token
    token_selectors = [
        "input[name*='payment_token']", "input[name*='session_token']",
        "input[name*='csrf']", "input[name*='nonce']",
        "[data-token]", "[data-payment-session]",
    ]
    for sel in token_selectors:
        el = page.query_selector(sel)
        if el:
            value = el.evaluate("el => el.value || el.getAttribute('data-token') || ''")
            if not value or value == "expired":
                logger.write("TOKEN", f"Token expire detecte: {sel}", "YELLOW")
                return False
    return True

def refresh_payment_session(page, config):
    """Regenere les tokens en rechargeant la section paiement."""
    # Option 1 : re-selectionner la methode de paiement
    payment_method_sel = config.get("selectors", {}).get("payment_method", {}).get("selector")
    if payment_method_sel:
        page.click(payment_method_sel)
        page.wait_for_timeout(2000)
    # Option 2 : reload partiel via bouton "modifier"
    # Option 3 : reload complet de la page (dernier recours)
```

---

### 25. Detection redirections PSP

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - gerer les PSP hosted (Mollie, Adyen HPP, etc.)

Apres soumission du paiement, certains PSP redirigent vers une page hosted :

```python
class PSPRedirectWatcher:
    """Surveille les redirections vers des domaines PSP."""

    PSP_DOMAINS = [
        "stripe.com", "checkout.stripe.com",
        "adyen.com", "checkoutshopper-live.adyen.com",
        "mollie.com", "checkout.mollie.com",
        "paypal.com", "sandbox.paypal.com",
        "pay.google.com", "apple.com/apple-pay",
        "securepay.", "3ds.", "secure.",
    ]

    def __init__(self, page, logger):
        self.page = page
        self.logger = logger
        self.redirected_to_psp = False
        self.psp_domain = None
        self.merchant_domain = None
        self._setup_listener()

    def _setup_listener(self):
        self.merchant_domain = urlparse(self.page.url).netloc
        self.page.on("framenavigated", self._on_navigate)

    def _on_navigate(self, frame):
        if frame != self.page.main_frame:
            return
        current_domain = urlparse(frame.url).netloc
        for psp in self.PSP_DOMAINS:
            if psp in current_domain:
                self.redirected_to_psp = True
                self.psp_domain = current_domain
                self.logger.write("PSP", f"Redirect vers {current_domain}", "CYAN")
                return
        # Retour sur le merchant ?
        if self.redirected_to_psp and self.merchant_domain in current_domain:
            self.logger.write("PSP", f"Retour sur {current_domain}", "GREEN")
            self.redirected_to_psp = False

    def wait_for_return(self, timeout_ms=120000):
        """Attend le retour sur le domaine merchant apres redirect PSP."""
        if not self.redirected_to_psp:
            return True
        self.logger.write("PSP", f"Attente retour depuis {self.psp_domain}...", "CYAN")
        try:
            self.page.wait_for_function(
                f"() => window.location.hostname.includes('{self.merchant_domain}')",
                timeout=timeout_ms
            )
            return True
        except TimeoutError:
            self.logger.write("PSP", "Timeout attente retour merchant", "RED")
            return False
```

---

## Anti-detection & Stealth pendant le checkout (#26-28)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 26 | Throttling intelligent des actions | HAUTE | `injection_engine.py` | Variation aleatoire +/-30% sur chaque delai, micro-pauses, vitesse realiste |
| 27 | Detection blocage anti-bot mid-checkout | HAUTE | `checkout_runner.py` | Surveiller apparition de CAPTCHA/overlay inattendu pendant le checkout |
| 28 | Cookie consent mid-checkout | MOYENNE | `checkout_runner.py` | Detecter et fermer les bandeaux cookies qui re-apparaissent apres navigation |

---

### 26. Throttling intelligent des actions

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - un checkout trop rapide est suspect

Les speed profiles actuels definissent des delais fixes. Ajouter une couche de variation realiste :

```python
import random

class HumanizedTiming:
    """Ajoute une variation humaine aux delais d'action."""

    def __init__(self, speed_profile="moyen"):
        self.base_multiplier = {"rapide": 0.7, "moyen": 1.0, "lent": 1.5}.get(speed_profile, 1.0)

    def wait(self, base_ms, variation_pct=0.3):
        """Attente avec variation aleatoire."""
        adjusted = base_ms * self.base_multiplier
        jitter = adjusted * random.uniform(-variation_pct, variation_pct)
        return max(50, adjusted + jitter)

    def inter_field_pause(self):
        """Pause entre deux champs (simule le regard qui cherche)."""
        return random.uniform(200, 800) * self.base_multiplier

    def inter_phase_pause(self):
        """Pause entre deux phases (simule la lecture/reflexion)."""
        return random.uniform(1500, 4000) * self.base_multiplier

    def thinking_pause(self):
        """Micro-pause aleatoire mid-saisie (simule l'hesitation)."""
        if random.random() < 0.15:  # 15% de chance
            return random.uniform(500, 2000)
        return 0

    def should_scroll_before_fill(self):
        """Simule un scroll naturel vers le champ (humain scrolle avant de cliquer)."""
        return random.random() < 0.6  # 60% de chance
```

---

### 27. Detection blocage anti-bot mid-checkout

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - les anti-bots peuvent apparaitre a n'importe quel moment

Surveiller en continu pendant le checkout :

```python
ANTIBOT_SELECTORS = [
    # Cloudflare
    "#cf-challenge-running", "#challenge-stage", ".cf-turnstile",
    # hCaptcha
    "[data-hcaptcha-widget-id]", ".h-captcha",
    # reCAPTCHA
    ".g-recaptcha", "[data-sitekey]", "#recaptcha",
    # DataDome
    "[src*='datadome']", "#datadome",
    # PerimeterX
    "#px-captcha", "[data-px-captcha]",
    # Generic
    ".bot-detection", ".captcha-container", "[aria-label*='captcha']",
]

def check_antibot_challenge(page):
    """Verifie si un challenge anti-bot est apparu pendant le checkout."""
    for sel in ANTIBOT_SELECTORS:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                return {"detected": True, "type": sel, "selector": sel}
        except Exception:
            continue
    return {"detected": False}

# Appeler entre chaque champ/phase :
def inject_with_antibot_check(page, field_name, value, config):
    challenge = check_antibot_challenge(page)
    if challenge["detected"]:
        logger.write("ANTIBOT", f"Challenge detecte: {challenge['type']}", "RED")
        # Tenter de resoudre via les handlers existants
        solved = _check_and_handle_challenge(page, config)
        if not solved:
            logger.write("ANTIBOT", "Challenge non resolu, passage en mode supervise", "RED")
            # Attendre intervention manuelle
            page.wait_for_timeout(30000)
    # Continuer l'injection...
```

---

### 28. Cookie consent mid-checkout

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - les bandeaux cookies masquent les selecteurs

Certains sites re-affichent le bandeau cookies apres navigation entre pages :

```python
COOKIE_CONSENT_SELECTORS = {
    # OneTrust
    "onetrust": {"banner": "#onetrust-banner-sdk", "accept": "#onetrust-accept-btn-handler"},
    # CookieBot
    "cookiebot": {"banner": "#CybotCookiebotDialog", "accept": "#CybotCookiebotDialogBodyLevelButtonLevelOptinAllowAll"},
    # Didomi
    "didomi": {"banner": "#didomi-popup", "accept": "#didomi-notice-agree-button"},
    # Axeptio
    "axeptio": {"banner": ".axeptio_widget", "accept": "[data-accept-all]"},
    # Generic
    "generic": {"banner": "[class*='cookie-banner']", "accept": "[class*='cookie-accept'], [class*='accept-all']"},
}

def dismiss_cookie_consent(page, logger):
    """Detecte et ferme les bandeaux cookies."""
    for provider, selectors in COOKIE_CONSENT_SELECTORS.items():
        banner = page.query_selector(selectors["banner"])
        if banner and banner.is_visible():
            accept_btn = page.query_selector(selectors["accept"])
            if accept_btn and accept_btn.is_visible():
                logger.write("COOKIE", f"Bandeau {provider} detecte, fermeture", "CYAN")
                page.wait_for_timeout(random.randint(300, 800))  # Delai humain
                accept_btn.click()
                page.wait_for_timeout(500)
                return True
    return False

# Appeler AVANT de chercher les selecteurs d'une phase :
def before_phase(page, phase_config, logger):
    dismiss_cookie_consent(page, logger)
    # ... puis chercher les selecteurs
```

---

## Resilience avancee (#29-32)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 29 | Machine a etats pour le flux checkout | HAUTE | `checkout_runner.py` | Remplacer le flux lineaire par une state machine avec transitions non-lineaires |
| 30 | Degradation gracieuse (skip optional) | HAUTE | `injection_engine.py` | Si un champ optionnel echoue apres N retries, skipper et continuer |
| 31 | Snapshot d'etat pour reprise | MOYENNE | `checkout_runner.py` | Sauvegarder etat complet (cookies, localStorage, phase) a chaque transition |
| 32 | Detection panier vide mid-checkout | HAUTE | `checkout_runner.py` | Detecter "cart empty" / "out of stock" / prix=0 pendant le checkout |

---

### 29. Machine a etats pour le flux checkout

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - gere les flux non-lineaires

Le flux actuel est lineaire (phase 1 -> 2 -> 3...). Beaucoup de sites ont des flux plus complexes :

```python
from enum import Enum

class CheckoutState(Enum):
    INIT = "init"
    CART = "cart"
    SHIPPING_INFO = "shipping_info"
    SHIPPING_METHOD = "shipping_method"
    BILLING_INFO = "billing_info"
    PAYMENT = "payment"
    REVIEW = "review"
    CONFIRM = "confirm"
    SUCCESS = "success"
    FAILED = "failed"

# Transitions autorisees
TRANSITIONS = {
    CheckoutState.INIT: [CheckoutState.CART],
    CheckoutState.CART: [CheckoutState.SHIPPING_INFO, CheckoutState.PAYMENT],  # Direct payment possible
    CheckoutState.SHIPPING_INFO: [CheckoutState.SHIPPING_METHOD, CheckoutState.BILLING_INFO, CheckoutState.PAYMENT],
    CheckoutState.SHIPPING_METHOD: [CheckoutState.BILLING_INFO, CheckoutState.PAYMENT],
    CheckoutState.BILLING_INFO: [CheckoutState.PAYMENT],
    CheckoutState.PAYMENT: [CheckoutState.REVIEW, CheckoutState.CONFIRM],
    CheckoutState.REVIEW: [CheckoutState.CONFIRM],
    CheckoutState.CONFIRM: [CheckoutState.SUCCESS, CheckoutState.FAILED],
}

class CheckoutStateMachine:
    def __init__(self, config):
        self.state = CheckoutState.INIT
        self.history = []
        self.config = config

    def can_transition(self, target):
        return target in TRANSITIONS.get(self.state, [])

    def transition(self, target):
        if not self.can_transition(target):
            raise ValueError(f"Transition invalide: {self.state} -> {target}")
        self.history.append(self.state)
        self.state = target

    def detect_current_state(self, page):
        """Detecte dans quel etat on se trouve en analysant le DOM."""
        # Chercher les selecteurs de chaque phase et determiner la phase active
        for state in CheckoutState:
            phase_config = self.config.get("phases", {}).get(state.value)
            if phase_config:
                key_selector = phase_config.get("detect_selector")
                if key_selector and page.query_selector(key_selector):
                    return state
        return self.state

    def handle_billing_same_as_shipping(self, page):
        """Gere le cas 'meme adresse de facturation'."""
        same_checkbox = page.query_selector(
            "[name*='billing_same'], [id*='same_as_shipping'], [name*='same_address']"
        )
        if same_checkbox:
            is_checked = same_checkbox.is_checked()
            if is_checked:
                # Skip la phase BILLING_INFO
                self.transition(CheckoutState.PAYMENT)
                return True
        return False
```

---

### 30. Degradation gracieuse (skip optional fields)

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - un champ optionnel ne doit pas bloquer tout le checkout

```python
def is_field_required(page, element, field_config):
    """Determine si un champ est obligatoire."""
    # 1. Config explicite
    if field_config.get("optional", False) or field_config.get("skip_if_not_found", False):
        return False

    # 2. Attribut HTML
    if element:
        is_required = element.evaluate("""el => {
            return el.required ||
                   el.getAttribute('aria-required') === 'true' ||
                   el.closest('[class*="required"]') !== null ||
                   el.labels?.[0]?.textContent?.includes('*');
        }""")
        return is_required

    return True  # Par defaut, considerer comme requis

def fill_field_with_graceful_skip(page, field_name, field_config, value, max_retries=3):
    """Remplit un champ avec degradation gracieuse."""
    for attempt in range(max_retries):
        try:
            element = find_element(page, field_config["selector"])
            if element:
                inject_value(element, value)
                return {"status": "ok", "field": field_name}
        except (SelectorNotFound, ElementNotVisible, TimeoutError) as e:
            if attempt < max_retries - 1:
                time.sleep(0.5 * (attempt + 1))
                continue

    # Tous les retries ont echoue
    required = is_field_required(page, None, field_config)
    if not required:
        logger.write("SKIP", f"{field_name}: optionnel, skip apres {max_retries} echecs", "YELLOW")
        return {"status": "skipped", "field": field_name, "reason": "optional_failed"}
    else:
        logger.write("FAIL", f"{field_name}: REQUIS mais introuvable apres {max_retries} tentatives", "RED")
        return {"status": "failed", "field": field_name, "reason": "required_not_found"}
```

---

### 31. Snapshot d'etat pour reprise

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - permet de reprendre apres crash ou interruption

A chaque changement de phase, sauvegarder un snapshot complet :

```python
import json
from datetime import datetime

class CheckoutSnapshot:
    """Sauvegarde l'etat complet du checkout pour reprise."""

    def __init__(self, site_name, snapshot_dir="data/snapshots"):
        self.site_name = site_name
        self.snapshot_dir = snapshot_dir
        os.makedirs(snapshot_dir, exist_ok=True)

    def save(self, page, phase_index, completed_fields):
        """Sauvegarde un snapshot apres chaque phase."""
        snapshot = {
            "timestamp": datetime.now().isoformat(),
            "site": self.site_name,
            "phase_index": phase_index,
            "completed_fields": completed_fields,
            "url": page.url,
            "cookies": page.context.cookies(),
            "local_storage": page.evaluate("() => JSON.stringify(localStorage)"),
            "session_storage": page.evaluate("() => JSON.stringify(sessionStorage)"),
        }
        path = os.path.join(self.snapshot_dir, f"{self.site_name}_snapshot.json")
        with open(path, 'w') as f:
            json.dump(snapshot, f, indent=2)
        logger.write("SNAPSHOT", f"Phase {phase_index} sauvegardee", "CYAN")
        return path

    def restore(self, page, context):
        """Restaure un snapshot precedent."""
        path = os.path.join(self.snapshot_dir, f"{self.site_name}_snapshot.json")
        if not os.path.exists(path):
            return None
        with open(path) as f:
            snapshot = json.load(f)
        # Restaurer cookies
        context.add_cookies(snapshot["cookies"])
        # Naviguer
        page.goto(snapshot["url"], wait_until="domcontentloaded")
        # Restaurer storage
        page.evaluate(f"() => {{ const s = {snapshot['local_storage']}; Object.entries(JSON.parse(s)).forEach(([k,v]) => localStorage.setItem(k,v)); }}")
        logger.write("RESTORE", f"Reprise phase {snapshot['phase_index']}", "GREEN")
        return snapshot
```

---

### 32. Detection panier vide / produit indisponible mid-checkout

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - abort propre au lieu de timeout

```python
EMPTY_CART_PATTERNS = {
    "fr": ["panier vide", "votre panier est vide", "aucun article", "pas de produit"],
    "en": ["cart is empty", "your cart is empty", "no items", "shopping bag is empty"],
    "de": ["warenkorb ist leer", "keine artikel"],
    "tr": ["sepetiniz bos", "urun bulunmamaktadir"],
}

OUT_OF_STOCK_PATTERNS = {
    "fr": ["rupture de stock", "indisponible", "epuise", "plus disponible"],
    "en": ["out of stock", "sold out", "unavailable", "no longer available"],
    "de": ["nicht verfugbar", "ausverkauft"],
    "tr": ["stokta yok", "tukendi"],
}

def check_cart_still_valid(page):
    """Verifie que le panier est toujours valide pendant le checkout."""
    try:
        page_text = page.text_content("body")[:8000].lower()
    except Exception:
        return {"valid": True}  # En cas d'erreur, continuer

    # Verifier panier vide
    for lang, patterns in EMPTY_CART_PATTERNS.items():
        for pattern in patterns:
            if pattern in page_text:
                return {"valid": False, "reason": "empty_cart", "pattern": pattern, "lang": lang}

    # Verifier rupture de stock
    for lang, patterns in OUT_OF_STOCK_PATTERNS.items():
        for pattern in patterns:
            if pattern in page_text:
                return {"valid": False, "reason": "out_of_stock", "pattern": pattern, "lang": lang}

    # Verifier prix = 0
    price_elements = page.query_selector_all("[class*='total'], [class*='price'], [class*='amount']")
    for el in price_elements[:5]:
        text = el.text_content().strip()
        if re.match(r'^[\$\€\£]?\s*0[,.]00', text):
            return {"valid": False, "reason": "zero_price", "element": text}

    return {"valid": True}

# Appeler entre chaque phase :
def between_phases(page, logger):
    cart_check = check_cart_still_valid(page)
    if not cart_check["valid"]:
        logger.write("ABORT", f"Checkout interrompu: {cart_check['reason']} ({cart_check.get('pattern', '')})", "RED")
        return False
    return True
```

---

## Observabilite & Metriques (#33-35)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 33 | Screenshot sur echec | HAUTE | `checkout_runner.py` | Screenshot automatique a chaque erreur fatale ou fin de checkout |
| 34 | Funnel analytics par site | MOYENNE | `checkout_runner.py` | Tracker phases completees, champs echoues, healings, duree par run |
| 35 | Rapport de fin de run structure | HAUTE | `checkout_runner.py` | Afficher un rapport clair et structure en fin de checkout |

---

### 33. Screenshot sur echec

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - indispensable pour diagnostiquer les echecs

```python
import os
from datetime import datetime

class ScreenshotManager:
    """Capture des screenshots aux moments cles."""

    def __init__(self, site_name, output_dir="data/screenshots"):
        self.site_name = site_name
        self.output_dir = output_dir
        self.count = 0
        self.max_screenshots = 50
        os.makedirs(output_dir, exist_ok=True)

    def capture(self, page, event_type, details=""):
        """Prend un screenshot avec metadata."""
        if self.count >= self.max_screenshots:
            return None
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.site_name}_{timestamp}_{event_type}.png"
        path = os.path.join(self.output_dir, filename)
        try:
            page.screenshot(path=path, full_page=True, timeout=5000)
            self.count += 1
            logger.write("SCREENSHOT", f"{event_type}: {filename}", "CYAN")
            return path
        except Exception:
            return None

    def on_error(self, page, error_msg):
        return self.capture(page, "ERROR", error_msg)

    def on_phase_complete(self, page, phase_index):
        return self.capture(page, f"PHASE_{phase_index}")

    def on_checkout_end(self, page, status):
        return self.capture(page, f"FINAL_{status}")

    def cleanup_old(self, keep_last=50):
        """Rotation FIFO : garder les N derniers screenshots."""
        files = sorted(
            [f for f in os.listdir(self.output_dir) if f.endswith('.png')],
            key=lambda f: os.path.getmtime(os.path.join(self.output_dir, f))
        )
        for f in files[:-keep_last]:
            os.remove(os.path.join(self.output_dir, f))
```

---

### 34. Funnel analytics par site

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - identifie les patterns de defaillance

```python
import json
from datetime import datetime

class CheckoutAnalytics:
    """Collecte des metriques par run pour analyse ulterieure."""

    def __init__(self, site_name, analytics_path="data/checkout_analytics.json"):
        self.analytics_path = analytics_path
        self.run = {
            "site": site_name,
            "started_at": datetime.now().isoformat(),
            "ended_at": None,
            "status": "in_progress",
            "phases_completed": [],
            "phase_failed": None,
            "failure_reason": None,
            "fields_injected": 0,
            "fields_failed": 0,
            "fields_skipped": 0,
            "fields_healed": 0,
            "retries_total": 0,
            "challenges_solved": 0,
            "screenshots": [],
            "duration_seconds": 0,
            "psp_detected": None,
            "browser_type": None,
        }

    def record_field(self, field_name, status):
        if status == "ok":
            self.run["fields_injected"] += 1
        elif status == "failed":
            self.run["fields_failed"] += 1
        elif status == "skipped":
            self.run["fields_skipped"] += 1
        elif status == "healed":
            self.run["fields_healed"] += 1

    def record_phase_complete(self, phase_name):
        self.run["phases_completed"].append(phase_name)

    def record_retry(self):
        self.run["retries_total"] += 1

    def finalize(self, status, failure_reason=None):
        self.run["ended_at"] = datetime.now().isoformat()
        self.run["status"] = status
        self.run["failure_reason"] = failure_reason
        started = datetime.fromisoformat(self.run["started_at"])
        ended = datetime.fromisoformat(self.run["ended_at"])
        self.run["duration_seconds"] = (ended - started).total_seconds()
        self._persist()

    def _persist(self):
        """Ajouter le run aux analytics persistantes."""
        data = []
        if os.path.exists(self.analytics_path):
            with open(self.analytics_path) as f:
                data = json.load(f)
        data.append(self.run)
        # Garder les 500 derniers runs
        data = data[-500:]
        with open(self.analytics_path, 'w') as f:
            json.dump(data, f, indent=2)
```

---

### 35. Rapport de fin de run structure

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - feedback immediat pour l'utilisateur

```python
def print_checkout_report(analytics, screenshot_path=None):
    """Affiche un rapport structure en fin de checkout."""
    run = analytics.run
    status = run["status"]
    status_color = "GREEN" if status == "SUCCESS" else "RED" if status == "FAILED" else "YELLOW"

    total_phases = len(run["phases_completed"])
    if run["phase_failed"]:
        total_phases_str = f"{total_phases}/{total_phases+1}"
    else:
        total_phases_str = f"{total_phases}/{total_phases}"

    total_fields = run["fields_injected"] + run["fields_failed"] + run["fields_skipped"]

    lines = [
        "",
        "=" * 60,
        "   RAPPORT CHECKOUT",
        "=" * 60,
        f"  Site          : {run['site']}",
        f"  Statut        : {status}",
        f"  Duree         : {run['duration_seconds']:.0f}s",
        f"  Navigateur    : {run.get('browser_type', 'N/A')}",
        f"  PSP detecte   : {run.get('psp_detected', 'N/A')}",
        f"  Phases        : {total_phases_str} completees",
        f"  Champs OK     : {run['fields_injected']}/{total_fields}",
    ]

    if run["fields_skipped"]:
        lines.append(f"  Champs skipes : {run['fields_skipped']}")
    if run["fields_healed"]:
        lines.append(f"  Healings      : {run['fields_healed']}")
    if run["retries_total"]:
        lines.append(f"  Retries       : {run['retries_total']}")
    if run["challenges_solved"]:
        lines.append(f"  Challenges    : {run['challenges_solved']} resolus")
    if run["phase_failed"]:
        lines.append(f"  Phase echouee : {run['phase_failed']}")
    if run["failure_reason"]:
        lines.append(f"  Raison        : {run['failure_reason']}")
    if screenshot_path:
        lines.append(f"  Screenshot    : {screenshot_path}")

    lines.append("=" * 60)

    for line in lines:
        logger.write("REPORT", line, status_color)
```

---

## Proxy & Reseau (#36-37)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 36 | Rotation proxy sur blocage | MOYENNE | `checkout_runner.py` | Si 403/429 detecte, switcher de proxy et reprendre le checkout |
| 37 | Pre-check connectivite | MOYENNE | `checkout_runner.py` | Verifier connectivite site + proxy avant de lancer le checkout |

---

### 36. Rotation proxy sur blocage

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - evite l'echec total en cas de blocage IP

Si un 403/429 est detecte (#9), pas seulement logger mais reagir :

```python
class ProxyRotator:
    """Gere la rotation de proxy en cas de blocage."""

    def __init__(self, proxy_list, max_rotations=3):
        self.proxies = proxy_list  # Liste de {"server": "...", "username": "...", "password": "..."}
        self.current_index = 0
        self.rotations = 0
        self.max_rotations = max_rotations

    def get_current(self):
        if not self.proxies:
            return None
        return self.proxies[self.current_index % len(self.proxies)]

    def rotate(self, reason=""):
        """Passe au proxy suivant."""
        if self.rotations >= self.max_rotations:
            logger.write("PROXY", f"Max rotations ({self.max_rotations}) atteint", "RED")
            return None
        self.current_index += 1
        self.rotations += 1
        proxy = self.get_current()
        logger.write("PROXY", f"Rotation #{self.rotations}: {proxy['server'][:30]}... ({reason})", "YELLOW")
        return proxy

    def on_http_error(self, status_code, page, context, snapshot):
        """Reagit a une erreur HTTP en changeant de proxy."""
        if status_code in (403, 429) and self.proxies:
            new_proxy = self.rotate(reason=f"HTTP {status_code}")
            if new_proxy:
                # Sauvegarder l'etat, relancer avec nouveau proxy
                snapshot.save(page, current_phase, completed_fields)
                # Le browser context doit etre recree avec le nouveau proxy
                return {"action": "restart_with_proxy", "proxy": new_proxy}
        return {"action": "continue"}
```

---

### 37. Pre-check connectivite

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - fail fast au lieu de timeout de 30s

Avant le checkout, verifier que tout est accessible :

```python
import urllib.request

def pre_check_connectivity(site_url, proxy=None, timeout=10):
    """Verifie la connectivite avant de lancer le checkout."""
    checks = {"site": False, "proxy": False, "dns": False}

    # 1. Resolution DNS
    from urllib.parse import urlparse
    hostname = urlparse(site_url).netloc
    try:
        import socket
        socket.getaddrinfo(hostname, 443, socket.AF_INET, socket.SOCK_STREAM)
        checks["dns"] = True
    except socket.gaierror:
        logger.write("CHECK", f"DNS: impossible de resoudre {hostname}", "RED")
        return checks

    # 2. Connectivite site (HEAD request)
    try:
        req = urllib.request.Request(site_url, method="HEAD")
        req.add_header("User-Agent", "Mozilla/5.0")
        if proxy:
            handler = urllib.request.ProxyHandler({"https": proxy["server"]})
            opener = urllib.request.build_opener(handler)
        else:
            opener = urllib.request.build_opener()
        response = opener.open(req, timeout=timeout)
        checks["site"] = response.status < 400
        if not checks["site"]:
            logger.write("CHECK", f"Site: HTTP {response.status}", "RED")
    except Exception as e:
        logger.write("CHECK", f"Site: {str(e)[:60]}", "RED")

    # 3. Proxy fonctionne
    if proxy:
        try:
            handler = urllib.request.ProxyHandler({"https": proxy["server"]})
            opener = urllib.request.build_opener(handler)
            opener.open("https://httpbin.org/ip", timeout=timeout)
            checks["proxy"] = True
        except Exception:
            logger.write("CHECK", "Proxy: connexion echouee", "RED")
    else:
        checks["proxy"] = True  # Pas de proxy = OK

    return checks

# Usage avant le checkout :
checks = pre_check_connectivity(config["url"], proxy_config)
if not all(checks.values()):
    failed = [k for k, v in checks.items() if not v]
    logger.write("ABORT", f"Pre-check echoue: {', '.join(failed)}", "RED")
    return  # Ne pas lancer le checkout
```

---

## Fiabilite bas-niveau & elements DOM (#38-45)

_Lacunes identifiees par audit du code source (`injection_engine.py` lignes 1267-5157, `checkout_runner.py` lignes 1-2407)._

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 38 | Stale element retry | CRITIQUE | `injection_engine.py` | Re-fetch l'element si detache du DOM entre find et click. Aucune gestion actuellement (l.2008-2500) |
| 39 | Double-submit prevention | CRITIQUE | `injection_engine.py` | Empecher le double-clic sur le bouton paiement si le premier clic declenche un traitement lent |
| 40 | Iframe lifecycle monitoring | HAUTE | `injection_engine.py` | Detecter quand une iframe (Stripe, PayPal) se recharge mid-interaction. Aucun listener frameattached/framedetached (l.1806-1824) |
| 41 | Element overlay detection | HAUTE | `injection_engine.py` | Verifier qu'aucun overlay/modal ne masque l'element avant clic. Actuellement wait_for(visible) mais pas de check occlusion (l.2470, 3936) |
| 42 | Honeypot field detection | HAUTE | `injection_engine.py` | Detecter et skipper les champs pieges (position:absolute left:-9999px, tabindex=-1, noms suspects). Partiel dans universal_field_scanner (l.85) |
| 43 | JS error monitoring | HAUTE | `checkout_runner.py` | Ajouter page.on("pageerror") et page.on("requestfailed"). Aucun listener d'erreur JS dans injection_engine.py ou checkout_runner.py |
| 44 | Shadow DOM piercing | MOYENNE | `injection_engine.py` | find_element() ne traverse pas les shadow roots. Le recorder les capture (recorder_script.py:414-507) mais le runner ne les perce pas (l.1267-1326) |
| 45 | Element stability check | MOYENNE | `injection_engine.py` | Attendre fin des animations/transitions CSS avant clic. Aucun check animation en cours |

---

### 38. Stale element retry (re-fetch apres detachement DOM)

- **Fichier** : `src/injection_engine.py` (fonctions `_click_or_tap`, `human_click`, `fill_field`)
- **Impact** : CRITIQUE - cause frequente d'echec sur les SPA React/Vue/Angular

Dans les SPA, le DOM est reconstruit a chaque render. L'element trouve par `find_element()` peut etre detache avant `click()` ou `fill()`.

```python
def with_stale_retry(page, selector, action_fn, max_retries=3, selector_alt=None):
    """Execute une action sur un element avec retry si stale."""
    for attempt in range(max_retries):
        try:
            element = find_element(page, selector)
            if not element and selector_alt:
                for alt in (selector_alt if isinstance(selector_alt, list) else [selector_alt]):
                    element = find_element(page, alt)
                    if element:
                        break
            if not element:
                raise SelectorNotFound(f"Element introuvable: {selector}")
            return action_fn(element)
        except Exception as e:
            error_msg = str(e).lower()
            is_stale = any(k in error_msg for k in [
                "not attached", "detached", "stale", "target closed",
                "element is not attached", "node is detached",
                "execution context was destroyed",
            ])
            if is_stale and attempt < max_retries - 1:
                logger.write("STALE", f"Element detache, re-fetch {attempt+2}/{max_retries}", "YELLOW")
                page.wait_for_timeout(200 * (attempt + 1))
                continue
            raise

# Usage :
# Au lieu de :
#   el = find_element(page, selector)
#   el.click()
# Faire :
#   with_stale_retry(page, selector, lambda el: el.click())
```

---

### 39. Double-submit prevention

- **Fichier** : `src/injection_engine.py`
- **Impact** : CRITIQUE - un double-submit peut creer une double commande ou bloquer le paiement

```python
class SubmitGuard:
    """Empeche les double-soumissions de formulaire."""

    def __init__(self):
        self._submitted = False
        self._submit_time = 0

    def can_submit(self):
        if self._submitted:
            elapsed = time.time() - self._submit_time
            if elapsed < 30:  # 30s cooldown
                logger.write("GUARD", f"Double-submit bloque ({elapsed:.0f}s depuis le dernier)", "YELLOW")
                return False
            # Timeout depasse, autoriser un nouveau submit
            self._submitted = False
        return True

    def mark_submitted(self):
        self._submitted = True
        self._submit_time = time.time()

    def reset(self):
        self._submitted = False

# Usage avant clic bouton paiement :
submit_guard = SubmitGuard()

def click_payment_button(page, selector, guard):
    if not guard.can_submit():
        return {"status": "blocked", "reason": "double_submit_prevention"}
    guard.mark_submitted()
    page.click(selector)
    # Desactiver le bouton cote DOM pour securite supplementaire
    try:
        page.evaluate(f"""() => {{
            const btn = document.querySelector('{selector}');
            if (btn) {{ btn.disabled = true; btn.style.opacity = '0.5'; }}
        }}""")
    except Exception:
        pass
    return {"status": "ok"}
```

---

### 40. Iframe lifecycle monitoring

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - Stripe et PayPal reinitialised leurs iframes pendant 3DS

```python
class IframeMonitor:
    """Surveille le cycle de vie des iframes de paiement."""

    def __init__(self, page, logger):
        self.page = page
        self.logger = logger
        self.detached_frames = []
        self.attached_frames = []
        self._setup()

    def _setup(self):
        self.page.on("frameattached", self._on_attached)
        self.page.on("framedetached", self._on_detached)

    def _on_attached(self, frame):
        self.attached_frames.append({"name": frame.name, "url": frame.url, "time": time.time()})
        if any(psp in frame.url for psp in ["stripe", "adyen", "braintree", "paypal", "square"]):
            self.logger.write("IFRAME", f"PSP iframe attachee: {frame.url[:60]}", "CYAN")

    def _on_detached(self, frame):
        self.detached_frames.append({"name": frame.name, "time": time.time()})
        self.logger.write("IFRAME", f"Iframe detachee: {frame.name}", "YELLOW")

    def was_recently_reloaded(self, frame_name, within_seconds=5):
        """Verifie si une iframe a ete recemment detachee+reattachee."""
        now = time.time()
        detached = any(
            f["name"] == frame_name and now - f["time"] < within_seconds
            for f in self.detached_frames
        )
        reattached = any(
            f["name"] == frame_name and now - f["time"] < within_seconds
            for f in self.attached_frames
        )
        return detached and reattached

    def wait_for_iframe_stable(self, frame_name_pattern, timeout_ms=10000):
        """Attend qu'une iframe PSP soit stable (pas de reload recent)."""
        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            if not self.was_recently_reloaded(frame_name_pattern, within_seconds=2):
                return True
            time.sleep(0.5)
        return False
```

---

### 41. Element overlay detection

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - les modals/overlays masquent les boutons et causent des clics fantomes

```python
def is_element_clickable(page, element):
    """Verifie qu'un element est reellement cliquable (pas masque par un overlay)."""
    return element.evaluate("""el => {
        const rect = el.getBoundingClientRect();
        const centerX = rect.left + rect.width / 2;
        const centerY = rect.top + rect.height / 2;

        // Verifier que l'element au centre du clic est bien notre element (ou un enfant)
        const topElement = document.elementFromPoint(centerX, centerY);
        if (!topElement) return { clickable: false, reason: 'no_element_at_point' };
        if (topElement === el || el.contains(topElement)) return { clickable: true };

        // Un autre element est au-dessus
        const topStyles = window.getComputedStyle(topElement);
        const isOverlay = topStyles.position === 'fixed' || topStyles.position === 'absolute';
        const isModal = topElement.closest('[role="dialog"], .modal, .overlay, [class*="modal"], [class*="overlay"]');

        return {
            clickable: false,
            reason: isModal ? 'modal_overlay' : isOverlay ? 'fixed_overlay' : 'element_obscured',
            blocking_element: topElement.tagName + '.' + topElement.className.split(' ')[0],
        };
    }""")

def click_with_overlay_check(page, element, selector, logger):
    """Clic avec verification d'overlay. Tente de fermer l'overlay si detecte."""
    check = is_element_clickable(page, element)
    if check.get("clickable"):
        element.click()
        return True

    reason = check.get("reason", "unknown")
    logger.write("OVERLAY", f"Element masque: {reason} par {check.get('blocking_element', '?')}", "YELLOW")

    if reason in ("modal_overlay", "fixed_overlay"):
        # Tenter de fermer l'overlay
        closed = try_close_overlay(page)
        if closed:
            page.wait_for_timeout(500)
            element.click()
            return True

    # Fallback : forcer le clic via JS (bypass overlay)
    logger.write("OVERLAY", "Fallback: clic JS direct", "YELLOW")
    element.evaluate("el => el.click()")
    return True

def try_close_overlay(page):
    """Tente de fermer les overlays courants."""
    close_selectors = [
        "[class*='close']", "[aria-label='Close']", "[aria-label='Fermer']",
        "button.close", ".modal-close", "[data-dismiss='modal']",
        ".overlay-close", "button[class*='dismiss']",
    ]
    for sel in close_selectors:
        btn = page.query_selector(sel)
        if btn and btn.is_visible():
            btn.click()
            return True
    # Tenter Escape
    page.keyboard.press("Escape")
    page.wait_for_timeout(300)
    return True
```

---

### 42. Honeypot field detection

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - remplir un honeypot = commande silencieusement rejetee

```python
HONEYPOT_INDICATORS = {
    # Noms suspects
    "name_patterns": [
        r'^(website|url|homepage|fax|honeypot|trap|pot|hp_)',
        r'(confirm_email|email_confirm|email2|phone2|phone_confirm)',
        r'^(comment|message|feedback)$',  # Champs texte libre suspects sur checkout
    ],
    # Styles de masquage
    "css_hidden": [
        "position: absolute; left: -9999px",
        "position: absolute; top: -9999px",
        "position: fixed; left: -9999px",
        "clip: rect(0,0,0,0)",
        "height: 0; overflow: hidden",
        "width: 0; overflow: hidden",
    ],
}

def is_honeypot(page, element, field_name=""):
    """Detecte si un champ est un honeypot."""
    # 1. Verifier le nom
    for pattern in HONEYPOT_INDICATORS["name_patterns"]:
        if re.search(pattern, field_name, re.IGNORECASE):
            return True, f"nom suspect: {field_name}"

    # 2. Verifier les styles de masquage
    result = element.evaluate("""el => {
        const style = window.getComputedStyle(el);
        const parent = el.parentElement;
        const parentStyle = parent ? window.getComputedStyle(parent) : null;

        // Position hors ecran
        const rect = el.getBoundingClientRect();
        if (rect.left < -1000 || rect.top < -1000) return 'offscreen';

        // Taille zero sur le parent (wrapper honeypot)
        if (parentStyle) {
            const ph = parseFloat(parentStyle.height);
            const pw = parseFloat(parentStyle.width);
            if ((ph === 0 || pw === 0) && parentStyle.overflow === 'hidden') return 'zero_parent';
        }

        // tabindex negatif (non navigable)
        if (el.tabIndex < 0 && el.type !== 'hidden') return 'negative_tabindex';

        // aria-hidden
        if (el.getAttribute('aria-hidden') === 'true') return 'aria_hidden';

        // autocomplete="off" + pas de label visible
        if (el.autocomplete === 'off' && !el.labels?.length) return 'no_label_autocomplete_off';

        return null;
    }""")
    if result:
        return True, f"masquage detecte: {result}"

    return False, ""

# Usage dans fill_field() :
def fill_field_safe(page, element, field_name, value, logger):
    is_hp, reason = is_honeypot(page, element, field_name)
    if is_hp:
        logger.write("HONEYPOT", f"Champ piege ignore: {field_name} ({reason})", "CYAN")
        return {"status": "skipped", "reason": "honeypot"}
    # ... injection normale
```

---

### 43. JS error monitoring

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - les erreurs JS silencieuses font "planter" le checkout sans explication

```python
class PageErrorMonitor:
    """Capture les erreurs JavaScript et reseau pour diagnostique."""

    def __init__(self, page, logger):
        self.page = page
        self.logger = logger
        self.js_errors = []
        self.failed_requests = []
        self._setup()

    def _setup(self):
        self.page.on("pageerror", self._on_js_error)
        self.page.on("requestfailed", self._on_request_failed)

    def _on_js_error(self, error):
        msg = str(error)[:200]
        self.js_errors.append({"time": time.time(), "message": msg})
        # Erreurs critiques = paiement casse
        critical_patterns = ["stripe", "adyen", "payment", "checkout", "submit", "card"]
        is_critical = any(p in msg.lower() for p in critical_patterns)
        level = "RED" if is_critical else "YELLOW"
        self.logger.write("JS_ERROR", f"{'CRITIQUE' if is_critical else 'Warning'}: {msg[:80]}", level)

    def _on_request_failed(self, request):
        url = request.url[:100]
        failure = request.failure
        # Ignorer les analytics/tracking
        ignore = ["google-analytics", "googletagmanager", "facebook", "hotjar", "doubleclick"]
        if any(i in url for i in ignore):
            return
        self.failed_requests.append({"time": time.time(), "url": url, "failure": failure})
        self.logger.write("NET_FAIL", f"{failure}: {url[:60]}", "YELLOW")

    def has_critical_errors(self):
        """Verifie s'il y a des erreurs JS critiques recentes (dernieres 10s)."""
        now = time.time()
        recent = [e for e in self.js_errors if now - e["time"] < 10]
        critical_patterns = ["stripe", "adyen", "payment", "checkout", "submit"]
        return any(
            any(p in e["message"].lower() for p in critical_patterns)
            for e in recent
        )

    def get_summary(self):
        return {
            "js_errors": len(self.js_errors),
            "failed_requests": len(self.failed_requests),
            "critical": self.has_critical_errors(),
        }
```

---

### 44. Shadow DOM piercing

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - certains PSP et frameworks modernes utilisent le shadow DOM

```python
def find_in_shadow_dom(page, selector, max_depth=3):
    """Cherche un element en traversant les shadow roots."""
    return page.evaluate(f"""(selector) => {{
        function searchShadow(root, depth) {{
            if (depth > {max_depth}) return null;
            // Chercher dans ce root
            const el = root.querySelector(selector);
            if (el) return true;  // Trouve
            // Chercher dans les shadow roots enfants
            const allElements = root.querySelectorAll('*');
            for (const element of allElements) {{
                if (element.shadowRoot) {{
                    const found = searchShadow(element.shadowRoot, depth + 1);
                    if (found) return true;
                }}
            }}
            return false;
        }}
        return searchShadow(document, 0);
    }}""", selector)

def find_element_with_shadow(page, selector, selector_alt=None):
    """Version etendue de find_element qui perce le shadow DOM."""
    # 1. Recherche normale (page + iframes)
    el = find_element(page, selector)
    if el:
        return el

    # 2. Recherche dans le shadow DOM via JS
    found = find_in_shadow_dom(page, selector)
    if found:
        # Utiliser evaluate pour interagir directement
        logger.write("SHADOW", f"Element trouve dans shadow DOM: {selector[:40]}", "CYAN")
        return page.evaluate_handle(f"""() => {{
            function findInShadow(root) {{
                const el = root.querySelector('{selector}');
                if (el) return el;
                for (const child of root.querySelectorAll('*')) {{
                    if (child.shadowRoot) {{
                        const found = findInShadow(child.shadowRoot);
                        if (found) return found;
                    }}
                }}
                return null;
            }}
            return findInShadow(document);
        }}""")

    # 3. Tenter les alternatives
    if selector_alt:
        for alt in (selector_alt if isinstance(selector_alt, list) else [selector_alt]):
            el = find_element_with_shadow(page, alt)
            if el:
                return el

    return None
```

---

### 45. Element stability check

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - les animations CSS causent des clics a la mauvaise position

```python
def wait_for_element_stable(page, element, timeout_ms=3000, check_interval=100):
    """Attend que l'element soit stable (position fixe, pas d'animation)."""
    deadline = time.time() + timeout_ms / 1000
    prev_rect = None

    while time.time() < deadline:
        try:
            current_rect = element.evaluate("""el => {
                const rect = el.getBoundingClientRect();
                const style = window.getComputedStyle(el);
                return {
                    x: Math.round(rect.x),
                    y: Math.round(rect.y),
                    w: Math.round(rect.width),
                    h: Math.round(rect.height),
                    animating: style.animationName !== 'none' ||
                               style.transitionProperty !== 'all' && style.transitionDuration !== '0s',
                    opacity: parseFloat(style.opacity),
                };
            }""")

            if current_rect["animating"]:
                page.wait_for_timeout(check_interval)
                continue

            if current_rect["opacity"] < 0.5:
                page.wait_for_timeout(check_interval)
                continue

            if prev_rect:
                # Position n'a pas bouge depuis la derniere mesure
                if (prev_rect["x"] == current_rect["x"] and
                    prev_rect["y"] == current_rect["y"] and
                    prev_rect["w"] == current_rect["w"]):
                    return True  # Stable

            prev_rect = current_rect
            page.wait_for_timeout(check_interval)
        except Exception:
            return False

    return False  # Timeout

# Usage :
# Avant chaque clic sur un bouton important :
# wait_for_element_stable(page, element)
# element.click()
```

---

## Economie de ressources (#46-50)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 46 | Blocage requetes inutiles | HAUTE | `checkout_runner.py` | Bloquer analytics/tracking/ads/social via page.route(). Reduction bande passante ~40-60% |
| 47 | Memory management inter-phases | MOYENNE | `checkout_runner.py` | gc.collect() entre phases, monitoring heap, alerte si >500MB |
| 48 | Controle chargement images | MOYENNE | `checkout_runner.py` | Desactiver les images pendant le remplissage formulaire, reactiver pour screenshots |
| 49 | Budget timeout global | MOYENNE | `checkout_runner.py` | Allouer un budget temps total au lieu de timeouts par champ (evite depassement 600s) |
| 50 | Requetes reseau en attente | MOYENNE | `injection_engine.py` | Avant submit, attendre que les requetes AJAX en cours soient terminees |

---

### 46. Blocage requetes inutiles

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - reduit la bande passante de 40-60% et accelere les pages

Actuellement aucun `page.route()` n'est utilise. Les scripts analytics, tracking, ads et social media ralentissent le checkout sans benefice.

```python
BLOCKED_PATTERNS = [
    # Analytics
    "**/google-analytics.com/**", "**/googletagmanager.com/**",
    "**/analytics.google.com/**", "**/gtag/js**",
    # Tracking pixels
    "**/facebook.com/tr**", "**/connect.facebook.net/**",
    "**/doubleclick.net/**", "**/adservice.google.com/**",
    "**/pixel.quantserve.com/**", "**/bat.bing.com/**",
    # Hotjar / session replay
    "**/hotjar.com/**", "**/static.hotjar.com/**",
    "**/clarity.ms/**", "**/fullstory.com/**",
    # Social widgets
    "**/platform.twitter.com/**", "**/connect.facebook.net/**",
    "**/apis.google.com/js/plusone**",
    # Pub
    "**/pagead2.googlesyndication.com/**", "**/adnxs.com/**",
    "**/criteo.com/**", "**/outbrain.com/**",
    "**/taboola.com/**",
]

# Patterns a NE PAS bloquer (essentiels au checkout)
ESSENTIAL_PATTERNS = [
    "stripe", "adyen", "paypal", "mollie", "braintree", "square",
    "checkout", "cart", "payment", "order", "recaptcha", "captcha",
    "google.com/recaptcha", "hcaptcha",
]

def setup_request_blocking(page, logger, enabled=True):
    """Configure le blocage des requetes inutiles."""
    if not enabled:
        return
    blocked_count = [0]

    async def handle_route(route):
        url = route.request.url.lower()
        # Ne pas bloquer les essentiels
        if any(p in url for p in ESSENTIAL_PATTERNS):
            await route.continue_()
            return
        blocked_count[0] += 1
        await route.abort("blockedbyclient")

    for pattern in BLOCKED_PATTERNS:
        page.route(pattern, handle_route)

    logger.write("PERF", f"{len(BLOCKED_PATTERNS)} patterns de blocage configures", "CYAN")

def get_blocked_stats():
    return blocked_count[0]
```

---

### 47. Memory management inter-phases

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - evite les crashs memoire en batch

Actuellement `gc.collect()` n'est appele qu'une seule fois en fin de checkout (l.2381, l.5156).

```python
import gc
import os

class MemoryManager:
    """Surveille et gere la memoire pendant le checkout."""

    def __init__(self, logger, warning_mb=400, critical_mb=800):
        self.logger = logger
        self.warning_mb = warning_mb
        self.critical_mb = critical_mb
        self.baseline_mb = self._get_memory_mb()

    def _get_memory_mb(self):
        """Retourne la memoire RSS du processus en MB."""
        try:
            # Linux/WSL
            with open(f'/proc/{os.getpid()}/status') as f:
                for line in f:
                    if line.startswith('VmRSS:'):
                        return int(line.split()[1]) / 1024
        except Exception:
            pass
        return 0

    def collect_between_phases(self, phase_index):
        """Force le GC entre les phases."""
        gc.collect()
        current_mb = self._get_memory_mb()
        delta = current_mb - self.baseline_mb

        if current_mb > self.critical_mb:
            self.logger.write("MEMORY", f"CRITIQUE: {current_mb:.0f}MB (delta +{delta:.0f}MB)", "RED")
            return False  # Signal pour forcer un restart navigateur
        elif current_mb > self.warning_mb:
            self.logger.write("MEMORY", f"Attention: {current_mb:.0f}MB (delta +{delta:.0f}MB)", "YELLOW")
        return True

    def get_stats(self):
        current = self._get_memory_mb()
        return {
            "baseline_mb": round(self.baseline_mb),
            "current_mb": round(current),
            "delta_mb": round(current - self.baseline_mb),
        }
```

---

### 48. Controle chargement images

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - economise bande passante et memoire

Les images ne sont pas necessaires pendant le remplissage de formulaire.

```python
def setup_image_blocking(page, enabled=True):
    """Bloque le chargement des images pour accelerer le checkout."""
    if not enabled:
        return

    def block_images(route):
        if route.request.resource_type in ("image", "media", "font"):
            route.abort()
        else:
            route.continue_()

    page.route("**/*", block_images)

def disable_image_blocking(page):
    """Reactive les images (pour screenshots par exemple)."""
    page.unroute("**/*")
```

Note : desactiver le blocage juste avant `page.screenshot()` si utilise (#33), puis reactiver apres.

---

### 49. Budget timeout global

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - evite que les retries individuels depassent le timeout session

Le timeout session est 600s, mais si chaque champ utilise ses retries au maximum, on peut depasser le budget total.

```python
class TimeoutBudget:
    """Gere un budget temps global pour le checkout."""

    def __init__(self, total_seconds=600):
        self.total = total_seconds
        self.start_time = time.time()
        self.phase_budgets = {}

    @property
    def remaining(self):
        return max(0, self.total - self.elapsed)

    @property
    def elapsed(self):
        return time.time() - self.start_time

    def allocate_phase(self, phase_name, num_fields):
        """Alloue un budget a une phase en fonction du temps restant."""
        # Reserver 30s pour le submit final
        available = self.remaining - 30
        if available <= 0:
            return 0
        per_field = available / max(num_fields, 1)
        # Minimum 3s par champ, maximum 15s
        budget = max(3, min(15, per_field))
        self.phase_budgets[phase_name] = budget
        return budget

    def get_field_timeout_ms(self, phase_name):
        """Retourne le timeout pour un champ (en ms) en fonction du budget restant."""
        budget = self.phase_budgets.get(phase_name, 5)
        # Reduire si le temps presse
        if self.remaining < 60:
            budget = min(budget, 3)  # Mode urgence : 3s max par champ
        return int(budget * 1000)

    def is_expired(self):
        return self.remaining <= 0

    def should_skip_optional(self):
        """Skipper les champs optionnels si le budget est serre."""
        return self.remaining < 120  # Moins de 2 minutes restantes

# Usage :
budget = TimeoutBudget(total_seconds=config.get("execution_settings", {}).get("max_session_seconds", 600))

# Avant chaque phase :
per_field_budget = budget.allocate_phase(phase_name, len(fields))
if budget.is_expired():
    logger.write("BUDGET", "Temps ecoule, abandon", "RED")
    break

# Avant chaque champ optionnel :
if field_config.get("optional") and budget.should_skip_optional():
    logger.write("BUDGET", f"Skip {field_name} (optionnel, budget serre)", "YELLOW")
    continue
```

---

### 50. Requetes reseau en attente avant submit

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - evite les conflits entre validation AJAX et soumission

Avant de cliquer le bouton de soumission, s'assurer qu'aucune requete AJAX de validation n'est en cours :

```python
class PendingRequestTracker:
    """Suit les requetes reseau en cours pour savoir quand il est safe de soumettre."""

    def __init__(self, page):
        self.page = page
        self.pending = set()
        self._setup()

    def _setup(self):
        self.page.on("request", self._on_request)
        self.page.on("requestfinished", self._on_done)
        self.page.on("requestfailed", self._on_done)

    def _on_request(self, request):
        # Tracker seulement les XHR/fetch (pas les images/scripts)
        if request.resource_type in ("xhr", "fetch", "document"):
            self.pending.add(request.url)

    def _on_done(self, request):
        self.pending.discard(request.url)

    def wait_for_idle(self, timeout_ms=5000, max_pending=0):
        """Attend que les requetes en cours soient terminees."""
        deadline = time.time() + timeout_ms / 1000
        while time.time() < deadline:
            if len(self.pending) <= max_pending:
                return True
            time.sleep(0.2)
        return len(self.pending) <= max_pending

    @property
    def count(self):
        return len(self.pending)

# Usage avant submit :
tracker = PendingRequestTracker(page)

# ... remplir les champs ...

# Avant le clic paiement :
if tracker.count > 0:
    logger.write("NET", f"{tracker.count} requete(s) en cours, attente...", "YELLOW")
    tracker.wait_for_idle(timeout_ms=5000)

page.click(submit_selector)
```

---

## Interactions checkout specifiques (#51-56)

_Lacunes identifiees par audit : cas concrets qui font echouer des commandes en production._

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 51 | Address autocomplete (Google Places / Algolia) | HAUTE | `injection_engine.py` | Le code attend apres saisie autocomplete mais n'interagit PAS avec le dropdown resultat. Le champ reste incomplet |
| 52 | Select2 / Chosen / Tom Select | MOYENNE | `injection_engine.py`, `dropdown_helper.py` | Seulement Radix/Shadcn gere. Select2/Chosen/Tom Select ont un DOM proprietaire non detecte |
| 53 | Session keepalive pendant attente longue | HAUTE | `checkout_runner.py` | Aucun mecanisme de keepalive. Session serveur expire pendant attente 3DS/OTP (5-10 min) |
| 54 | Iframe focus inter-champs (Stripe/Braintree) | MOYENNE | `injection_engine.py` | Clic+type basique fonctionne, mais pas de gestion Tab entre iframes ni recovery si focus perdu |
| 55 | reCAPTCHA v3 invisible | MOYENNE | `injection_engine.py` | v2 audio gere, mais v3 (invisible) pas du tout. Si score trop bas = rejet silencieux |
| 56 | Verification prix avant paiement | HAUTE | `checkout_runner.py` | Pas de check que le montant affiche correspond au montant attendu avant de confirmer |

---

### 51. Address autocomplete (Google Places / Algolia)

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - sites avec Google Places : adresse incomplete = livraison impossible

Le code actuel a `autocomplete_aware: true` qui ajoute un delai apres saisie (0.6-1.2s), mais n'interagit PAS avec le dropdown qui apparait. Resultat : le champ adresse contient "123 Main" au lieu de "123 Main Street, Paris, 75001".

```python
AUTOCOMPLETE_DROPDOWN_SELECTORS = {
    # Google Places
    "google_places": {
        "container": ".pac-container",
        "item": ".pac-item",
        "detect": "[src*='maps.googleapis.com/maps/api/js']",
    },
    # Algolia Places
    "algolia": {
        "container": ".ap-suggestions",
        "item": ".ap-suggestion",
        "detect": "[src*='places.js'], [src*='algoliasdk']",
    },
    # Mapbox
    "mapbox": {
        "container": ".mapboxgl-ctrl-geocoder--result",
        "item": ".mapboxgl-ctrl-geocoder--suggestion",
        "detect": "[src*='mapbox']",
    },
    # Generic
    "generic": {
        "container": "[class*='autocomplete-list'], [class*='suggestions'], [role='listbox']",
        "item": "[class*='autocomplete-item'], [class*='suggestion'], [role='option']",
    },
}

def handle_address_autocomplete(page, element, value, logger):
    """Gere l'autocomplete adresse : saisir, attendre le dropdown, selectionner."""
    # 1. Taper l'adresse progressivement (simuler humain)
    element.click()
    element.fill("")
    # Taper les premiers mots pour declencher l'autocomplete
    words = value.split()
    partial = " ".join(words[:3])  # "123 Main Street" suffit generalement
    element.type(partial, delay=80)

    # 2. Attendre l'apparition du dropdown
    page.wait_for_timeout(1500)

    # 3. Chercher le dropdown autocomplete
    for provider, selectors in AUTOCOMPLETE_DROPDOWN_SELECTORS.items():
        container = page.query_selector(selectors["container"])
        if container and container.is_visible():
            logger.write("AUTOCOMPLETE", f"Dropdown {provider} detecte", "CYAN")
            # Selectionner la premiere suggestion
            first_item = page.query_selector(selectors["item"])
            if first_item and first_item.is_visible():
                page.wait_for_timeout(300)  # Delai humain
                first_item.click()
                page.wait_for_timeout(800)  # Attendre que les champs se remplissent
                logger.write("AUTOCOMPLETE", "Premiere suggestion selectionnee", "GREEN")
                return True
            # Fallback : fleche bas + Enter
            page.keyboard.press("ArrowDown")
            page.wait_for_timeout(200)
            page.keyboard.press("Enter")
            page.wait_for_timeout(800)
            return True

    # 4. Pas d'autocomplete detecte : remplir normalement
    element.fill(value)
    return False

def detect_autocomplete_provider(page):
    """Detecte quel provider d'autocomplete est charge sur la page."""
    for provider, selectors in AUTOCOMPLETE_DROPDOWN_SELECTORS.items():
        if "detect" in selectors:
            if page.query_selector(selectors["detect"]):
                return provider
    return None
```

Note : apres selection dans Google Places, les champs ville/zip/pays sont souvent auto-remplis. Verifier qu'ils correspondent aux valeurs du profil, et ne PAS les ecraser si deja corrects.

---

### 52. Select2 / Chosen / Tom Select

- **Fichier** : `src/injection_engine.py`, `src/dropdown_helper.py`
- **Impact** : MOYENNE - tres repandus sur les sites e-commerce

`dropdown_helper.py` ne gere que Radix/Shadcn. Les trois autres librairies populaires ont chacune un DOM specifique :

```python
SELECT_LIBRARY_PATTERNS = {
    "select2": {
        "detect": ".select2-container, [class*='select2']",
        "trigger": ".select2-selection, .select2-choice",
        "search": ".select2-search__field, .select2-input",
        "options": ".select2-results__option, .select2-result-label",
        "selected": ".select2-selection__rendered",
    },
    "chosen": {
        "detect": ".chosen-container",
        "trigger": ".chosen-single, .chosen-choices",
        "search": ".chosen-search input",
        "options": ".chosen-results li.active-result",
        "selected": ".chosen-single span",
    },
    "tom_select": {
        "detect": ".ts-wrapper, .ts-control",
        "trigger": ".ts-control",
        "search": ".ts-control input",
        "options": ".ts-dropdown .option",
        "selected": ".ts-control .item",
    },
    "selectize": {
        "detect": ".selectize-control",
        "trigger": ".selectize-input",
        "search": ".selectize-input input",
        "options": ".selectize-dropdown-content .option",
        "selected": ".selectize-input .item",
    },
}

def handle_custom_select(page, field_config, value, logger):
    """Detecte et interagit avec les librairies de select custom."""
    selector = field_config.get("selector", "")

    for lib_name, patterns in SELECT_LIBRARY_PATTERNS.items():
        # Chercher le conteneur de la librairie pres du selecteur original
        container = page.query_selector(f"{selector} ~ {patterns['detect']}")
        if not container:
            # Chercher en tant que parent/sibling
            container = page.evaluate(f"""() => {{
                const el = document.querySelector('{selector}');
                if (!el) return false;
                const parent = el.closest('{patterns["detect"].split(",")[0].strip()}');
                if (parent) return true;
                const next = el.nextElementSibling;
                if (next && next.matches('{patterns["detect"].split(",")[0].strip()}')) return true;
                return false;
            }}""")
            if not container:
                continue

        logger.write("SELECT", f"Librairie {lib_name} detectee pour {selector[:30]}", "CYAN")

        # 1. Ouvrir le dropdown
        trigger = page.query_selector(patterns["trigger"])
        if trigger:
            trigger.click()
            page.wait_for_timeout(300)

        # 2. Taper dans la recherche si disponible
        search = page.query_selector(patterns["search"])
        if search and search.is_visible():
            search.fill("")
            search.type(value[:20], delay=50)
            page.wait_for_timeout(500)

        # 3. Selectionner la premiere option correspondante
        options = page.query_selector_all(patterns["options"])
        for opt in options[:10]:
            text = opt.text_content().strip().lower()
            if value.lower() in text or text in value.lower():
                opt.click()
                page.wait_for_timeout(300)
                return True

        # Fallback : selectionner la premiere option
        if options:
            options[0].click()
            return True

    return False  # Pas de librairie detectee
```

---

### 53. Session keepalive pendant attente longue

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - une attente 3DS de 5-10 min expire la session serveur

Le code detecte l'erreur "session expired" (error_codes.py:366) mais ne la previent pas.

```python
class SessionKeepAlive:
    """Empeche l'expiration de session pendant les attentes longues (3DS, OTP)."""

    def __init__(self, page, logger, interval_seconds=120):
        self.page = page
        self.logger = logger
        self.interval = interval_seconds
        self._running = False
        self._thread = None

    def start(self):
        """Demarre le keepalive en background."""
        self._running = True
        self._thread = threading.Thread(target=self._keepalive_loop, daemon=True)
        self._thread.start()
        self.logger.write("KEEPALIVE", f"Demarre (interval: {self.interval}s)", "CYAN")

    def stop(self):
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)

    def _keepalive_loop(self):
        while self._running:
            time.sleep(self.interval)
            if not self._running:
                break
            try:
                self._ping()
            except Exception as e:
                self.logger.write("KEEPALIVE", f"Erreur: {str(e)[:40]}", "YELLOW")

    def _ping(self):
        """Envoie une activite minimale pour garder la session vivante."""
        try:
            # Methode 1 : micro-mouvement de souris (le plus discret)
            self.page.mouse.move(
                random.randint(100, 500),
                random.randint(100, 500)
            )
            # Methode 2 : fetch leger vers le meme domaine
            self.page.evaluate("""() => {
                fetch(window.location.origin + '/favicon.ico', {
                    method: 'HEAD',
                    credentials: 'include'  // Envoie les cookies de session
                }).catch(() => {});
            }""")
        except Exception:
            pass

# Usage :
# Avant d'attendre un 3DS/OTP
keepalive = SessionKeepAlive(page, logger, interval_seconds=90)
keepalive.start()
# ... attente 3DS ...
keepalive.stop()
```

---

### 54. Iframe focus inter-champs (Stripe/Braintree)

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - focus perdu entre les iframes card/expiry/cvc de Stripe

Stripe et Braintree utilisent des iframes separees pour chaque champ de carte. Le code actuel fait click+type dans chaque iframe, mais ne gere pas :
- La perte de focus si un event JS deplace le curseur
- Le Tab entre iframes (qui ne fonctionne pas comme un Tab normal)
- La verification que le focus est bien dans la bonne iframe

```python
def fill_stripe_separate_fields(page, card_data, logger):
    """Remplit les champs Stripe hosted fields (iframes separees)."""
    STRIPE_FIELDS = [
        {"name": "card_number", "iframe": "iframe[name*='__privateStripeFrame'][src*='card-number']",
         "input": "input[name='cardnumber']", "value_key": "card_number"},
        {"name": "expiry", "iframe": "iframe[name*='__privateStripeFrame'][src*='card-expiry']",
         "input": "input[name='exp-date']", "value_key": "card_expiry"},
        {"name": "cvc", "iframe": "iframe[name*='__privateStripeFrame'][src*='card-cvc']",
         "input": "input[name='cvc']", "value_key": "card_cvc"},
    ]

    for field in STRIPE_FIELDS:
        value = card_data.get(field["value_key"], "")
        if not value:
            continue

        # Trouver l'iframe
        iframe_el = page.query_selector(field["iframe"])
        if not iframe_el:
            # Fallback : chercher par index dans les iframes Stripe
            all_stripe = page.query_selector_all("iframe[name*='__privateStripeFrame']")
            if len(all_stripe) > STRIPE_FIELDS.index(field):
                iframe_el = all_stripe[STRIPE_FIELDS.index(field)]

        if not iframe_el:
            logger.write("STRIPE", f"Iframe {field['name']} introuvable", "RED")
            continue

        # S'assurer que l'iframe est dans le viewport
        iframe_el.scroll_into_view_if_needed()
        page.wait_for_timeout(200)

        # Entrer dans l'iframe
        frame = page.frame(name=iframe_el.get_attribute("name"))
        if not frame:
            frames = page.frames
            for f in frames:
                if field["iframe"].split("[src*='")[1].rstrip("']") in (f.url or ""):
                    frame = f
                    break

        if not frame:
            logger.write("STRIPE", f"Frame {field['name']} inaccessible", "RED")
            continue

        # Cliquer pour focus
        input_el = frame.locator(field["input"])
        for attempt in range(3):
            try:
                input_el.click(timeout=2000)
                page.wait_for_timeout(150)
                # Verifier le focus
                has_focus = frame.evaluate(f"() => document.activeElement?.name === '{field['input'].split('=')[1].strip(chr(39))}'")
                if has_focus:
                    break
            except Exception:
                page.wait_for_timeout(300)

        # Saisir la valeur caractere par caractere
        for char in value:
            page.keyboard.type(char, delay=random.randint(40, 120))

        page.wait_for_timeout(random.randint(200, 500))
        logger.write("STRIPE", f"{field['name']}: OK", "GREEN")

    return True
```

---

### 55. reCAPTCHA v3 invisible

- **Fichier** : `src/injection_engine.py`
- **Impact** : MOYENNE - v3 refuse silencieusement les scores bas

reCAPTCHA v3 tourne en arriere-plan et attribue un score de 0.0 a 1.0. Si le score est trop bas (< 0.5), le site rejette la soumission sans message d'erreur visible.

```python
def detect_recaptcha_v3(page):
    """Detecte si reCAPTCHA v3 est present sur la page."""
    return page.evaluate("""() => {
        // Verifier la presence du script v3
        const scripts = document.querySelectorAll('script[src*="recaptcha"]');
        for (const s of scripts) {
            if (s.src.includes('render=') && !s.src.includes('render=explicit')) {
                return { version: 'v3', sitekey: s.src.match(/render=([^&]+)/)?.[1] };
            }
        }
        // Verifier grecaptcha.execute (v3 API)
        if (typeof grecaptcha !== 'undefined' && typeof grecaptcha.execute === 'function') {
            return { version: 'v3', detected: true };
        }
        return null;
    }""")

def handle_recaptcha_v3_rejection(page, logger, config):
    """Gere le cas ou reCAPTCHA v3 donne un score trop bas."""
    # Signes d'un rejet v3 :
    rejection_patterns = [
        "verification failed", "verification echouee",
        "unable to verify", "impossible de verifier",
        "please try again", "veuillez reessayer",
        "suspicious activity", "activite suspecte",
        "bot detected", "request blocked",
    ]

    page_text = page.text_content("body")[:5000].lower()
    for pattern in rejection_patterns:
        if pattern in page_text:
            logger.write("RECAPTCHA_V3", f"Rejet probable (score bas): '{pattern}'", "RED")
            return True

    return False

def mitigate_v3_low_score(page, logger):
    """Strategies pour ameliorer le score v3."""
    logger.write("RECAPTCHA_V3", "Tentative d'amelioration du score...", "YELLOW")

    # 1. Simuler du comportement humain (scroll, mouvements souris)
    for _ in range(3):
        page.mouse.move(random.randint(100, 800), random.randint(100, 600))
        page.wait_for_timeout(random.randint(500, 1500))

    page.evaluate("window.scrollBy(0, 200)")
    page.wait_for_timeout(1000)
    page.evaluate("window.scrollBy(0, -100)")
    page.wait_for_timeout(500)

    # 2. Attendre avant de reessayer (v3 penalise les actions rapides)
    page.wait_for_timeout(random.randint(3000, 6000))

    # 3. Forcer un nouveau token v3
    page.evaluate("""() => {
        if (typeof grecaptcha !== 'undefined' && typeof grecaptcha.execute === 'function') {
            try { grecaptcha.execute(); } catch(e) {}
        }
    }""")
    page.wait_for_timeout(2000)

    return True
```

---

### 56. Verification prix avant paiement

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - evite de confirmer un montant incorrect

Avant de cliquer "Payer", verifier que le montant affiche correspond aux attentes :

```python
def verify_price_before_payment(page, config, logger):
    """Verifie que le prix affiche est coherent avant de confirmer le paiement."""
    expected_price = config.get("execution_settings", {}).get("expected_price_range", {})
    if not expected_price:
        return True  # Pas de verification configuree

    min_price = expected_price.get("min", 0)
    max_price = expected_price.get("max", float('inf'))
    currency = expected_price.get("currency", "")

    # Chercher le montant total dans la page
    price_selectors = [
        "[class*='total'] [class*='price']", "[class*='total'] [class*='amount']",
        "[class*='order-total']", "[class*='grand-total']",
        "[data-testid*='total']", ".summary-total",
        "[class*='checkout-total']", "[class*='cart-total']",
    ]

    for sel in price_selectors:
        el = page.query_selector(sel)
        if el and el.is_visible():
            text = el.text_content().strip()
            # Extraire le nombre du texte ("€ 42,50" -> 42.50)
            numbers = re.findall(r'[\d]+[.,]?\d*', text.replace(' ', ''))
            if numbers:
                # Prendre le dernier nombre (souvent le total)
                price = float(numbers[-1].replace(',', '.'))
                if price < min_price:
                    logger.write("PRICE", f"Prix trop bas: {price} < {min_price} ({text})", "RED")
                    return False
                if price > max_price:
                    logger.write("PRICE", f"Prix trop haut: {price} > {max_price} ({text})", "RED")
                    return False
                logger.write("PRICE", f"Prix verifie: {text} (dans la fourchette {min_price}-{max_price})", "GREEN")
                return True

    logger.write("PRICE", "Prix total introuvable dans la page", "YELLOW")
    return True  # Continuer si on ne trouve pas le prix

# Config example :
# "execution_settings": {
#     "expected_price_range": {"min": 10, "max": 500, "currency": "EUR"}
# }
```

---

## Operationnel & Batch (#57-59)

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 57 | Nettoyage storage entre runs | MOYENNE | `checkout_runner.py` | localStorage/sessionStorage d'un run precedent peuvent polluer le suivant |
| 58 | Selection methode de livraison | HAUTE | `injection_engine.py` | Pas de logique pour choisir parmi les options de livraison (radio buttons) |
| 59 | Batch mode : reuse navigateur | MOYENNE | `checkout_runner.py` | En mode batch, relancer le navigateur a chaque profil est lent. Reutiliser avec context propre |

---

### 57. Nettoyage storage entre runs

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - des donnees d'un run precedent peuvent causer un comportement inattendu

```python
def clean_browser_state(context, page, logger):
    """Nettoie l'etat du navigateur entre deux runs."""
    try:
        # 1. Vider les cookies (sauf si on veut les garder pour la session)
        context.clear_cookies()

        # 2. Vider localStorage et sessionStorage
        page.evaluate("""() => {
            try { localStorage.clear(); } catch(e) {}
            try { sessionStorage.clear(); } catch(e) {}
        }""")

        # 3. Vider le cache service worker
        page.evaluate("""() => {
            if ('serviceWorker' in navigator) {
                navigator.serviceWorker.getRegistrations().then(regs => {
                    regs.forEach(r => r.unregister());
                });
            }
        }""")

        logger.write("CLEAN", "Storage navigateur nettoye", "CYAN")
    except Exception as e:
        logger.write("CLEAN", f"Nettoyage partiel: {str(e)[:40]}", "YELLOW")
```

---

### 58. Selection methode de livraison

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - beaucoup de checkouts bloquent si aucune methode de livraison n'est selectionnee

La selection de la methode de livraison (radio buttons, cards cliquables) n'est pas geree generiquement :

```python
SHIPPING_METHOD_SELECTORS = [
    # Radio buttons classiques
    "input[type='radio'][name*='shipping']",
    "input[type='radio'][name*='delivery']",
    "input[type='radio'][name*='livraison']",
    "input[type='radio'][name*='carrier']",
    "input[type='radio'][name*='method']",
    # Cards/labels cliquables
    "[class*='shipping-method'] label",
    "[class*='delivery-option'] label",
    "[data-shipping-method]",
    "[class*='carrier'] label",
]

SHIPPING_PREFERENCE_ORDER = [
    # Preferer la livraison la moins chere (generalement la premiere)
    "standard", "economy", "normal", "colissimo",
    "relay", "point_relais", "pickup",
    "express", "priority",
]

def select_shipping_method(page, config, logger):
    """Selectionne automatiquement une methode de livraison."""
    # 1. Config explicite ?
    configured = config.get("selectors", {}).get("shipping_method", {})
    if configured.get("selector"):
        el = page.query_selector(configured["selector"])
        if el:
            el.click()
            logger.write("SHIPPING", f"Methode configuree selectionnee", "GREEN")
            return True

    # 2. Chercher les options disponibles
    for sel in SHIPPING_METHOD_SELECTORS:
        options = page.query_selector_all(sel)
        if not options:
            continue

        # Filtrer les options visibles
        visible = [o for o in options if o.is_visible()]
        if not visible:
            continue

        # Si une seule option : la selectionner
        if len(visible) == 1:
            visible[0].click()
            logger.write("SHIPPING", "Seule option disponible selectionnee", "GREEN")
            return True

        # Si plusieurs : choisir selon preference
        for pref in SHIPPING_PREFERENCE_ORDER:
            for opt in visible:
                text = opt.text_content().lower()
                if pref in text:
                    opt.click()
                    logger.write("SHIPPING", f"Methode '{pref}' selectionnee", "GREEN")
                    return True

        # Fallback : prendre la premiere option
        visible[0].click()
        logger.write("SHIPPING", "Premiere option selectionnee (fallback)", "YELLOW")
        return True

    logger.write("SHIPPING", "Aucune methode de livraison trouvee", "YELLOW")
    return False
```

---

### 59. Batch mode : reuse navigateur

- **Fichier** : `src/checkout_runner.py`
- **Impact** : MOYENNE - economise 5-10s par profil en mode batch

```python
class BrowserPool:
    """Pool de navigateurs reutilisables pour le mode batch."""

    def __init__(self, playwright, browser_type="camoufox", max_browsers=3):
        self.playwright = playwright
        self.browser_type = browser_type
        self.max_browsers = max_browsers
        self._browsers = []
        self._available = []

    def acquire(self, fingerprint_config=None):
        """Obtient un navigateur du pool ou en cree un nouveau."""
        if self._available:
            browser = self._available.pop()
            # Creer un nouveau context propre (isolation)
            context = browser.new_context(
                viewport=fingerprint_config.get("viewport", {"width": 1920, "height": 1080}),
                user_agent=fingerprint_config.get("user_agent"),
                locale=fingerprint_config.get("locale", "fr-FR"),
            )
            return browser, context

        if len(self._browsers) < self.max_browsers:
            browser = self._launch_browser()
            self._browsers.append(browser)
            context = browser.new_context()
            return browser, context

        # Attendre qu'un navigateur se libere
        raise RuntimeError("Pool de navigateurs epuise")

    def release(self, browser, context):
        """Remet un navigateur dans le pool apres nettoyage."""
        try:
            context.close()  # Ferme le context (cookies, storage, etc.)
        except Exception:
            pass
        self._available.append(browser)

    def shutdown(self):
        """Ferme tous les navigateurs."""
        for browser in self._browsers:
            try:
                browser.close()
            except Exception:
                pass
        self._browsers.clear()
        self._available.clear()
```

---

## Priorites d'implementation

### Priorite 0 (Fiabilite critique)
1. **#1** Field-level retry effectif
2. **#2** Integration ErrorHandler dans fill_field
3. **#3** Detection et handling 3DS
4. **#4** Handling popups/onglets paiement
5. **#16** Auto-healing selecteurs runtime
6. **#23** Strategie par PSP
7. **#38** Stale element retry
8. **#39** Double-submit prevention

### Priorite 1 (Impact fort)
9. **#5** Wait navigation apres payment submit
10. **#13** Validation pre-checkout
11. **#14** Post-checkout verification
12. **#20** Validation pre-injection des valeurs
13. **#22** Nettoyage champs pre-remplis
14. **#29** Machine a etats checkout
15. **#30** Degradation gracieuse
16. **#32** Detection panier vide mid-checkout
17. **#33** Screenshot sur echec
18. **#35** Rapport de fin de run structure
19. **#40** Iframe lifecycle monitoring
20. **#41** Element overlay detection
21. **#42** Honeypot field detection
22. **#43** JS error monitoring
23. **#46** Blocage requetes inutiles
24. **#51** Address autocomplete (Google Places)
25. **#53** Session keepalive
26. **#56** Verification prix avant paiement
27. **#58** Selection methode de livraison

### Priorite 2 (Robustesse)
28. **#6** Exponential backoff
29. **#7** Detection page crash/blank
30. **#9** Detection erreur HTTP specifique
31. **#17** Recherche parallele iframes
32. **#25** Detection redirections PSP
33. **#26** Throttling intelligent
34. **#27** Detection blocage anti-bot mid-checkout
35. **#45** Element stability check
36. **#49** Budget timeout global
37. **#50** Requetes reseau en attente avant submit
38. **#54** Iframe focus inter-champs
39. **#55** reCAPTCHA v3 invisible

### Priorite 3 (Qualite de vie)
40. **#8** Circuit breaker
41. **#11** Timeouts adaptatifs
42. **#12** Recovery apres crash navigateur
43. **#21** Formatage adaptatif par pays
44. **#28** Cookie consent mid-checkout
45. **#34** Funnel analytics par site
46. **#44** Shadow DOM piercing
47. **#47** Memory management inter-phases
48. **#48** Controle chargement images
49. **#52** Select2/Chosen/Tom Select
50. **#57** Nettoyage storage entre runs

### Priorite 4 (Nice-to-have)
51. **#10** OTP/SMS handler
52. **#15** Fallback navigateur automatique
53. **#18** Prefetch selecteurs phase N+1
54. **#19** Cache elements par phase
55. **#24** Gestion tokens paiement
56. **#31** Snapshot d'etat pour reprise
57. **#36** Rotation proxy sur blocage
58. **#37** Pre-check connectivite
59. **#59** Batch mode reuse navigateur

---

## Gestion site-specifique & PSP (#60-72)

_Lacunes identifiees par audit croise : site_configs/*.json, universal_checkout.py, psp_registry.json, bin_psp_matrix.json, checkout/phases/payment.py._

| # | Optimisation | Priorite | Fichier | Details |
|---|---|---|---|---|
| 60 | Flux de phases par plateforme | CRITIQUE | `universal_checkout.py`, `checkout_phases.py` | Toutes les plateformes forcees dans un modele generique 5 phases. Shopify=3 phases, PrestaShop=6, Magento=1 page AJAX |
| 61 | PSP detection integree au pipeline | CRITIQUE | `checkout_runner.py`, `checkout/phases/payment.py` | La detection PSP existe en 3 endroits mais n'est PAS injectee dans le config_loader. Aucune adaptation du comportement |
| 62 | PSP error code mapping | HAUTE | `checkout/error_handler.py`, `error_codes.py` | Erreurs matchers par texte uniquement. Pas de mapping Stripe decline_code, Adyen refusalReason, Mollie failureReason |
| 63 | BIN-to-PSP routing intelligent | HAUTE | `checkout_runner.py` | bin_psp_matrix.json contient les taux de succes par BIN/PSP mais les donnees sont INUTILISEES. Choisir le PSP optimal |
| 64 | Iframe orchestration par PSP | HAUTE | `injection_engine.py` | Detection iframe hardcodee par site. Pas de detection generique Stripe (3 iframes), Adyen (web component), Mollie (3 iframes) |
| 65 | Payment method auto-selection | HAUTE | `injection_engine.py`, `checkout_phases.py` | Pas de logique generique pour choisir carte vs PayPal vs Apple Pay vs Klarna selon la config et les options disponibles |
| 66 | Anti-fraud system adaptation | MOYENNE | `checkout_runner.py`, `site_health.py` | site_health.py detecte Riskified/Signifyd/Sift/Kount mais checkout_runner n'adapte PAS son comportement |
| 67 | Country-specific checkout variations | MOYENNE | `injection_engine.py`, `field_patterns.py` | Formatage adresse, telephone, code postal varies par pays. Actuellement hardcode par site |
| 68 | Shopify-specific handling | HAUTE | `universal_checkout.py` | Cart drawer, Shop Pay popup, checkout.liquid vs checkout extensibility API, discount codes |
| 69 | PrestaShop-specific handling | HAUTE | `universal_checkout.py` | 5-6 phases lineaires, guest vs login, carrier selection, condition acceptance, ps_checkout module |
| 70 | WooCommerce-specific handling | MOYENNE | `universal_checkout.py` | Formulaire AJAX single-page, update_order_review, billing/shipping toggle, coupon field |
| 71 | 3DS challenge flow par PSP | HAUTE | `injection_engine.py`, `checkout/phases/payment.py` | Stripe=iframe redirect, Adyen=modal/redirect, Mollie=redirect. Aucune automation 3DS existante |
| 72 | Site config auto-enrichment | MOYENNE | `checkout_runner.py`, `config_loader.py` | En mode universal, les quirks decouvertes (timeouts reels, PSP, platform) ne sont PAS persistees pour le prochain run |

---

### 60. Flux de phases par plateforme

- **Fichier** : `src/universal_checkout.py`, `src/checkout_phases.py`
- **Impact** : CRITIQUE - le modele generique 5 phases echoue sur les plateformes non-lineaires

Actuellement toutes les plateformes sont forcees dans le meme modele : product -> cart -> info -> shipping -> payment. Mais :
- **Shopify** : product -> cart -> checkout (formulaire unique 3 etapes dans la meme page)
- **PrestaShop** : product -> cart -> customer -> address -> shipping -> payment (6 etapes URL separees)
- **WooCommerce** : product -> cart -> checkout (formulaire AJAX, tout sur une page)
- **Magento** : product -> cart -> onepage checkout (AJAX multi-step dans une seule page)

```python
PLATFORM_PHASE_FLOWS = {
    "shopify": {
        "phases": ["add_to_cart", "cart_review", "checkout"],
        "checkout_type": "single_form",  # 3 sections dans un formulaire
        "phase_transitions": {
            "cart_review": {"trigger": "a[href='/checkout']", "wait": "form[data-customer-information]"},
            "checkout": {"trigger": None, "wait": None},  # Meme page, scroll/reveal
        },
        "quirks": {
            "country_full_name": True,  # "France" et pas "FR"
            "cart_drawer": True,  # Certains themes utilisent un drawer au lieu de /cart
            "skip_reload_on_phase5": True,
        },
    },
    "prestashop": {
        "phases": ["add_to_cart", "cart_review", "customer_info", "address", "shipping", "payment"],
        "checkout_type": "multi_page",  # Chaque phase = URL differente
        "phase_transitions": {
            "cart_review": {"trigger": "a.btn-primary[href*='controller=order']", "wait": "#cart-summary"},
            "customer_info": {"trigger": "a[href*='step=customer']", "wait": "#customer-form"},
            "address": {"trigger": "button[name='confirm-addresses']", "wait": "#delivery-address"},
            "shipping": {"trigger": "button[name='confirmDeliveryOption']", "wait": "#payment-option"},
            "payment": {"trigger": None, "wait": "#conditions-to-approve"},
        },
        "quirks": {
            "cgv_checkbox_required": True,  # Case "conditions generales" obligatoire
            "carrier_selection": True,  # Radio buttons pour le transporteur
            "ps_checkout_module": True,  # Module tiers possible (Stripe/PayPal natif)
        },
    },
    "woocommerce": {
        "phases": ["add_to_cart", "cart_review", "checkout"],
        "checkout_type": "ajax_form",  # Formulaire AJAX qui se valide en live
        "phase_transitions": {
            "cart_review": {"trigger": "a.checkout-button", "wait": "#billing_first_name"},
            "checkout": {"trigger": None, "wait": None},  # Meme page
        },
        "quirks": {
            "ajax_update": True,  # update_order_review AJAX apres chaque champ
            "billing_shipping_toggle": True,  # Case "livraison a une adresse differente"
            "coupon_field": True,  # Champ coupon souvent present
            "place_order_btn": "#place_order",  # Bouton soumission standard
        },
    },
    "magento": {
        "phases": ["add_to_cart", "cart_review", "checkout"],
        "checkout_type": "onepage_ajax",  # Un formulaire AJAX multi-step
        "phase_transitions": {
            "cart_review": {"trigger": "button.action.primary.checkout", "wait": "#shipping"},
            "checkout": {"trigger": "button.action.primary.action-save-address", "wait": "#payment"},
        },
        "quirks": {
            "knockout_js": True,  # Framework Knockout.js = lent a charger
            "long_ajax_timeout": True,  # 8-20s pour chaque transition
            "loader_overlay": True,  # Overlay "Loading..." frequent
        },
    },
}

def get_platform_flow(platform_name):
    """Retourne le flux de phases specifique a la plateforme."""
    flow = PLATFORM_PHASE_FLOWS.get(platform_name, PLATFORM_PHASE_FLOWS.get("generic"))
    return flow

def adapt_phases_to_platform(config, platform_name, logger):
    """Adapte les phases du checkout a la plateforme detectee."""
    flow = get_platform_flow(platform_name)
    if not flow:
        return config

    # Remplacer les phases generiques par les phases specifiques
    config["phases_order"] = flow["phases"]
    config["_checkout_type"] = flow["checkout_type"]
    config["_platform_quirks"] = flow.get("quirks", {})

    # Adapter les timeouts selon le type de checkout
    if flow["checkout_type"] == "onepage_ajax":
        config.setdefault("execution_settings", {})["phase_ready_timeout_ms"] = 15000
    elif flow["checkout_type"] == "multi_page":
        config.setdefault("execution_settings", {})["phase_ready_timeout_ms"] = 8000

    logger.write("PLATFORM", f"Flux adapte: {platform_name} ({len(flow['phases'])} phases, type={flow['checkout_type']})", "CYAN")
    return config
```

---

### 61. PSP detection integree au pipeline

- **Fichier** : `src/checkout_runner.py`, `src/checkout/phases/payment.py`
- **Impact** : CRITIQUE - la detection PSP existe mais n'est pas connectee

Le code detecte le PSP dans 3 endroits (recorder, site_health, payment phase) mais le checkout_runner n'utilise JAMAIS cette info. Resultat : les memes timeouts/strategies pour Stripe (rapide, 3 iframes) et Braintree (lent, iframe unique).

```python
class PSPDetector:
    """Detection unifiee du PSP sur la page."""

    PSP_SIGNATURES = {
        "stripe": {
            "scripts": ["js.stripe.com", "stripe.js"],
            "globals": ["Stripe", "stripe"],
            "iframes": ["iframe[src*='stripe.com']", "iframe[name*='__privateStripeFrame']"],
            "dom": ["[data-stripe]", ".StripeElement"],
        },
        "adyen": {
            "scripts": ["checkoutshopper-live.adyen.com", "adyen.com/checkoutshopper"],
            "globals": ["AdyenCheckout", "adyen"],
            "iframes": ["iframe[src*='adyen.com']"],
            "dom": [".adyen-checkout__card", "[class*='adyen-checkout']"],
        },
        "mollie": {
            "scripts": ["js.mollie.com"],
            "globals": ["Mollie"],
            "iframes": ["iframe[src*='mollie.com']"],
            "dom": ["[data-mollie]", "[data-testid*='mollie']"],
        },
        "braintree": {
            "scripts": ["braintreegateway.com", "braintree-web"],
            "globals": ["braintree", "BraintreeClient"],
            "iframes": ["iframe[src*='braintreegateway']"],
            "dom": ["[data-braintree]"],
        },
        "paypal": {
            "scripts": ["paypal.com/sdk", "paypalobjects.com"],
            "globals": ["paypal"],
            "iframes": ["iframe[src*='paypal.com']", "iframe[title*='PayPal']"],
            "dom": [".paypal-button", "[data-funding-source]"],
        },
        "checkout_com": {
            "scripts": ["checkout.com/frames", "cdn.checkout.com"],
            "globals": ["Frames"],
            "iframes": ["iframe[src*='checkout.com']"],
            "dom": ["[class*='cko-']"],
        },
        "square": {
            "scripts": ["squareup.com", "square.js"],
            "globals": ["Square", "SqPaymentForm"],
            "iframes": ["iframe[src*='squareup.com']"],
            "dom": ["[class*='sq-']"],
        },
    }

    @staticmethod
    def detect(page, logger):
        """Detecte le PSP sur la page courante. Retourne (psp_name, confidence, method)."""
        results = page.evaluate("""() => {
            const found = [];

            // 1. Scripts charges
            const scripts = [...document.querySelectorAll('script[src]')].map(s => s.src);

            // 2. Variables globales
            const globals = {};
            for (const key of ['Stripe', 'stripe', 'AdyenCheckout', 'adyen', 'Mollie',
                               'braintree', 'BraintreeClient', 'paypal', 'Frames', 'Square']) {
                try { globals[key] = typeof window[key] !== 'undefined'; } catch(e) {}
            }

            // 3. Iframes
            const iframes = [...document.querySelectorAll('iframe')].map(f => ({
                src: f.src || '', name: f.name || '', title: f.title || ''
            }));

            return { scripts, globals, iframes };
        }""")

        best_match = None
        best_confidence = 0

        for psp_name, signatures in PSPDetector.PSP_SIGNATURES.items():
            confidence = 0
            method = []

            # Check scripts
            for sig in signatures.get("scripts", []):
                if any(sig in s for s in results.get("scripts", [])):
                    confidence += 40
                    method.append("script")

            # Check globals
            for g in signatures.get("globals", []):
                if results.get("globals", {}).get(g):
                    confidence += 35
                    method.append("global")

            # Check iframes
            for iframe_sel in signatures.get("iframes", []):
                for iframe in results.get("iframes", []):
                    if any(part in iframe.get("src", "") or part in iframe.get("name", "")
                           for part in iframe_sel.replace("iframe[", "").replace("]", "").replace("src*=", "").replace("name*=", "").replace("'", "").split(",")):
                        confidence += 25
                        method.append("iframe")

            if confidence > best_confidence:
                best_confidence = confidence
                best_match = (psp_name, min(confidence, 100), method)

        if best_match:
            logger.write("PSP", f"Detecte: {best_match[0]} (confiance: {best_match[1]}%, via {', '.join(best_match[2])})", "CYAN")
            return best_match

        logger.write("PSP", "Aucun PSP reconnu - mode natif", "YELLOW")
        return ("native", 0, [])

    @staticmethod
    def get_psp_config(psp_name):
        """Retourne la configuration optimale pour le PSP detecte."""
        PSP_CONFIGS = {
            "stripe": {
                "iframe_count": 3,  # card, expiry, cvc (ou 1 si Stripe Elements)
                "iframe_wait_ms": 3000,
                "field_fill_delay_ms": 150,
                "expects_3ds": True,
                "3ds_type": "iframe_redirect",
                "avg_response_ms": 1850,
                "retry_on": ["rate_limit", "card_declined"],
            },
            "adyen": {
                "iframe_count": 0,  # Web components, pas d'iframes
                "uses_web_components": True,
                "iframe_wait_ms": 2000,
                "field_fill_delay_ms": 100,
                "expects_3ds": True,
                "3ds_type": "modal_or_redirect",
                "avg_response_ms": 1650,
                "retry_on": ["acquirer_error", "issuer_unavailable"],
            },
            "mollie": {
                "iframe_count": 3,  # cardNumber, cardHolder, expiryDate
                "iframe_wait_ms": 4000,  # Mollie est plus lent a charger
                "field_fill_delay_ms": 120,
                "expects_3ds": True,
                "3ds_type": "redirect",
                "avg_response_ms": 2100,
                "retry_on": ["failed", "expired"],
            },
            "braintree": {
                "iframe_count": 1,  # Iframe unique hosted fields
                "iframe_wait_ms": 5000,  # Le plus lent a initialiser
                "field_fill_delay_ms": 200,
                "expects_3ds": True,
                "3ds_type": "iframe_popup",
                "avg_response_ms": 2250,
                "retry_on": ["processor_declined", "gateway_rejected"],
            },
            "paypal": {
                "iframe_count": 1,  # Smart buttons dans iframe
                "iframe_wait_ms": 8000,  # PayPal est tres lent
                "field_fill_delay_ms": 150,
                "expects_popup": True,  # Ouvre un popup/nouvel onglet
                "popup_wait_ms": 15000,
                "retry_on": ["instrument_declined"],
            },
        }
        return PSP_CONFIGS.get(psp_name, {
            "iframe_count": 0,
            "iframe_wait_ms": 3000,
            "field_fill_delay_ms": 100,
        })

# Integration dans checkout_runner.execute_profile() :
# 1. Apres chargement de la page payment :
#    psp_name, confidence, _ = PSPDetector.detect(page, logger)
# 2. Injecter la config PSP :
#    psp_config = PSPDetector.get_psp_config(psp_name)
#    config["_psp"] = {"name": psp_name, "confidence": confidence, **psp_config}
# 3. Adapter les timeouts :
#    if psp_config.get("iframe_wait_ms"):
#        config["engine_settings"]["iframe_wait_for_ms"] = psp_config["iframe_wait_ms"]
```

---

### 62. PSP error code mapping

- **Fichier** : `src/checkout/error_handler.py`, `src/error_codes.py`
- **Impact** : HAUTE - les erreurs PSP sont toutes traitees comme du texte generique

Actuellement les erreurs sont detectees par text matching (`"card declined"`, `"carte refusee"`). Chaque PSP a ses propres codes d'erreur structurés qui permettent des decisions plus precises :

```python
PSP_ERROR_MAPPINGS = {
    "stripe": {
        # decline_code -> (categorie, action_recommandee)
        "card_declined": ("payment_refused", "retry_other_card"),
        "insufficient_funds": ("payment_refused", "retry_other_card"),
        "expired_card": ("card_invalid", "rotate_card"),
        "incorrect_cvc": ("card_invalid", "retry_same_card"),
        "processing_error": ("transient", "retry_after_delay"),
        "rate_limit": ("rate_limit", "backoff_exponential"),
        "authentication_required": ("3ds_required", "handle_3ds"),
        "card_not_supported": ("card_invalid", "rotate_card"),
        "currency_not_supported": ("config_error", "abort"),
        "testmode_decline": ("config_error", "check_api_keys"),
    },
    "adyen": {
        "Refused": ("payment_refused", "retry_other_card"),
        "Acquirer Error": ("transient", "retry_after_delay"),
        "Blocked Card": ("card_invalid", "rotate_card"),
        "Card Expired": ("card_invalid", "rotate_card"),
        "CVC Declined": ("card_invalid", "retry_same_card"),
        "Not enough balance": ("payment_refused", "retry_other_card"),
        "3d-secure": ("3ds_required", "handle_3ds"),
        "Issuer Unavailable": ("transient", "retry_after_delay"),
        "Invalid Card Number": ("card_invalid", "rotate_card"),
        "Fraud": ("fraud_block", "abort_site"),
    },
    "mollie": {
        "failed": ("payment_refused", "retry_other_card"),
        "canceled": ("user_cancel", "retry_same_card"),
        "expired": ("timeout", "retry_after_delay"),
        "invalid": ("card_invalid", "rotate_card"),
    },
    "braintree": {
        "processor_declined": ("payment_refused", "retry_other_card"),
        "gateway_rejected": ("fraud_block", "abort_site"),
        "authorization_expired": ("timeout", "retry_after_delay"),
    },
}

def map_psp_error(psp_name, error_text):
    """Mappe une erreur PSP vers une categorie et action."""
    mappings = PSP_ERROR_MAPPINGS.get(psp_name, {})

    # Chercher dans les codes du PSP
    error_lower = error_text.lower()
    for code, (category, action) in mappings.items():
        if code.lower() in error_lower:
            return {
                "psp": psp_name,
                "code": code,
                "category": category,
                "action": action,
                "retryable": action.startswith("retry"),
            }

    # Fallback sur le mapping generique existant (error_codes.py)
    return {
        "psp": psp_name,
        "code": "unknown",
        "category": "unknown",
        "action": "log_and_continue",
        "retryable": True,
    }

def should_rotate_card(psp_name, error_text):
    """Decide si on doit changer de carte apres cette erreur."""
    result = map_psp_error(psp_name, error_text)
    return result["action"] in ("rotate_card", "retry_other_card")

def should_abort_site(psp_name, error_text):
    """Decide si on doit abandonner ce site (fraud block, etc.)."""
    result = map_psp_error(psp_name, error_text)
    return result["action"] in ("abort_site", "abort")
```

---

### 63. BIN-to-PSP routing intelligent

- **Fichier** : `src/checkout_runner.py`
- **Impact** : HAUTE - les donnees BIN/PSP existent mais sont inutilisees

`data/bin_psp_matrix.json` contient les taux de succes par BIN et PSP (ex: BIN 424242 + Stripe = 99.1%, BIN 491653 + Worldpay = 95.2%). Ces donnees devraient guider le choix quand le site supporte plusieurs PSPs.

```python
import json

class BINRouter:
    """Utilise le BIN de la carte pour optimiser le routage PSP."""

    def __init__(self, matrix_path="data/bin_psp_matrix.json"):
        try:
            with open(matrix_path, "r") as f:
                self.matrix = json.load(f)
        except Exception:
            self.matrix = {}

    def get_best_psp(self, card_number, available_psps=None):
        """Retourne le meilleur PSP pour ce BIN parmi ceux disponibles."""
        bin6 = card_number[:6]
        bin_data = self.matrix.get("bins", {}).get(bin6, {})
        if not bin_data:
            return None

        psp_stats = bin_data.get("psp_performance", {})
        if not psp_stats:
            return None

        # Filtrer par PSPs disponibles sur le site
        candidates = psp_stats
        if available_psps:
            candidates = {k: v for k, v in psp_stats.items() if k in available_psps}

        if not candidates:
            return None

        # Trier par taux de succes
        best = max(candidates.items(), key=lambda x: x[1].get("success_rate", 0))
        return {
            "psp": best[0],
            "success_rate": best[1].get("success_rate", 0),
            "avg_time_ms": best[1].get("avg_time_ms", 0),
        }

    def get_3ds_behavior(self, card_number):
        """Retourne le comportement 3DS attendu pour ce BIN."""
        bin6 = card_number[:6]
        bin_data = self.matrix.get("bins", {}).get(bin6, {})
        return bin_data.get("3ds_behavior", "unknown")

    def should_expect_challenge(self, card_number):
        """Retourne True si le BIN declenche probablement un challenge 3DS."""
        behavior = self.get_3ds_behavior(card_number)
        return behavior in ("always_challenge", "sometimes_challenge")

# Usage dans checkout_runner :
# router = BINRouter()
# card = profile.get("card_number", "")
# best = router.get_best_psp(card, available_psps=["stripe", "adyen", "mollie"])
# if best:
#     logger.write("BIN", f"PSP optimal pour BIN {card[:6]}: {best['psp']} ({best['success_rate']}%)", "CYAN")
#     # Si le site offre un choix, selectionner ce PSP
```

---

### 64. Iframe orchestration par PSP

- **Fichier** : `src/injection_engine.py`
- **Impact** : HAUTE - chaque PSP a une structure d'iframes differente

Au lieu de hardcoder les selecteurs d'iframe par site_config, detecter automatiquement les iframes PSP et les remplir dans le bon ordre :

```python
PSP_IFRAME_LAYOUTS = {
    "stripe_elements": {
        # Stripe Elements : 1 iframe par champ
        "detect": "iframe[name*='__privateStripeFrame']",
        "fields": [
            {"name": "card_number", "iframe_pattern": "card-number", "input": "input[name='cardnumber']"},
            {"name": "expiry", "iframe_pattern": "card-expiry", "input": "input[name='exp-date']"},
            {"name": "cvc", "iframe_pattern": "card-cvc", "input": "input[name='cvc']"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
        "inter_field_delay_ms": 300,
    },
    "stripe_card_element": {
        # Stripe Card Element : 1 seule iframe, tous les champs
        "detect": "iframe[src*='elements-inner-card']",
        "fields": [
            {"name": "card_all", "iframe_pattern": "elements-inner-card",
             "input": "input[name='cardnumber']", "tab_between": True},
        ],
        "fill_order": ["card_all"],
    },
    "mollie_components": {
        "detect": "div[data-testid*='mollie-container'] iframe",
        "fields": [
            {"name": "card_number", "iframe_pattern": "cardNumber", "input": "input"},
            {"name": "card_holder", "iframe_pattern": "cardHolder", "input": "input"},
            {"name": "expiry", "iframe_pattern": "expiryDate", "input": "input"},
            {"name": "cvc", "iframe_pattern": "verificationCode", "input": "input"},
        ],
        "fill_order": ["card_number", "card_holder", "expiry", "cvc"],
        "inter_field_delay_ms": 400,
    },
    "braintree_hosted": {
        "detect": "iframe[id*='braintree-hosted-field']",
        "fields": [
            {"name": "card_number", "iframe_pattern": "number", "input": "input"},
            {"name": "expiry", "iframe_pattern": "expiration", "input": "input"},
            {"name": "cvc", "iframe_pattern": "cvv", "input": "input"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
        "inter_field_delay_ms": 350,
    },
    "adyen_web_components": {
        "detect": ".adyen-checkout__card",
        "uses_iframes": False,  # Adyen utilise des web components, pas des iframes
        "fields": [
            {"name": "card_number", "selector": ".adyen-checkout__card__cardNumber__input input", "input": "input"},
            {"name": "expiry", "selector": ".adyen-checkout__card__exp-date__input input", "input": "input"},
            {"name": "cvc", "selector": ".adyen-checkout__card__cvc__input input", "input": "input"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
    },
    "paypal_hosted_fields": {
        "detect": "iframe[title*='PayPal'], [data-funding-source='card']",
        "needs_activation": True,  # Cliquer "Debit or Credit Card" d'abord
        "activation_selector": "[data-funding-source='card']",
        "fields": [
            {"name": "card_number", "iframe_pattern": "card-number", "input": "input"},
            {"name": "expiry", "iframe_pattern": "expiration-date", "input": "input"},
            {"name": "cvc", "iframe_pattern": "cvv", "input": "input"},
        ],
        "fill_order": ["card_number", "expiry", "cvc"],
        "inter_field_delay_ms": 500,  # PayPal est lent
    },
}

def detect_psp_iframe_layout(page, logger):
    """Detecte automatiquement le layout d'iframes PSP sur la page."""
    for layout_name, layout in PSP_IFRAME_LAYOUTS.items():
        detect_sel = layout["detect"]
        el = page.query_selector(detect_sel)
        if el:
            logger.write("PSP_IFRAME", f"Layout detecte: {layout_name}", "CYAN")
            return layout_name, layout
    return None, None

def fill_psp_card_fields(page, card_data, layout, logger):
    """Remplit les champs carte en suivant le layout PSP detecte."""
    # Activation si necessaire (ex: PayPal "Debit or Credit Card")
    if layout.get("needs_activation"):
        btn = page.query_selector(layout["activation_selector"])
        if btn and btn.is_visible():
            btn.click()
            page.wait_for_timeout(2000)
            logger.write("PSP_IFRAME", "Activation du formulaire carte", "CYAN")

    card_values = {
        "card_number": card_data.get("card_number", ""),
        "card_holder": card_data.get("card_name", ""),
        "expiry": card_data.get("card_expiry", ""),
        "cvc": card_data.get("card_cvc", ""),
        "card_all": card_data.get("card_number", ""),  # Stripe single element
    }

    for field_name in layout.get("fill_order", []):
        field = next((f for f in layout["fields"] if f["name"] == field_name), None)
        if not field:
            continue

        value = card_values.get(field_name, "")
        if not value:
            continue

        if layout.get("uses_iframes", True) and "iframe_pattern" in field:
            # Mode iframe : chercher l'iframe par pattern
            iframes = page.query_selector_all("iframe")
            target_frame = None
            for iframe in iframes:
                src = iframe.get_attribute("src") or ""
                name = iframe.get_attribute("name") or ""
                iframe_id = iframe.get_attribute("id") or ""
                if field["iframe_pattern"] in src or field["iframe_pattern"] in name or field["iframe_pattern"] in iframe_id:
                    iframe.scroll_into_view_if_needed()
                    page.wait_for_timeout(200)
                    target_frame = page.frame(name=iframe.get_attribute("name")) if iframe.get_attribute("name") else None
                    if not target_frame:
                        for f in page.frames:
                            if field["iframe_pattern"] in (f.url or ""):
                                target_frame = f
                                break
                    break

            if target_frame:
                inp = target_frame.locator(field["input"])
                inp.click(timeout=3000)
                page.wait_for_timeout(150)
                for char in value:
                    page.keyboard.type(char, delay=random.randint(50, 120))
                logger.write("PSP_IFRAME", f"{field_name}: OK (iframe)", "GREEN")
            else:
                logger.write("PSP_IFRAME", f"{field_name}: iframe introuvable ({field['iframe_pattern']})", "RED")
        else:
            # Mode web component (Adyen) : selecteur direct
            sel = field.get("selector", field.get("input", ""))
            inp = page.query_selector(sel)
            if inp:
                inp.click()
                page.wait_for_timeout(100)
                inp.fill(value)
                logger.write("PSP_IFRAME", f"{field_name}: OK (direct)", "GREEN")

        # Delai inter-champs
        delay = layout.get("inter_field_delay_ms", 200)
        page.wait_for_timeout(delay + random.randint(0, 150))
```

---

### 65. Payment method auto-selection

- **Fichier** : `src/injection_engine.py`, `src/checkout_phases.py`
- **Impact** : HAUTE - beaucoup de sites offrent card/PayPal/Apple Pay et le choix n'est pas gere generiquement

```python
PAYMENT_METHOD_SELECTORS = {
    "card": {
        "detect": [
            "input[value='card']", "input[value='credit_card']", "input[value='cc']",
            "[data-payment-method='card']", "[class*='payment-card']",
            "label[for*='card']", "label[for*='credit']",
        ],
        "trigger": "input[type='radio'], label, button",
    },
    "paypal": {
        "detect": [
            "input[value='paypal']", "[data-payment-method='paypal']",
            "[class*='paypal']", "label[for*='paypal']",
            "[data-funding-source='paypal']",
        ],
        "trigger": "input[type='radio'], label, button",
    },
    "apple_pay": {
        "detect": [
            "input[value='apple_pay']", "[data-payment-method='apple_pay']",
            ".apple-pay-button", "[class*='apple-pay']",
        ],
        "trigger": "button, div",
    },
    "google_pay": {
        "detect": [
            "input[value='google_pay']", "[data-payment-method='google_pay']",
            ".gpay-button", "[class*='google-pay']",
        ],
        "trigger": "button, div",
    },
    "klarna": {
        "detect": [
            "input[value='klarna']", "[data-payment-method='klarna']",
            "[class*='klarna']", "label[for*='klarna']",
        ],
        "trigger": "input[type='radio'], label",
    },
    "ideal": {
        "detect": [
            "input[value='ideal']", "[data-payment-method='ideal']",
            "[class*='ideal']", "label[for*='ideal']",
        ],
        "trigger": "input[type='radio'], label",
    },
    "bancontact": {
        "detect": [
            "input[value='bancontact']", "[data-payment-method='bancontact']",
            "[class*='bancontact']",
        ],
        "trigger": "input[type='radio'], label",
    },
}

def detect_available_payment_methods(page, logger):
    """Detecte les methodes de paiement disponibles sur la page."""
    available = []
    for method_name, config in PAYMENT_METHOD_SELECTORS.items():
        for sel in config["detect"]:
            el = page.query_selector(sel)
            if el and el.is_visible():
                available.append(method_name)
                break
    logger.write("PAYMENT", f"Methodes disponibles: {', '.join(available) or 'aucune detectee'}", "CYAN")
    return available

def select_payment_method(page, preference, config, logger):
    """Selectionne la methode de paiement preferee parmi celles disponibles."""
    # Priorite : config > preference > default (card)
    preferred = config.get("payment_methods", {}).get("preferred", preference or "card")
    fallback_order = ["card", "paypal", "ideal", "bancontact", "klarna"]

    # Construire l'ordre de tentative
    order = [preferred] + [m for m in fallback_order if m != preferred]

    for method in order:
        selectors = PAYMENT_METHOD_SELECTORS.get(method, {})
        for sel in selectors.get("detect", []):
            el = page.query_selector(sel)
            if el and el.is_visible():
                # Cliquer sur l'element ou son label/radio parent
                el.click()
                page.wait_for_timeout(500)
                logger.write("PAYMENT", f"Methode selectionnee: {method}", "GREEN")
                return method

    logger.write("PAYMENT", "Aucune methode selectionnee, formulaire par defaut", "YELLOW")
    return None
```

---

### 66. Anti-fraud system adaptation

- **Fichier** : `src/checkout_runner.py`, `src/site_health.py`
- **Impact** : MOYENNE - les anti-fraud sont detectes mais le comportement n'est pas adapte

`site_health.py` detecte deja Riskified, Signifyd, Sift, Kount, Forter, etc. Mais le checkout_runner ignore cette info. Adapter le comportement pour eviter les flags :

```python
ANTI_FRAUD_ADAPTATIONS = {
    "riskified": {
        # Riskified analyse le device fingerprint et le comportement
        "min_session_duration_s": 30,  # Ne pas aller trop vite
        "mouse_movements_before_checkout": 10,
        "scroll_pattern": True,
        "typing_speed": "human_slow",  # Plus de variation
        "avoid_copy_paste": True,  # Ne pas utiliser clipboard pour les champs
    },
    "signifyd": {
        # Signifyd utilise device fingerprint + velocity check
        "min_session_duration_s": 20,
        "avoid_multiple_cards_same_session": True,
        "require_consistent_geo": True,  # IP locale = adresse saisie
    },
    "sift": {
        # Sift Science analyse le comportement en temps reel
        "min_time_on_page_s": 15,
        "simulate_product_browsing": True,  # Visiter la fiche produit avant d'ajouter
        "mouse_movements_before_checkout": 15,
    },
    "kount": {
        # Kount utilise device fingerprint et velocity
        "min_session_duration_s": 25,
        "avoid_fast_typing": True,
    },
    "forter": {
        # Forter analyse fortement le comportement souris/clavier
        "min_session_duration_s": 30,
        "mouse_movements_before_checkout": 20,
        "typing_speed": "human_variable",
        "simulate_reading_time": True,  # Pauses sur la page
    },
}

def adapt_behavior_for_antifraud(config, antifraud_systems, logger):
    """Adapte les parametres de comportement selon les systemes anti-fraud detectes."""
    if not antifraud_systems:
        return config

    adaptations = {}
    for system in antifraud_systems:
        system_config = ANTI_FRAUD_ADAPTATIONS.get(system.lower(), {})
        for key, value in system_config.items():
            # Prendre la valeur la plus restrictive
            if key in adaptations:
                if isinstance(value, (int, float)):
                    adaptations[key] = max(adaptations[key], value)
                elif isinstance(value, bool):
                    adaptations[key] = adaptations[key] or value
                else:
                    adaptations[key] = value
            else:
                adaptations[key] = value

    # Appliquer au config
    human = config.setdefault("human_behavior", {})
    if adaptations.get("typing_speed") == "human_slow":
        human["typing_delay_min"] = max(human.get("typing_delay_min", 30), 60)
        human["typing_delay_max"] = max(human.get("typing_delay_max", 80), 180)
    if adaptations.get("min_session_duration_s"):
        config.setdefault("execution_settings", {})["min_session_duration_s"] = adaptations["min_session_duration_s"]
    if adaptations.get("mouse_movements_before_checkout"):
        config["_antifraud_mouse_moves"] = adaptations["mouse_movements_before_checkout"]

    logger.write("ANTIFRAUD", f"Comportement adapte pour: {', '.join(antifraud_systems)}", "CYAN")
    return config

def simulate_human_browsing(page, config, logger):
    """Simule un comportement humain avant le checkout (anti-fraud)."""
    moves = config.get("_antifraud_mouse_moves", 0)
    if moves <= 0:
        return

    logger.write("ANTIFRAUD", f"Simulation comportement humain ({moves} mouvements)...", "CYAN")
    for i in range(moves):
        page.mouse.move(
            random.randint(100, 1200),
            random.randint(100, 700),
            steps=random.randint(3, 8)
        )
        page.wait_for_timeout(random.randint(200, 800))
        if i % 3 == 0:
            page.evaluate(f"window.scrollBy(0, {random.randint(-100, 200)})")
            page.wait_for_timeout(random.randint(500, 1500))
```

---

### 67. Country-specific checkout variations

- **Fichier** : `src/injection_engine.py`, `src/field_patterns.py`
- **Impact** : MOYENNE - chaque pays a des formats et champs specifiques

```python
COUNTRY_CHECKOUT_RULES = {
    "FR": {
        "phone_format": r"^(\+33|0)[1-9]\d{8}$",
        "phone_normalize": lambda p: "+33" + p.lstrip("0").lstrip("+33") if p else "",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "zip", "city"],
        "has_region": False,
        "vat_field": False,
        "state_required": False,
    },
    "US": {
        "phone_format": r"^\+?1?\d{10}$",
        "phone_normalize": lambda p: "+1" + re.sub(r'\D', '', p)[-10:] if p else "",
        "zip_format": r"^\d{5}(-\d{4})?$",
        "address_order": ["street", "city", "state", "zip"],
        "has_region": True,
        "state_type": "dropdown",  # Tous les sites US ont un dropdown d'etats
        "vat_field": False,
        "state_required": True,
    },
    "GB": {
        "phone_format": r"^(\+44|0)\d{10}$",
        "phone_normalize": lambda p: "+44" + p.lstrip("0").lstrip("+44") if p else "",
        "zip_format": r"^[A-Z]{1,2}\d[A-Z\d]?\s?\d[A-Z]{2}$",
        "address_order": ["street", "city", "county", "postcode"],
        "has_region": True,
        "state_type": "text",
        "vat_field": False,
        "county_required": True,
    },
    "DE": {
        "phone_format": r"^(\+49|0)\d{6,14}$",
        "phone_normalize": lambda p: "+49" + p.lstrip("0").lstrip("+49") if p else "",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "zip", "city"],
        "has_region": False,
        "vat_field": True,  # B2B frequent en Allemagne
    },
    "NL": {
        "phone_format": r"^(\+31|0)\d{9}$",
        "zip_format": r"^\d{4}\s?[A-Z]{2}$",
        "address_order": ["street", "house_number", "zip", "city"],
        "has_house_number": True,  # Champ numero de rue separe
    },
    "TR": {
        "phone_format": r"^(\+90|0)\d{10}$",
        "zip_format": r"^\d{5}$",
        "address_order": ["street", "district", "city", "zip"],
        "has_district": True,
        "tc_kimlik": True,  # Numero d'identite turc (11 chiffres)
        "city_dropdown": True,  # Villes en dropdown, pas en texte
    },
    "BE": {
        "phone_format": r"^(\+32|0)\d{8,9}$",
        "zip_format": r"^\d{4}$",
        "address_order": ["street", "zip", "city"],
        "bilingual": True,  # FR + NL
    },
}

def get_country_rules(country_code):
    """Retourne les regles checkout specifiques au pays."""
    return COUNTRY_CHECKOUT_RULES.get(country_code.upper(), {})

def normalize_phone_for_country(phone, country_code):
    """Normalise un numero de telephone selon le format du pays."""
    rules = get_country_rules(country_code)
    normalizer = rules.get("phone_normalize")
    if normalizer:
        return normalizer(phone)
    return phone

def validate_zip_for_country(zip_code, country_code):
    """Valide un code postal selon le format du pays."""
    rules = get_country_rules(country_code)
    pattern = rules.get("zip_format")
    if pattern:
        return bool(re.match(pattern, zip_code, re.IGNORECASE))
    return True

def get_extra_fields_for_country(country_code):
    """Retourne les champs supplementaires requis pour ce pays."""
    rules = get_country_rules(country_code)
    extra = []
    if rules.get("has_house_number"):
        extra.append("house_number")
    if rules.get("has_district"):
        extra.append("district")
    if rules.get("tc_kimlik"):
        extra.append("tc_kimlik")
    if rules.get("state_required"):
        extra.append("state")
    if rules.get("county_required"):
        extra.append("county")
    return extra
```

---

### 68. Shopify-specific handling

- **Fichier** : `src/universal_checkout.py`
- **Impact** : HAUTE - Shopify represente ~30% des sites e-commerce

```python
class ShopifyHandler:
    """Gestion specifique du checkout Shopify."""

    def __init__(self, page, logger):
        self.page = page
        self.logger = logger

    def detect_checkout_version(self):
        """Detecte si c'est Shopify Checkout Extensibility (v2) ou checkout.liquid (v1)."""
        return self.page.evaluate("""() => {
            // V2 (Extensibility) : React-based, utilise des web components
            if (document.querySelector('[id="checkout-main"]') ||
                document.querySelector('[data-shopify-checkout]')) {
                return 'v2_extensibility';
            }
            // V1 (checkout.liquid) : templates Liquid classiques
            if (document.querySelector('.step__footer') ||
                document.querySelector('[data-step]')) {
                return 'v1_liquid';
            }
            // Shop Pay
            if (document.querySelector('[data-shop-pay]') ||
                window.location.href.includes('shop.app')) {
                return 'shop_pay';
            }
            return 'unknown';
        }""")

    def handle_cart_drawer(self):
        """Gere le cart drawer (panier lateral) au lieu de la page /cart."""
        drawer_selectors = [
            "#CartDrawer", "[class*='cart-drawer']", "[class*='mini-cart']",
            "[data-cart-drawer]", "[class*='slide-cart']",
        ]
        for sel in drawer_selectors:
            drawer = self.page.query_selector(sel)
            if drawer and drawer.is_visible():
                # Chercher le bouton checkout dans le drawer
                checkout_btn = drawer.query_selector(
                    "a[href*='checkout'], button[name='checkout'], [class*='checkout']"
                )
                if checkout_btn:
                    checkout_btn.click()
                    self.logger.write("SHOPIFY", "Checkout depuis cart drawer", "GREEN")
                    return True
        return False

    def handle_discount_code(self, code):
        """Applique un code de reduction Shopify."""
        discount_selectors = [
            "#discount-code", "input[name='discount']",
            "[data-discount-field]", "#checkout_reduction_code",
        ]
        for sel in discount_selectors:
            field = self.page.query_selector(sel)
            if field and field.is_visible():
                field.fill(code)
                # Cliquer appliquer
                apply_btn = self.page.query_selector(
                    "button[class*='discount'], [data-discount-apply]"
                )
                if apply_btn:
                    apply_btn.click()
                    self.page.wait_for_timeout(2000)
                self.logger.write("SHOPIFY", f"Code promo applique: {code}", "GREEN")
                return True
        return False

    def handle_express_checkout(self):
        """Detecte et gere les options express (Shop Pay, Apple Pay, Google Pay)."""
        express_section = self.page.query_selector(
            "[class*='express-checkout'], [data-express-checkout]"
        )
        if not express_section:
            return []

        available = []
        if self.page.query_selector("[data-pay-button='shop_pay']"):
            available.append("shop_pay")
        if self.page.query_selector("[data-pay-button='apple_pay']"):
            available.append("apple_pay")
        if self.page.query_selector("[data-pay-button='google_pay']"):
            available.append("google_pay")

        self.logger.write("SHOPIFY", f"Express checkout: {', '.join(available)}", "CYAN")
        return available

    def wait_for_section_transition(self, target_section, timeout_ms=10000):
        """Attend la transition AJAX entre les sections du checkout Shopify."""
        section_selectors = {
            "information": "[data-step='contact_information']",
            "shipping": "[data-step='shipping_method']",
            "payment": "[data-step='payment_method']",
        }
        sel = section_selectors.get(target_section, "")
        if sel:
            try:
                self.page.wait_for_selector(sel, state="visible", timeout=timeout_ms)
                return True
            except Exception:
                self.logger.write("SHOPIFY", f"Timeout transition vers {target_section}", "YELLOW")
        return False
```

---

### 69. PrestaShop-specific handling

- **Fichier** : `src/universal_checkout.py`
- **Impact** : HAUTE - PrestaShop est la plateforme la plus complexe (6 etapes)

```python
class PrestaShopHandler:
    """Gestion specifique du checkout PrestaShop."""

    def __init__(self, page, logger):
        self.page = page
        self.logger = logger

    def detect_version(self):
        """Detecte la version PrestaShop (1.6, 1.7, 8.x)."""
        return self.page.evaluate("""() => {
            if (window.PrestaShop) {
                const v = window.PrestaShop.prestashop_version || '';
                if (v.startsWith('8.')) return '8.x';
                if (v.startsWith('1.7')) return '1.7';
                if (v.startsWith('1.6')) return '1.6';
                return v || '1.7_inferred';
            }
            if (window.prestashop) return '1.7_modern';
            // Heuristic: 1.6 utilise des IDs en "uniform-" et des layouts differents
            if (document.querySelector('[id^="uniform-"]')) return '1.6';
            return 'unknown';
        }""")

    def handle_cgv_checkbox(self):
        """Coche la case conditions generales de vente (obligatoire sur PrestaShop)."""
        cgv_selectors = [
            "#conditions-to-approve input[type='checkbox']",
            "input[name='conditions_to_approve[terms-and-conditions]']",
            "#cgv", "#conditions_to_approve",
        ]
        for sel in cgv_selectors:
            cb = self.page.query_selector(sel)
            if cb:
                if not cb.is_checked():
                    cb.click()
                    self.logger.write("PRESTASHOP", "CGV cochees", "GREEN")
                return True
        return False

    def handle_carrier_selection(self, preference="cheapest"):
        """Selectionne le transporteur sur la page livraison."""
        carriers = self.page.query_selector_all(
            ".delivery-option input[type='radio'], input[name='delivery_option']"
        )
        if not carriers:
            return False

        if preference == "cheapest":
            # Extraire les prix et prendre le moins cher
            best = None
            best_price = float('inf')
            for carrier in carriers:
                label = carrier.evaluate("""el => {
                    const row = el.closest('.delivery-option, tr, .carrier');
                    return row ? row.textContent : '';
                }""")
                prices = re.findall(r'(\d+[.,]\d+)', label)
                if prices:
                    price = float(prices[0].replace(',', '.'))
                    if price < best_price:
                        best_price = price
                        best = carrier
            if best:
                best.click()
                self.logger.write("PRESTASHOP", f"Transporteur le moins cher: {best_price}€", "GREEN")
                return True

        # Fallback : premier transporteur
        if carriers:
            carriers[0].click()
            return True
        return False

    def handle_ps_checkout_module(self):
        """Detecte si le module ps_checkout est utilise (Stripe/PayPal natif PrestaShop)."""
        return self.page.evaluate("""() => {
            return !!(document.querySelector('#ps_checkout-hosted-fields') ||
                     document.querySelector('[data-module-name="ps_checkout"]') ||
                     window.ps_checkout);
        }""")

    def confirm_address(self):
        """Clique sur le bouton de confirmation d'adresse specifique PrestaShop."""
        confirm_btns = [
            "button[name='confirm-addresses']",
            ".js-address-form button[type='submit']",
            "#delivery-address button.continue",
        ]
        for sel in confirm_btns:
            btn = self.page.query_selector(sel)
            if btn and btn.is_visible():
                btn.click()
                self.page.wait_for_timeout(1500)
                self.logger.write("PRESTASHOP", "Adresse confirmee", "GREEN")
                return True
        return False
```

---

### 70. WooCommerce-specific handling

- **Fichier** : `src/universal_checkout.py`
- **Impact** : MOYENNE - WooCommerce utilise un formulaire AJAX qui se met a jour en live

```python
class WooCommerceHandler:
    """Gestion specifique du checkout WooCommerce."""

    def __init__(self, page, logger):
        self.page = page
        self.logger = logger

    def wait_for_ajax_update(self, timeout_ms=5000):
        """Attend que WooCommerce finisse de mettre a jour le formulaire (update_order_review)."""
        # WooCommerce ajoute/enleve une classe "processing" pendant les updates AJAX
        try:
            self.page.wait_for_function("""() => {
                const form = document.querySelector('.woocommerce-checkout');
                return form && !form.classList.contains('processing');
            }""", timeout=timeout_ms)
            return True
        except Exception:
            return False

    def handle_billing_shipping_toggle(self, same_address=True):
        """Gere la case 'livrer a une adresse differente'."""
        toggle = self.page.query_selector("#ship-to-different-address-checkbox")
        if toggle:
            if same_address and toggle.is_checked():
                toggle.click()  # Decocher = meme adresse
            elif not same_address and not toggle.is_checked():
                toggle.click()  # Cocher = adresse differente
            self.page.wait_for_timeout(500)
            self.wait_for_ajax_update()

    def handle_coupon(self, code):
        """Applique un code coupon WooCommerce."""
        toggle_link = self.page.query_selector(".woocommerce-form-coupon-toggle a")
        if toggle_link:
            toggle_link.click()
            self.page.wait_for_timeout(500)

        coupon_field = self.page.query_selector("#coupon_code")
        if coupon_field and coupon_field.is_visible():
            coupon_field.fill(code)
            apply_btn = self.page.query_selector("button[name='apply_coupon']")
            if apply_btn:
                apply_btn.click()
                self.page.wait_for_timeout(2000)
                self.wait_for_ajax_update()
                self.logger.write("WOOCOMMERCE", f"Coupon applique: {code}", "GREEN")
                return True
        return False

    def select_payment_gateway(self, gateway="stripe"):
        """Selectionne la passerelle de paiement WooCommerce."""
        gateway_map = {
            "stripe": "payment_method_stripe",
            "paypal": "payment_method_ppec_paypal",
            "braintree": "payment_method_braintree_credit_card",
            "mollie": "payment_method_mollie_wc_gateway_creditcard",
            "bacs": "payment_method_bacs",
            "cod": "payment_method_cod",
        }
        radio_id = gateway_map.get(gateway, f"payment_method_{gateway}")
        radio = self.page.query_selector(f"#{radio_id}")
        if radio:
            radio.click()
            self.page.wait_for_timeout(500)
            self.wait_for_ajax_update()
            self.logger.write("WOOCOMMERCE", f"Gateway: {gateway}", "GREEN")
            return True
        return False

    def submit_order(self):
        """Soumet la commande WooCommerce."""
        btn = self.page.query_selector("#place_order")
        if btn:
            btn.scroll_into_view_if_needed()
            self.page.wait_for_timeout(300)
            btn.click()
            return True
        return False
```

---

### 71. 3DS challenge flow par PSP

- **Fichier** : `src/injection_engine.py`, `src/checkout/phases/payment.py`
- **Impact** : HAUTE - les 3DS sont la premiere cause d'echec en production

Chaque PSP gere le 3DS differemment. Actuellement le code a un flag `3ds_required: true` mais AUCUNE automation :

```python
class ThreeDSHandler:
    """Gestion du challenge 3D Secure selon le PSP."""

    PSP_3DS_PATTERNS = {
        "stripe": {
            "detect": [
                "iframe[src*='stripe.com/3d']",
                "iframe[name*='__privateStripeFrame'][src*='3ds']",
                "iframe[src*='hooks.stripe.com']",
            ],
            "type": "iframe",
            "challenge_indicator": "[data-testid='challenge-container']",
        },
        "adyen": {
            "detect": [
                "iframe[src*='adyen.com/checkoutshopper']",
                ".adyen-checkout__threeds2",
                "[class*='ThreeDS2']",
            ],
            "type": "modal_or_redirect",
            "challenge_indicator": ".adyen-checkout__threeds2__challenge",
        },
        "mollie": {
            "detect": [],
            "type": "redirect",  # Mollie redirige toujours vers une page externe
            "redirect_patterns": ["mollie.com/checkout", "3dsecure"],
        },
        "braintree": {
            "detect": [
                "iframe[src*='songbirdstag']",
                "iframe[id*='Cardinal']",
                "[class*='cardinal']",
            ],
            "type": "iframe_popup",
        },
        "checkout_com": {
            "detect": [
                "iframe[src*='checkout.com/3ds']",
            ],
            "type": "iframe",
        },
    }

    def __init__(self, page, psp_name, logger):
        self.page = page
        self.psp_name = psp_name
        self.logger = logger
        self.patterns = self.PSP_3DS_PATTERNS.get(psp_name, {})

    def detect_3ds_challenge(self, timeout_ms=10000):
        """Detecte si un challenge 3DS est apparu."""
        # 1. Verifier les iframes/elements specifiques au PSP
        for sel in self.patterns.get("detect", []):
            el = self.page.query_selector(sel)
            if el:
                self.logger.write("3DS", f"Challenge detecte ({self.psp_name}): {sel[:40]}", "CYAN")
                return {"type": "iframe", "selector": sel}

        # 2. Verifier un redirect 3DS
        current_url = self.page.url.lower()
        redirect_patterns = self.patterns.get("redirect_patterns", [
            "3dsecure", "3ds2", "acs", "authentication", "secure.payment",
        ])
        for pattern in redirect_patterns:
            if pattern in current_url:
                self.logger.write("3DS", f"Redirect 3DS detecte: {current_url[:60]}", "CYAN")
                return {"type": "redirect", "url": self.page.url}

        # 3. Verifier un popup
        pages = self.page.context.pages
        if len(pages) > 1:
            for p in pages:
                if p != self.page and any(pat in p.url.lower() for pat in redirect_patterns):
                    self.logger.write("3DS", f"Popup 3DS detecte: {p.url[:60]}", "CYAN")
                    return {"type": "popup", "page": p}

        return None

    def wait_for_3ds_completion(self, timeout_ms=120000):
        """Attend que le challenge 3DS soit complete (manuellement ou par addon OTP)."""
        self.logger.write("3DS", f"Attente completion 3DS (timeout: {timeout_ms/1000:.0f}s)...", "YELLOW")
        start = time.time()
        deadline = start + timeout_ms / 1000

        while time.time() < deadline:
            # Verifier si on est revenu sur le site marchand
            challenge = self.detect_3ds_challenge(timeout_ms=1000)
            if challenge is None:
                elapsed = time.time() - start
                self.logger.write("3DS", f"Challenge complete ({elapsed:.1f}s)", "GREEN")
                return True

            # Si c'est un redirect, verifier qu'on est revenu
            if challenge["type"] == "redirect":
                # Le 3DS est toujours en cours
                pass

            time.sleep(2)

        self.logger.write("3DS", "Timeout 3DS", "RED")
        return False

    def fill_otp_if_present(self, otp_code):
        """Remplit le champ OTP dans l'iframe 3DS si present."""
        challenge = self.detect_3ds_challenge()
        if not challenge:
            return False

        otp_selectors = [
            "input[name*='otp']", "input[name*='password']",
            "input[type='tel']", "input[type='password']",
            "input[placeholder*='code']", "input[placeholder*='OTP']",
            "input[id*='otp']", "input[id*='code']",
        ]

        if challenge["type"] == "iframe":
            # Chercher l'OTP dans l'iframe 3DS
            for frame in self.page.frames:
                for sel in otp_selectors:
                    inp = frame.query_selector(sel)
                    if inp and inp.is_visible():
                        inp.fill(otp_code)
                        frame.keyboard.press("Enter")
                        self.logger.write("3DS", "OTP saisi dans iframe 3DS", "GREEN")
                        return True

        elif challenge["type"] == "popup":
            popup_page = challenge["page"]
            for sel in otp_selectors:
                inp = popup_page.query_selector(sel)
                if inp and inp.is_visible():
                    inp.fill(otp_code)
                    popup_page.keyboard.press("Enter")
                    self.logger.write("3DS", "OTP saisi dans popup 3DS", "GREEN")
                    return True

        return False
```

---

### 72. Site config auto-enrichment

- **Fichier** : `src/checkout_runner.py`, `src/config_loader.py`
- **Impact** : MOYENNE - les infos decouvertes en mode universal ne sont pas sauvegardees

Quand un checkout tourne en mode universal (sans config), il decouvre : la plateforme, le PSP, les timeouts reels, les quirks. Mais ces infos sont perdues au prochain run. Les persister automatiquement :

```python
import json
import os
from datetime import datetime

class ConfigAutoEnricher:
    """Sauvegarde les donnees decouvertes pendant un run universal pour le prochain run."""

    def __init__(self, domain, config_dir="site_configs", logger=None):
        self.domain = domain
        self.config_dir = config_dir
        self.logger = logger
        self.discovered = {}

    def record_platform(self, platform_name, confidence):
        """Enregistre la plateforme detectee."""
        self.discovered["_platform"] = platform_name
        self.discovered["_platform_confidence"] = confidence

    def record_psp(self, psp_name, confidence):
        """Enregistre le PSP detecte."""
        self.discovered["_psp_detected"] = psp_name
        self.discovered["_psp_confidence"] = confidence

    def record_timeout(self, phase_name, actual_ms):
        """Enregistre le timeout reel observe pour une phase."""
        timeouts = self.discovered.setdefault("_observed_timeouts", {})
        existing = timeouts.get(phase_name, [])
        existing.append(actual_ms)
        timeouts[phase_name] = existing

    def record_quirk(self, quirk_name, value=True):
        """Enregistre un quirk decouverte (ex: cgv_checkbox, cart_drawer, etc.)."""
        quirks = self.discovered.setdefault("_quirks", {})
        quirks[quirk_name] = value

    def record_antifraud(self, systems):
        """Enregistre les systemes anti-fraud detectes."""
        self.discovered["_antifraud_systems"] = systems

    def record_field_selector_success(self, field_name, selector, method):
        """Enregistre un selecteur qui a fonctionne (pour auto-healing)."""
        selectors = self.discovered.setdefault("_working_selectors", {})
        selectors[field_name] = {"selector": selector, "method": method}

    def save(self):
        """Sauvegarde les donnees decouvertes dans un fichier _auto_enriched."""
        if not self.discovered:
            return

        filename = f"{self.domain.replace('.', '_')}_auto_enriched.json"
        filepath = os.path.join(self.config_dir, filename)

        # Charger l'enrichissement existant s'il existe
        existing = {}
        if os.path.exists(filepath):
            try:
                with open(filepath, "r") as f:
                    existing = json.load(f)
            except Exception:
                pass

        # Merger les nouvelles donnees
        existing.update(self.discovered)
        existing["_last_enriched"] = datetime.now().isoformat()
        existing["_enrichment_count"] = existing.get("_enrichment_count", 0) + 1

        # Calculer les timeouts moyens
        timeouts = existing.get("_observed_timeouts", {})
        for phase, values in timeouts.items():
            if isinstance(values, list) and len(values) > 1:
                # Garder les 10 derniers et calculer la moyenne
                values = values[-10:]
                existing.setdefault("_recommended_timeouts", {})[phase] = int(
                    sum(values) / len(values) * 1.3  # +30% de marge
                )

        with open(filepath, "w") as f:
            json.dump(existing, f, indent=2, ensure_ascii=False)

        if self.logger:
            self.logger.write("ENRICH", f"Config auto-enrichie sauvee: {filename} ({len(self.discovered)} champs)", "GREEN")

# Usage dans checkout_runner, en fin de run :
# enricher = ConfigAutoEnricher(domain, logger=logger)
# enricher.record_platform("shopify", 95)
# enricher.record_psp("stripe", 90)
# enricher.record_quirk("cart_drawer", True)
# enricher.save()
#
# Au prochain run, config_loader charge d'abord le _auto_enriched.json comme base
```

---

## Priorites d'implementation (mise a jour)

### Priorite 0 (Fiabilite critique)
1. **#1** Field-level retry effectif
2. **#2** Integration ErrorHandler dans fill_field
3. **#3** Detection et handling 3DS
4. **#4** Handling popups/onglets paiement
5. **#16** Auto-healing selecteurs runtime
6. **#23** Strategie par PSP
7. **#38** Stale element retry
8. **#39** Double-submit prevention
9. **#60** Flux de phases par plateforme
10. **#61** PSP detection integree au pipeline

### Priorite 1 (Impact fort)
11. **#5** Wait navigation apres payment submit
12. **#13** Validation pre-checkout
13. **#14** Post-checkout verification
14. **#20** Validation pre-injection des valeurs
15. **#22** Nettoyage champs pre-remplis
16. **#29** Machine a etats checkout
17. **#30** Degradation gracieuse
18. **#32** Detection panier vide mid-checkout
19. **#33** Screenshot sur echec
20. **#35** Rapport de fin de run structure
21. **#40** Iframe lifecycle monitoring
22. **#41** Element overlay detection
23. **#42** Honeypot field detection
24. **#43** JS error monitoring
25. **#46** Blocage requetes inutiles
26. **#51** Address autocomplete (Google Places)
27. **#53** Session keepalive
28. **#56** Verification prix avant paiement
29. **#58** Selection methode de livraison
30. **#62** PSP error code mapping
31. **#63** BIN-to-PSP routing intelligent
32. **#64** Iframe orchestration par PSP
33. **#65** Payment method auto-selection
34. **#68** Shopify-specific handling
35. **#69** PrestaShop-specific handling
36. **#71** 3DS challenge flow par PSP

### Priorite 2 (Robustesse)
37. **#6** Exponential backoff
38. **#7** Detection page crash/blank
39. **#9** Detection erreur HTTP specifique
40. **#17** Recherche parallele iframes
41. **#25** Detection redirections PSP
42. **#26** Throttling intelligent
43. **#27** Detection blocage anti-bot mid-checkout
44. **#45** Element stability check
45. **#49** Budget timeout global
46. **#50** Requetes reseau en attente avant submit
47. **#54** Iframe focus inter-champs
48. **#55** reCAPTCHA v3 invisible
49. **#66** Anti-fraud system adaptation
50. **#67** Country-specific checkout variations
51. **#70** WooCommerce-specific handling

### Priorite 3 (Qualite de vie)
52. **#8** Circuit breaker
53. **#11** Timeouts adaptatifs
54. **#12** Recovery apres crash navigateur
55. **#21** Formatage adaptatif par pays
56. **#28** Cookie consent mid-checkout
57. **#34** Funnel analytics par site
58. **#44** Shadow DOM piercing
59. **#47** Memory management inter-phases
60. **#48** Controle chargement images
61. **#52** Select2/Chosen/Tom Select
62. **#57** Nettoyage storage entre runs
63. **#72** Site config auto-enrichment

### Priorite 4 (Nice-to-have)
64. **#10** OTP/SMS handler
65. **#15** Fallback navigateur automatique
66. **#18** Prefetch selecteurs phase N+1
67. **#19** Cache elements par phase
68. **#24** Gestion tokens paiement
69. **#31** Snapshot d'etat pour reprise
70. **#36** Rotation proxy sur blocage
71. **#37** Pre-check connectivite
72. **#59** Batch mode reuse navigateur

---

## Voir aussi

- **Qualite de capture / recording** : [plans/optimisation-site-recorder.md](optimisation-site-recorder.md) (items form_scan, scoring selecteurs, dropdowns custom, dry-run, etc.)
