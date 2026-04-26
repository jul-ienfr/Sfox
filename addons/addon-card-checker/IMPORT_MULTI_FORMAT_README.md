# Import Multi-Format de Cartes Bancaires

## Vue d'ensemble

Le système d'import multi-format permet d'importer des cartes bancaires depuis divers formats de fichiers avec une détection automatique du format et des champs.

## Formats Supportés

### Formats Structurés

| Format | Extension | Séparateurs | Description |
|--------|-----------|-------------|-------------|
| Emoji KV | `.txt` | `\|` | Format avec emojis comme clés (💳, 📅, 🔒...) |
| CSV | `.csv` | `,`, `;`, `\|`, `\t` | CSV standard avec différents séparateurs |
| JSON | `.json` | N/A | JSON plat ou imbriqué |
| Excel | `.xlsx`, `.xls` | N/A | Fichiers Excel natifs |

### Format Emoji KV

Format propriétaire optimisé pour la lisibilité humaine :

```
💳|4111111111111111
📅|12/25
📅|2025
🔒|123
👤|Jean Dupont
🏠|123 Rue de la Paix
🏙️|Paris
📮|75001
🌍|France
📞|+33123456789
📧|jean@example.com
```

**Emojis supportés :**
- 💳 - Numéro de carte
- 📅 - Mois/Année d'expiration
- 🔒 - CVV
- 👤 - Titulaire
- 🏠 - Adresse
- 🏙️ - Ville
- 📮 - Code postal
- 🌍 - Pays
- 📞 - Téléphone
- 📧 - Email

### Formats CSV

```csv
number,month,year,cvv,holder
4111111111111111,12,25,123,Jean Dupont
5500000000000004,06,24,987,Marie Martin
```

Séparateurs automatiquement détectés : virgule, point-virgule, pipe, tabulation, espace.

### Format JSON

**Plat :**
```json
[
  {
    "number": "4111111111111111",
    "month": "12",
    "year": "25",
    "cvv": "123",
    "holder": "Jean Dupont"
  }
]
```

**Imbriqué :**
```json
{
  "cards": [
    {
      "payment": {
        "card": {
          "number": "4111111111111111",
          "expiry": {
            "month": "12",
            "year": "25"
          }
        }
      }
    }
  ]
}
```

## API

### Analyser un fichier

```http
POST /api/card-checker/cards/analyze
Content-Type: multipart/form-data

file: <fichier>
```

**Réponse :**
```json
{
  "format": "emoji_kv",
  "confidence": 0.95,
  "separator": "|",
  "has_header": false,
  "row_count": 10,
  "detected_fields": ["number", "month", "year", "cvv", "holder"],
  "sample_rows": [...],
  "quality_score": 0.88,
  "warnings": []
}
```

### Importer un fichier

```http
POST /api/card-checker/cards/import
Content-Type: multipart/form-data

file: <fichier>
dry_run: false
format: auto
mapping: {"number": "card_num", "cvv": "security_code"}
```

**Réponse :**
```json
{
  "import_id": "imp_1234567890",
  "format_detected": "emoji_kv",
  "imported": 45,
  "skipped": 3,
  "errors": [
    {
      "line": 7,
      "error": "Invalid CVV length"
    }
  ],
  "warnings": [],
  "duration_ms": 1234
}
```

### Import Batch

```http
POST /api/card-checker/cards/import/batch
Content-Type: multipart/form-data

files: <fichier1>, <fichier2>, ...
dry_run: false
skip_duplicates: true
```

### Règles de Validation

```http
GET /api/card-checker/cards/import/validate/rules
```

```json
{
  "rules": {
    "luhn_check": {
      "enabled": true,
      "severity": "error"
    },
    "not_expired": {
      "enabled": true,
      "severity": "error"
    }
  }
}
```

```http
PUT /api/card-checker/cards/import/validate/rules
Content-Type: application/json

{
  "rules": {
    "luhn_check": {"enabled": true},
    "custom_rule": {"enabled": false}
  }
}
```

### Historique des Imports

```http
GET /api/card-checker/cards/import/history?page=1&limit=20
```

### Annuler un Import (Rollback)

```http
POST /api/card-checker/cards/import/history/{import_id}/rollback
```

### Templates

```http
GET /api/card-checker/cards/import/templates
```

```http
POST /api/card-checker/cards/import/templates
Content-Type: application/json

{
  "name": "Mon Template",
  "format": "csv",
  "separator": ",",
  "has_header": true,
  "mapping": {
    "number": "card_number",
    "cvv": "security_code"
  }
}
```

### Export de Rapport

```http
GET /api/card-checker/cards/import/report?import_id={id}&format=pdf
```

## Interface Frontend

### Composants Disponibles

1. **DropZoneComponent** - Zone de drag & drop pour fichiers
2. **ImportPreviewModal** - Prévisualisation avant import
3. **ImportProgressWidget** - Barre de progression temps réel
4. **ImportResultsModal** - Résumé après import
5. **BatchImporter** - Import multi-fichiers
6. **FieldMapper** - Mapping visuel des colonnes
7. **RuleEditor** - Éditeur de règles de validation
8. **TemplateManager** - Gestion des templates
9. **HistoryViewer** - Historique des imports
10. **DebugPanel** - Logs et diagnostics

### Exemple d'utilisation

