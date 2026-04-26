# Plan : Import Multi-Format avec Détection Automatique

## Résumé

Le bouton "Importer" du Card Checker est actuellement limité aux formats JSON. Ce plan vise à permettre l'import de **n'importe quel format de fichier** avec une **détection automatique intelligente** du format et de la structure des données.

## Architecture Actuelle

```mermaid
graph TD
    A[Frontend: card-checker.js] -->|showImportDialog| B[File Input .csv,.json,.txt]
    B -->|importCards| C[API: /api/card-checker/cards/import]
    C -->|import_auto| D[card_manager.py]
    D -->|Extension| E{.csv ?}
    E -->|Oui| F[import_csv]
    E -->|Non| G{.json ?}
    G -->|Oui| H[import_json]
    G -->|Non| I{.txt ?}
    I -->|Oui| J[import_txt]
    I -->|Non| K[Erreur: Format non supporté]
```

## Architecture Proposée

```mermaid
graph TD
    A[Frontend: card-checker.js] -->|showImportDialog| B[File Input: tous formats]
    B -->|analyzeFile| C[API: /api/card-checker/cards/analyze]
    C -->|detect_format| D[format_detector.py]
    D --> E[Détection intelligente]
    E --> F{Format détecté}
    F -->|CSV/Pipe/Excel| G[Prévisualisation]
    F -->|JSON| G
    F -->|Inconnu| H[Détection générique]
    G --> I[Utilisateur confirme]
    I --> J[API: /api/card-checker/cards/import]
    J -->|import_smart| K[card_manager.py]
    K --> L[DataQualityManager]
    L --> M[Nettoyage & Validation]
    M --> N[Import des cartes]
    N --> O[Rapport détaillé]
```

## Modules à Créer

### 1. `format_detector.py`

Ce module sera responsable de la détection automatique du format de fichier, avec un support particulier pour le format clé:valeur avec emojis.

```python
# Structure proposée

import re
import emoji
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

class FileFormat(Enum):
    """Formats de fichier supportés"""
    EMOJI_KV = "emoji_kv"        # 💳 CCNUM : 4165387667463313
    CSV_PIPE = "csv_pipe"        # number|month|year|cvv|name
    CSV_COMMA = "csv_comma"      # number,month,year,cvv,name
    CSV_SEMICOLON = "csv_semicolon"  # number;month;year;cvv;name
    SPACE_DELIMITED = "space"    # number month year cvv name
    JSON = "json"
    EXCEL = "excel"
    UNKNOWN = "unknown"

# Emojis marqueurs pour les champs
EMOJI_MARKERS = {
    'card': ['💳'],
    'expiry': ['📅', '🗓️'],
    'cvv': ['🔒', '🔐'],
    'holder': ['👤', '👨', '👩'],
    'address': ['🏠', '🏡'],
    'bank': ['🏦', '🏛️'],
    'separator': ['🍛', '🍓', '🦊', '🚩'],
}

# Mapping des variantes de noms de champs
FIELD_MAPPING = {
    # Numéro de carte
    'CCNUM': 'number',
    'Num carte': 'number',
    'Number': 'number',
    'card': 'number',
    'num': 'number',
    'numero': 'number',
    
    # Expiration
    'EXP': 'expiry',
    'Date Expiration': 'expiry',
    'Expiry': 'expiry',
    'Exp': 'expiry',
    'date': 'expiry',
    'expiration': 'expiry',
    
    # CVV
    'CVV': 'cvv',
    'Cryptogramme visuel': 'cvv',
    'CVC': 'cvv',
    'cvv2': 'cvv',
    'crypto': 'cvv',
    
    # Titulaire
    'TITULAIRE': 'cardholder_name',
    'Titulaire': 'cardholder_name',
    'Holder': 'cardholder_name',
    'Name': 'name',
    'Nom': 'cardholder_name',
    'Prénom': 'cardholder_name',
    'Prenom': 'cardholder_name',
    
    # Métadata
    'ADRESSE': 'address',
    'Adresse': 'address',
    'BIN INFOS': 'bank_info',
    'Banque': 'bank_info',
    'Bank': 'bank_info',
    'Email': 'email',
    'EMAIL': 'email',
}

@dataclass
class FormatDetectionResult:
    """Résultat de la détection de format"""
    format: FileFormat
    confidence: float  # 0.0 à 1.0
    separator: Optional[str]
    has_header: bool
    sample_rows: List[Dict[str, str]]
    detected_fields: List[str]
    row_count: int
    quality_score: float
    metadata: Dict[str, any]  # Infos supplémentaires

class FormatDetector:
    """Détecte automatiquement le format d'un fichier de cartes"""

    def detect_format(self, file_path: str) -> FormatDetectionResult:
        """
        Analyse le fichier et détecte son format.

        Stratégie de détection:
        1. Détection d'emojis (prioritaire pour format emoji_kv)
        2. Vérifier l'extension (indice, mais pas décisif)
        3. Lire les premières lignes
        4. Tester chaque séparateur candidat
        5. Vérifier la validation Luhn sur les cartes
        6. Détecter les patterns de date
        7. Calculer un score de confiance
        """
        lines = self._read_sample_lines(file_path, max_lines=50)
        
        # Priorité 1: Détection format emoji_kv
        emoji_result = self._detect_emoji_kv_format(lines)
        if emoji_result.confidence > 0.7:
            return emoji_result
        
        # Priorité 2: Formats structurés (CSV, pipe, etc.)
        # ... reste de la logique
        
        pass

    def _detect_emoji_kv_format(self, lines: List[str]) -> FormatDetectionResult:
        """
        Détecte si le fichier utilise le format clé:valeur avec emojis.
        
        Cherche des lignes contenant:
        - Un emoji marqueur (💳, 📅, 🔒, etc.)
        - Suivi d'un nom de champ connu
        - Suivi de ':' 
        - Suivi d'une valeur
        """
        emoji_count = 0
        valid_lines = 0
        sample_data = []
        detected_fields = set()
        
        for line in lines[:20]:  # Analyser les 20 premières lignes
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            
            # Chercher un emoji en début de ligne
            emoji_pos = self._find_emoji_position(line)
            if emoji_pos >= 0:
                emoji_count += 1
                
                # Extraire la partie après l'emoji
                rest = line[emoji_pos+1:].strip()
                
                # Parser clé:valeur
                if ':' in rest:
                    key, value = rest.split(':', 1)
                    key = key.strip()
                    value = value.strip()
                    
                    # Normaliser la clé
                    normalized_key = self._normalize_field_name(key)
                    if normalized_key:
                        detected_fields.add(normalized_key)
                        valid_lines += 1
                        sample_data.append({normalized_key: value})
        
        # Calculer le score de confiance
        confidence = 0.0
        if emoji_count > 0 and valid_lines > 0:
            confidence = min(1.0, (emoji_count / len(lines)) * 2)
            if 'number' in detected_fields:
                confidence += 0.2
            if 'expiry' in detected_fields:
                confidence += 0.1
            if 'cvv' in detected_fields:
                confidence += 0.1
        
        return FormatDetectionResult(
            format=FileFormat.EMOJI_KV if confidence > 0.5 else FileFormat.UNKNOWN,
            confidence=confidence,
            separator=':',
            has_header=False,
            sample_rows=sample_data[:5],
            detected_fields=list(detected_fields),
            row_count=self._count_emoji_blocks(lines),
            quality_score=self._calculate_emoji_quality(lines),
            metadata={'emoji_count': emoji_count, 'valid_lines': valid_lines}
        )
    
    def _find_emoji_position(self, text: str) -> int:
        """Retourne la position du premier emoji dans le texte"""
        all_markers = []
        for marker_list in EMOJI_MARKERS.values():
            all_markers.extend(marker_list)
        
        for marker in all_markers:
            pos = text.find(marker)
            if pos >= 0:
                return pos
        return -1
    
    def _normalize_field_name(self, field_name: str) -> Optional[str]:
        """Normalise un nom de champ vers le champ standard"""
        return FIELD_MAPPING.get(field_name.strip())
    
    def _count_emoji_blocks(self, lines: List[str]) -> int:
        """
        Compte le nombre de blocs de cartes (séparés par des lignes vides ou emojis de séparation)
        """
        count = 0
        has_card_data = False
        
        for line in lines:
            line = line.strip()
            
            # Vérifier si c'est un séparateur de section
            if any(emoji in line for emoji in EMOJI_MARKERS['separator']):
                if has_card_data:
                    count += 1
                    has_card_data = False
                continue
            
            # Vérifier si c'est une ligne de données
            if self._find_emoji_position(line) >= 0 and ':' in line:
                has_card_data = True
        
        if has_card_data:
            count += 1
        
        return max(1, count)
    
    def _calculate_emoji_quality(self, lines: List[str]) -> float:
        """
        Calcule un score de qualité pour le format emoji_kv.
        Vérifie: présence des champs obligatoires, validité Luhn, etc.
        """
        score = 0.0
        required_fields = {'number', 'expiry', 'cvv'}
        found_fields = set()
        
        for line in lines:
            emoji_pos = self._find_emoji_position(line)
            if emoji_pos >= 0 and ':' in line:
                rest = line[emoji_pos+1:].strip()
                key, value = rest.split(':', 1)
                normalized = self._normalize_field_name(key.strip())
                
                if normalized in required_fields:
                    found_fields.add(normalized)
                    
                    # Validation supplémentaire
                    if normalized == 'number' and self._validate_luhn(value.strip()):
                        score += 0.3
        
        # Champs requis trouvés
        score += len(found_fields & required_fields) * 0.2
        
        return min(1.0, score)
    
    def _validate_luhn(self, card_number: str) -> bool:
        """Validation Luhn du numéro de carte"""
        num = re.sub(r'[\s-]', '', card_number)
        if not num.isdigit() or len(num) < 13:
            return False
        
        # Algorithme de Luhn
        total = 0
        for i, digit in enumerate(reversed(num)):
            d = int(digit)
            if i % 2 == 1:
                d *= 2
                if d > 9:
                    d -= 9
            total += d
        
        return total % 10 == 0
```

### 2. Modifications dans `card_manager.py`

