# Addon JSON Editor

Éditeur JSON avancé pour Camoufox Optimizer avec validation syntaxique et coloration.

## Fonctionnalités

- ✅ **Liste des fichiers JSON** : Parcourt automatiquement `data/` et `site_configs/`
- ✅ **Validation syntaxique** : Détection des erreurs JSON avec ligne/colonne
- ✅ **Formatage automatique** : Indentation et tri des clés
- ✅ **Coloration syntaxique** : Support JSON avec surbrillance
- ✅ **Sauvegarde sécurisée** : Validation avant écriture
- ✅ **Statistiques** : Profondeur, nombre de clés, taille

## API Endpoints

### GET `/api/json-editor/files`
Liste tous les fichiers JSON disponibles.

**Response:**
```json
{
  "configs": [
    {
      "name": "kofi.json",
      "path": "site_configs/kofi.json",
      "size": 2048,
      "modified": 1738700000.0
    }
  ],
  "data": [
    {
      "name": "settings.json",
      "path": "data/settings.json",
      "size": 1024,
      "modified": 1738700000.0
    }
  ]
}
```

### POST `/api/json-editor/load`
Charge un fichier JSON.

**Request:**
```json
{
  "path": "site_configs/kofi.json"
}
```

**Response:**
```json
{
  "success": true,
  "data": { ... },
  "raw": "{ ... }",
  "path": "site_configs/kofi.json"
}
```

### POST `/api/json-editor/save`
Sauvegarde un fichier JSON après validation.

**Request:**
```json
{
  "path": "site_configs/kofi.json",
  "content": "{\n  \"key\": \"value\"\n}"
}
```

**Response:**
```json
{
  "success": true,
  "message": "File saved: site_configs/kofi.json",
  "path": "site_configs/kofi.json"
}
```

### POST `/api/json-editor/validate`
Valide une chaîne JSON sans sauvegarder.

**Request:**
```json
{
  "content": "{\n  \"key\": \"value\"\n}"
}
```

**Response:**
```json
{
  "valid": true,
  "stats": {
    "keys": 1,
    "items": 1,
    "depth": 1,
    "size": 24
  }
}
```

### POST `/api/json-editor/format`
Formate une chaîne JSON.

**Request:**
```json
{
  "content": "{\"key\":\"value\"}",
  "indent": 2
}
```

**Response:**
```json
{
  "success": true,
  "formatted": "{\n  \"key\": \"value\"\n}"
}
```

## Intégration Dashboard

L'addon ajoute un onglet "JSON Editor" dans le dashboard avec :
- Sélecteur de fichier par catégorie
- Éditeur avec numéros de ligne
- Validation en temps réel
- Boutons Format/Validate/Save
- Affichage des erreurs avec position

## Utilisation

```python
from addons.addon_json_editor import validate_json, format_json

# Valider du JSON
result = validate_json('{"key": "value"}')
print(result)  # {'valid': True, 'stats': {...}}

# Formater du JSON
result = format_json('{"key":"value"}', indent=2)
print(result['formatted'])  # "{\n  \"key\": \"value\"\n}"
```

## Permissions

- **Lecture** : `data/`, `site_configs/`
- **Écriture** : `data/`, `site_configs/`
- **API** : Routes `/api/json-editor/*`

## Dépendances

Aucune (utilise uniquement la bibliothèque standard Python).

## Version

1.0.0 - Version initiale
