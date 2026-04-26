# Import Complet - Toutes les Informations Disponibles

Cette section détaille comment importer **toutes les informations** présentes dans un fichier, pas seulement les champs de base.

## Structure de la Classe Card

```python
@dataclass
class Card:
    # Champs obligatoires
    id: str
    number: str
    expiry_month: str
    expiry_year: str
    cvv: str
    cardholder_name: str
    
    # Champs détectés automatiquement
    type: str = "unknown"        # Visa, Mastercard, etc. (détecté depuis le numéro)
    bin: str = ""                # 6 premiers chiffres
    bank: str = ""               # Nom de la banque
    country: str = ""            # Code pays (détecté depuis le BIN)
    
    # Statut
    status: str = "pending"
    created_at: str = ""
    last_tested: Optional[str] = None
    test_count: int = 0
    success_count: int = 0
    profile_id: Optional[str] = None
    
    # Metadata pour TOUTES les autres infos
    metadata: Dict[str, Any] = field(default_factory=dict)
```

## Mapping Complet des Champs

```python
# Mapping de TOUS les champs possibles vers la structure Card
# Préfixe 'metadata.' indique que le champ va dans metadata dict

COMPLETE_FIELD_MAPPING = {
    # === CHAMPS OBLIGATOIRES (champs directs) ===
    
    # Numéro de carte
    'CCNUM': 'number',
    'Num carte': 'number',
    'Number': 'number',
    'card': 'number',
    'num': 'number',
    'numero': 'number',
    'card_number': 'number',
    'cardnumber': 'number',
    'pan': 'number',
    'carte': 'number',
    'numero_carte': 'number',
    
    # Expiration
    'EXP': 'expiry',
    'Date Expiration': 'expiry',
    'Expiry': 'expiry',
    'Exp': 'expiry',
    'date': 'expiry',
    'expiration': 'expiry',
    'exp_date': 'expiry',
    'expires': 'expiry',
    'valid_thru': 'expiry',
    'valable': 'expiry',
    'date_exp': 'expiry',
    'date_validite': 'expiry',
    
    # CVV
    'CVV': 'cvv',
    'Cryptogramme visuel': 'cvv',
    'CVC': 'cvv',
    'cvv2': 'cvv',
    'crypto': 'cvv',
    'security_code': 'cvv',
    'sec_code': 'cvv',
    'code': 'cvv',
    'cryptogramme': 'cvv',
    
    # Titulaire
    'TITULAIRE': 'cardholder_name',
    'Titulaire': 'cardholder_name',
    'Holder': 'cardholder_name',
    'Name': 'cardholder_name',
    'Nom': 'cardholder_name',
    'Prénom': 'cardholder_name',
    'Prenom': 'cardholder_name',
    'owner': 'cardholder_name',
    'cardholder': 'cardholder_name',
    'name_on_card': 'cardholder_name',
    'nom_titulaire': 'cardholder_name',
    'fullname': 'cardholder_name',
    'full_name': 'cardholder_name',
    'card_holder': 'cardholder_name',
    
    # === CHAMPS SUPPLÉMENTAIRES DÉTECTÉS ===
    
    # Type de carte
    'Type': 'card_type',
    'Card Type': 'card_type',
    'Carte': 'card_type',
    'brand': 'card_type',
    'network': 'card_type',
    'marque': 'card_type',
    'niveau': 'card_level',
    'level': 'card_level',
    'Card Level': 'card_level',
    'card_type': 'card_type',
    
    # Banque
    'Banque': 'bank',
    'Bank': 'bank',
    'BIN INFOS': 'bank',
    'Bank Info': 'bank',
    'issuing_bank': 'bank',
    'banque_emettrice': 'bank',
    'emetteur': 'bank',
    'issuer': 'bank',
    'bank_name': 'bank',
    
    # BIN/IIN
    'BIN': 'bin',
    'IIN': 'bin',
    'bank_identification_number': 'bin',
    
    # Pays
    'Pays': 'country',
    'Country': 'country',
    'country_code': 'country',
    'pays_emission': 'country',
    'issuing_country': 'country',
    
    # === MÉTADATA (stockées dans metadata dict) ===
    
    # Adresse
    'ADRESSE': 'metadata.address',
    'Adresse': 'metadata.address',
    'Address': 'metadata.address',
    'addr': 'metadata.address',
    'location': 'metadata.address',
    'adresse_complete': 'metadata.address',
    'full_address': 'metadata.address',
    'street_address': 'metadata.address',
    
    # Email
    'Email': 'metadata.email',
    'EMAIL': 'metadata.email',
    'email_address': 'metadata.email',
    'courriel': 'metadata.email',
    'mail': 'metadata.email',
    'e-mail': 'metadata.email',
    
    # Téléphone
    'Telephone': 'metadata.phone',
    'Tel': 'metadata.phone',
    'Phone': 'metadata.phone',
    'mobile': 'metadata.phone',
    'portable': 'metadata.phone',
    'telephone': 'metadata.phone',
    'phone_number': 'metadata.phone',
    'tel_number': 'metadata.phone',
    
    # Date de naissance
    'Date de naissance': 'metadata.dob',
    'DOB': 'metadata.dob',
    'Birthday': 'metadata.dob',
    'birth_date': 'metadata.dob',
    'naissance': 'metadata.dob',
    'born': 'metadata.dob',
    'dob': 'metadata.dob',
    
    # SSN/Numéro sécu
    'SSN': 'metadata.ssn',
    'Social Security': 'metadata.ssn',
    'num_securite': 'metadata.ssn',
    'secu': 'metadata.ssn',
    'social_security': 'metadata.ssn',
    
    # IP
    'IP': 'metadata.ip',
    'ip_address': 'metadata.ip',
    'Ip Address': 'metadata.ip',
    
    # User agent
    'User Agent': 'metadata.user_agent',
    'UA': 'metadata.user_agent',
    'user_agent': 'metadata.user_agent',
    'browser': 'metadata.user_agent',
    
    # Notes/commentaires
    'Note': 'metadata.notes',
    'Notes': 'metadata.notes',
    'Comment': 'metadata.notes',
    'Comments': 'metadata.notes',
    'remarque': 'metadata.notes',
    'remarks': 'metadata.notes',
    
    # Site (d'où vient la carte)
    'Site': 'metadata.source_site',
    'Source': 'metadata.source_site',
    'website': 'metadata.source_site',
    'shop': 'metadata.source_site',
    
    # Prix/Coût
    'Price': 'metadata.price',
    'Prix': 'metadata.price',
    'Cost': 'metadata.price',
    'amount': 'metadata.price',
    
    # Status (si fourni)
    'Status': 'status',
    'Etat': 'status',
    'state': 'status',
    'statut': 'status',
    
    # Limites
    'Limit': 'metadata.limit',
    'Limite': 'metadata.limit',
    'balance': 'metadata.balance',
    'solde': 'metadata.balance',
    
    # Tags/Catégories
    'Tags': 'metadata.tags',
    'Tag': 'metadata.tags',
    'Category': 'metadata.tags',
    'catégorie': 'metadata.tags',
    
    # Vendeur/Source
    'Seller': 'metadata.seller',
    'Vendeur': 'metadata.seller',
    'vendor': 'metadata.seller',
    
    # Date d'ajout/obtention
    'Added': 'metadata.added_date',
    'Date ajout': 'metadata.added_date',
    'obtained': 'metadata.added_date',
}
```