```python
# Nouvelles méthodes à ajouter

class CardManager:

    def import_smart(self, file_path: str) -> ImportResult:
        """
        Import avec détection automatique intelligente.
        Remplace import_auto() avec une approche plus robuste.
        """
        from .format_detector import FormatDetector

        detector = FormatDetector()
        detection = detector.detect_format(file_path)

        # Import selon le format détecté
        if detection.format == FileFormat.EMOJI_KV:
            return self.import_emoji_kv(file_path)
        elif detection.format == FileFormat.EXCEL:
            return self.import_excel(file_path)
        elif detection.format in [FileFormat.CSV_PIPE, FileFormat.CSV_COMMA, FileFormat.CSV_SEMICOLON]:
            return self.import_csv(
                file_path,
                separator=detection.separator,
                has_header=detection.has_header
            )
        elif detection.format == FileFormat.JSON:
            return self.import_json(file_path)
        elif detection.format == FileFormat.SPACE_DELIMITED:
            return self.import_txt(file_path, separator=" ")
        else:
            # Tentative de parsing générique
            return self.import_generic(file_path)

    def import_emoji_kv(self, file_path: str) -> Tuple[int, int, List[str]]:
        """
        Import depuis un fichier format clé:valeur avec emojis.
        
        Format attendu:
            💳 CCNUM : 4165387667463313
            📅 EXP : 03/27
            🔒 CVV : 559
            👤 TITULAIRE : Fruit valerie
            🏠 ADRESSE : 8 square montferrands , 78160 Marly-le-Roi
        
        Les cartes sont séparées par des lignes vides ou des emojis de séparation (🍛, 🍓, etc.)
        """
        from .format_detector import EMOJI_MARKERS, FIELD_MAPPING
        
        imported = 0
        skipped = 0
        errors = []
        
        # Lire tout le fichier
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()
        except UnicodeDecodeError:
            # Réessayer avec un encodage différent
            with open(file_path, 'r', encoding='latin-1') as f:
                lines = f.readlines()
        
        # Parser les blocs de cartes
        card_blocks = self._parse_emoji_blocks(lines)
        
        for block_idx, block in enumerate(card_blocks):
            try:
                # Extraire les données du bloc
                card_data = self._extract_card_from_emoji_block(block)
                
                if not card_data.get('number'):
                    errors.append(f"Bloc {block_idx+1}: Numéro de carte manquant")
                    skipped += 1
                    continue
                
                # Créer la carte
                card = Card(
                    id="",
                    number=card_data.get('number', ''),
                    expiry_month=card_data.get('expiry_month', ''),
                    expiry_year=card_data.get('expiry_year', ''),
                    cvv=card_data.get('cvv', ''),
                    cardholder_name=card_data.get('cardholder_name', '')
                )
                
                # Ajouter les métadonnées (adresse, banque, email, etc.)
                if card_data.get('address'):
                    card.metadata['address'] = card_data['address']
                if card_data.get('bank_info'):
                    card.metadata['bank_info'] = card_data['bank_info']
                if card_data.get('email'):
                    card.metadata['email'] = card_data['email']
                
                # Validation
                valid, card_errors = self.validate_card(card)
                if not valid:
                    errors.append(f"Bloc {block_idx+1}: {', '.join(card_errors)}")
                    skipped += 1
                    continue
                
                # Vérifier les doublons
                if self._find_by_number(card.number):
                    errors.append(f"Bloc {block_idx+1}: Carte déjà existante")
                    skipped += 1
                    continue
                
                # Sauvegarder
                self._cards[card.id] = card
                imported += 1
                
            except Exception as e:
                errors.append(f"Bloc {block_idx+1}: {str(e)}")
                skipped += 1
        
        if imported > 0:
            self._save()
        
        logger.info(f"Emoji KV import: {imported} imported, {skipped} skipped")
        return imported, skipped, errors
    
    def _parse_emoji_blocks(self, lines: List[str]) -> List[List[str]]:
        """
        Parse le fichier en blocs de cartes.
        Chaque bloc est séparé par une ligne vide ou un emoji de séparation.
        """
        blocks = []
        current_block = []
        separator_emojis = set()
        for marker_list in EMOJI_MARKERS['separator']:
            separator_emojis.update(marker_list)
        
        for line in lines:
            stripped = line.strip()
            
            # Vérifier si c'est un séparateur de section
            if any(emoji in stripped for emoji in separator_emojis):
                if current_block:
                    blocks.append(current_block)
                    current_block = []
                continue
            
            # Ligne vide = séparation de bloc
            if not stripped:
                if current_block:
                    blocks.append(current_block)
                    current_block = []
                continue
            
            # Ajouter la ligne au bloc actuel
            current_block.append(line)
        
        # Ajouter le dernier bloc
        if current_block:
            blocks.append(current_block)
        
        return blocks
    
    def _extract_card_from_emoji_block(self, block: List[str]) -> Dict[str, str]:
        """
        Extrait les données d'une carte depuis un bloc de lignes emoji.
        
        Retourne un dict avec:
        - number
        - expiry_month, expiry_year (ou expiry combiné)
        - cvv
        - cardholder_name
        - address (optionnel)
        - bank_info (optionnel)
        - email (optionnel)
        """
        card_data = {}
        metadata = {}
        
        for line in block:
            stripped = line.strip()
            
            # Trouver la position de l'emoji
            emoji_pos = self._find_emoji_in_line(stripped)
            if emoji_pos < 0:
                continue
            
            # Extraire clé:valeur
            rest = stripped[emoji_pos+1:].strip()
            if ':' not in rest:
                continue
            
            key, value = rest.split(':', 1)
            key = key.strip()
            value = value.strip()
            
            # Normaliser la clé
            normalized_key = FIELD_MAPPING.get(key)
            if not normalized_key:
                continue
            
            # Traiter selon le type
            if normalized_key == 'number':
                card_data['number'] = value
            elif normalized_key == 'cvv':
                card_data['cvv'] = value
            elif normalized_key == 'cardholder_name':
                card_data['cardholder_name'] = value
            elif normalized_key == 'expiry':
                # Parser la date (MM/YY, MM/YYYY, YY/YY, etc.)
                month, year = self._parse_expiry_date(value)
                card_data['expiry_month'] = month
                card_data['expiry_year'] = year
            elif normalized_key in ['address', 'bank_info', 'email']:
                metadata[normalized_key] = value
        
        # Fusionner les métadonnées
        card_data.update(metadata)
        
        return card_data
    
    def _find_emoji_in_line(self, line: str) -> int:
        """Trouve la position du premier emoji dans la ligne"""
        all_emojis = []
        for marker_list in EMOJI_MARKERS.values():
            all_emojis.extend(marker_list)
        
        for emoji_marker in all_emojis:
            pos = line.find(emoji_marker)
            if pos >= 0:
                return pos
        return -1
    
    def _parse_expiry_date(self, expiry: str) -> Tuple[str, str]:
        """
        Parse une date d'expiration dans différents formats.
        
        Formats supportés:
        - MM/YY (01/28)
        - MM/YYYY (01/2028)
        - YY-MM (28-01)
        - YYYY-MM (2028-01)
        - M/YY (1/28)
        """
        import re
        from datetime import datetime
        
        # Nettoyer
        expiry = expiry.strip()
        
        # Format MM/YY ou MM/YYYY
        if '/' in expiry:
            parts = expiry.split('/')
            if len(parts) == 2:
                month = parts[0].strip().zfill(2)
                year = parts[1].strip()
                # Si année à 2 chiffres, ajouter 20
                if len(year) == 2:
                    year = '20' + year
                return month, year
        
        # Format YY-MM ou YYYY-MM
        if '-' in expiry:
            parts = expiry.split('-')
            if len(parts) == 2:
                year = parts[0].strip()
                month = parts[1].strip().zfill(2)
                # Si année à 2 chiffres, ajouter 20
                if len(year) == 2:
                    year = '20' + year
                return month, year
        
        # Format avec mois en texte (jan, feb, etc.)
        # ... extension possible
        
        return '', ''  # Échec du parsing

    def import_universal(self, file_path: str) -> Tuple[int, int, List[str]]:
        """
        Import universel qui essaie TOUTES les méthodes possibles.
        
        Ordre de tentative:
        1. Format emoji_kv (détection d'emojis)
        2. Format JSON (parsing JSON)
        3. Formats structurés (séparateurs connus)
        4. Extraction par regex (format libre)
        5. Format XML/YAML
        6. Format encodé (base64, hex)
        7. Best effort (extraction de tous les nombres 13-19 chiffres)
        """
        imported = 0
        skipped = 0
        errors = []
        
        try:
            # Lire le fichier
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            with open(file_path, 'r', encoding='latin-1') as f:
                content = f.read()
        
        # Méthode 1: Format emoji_kv
        if self._contains_emojis(content):
            result = self._try_import_emoji_kv(content)
            if result[0] > 0:  # Si importé avec succès
                return result
        
        # Méthode 2: Format JSON
        if self._looks_like_json(content):
            result = self._try_import_json(content)
            if result[0] > 0:
                return result
        
        # Méthode 3: Formats structurés
        for separator in ['|', ',', ';', ':', '::', '\t', ' ', '~', '#', '-', '/', '\\']:
            result = self._try_import_separator(content, separator)
            if result[0] > 0:
                return result
        
        # Méthode 4: Extraction par regex
        result = self._try_import_regex(content)
        if result[0] > 0:
            return result
        
        # Méthode 5: Format XML
        if self._looks_like_xml(content):
            result = self._try_import_xml(content)
            if result[0] > 0:
                return result
        
        # Méthode 6: Format YAML
        if self._looks_like_yaml(content):
            result = self._try_import_yaml(content)
            if result[0] > 0:
                return result
        
        # Méthode 7: Format encodé (base64, hex)
        result = self._try_import_encoded(content)
        if result[0] > 0:
            return result
        
        # Méthode 8: Best effort - extraire tous les numéros de carte potentiels
        result = self._try_import_best_effort(content)
        if result[0] > 0:
            return result
        
        # Rien n'a fonctionné
        errors.append("Unable to detect any valid card format in the file")
        return 0, 0, errors
    
    def _contains_emojis(self, content: str) -> bool:
        """Vérifie si le contenu contient des emojis marqueurs"""
        for emoji_list in EMOJI_MARKERS.values():
            for emoji in emoji_list:
                if emoji in content:
                    return True
        return False
    
    def _looks_like_json(self, content: str) -> bool:
        """Vérifie si le contenu ressemble à du JSON"""
        content = content.strip()
        return (content.startswith('{') or content.startswith('[')) and content.endswith(()) or content.endswith(']'))
    
    def _looks_like_xml(self, content: str) -> bool:
        """Vérifie si le contenu ressemble à du XML"""
        return '<' in content and '>' in content and '</' in content
    
    def _looks_like_yaml(self, content: str) -> bool:
        """Vérifie si le contenu ressemble à du YAML"""
        return ':' in content and not any(sep in content for sep in ['|', ',', ';', '\t'])
    
    def _try_import_regex(self, content: str) -> Tuple[int, int, List[str]]:
        """
        Extrait les cartes en utilisant des regex patterns.
        Fonctionne pour les formats non structurés.
        """
        import re
        
        imported = 0
        skipped = 0
        errors = []
        
        # Regex pour trouver les numéros de carte (13-19 chiffres)
        card_numbers = re.findall(r'\b(\d{13,19})\b', content)
        
        # Filtrer avec Luhn
        valid_cards = []
        for num in card_numbers:
            if self._validate_luhn(num):
                valid_cards.append(num)
        
        # Pour chaque numéro, chercher l'expiration et CVV autour
        for card_num in valid_cards:
            try:
                # Chercher le contexte autour du numéro
                context = self._get_context_around(content, card_num)
                
                # Extraire expiration et CVV du contexte
                expiry_match = re.search(r'(\d{2})[/-](\d{2,4})', context)
                cvv_match = re.search(r'\b(\d{3,4})\b', context)
                
                if expiry_match:
                    month = expiry_match.group(1).zfill(2)
                    year = expiry_match.group(2)
                    if len(year) == 2:
                        year = '20' + year
                    
                    cvv = cvv_match.group(1) if cvv_match else ''
                    
                    # Créer la carte
                    card = Card(
                        id="",
                        number=card_num,
                        expiry_month=month,
                        expiry_year=year,
                        cvv=cvv,
                        cardholder_name=""
                    )
                    
                    valid, card_errors = self.validate_card(card)
                    if valid and not self._find_by_number(card.number):
                        self._cards[card.id] = card
                        imported += 1
                    else:
                        skipped += 1
                else:
                    skipped += 1
                    
            except Exception as e:
                errors.append(f"Error importing {card_num}: {str(e)}")
                skipped += 1
        
        if imported > 0:
            self._save()
        
        return imported, skipped, errors
    
    def _get_context_around(self, content: str, search_term: str, window: int = 200) -> str:
        """Extrait le contexte autour d'un terme recherché"""
        pos = content.find(search_term)
        if pos < 0:
            return ""
        start = max(0, pos - window)
        end = min(len(content), pos + len(search_term) + window)
        return content[start:end]
    
    def _try_import_encoded(self, content: str) -> Tuple[int, int, List[str]]:
        """
        Tente d'importer depuis du contenu encodé (base64, hex).
        """
        import base64
        import binascii
        
        # Essayer base64
        try:
            # Nettoyer le contenu (retirer espaces, newlines)
            clean_content = content.replace('\n', '').replace('\r', '').replace(' ', '')
            decoded = base64.b64decode(clean_content).decode('utf-8')
            # Essayer d'importer le contenu décodé
            return self._try_import_separator(decoded, '|')
        except:
            pass
        
        # Essayer hexadécimal
        try:
            clean_content = content.replace('\n', '').replace('\r', '').replace(' ', '')
            decoded = binascii.unhexlify(clean_content).decode('utf-8')
            return self._try_import_separator(decoded, '|')
        except:
            pass
        
        return 0, 0, ["Unable to decode content"]
    
    def _try_import_best_effort(self, content: str) -> Tuple[int, int, List[str]]:
        """
        Dernière recours: extraire tous les numéros de carte valides
        sans se soucier de l'expiration ou CVV.
        """
        import re
        
        imported = 0
        skipped = 0
        errors = []
        
        # Trouver tous les numéros de carte potentiels
        card_numbers = re.findall(r'\b(\d{13,19})\b', content)
        
        # Filtrer avec Luhn
        for num in card_numbers:
            if self._validate_luhn(num):
                try:
                    # Créer une carte partielle
                    card = Card(
                        id="",
                        number=num,
                        expiry_month="",
                        expiry_year="",
                        cvv="",
                        cardholder_name=""
                    )
                    
                    if not self._find_by_number(card.number):
                        self._cards[card.id] = card
                        imported += 1
                    else:
                        skipped += 1
                except Exception as e:
                    errors.append(f"Error importing {num}: {str(e)}")
                    skipped += 1
        
        if imported > 0:
            self._save()
        
        return imported, skipped, errors

    def import_excel(self, file_path: str) -> Tuple[int, int, List[str]]:
        """Import depuis Excel (xlsx, xls)"""
        try:
            import openpyxl
        except ImportError:
            return 0, 0, ["openpyxl non installé. pip install openpyxl"]
        
        # Implémentation...
        pass

    def import_generic(self, file_path: str) -> Tuple[int, int, List[str]]:
        """
        Import générique qui essaie plusieurs approches.
        Utilise le FormatDetector pour chaque ligne.
        """
        pass
```

