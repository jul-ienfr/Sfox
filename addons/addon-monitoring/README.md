# addon-monitoring

Métriques et surveillance des runs checkout : enregistre chaque run (profil, URL, début, statut, fin) dans un fichier JSON. Les données sont utilisées par **addon-dashboard** (page web) et **addon-api** (GET /status).

## Données

- **Fichier** : `data/addon_monitoring_metrics.json`
- **Structure** : `runs` (liste des runs), `success_count`, `failure_count`
- **Chaque run** : `profile`, `urls`, `started_at`, `status` (`running` | `success` | `failure` | `finished`), `finished_at` (optionnel)
- **Limite** : les 500 derniers runs sont conservés

## Hooks

| Hook | Action |
|------|--------|
| `before_run` | Ajoute un run avec statut `running` (profile, urls, started_at). |
| `on_checkout_success` | Incrémente `success_count` et met à jour le dernier run (`status: success`, `finished_at`). |
| `on_checkout_failure` | Incrémente `failure_count` et met à jour le dernier run (`status: failure`, `finished_at`). |
| `after_run` | Si le dernier run est encore `running`, le marque `finished` (crash, arrêt manuel, etc.). |

## Activation

Ajouter `addon-monitoring` dans `addons/addons.json` → `addons_enabled`. Aucun fichier de configuration à créer : le fichier de métriques est créé automatiquement au premier run.

## Consommateurs

- **addon-dashboard** : affiche les runs sur http://127.0.0.1:8766/ (graphique, tableau, exports CSV/JSON).
- **addon-api** : GET /status renvoie le contenu de `addon_monitoring_metrics.json` (http://127.0.0.1:8765/status).

Détails : `docs/guide.md` (sections Add-on Dashboard, Add-on API), `data/README.md`.