## Emojis Supplémentaires pour Metadata

```python
# Mapping d'emojis vers les champs metadata
EMOJI_METADATA_MAPPING = {
    '📧': 'metadata.email',      # Email
    '📮': 'metadata.email',      # Courrier
    '📱': 'metadata.phone',      # Portable
    '☎️': 'metadata.phone',      # Téléphone
    '📞': 'metadata.phone',      # Téléphone fixe
    '🏠': 'metadata.address',    # Maison/Adresse
    '🏡': 'metadata.address',    # Maison
    '🎂': 'metadata.dob',        # Anniversaire
    '🆔': 'metadata.ssn',        # Identifiant
    '🌍': 'metadata.country',    # Pays
    '💲': 'metadata.price',      # Prix
    '💰': 'metadata.balance',    # Solde
    '🏷️': 'metadata.tags',       # Tags
    '📝': 'metadata.notes',      # Notes
    '🛒': 'metadata.source_site', # Site/Magasin
    '👤': 'cardholder_name',     # Titulaire
    '👨': 'cardholder_name',     # Homme
    '👩': 'cardholder_name',     # Femme
}
```

## Regex Patterns pour Extraction Avancée

```python
# Regex pour extraire les champs depuis du texte libre
ADVANCED_EXTRACTION_PATTERNS = {
    # Type de carte
    'card_type': [
        r'\b(Visa|MasterCard?|Maestro|Amex?|American Express|Discover|Diners Club|JCB|UnionPay|Electron)\b',
        r'\b(VISA|MASTERCARD|MAESTRO|AMEX|DISCOVER|JCB|ELECTRON)\b',
        r'\b[Cc]lassic\b',
        r'\b[Pp]latinum\b',
        r'\b[Gg]old\b',
        r'\b[Ss]tandard\b',
        r'\b[Pp]remium\b',
        r'\b[Ii]nfinite\b',
        r'\b[Dd]ebit\b',
        r'\b[Cc]redit\b',
    ],
    
    # Banque
    'bank': [
        r'[Bb]ank\s*[:=]\s*([^\n,]+)',
        r'[Bb]anque\s*[:=]\s*([^\n,]+)',
        r'[ÉÉ]metteur\s*[:=]\s*([^\n,]+)',
        r'[Ii]ssuer\s*[:=]\s*([^\n,]+)',
        r'🏦\s*([^\n]+)',
    ],
    
    # Adresse complète
    'address': [
        r'[Aa]ddress\s*[:=]\s*([^\n]+)',
        r'[Aa]dresse\s*[:=]\s*([^\n]+)',
        r'🏠\s*([^\n]+)',
        r'[Aa]ddresse\s+[Cc]omplète\s*[:=]\s*([^\n]+)',
    ],
    
    # Email
    'email': [
        r'[\w\.-]+@[\w\.-]+\.\w+',
        r'[Ee]mail\s*[:=]\s*([\w\.-@]+)',
        r'📧\s*([^\n,]+)',
        r'[Cc]ourriel\s*[:=]\s*([^\n,]+)',
    ],
    
    # Téléphone (formats internationaux)
    'phone': [
        r'\+\d{10,15}',  # Format international
        r'0[1-9](\s?\d{2}){4}',  # Format français
        r'[Tt]el\s*[:=]\s*([^\n,]+)',
        r'[Pp]ortable\s*[:=]\s*([^\n,]+)',
        r'📱\s*([^\n,]+)',
    ],
    
    # Date de naissance
    'dob': [
        r'\b(\d{2})[/-](\d{2})[/-](\d{4})\b',  # DD/MM/YYYY ou DD-MM-YYYY
        r'\b(\d{4})[/-](\d{2})[/-](\d{2})\b',  # YYYY/MM/DD ou YYYY-MM-DD
        r'[Dd]ate\s+[Nn]aissance\s*[:=]\s*([^\n,]+)',
        r'🎂\s*([^\n,]+)',
    ],
    
    # SSN (Format américain: XXX-XX-XXXX)
    'ssn': [
        r'\b\d{3}-\d{2}-\d{4}\b',
        r'\b\d{9}\b',
        r'[Ss][Ss][Nn]\s*[:=]\s*([^\n,]+)',
        r'[Nn]um\s*[Ss]écurité\s*[:=]\s*([^\n,]+)',
    ],
    
    # Prix
    'price': [
        r'\$\s*(\d+(?:\.\d{2})?)',
        r'(\d+(?:,\d{2})?)\s*€',
        r'[Pp]rix\s*[:=]\s*([^\n,]+)',
        r'💲\s*([^\n,]+)',
    ],
}
```

