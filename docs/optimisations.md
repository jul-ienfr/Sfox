# Pistes d'optimisation du projet

Résumé des améliorations réalisées et de ce qui reste à faire.

---

## Réalisé

### Module commun `common.py`
- **Créé** : `common.py` avec `Colors`, `UI_WIDTH`, `PROFILES_DIR`, `list_profile_names()`.
- **checkout.py** et **Profile.py** importent depuis common ; plus de duplication Colors / UI_WIDTH / chemins profils.

### Launcher : option [2] redirigée vers Profile
- **[2] Creer / gerer des profils** et **[3] Generateur** ouvrent **Profile.py**.
- Bloc **:CREATE_PROFILE** (formulaire batch + optimizer) **supprimé**.

### Liste des profils unifiée
- **Profile** utilise `list_profile_names()` de `common.py`.
- **checkout** garde `ProfileManager.list_profiles()` avec `PROFILES_DIR` de common.

### Gestion d'erreurs (option 7)
- **checkout** : exceptions ciblées (OSError, json.JSONDecodeError, IOError) + messages stderr.
- **Profile** : OSError, ValueError, IndexError, TypeError selon le cas ; message sur `shutil.rmtree`.
- **common** : OSError dans `list_profile_names()`.

### AppConfig.get_nested (priorité moyenne)
- **checkout.py** : méthode `AppConfig.get_nested(*keys, default=None)` ajoutée.
- Exemple : `AppConfig.get_nested("launcher", "console_cols", default=80)`.
- `get(key)` reste pour une clé de premier niveau ; docstring précisée.

### engine.py : extraction typos
- **Créé** : `typing_utils.py` avec `ADJACENT_KEYS` et `get_typo_char()`.
- **engine.py** : importe `get_typo_char` depuis `typing_utils` ; suppression de `_ADJACENT_KEYS` et `_get_typo_char` (environ 25 lignes en moins).

### engine.py : extraction logique phases / étapes
- **Créé** : `phases.py` avec des fonctions pures sur la structure des phases (config JSON) :
  - `get_phases_order(config)`, `get_phase_steps(config, phase)`, `get_cart_phase_info(config)`,
  - `get_phases_to_skip(config)`, `should_skip_cart_phase(...)`,
  - `get_checkout_method_for_phase(config, phase)`, `get_shipping_method_for_phase(...)`, `get_payment_method_for_phase(...)`,
  - `is_payment_click_only(config, payment_method)`.
- **engine.py** : importe et utilise ces helpers ; ordre des phases, étapes par phase, skip, méthodes checkout/livraison/paiement sont désormais dérivés via `phases.py` (moins de logique inline dans engine).

### optimizer.py
- **Docstring** en tête : précise que le script ne sert plus à la création de profils (c’est dans Profile.py) et expose `handle_complex_dropdown()`.
- **`if __name__ == "__main__"`** : message indiquant d’utiliser Profile.py pour la création de profils ; exit 0.

### Performances et ressources
- **Import paresseux Camoufox** : dans `checkout.py`, `Camoufox` n’est plus importé en haut du fichier mais uniquement dans `execute_profile()`, juste avant d’ouvrir le navigateur. Conséquences : le launcher et le menu checkout (liste profils, choix URLs) ne chargent pas Playwright/Camoufox ; moins de mémoire et démarrage plus rapide tant qu’aucun checkout n’est lancé.
- **Où est le vrai coût** : le temps et les ressources sont surtout consommés par le **navigateur** et le **réseau** (chargement des pages, clics, formulaires). Le Python en lui-même reste léger ; les gains possibles côté code sont surtout au démarrage (d’où l’import paresseux) et en évitant de relire les configs en boucle (déjà en mémoire via `AppConfig.DATA`, `phases.py`).

### Gestion des nombreux fichiers
- **STRUCTURE.md** : fichier ajouté à la racine. Il décrit le rôle de chaque fichier Python, les dépendances entre eux, et la chaîne d’exécution (Luncher → checkout/Profile → engine, phases, typing_utils). À mettre à jour quand tu ajoutes un script ou une dépendance pour garder une vue d’ensemble.

### Déjà fait (sessions précédentes)
- checkout : suppression du caractère parasite `6` ; engine : `_DEBUG_LOG` relatif, suppression `import re` inutile dans `find_element`.

---

## À faire / optionnel

| Priorité | Action |
|----------|--------|
| **Basse** | **cards.txt** : non référencé dans le code ; à déplacer dans Hold ou supprimer si inutile. |

---

## Fichiers utiles à la racine

- `app_config.json`, `country_map.json`, `cards_test.json`, `lien.txt` : utilisés.
- `sites/*.json` : configs par site.
- `common.py` : module partagé (Colors, UI_WIDTH, PROFILES_DIR, list_profile_names).
- `typing_utils.py` : helpers typos (get_typo_char, ADJACENT_KEYS) pour engine.
- `phases.py` : structure des phases et étapes (get_phases_order, get_phase_steps, get_cart_phase_info, skip, méthodes checkout/livraison/paiement) pour engine.
- **STRUCTURE.md** : guide de la structure du projet (rôle des fichiers, dépendances, chaîne d’exécution).
- **CAMOUFOX_PLAYWRIGHT_OPTIMISATIONS.md** : synthèse doc Camoufox/Playwright, optimisations appliquées (block_images, attentes conditionnelles), pistes optionnelles.
- **ISOLATION_INDETECTABILITE.md** : isolation des profils (une instance Camoufox par run), fingerprint écran/viewport par profil, indétectabilité (écran, GPU, comportement).
- **OUTILS_ISOLATION_INDETECTABILITE.md** : comparaison des outils (Camoufox vs Chrome/stealth, SaaS, commerciaux), recommandation de garder Camoufox, outils complémentaires (WebRTC + proxy, cohérence IP/timezone).
- `Documentation.md` : à mettre à jour si besoin.