### 3. Modifications dans `api.py`

```python
# Nouveau endpoint

@bp.route('/cards/analyze', methods=['POST'])
def analyze_cards_file():
    """
    Analyse un fichier sans l'importer.
    Retourne le format détecté et un aperçu des données.
    """
    if 'file' not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files['file']
    # Sauvegarde temporaire...
    # Analyse avec FormatDetector...
    return jsonify({
        "format": detection.format.value,
        "confidence": detection.confidence,
        "separator": detection.separator,
        "has_header": detection.has_header,
        "sample_rows": detection.sample_rows[:5],  # 5 premières lignes
        "detected_fields": detection.detected_fields,
        "row_count": detection.row_count,
        "quality_score": detection.quality_score
    })

# Modification de l'endpoint existant

@bp.route('/cards/import', methods=['POST'])
def import_cards():
    """Import cards from file with auto-detection."""
    # ... code existant ...
    # Remplacer import_auto par import_smart
    imported, skipped, errors = card_manager.import_smart(str(temp_path))

    # Retourner plus d'informations
    return jsonify({
        "success": True,
        "imported": imported,
        "skipped": skipped,
        "errors": errors[:10],
        "format_detected": format_info  # Nouveau
    })
```

### 4. Modifications dans `card-checker.js`

```javascript
// Nouvelle fonction d'analyse

async analyzeFile(file) {
    const formData = new FormData();
    formData.append('file', file);

    const response = await fetch(`${this.apiBase}/cards/analyze`, {
        method: 'POST',
        body: formData
    });

    return await response.json();
}

// Modification de showImportDialog

async showImportDialog() {
    const input = document.createElement('input');
    input.type = 'file';
    // Supprimer la restriction: plus de .accept
    // input.accept = '*';

    input.onchange = async (e) => {
        if (e.target.files[0]) {
            const file = e.target.files[0];

            // Analyser d'abord
            const analysis = await this.analyzeFile(file);

            // Afficher la modal de confirmation
            this.showImportPreviewModal(file, analysis);
        }
    };
    input.click();
}

showImportPreviewModal(file, analysis) {
    // Créer une modal avec:
    // - Format détecté avec indicateur de confiance
    // - Aperçu des 5 premières lignes
    // - Options (séparateur, header, etc.)
    // - Boutons: "Importer" | "Annuler"
}
```

## Objectif : Supporter le Maximum de Formats

Le système doit être capable d'importer des cartes depuis **n'importe quel format de fichier** sans configuration préalable. La détection doit être complètement automatique.

### Stratégie de Détection Universelle

```mermaid
graph TD
    A[Fichier à importer] --> B{Détection de contenu}
    B --> C{Contient des emojis ?}
    C -->|Oui| D[Format Emoji KV]
    C -->|Non| E{Contient du JSON ?}
    E -->|Oui| F[Format JSON]
    E -->|Non| G{Ligne structurée ?}
    G -->|Oui| H[Détection séparateur]
    G -->|Non| I{Numéro de carte présent ?}
    I -->|Oui| J[Extraction par regex]
    I -->|Non| K[Format inconnu]
    H --> L{Test séparateurs}
    L --> M[Séparateur trouvé]
    M --> N[Parser selon séparateur]
```

## Formats Supportés

### Format 1 : Clé:Valeur avec Emojis (Prioritaire)

Les fichiers contiennent des cartes dans un format clé:valeur utilisant des emojis comme marqueurs. C'est le **format le plus courant** dans les fichiers réels.

**Exemple 1 - Format simple :**
```
Titulaire : TUAKOMBO Lesly
💳 Num carte : 4165387667463313
💳 Date Expiration : 01/28
💳 Cryptogramme visuel : 558
```

**Exemple 2 - Format compact CCNUM :**
```
💳 CCNUM : 5294340081763553
📅 EXP : 03/27
🔒 CVV : 559
👤 TITULAIRE : Fruit valerie
🏠 ADRESSE : 8 square montferrands , 78160 Marly-le-Roi
```

**Exemple 3 - Format avec infos bancaires :**
```
💳 CCNUM : 5130240063005072
📅 EXP : 01/27
🔒 CVV : 076
🏦 BIN INFOS : CREDIT MUTUEL ARKEA - CLASSIC
👤 TITULAIRE : Erhan CALIS
🏠 ADRESSE : 15 rue racine , 33560 Sainte-Eulalie
```

### Variantes de Champs Détectées

| Type | Variantes |
|------|-----------|
| Numéro de carte | `CCNUM`, `Num carte`, `Number`, `card`, `Num carte` |
| Expiration | `EXP`, `Date Expiration`, `Expiry`, `Exp` |
| CVV | `CVV`, `Cryptogramme visuel`, `CVC`, `cvv2` |
| Titulaire | `TITULAIRE`, `Titulaire`, `Holder`, `Name` |
| Adresse | `ADRESSE`, `Adresse`, `Address` |
| Banque | `BIN INFOS`, `Banque`, `Bank` |
| Email | `Email`, `EMAIL`, `Courriel` |

### Emojis Utilisés comme Marqueurs

- 💳 : Numéro de carte (card)
- 📅 : Date d'expiration (exp, expiry)
- 🔒 : CVV / Cryptogramme
- 👤 : Titulaire / Nom (holder, name)
- 🏠 : Adresse
- 🏦 : Banque / Infos BIN
- 🍛 : Séparateur de section
- 🍓 : Séparateur de section
- 🦊 : Séparateur de section

### Formats Structurés (Supportés)

| Format | Exemple | Séparateur | Détection |
|--------|---------|------------|-----------|
| Emoji KV | `💳 CCNUM : 4165387667463313` | Emoji + `:` | Présence d'emojis |
| Pipe | `424242\|12\|2025\|123` | `\|` | Comptage de `\|` |
| CSV standard | `424242,12,2025,123` | `,` | Comptage de `,` |
| Semicolon | `424242;12;2025;123` | `;` | Comptage de `;` |
| Colon | `424242:12:2025:123` | `:` | Comptage de `:` |
| Double-point | `424242::12::2025::123` | `::` | Comptage de `::` |
| Espace | `424242 12 2025 123` | ` ` | Comptage d'espaces |
| Tabulation | `424242\t12\t2025\t123` | `\t` | Comptage de tabs |
| Tilde | `424242~12~2025~123` | `~` | Comptage de `~` |
| Hash | `424242#12#2025#123` | `#` | Comptage de `#` |
| Dash | `424242-12-2025-123` | `-` | Comptage de `-` |
| Slash | `424242/12/2025/123` | `/` | Comptage de `/` |
| Backslash | `424242\\12\\2025\\123` | `\\` | Comptage de `\\` |
| Mixed separators | `424242\|12,2025~123` | Auto | Détection mixte |
| JSON | `{"number":"424242...}` | - | Parsing JSON |
| XML | `<card><number>424242</number>...` | - | Parsing XML |
| YAML | `number: 424242...` | - | Parsing YAML |
| Excel | Cellules A1:E5 | - | openpyxl/xlrd |

### Formats Non-Structurés (Extraction par Regex)

Pour les formats libres ou mal structurés, le système utilisera l'extraction par regex :

```
Exemple 1 - Texte libre :
"La carte 4165387667463313 expire le 01/28 avec le CVV 558"
→ Extraction: 4165387667463313, 01/28, 558

Exemple 2 - Format variable :
"Card:4165387667463313 Exp:01/28 CVV:558"
→ Extraction: 4165387667463313, 01/28, 558

Exemple 3 - Format forum :
"[b]Card:[/b] 4165387667463313
[i]Exp:[/i] 01/28
[s]CVV:[/s] 558"
→ Extraction: 4165387667463313, 01/28, 558
```

### Regex Patterns Universels

```python
CARD_PATTERNS = {
    # Numéro de carte (13-19 chiffres)
    'number': [
        r'\b(\d{13,19})\b',  # Numéro simple
        r'[Cc]ard\s*[:=]\s*(\d{13,19})',  # Card: xxxx
        r'[Nn]um\s*[:=]\s*(\d{13,19})',  # Num: xxxx
        r'💳.*?(\d{13,19})',  # Emoji carte
    ],
    
    # Date d'expiration
    'expiry': [
        r'(\d{2})[/-](\d{2,4})',  # MM/YY ou MM-YYYY
        r'[Ee]xp\s*[:=]\s*(\d{2})[/-](\d{2,4})',
        r'📅.*?(\d{2})[/-](\d{2,4})',
        r'[Dd]ate\s*[Ee]xpir?\w*\s*[:=]\s*(\d{2})[/-](\d{2,4})',
    ],
    
    # CVV
    'cvv': [
        r'\b(\d{3,4})\b',  # 3-4 chiffres (contexte requis)
        r'[Cc][Vv][Vv]?\s*[:=]\s*(\d{3,4})',
        r'🔒.*?(\d{3,4})',
        r'[Cc]rypto\s*[:=]\s*(\d{3,4})',
    ],
    
    # Titulaire
    'holder': [
        r'[Tt]itulaire?\s*[:=]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
        r'👤.*?([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
        r'[Nn]om\s*[:=]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)',
    ],
}
```

### Formats Spéciaux à Supporter

```
Format Telegram copié/collé:
--------------------------------
🔴 LIVE CARD 🔴
───────────────
💳: 4165387667463313
📅: 01/28
🔒: 558
👤: TUAKOMBO Lesly

Format Discord embed:
--------------------------------
**Card:** ||4165387667463313||
**Exp:** ||01/28||
**CVV:** ||558||

Format SMS:
--------------------------------
Your card ending in 3313 expires on 01/28. CVV: 558

Format email:
--------------------------------
Card Number: 4165387667463313
Expiration Date: 01/2028
Security Code: 558

Format HTML:
--------------------------------
<div class="card-number">4165387667463313</div>
<div class="expiry">01/28</div>
<div class="cvv">558</div>

Format base64 (encodé):
--------------------------------
NDE2NTM4NzY2NzQ2MzMxM3wwMS8yOHw1NTg=
→ Décodé: 4165387667463313|01/28|558

Format hexadécimal:
--------------------------------
34313635333837363637343633331333|30312F3238|353538
→ Décodé: 4165387667463313|01/28|558

Format QR code (payload):
--------------------------------
card:4165387667463313,exp:01/28,cvv:558
```

### Détection Intelligente

Le détecteur utilisera plusieurs heuristiques :