## Méthode d'Import Complet

```python
def extract_complete_card_data(self, block: List[str]) -> Dict[str, Any]:
    """
    Extrait TOUTES les informations d'un bloc de carte.
    
    Retourne un dict avec:
    - Champs directs: number, expiry_month, expiry_year, cvv, cardholder_name
    - Champs détectés: card_type, bank, country, bin
    - Metadata: address, email, phone, dob, ssn, etc.
    """
    card_data = {
        'number': '',
        'expiry_month': '',
        'expiry_year': '',
        'cvv': '',
        'cardholder_name': '',
        'card_type': 'unknown',
        'bank': '',
        'country': '',
        'bin': '',
        'metadata': {}
    }
    
    for line in block:
        stripped = line.strip()
        
        # Trouver la position de l'emoji ou du séparateur
        emoji_pos = self._find_emoji_in_line(stripped)
        
        if emoji_pos >= 0 and ':' in stripped:
            # Format emoji_kv
            rest = stripped[emoji_pos+1:].strip()
            key, value = rest.split(':', 1)
            key = key.strip()
            value = value.strip()
        elif ':' in stripped:
            # Format clé:valeur sans emoji
            key, value = stripped.split(':', 1)
            key = key.strip()
            value = value.strip()
        else:
            # Essayer l'extraction par regex
            extracted = self._extract_with_regex(stripped)
            if extracted:
                card_data.update(extracted)
            continue
        
        # Normaliser la clé
        mapped_field = COMPLETE_FIELD_MAPPING.get(key)
        if not mapped_field:
            continue
        
        # Traiter selon le type de champ
        if mapped_field == 'number':
            card_data['number'] = value
        elif mapped_field == 'cvv':
            card_data['cvv'] = value
        elif mapped_field == 'cardholder_name':
            card_data['cardholder_name'] = value
        elif mapped_field == 'expiry':
            month, year = self._parse_expiry_date(value)
            card_data['expiry_month'] = month
            card_data['expiry_year'] = year
        elif mapped_field.startswith('metadata.'):
            metadata_key = mapped_field.split('.', 1)[1]
            card_data['metadata'][metadata_key] = value
        elif mapped_field in ['card_type', 'bank', 'country', 'bin']:
            card_data[mapped_field] = value
    
    # Extraire les infos depuis le BIN si présents
    if card_data['number'] and not card_data['bin']:
        card_data['bin'] = card_data['number'][:6]
    
    # Détecter le type de carte depuis le numéro
    if card_data['number'] and card_data['card_type'] == 'unknown':
        card_data['card_type'] = self._detect_card_type(card_data['number'])
    
    return card_data


def _extract_with_regex(self, line: str) -> Optional[Dict[str, str]]:
    """Extrait des données en utilisant des regex patterns"""
    import re
    
    for field_name, patterns in ADVANCED_EXTRACTION_PATTERNS.items():
        for pattern in patterns:
            match = re.search(pattern, line, re.IGNORECASE)
            if match:
                value = match.group(1) if match.groups() else match.group(0)
                return {field_name: value}
    
    return None
```