```javascript
// Analyser un fichier
const analysis = await cardChecker.analyzeFile(file);

// Prévisualiser
cardChecker.showImportPreviewModal(file, analysis);

// Importer
const result = await cardChecker.importFile(file, {
    dry_run: false,
    format: 'auto',
    mapping: null
});

// Résultats
cardChecker.showImportResults(result);

// Batch Import
const batchImporter = new BatchImporter(cardChecker);
batchImporter.showBatchImportModal();

// Templates
const templateManager = new TemplateManager({
    cardChecker: cardChecker
});
templateManager.showModal();
```

## Validation et Qualité

### Règles Intégrées

| Règle | Description | Sévérité |
|-------|-------------|----------|
| `luhn_check` | Algorithme de Luhn | error |
| `not_expired` | Carte non expirée | error |
| `cvv_length` | Longueur CVV valide | error |
| `no_test_cards` | Exclure cartes de test | warning |
| `valid_bin_range` | Plage BIN connue | warning |

### Score de Qualité

Chaque carte reçoit un score de 0 à 1 :

- **Numéro (0-0.3)** : Validité Luhn, format correct
- **Expiration (0-0.2)** : Date future, format valide
- **CVV (0-0.2)** : Longueur correcte
- **Titulaire (0-15)** : Présent, format valide
- **Métadonnées (0-15)** : Adresse complète, téléphone, email

## Performance

### Streaming

Les gros fichiers sont traités par streaming :
- Chunk de 8KB pour lecture
- Traitement par lots de 500 cartes
- Parallélisation avec ThreadPoolExecutor (4 workers)

### Cache

Détection de format mise en cache :
- Clé : Hash MD5 des 4KB premiers octets
- TTL : 24 heures
- Cache en mémoire

### Fichiers Compressés

Support natif pour :
- `.zip` (extraction sécurisée)
- `.gz` (gzip)
- `.bz2` (bzip2)

## Sécurité

### Limitations

- Taille max fichier : 50MB
- Extensions interdites : `.exe`, `.bat`, `.cmd`, `.sh`, `.ps1`, `.dll`
- Rate limiting par utilisateur
- Sanitisation XSS des données

### Validation

- Algorithme de Luhn obligatoire
- Détection des cartes de test
- Validation des formats de date
- Nettoyage automatique des données

## Tests

### Fichiers de Test

Disponibles dans `addons/addon-card-checker/tests/test_files/` :

- `cards_emoji_kv.txt` - Format emoji simple
- `cards_emoji_multi.txt` - Format emoji multi-blocs
- `cards_pipe.txt` - Format pipe séparé
- `cards_comma.csv` - Format CSV standard
- `cards_semicolon.csv` - Format CSV point-virgule
- `cards_space.txt` - Format espace
- `cards_tab.txt` - Format tabulation
- `cards.json` - Format JSON
- `cards_nested.json` - Format JSON imbriqué
- `invalid_cards.txt` - Cartes invalides
- `with_header.csv` - CSV avec en-tête
- `mixed_formats.txt` - Formats différents
- `large_file.txt` - Performance (>1000 cartes)

### Lancer les Tests

```bash
# Tests unitaires
pytest addons/addon-card-checker/tests/test_format_detector.py
pytest addons/addon-card-checker/tests/test_card_manager.py

# Tests de qualité
pytest addons/addon-card-checker/tests/test_quality.py

# Tests de sécurité
pytest addons/addon-card-checker/tests/test_security.py

# Tous les tests
pytest addons/addon-card-checker/tests/
```

## Dépannage

### Erreurs Courantes

**"Format non détecté"**
- Vérifiez que le fichier contient des données valides
- Essayez de spécifier le format manuellement

**"Taux d'erreur élevé"**
- Vérifiez le format des dates (MM/AA ou MM/YYYY)
- Assurez-vous que les numéros passent Luhn

**"Fichier trop volumineux"**
- La limite est de 50MB
- Divisez le fichier en plusieurs parties
- Utilisez l'import batch

### Logs

Activez le mode debug pour plus d'informations :

```python
import logging
logging.getLogger('card_checker.import').setLevel(logging.DEBUG)
```

Ou via le panneau de debug dans l'interface web.

## Développement

### Ajouter un Format Personnalisé

Créez un plugin dans `data/import_plugins/` :

```python
from addons.addon_card_checker.format_plugin_loader import FormatStrategy

class MyCustomFormat(FormatStrategy):
    def detect(self, file_path):
        # Logique de détection
        return DetectionResult(...)

    def parse(self, file_path):
        # Logique de parsing
        return cards
```

### Ajouter une Règle de Validation

```python
from addons.addon_card_checker.custom_validator import ValidationRule

rule = ValidationRule(
    name='my_custom_rule',
    field='number',
    check=lambda card: len(card['number']) == 16,
    severity='error',
    enabled=True
)
```

## Changelog

### Version 2.0

- ✅ Détection automatique de format
- ✅ Support multi-format (Emoji KV, CSV, JSON, Excel)
- ✅ Validation et scoring de qualité
- ✅ Import batch avec progression WebSocket
- ✅ Templates et mapping de champs
- ✅ Historique et rollback
- ✅ Règles de validation personnalisables
- ✅ Streaming pour gros fichiers
- ✅ Support des archives compressées
- ✅ Interface frontend complète
