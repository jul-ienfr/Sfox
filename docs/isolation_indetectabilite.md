# Isolation des profils et indétectabilité

Ce document résume comment le projet garantit que **chaque profil est indépendant** (aucun lien possible entre eux côté site) et **indétectable comme bot** (configuration type “PC réel” par écran, carte graphique, comportement).

---

## Objectifs (ce que le site ne doit pas pouvoir faire)

Le site doit **croire qu’il s’agit d’un humain**, et **ne doit pas** :

1. **Savoir quel type de machine réelle est utilisée**  
   Le site ne voit que le **fingerprint du profil** (écran, UA, plateforme, viewport, etc.). La machine réelle (ton PC, ton écran, ton OS) reste masquée — desktop et mobile.

2. **Obtenir l’IP réelle**  
   Avec **proxy** : tout le trafic (HTTP/HTTPS) et **WebRTC** (IP forcée via le proxy) passent par le proxy ; le site ne voit pas ton IP réelle.  
   Sans proxy : l’IP visible est celle de ta connexion (utiliser un proxy pour masquer l’IP).

3. **Détecter un bot**  
   Comportement **humain** : humanize (souris), saisie avec délais et typos, clics avec scroll et retries, **timing variable** avant/après clics (desktop) et avant/après taps (mobile), tap natif (events trusted) sur mobile. Le site doit croire à un humain — desktop et mobile.

4. **Lier deux profils entre eux**  
   **Chaque profil est indépendant** : une instance Camoufox par run, fingerprint/cookies/metadata par profil, pas de contexte partagé. Aucun site ne doit pouvoir associer deux profils (fingerprint, IP, cookies, comportement).

---

## Objectifs techniques (résumé)

- **Indépendance** : aucun site ne doit pouvoir lier deux profils (fingerprint, IP, cookies, comportement).
- **Indétectabilité** : chaque profil doit ressembler à une machine réelle (résolution, GPU, souris, clavier).
- **Cohérence** : écran, fenêtre, viewport et API JS exposées doivent être cohérents entre eux.

---

## Ce qui est en place

### 1. Une instance Camoufox par run (pas de réutilisation)

- Chaque checkout lance **un seul** `Camoufox()` pour **un** profil, puis ferme le navigateur.
- **Pas** de `browser.new_context()` partagé entre profils : un navigateur partagé pourrait partager des vecteurs de fingerprint (moteur, WebGL, etc.) et permettre à un site de faire le lien.
- Voir [CAMOUFOX_PLAYWRIGHT_OPTIMISATIONS.md](CAMOUFOX_PLAYWRIGHT_OPTIMISATIONS.md) : “Réutilisation du navigateur” est volontairement non retenue.

### 2. Fingerprint dédié par profil (metadata + identité) — type de machine réelle masqué

- Le site ne voit pas la machine réelle (ton PC, ton écran, ton OS) : il ne voit que le fingerprint du profil (écran, UA, plateforme, etc.). Idem en desktop et en mobile.
- Le fingerprint est **généré à partir de l’identité du profil** (`metadata.json` → `identity` + seed déterministe) et **sauvegardé** dans `metadata.json` sous `fingerprint`.
- Même profil → même fingerprint à chaque run (cohérence).
- Chaque profil a donc :
  - **Résolution écran** : `screen` (ex. `1920x1080`) choisi à la création dans `Profile.py` parmi `SCREEN_RESOLUTIONS` (plusieurs résolutions courantes).
  - **screen.width / height / availWidth / availHeight / colorDepth / pixelDepth** : dérivés de la résolution et du seed (colorDepth 24 ou 30 selon le profil).
  - **window.innerWidth / innerHeight / outerWidth / outerHeight** : cohérents avec l’écran (viewport = écran - barres).
  - **navigator** : userAgent, platform, hardwareConcurrency, devicePixelRatio (déterminés par seed + OS dans l’identité).
  - **timezone** : selon le pays du profil, ou **`identity.timezone`** si défini (ex. `Europe/Istanbul` pour un proxy Turquie). **Important** : avec un proxy, le fuseau horaire JS doit correspondre à l’IP (ex. proxy TR → timezone `Europe/Istanbul`), sinon les sites détectent « IP timezone ≠ JS timezone » (risque de flag bot).
  - **locale** : langue/région selon le pays.

Tout cela est passé à Camoufox via `config=...` (injection au niveau C++, indétectable en JS).

### 2b. Profils mobiles (smartphone Android)

- À la création d’un profil (Profile.py), tu peux choisir **Desktop** ou **Mobile**.
- **Mobile** : identité avec `os=android`, `device_type=mobile`, résolution parmi **MOBILE_RESOLUTIONS** (390x844, 412x915, 375x812, etc.).
- Le fingerprint généré est **cohérent smartphone** :
  - **User-Agent** : Firefox Android (ex. `Mozilla/5.0 (Android 14; Mobile; rv:133.0) Gecko/133.0 Firefox/133.0`), version Android variable par profil (12, 13 ou 14).
  - **platform** : `Linux aarch64`.
  - **WebGL** : pour les profils mobiles, **webGl:vendor** et **webGl:renderer** sont fixés à des GPU type smartphone (Qualcomm Adreno, ARM Mali) pour éviter que le site voie une carte desktop (ex. NVIDIA GTX).
