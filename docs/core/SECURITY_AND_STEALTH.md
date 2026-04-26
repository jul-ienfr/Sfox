# Sécurité, Isolation & Indétectabilité

Ce document couvre l'isolation des profils, l'indétectabilité comme bot, et les outils/alternatives pour renforcer ces aspects.

---

## Partie 1 : Isolation des profils et indétectabilité

### Objectifs (ce que le site ne doit pas pouvoir faire)

Le site doit **croire qu'il s'agit d'un humain**, et **ne doit pas** :

1. **Savoir quel type de machine réelle est utilisée**
   Le site ne voit que le **fingerprint du profil** (écran, UA, plateforme, viewport, etc.). La machine réelle reste masquée — desktop et mobile.

2. **Obtenir l'IP réelle**
   Avec **proxy** : tout le trafic (HTTP/HTTPS) et **WebRTC** (IP forcée via le proxy) passent par le proxy.
   Sans proxy : l'IP visible est celle de ta connexion.

3. **Détecter un bot**
   Comportement **humain** : humanize (souris), saisie avec délais et typos, clics avec scroll et retries, timing variable avant/après clics (desktop) et avant/après taps (mobile), tap natif (events trusted) sur mobile.

4. **Lier deux profils entre eux**
   **Chaque profil est indépendant** : une instance Camoufox par run, fingerprint/cookies/metadata par profil, pas de contexte partagé.

### Objectifs techniques (résumé)

- **Indépendance** : aucun site ne doit pouvoir lier deux profils (fingerprint, IP, cookies, comportement).
- **Indétectabilité** : chaque profil doit ressembler à une machine réelle (résolution, GPU, souris, clavier).
- **Cohérence** : écran, fenêtre, viewport et API JS exposées doivent être cohérents entre eux.

---

### Ce qui est en place

#### 1. Une instance Camoufox par run (pas de réutilisation)

- Chaque checkout lance **un seul** `Camoufox()` pour **un** profil, puis ferme le navigateur.
- **Pas** de `browser.new_context()` partagé entre profils : un navigateur partagé pourrait partager des vecteurs de fingerprint et permettre à un site de faire le lien.

#### 2. Fingerprint dédié par profil (metadata + identité)

- Le site ne voit pas la machine réelle : il ne voit que le fingerprint du profil.
- Le fingerprint est **généré à partir de l'identité du profil** (`metadata.json` → `identity` + seed déterministe) et **sauvegardé** dans `metadata.json` sous `fingerprint`.
- Même profil → même fingerprint à chaque run (cohérence).
- Chaque profil a :
  - **Résolution écran** : `screen` choisi parmi `SCREEN_RESOLUTIONS`
  - **screen.width / height / availWidth / availHeight / colorDepth / pixelDepth** : dérivés de la résolution et du seed
  - **window.innerWidth / innerHeight / outerWidth / outerHeight** : cohérents avec l'écran
  - **navigator** : userAgent, platform, hardwareConcurrency, devicePixelRatio
  - **timezone** : selon le pays du profil, ou `identity.timezone` si défini
  - **locale** : langue/région selon le pays

Tout cela est passé à Camoufox via `config=...` (injection au niveau C++, indétectable en JS).

#### 2b. Profils mobiles (smartphone Android)

- **Mobile** : identité avec `os=android`, `device_type=mobile`, résolutions parmi **MOBILE_RESOLUTIONS**
- User-Agent Firefox Android, version variable par profil (12, 13, 14)
- **platform** : `Linux aarch64`
- **WebGL** : vendor/renderer fixés à des GPU smartphone (Qualcomm Adreno, ARM Mali)
- **maxTouchPoints** : 5 ; **has_touch** activé
- **Comportement** : API native Playwright (`touchscreen.tap`) avec `isTrusted: true`, décalage aléatoire, timing variable

#### 3. Viewport réel = dimensions du fingerprint

- **Desktop** : `page.set_viewport_size(innerWidth, innerHeight)` avec les valeurs du fingerprint
- **Mobile** : contexte avec `viewport` = dimensions fingerprint et `has_touch=True`

#### 4. WebGL, polices, voix

- **Mobile** : WebGL surchargé (vendor/renderer type Adreno/Mali)
- **Desktop** : Camoufox/BrowserForge remplit automatiquement WebGL, fonts, voices

#### 5. Comportement "humain" (anti-bot)

- **humanize** (Camoufox) : mouvements de souris humanisés
- **Saisie** : délais entre touches, fautes de frappe occasionnelles, Tab après remplissage
- **Clics** : scroll avant clic, retries ; timing variable
- **Attentes** : mix d'attentes conditionnelles et de petits délais

#### 6. Données strictement par profil

- **Cookies** : `profiles/<NomProfil>/cookies.json` (un fichier par profil)
- **metadata.json** : identité, paiement, fingerprint, last_used (un par profil)
- Aucun stockage partagé entre profils

#### 7. Proxy par profil et masquage de l'IP réelle

- Proxy utilisé **uniquement** pour ce run : tout le trafic HTTP/HTTPS passe par le proxy
- **WebRTC** : IP publique vue via le proxy passée à Camoufox (`webrtc:ipv4`)
- IP différente par profil si proxies différents → pas de lien entre profils par IP

### Résumé des garanties