1. **Détection d'emojis** : Présence de 💳, 📅, 🔒, 👤, 🏠, 🏦
2. **Pattern clé:valeur** : Ligne contenant `:` avec clé reconnue
3. **Validation Luhn** : Vérifie que les valeurs de numéros de carte sont valides
4. **Pattern de date** : Détecte les formats MM/YY, MM/YYYY, YY-MM, YY/YY
5. **Nombre de champs** : 4-5 champs = carte complète
6. **Regroupement de blocs** : Plusieurs lignes consécutives = une carte
7. **Score de confiance** : 0.0 à 1.0 basé sur les critères ci-dessus

### Mapping des Champs

```python
FIELD_MAPPING = {
    # Numéro de carte
    'CCNUM': 'number',
    'Num carte': 'number',
    'Number': 'number',
    'card': 'number',
    'num': 'number',
    
    # Expiration
    'EXP': 'expiry',
    'Date Expiration': 'expiry',
    'Expiry': 'expiry',
    'Exp': 'expiry',
    'date': 'expiry',
    
    # CVV
    'CVV': 'cvv',
    'Cryptogramme visuel': 'cvv',
    'CVC': 'cvv',
    'cvv2': 'cvv',
    
    # Titulaire
    'TITULAIRE': 'cardholder_name',
    'Titulaire': 'cardholder_name',
    'Holder': 'cardholder_name',
    'Name': 'cardholder_name',
    'Nom': 'cardholder_name',
    'Prénom': 'cardholder_name',
    
    # Métadata (stockés séparément)
    'ADRESSE': 'address',
    'Adresse': 'address',
    'BIN INFOS': 'bank_info',
    'Banque': 'bank_info',
    'Email': 'email',
}
```

## Dépendances

À ajouter dans `requirements.txt` ou `requirements-dev.txt` :

```txt
# Pour Excel
openpyxl>=3.1.0  # xlsx
xlrd>=2.0.0      # xls (optionnel)

# Pour les tests de fichiers
chardet>=5.0.0   # Détection d'encodage (optionnel)
```

## Implémentation Prioritaire

### Phase 1 - Détection de base
1. Créer `format_detector.py` avec `FormatDetector`
2. Implémenter la détection de séparateurs
3. Implémenter la validation Luhn

### Phase 2 - Import intelligent
4. Créer `import_smart()` dans `card_manager.py`
5. Créer `import_excel()`
6. Créer `import_generic()`

### Phase 3 - API et Frontend
7. Ajouter endpoint `/cards/analyze`
8. Modifier `showImportDialog()` pour accepter tous les fichiers
9. Créer la modal de prévisualisation

### Phase 4 - Qualité des données
10. Intégrer `DataQualityManager`
11. Ajouter les rapports de qualité
12. Tests et documentation

## Tests

Fichiers de test à créer dans `addons/addon-card-checker/tests/test_files/` :

```
test_files/
├── cards_pipe.txt
├── cards_comma.csv
├── cards_semicolon.csv
├── cards_space.txt
├── cards_tab.txt
├── cards.json
├── cards_nested.json
├── cards.xlsx
├── cards.xls
├── mixed_formats.txt       # Formats différents
├── with_header.csv
├── without_header.csv
└── invalid_cards.txt       # Pour tester la validation
```

## Diagramme de Séquence

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant F as Frontend
    participant A as API
    participant D as FormatDetector
    participant M as CardManager
    participant Q as DataQualityManager

    U->>F: Clique "Importer"
    F->>U: Sélectionne fichier (n'importe quel)
    F->>A: POST /cards/analyze
    A->>D: detect_format(file)
    D-->>A: Format + confiance + aperçu
    A-->>F: Résultats détection
    F->>U: Affiche modal de confirmation
    U->>F: Confirme import
    F->>A: POST /cards/import
    A->>M: import_smart(file)
    M->>Q: clean_data()
    Q-->>M: Données nettoyées
    M->>M: Sauvegarde cartes
    M-->>A: imported + skipped + errors
    A-->>F: Rapport d'import
    F->>U: Affiche résultats
```

## Questions pour l'utilisateur

1. **Voulez-vous que l'import soit complètement automatique** ou préférez-vous une confirmation avant l'import ?

2. **Faut-il supporter les fichiers Excel** (xlsx, xls) ? Cela nécessite une dépendance supplémentaire (openpyxl).

3. **Quel comportement pour les formats non reconnus** : 
   - Essayer d'importer quand même (best effort) ?
   - Demander à l'utilisateur de spécifier le format ?
   - Rejeter le fichier avec un message d'erreur ?

4. **Faut-il garder les données de qualité** (metadata, tags, etc.) lors de l'import si elles sont présentes dans le fichier ?

5. **Voulez-vous une UI de drag & drop** ou le simple input file suffit-il ?

---

## Améliorations et Optimisations Supplémentaires

Les sections suivantes décrivent des améliorations additionnelles identifiées pour rendre le système d'import plus robuste, performant et agréable à utiliser.

### A. Optimisations de Performance

#### A1. Streaming pour fichiers volumineux

Le plan actuel charge tout le fichier en mémoire avec `f.readlines()`. Pour les fichiers > 10MB, cela pose problème.

```python
class StreamingFileReader:
    """Lecture en streaming pour gros fichiers"""
    
    CHUNK_SIZE = 8192  # 8KB par chunk
    MAX_FILE_SIZE = 100 * 1024 * 1024  # 100MB max
    
    def read_lines_streaming(self, file_path: str):
        """Générateur qui yield les lignes sans tout charger en mémoire"""
        file_size = os.path.getsize(file_path)
        if file_size > self.MAX_FILE_SIZE:
            raise FileTooLargeError(f"Fichier trop volumineux: {file_size / 1024 / 1024:.1f}MB")
        
        encoding = self._detect_encoding(file_path)
        with open(file_path, 'r', encoding=encoding) as f:
            buffer = ''
            while True:
                chunk = f.read(self.CHUNK_SIZE)
                if not chunk:
                    if buffer:
                        yield buffer
                    break
                buffer += chunk
                while '\n' in buffer:
                    line, buffer = buffer.split('\n', 1)
                    yield line
    
    def _detect_encoding(self, file_path: str) -> str:
        """Détecte l'encodage avec chardet"""
        import chardet
        with open(file_path, 'rb') as f:
            raw = f.read(min(32768, os.path.getsize(file_path)))
        result = chardet.detect(raw)
        return result.get('encoding', 'utf-8') or 'utf-8'
```

#### A2. Traitement parallèle avec chunking

```python
import concurrent.futures
from typing import Iterator

class ParallelImporter:
    """Import parallèle pour gros fichiers"""
    
    MAX_WORKERS = 4
    CHUNK_SIZE = 500  # cartes par chunk
    
    def import_parallel(self, cards_data: List[Dict]) -> ImportResult:
        """Importe les cartes en parallèle par chunks"""
        chunks = list(self._chunk_list(cards_data, self.CHUNK_SIZE))
        
        results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=self.MAX_WORKERS) as executor:
            futures = {
                executor.submit(self._import_chunk, chunk, idx): idx 
                for idx, chunk in enumerate(chunks)
            }
            for future in concurrent.futures.as_completed(futures):
                results.append(future.result())
        
        # Agréger les résultats
        return self._merge_results(results)
    
    def _chunk_list(self, lst: List, size: int) -> Iterator[List]:
        for i in range(0, len(lst), size):
            yield lst[i:i + size]
```

#### A3. Cache de détection

```python
import hashlib
from functools import lru_cache

class DetectionCache:
    """Cache les résultats de détection pour éviter les re-analyses"""
    
    _cache: Dict[str, FormatDetectionResult] = {}
    
    def get_or_detect(self, file_path: str, detector: FormatDetector) -> FormatDetectionResult:
        file_hash = self._hash_file_header(file_path)
        
        if file_hash in self._cache:
            return self._cache[file_hash]
        
        result = detector.detect_format(file_path)
        self._cache[file_hash] = result
        return result
    
    def _hash_file_header(self, file_path: str, bytes_to_read: int = 4096) -> str:
        """Hash les premiers bytes du fichier pour identification rapide"""
        hasher = hashlib.md5()
        with open(file_path, 'rb') as f:
            hasher.update(f.read(bytes_to_read))
        return hasher.hexdigest()
```

### B. Améliorations de la Détection

#### B1. Détection d'encodage intégrée

Le plan mentionne `chardet` dans les dépendances mais ne l'utilise pas dans le code. Il faut l'intégrer systématiquement :

```python
def _read_with_auto_encoding(self, file_path: str) -> str:
    """Lecture avec détection automatique d'encodage"""
    import chardet
    
    # Lire les bytes bruts
    with open(file_path, 'rb') as f:
        raw_data = f.read()
    
    # Détecter l'encodage
    detection = chardet.detect(raw_data)
    encoding = detection.get('encoding', 'utf-8')
    confidence = detection.get('confidence', 0)
    
    # Si confiance faible, essayer plusieurs encodages
    if confidence < 0.7:
        for enc in ['utf-8', 'latin-1', 'cp1252', 'iso-8859-15']:
            try:
                return raw_data.decode(enc), enc
            except UnicodeDecodeError:
                continue
    
    return raw_data.decode(encoding), encoding
```

#### B2. Support des archives compressées

```python
import zipfile
import gzip
import bz2
import tarfile

class CompressedFileHandler:
    """Gère les fichiers compressés transparently"""
    
    SUPPORTED = {'.zip', '.gz', '.bz2', '.tar', '.tar.gz', '.tgz'}
    
    def extract_and_detect(self, file_path: str) -> List[str]:
        """Extrait et retourne les chemins des fichiers extraits"""
        ext = Path(file_path).suffix.lower()
        
        if ext == '.zip':
            return self._extract_zip(file_path)
        elif ext == '.gz':
            return self._extract_gzip(file_path)
        elif ext == '.bz2':
            return self._extract_bz2(file_path)
        
        return [file_path]  # Pas compressé
    
    def _extract_zip(self, file_path: str) -> List[str]:
        """Extrait un ZIP et retourne les fichiers pertinents"""
        import tempfile
        extract_dir = tempfile.mkdtemp(prefix='card_import_')
        
        with zipfile.ZipFile(file_path, 'r') as z:
            # Vérification sécurité: pas de path traversal
            for name in z.namelist():
                if '..' in name or name.startswith('/'):
                    raise SecurityError(f"Chemin suspect dans ZIP: {name}")
            z.extractall(extract_dir)
        
        # Retourner tous les fichiers extraits
        return [str(p) for p in Path(extract_dir).rglob('*') if p.is_file()]
```

#### B3. Pattern Strategy pour FormatDetector

Le `FormatDetector` actuel est monolithique. Utiliser le pattern Strategy le rend extensible :

```mermaid
classDiagram
    class FormatDetector {
        -strategies: List~FormatStrategy~
        +detect_format: FormatDetectionResult
        +register_strategy: void
    }
    
    class FormatStrategy {
        <<interface>>
        +name: str
        +priority: int
        +can_detect: bool
        +detect: FormatDetectionResult
    }
    
    class EmojiKVStrategy {
        +name = emoji_kv
        +priority = 100
    }
    
    class JSONStrategy {
        +name = json
        +priority = 90
    }
    
    class CSVStrategy {
        +name = csv
        +priority = 80
    }
    
    class RegexStrategy {
        +name = regex
        +priority = 10
    }
    
    FormatDetector --> FormatStrategy
    FormatStrategy <|-- EmojiKVStrategy
    FormatStrategy <|-- JSONStrategy
    FormatStrategy <|-- CSVStrategy
    FormatStrategy <|-- RegexStrategy
```

```python
from abc import ABC, abstractmethod

class FormatStrategy(ABC):
    """Interface pour les stratégies de détection"""
    
    @property
    @abstractmethod
    def name(self) -> str: ...
    
    @property
    @abstractmethod
    def priority(self) -> int: ...
    
    @abstractmethod
    def can_detect(self, content: str, lines: List[str]) -> bool: ...
    
    @abstractmethod
    def detect(self, content: str, lines: List[str]) -> FormatDetectionResult: ...

