# Améliorations et Optimisations du Plan d'Import Multi-Format

## 1. Optimisations de Performance

### 1.1 Caching des Formats Détectés

```python
# Problème: Si on importe plusieurs fichiers du même format, on redétecte à chaque fois
# Solution: Mettre en cache la détection de format par "signature" de fichier

class FormatDetector:
    _format_cache = {}  # {file_hash: FormatDetectionResult}
    
    def detect_format(self, file_path: str) -> FormatDetectionResult:
        # Calculer un hash rapide du début du fichier
        file_hash = self._get_file_signature(file_path)
        
        if file_hash in self._format_cache:
            return self._format_cache[file_hash]
        
        result = self._detect_format_impl(file_path)
        self._format_cache[file_hash] = result
        return result
    
    def _get_file_signature(self, file_path: str, sample_size: int = 1024) -> str:
        """Hash rapide des premiers octets pour identifier des fichiers similaires"""
        import hashlib
        with open(file_path, 'rb') as f:
            sample = f.read(sample_size)
        return hashlib.md5(sample).hexdigest()[:16]
```

### 1.2 Traitement Parallèle pour Gros Fichiers

```python
# Problème: Les gros fichiers prennent du temps à traiter
# Solution: Diviser en chunks et traiter en parallèle

def import_parallel(self, file_path: str, max_workers: int = 4) -> Tuple[int, int, List[str]]:
    """Import avec traitement parallèle pour gros fichiers"""
    from concurrent.futures import ThreadPoolExecutor
    
    # Diviser le fichier en blocs
    blocks = self._split_file_into_blocks(file_path, chunk_size=1000)
    
    # Traiter en parallèle
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(self._process_block, blocks))
    
    # Fusionner les résultats
    return self._merge_results(results)
```

### 1.3 Lazy Loading des Dépendances

```python
# Problème: openpyxl, yaml, etc. sont lourds à importer
# Solution: Importer uniquement quand nécessaire

def import_excel(self, file_path: str):
    """Import depuis Excel avec lazy loading"""
    try:
        import openpyxl  # Importé uniquement ici
    except ImportError:
        return 0, 0, ["openpyxl non installé"]
    # Suite...
```

## 2. Améliorations de la Détection

### 2.1 Machine Learning pour la Détection de Format

```python
# Problème: Les règles manuelles ne couvrent pas tous les cas
# Solution: Utiliser un simple modèle ML pour apprendre les patterns

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB

class MLFormatDetector:
    """Détecteur de format avec machine learning"""
    
    def __init__(self):
        self.vectorizer = TfidfVectorizer()
        self.classifier = MultinomialNB()
        self._trained = False
    
    def train(self, training_files: List[Tuple[str, FileFormat]]):
        """Entraîne le modèle avec des fichiers exemples"""
        texts = []
        labels = []
        
        for file_path, format_type in training_files:
            with open(file_path, 'r') as f:
                texts.append(f.read(1000))  # 1000 premiers caractères
            labels.append(format_type.value)
        
        X = self.vectorizer.fit_transform(texts)
        self.classifier.fit(X, labels)
        self._trained = True
    
    def predict(self, file_path: str) -> FileFormat:
        """Prédit le format d'un fichier"""
        if not self._trained:
            return FileFormat.UNKNOWN
        
        with open(file_path, 'r') as f:
            text = f.read(1000)
        
        X = self.vectorizer.transform([text])
        prediction = self.classifier.predict(X)[0]
        return FileFormat(prediction)
```

### 2.2 Détection de Format avec Score de Confiance Pondéré

```python
# Problème: Le score de confiance est trop simpliste
# Solution: Pondérer chaque indicateur selon sa fiabilité

CONFIDENCE_WEIGHTS = {
    'has_emojis': 0.35,        # Très fiable pour emoji_kv
    'luhn_valid': 0.25,        # Très fiable
    'has_separator': 0.15,     # Moyennement fiable
    'date_pattern': 0.10,      # Moyennement fiable
    'field_count': 0.10,       # Peu fiable
    'extension_match': 0.05,   # Peu fiable
}

def calculate_confidence(self, indicators: Dict[str, bool]) -> float:
    """Calcule un score de confiance pondéré"""
    score = 0.0
    for indicator, present in indicators.items():
        if present:
            score += CONFIDENCE_WEIGHTS.get(indicator, 0)
    return min(1.0, score)
```