| Élément              | Garantie |
|----------------------|----------|
| Lien entre profils   | Une instance Camoufox par run ; pas de contexte partagé. |
| Écran / fenêtre      | Fingerprint screen/window par profil + viewport réel aligné. |
| GPU / WebGL / fonts  | Remplis par Camoufox par instance ; différents par run. |
| Comportement         | humanize, délais de frappe, clics avec retries ; timing variable. |
| Données              | Cookies et metadata par dossier profil. |
| Proxy / IP           | Optionnel, par profil. |

### Fichiers concernés

- **checkout_runner.py** : `generate_stable_fingerprint()`, `camoufox_config`, `page.set_viewport_size()`, une instance `Camoufox()` par run.
- **profile_manager.py** : création d'identité avec `screen` parmi `SCREEN_RESOLUTIONS`.
- **data/settings.json** : `browser.humanize`, `typing_behavior`, `click_behavior`, `touch_behavior`.

---

## Partie 2 : Outils pour l'isolation et l'indétectabilité

### 1. Stack actuelle : Camoufox + Playwright

| Critère | Camoufox |
|--------|----------|
| **Injection fingerprint** | Au niveau **C++** (moteur Firefox), pas en JavaScript → pas de hijacking détectable. |
| **Automation invisible** | Playwright/Juggler **sandboxé** : le code d'automation n'est pas exposé à la page. |
| **Protocole** | **Juggler** (Firefox), pas CDP → pas de traces type `navigator.webdriver`. |
| **Fingerprint réaliste** | **BrowserForge** : distribution type "marché réel" (OS, résolutions, GPU, etc.). |
| **Comportement** | Mouvements souris humanisés (C++), option `humanize` ; délais de frappe, typos, retries clics ; intervalle minimal entre navigations ; trajectoire souris avant clic. |
| **Une instance par run** | Chaque profil = un seul `Camoufox()` puis fermeture → **isolation complète**. |

**Verdict** : pour "isolation + indétectabilité en premier", Camoufox est parmi les **meilleures options open-source**.

### 2. Alternatives (remplacement possible)

#### 2.1 Chrome / CDP (Nodriver, undetected-chromedriver, Playwright stealth)

| Outil | Pour l'isolation / indétectabilité |
|------|-------------------------------------|
| **undetected-chromedriver** | Détection de plus en plus rapide par les anti-bots ; **CDP exposé**. |
| **Nodriver** | Mieux que UC, mais reste **Chrome + CDP** : les WAF testent spécifiquement les empreintes V8/Chrome. |
| **Playwright + playwright-stealth** | **Injection en JS** : contournable ; pas au niveau moteur. |

**Conclusion** : remplacer Camoufox par une stack Chrome/CDP est en général **moins robuste**.

#### 2.2 Services managés (Browserbase, etc.)

Utiles si tu veux déléguer l'infra et accepter Chrome + coût. Pour **contrôle total et isolation par profil**, garder **Camoufox en local** reste plus aligné.

#### 2.3 Navigateurs "anti-detect" commerciaux (Multilogin, Incogniton, Kameleo…)

Option si tu veux un "tout-en-un" commercial. Pour un stack **open, une instance par profil, fingerprint sous ton contrôle**, Camoufox reste plus adapté.

### 3. Outils complémentaires (garder Camoufox, renforcer)

#### 3.1 WebRTC : éviter la fuite d'IP réelle

- Camoufox permet de forcer les IP WebRTC via la config : `webrtc:ipv4`, `webrtc:ipv6`
- **Implémenté** : quand un profil a un proxy, l'IP vue via ce proxy est récupérée et passée à la config Camoufox

#### 3.2 Proxy : type et cohérence

- **Résidentiels** souvent moins flagués que datacenter
- Cohérence **pays proxy = pays profil** (timezone, locale déjà gérés)
- **Un proxy par profil** pour éviter le lien par IP

#### 3.3 Cohérence IP ↔ timezone ↔ langue

Déjà en place : timezone et locale selon le pays du profil.

#### 3.4 Virtual display (headless)

**Implémenté** : dans `settings.json`, `browser.headless` peut être `false`, `true`, ou `"virtual"`.

#### 3.5 CAPTCHA / challenges

- **Détection** : le bot détecte les pages Cloudflare / CAPTCHA
- **Action par défaut** : `pause_manual`
- **Résolution automatique** : 2captcha (Turnstile), FlareSolverr (gratuit, Cloudflare), recaptcha_audio (reCAPTCHA v2), tesseract (captchas image)
- Chaîne par défaut : `"solvers": ["flaresolverr", "recaptcha_audio", "tesseract"]`

#### 3.6 Vérification de fingerprint

**Implémenté** : menu launcher [10] ou `python checkout_runner.py --fingerprint-test` ; ouvre BrowserScan par défaut.

#### 3.7 Comportement humain : vitesse de navigation et mouvements souris

- **Intervalle minimal entre navigations** : `global_settings.min_navigation_interval_seconds`
- **Mouvement de souris avant clic** : `click_behavior.mouse_move_before_click`

### 4. Synthèse recommandations

| Priorité | Action |
|----------|--------|
| **1. Garder la stack actuelle** | Camoufox + Playwright + fingerprint par profil = meilleur choix pour isolation et indétectabilité. |
| **2. WebRTC + proxy** | Déjà en place. |
| **3. Proxy et cohérence** | Un proxy par profil ; pays du proxy = pays du profil. |
| **4. Ne pas remplacer par Chrome/stealth** | Moins robuste pour cet objectif. |
| **5. Services managés / commerciaux** | À envisager seulement si coût et moins de contrôle acceptables. |
| **6. En place** | Virtual display, test fingerprint, CAPTCHA solving, intervalle navigation, trajectoire souris. |
