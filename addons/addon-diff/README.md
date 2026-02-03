# addon-diff

Diff et merge entre deux fichiers **site_config** (avant/après regen, ou deux versions).

## API

- **`diff_config(old_path, new_path, output_format="text")`**  
  Compare deux configs.  
  - `output_format="text"` : chaîne de lignes (une par différence) ou `"Aucune différence"`.  
  - `output_format="json"` : `{"diffs": [...], "old_file": "...", "new_file": "..."}` ou `{"error": "..."}` en cas d’erreur.  
  Chemins relatifs à la racine du projet ; chemins absolus acceptés.

- **`merge_config(old_path, new_path)`**  
  Fusionne deux configs (merge profond : le nouveau écrase l’ancien pour les clés communes).  
  Retourne le dict fusionné ou une chaîne d’erreur si fichier manquant / JSON invalide.

## Script CLI

Depuis la racine du projet :

```bash
python scripts/diff_config.py <ancien.json> <nouveau.json> [--json]
```

Exemple :  
`python scripts/diff_config.py site_configs/norev.json site_configs/norev_new.json`  
`python scripts/diff_config.py site_configs/kofi.json site_configs/norev.json --json`

Le menu **Outils config [10]** du Launcher permet aussi de lancer un diff (via `scripts/run_config_tools.py`).

## Hooks

Aucun hook utilisé ; l’add-on est une utilitaire appelée par les scripts.

## Voir aussi

- [addons/README.md](../README.md) — Liste des add-ons et scripts CLI
- [scripts/diff_config.py](../../scripts/diff_config.py) — Script CLI diff  
- [scripts/merge_config.py](../../scripts/merge_config.py) — Script CLI merge
- [scripts/run_config_tools.py](../../scripts/run_config_tools.py) — Menu diff / lint / validate