class FormatDetector:
    """Détecteur extensible basé sur des stratégies"""
    
    def __init__(self):
        self._strategies: List[FormatStrategy] = []
    
    def register_strategy(self, strategy: FormatStrategy):
        self._strategies.append(strategy)
        self._strategies.sort(key=lambda s: s.priority, reverse=True)
    
    def detect_format(self, file_path: str) -> FormatDetectionResult:
        content, lines = self._read_file(file_path)
        
        best_result = None
        for strategy in self._strategies:
            if strategy.can_detect(content, lines):
                result = strategy.detect(content, lines)
                if result.confidence > 0.7:
                    return result  # Confiance suffisante
                if not best_result or result.confidence > best_result.confidence:
                    best_result = result
        
        return best_result or FormatDetectionResult(format=FileFormat.UNKNOWN, ...)
```

### C. Améliorations UX

#### C1. Mode Simulation (Dry-Run)

Permet de tester un import sans modifier les données :

```python
def import_smart(self, file_path: str, dry_run: bool = False) -> ImportResult:
    """Import avec option dry-run"""
    detector = FormatDetector()
    detection = detector.detect_format(file_path)
    
    # Parser les cartes
    cards = self._parse_cards(file_path, detection)
    
    # Valider chaque carte
    results = []
    for card in cards:
        valid, errors = self.validate_card(card)
        duplicate = self._find_by_number(card.number) is not None
        results.append({
            'card': card.to_dict_masked(),
            'valid': valid,
            'errors': errors,
            'duplicate': duplicate,
            'would_import': valid and not duplicate
        })
    
    if dry_run:
        # Retourner le rapport sans rien modifier
        return ImportResult(
            imported=sum(1 for r in results if r['would_import']),
            skipped=sum(1 for r in results if not r['would_import']),
            errors=[e for r in results for e in r['errors']],
            dry_run=True,
            details=results
        )
    
    # Import réel
    return self._do_import(results)
```

```javascript
// Frontend: bouton Simuler dans la modal
showImportPreviewModal(file, analysis) {
    // ... modal existante ...
    
    // Ajouter bouton simulation
    const simulateBtn = document.createElement('button');
    simulateBtn.textContent = 'Simuler';
    simulateBtn.className = 'btn btn-outline-info';
    simulateBtn.onclick = async () => {
        const formData = new FormData();
        formData.append('file', file);
        formData.append('dry_run', 'true');
        
        const result = await fetch(`${this.apiBase}/cards/import`, {
            method: 'POST',
            body: formData
        });
        
        const data = await result.json();
        this.showSimulationResults(data);
    };
}
```

#### C2. Import Progressif avec WebSocket

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant F as Frontend
    participant WS as WebSocket
    participant W as Worker
    
    U->>F: Lance import
    F->>WS: Connecte au canal import
    F->>W: POST /cards/import
    W-->>WS: progress: 0% - Analyse du fichier
    WS-->>F: Update progress bar
    W-->>WS: progress: 25% - 250/1000 cartes
    WS-->>F: Update progress bar
    W-->>WS: progress: 50% - 500/1000 cartes
    WS-->>F: Update progress bar
    W-->>WS: progress: 75% - 750/1000 cartes
    WS-->>F: Update progress bar
    W-->>WS: progress: 100% - Terminé
    WS-->>F: Affiche résultats
    F->>U: Rapport final
```

```python
# Backend: import avec progression
async def import_with_progress(self, file_path: str, progress_callback=None):
    """Import avec callbacks de progression"""
    cards = self._parse_all_cards(file_path)
    total = len(cards)
    
    for idx, card in enumerate(cards):
        # Import individuel
        self._import_single_card(card)
        
        # Envoyer la progression
        if progress_callback and idx % 10 == 0:
            await progress_callback({
                'current': idx + 1,
                'total': total,
                'percent': round((idx + 1) / total * 100, 1),
                'last_card': card.number[-4:]  # 4 derniers chiffres
            })
```

#### C3. Drag & Drop avec zone visuelle

```javascript
// Zone de drag & drop dans le frontend
createDropZone() {
    const dropZone = document.createElement('div');
    dropZone.className = 'import-drop-zone';
    dropZone.innerHTML = `
        <div class="drop-zone-content">
            <i class="fas fa-cloud-upload-alt fa-3x"></i>
            <p>Glissez vos fichiers ici</p>
            <p class="text-muted">ou cliquez pour sélectionner</p>
            <p class="supported-formats">
                Tous formats supportés: CSV, JSON, TXT, XLSX, ZIP...
            </p>
        </div>
    `;
    
    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('drag-over');
    });
    
    dropZone.addEventListener('dragleave', () => {
        dropZone.classList.remove('drag-over');
    });
    
    dropZone.addEventListener('drop', async (e) => {
        e.preventDefault();
        dropZone.classList.remove('drag-over');
        
        const files = Array.from(e.dataTransfer.files);
        
        // Support multi-fichiers
        for (const file of files) {
            const analysis = await this.analyzeFile(file);
            this.showImportPreviewModal(file, analysis);
        }
    });
    
    return dropZone;
}
```

```css
/* Styles pour la zone de drag & drop */
.import-drop-zone {
    border: 2px dashed var(--border-color, #ccc);
    border-radius: 12px;
    padding: 40px;
    text-align: center;
    cursor: pointer;
    transition: all 0.3s ease;
    background: var(--bg-secondary, #f8f9fa);
}

.import-drop-zone:hover,
.import-drop-zone.drag-over {
    border-color: var(--primary-color, #007bff);
    background: rgba(0, 123, 255, 0.05);
    transform: scale(1.02);
}

.import-drop-zone .fa-cloud-upload-alt {
    color: var(--primary-color, #007bff);
    margin-bottom: 10px;
}
```

#### C4. Prévisualisation éditable

```javascript
showEditablePreview(file, analysis, cards) {
    // Tableau éditable avec les cartes détectées
    const table = document.createElement('table');
    table.className = 'table table-sm preview-table';
    
    // En-tête avec mapping de colonnes
    const thead = `<thead><tr>
        ${analysis.detected_fields.map(f => `
            <th>
                <select class="field-mapper" data-original="${f}">
                    <option value="number">Numéro</option>
                    <option value="expiry">Expiration</option>
                    <option value="cvv">CVV</option>
                    <option value="cardholder_name">Titulaire</option>
                    <option value="address">Adresse</option>
                    <option value="ignore">Ignorer</option>
                </select>
            </th>
        `).join('')}
    </tr></thead>`;
    
    // Corps éditable
    const tbody = cards.slice(0, 10).map((card, idx) => `
        <tr data-idx="${idx}" class="${card.valid ? 'valid' : 'invalid'}">
            <td contenteditable="true">${card.number || ''}</td>
            <td contenteditable="true">${card.expiry || ''}</td>
            <td contenteditable="true">${card.cvv || ''}</td>
            <td contenteditable="true">${card.cardholder_name || ''}</td>
        </tr>
    `).join('');
    
    table.innerHTML = thead + `<tbody>${tbody}</tbody>`;
}
```

### D. Validation et Qualité Enrichies

#### D1. Scoring de qualité par carte

```python
@dataclass
class CardQualityScore:
    """Score de qualité individuel pour chaque carte"""
    overall: float  # 0.0 à 1.0
    details: Dict[str, float]
    warnings: List[str]
    suggestions: List[str]

class CardQualityScorer:
    """Calcule un score de qualité pour chaque carte"""
    
    def score_card(self, card: Card) -> CardQualityScore:
        scores = {}
        warnings = []
        suggestions = []
        
        # 1. Numéro de carte (0-0.3)
        if card.number and self._validate_luhn(card.number):
            scores['number'] = 0.3
        elif card.number:
            scores['number'] = 0.1
            warnings.append("Numéro de carte invalide (échec Luhn)")
        else:
            scores['number'] = 0.0
            warnings.append("Numéro de carte manquant")
        
        # 2. Expiration (0-0.2)
        if card.expiry_month and card.expiry_year:
            if self._is_expired(card.expiry_month, card.expiry_year):
                scores['expiry'] = 0.1
                warnings.append("Carte expirée")
            else:
                scores['expiry'] = 0.2
        else:
            scores['expiry'] = 0.0
            suggestions.append("Ajouter la date d'expiration")
        
        # 3. CVV (0-0.2)
        if card.cvv and len(card.cvv) in [3, 4]:
            scores['cvv'] = 0.2
        elif card.cvv:
            scores['cvv'] = 0.05
            warnings.append("CVV de longueur inhabituelle")
        else:
            scores['cvv'] = 0.0
            suggestions.append("Ajouter le CVV")
        
        # 4. Titulaire (0-0.15)
        if card.cardholder_name and len(card.cardholder_name) > 2:
            scores['holder'] = 0.15
        else:
            scores['holder'] = 0.0
            suggestions.append("Ajouter le nom du titulaire")
        
        # 5. Métadonnées (0-0.15)
        meta_score = 0.0
        if card.metadata.get('address'):
            meta_score += 0.05
        if card.metadata.get('bank_info'):
            meta_score += 0.05
        if card.metadata.get('email'):
            meta_score += 0.05
        scores['metadata'] = meta_score
        
        overall = sum(scores.values())
        
        return CardQualityScore(
            overall=round(overall, 2),
            details=scores,
            warnings=warnings,
            suggestions=suggestions
        )
```

#### D2. Détection de doublons intelligente (fuzzy matching)

```python
class SmartDeduplicator:
    """Détection de doublons intelligente"""
    
    def find_duplicates(self, new_card: Card, existing_cards: Dict[str, Card]) -> List[Dict]:
        """Trouve les doublons exacts ET quasi-doublons"""
        matches = []
        
        for existing_id, existing in existing_cards.items():
            similarity = self._calculate_similarity(new_card, existing)
            
            if similarity >= 1.0:
                matches.append({
                    'card_id': existing_id,
                    'type': 'exact',
                    'similarity': 1.0
                })
            elif similarity >= 0.85:
                matches.append({
                    'card_id': existing_id,
                    'type': 'near_duplicate',
                    'similarity': similarity,
                    'differences': self._get_differences(new_card, existing)
                })
        
        return matches
    
    def _calculate_similarity(self, card1: Card, card2: Card) -> float:
        """Calcule la similarité entre deux cartes (0.0 à 1.0)"""
        score = 0.0
        weights = {'number': 0.5, 'expiry': 0.2, 'cvv': 0.15, 'holder': 0.15}
        
        # Numéro: exact ou Levenshtein
        if card1.number == card2.number:
            score += weights['number']
        elif self._levenshtein_distance(card1.number, card2.number) <= 2:
            score += weights['number'] * 0.8  # Proche mais pas identique
        
        # Expiration
        if card1.expiry_month == card2.expiry_month and card1.expiry_year == card2.expiry_year:
            score += weights['expiry']
        
        # CVV
        if card1.cvv == card2.cvv:
            score += weights['cvv']
        
        # Titulaire (insensible à la casse)
        if card1.cardholder_name and card2.cardholder_name:
            if card1.cardholder_name.lower() == card2.cardholder_name.lower():
                score += weights['holder']
        
        return score
```

#### D3. Normalisation automatique

```python
class DataNormalizer:
    """Normalise les données importées"""
    
    def normalize_card(self, card_data: Dict) -> Dict:
        """Applique toutes les normalisations"""
        normalized = card_data.copy()
        
        # Numéro: retirer espaces, tirets
        if 'number' in normalized:
            normalized['number'] = re.sub(r'[\s\-.]', '', normalized['number'])
        
        # CVV: padding à 3 chiffres si nécessaire
        if 'cvv' in normalized:
            normalized['cvv'] = normalized['cvv'].strip().zfill(3)
        
        # Titulaire: capitalisation propre
        if 'cardholder_name' in normalized:
            name = normalized['cardholder_name'].strip()
            # "DUPONT jean" -> "Dupont Jean"
            normalized['cardholder_name'] = name.title()
        
        # Expiration: normaliser le format
        if 'expiry' in normalized:
            month, year = self._normalize_expiry(normalized['expiry'])
            normalized['expiry_month'] = month
            normalized['expiry_year'] = year
            del normalized['expiry']
        
        # Adresse: normaliser les abréviations
        if 'address' in normalized:
            normalized['address'] = self._normalize_address(normalized['address'])
        
        return normalized
    
    def _normalize_address(self, address: str) -> str:
        """Normalise les abréviations courantes"""
        replacements = {
            r'\bav\.?\b': 'Avenue',
            r'\bbd\.?\b': 'Boulevard',
            r'\bpl\.?\b': 'Place',
            r'\brue\b': 'Rue',
            r'\bsq\.?\b': 'Square',
            r'\bimp\.?\b': 'Impasse',
        }
        result = address
        for pattern, replacement in replacements.items():
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
        return result
```

