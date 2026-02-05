# addon-queue

File d’URLs pour enchaîner des runs checkout : les éléments sont ajoutés via `push(profile, urls, priority)` et consommés par le Launcher **[12] Checkout depuis la file** (`scripts/run_checkout_from_queue.py`), qui appelle `pop_next()` puis lance le checkout. Chaque succès ou échec est enregistré dans la section `results` du fichier.

## Données

- **Fichier** : `data/addon_queue.json`
- **Structure** :
  - `items` : liste des runs en attente. Chaque élément : `profile`, `urls` (liste), `priority` (optionnel, défaut 0). Plus la priorité est **haute**, plus l’item est traité tôt.
  - `results` : historique des 200 derniers résultats (succès/échec). Chaque entrée : `profile`, `urls`, `status` (`success` | `failure`), `at` (ISO 8601 UTC).

Exemple minimal : copier `data/addon_queue.json.example` vers `data/addon_queue.json` et remplir `items` :

```json
{
  "items": [
    { "profile": "MonProfil", "urls": ["https://example.com/product"], "priority": 1 },
    { "profile": "MonProfil", "urls": ["https://example.com/other"] }
  ],
  "results": []
}
```

## Fonctions exposées

| Fonction | Description |
|----------|-------------|
| `push(profile, urls, priority=0)` | Ajoute un run à la file. `priority` : plus la valeur est élevée, plus l’item est traité en premier. |
| `pop_next()` | Retourne le prochain item `(profile, urls)` ou `None` si la file est vide. Retire l’item de `items` et sauvegarde le fichier. |

À utiliser depuis un script ou le Launcher : importer le module `addon_queue` (via `addons/addon-queue/__init__.py`) puis appeler `push` ou `pop_next`.

## Hooks

| Hook | Action |
|------|--------|
| `on_checkout_success` | Enregistre le résultat (profile, urls, status: success, at) dans `results` ; conserve au plus 200 entrées. |
| `on_checkout_failure` | Enregistre le résultat (profile, urls, status: failure, at) dans `results` ; conserve au plus 200 entrées. |

## Activation

Ajouter `addon-queue` dans `addons/addons.json` → `addons_enabled`. Créer `data/addon_queue.json` (ou copier `data/addon_queue.json.example`) avec au moins les clés `items` et `results`.

## Consommation par le Launcher

Le script **Launcher [12] Checkout depuis la file** (`scripts/run_checkout_from_queue.py`) :

1. Charge les add-ons (pour que les hooks monitoring, notifications, queue soient actifs).
2. Appelle `pop_next()` sur addon-queue.
3. Si la file est vide : affiche un message et quitte avec code 0.
4. Sinon : lance `execute_profile(profile_name, urls)` ; les hooks (dont addon-queue) enregistrent le résultat dans `results`.

Lancer depuis la racine du projet (ex. via `Launcher.bat`). Variable d’environnement **LOCALE** (fr|en) prise en charge si addon-i18n est chargé.

Voir aussi : `docs/guide.md` (section File d’URLs), `data/README.md`.
