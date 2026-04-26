# Optimisations du projet

Ce document regroupe les pistes d'optimisation du projet et les optimisations spécifiques Camoufox / Playwright.

---

## Partie 1 : Optimisations générales

### Réalisé

#### Module commun `common.py`
- `common.py` avec `Colors`, `UI_WIDTH`, `PROFILES_DIR`, `list_profile_names()`.
- `checkout_runner.py` et `profile_manager.py` importent depuis common.

#### Launcher : option [2] redirigée vers Profile
- **[2] Creer / gerer des profils** et **[3] Generateur** ouvrent **profile_manager.py**.

#### Gestion d'erreurs (option 7)
- **checkout_runner** : exceptions ciblées (OSError, json.JSONDecodeError, IOError) + messages stderr.
- **profile_manager** : OSError, ValueError, IndexError, TypeError selon le cas.
- **common** : OSError dans `list_profile_names()`.

#### AppConfig.get_nested
- Méthode `AppConfig.get_nested(*keys, default=None)` ajoutée dans checkout_runner.py.

#### engine.py : extraction typos
- `human_typing.py` avec `ADJACENT_KEYS` et `get_typo_char()`.
- `injection_engine.py` importe `get_typo_char` depuis `human_typing`.

#### engine.py : extraction logique phases / étapes
- `checkout_phases.py` avec des fonctions pures sur la structure des phases (config JSON) :
  - `get_phases_order()`, `get_phase_steps()`, `get_cart_phase_info()`,
  - `get_phases_to_skip()`, `should_skip_cart_phase()`,
  - `get_checkout_method_for_phase()`, `get_shipping_method_for_phase()`, `get_payment_method_for_phase()`,
  - `is_payment_click_only()`.

#### Performances et ressources
- **Import paresseux Camoufox** : importé uniquement dans `execute_profile()`, pas au chargement du menu.
- Le temps et les ressources sont surtout consommés par le **navigateur** et le **réseau**.

### À faire / optionnel

| Priorité | Action |
|----------|--------|
| **Basse** | **cards.txt** : non référencé dans le code ; à déplacer ou supprimer si inutile. |

---

## Partie 2 : Optimisations Camoufox / Playwright

**Références officielles** :
- Playwright : [Best practices](https://playwright.dev/docs/best-practices), [Locators](https://playwright.dev/docs/locators), [Waiting](https://playwright.dev/docs/actionability)
- Camoufox : [Python usage](https://camoufox.com/python/usage)

Pour **isolation des profils** et **indétectabilité**, voir [SECURITY_AND_STEALTH.md](SECURITY_AND_STEALTH.md).

### Déjà en place

- **Import paresseux** : Camoufox importé qu'au moment du lancement du navigateur
- **Locators** : `page.locator(selector)` et `locator.wait_for(state="visible")` avec timeouts configurables
- **Attentes conditionnelles** : suppression de `wait_for_timeout()` au profit de l'attente sur l'élément
- **Option `block_images`** : `browser.block_images` dans settings → moins de bande passante
- **Option `headless`** : `browser.headless` dans settings
- **Option `humanize`** : `browser.humanize` dans settings (activé par défaut)
- **Fingerprint écran complet** : `screen.availWidth` / `availHeight` / `pixelDepth` passés à Camoufox
- **Viewport réel = fingerprint** : `page.set_viewport_size(innerWidth, innerHeight)`

### Recommandations doc Camoufox

| Option | Description | Utilisation |
|--------|-------------|-------------|
| **block_images** | Bloque les requêtes images, utile avec proxy. | Configurable via `browser.block_images`. |
| **enable_cache** | Cache pages/requêtes. Désactivé par défaut. | Non utilisé ; laisser désactivé. |
| **humanize** | Mouvement de souris humanisé. | Configurable via `browser.humanize` (défaut `true`). |
| **headless** | Sans interface. | Configurable via `browser.headless` (défaut `false`). |
| **disable_coop** | Permet les clics dans les iframes cross-origin. | À activer si clics en iframe échouent. |

### Recommandations doc Playwright

| Pratique | Intérêt | Statut |
|----------|---------|--------|
| **Éviter `page.wait_for_timeout()`** | Attentes fixes = lent et non fiable. | Partiellement appliqué ; certains délais sont volontaires (human-like). |
| **Utiliser les locators** | Auto-wait et retry avant les actions. | Déjà le cas. |
| **Préférer `wait_for_load_state`** | Attendre `domcontentloaded` ou `networkidle`. | Utilisé dans `injection_engine`. |
| **Priorité des sélecteurs** | data-testid > role/label > name > id > CSS. | Appliqué dans recorder et auto_to_site_config. |
| **Réutilisation navigateur** | Un seul lancement, plusieurs contextes. | **Non fait volontairement** : isolation du fingerprint. |

### Pistes optionnelles (non faites)

- **Remplacer d'autres `wait_for_timeout` / `time.sleep`** : dans injection_engine, là où une condition "élément visible" suffit.
- **Réutilisation du navigateur** : non retenue pour l'isolation des profils.

---

## Fichiers utiles

- `src/core.py` : module partagé (chemins centralisés)
- `src/human_typing.py` : helpers typos pour injection_engine
- `src/checkout_phases.py` : structure des phases et étapes
- `docs/core/structure.md` : guide de la structure du projet
- `docs/core/SECURITY_AND_STEALTH.md` : isolation des profils, indétectabilité
