import logging

logger = logging.getLogger("addon-card-checker.ocr_engine")
"""
OCR Engine - Extraction de texte depuis les captures d'écran.

Utilise pytesseract si disponible, sinon fournit un mode mock/fallback.
"""

import re
import json
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from enum import Enum

# Try to import image processing libraries
try:
    from PIL import Image, ImageEnhance, ImageFilter
    PIL_AVAILABLE = True
except ImportError:
    PIL_AVAILABLE = False

# Try to import pytesseract
try:
    import pytesseract
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False


class OCRMode(Enum):
    """Modes d'OCR disponibles."""
    TESSERACT = "tesseract"
    MOCK = "mock"
    DISABLED = "disabled"


@dataclass
class OCRResult:
    """Résultat d'une extraction OCR."""
    text: str
    confidence: float
    words: List[Dict[str, Any]] = field(default_factory=list)
    language: str = "eng"
    processing_time_ms: float = 0.0
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TextRegion:
    """Région de texte détectée."""
    text: str
    bbox: Tuple[int, int, int, int]  # x, y, width, height
    confidence: float


@dataclass
class PriceMatch:
    """Prix détecté dans l'image."""
    raw_text: str
    amount: float
    currency: str
    confidence: float
    position: Optional[Tuple[int, int, int, int]] = None


@dataclass
class ErrorMatch:
    """Message d'erreur détecté."""
    text: str
    error_type: str  # payment_declined, card_invalid, generic
    confidence: float
    keywords_matched: List[str] = field(default_factory=list)