### E. Sécurité Renforcée

#### E1. Sanitization et limites

```python
class ImportSecurity:
    """Couche de sécurité pour les imports"""
    
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MAX_CARDS_PER_IMPORT = 10000
    RATE_LIMIT = 10  # imports par minute
    ALLOWED_EXTENSIONS = {'.csv', '.json', '.txt', '.xlsx', '.xls', '.zip', '.gz'}
    
    def validate_file(self, file_path: str) -> Tuple[bool, str]:
        """Valide un fichier avant import"""
        path = Path(file_path)
        
        # Taille
        size = path.stat().st_size
        if size > self.MAX_FILE_SIZE:
            return False, f"Fichier trop volumineux ({size / 1024 / 1024:.1f}MB > {self.MAX_FILE_SIZE / 1024 / 1024}MB)"
        
        if size == 0:
            return False, "Fichier vide"
        
        # Extension (optionnel, car on détecte le format)
        # Mais utile pour bloquer les binaires dangereux
        if path.suffix.lower() in {'.exe', '.bat', '.cmd', '.sh', '.ps1', '.dll'}:
            return False, f"Extension interdite: {path.suffix}"
        
        return True, "OK"
    
    def sanitize_card_data(self, data: Dict) -> Dict:
        """Nettoie les données pour éviter les injections"""
        sanitized = {}
        for key, value in data.items():
            if isinstance(value, str):
                # Retirer les tags HTML
                value = re.sub(r'<[^>]+>', '', value)
                # Retirer les caractères de contrôle
                value = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', value)
                # Limiter la longueur
                value = value[:500]
            sanitized[key] = value
        return sanitized
    
    def check_rate_limit(self, user_id: str) -> bool:
        """Vérifie le rate limiting"""
        # Implémentation avec Redis ou en mémoire
        pass
```

#### E2. Log d'audit détaillé

```python
class ImportAuditLogger:
    """Log d'audit pour traçabilité des imports"""
    
    def log_import(self, import_event: Dict):
        """Enregistre un événement d'import"""
        audit_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'user_id': import_event.get('user_id', 'system'),
            'file_name': import_event.get('file_name'),
            'file_size': import_event.get('file_size'),
            'format_detected': import_event.get('format'),
            'cards_imported': import_event.get('imported', 0),
            'cards_skipped': import_event.get('skipped', 0),
            'errors': import_event.get('errors', []),
            'duration_ms': import_event.get('duration_ms'),
            'ip_address': import_event.get('ip'),
            'dry_run': import_event.get('dry_run', False),
        }
        
        # Stocker dans le fichier d'audit
        audit_path = Path('data/audit/imports.jsonl')
        audit_path.parent.mkdir(parents=True, exist_ok=True)
        with open(audit_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(audit_entry) + '\n')
```

### F. Monitoring et Métriques

#### F1. Métriques d'import

```python
class ImportMetrics:
    """Collecte des métriques sur les imports"""
    
    def __init__(self):
        self._metrics = {
            'total_imports': 0,
            'total_cards': 0,
            'by_format': {},
            'avg_duration_ms': 0,
            'success_rate': 0.0,
            'last_import': None,
        }
    
    def record_import(self, format_name: str, imported: int, skipped: int, duration_ms: float):
        self._metrics['total_imports'] += 1
        self._metrics['total_cards'] += imported
        
        # Par format
        if format_name not in self._metrics['by_format']:
            self._metrics['by_format'][format_name] = {'count': 0, 'cards': 0, 'errors': 0}
        self._metrics['by_format'][format_name]['count'] += 1
        self._metrics['by_format'][format_name]['cards'] += imported
        self._metrics['by_format'][format_name]['errors'] += skipped
        
        # Taux de succès
        total = imported + skipped
        if total > 0:
            self._metrics['success_rate'] = imported / total
        
        self._metrics['last_import'] = datetime.utcnow().isoformat()
    
    def get_dashboard_data(self) -> Dict:
        """Données pour le dashboard de monitoring"""
        return self._metrics
```

### G. Historique des Imports avec Rollback

```python
class ImportHistory:
    """Historique des imports avec possibilité de rollback"""
    
    def __init__(self, data_dir: str = 'data/import_history'):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
    
    def save_snapshot(self, import_id: str, cards_before: Dict, cards_added: List[str]):
        """Sauvegarde l'état avant import pour rollback"""
        snapshot = {
            'import_id': import_id,
            'timestamp': datetime.utcnow().isoformat(),
            'cards_added_ids': cards_added,
            'card_count_before': len(cards_before),
        }
        
        snapshot_path = self.data_dir / f"{import_id}.json"
        with open(snapshot_path, 'w') as f:
            json.dump(snapshot, f, indent=2)
    
    def rollback(self, import_id: str, card_manager) -> int:
        """Annule un import précédent"""
        snapshot_path = self.data_dir / f"{import_id}.json"
        if not snapshot_path.exists():
            raise ValueError(f"Import {import_id} introuvable")
        
        with open(snapshot_path) as f:
            snapshot = json.load(f)
        
        removed = 0
        for card_id in snapshot['cards_added_ids']:
            if card_id in card_manager._cards:
                del card_manager._cards[card_id]
                removed += 1
        
        card_manager._save()
        return removed
```

### H. Templates d'Import Sauvegardables

```python
@dataclass
class ImportTemplate:
    """Template réutilisable pour les imports"""
    name: str
    format: FileFormat
    separator: Optional[str]
    has_header: bool
    field_mapping: Dict[str, str]
    validation_rules: List[str]
    auto_normalize: bool
    skip_duplicates: bool
    created_at: str

class ImportTemplateManager:
    """Gère les templates d'import"""
    
    def save_template(self, template: ImportTemplate):
        """Sauvegarde un template"""
        templates_path = Path('data/import_templates.json')
        templates = self._load_templates()
        templates[template.name] = asdict(template)
        with open(templates_path, 'w') as f:
            json.dump(templates, f, indent=2)
    
    def apply_template(self, template_name: str, file_path: str) -> ImportResult:
        """Applique un template à un fichier"""
        template = self._load_template(template_name)
        # Utiliser les paramètres du template pour l'import
        pass
```

## Phases d'Implémentation Révisées

### Phase 1 - Fondations (existant)
1. Créer [`format_detector.py`](addons/addon-card-checker/format_detector.py) avec `FormatDetector`
2. Implémenter la détection de séparateurs et validation Luhn
3. Créer `import_smart()` dans [`card_manager.py`](addons/addon-card-checker/card_manager.py)

### Phase 2 - Optimisations Performance
4. Intégrer `StreamingFileReader` pour fichiers volumineux
5. Intégrer `chardet` pour détection d'encodage automatique
6. Ajouter le cache de détection `DetectionCache`

### Phase 3 - API et Frontend améliorés
7. Ajouter endpoint `/cards/analyze`
8. Créer la zone de drag & drop
9. Créer la modal de prévisualisation éditable
10. Ajouter le mode simulation (dry-run)

### Phase 4 - Qualité et Sécurité
11. Intégrer `CardQualityScorer` pour scoring par carte
12. Intégrer `SmartDeduplicator` pour doublons intelligents
13. Intégrer `DataNormalizer` pour normalisation automatique
14. Intégrer `ImportSecurity` pour sanitization et limites

### Phase 5 - Extensibilité
15. Refactorer en Pattern Strategy
16. Ajouter support archives compressées
17. Ajouter templates d'import
18. Ajouter historique avec rollback

### Phase 6 - Monitoring
19. Intégrer import progressif WebSocket
20. Ajouter métriques et audit logging
21. Tests de performance et documentation

---

## Améliorations Additionnelles (Vague 2)

Les sections suivantes couvrent les améliorations restantes non encore détaillées dans le plan.

### I. Suggestions de Correction Automatique

Quand une carte échoue à la validation, le système propose des corrections :

```python
class CardCorrector:
    """Suggère des corrections automatiques pour les cartes invalides"""
    
    COMMON_TYPOS = {
        # Chiffres souvent confondus
        'O': '0', 'o': '0',
        'I': '1', 'l': '1',
        'S': '5', 's': '5',
        'B': '8', 'b': '8',
    }
    
    def suggest_corrections(self, card_data: Dict) -> List[Dict]:
        """Retourne une liste de corrections possibles"""
        suggestions = []
        
        # 1. Correction du numéro de carte
        number = card_data.get('number', '')
        if number and not self._validate_luhn(number):
            # Essayer de corriger les typos courants
            corrected = self._fix_typos(number)
            if corrected != number and self._validate_luhn(corrected):
                suggestions.append({
                    'field': 'number',
                    'original': number,
                    'corrected': corrected,
                    'reason': 'Correction de caractères confondus'
                })
            
            # Essayer de corriger un chiffre unique
            single_fix = self._try_single_digit_fix(number)
            if single_fix:
                suggestions.append({
                    'field': 'number',
                    'original': number,
                    'corrected': single_fix,
                    'reason': 'Correction d un chiffre (Luhn)'
                })
        
        # 2. Correction de la date d'expiration
        expiry = card_data.get('expiry', '')
        if expiry:
            corrected_date = self._fix_expiry(expiry)
            if corrected_date and corrected_date != expiry:
                suggestions.append({
                    'field': 'expiry',
                    'original': expiry,
                    'corrected': corrected_date,
                    'reason': 'Format de date corrigé'
                })
        
        # 3. Correction du CVV
        cvv = card_data.get('cvv', '')
        if cvv and len(cvv) not in [3, 4]:
            if len(cvv) == 2:
                suggestions.append({
                    'field': 'cvv',
                    'original': cvv,
                    'corrected': '0' + cvv,
                    'reason': 'CVV padé à 3 chiffres'
                })
        
        return suggestions
    
    def _fix_typos(self, text: str) -> str:
        """Corrige les typos courants dans un numéro"""
        result = text
        for wrong, right in self.COMMON_TYPOS.items():
            result = result.replace(wrong, right)
        return result
    
    def _try_single_digit_fix(self, number: str) -> Optional[str]:
        """Essaie de corriger un seul chiffre pour passer Luhn"""
        digits = list(number)
        for i in range(len(digits)):
            original = digits[i]
            for replacement in '0123456789':
                if replacement != original:
                    digits[i] = replacement
                    candidate = ''.join(digits)
                    if self._validate_luhn(candidate):
                        return candidate
            digits[i] = original
        return None
    
    def _fix_expiry(self, expiry: str) -> Optional[str]:
        """Corrige les formats de date courants"""
        import re
        
        # "0128" -> "01/28"
        if re.match(r'^\d{4}$', expiry):
            return f"{expiry[:2]}/{expiry[2:]}"
        
        # "1/28" -> "01/28"
        match = re.match(r'^(\d)/(\d{2,4})$', expiry)
        if match:
            return f"0{match.group(1)}/{match.group(2)}"
        
        # "2028-01" -> "01/28"
        match = re.match(r'^(\d{4})-(\d{2})$', expiry)
        if match:
            year = match.group(1)[-2:]
            return f"{match.group(2)}/{year}"
        
        return None
```

### J. Export du Rapport d'Import en PDF/CSV