## 3. Améliorations de la Robustesse

### 3.1 Récupération d'Erreurs Avancée

```python
# Problème: Une seule ligne mal formatée peut faire échouer tout l'import
# Solution: Mode "tolérant aux pannes" avec rapport détaillé

def import_fault_tolerant(self, file_path: str) -> ImportResult:
    """Import qui continue même en cas d'erreurs"""
    imported = 0
    skipped = 0
    errors = []
    
    for line_number, line in enumerate(lines, 1):
        try:
            card = self._parse_line(line)
            if card:
                self._cards[card.id] = card
                imported += 1
        except LuhnError as e:
            errors.append(f"Ligne {line_number}: Numéro invalide (Luhn)")
            skipped += 1
        except MissingFieldError as e:
            errors.append(f"Ligne {line_number}: Champ manquant {e.field}")
            # Essayer de créer une carte partielle
            card = self._create_partial_card(line)
            if card:
                self._cards[card.id] = card
                imported += 1
        except Exception as e:
            errors.append(f"Ligne {line_number}: {str(e)}")
            skipped += 1
    
    return ImportResult(
        imported=imported,
        skipped=skipped,
        errors=errors,
        partial_cards=[...],  # Cartes avec champs manquants
        recovery_attempts=..., # Nombre de tentatives de récupération
    )
```

### 3.2 Validation Progressive

```python
# Problème: On valide tout à la fin, donc on perd du temps
# Solution: Valider progressivement et s'arrêter tôt si trop d'erreurs

class ProgressiveValidator:
    """Validateur qui s'arr��te si le taux d'erreur dépasse un seuil"""
    
    def __init__(self, max_error_rate: float = 0.5):
        self.max_error_rate = max_error_rate
        self.total = 0
        self.errors = 0
    
    def validate(self, card: Card) -> bool:
        """Valide une carte et retourne False si trop d'erreurs"""
        self.total += 1
        
        valid, errors = self.validate_card(card)
        if not valid:
            self.errors += 1
        
        # Vérifier si on dépasse le seuil
        if self.total > 10:
            error_rate = self.errors / self.total
            if error_rate > self.max_error_rate:
                raise TooManyErrorsError(
                    f"Taux d'erreur: {error_rate:.1%}. "
                    "Le format est probablement incorrect."
                )
        
        return valid
```

## 4. Améliorations de l'Expérience Utilisateur

### 4.1 Aperçu Avant Import

```python
# Problème: L'utilisateur ne voit pas ce qui va être importé
# Solution: Générer un aperçu détaillé

def generate_import_preview(self, file_path: str, max_cards: int = 5) -> ImportPreview:
    """Génère un aperçu de l'import sans importer"""
    detection = self.detector.detect_format(file_path)
    
    # Extraire les premières cartes
    sample_cards = []
    for i, block in enumerate(self._parse_file(file_path)):
        if i >= max_cards:
            break
        card_data = self._extract_card_from_block(block)
        sample_cards.append(card_data)
    
    return ImportPreview(
        format=detection.format,
        confidence=detection.confidence,
        total_cards=detection.row_count,
        sample_cards=sample_cards,
        detected_fields=detection.detected_fields,
        warnings=[...],  # Avertissements potentiels
        suggestions=[...],  # Suggestions d'amélioration
    )
```

### 4.2 Mode "Apprentissage" des Formats