## Exemple d'Import Complet

### Fichier d'entrée
```
💳 CCNUM : 5130240063005072
📅 EXP : 01/27
🔒 CVV : 076
🏦 BIN INFOS : CREDIT MUTUEL ARKEA - CLASSIC
👤 TITULAIRE : Erhan CALIS
🏠 ADRESSE : 15 rue racine , 33560 Sainte-Eulalie
📧 Email : erhan.calis@example.com
📱 Tel : 0612345678
🎂 Date de naissance : 15/03/1985
💲 Prix : 25€
```

### Card créée
```python
Card(
    id="card_abc123",
    number="5130240063005072",
    expiry_month="01",
    expiry_year="2027",
    cvv="076",
    cardholder_name="Erhan CALIS",
    type="mastercard",  # Détecté depuis le numéro
    bin="513024",
    bank="CREDIT MUTUEL ARKEA",
    country="FR",  # Détecté depuis le BIN
    status="pending",
    metadata={
        "address": "15 rue racine , 33560 Sainte-Eulalie",
        "email": "erhan.calis@example.com",
        "phone": "0612345678",
        "dob": "15/03/1985",
        "bank_level": "CLASSIC",
        "raw_bin_infos": "CREDIT MUTUEL ARKEA - CLASSIC",
        "price": "25€",
    }
)
```

## Avantages de cette Approche

1. **Aucune information perdue** : Toutes les données du fichier sont importées
2. **Flexibilité** : Supporte des dizaines de variantes de noms de champs
3. **Extensibilité** : Facile d'ajouter de nouveaux mappings
4. **Unicode/Emoji friendly** : Supporte les emojis comme marqueurs
5. **Metadata riche** : Le champ `metadata` peut stocker n'importe quelle information supplémentaire