```python
class ImportReportExporter:
    """Exporte les rapports d'import dans différents formats"""
    
    def export_csv(self, import_result: ImportResult, output_path: str):
        """Export du rapport en CSV"""
        import csv
        
        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            
            # En-tête du rapport
            writer.writerow(['Rapport d Import'])
            writer.writerow(['Date', datetime.now().isoformat()])
            writer.writerow(['Format détecté', import_result.format_detected])
            writer.writerow(['Cartes importées', import_result.imported])
            writer.writerow(['Cartes ignorées', import_result.skipped])
            writer.writerow([])
            
            # Détails par carte
            writer.writerow(['#', 'Numéro (masqué)', 'Statut', 'Score Qualité', 'Erreurs'])
            for idx, detail in enumerate(import_result.details):
                writer.writerow([
                    idx + 1,
                    detail['card']['number_masked'],
                    'Importé' if detail['would_import'] else 'Ignoré',
                    detail.get('quality_score', 'N/A'),
                    '; '.join(detail.get('errors', []))
                ])
    
    def export_pdf(self, import_result: ImportResult, output_path: str):
        """Export du rapport en PDF (utilise reportlab ou weasyprint)"""
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib import colors
            
            doc = SimpleDocTemplate(output_path, pagesize=A4)
            elements = []
            styles = getSampleStyleSheet()
            
            # Titre
            elements.append(Paragraph('Rapport d Import Card Checker', styles['Title']))
            elements.append(Paragraph(f'Date: {datetime.now().strftime("%d/%m/%Y %H:%M")}', styles['Normal']))
            
            # Résumé
            summary_data = [
                ['Métrique', 'Valeur'],
                ['Format détecté', import_result.format_detected],
                ['Cartes importées', str(import_result.imported)],
                ['Cartes ignorées', str(import_result.skipped)],
                ['Taux de succès', f'{import_result.success_rate:.1%}'],
            ]
            
            summary_table = Table(summary_data)
            summary_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#007bff')),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('PADDING', (0, 0), (-1, -1), 8),
            ]))
            elements.append(summary_table)
            
            doc.build(elements)
        except ImportError:
            raise ImportError("reportlab requis pour l'export PDF. pip install reportlab")
```

```javascript
// Frontend: boutons d'export dans la modal de résultats
showImportResults(result) {
    // ... résultats existants ...
    
    // Boutons d'export
    const exportBar = document.createElement('div');
    exportBar.className = 'export-bar mt-3';
    exportBar.innerHTML = `
        <button class="btn btn-sm btn-outline-secondary" onclick="cardChecker.exportReport('csv')">
            <i class="fas fa-file-csv"></i> Export CSV
        </button>
        <button class="btn btn-sm btn-outline-danger" onclick="cardChecker.exportReport('pdf')">
            <i class="fas fa-file-pdf"></i> Export PDF
        </button>
    `;
}

async exportReport(format) {
    const response = await fetch(`${this.apiBase}/cards/import/report?format=${format}&import_id=${this.lastImportId}`);
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `import-report-${new Date().toISOString().slice(0,10)}.${format}`;
    a.click();
}
```

### K. Validation Personnalisable par Règles

```python
from dataclasses import dataclass
from typing import Callable

@dataclass
class ValidationRule:
    """Règle de validation personnalisable"""
    name: str
    description: str
    field: str  # 'number', 'expiry', 'cvv', 'holder', '*'
    check: Callable  # Fonction de vérification
    severity: str  # 'error', 'warning', 'info'
    enabled: bool = True

class CustomValidator:
    """Validateur avec règles personnalisables"""
    
    def __init__(self):
        self._rules: List[ValidationRule] = self._default_rules()
    
    def _default_rules(self) -> List[ValidationRule]:
        return [
            ValidationRule(
                name='luhn_check',
                description='Vérifie la validité Luhn du numéro',
                field='number',
                check=lambda v: self._validate_luhn(v),
                severity='error'
            ),
            ValidationRule(
                name='not_expired',
                description='Vérifie que la carte n est pas expirée',
                field='expiry',
                check=lambda v: not self._is_expired(v),
                severity='warning'
            ),
            ValidationRule(
                name='cvv_length',
                description='CVV doit faire 3 ou 4 chiffres',
                field='cvv',
                check=lambda v: len(v) in [3, 4] and v.isdigit(),
                severity='error'
            ),
            ValidationRule(
                name='no_test_cards',
                description='Rejette les numéros de test connus',
                field='number',
                check=lambda v: v not in self.TEST_CARD_NUMBERS,
                severity='error'
            ),
            ValidationRule(
                name='holder_min_length',
                description='Nom du titulaire >= 2 caractères',
                field='holder',
                check=lambda v: len(v.strip()) >= 2 if v else True,
                severity='warning'
            ),
        ]
    
    TEST_CARD_NUMBERS = {
        '4242424242424242',  # Stripe test
        '4000056655665556',  # Stripe test visa debit
        '5555555555554444',  # Stripe test mastercard
        '378282246310005',   # Stripe test amex
        '6011111111111117',  # Stripe test discover
    }
    
    def add_rule(self, rule: ValidationRule):
        self._rules.append(rule)
    
    def remove_rule(self, name: str):
        self._rules = [r for r in self._rules if r.name != name]
    
    def toggle_rule(self, name: str, enabled: bool):
        for rule in self._rules:
            if rule.name == name:
                rule.enabled = enabled
    
    def validate(self, card_data: Dict) -> Tuple[bool, List[Dict]]:
        """Valide une carte avec toutes les règles actives"""
        issues = []
        has_errors = False
        
        for rule in self._rules:
            if not rule.enabled:
                continue
            
            value = card_data.get(rule.field, '') if rule.field != '*' else card_data
            
            try:
                passed = rule.check(value)
            except Exception:
                passed = False
            
            if not passed:
                issues.append({
                    'rule': rule.name,
                    'field': rule.field,
                    'severity': rule.severity,
                    'description': rule.description,
                })
                if rule.severity == 'error':
                    has_errors = True
        
        return not has_errors, issues
    
    def get_rules_config(self) -> List[Dict]:
        """Retourne la configuration des règles pour le frontend"""
        return [
            {
                'name': r.name,
                'description': r.description,
                'field': r.field,
                'severity': r.severity,
                'enabled': r.enabled,
            }
            for r in self._rules
        ]
```

### L. Mode Debug avec Logs Détaillés

```python
import logging
import time
from contextlib import contextmanager

class ImportDebugger:
    """Mode debug pour diagnostiquer les problèmes d'import"""
    
    def __init__(self, enabled: bool = False):
        self.enabled = enabled
        self.logs = []
        self.timings = {}
        self._logger = logging.getLogger('card_import.debug')
    
    @contextmanager
    def timer(self, operation: str):
        """Chronomètre une opération"""
        start = time.perf_counter()
        yield
        elapsed = (time.perf_counter() - start) * 1000
        self.timings[operation] = elapsed
        if self.enabled:
            self._log(f"[TIMER] {operation}: {elapsed:.2f}ms")
    
    def _log(self, message: str, level: str = 'DEBUG'):
        entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': level,
            'message': message,
        }
        self.logs.append(entry)
        self._logger.debug(message)
    
    def log_detection(self, file_path: str, result):
        """Log le résultat de détection"""
        if not self.enabled:
            return
        self._log(f"[DETECT] Fichier: {file_path}")
        self._log(f"[DETECT] Format: {result.format.value} (confiance: {result.confidence:.2f})")
        self._log(f"[DETECT] Séparateur: {result.separator}")
        self._log(f"[DETECT] Header: {result.has_header}")
        self._log(f"[DETECT] Champs: {result.detected_fields}")
        self._log(f"[DETECT] Lignes: {result.row_count}")
    
    def log_card_parsing(self, idx: int, raw_data: str, parsed: Dict, valid: bool):
        """Log le parsing d'une carte"""
        if not self.enabled:
            return
        self._log(f"[PARSE] Carte #{idx}: {'OK' if valid else 'ECHEC'}")
        self._log(f"[PARSE]   Raw: {raw_data[:100]}...")
        self._log(f"[PARSE]   Parsed: {parsed}")
    
    def log_validation(self, idx: int, issues: List[Dict]):
        """Log les problèmes de validation"""
        if not self.enabled:
            return
        for issue in issues:
            self._log(f"[VALID] Carte #{idx}: [{issue['severity']}] {issue['description']}", 
                      level='WARNING' if issue['severity'] == 'warning' else 'ERROR')
    
    def get_report(self) -> Dict:
        """Génère le rapport de debug"""
        return {
            'enabled': self.enabled,
            'log_count': len(self.logs),
            'logs': self.logs,
            'timings': self.timings,
            'slowest_operation': max(self.timings.items(), key=lambda x: x[1]) if self.timings else None,
        }
```

### M. Import Multiple (Batch Multi-Fichiers)

```python
class BatchImporter:
    """Import de plusieurs fichiers à la fois"""
    
    def import_batch(self, file_paths: List[str], options: Dict = None) -> BatchImportResult:
        """Importe plusieurs fichiers en séquence"""
        results = []
        total_imported = 0
        total_skipped = 0
        
        for idx, file_path in enumerate(file_paths):
            try:
                # Détection + import pour chaque fichier
                result = self.card_manager.import_smart(
                    file_path, 
                    dry_run=options.get('dry_run', False)
                )
                results.append({
                    'file': Path(file_path).name,
                    'status': 'success',
                    'imported': result.imported,
                    'skipped': result.skipped,
                    'format': result.format_detected,
                })
                total_imported += result.imported
                total_skipped += result.skipped
                
            except Exception as e:
                results.append({
                    'file': Path(file_path).name,
                    'status': 'error',
                    'error': str(e),
                })
        
        return BatchImportResult(
            files_processed=len(file_paths),
            total_imported=total_imported,
            total_skipped=total_skipped,
            results=results,
        )
```

```javascript
// Frontend: support multi-fichiers
async showImportDialog() {
    const input = document.createElement('input');
    input.type = 'file';
    input.multiple = true;  // Permettre la sélection multiple
    
    input.onchange = async (e) => {
        const files = Array.from(e.target.files);
        
        if (files.length === 1) {
            // Import simple
            const analysis = await this.analyzeFile(files[0]);
            this.showImportPreviewModal(files[0], analysis);
        } else if (files.length > 1) {
            // Import batch
            this.showBatchImportModal(files);
        }
    };
    input.click();
}

async showBatchImportModal(files) {
    // Analyser tous les fichiers en parallèle
    const analyses = await Promise.all(
        files.map(f => this.analyzeFile(f))
    );
    
    // Afficher le résumé batch
    const modal = this.createModal('Import Batch', `
        <div class="batch-summary">
            <h5>${files.length} fichiers sélectionnés</h5>
            <table class="table table-sm">
                <thead>
                    <tr><th>Fichier</th><th>Format</th><th>Cartes</th><th>Confiance</th></tr>
                </thead>
                <tbody>
                    ${files.map((f, i) => `
                        <tr>
                            <td>${f.name}</td>
                            <td><span class="badge">${analyses[i].format}</span></td>
                            <td>${analyses[i].row_count}</td>
                            <td>${Math.round(analyses[i].confidence * 100)}%</td>
                        </tr>
                    `).join('')}
                </tbody>
            </table>
            <div class="batch-options">
                <label><input type="checkbox" id="batchDryRun"> Simulation (dry-run)</label>
                <label><input type="checkbox" id="batchSkipDupes" checked> Ignorer les doublons</label>
            </div>
        </div>
    `);
}
```

### N. Système de Plugins pour Formats Personnalisés

```python
import importlib
from pathlib import Path

class FormatPluginLoader:
    """Charge des plugins de format personnalisés"""
    
    PLUGIN_DIR = 'data/import_plugins'
    
    def __init__(self):
        self.plugins = {}
        self._load_plugins()
    
    def _load_plugins(self):
        """Charge tous les plugins du répertoire"""
        plugin_dir = Path(self.PLUGIN_DIR)
        if not plugin_dir.exists():
            return
        
        for plugin_file in plugin_dir.glob('*.py'):
            try:
                spec = importlib.util.spec_from_file_location(
                    plugin_file.stem, str(plugin_file)
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                
                # Le plugin doit exposer une classe qui hérite de FormatStrategy
                if hasattr(module, 'CustomFormatStrategy'):
                    strategy = module.CustomFormatStrategy()
                    self.plugins[strategy.name] = strategy
            except Exception as e:
                logging.warning(f"Erreur chargement plugin {plugin_file}: {e}")
    
    def get_strategies(self) -> List[FormatStrategy]:
        """Retourne toutes les stratégies de plugins"""
        return list(self.plugins.values())
```