- **maxTouchPoints** : 5 (touch).
- **Viewport** : dimensions téléphone ; **has_touch** activé (contexte Playwright avec `has_touch=True`).
- **Comportement** : pour les profils mobiles, l’engine utilise **uniquement l’API native Playwright** (`touchscreen.tap`) : les events touch ont **isTrusted: true** (pas de `dispatchEvent` en JS, donc pas détectable via `!e.isTrusted`). **Décalage** aléatoire par rapport au centre (config. `offset_px_max`). **Timing variable** : délais avant/après tap aléatoires (`delay_before_tap_ms_*`, `delay_after_tap_ms_*`) pour éviter un pattern trop régulier. Config. `app_config.json` → **touch_behavior**.
- Le site voit un appareil mobile cohérent (UA + écran + touch + comportement tap réaliste) ; l’automatisation reste utilisable.

### 3. Viewport réel = dimensions du fingerprint

- **Desktop** : après `browser.new_page()`, on appelle **`page.set_viewport_size(innerWidth, innerHeight)`** avec les valeurs du fingerprint.
- **Mobile** : on crée un **contexte** avec `viewport` = dimensions fingerprint et **`has_touch=True`**, puis `context.new_page()`. La fenêtre réelle = viewport = ce que voient les scripts (innerWidth/innerHeight, maxTouchPoints) → cohérence et indétectabilité.

### 4. WebGL, polices, voix, etc.

- **Mobile** : WebGL est **surchargé** (vendor/renderer type Adreno/Mali) pour que le site ne voie pas la carte graphique du PC (NVIDIA, etc.).
- **Desktop** : Camoufox/BrowserForge remplit automatiquement WebGL, fonts, voices, etc. avec des valeurs réalistes. Chaque run = un “PC” différent côté moteur.

### 5. Comportement “humain” (anti-bot)

- **humanize** (Camoufox) : mouvements de souris humanisés (configurable dans `app_config.json` → `browser.humanize`).
- **Saisie** : délais entre touches, fautes de frappe occasionnelles, Tab après remplissage (voir `app_config.json` → `typing_behavior`, `engine.py` + `typing_utils.py`).
- **Clics** : scroll avant clic, retries ; timing variable avant/après clic (desktop) ou tap (mobile) — voir `click_behavior` et `touch_behavior` dans `app_config.json`.
- **Attentes** : mix d’attentes conditionnelles (éléments visibles) et de petits délais pour ne pas être “trop rapide”.

### 6. Données strictement par profil

- **Cookies** : `profiles/<NomProfil>/cookies.json` (un fichier par profil).
- **metadata.json** : identité, paiement, fingerprint, last_used (un par profil).
- Aucun stockage partagé entre profils (pas de cache commun, pas de localStorage partagé).

### 7. Proxy par profil et masquage de l’IP réelle

- Si un **proxy** est configuré dans le profil, il est utilisé **uniquement** pour ce run : tout le trafic HTTP/HTTPS passe par le proxy → le site voit l’IP du proxy, **pas l’IP réelle**.
- **WebRTC** : l’IP publique vue via le proxy est récupérée et passée à Camoufox (`webrtc:ipv4`) pour éviter que WebRTC ne révèle l’IP réelle. Sans cette étape, un site pourrait obtenir l’IP réelle via WebRTC même avec un proxy.
- **Sans proxy** : l’IP visible par le site est celle de ta connexion réelle. Pour que le site ne puisse pas obtenir l’IP réelle, configurer un proxy par profil.
- IP différente par profil si proxies différents → pas de lien entre profils par IP.

---

## Résumé des garanties

| Élément              | Garantie |
|----------------------|----------|
| Lien entre profils   | Une instance Camoufox par run ; pas de contexte partagé. |
| Écran / fenêtre      | Fingerprint screen/window par profil + viewport réel aligné. |
| GPU / WebGL / fonts  | Remplis par Camoufox par instance ; différents par run. |
| Comportement         | humanize, délais de frappe, clics avec retries ; desktop et mobile : timing variable avant/après clic ou tap ; mobile : tap natif (events trusted). |
| Données              | Cookies et metadata par dossier profil. |
| Proxy / IP           | Optionnel, par profil. |

---

## Fichiers concernés

- **checkout.py** : `generate_stable_fingerprint()`, `camoufox_config`, `page.set_viewport_size()`, une instance `Camoufox()` par run.
- **Profile.py** : création d’identité avec `screen` parmi `SCREEN_RESOLUTIONS`, pas de données partagées.
- **app_config.json** : `browser.humanize`, `typing_behavior`, `click_behavior`, `touch_behavior` (comportement).
- **engine.py** : saisie, clics, attentes (délais et conditionnelles).