```python
# Problème: Si un format n'est pas reconnu, l'utilisateur doit attendre la prochaine version
# Solution: Permettre à l'utilisateur de définir son propre format

class CustomFormatManager:
    """Gère les formats personnalisés définis par l'utilisateur"""
    
    def __init__(self, config_path: str = "custom_formats.json"):
        self.config_path = config_path
        self.custom_formats = self._load_formats()
    
    def add_custom_format(self, name: str, pattern: str, field_mapping: Dict[str, int]):
        """Ajoute un format personnalisé
        
        Exemple:
            name = "MonFormatPersonnalise"
            pattern = r"(\d{16})\|(\d{2})\|(\d{2})\|(\d{3})"
            field_mapping = {"number": 1, "expiry_month": 2, "expiry_year": 3, "cvv": 4}
        """
        self.custom_formats[name] = {
            'pattern': pattern,
            'field_mapping': field_mapping
        }
        self._save_formats()
    
    def try_custom_formats(self, line: str) -> Optional[Dict[str, str]]:
        """Essaye tous les formats personnalisés"""
        for format_name, format_def in self.custom_formats.items():
            match = re.match(format_def['pattern'], line)
            if match:
                result = {}
                for field, group in format_def['field_mapping'].items():
                    result[field] = match.group(group)
                return result
        return None
```

### 4.3 Mode Interactif de Correction

```python
# Problème: Quand l'import échoue, l'utilisateur ne sait pas pourquoi
# Solution: Mode interactif qui demande à l'utilisateur de corriger

def import_interactive(self, file_path: str) -> Tuple[int, int, List[str]]:
    """Import avec mode interactif en cas d'erreur"""
    imported = 0
    skipped = 0
    errors = []
    
    for line_number, line in enumerate(lines, 1):
        try:
            card = self._parse_line(line)
            if not card:
                # Demander à l'utilisateur
                print(f"Ligne {line_number}: Format non reconnu")
                print(f"Contenu: {line}")
                choice = input("Ignorer (i), Corriger (c), ou Arrêter (s)? ")
                
                if choice == 'c':
                    corrected = input("Entrez la ligne corrigée: ")
                    card = self._parse_line(corrected)
                elif choice == 's':
                    break
                else:
                    skipped += 1
                    continue
            
            self._cards[card.id] = card
            imported += 1
        except Exception as e:
            print(f"Erreur ligne {line_number}: {e}")
            continue
    
    return imported, skipped, errors
```

## 5. Améliorations de la Sécurité

### 5.1 Sanitisation des Données

```python
# Problème: Les fichiers peuvent contenir du code malveillant ou des scripts
# Solution: Sanitiser toutes les données entrantes

import html
import bleach

def sanitize_string(self, value: str) -> str:
    """Sanitise une chaîne de caractères"""
    # Décoder les entités HTML
    value = html.unescape(value)
    # Retirer les tags HTML/JS dangereux
    value = bleach.clean(value, tags=[], strip=True)
    # Limiter la longueur
    value = value[:1000]
    return value.strip()
```

### 5.2 Validation de Taille de Fichier

```python
# Problème: Les très gros fichiers peuvent bloquer le système
# Solution: Limiter la taille et utiliser le streaming

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
CHUNK_SIZE = 8192

def import_streaming(self, file_path: str):
    """Import avec streaming pour les gros fichiers"""
    file_size = os.path.getsize(file_path)
    
    if file_size > MAX_FILE_SIZE:
        raise FileTooLargeError(
            f"Le fichier fait {file_size/1024/1024:.1f} MB. "
            f"Maximum: {MAX_FILE_SIZE/1024/1024} MB"
        )
    
    # Lire par chunks
    with open(file_path, 'r') as f:
        buffer = ""
        while True:
            chunk = f.read(CHUNK_SIZE)
            if not chunk:
                break
            buffer += chunk
            # Traiter les lignes complètes
            while '\n' in buffer:
                line, buffer = buffer.split('\n', 1)
                self._process_line(line)
```

## 6. Améliorations des Tests

### 6.1 Génération de Fichiers de Test Automatique

```python
# Problème: Tester tous les formats manuellement est long
# Solution: Générer automatiquement des fichiers de test

class TestFileGenerator:
    """Génère des fichiers de test dans tous les formats"""
    
    def generate_test_files(self, output_dir: str, cards_count: int = 10):
        """Génère des fichiers de test dans tous les formats supportés"""
        
        test_cards = self._generate_random_cards(cards_count)
        
        # Format pipe
        self._write_pipe_file(f"{output_dir}/test_pipe.txt", test_cards)
        
        # Format emoji_kv
        self._write_emoji_kv_file(f"{output_dir}/test_emoji.txt", test_cards)
        
        # Format CSV
        self._write_csv_file(f"{output_dir}/test.csv", test_cards)
        
        # Format JSON
        self._write_json_file(f"{output_dir}/test.json", test_cards)
        
        # Format mixte (pour tester la robustesse)
        self._write_mixed_file(f"{output_dir}/test_mixed.txt", test_cards)
```

