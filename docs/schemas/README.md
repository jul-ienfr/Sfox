# Schémas JSON

Schémas décrivant la structure des fichiers de configuration.

## site_config.schema.json

Schéma JSON (draft 2020-12) pour les **site_config** (fichiers dans `site_configs/*.json`).

- **Clés requises** : `domains`, `phases_order`, `injection_phases`, `selectors`, `execution_settings`, `retry`
- **Selectors** : chaque entrée doit avoir `selector` et `interaction` (voir `validate_site_config` dans `auto_to_site_config.py`)
- **additionalProperties** : autorisé pour champs de commentaire (`_comment`, `_file_description`) et extensions

Utilisation possible : validation IDE, validation optionnelle avant exécution, génération de doc.

### Validation en ligne de commande

Avec l’outil [check-jsonschema](https://github.com/python-jsonschema/check-jsonschema) (optionnel) :

```bash
pip install check-jsonschema
check-jsonschema -s docs/schemas/site_config.schema.json site_configs/norev.json
```

Pour tous les fichiers d’un dossier : `check-jsonschema -s docs/schemas/site_config.schema.json site_configs/*.json`

Le projet utilise aussi en CI et en local le **lint** (`python scripts/cli.py lint site_configs/<fichier>.json`) et la **vérification structure** via `validate_site_config` (`python scripts/cli.py verify-env --site-configs`), qui ne s’appuient pas sur ce schéma mais sur les règles métier du core.

Voir aussi : `src/auto_to_site_config.py` (`validate_site_config`), `docs/guide.md`, plan robustesse section 25/36.