class OCREngine:
    """
    Moteur OCR pour extraction de texte depuis les screenshots.
    
    Fonctionnalités :
    - Extraction de texte général
    - Détection de messages d'erreur
    - Extraction de prix
    - Prétraitement d'image pour améliorer l'OCR
    """
    
    # Error keywords for detection
    ERROR_KEYWORDS = {
        "payment_declined": [
            "declined", "refused", "rejected", "denied",
            "unsuccessful", "failed", "failure",
            "cannot process", "unable to process",
        ],
        "card_invalid": [
            "invalid card", "card number invalid", "incorrect card",
            "expired", "wrong cvv", "cvv mismatch",
            "invalid expiry", "card not accepted",
        ],
        "insufficient_funds": [
            "insufficient funds", "not enough", "balance too low",
            "credit limit", "overlimit",
        ],
        "fraud": [
            "fraud", "suspicious", "security hold",
            "verification required", "3d secure",
        ],
        "generic": [
            "error", "problem", "issue", "warning",
            "alert", "notice", "attention",
        ],
    }
    
    # Currency patterns
    CURRENCY_PATTERNS = {
        "USD": r'\$\s*([\d,]+\.?\d*)',
        "EUR": r'€\s*([\d,]+\.?\d*)|(\d+[,\.]?\d*)\s*€|(EUR)\s*([\d,]+\.?\d*)',
        "GBP": r'£\s*([\d,]+\.?\d*)',
        "JPY": r'¥\s*([\d,]+)',
    }
    
    def __init__(
        self,
        mode: Optional[OCRMode] = None,
        language: str = "eng",
        tesseract_config: str = ""
    ):
        """
        Initialise le moteur OCR.
        
        Args:
            mode: Mode OCR (auto-détecté si None)
            language: Langue pour la reconnaissance (code ISO)
            tesseract_config: Options supplémentaires pour tesseract
        """
        # Auto-detect mode
        if mode is None:
            if TESSERACT_AVAILABLE and PIL_AVAILABLE:
                self.mode = OCRMode.TESSERACT
            elif PIL_AVAILABLE:
                self.mode = OCRMode.MOCK
            else:
                self.mode = OCRMode.DISABLED
        else:
            self.mode = mode
        
        self.language = language
        self.tesseract_config = tesseract_config
        
        # Cache for processed images
        self._cache: Dict[str, OCRResult] = {}
    
    @property
    def is_available(self) -> bool:
        """Vérifie si l'OCR est disponible."""
        return self.mode != OCRMode.DISABLED
    
    def _preprocess_image(self, image_path: Path) -> Optional[Any]:
        """
        Prétraite l'image pour améliorer l'OCR.
        
        Args:
            image_path: Chemin de l'image
            
        Returns:
            Image prétraitée ou None si erreur
        """
        if not PIL_AVAILABLE:
            return None

        try:
            with Image.open(image_path) as img:
                # Convert to RGB if necessary
                if img.mode != 'RGB':
                    img = img.convert('RGB')

                # Convert to grayscale for better OCR
                gray = img.convert('L')

                # Enhance contrast
                enhancer = ImageEnhance.Contrast(gray)
                gray = enhancer.enhance(1.5)

                # Sharpen
                gray = gray.filter(ImageFilter.SHARPEN)

                # Binarize (threshold)
                threshold = 128
                gray = gray.point(lambda x: 255 if x > threshold else 0, mode='1')

                # Copy so the image persists after the file handle is closed
                return gray.copy()

        except Exception:
            return None
    
    def extract_text(
        self,
        image_path: str,
        preprocess: bool = True,
        use_cache: bool = True
    ) -> OCRResult:
        """
        Extrait le texte d'une image.
        
        Args:
            image_path: Chemin de l'image
            preprocess: Appliquer le prétraitement
            use_cache: Utiliser le cache
            
        Returns:
            Résultat OCR
        """
        path = Path(image_path)
        cache_key = f"{path}:{preprocess}"
        
        # Check cache
        if use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        if self.mode == OCRMode.DISABLED:
            return OCRResult(
                text="",
                confidence=0.0,
                metadata={"error": "OCR disabled - missing dependencies"}
            )
        
        if self.mode == OCRMode.MOCK:
            result = self._mock_ocr(path)
        else:
            result = self._tesseract_ocr(path, preprocess)
        
        # Cache result
        if use_cache:
            self._cache[cache_key] = result
        
        return result
    
    def _tesseract_ocr(self, image_path: Path, preprocess: bool) -> OCRResult:
        """Extraction avec Tesseract."""
        import time
        start = time.time()

        try:
            # Load and optionally preprocess image
            if preprocess:
                img = self._preprocess_image(image_path)
                if img is None:
                    # Preprocess failed; open the raw image with a context manager
                    with Image.open(image_path) as raw_img:
                        return self._run_tesseract(raw_img, start)
                # _preprocess_image returns a detached copy; no file handle to leak
                return self._run_tesseract(img, start)
            else:
                with Image.open(image_path) as img:
                    return self._run_tesseract(img, start)

        except Exception as e:
            return OCRResult(
                text="",
                confidence=0.0,
                metadata={"error": str(e), "engine": "tesseract"}
            )

    def _run_tesseract(self, img: Any, start_time: float) -> OCRResult:
        """
        Execute Tesseract OCR on a prepared PIL Image.

        Args:
            img: PIL Image ready for OCR
            start_time: Timestamp from time.time() for elapsed calculation

        Returns:
            OCRResult with extracted text and metadata
        """
        import time

        # Get detailed data
        data = pytesseract.image_to_data(
            img,
            lang=self.language,
            config=self.tesseract_config,
            output_type=pytesseract.Output.DICT
        )

        # Get plain text
        text = pytesseract.image_to_string(
            img,
            lang=self.language,
            config=self.tesseract_config
        )

        # Calculate average confidence
        confidences = [
            int(c) for c in data['conf']
            if c != '-1' and str(c).isdigit()
        ]
        avg_confidence = sum(confidences) / len(confidences) if confidences else 0.0

        # Build words list
        words = []
        for i, word in enumerate(data['text']):
            if word.strip():
                words.append({
                    'text': word,
                    'confidence': float(data['conf'][i]) if str(data['conf'][i]).lstrip('-').isdigit() else 0,
                    'bbox': (
                        data['left'][i],
                        data['top'][i],
                        data['width'][i],
                        data['height'][i]
                    ),
                })

        elapsed = (time.time() - start_time) * 1000

        return OCRResult(
            text=text.strip(),
            confidence=avg_confidence / 100.0,
            words=words,
            language=self.language,
            processing_time_ms=elapsed,
            metadata={"engine": "tesseract"}
        )
    
    def _mock_ocr(self, image_path: Path) -> OCRResult:
        """
        OCR simulé quand Tesseract n'est pas disponible.
        
        Analyse le nom du fichier et retourne du texte plausible.
        """
        filename = image_path.stem.lower()
        
        # Generate mock text based on common scenarios
        mock_texts = {
            "error": "Error: Your payment could not be processed. Please try again.",
            "success": "Payment successful! Thank you for your purchase.",
            "declined": "Card Declined. Please use a different payment method.",
            "checkout": "Checkout - Enter your payment details",
            "form": "Card Number: **** **** **** 1234\nExpiry: 12/25\nCVV: ***",
            "price": "Total: $99.99 USD",
        }
        
        # Check filename for hints
        for key, text in mock_texts.items():
            if key in filename:
                return OCRResult(
                    text=text,
                    confidence=0.5,  # Lower confidence for mock
                    metadata={
                        "engine": "mock",
                        "hint": f"matched '{key}' in filename"
                    }
                )
        
        # Default mock response
        return OCRResult(
            text="[Mock OCR - Install pytesseract for real OCR]\nSample extracted text from image.",
            confidence=0.3,
            metadata={"engine": "mock", "note": "No pattern matched"}
        )
    
    def find_error_message(
        self,
        image_path: str,
        min_confidence: float = 0.5
    ) -> Optional[ErrorMatch]:
        """
        Recherche un message d'erreur dans l'image.
        
        Args:
            image_path: Chemin de l'image
            min_confidence: Confiance minimale requise
            
        Returns:
            Erreur détectée ou None
        """
        result = self.extract_text(image_path)
        
        if result.confidence < min_confidence and self.mode != OCRMode.MOCK:
            return None
        
        text_lower = result.text.lower()
        
        # Search for error keywords
        best_match: Optional[ErrorMatch] = None
        best_score = 0
        
        for error_type, keywords in self.ERROR_KEYWORDS.items():
            matched = [kw for kw in keywords if kw in text_lower]
            
            if matched:
                score = len(matched) / len(keywords)
                
                if score > best_score:
                    best_score = score
                    
                    # Extract the sentence containing the error
                    error_text = self._extract_error_sentence(result.text, matched[0])
                    
                    best_match = ErrorMatch(
                        text=error_text or result.text[:200],
                        error_type=error_type,
                        confidence=min(result.confidence, score),
                        keywords_matched=matched,
                    )
        
        return best_match
    
    def _extract_error_sentence(self, text: str, keyword: str) -> Optional[str]:
        """Extrait la phrase contenant le mot-clé d'erreur."""
        sentences = re.split(r'[.!?\n]', text)
        
        for sentence in sentences:
            if keyword.lower() in sentence.lower():
                return sentence.strip()
        
        return None
    
    def find_price(
        self,
        image_path: str,
        currencies: Optional[List[str]] = None
    ) -> Optional[PriceMatch]:
        """
        Recherche un prix dans l'image.
        
        Args:
            image_path: Chemin de l'image
            currencies: Devises à rechercher (défaut: toutes)
            
        Returns:
            Prix trouvé ou None
        """
        result = self.extract_text(image_path)
        
        if not result.text:
            return None
        
        currencies = currencies or list(self.CURRENCY_PATTERNS.keys())
        
        for currency in currencies:
            pattern = self.CURRENCY_PATTERNS.get(currency)
            if not pattern:
                continue
            
            matches = re.finditer(pattern, result.text)
            
            for match in matches:
                # Extract the numeric value
                amount_str = None
                for group in match.groups():
                    if group and re.match(r'^[\d,\.]+$', group):
                        amount_str = group
                        break
                
                if amount_str:
                    try:
                        # Clean and parse amount
                        amount_clean = amount_str.replace(',', '')
                        amount = float(amount_clean)
                        
                        return PriceMatch(
                            raw_text=match.group(0),
                            amount=amount,
                            currency=currency,
                            confidence=result.confidence,
                        )
                    except ValueError:
                        continue
        
        # Fallback: try generic price pattern
        generic_pattern = r'(\d+[.,]\d{2})'
        match = re.search(generic_pattern, result.text)
        if match:
            try:
                amount = float(match.group(1).replace(',', '.'))
                return PriceMatch(
                    raw_text=match.group(0),
                    amount=amount,
                    currency="UNKNOWN",
                    confidence=result.confidence * 0.5,  # Lower confidence
                )
            except ValueError:
                pass
        
        return None
    
    def find_card_number(
        self,
        image_path: str,
        masked: bool = True
    ) -> Optional[str]:
        """
        Recherche un numéro de carte dans l'image.
        
        Args:
            image_path: Chemin de l'image
            masked: Si True, masque une partie du numéro
            
        Returns:
            Numéro de carte (potentiellement masqué) ou None
        """
        result = self.extract_text(image_path)
        
        # Pattern for card numbers (with or without spaces/dashes)
        patterns = [
            r'\b(\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4})\b',  # Full 16 digits
            r'\b(\d{4}[\s-]?\*{4}[\s-]?\*{4}[\s-]?\d{4})\b',  # Masked middle
            r'\b(\*{4}[\s-]?\*{4}[\s-]?\*{4}[\s-]?\d{4})\b',  # Last 4 only
        ]
        
        for pattern in patterns:
            match = re.search(pattern, result.text)
            if match:
                number = match.group(1)
                
                if masked and not '*' in number:
                    # Mask the number
                    clean = re.sub(r'[\s-]', '', number)
                    return f"{clean[:4]}****{clean[-4:]}"
                
                return number
        
        return None
    
    def get_text_regions(
        self,
        image_path: str,
        min_confidence: float = 0.3
    ) -> List[TextRegion]:
        """
        Obtient toutes les régions de texte avec leurs positions.
        
        Args:
            image_path: Chemin de l'image
            min_confidence: Confiance minimale
            
        Returns:
            Liste des régions de texte
        """
        result = self.extract_text(image_path)
        
        regions = []
        for word in result.words:
            conf = word.get('confidence', 0) / 100.0
            if conf >= min_confidence:
                regions.append(TextRegion(
                    text=word['text'],
                    bbox=word['bbox'],
                    confidence=conf,
                ))
        
        return regions
    
    def clear_cache(self):
        """Vide le cache OCR."""
        self._cache.clear()
    
    def get_engine_info(self) -> Dict[str, Any]:
        """Retourne des informations sur le moteur OCR."""
        info = {
            "mode": self.mode.value,
            "language": self.language,
            "pil_available": PIL_AVAILABLE,
            "tesseract_available": TESSERACT_AVAILABLE,
        }
        
        if TESSERACT_AVAILABLE:
            try:
                info["tesseract_version"] = pytesseract.get_tesseract_version()
            except Exception as e:
                logger.error(f"Error: {e}", exc_info=True)
        return info