### 6.2 Tests de Régression

```python
# Problème: Les changements peuvent casser des formats existants
# Solution: Tests de régression automatiques

def run_regression_tests(self):
    """Exécute les tests de régression"""
    test_files = [
        "test_files/emoji_kv.txt",
        "test_files/pipe.txt",
        "test_files/csv.csv",
        # ...
    ]
    
    results = []
    for test_file in test_files:
        expected = self._load_expected_results(test_file + ".expected")
        actual = self.import_smart(test_file)
        
        if actual.imported != expected.imported:
            results.append({
                'file': test_file,
                'status': 'FAILED',
                'expected': expected.imported,
                'actual': actual.imported
            })
        else:
            results.append({
                'file': test_file,
                'status': 'PASSED'
            })
    
    return results
```

## 7. Améliorations de l'Extensibilité

### 7.1 Système de Plugins

```python
# Problème: Ajouter un nouveau format nécessite de modifier le code core
# Solution: Système de plugins pour les formats

class FormatPlugin:
    """Classe de base pour les plugins de format"""
    
    def detect(self, file_path: str) -> float:
        """Retourne un score de confiance (0-1)"""
        raise NotImplementedError
    
    def import_cards(self, file_path: str) -> Tuple[int, int, List[str]]:
        """Importe les cartes depuis le fichier"""
        raise NotImplementedError

class PluginManager:
    """Gère les plugins de format"""
    
    def __init__(self):
        self.plugins = []
    
    def register_plugin(self, plugin: FormatPlugin):
        """Enregistre un nouveau plugin"""
        self.plugins.append(plugin)
    
    def detect_format(self, file_path: str) -> Tuple[FormatPlugin, float]:
        """Détecte le meilleur format pour un fichier"""
        best_plugin = None
        best_score = 0.0
        
        for plugin in self.plugins:
            score = plugin.detect(file_path)
            if score > best_score:
                best_score = score
                best_plugin = plugin
        
        return best_plugin, best_score
```

### 7.2 Fichier de Configuration Personnalisable

```python
# Problème: Les paramètres de détection sont hardcodés
# Solution: Fichier de configuration YAML

# config/import_config.yaml
formats:
  emoji_kv:
    enabled: true
    confidence_threshold: 0.5
    emojis: ['💳', '📅', '🔒', '👤', '🏠', '🏦']
  
  pipe:
    enabled: true
    confidence_threshold: 0.7
    separator: '|'
  
  csv:
    enabled: true
    confidence_threshold: 0.6
    separators: [',', ';', ':']

import_settings:
  max_file_size: 10485760  # 10 MB
  parallel_workers: 4
  error_tolerance: 0.5  # 50% d'erreurs max

field_mappings:
  card_number:
    - CCNUM
    - Num carte
    - Number
    - card
  expiry:
    - EXP
    - Date Expiration
    - Expiry
```

## 8. Priorisation des Améliorations

### Phase 1 (Essentiel - Immédiat)
- [ ] Caching des formats détectés
- [ ] Aperçu avant import
- [ ] Validation progressive
- [ ] Sanitisation des données

### Phase 2 (Important - Court terme)
- [ ] Traitement parallèle pour gros fichiers
- [ ] Récupération d'erreurs avancée
- [ ] Système de formats personnalisés
- [ ] Fichier de configuration

### Phase 3 (Amélioration - Moyen terme)
- [ ] Machine Learning pour la détection
- [ ] Système de plugins
- [ ] Mode interactif de correction
- [ ] Tests de régression

### Phase 4 (Optimisation - Long terme)
- [ ] Génération automatique de fichiers de test
- [ ] Streaming pour très gros fichiers
- [ ] Compression de l'historique d'import
