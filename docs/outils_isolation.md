# Outils pour l’isolation et l’indétectabilité

Ce document compare les options (stack actuelle vs alternatives) et liste les **outils complémentaires** possibles pour renforcer l’isolation et l’indétectabilité, en gardant cet objectif en priorité.

---

## 1. Stack actuelle : Camoufox + Playwright

### Pourquoi c’est un bon choix pour ton objectif

| Critère | Camoufox |
|--------|----------|
| **Injection fingerprint** | Au niveau **C++** (moteur Firefox), pas en JavaScript → pas de hijacking détectable (`toString()`, `getOwnPropertyDescriptor`, etc.). |
| **Automation invisible** | Playwright/Juggler **sandboxé** : le code d’automation n’est pas exposé à la page (`window.__playwright__` etc. absent). |
| **Protocole** | **Juggler** (Firefox), pas CDP → pas de traces type `navigator.webdriver` / ChromeDriver. |
| **Fingerprint réaliste** | **BrowserForge** : distribution type “marché réel” (OS, résolutions, GPU, etc.), cohérence entre paramètres. |
| **Comportement** | Mouvements souris humanisés (C++), option `humanize` ; délais de frappe, typos, retries clics ; **intervalle minimal entre navigations** (`min_navigation_interval_seconds`) ; **trajectoire souris avant clic** (`mouse_move_before_click`) pour micro-mouvements réalistes. |
| **Une instance par run** | Chaque profil = un seul `Camoufox()` puis fermeture → **isolation complète** entre profils (pas de contexte partagé). |

Limitation connue (doc Camoufox 2026) : des **incohérences de fingerprint** peuvent encore exister ; les anti-bots les testent en continu. Le projet compense en fixant **écran / fenêtre / timezone / locale** par profil (fingerprint stable et cohérent dans `metadata.json`).

**Verdict** : pour “isolation + indétectabilité en premier”, Camoufox est parmi les **meilleures options open-source** : injection profonde, pas de Chrome/CDP, une instance par profil.

---

## 2. Alternatives (remplacement possible)

### 2.1 Chrome / CDP (Nodriver, undetected-chromedriver, Playwright stealth)

| Outil | Idée | Pour l’isolation / indétectabilité |
|------|------|-------------------------------------|
| **undetected-chromedriver** | Patch du binaire Chrome pour limiter la détection. | Détection de plus en plus rapide par les anti-bots ; maintenance lourde ; **CDP exposé** (traces d’automation). |
| **Nodriver** | Successeur “undetected”, parle en CDP direct (pas de WebDriver). | Mieux que UC, mais reste **Chrome + CDP** : les WAF testent spécifiquement les empreintes V8/Chrome. |
| **Playwright + playwright-stealth** | Plugin pour masquer certains signaux. | **Injection en JS** : contournable ; pas au niveau moteur ; peut retarder sur les nouvelles détections. |

**Conclusion** : pour **priorité isolation + indétectabilité**, remplacer Camoufox par une stack Chrome/CDP ou “stealth plugin” est en général **moins robuste** (CDP détectable, Chrome très ciblé, pas d’injection C++). À envisager seulement si tu vises un écosystème 100 % Chrome (extensions, etc.).

---

### 2.2 Services managés (Browserbase, etc.)

| Service | Idée | Pour l’isolation / indétectabilité |
|---------|------|-------------------------------------|
| **Browserbase** | Navigateurs Chrome managés, mode “stealth”, API Playwright/Puppeteer. | Bon taux de passage sur sites protégés ; **Chrome** ; fingerprint géré par eux ; **coût**, données chez un tiers. |
| **Autres (Bright Data, ScraperAPI, etc.)** | Scraping / browsers dans le cloud. | Souvent orientés scraping que multi-comptes / profils isolés ; à évaluer au cas par cas. |

**Conclusion** : utiles si tu veux déléguer l’infra et accepter Chrome + coût. Pour **contrôle total et isolation par profil** (fingerprint fixe par profil, pas de partage), garder **Camoufox en local** reste plus aligné avec ton objectif.

---

### 2.3 Navigateurs “anti-detect” commerciaux (Multilogin, GoUndetected, Incogniton, Kameleo…)

- **Multilogin, Incogniton, etc.** : logiciels dédiés multi-profils, fingerprint par profil, souvent avec API.
- **Avantages** : beaucoup de paramètres (canvas, WebGL, timezone, etc.), support, mises à jour.
- **Inconvénients** : **payant**, pas open-source, stack fermée ; l’automation (Playwright/Puppeteer) se branche dessus, tu dépends de leur moteur.

