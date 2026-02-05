# Optimisations Camoufox / Playwright

Synthèse issue de la doc [Camoufox](https://camoufox.com/python/usage) et [Playwright](https://playwright.dev/docs/best-practices), et ce qui est appliqué dans le projet.

**Références officielles** :
- Playwright : [Best practices](https://playwright.dev/docs/best-practices), [Locators](https://playwright.dev/docs/locators), [Waiting](https://playwright.dev/docs/actionability), [Locator.wait_for](https://playwright.dev/docs/api/class-locator#locator-wait-for).
- Camoufox : [Python usage](https://camoufox.com/python/usage) ; options navigateur (humanize, headless, block_images, disable_coop) dans la doc du projet.

Pour **isolation des profils** et **indétectabilité** (écran, GPU, fingerprint, comportement), voir [ISOLATION_INDETECTABILITE.md](ISOLATION_INDETECTABILITE.md).

---

## Déjà en place dans le projet

- **Import paresseux** : Camoufox n’est importé qu’au moment du lancement du navigateur (`execute_profile`), pas au chargement du menu → moins de mémoire et démarrage plus rapide.
- **Locators** : utilisation de `page.locator(selector)` et `locator.wait_for(state="visible")` avec timeouts configurables.
- **Attentes conditionnelles** : dans le dropdown PayTR, suppression de `wait_for_timeout(2000)` et `wait_for_timeout(1500)` au profit de l’attente sur l’élément (input visible, option visible) → plus rapide quand le site répond vite.
- **Option `block_images`** : dans `app_config.json` → `browser.block_images`. Si `true`, Camoufox bloque les images (doc Camoufox) → moins de bande passante / proxy. Désactivé par défaut (`false`).
- **Option `headless`** : dans `app_config.json` → `browser.headless`. Si `true`, le navigateur tourne sans interface (plus rapide / moins de ressources). Désactivé par défaut (`false`).
- **Option `humanize`** : dans `app_config.json` → `browser.humanize`. Contrôle le mouvement de souris humanisé (doc Camoufox). Activé par défaut (`true`).
- **Fingerprint écran complet** : `screen.availWidth` / `availHeight` / `pixelDepth` passés à Camoufox ; `colorDepth` varié par profil (24 ou 30) pour diversité.
- **Viewport réel = fingerprint** : après `new_page()`, `page.set_viewport_size(innerWidth, innerHeight)` pour que la fenêtre réelle corresponde aux valeurs JS (indétectabilité).

---

## Recommandations doc Camoufox

| Option | Description | Utilisation dans le projet |
|--------|-------------|----------------------------|
| **block_images** | Bloque les requêtes images, utile avec proxy. | Configurable via `app_config.json` → `browser.block_images`. |
| **enable_cache** | Cache pages/requêtes. Désactivé par défaut (économie mémoire). | Non utilisé ; pas de `go_back` / `go_forward` → laisser désactivé. |
| **humanize** | `True` ou durée max (s) pour le mouvement de souris. | Configurable via `app_config.json` → `browser.humanize` (défaut `true`). |
| **headless** | `True` pour sans interface. | Configurable via `app_config.json` → `browser.headless` (défaut `false`). |
| **disable_coop** | Permet les clics dans les iframes cross-origin (ex. paiement Mollie, Stripe, Cloudflare Turnstile). | Non utilisé par défaut ; à activer si les clics en iframe échouent. Voir [guide.md](guide.md) section « Iframes paiement ». |

---

## Recommandations doc Playwright

| Pratique | Intérêt | Statut |
|----------|---------|--------|
| **Éviter `page.wait_for_timeout()`** | Les attentes fixes ralentissent et ne garantissent pas que la page est prête. Mieux : `wait_for_selector`, `wait_for_load_state`, ou `locator.wait_for(state="visible")`. | Partiellement appliqué : plusieurs `wait_for_timeout` / `time.sleep` restent dans engine (délais volontaires après clic/remplissage). Quelques suppressions ciblées (dropdown PayTR) pour les cas où une attente conditionnelle suffit. |
| **Utiliser les locators** | Auto-wait et retry avant les actions. | Déjà le cas : `page.locator(...)`, `locator.click()`, `locator.fill()`, etc. |
| **Préférer `wait_for_load_state`** | Pour attendre `domcontentloaded` ou `networkidle` au lieu d’un délai fixe. | Utilisé dans `injection_engine` : avant chaque phase `wait_for_load_state(phase_wait_load_state)` (défaut `domcontentloaded`), puis `wait_for_phase_elements_ready` ; en phase finale `wait_for_load_state("networkidle")` puis attente des `confirmation_selectors` avec `wait_for_selector(..., state="visible")`. |
| **Priorité des sélecteurs** | Ordre (robuste → fragile) : 1) data-testid (getByTestId), 2) getByRole/getByLabel, 3) name, 4) id, 5) CSS. | Appliqué dans recorder_script (getAlternativeSelectors, getRichSelectors), auto_to_site_config (generate_selector_config), session_to_auto (extract_best_selector). Voir guide.md § selectors. |
| **Réutiliser un navigateur, plusieurs contextes** | Un seul lancement de navigateur, un contexte par profil, au lieu d’un “with Camoufox()” par run. | Volontairement non fait : un navigateur par profil garantit l'isolation du fingerprint ; avec un seul browser et plusieurs contextes, des caractéristiques pourraient être partagées et permettre à un site de lier les profils. Chaque run garde donc une instance Camoufox dédiée. |

---

## Résumé des changements de code (cette session)

1. **app_config.json** : section `browser` avec `block_images: false` (activable pour économiser proxy).
2. **checkout.py** : passage de `block_images` à Camoufox selon `app_config.browser.block_images`.
3. **engine.py** (dropdown PayTR) :  
   - Suppression de `wait_for_timeout(2000)` après ouverture du dropdown (l’étape suivante attend déjà l’input avec `is_visible(timeout=2000)`).  
   - Suppression de `wait_for_timeout(300)` et `wait_for_timeout(1500)` après le fill ; attente directe sur l’option avec `option.wait_for(state="visible", timeout=3000)` puis clic.  
   → Moins d’attentes fixes, souvent plus rapide quand le filtre du dropdown est rapide.

---

## Pistes optionnelles (non faites)

- **Remplacer d’autres `wait_for_timeout` / `time.sleep`** : dans engine, là où une condition “élément visible” ou “load state” suffit, privilégier une attente conditionnelle (au cas par cas ; certains délais sont volontaires pour un comportement human-like).
**Réutilisation du navigateur** : non retenue. Un seul `Camoufox()` avec `browser.new_context()` par profil risquerait de partager des vecteurs de fingerprint ; pour que chaque profil reste totalement indépendant (aucun lien possible entre eux côté site), on garde une instance Camoufox par run.