**Exemple de plugin personnalisé :**

```python
# data/import_plugins/my_custom_format.py

from format_detector import FormatStrategy, FormatDetectionResult, FileFormat

class CustomFormatStrategy(FormatStrategy):
    """Plugin pour mon format personnalisé"""
    
    @property
    def name(self) -> str:
        return "my_custom"
    
    @property
    def priority(self) -> int:
        return 95  # Haute priorité
    
    def can_detect(self, content: str, lines: list) -> bool:
        return lines[0].startswith('MY_CUSTOM_HEADER')
    
    def detect(self, content: str, lines: list) -> FormatDetectionResult:
        # Logique de détection personnalisée
        pass
```

### O. Webhooks sur Événements d'Import

```python
import aiohttp
import asyncio

class ImportWebhookManager:
    """Envoie des notifications webhook sur événements d'import"""
    
    def __init__(self):
        self._webhooks = self._load_webhooks()
    
    def _load_webhooks(self) -> List[Dict]:
        """Charge les webhooks configurés"""
        config_path = Path('data/webhooks.json')
        if config_path.exists():
            with open(config_path) as f:
                return json.load(f)
        return []
    
    async def notify(self, event: str, data: Dict):
        """Envoie une notification à tous les webhooks pour cet événement"""
        relevant = [w for w in self._webhooks if event in w.get('events', [])]
        
        async with aiohttp.ClientSession() as session:
            tasks = []
            for webhook in relevant:
                payload = {
                    'event': event,
                    'timestamp': datetime.utcnow().isoformat(),
                    'data': data,
                }
                tasks.append(
                    self._send_webhook(session, webhook['url'], payload, webhook.get('secret'))
                )
            await asyncio.gather(*tasks, return_exceptions=True)
    
    async def _send_webhook(self, session, url: str, payload: Dict, secret: str = None):
        """Envoie un webhook individuel"""
        import hmac
        import hashlib
        
        headers = {'Content-Type': 'application/json'}
        body = json.dumps(payload)
        
        # Signature HMAC si secret configuré
        if secret:
            signature = hmac.new(
                secret.encode(), body.encode(), hashlib.sha256
            ).hexdigest()
            headers['X-Webhook-Signature'] = f'sha256={signature}'
        
        try:
            async with session.post(url, data=body, headers=headers, timeout=10) as resp:
                return resp.status
        except Exception as e:
            logging.error(f"Webhook failed for {url}: {e}")

# Événements disponibles:
# - import.started
# - import.completed
# - import.failed
# - import.card_added
# - import.card_skipped
```

### P. Queue d'Import Asynchrone

```python
import asyncio
import uuid
from enum import Enum

class ImportJobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

@dataclass
class ImportJob:
    id: str
    file_path: str
    status: ImportJobStatus
    created_at: str
    started_at: Optional[str] = None
    completed_at: Optional[str] = None
    progress: float = 0.0
    result: Optional[Dict] = None
    error: Optional[str] = None

class ImportQueue:
    """Queue asynchrone pour les imports"""
    
    def __init__(self):
        self._jobs: Dict[str, ImportJob] = {}
        self._queue: asyncio.Queue = asyncio.Queue()
        self._running = False
    
    async def submit(self, file_path: str) -> str:
        """Soumet un import à la queue"""
        job_id = str(uuid.uuid4())[:8]
        job = ImportJob(
            id=job_id,
            file_path=file_path,
            status=ImportJobStatus.PENDING,
            created_at=datetime.utcnow().isoformat(),
        )
        self._jobs[job_id] = job
        await self._queue.put(job_id)
        return job_id
    
    def get_job_status(self, job_id: str) -> Optional[Dict]:
        """Retourne le statut d'un job"""
        job = self._jobs.get(job_id)
        if not job:
            return None
        return {
            'id': job.id,
            'status': job.status.value,
            'progress': job.progress,
            'result': job.result,
            'error': job.error,
        }
    
    async def start_worker(self):
        """Démarre le worker de traitement"""
        self._running = True
        while self._running:
            try:
                job_id = await asyncio.wait_for(self._queue.get(), timeout=1.0)
                await self._process_job(job_id)
            except asyncio.TimeoutError:
                continue
    
    async def _process_job(self, job_id: str):
        """Traite un job d'import"""
        job = self._jobs[job_id]
        job.status = ImportJobStatus.RUNNING
        job.started_at = datetime.utcnow().isoformat()
        
        try:
            result = await self._do_import(job.file_path, 
                                            progress_callback=lambda p: setattr(job, 'progress', p))
            job.status = ImportJobStatus.COMPLETED
            job.result = result
        except Exception as e:
            job.status = ImportJobStatus.FAILED
            job.error = str(e)
        finally:
            job.completed_at = datetime.utcnow().isoformat()
```

### Q. Validation en Pipeline (Étapes Configurables)

```mermaid
graph LR
    A[Données brutes] --> B[Étape 1: Nettoyage]
    B --> C[Étape 2: Normalisation]
    C --> D[Étape 3: Validation Luhn]
    D --> E[Étape 4: Déduplication]
    E --> F[Étape 5: Enrichissement BIN]
    F --> G[Étape 6: Scoring qualité]
    G --> H[Données validées]
```

```python
from abc import ABC, abstractmethod

class PipelineStep(ABC):
    """Étape individuelle du pipeline de validation"""
    
    @property
    @abstractmethod
    def name(self) -> str: ...
    
    @abstractmethod
    def process(self, cards: List[Dict]) -> List[Dict]: ...

class CleaningStep(PipelineStep):
    name = "cleaning"
    def process(self, cards):
        return [self._clean(c) for c in cards]

class NormalizationStep(PipelineStep):
    name = "normalization"
    def process(self, cards):
        normalizer = DataNormalizer()
        return [normalizer.normalize_card(c) for c in cards]

class LuhnValidationStep(PipelineStep):
    name = "luhn_validation"
    def process(self, cards):
        for card in cards:
            card['_luhn_valid'] = self._validate_luhn(card.get('number', ''))
        return cards

class DeduplicationStep(PipelineStep):
    name = "deduplication"
    def process(self, cards):
        seen = set()
        unique = []
        for card in cards:
            num = card.get('number', '')
            if num not in seen:
                seen.add(num)
                unique.append(card)
            else:
                card['_duplicate'] = True
                unique.append(card)
        return unique

class QualityScoringStep(PipelineStep):
    name = "quality_scoring"
    def process(self, cards):
        scorer = CardQualityScorer()
        for card in cards:
            card['_quality'] = scorer.score_card_data(card)
        return cards

class ValidationPipeline:
    """Pipeline configurable de validation"""
    
    def __init__(self):
        self._steps: List[PipelineStep] = []
    
    def add_step(self, step: PipelineStep) -> 'ValidationPipeline':
        self._steps.append(step)
        return self  # Chaînable
    
    def remove_step(self, name: str) -> 'ValidationPipeline':
        self._steps = [s for s in self._steps if s.name != name]
        return self
    
    def process(self, cards: List[Dict]) -> List[Dict]:
        """Exécute le pipeline complet"""
        result = cards
        for step in self._steps:
            result = step.process(result)
        return result
    
    @classmethod
    def default(cls) -> 'ValidationPipeline':
        """Pipeline par défaut"""
        return (cls()
            .add_step(CleaningStep())
            .add_step(NormalizationStep())
            .add_step(LuhnValidationStep())
            .add_step(DeduplicationStep())
            .add_step(QualityScoringStep())
        )
```

### R. Alertes sur Anomalies

```python
class ImportAlertManager:
    """Détecte et alerte sur les anomalies d'import"""
    
    THRESHOLDS = {
        'high_error_rate': 0.5,      # > 50% d'erreurs
        'large_import': 5000,         # > 5000 cartes
        'expired_cards_rate': 0.8,    # > 80% expirées
        'duplicate_rate': 0.3,        # > 30% doublons
    }
    
    def check_anomalies(self, import_result: ImportResult) -> List[Dict]:
        """Vérifie les anomalies dans un résultat d'import"""
        alerts = []
        total = import_result.imported + import_result.skipped
        
        if total == 0:
            return [{'type': 'error', 'message': 'Aucune carte détectée dans le fichier'}]
        
        # Taux d'erreur élevé
        error_rate = import_result.skipped / total
        if error_rate > self.THRESHOLDS['high_error_rate']:
            alerts.append({
                'type': 'warning',
                'message': f'Taux d erreur élevé: {error_rate:.0%} des cartes rejetées',
                'details': import_result.errors[:5],
            })
        
        # Import volumineux
        if total > self.THRESHOLDS['large_import']:
            alerts.append({
                'type': 'info',
                'message': f'Import volumineux: {total} cartes traitées',
            })
        
        # Beaucoup de doublons
        if hasattr(import_result, 'duplicates_found'):
            dup_rate = import_result.duplicates_found / total
            if dup_rate > self.THRESHOLDS['duplicate_rate']:
                alerts.append({
                    'type': 'warning',
                    'message': f'{dup_rate:.0%} de doublons détectés',
                })
        
        return alerts
```

## Dépendances Supplémentaires

À ajouter dans `requirements.txt` ou `requirements-dev.txt` :

```txt
# Existant
openpyxl>=3.1.0       # xlsx
chardet>=5.0.0        # Détection d'encodage

# Nouveaux
reportlab>=4.0.0      # Export PDF (optionnel)
aiohttp>=3.9.0        # Webhooks async (optionnel)
```

## Phases d'Implémentation Complètes (Révisé v2)

### Phase 1 - Fondations
1. Créer `format_detector.py` avec `FormatDetector` et stratégies
2. Implémenter la détection de séparateurs et validation Luhn
3. Créer `import_smart()` dans `card_manager.py`
4. Intégrer `DataNormalizer` pour normalisation automatique

### Phase 2 - Optimisations Performance
5. Intégrer `StreamingFileReader` pour fichiers volumineux
6. Intégrer `chardet` pour détection d'encodage automatique
7. Ajouter le cache de détection `DetectionCache`
8. Ajouter `ParallelImporter` pour gros volumes

### Phase 3 - API et Frontend améliorés
9. Ajouter endpoint `/cards/analyze`
10. Créer la zone de drag & drop
11. Créer la modal de prévisualisation éditable
12. Ajouter le mode simulation (dry-run)
13. Support import multi-fichiers (batch)

### Phase 4 - Qualité et Validation
14. Intégrer `CardQualityScorer` pour scoring par carte
15. Intégrer `SmartDeduplicator` pour doublons intelligents
16. Intégrer `CustomValidator` avec règles personnalisables
17. Intégrer `CardCorrector` pour suggestions de correction

### Phase 5 - Sécurité
18. Intégrer `ImportSecurity` pour sanitization et limites
19. Ajouter rate limiting sur les endpoints
20. Intégrer `ImportAuditLogger` pour traçabilité
21. Support archives compressées avec vérification sécurité

### Phase 6 - Extensibilité
22. Refactorer en Pattern Strategy
23. Système de plugins `FormatPluginLoader`
24. Templates d'import `ImportTemplateManager`
25. Historique avec rollback `ImportHistory`

### Phase 7 - UX Avancée
26. Import progressif WebSocket
27. Export rapports PDF/CSV
28. Mode debug détaillé `ImportDebugger`
29. Alertes sur anomalies `ImportAlertManager`

### Phase 8 - Infrastructure
30. Queue d'import asynchrone `ImportQueue`
31. Pipeline de validation configurable `ValidationPipeline`
32. Webhooks `ImportWebhookManager`
33. Métriques et analytics `ImportMetrics`

### Phase 9 - Tests et Documentation
34. Jeu de tests exhaustif (50+ fichiers exemples)
35. Tests de performance (1MB, 10MB, 100MB)
36. Documentation interactive
37. Tests d'intégration end-to-end