**Conclusion** : option si tu veux un “tout-en-un” commercial et que le coût est acceptable. Pour un stack **open, une instance par profil, fingerprint sous ton contrôle**, Camoufox reste plus adapté.

---

### 2.4 Autres projets open-source (Chameleon, etc.)

- **Chameleon** (GitHub) : navigateur anti-detect “recherche”, isolation de profils, proxy, forensics. Projet de recherche, à évaluer (maturité, maintenance, API Python/Playwright).

**Conclusion** : à suivre pour idées ou évolution ; pas de recommandation de remplacement tant que la maturité et la doc ne sont pas au niveau de Camoufox pour ton usage.

---

## 3. Outils complémentaires (garder Camoufox, renforcer isolation / indétectabilité)

Sans changer de stack, tu peux ajouter ou renforcer :

### 3.1 WebRTC : éviter la fuite d’IP réelle

- Avec un **proxy**, le trafic HTTP passe par le proxy, mais **WebRTC** peut exposer ton IP réelle (STUN/TURN).
- **Camoufox** permet de forcer les IP WebRTC via la config : `webrtc:ipv4`, `webrtc:ipv6` (doc [camoufox.com/python/config](https://camoufox.com/python/config)).
- **Implémenté dans le projet** : quand un profil a un proxy, `checkout.py` récupère l’IP vue via ce proxy (requête vers `global_settings.public_ip_service` via le proxy) et l’ajoute à la config Camoufox (`webrtc:ipv4`). WebRTC est donc cohérent avec le proxy → pas de fuite d’IP réelle.

### 3.2 Proxy : type et cohérence

- **Résidentiels** (ou IP “résidentielles”) : souvent moins flagués que datacenter ; cohérence **pays proxy = pays profil** (timezone, locale déjà gérés dans ton projet).
- **Pays / ville** : si le proxy est géolocalisé, idéalement **timezone** et **locale** du profil correspondent (déjà le cas avec `get_timezone_from_country(country)` et `locale:region`).
- **Un proxy par profil** (ou par “identité”) : pas de partage d’IP entre profils pour éviter le lien par IP.

### 3.3 Cohérence IP ↔ timezone ↔ langue

- Déjà en place : timezone et locale selon le **pays du profil**.
- À respecter : si tu utilises un proxy, **même pays (ou même zone)** que le pays du profil pour éviter incohérence IP / timezone / langue détectable.

### 3.4 Virtual display (headless)

- La doc Camoufox mentionne un mode **virtual display** si le headless “fuit” un jour (indices de VM/headless).
- **Implémenté** : dans `app_config.json`, `browser.headless` peut être `false`, `true`, ou `"virtual"`. Si `"virtual"` et que tu es sous **Linux** (Xvfb installé : `sudo apt-get install xvfb`), Camoufox est lancé avec `headless="virtual"`. Sous Windows, `"virtual"` équivaut à `true` avec un message.

### 3.5 CAPTCHA / challenges

- **Détection** : le bot détecte les pages Cloudflare / CAPTCHA (sélecteurs + texte type "Checking your browser", "Just a moment"). Config dans `execution_settings.challenge_detection` (par site).
- **Action par défaut** : `pause_manual` — le bot s’arrête et demande de résoudre le challenge dans le navigateur puis d’appuyer sur Entrée.
- **Résolution automatique (optionnel)** : avec **2captcha** pour Cloudflare **Turnstile** :
  1. Installer : `pip install 2captcha-python`
  2. Créer un compte sur [2captcha.com](https://2captcha.com/) et récupérer une clé API (payant).
  3. Définir la clé : variable d’environnement `CAPTCHA_API_KEY` ou dans la config du site `challenge_detection.api_key`.
  4. Dans `challenge_detection` du site (ex. norev.json) : `"solver": "2captcha"`. Si un widget Turnstile est trouvé (sitekey), le bot envoie la requête à 2captcha, reçoit le token et l’injecte dans la page. En cas d’échec ou si ce n’est pas un Turnstile, retombe en pause manuelle.
- La page "Checking your browser" sans widget Turnstile visible ne peut pas être résolue par 2captcha (il faudrait intercepter des paramètres côté page) ; dans ce cas, résolution manuelle uniquement.
- **FlareSolverr (gratuit, open-source)** : spécialiste Cloudflare "Checking your browser". Lancer FlareSolverr (Docker : `docker run -p 8191:8191 flaresolverr/flaresolverr`), puis dans `challenge_detection` : `"solvers": ["flaresolverr", "2captcha"]` et `"flaresolverr_url": "http://localhost:8191/v1"`. Le bot envoie l’URL bloquée à FlareSolverr, récupère les cookies, les injecte dans Camoufox et recharge. On peut cumuler : FlareSolverr en premier (gratuit), puis 2captcha si Turnstile, puis pause manuelle.
- **Tous les solvers gratuits intégrés** : chaîne par défaut `"solvers": ["flaresolverr", "recaptcha_audio", "tesseract"]` (sans 2captcha). **FlareSolverr** (Cloudflare "Checking your browser"), **recaptcha_audio** (reCAPTCHA v2 via option Audio + Google SpeechRecognition gratuit), **tesseract** (captchas image / texte déformé via Tesseract OCR). Dépendances optionnelles : `pip install -r requirements-optional.txt` (SpeechRecognition, pydub, pytesseract, Pillow) ; FlareSolverr en Docker ; Tesseract OCR installé sur le système. En échec de tous les solvers auto, retombe sur `action: pause_manual`.

### 3.6 Vérification de fingerprint (optionnel)

- **PixelScan**, **BrowserScan**, **IPhey** : testent des centaines de paramètres (dont WebRTC, cohérence UA / platform / résolution, etc.). **Implémenté** : menu launcher [10] ou `python checkout.py --fingerprint-test` / `-t` ; choix du profil, ouverture du navigateur avec son fingerprint vers l’URL de test (`global_settings.fingerprint_test_url`, défaut : browserscan.net) ; consulter les résultats puis Entrée pour fermer. Modifier l’URL dans `app_config.json` si besoin (ex. pixelscan.net).
- Implémenté ci-dessus. Lancer un run “test” avec un profil, ouvrir la page de test depuis ce profil, et vérifier que tout est cohérent (écran, timezone, WebRTC si proxy). Aide à détecter les incohérences restantes.

### 3.7 Comportement humain : vitesse de navigation et mouvements souris

Pour limiter les signaux "inhumains" (vitesse de navigation, absence de micro-mouvements souris) face à des WAF comme Cloudflare :

- **Intervalle minimal entre navigations** : `global_settings.min_navigation_interval_seconds` (défaut : `0` = désactivé). Si > 0, le bot attend ce délai minimum entre deux `page.goto()` successifs. Ex. `3` ou `5` pour éviter d'ouvrir 10 pages en 2 secondes.
- **Mouvement de souris avant clic** : `click_behavior.mouse_move_before_click` (défaut : `false`). Si `true`, en mode desktop le bot génère une courte trajectoire de souris humanisée (plusieurs points avec léger jitter) depuis une position aléatoire vers l'élément, puis effectue le clic. Utile pour les défis qui analysent les micro-mouvements ; désactivé par défaut pour ne pas ralentir les runs.
- **Bonnes pratiques** : cookies persistants par profil (déjà en place) ; délais de frappe et avant/après clic déjà configurables (`typing_behavior`, `click_behavior`). En mode "Under Attack", combiner intervalle de navigation, résolution manuelle ou FlareSolverr.

---

## 4. Synthèse recommandations

| Priorité | Action |
|----------|--------|
| **1. Garder la stack actuelle** | Camoufox + Playwright + fingerprint par profil reste un très bon choix pour isolation et indétectabilité (injection C++, une instance par run, pas de CDP). |
| **2. WebRTC + proxy** | Déjà en place : quand un profil a un proxy, l’IP vue via le proxy est récupérée et passée en `webrtc:ipv4` dans la config Camoufox. |
| **3. Proxy et cohérence** | Utiliser un proxy par profil (ou par identité) ; si possible proxy résidentiel et **pays du proxy = pays du profil** ; timezone/locale déjà OK dans ton code. |
| **4. Ne pas remplacer par Chrome/stealth** | Pour ton objectif, remplacer Camoufox par undetected-chromedriver / Nodriver / Playwright-stealth serait en général moins robuste. |
| **5. Services managés / commerciaux** | À envisager seulement si tu acceptes coût, Chrome et moins de contrôle sur le fingerprint ; sinon garder Camoufox en local. |
| **6. En place** | Virtual display (`headless: "virtual"` sous Linux) ; test fingerprint (menu [10] ou `--fingerprint-test`) ; CAPTCHA solving si besoin ; intervalle de navigation et trajectoire souris (voir 3.7). |

En résumé : **ne pas remplacer Camoufox** pour ton cas ; **ajouter WebRTC + bonnes pratiques proxy** suffit à renforcer encore isolation et indétectabilité.
