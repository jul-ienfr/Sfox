"""
Selector Detector - Détection automatique des sélecteurs CSS pour formulaires de paiement.

Analyse une page web et détecte automatiquement les sélecteurs pour :
- Champs de carte (numéro, expiration, CVV)
- Bouton de soumission
- Messages d'erreur
- Éléments de validation

Amélioration #8
"""

import logging
import re
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field

logger = logging.getLogger("addon-card-checker.selector_detector")


@dataclass
class DetectedSelector:
    """Sélecteur détecté avec score de confiance."""
    selector: str
    confidence: float  # 0.0 à 1.0
    method: str  # "id", "name", "class", "placeholder", "pattern"
    element_type: str  # "input", "button", etc.
    additional_info: Dict[str, Any] = field(default_factory=dict)

    def __str__(self):
        return f"{self.selector} (confidence: {self.confidence:.2f}, method: {self.method})"


@dataclass
class FormDetectionResult:
    """Résultat de la détection de formulaire."""
    card_number: Optional[DetectedSelector] = None
    expiry_month: Optional[DetectedSelector] = None
    expiry_year: Optional[DetectedSelector] = None
    expiry_combined: Optional[DetectedSelector] = None
    cvv: Optional[DetectedSelector] = None
    cardholder_name: Optional[DetectedSelector] = None
    submit_button: Optional[DetectedSelector] = None
    error_message: Optional[DetectedSelector] = None

    success_indicators: List[DetectedSelector] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def to_config(self) -> Dict[str, str]:
        """Convertit en configuration de sélecteurs."""
        config = {}

        if self.card_number:
            config["card_number"] = self.card_number.selector
        if self.expiry_combined:
            config["expiry"] = self.expiry_combined.selector
        elif self.expiry_month and self.expiry_year:
            config["expiry_month"] = self.expiry_month.selector
            config["expiry_year"] = self.expiry_year.selector
        if self.cvv:
            config["cvv"] = self.cvv.selector
        if self.cardholder_name:
            config["cardholder_name"] = self.cardholder_name.selector
        if self.submit_button:
            config["submit_button"] = self.submit_button.selector
        if self.error_message:
            config["error_message"] = self.error_message.selector

        return config


class SelectorDetector:
    """
    Détecteur automatique de sélecteurs pour formulaires de paiement.

    Features:
    - Détection par ID, name, placeholder, class
    - Score de confiance basé sur plusieurs critères
    - Support de multiples patterns de formulaires
    - Détection de champs combinés (expiry MM/YY)
    - Recommandations de fallback
    """

    # Patterns pour détection
    CARD_NUMBER_PATTERNS = [
        r"card[_\-\s]?number",
        r"cardnumber",
        r"numero[_\-\s]?carte",
        r"cc[_\-\s]?number",
        r"creditcard",
        r"payment[_\-\s]?card"
    ]

    EXPIRY_PATTERNS = [
        r"expir(y|ation|e)",
        r"exp[_\-\s]?date",
        r"valid[_\-\s]?(thru|until)",
        r"card[_\-\s]?exp"
    ]

    CVV_PATTERNS = [
        r"cvv",
        r"cvc",
        r"security[_\-\s]?code",
        r"card[_\-\s]?code",
        r"verification[_\-\s]?code"
    ]

    NAME_PATTERNS = [
        r"card[_\-\s]?holder",
        r"cardholder",
        r"name[_\-\s]?on[_\-\s]?card",
        r"owner[_\-\s]?name"
    ]

    ERROR_PATTERNS = [
        r"error",
        r"invalid",
        r"warning",
        r"alert",
        r"message"
    ]

    def __init__(self):
        """Initialize selector detector."""
        logger.info("Selector Detector initialized")

    def detect_from_html(self, html: str) -> FormDetectionResult:
        """
        Détecte les sélecteurs depuis du HTML.

        Args:
            html: Code HTML de la page

        Returns:
            FormDetectionResult avec sélecteurs détectés
        """
        logger.info("Starting selector detection from HTML")

        result = FormDetectionResult()

        inputs = self._find_inputs(html)
        buttons = self._find_buttons(html)
        divs = self._find_divs(html)

        # Détecter numéro de carte
        result.card_number = self._detect_card_number(inputs)

        # Détecter expiration
        result.expiry_combined, result.expiry_month, result.expiry_year = self._detect_expiry(inputs)

        # Détecter CVV
        result.cvv = self._detect_cvv(inputs)

        # Détecter nom du titulaire
        result.cardholder_name = self._detect_cardholder_name(inputs)

        # Détecter bouton submit
        result.submit_button = self._detect_submit_button(buttons)

        # Détecter message d'erreur
        result.error_message = self._detect_error_message(divs)

        # Warnings
        if not result.card_number:
            result.warnings.append("Could not detect card number field")
        if not result.cvv:
            result.warnings.append("Could not detect CVV field")
        if not (result.expiry_combined or (result.expiry_month and result.expiry_year)):
            result.warnings.append("Could not detect expiry fields")

        logger.info(f"Detection complete: {len(result.warnings)} warnings")

        return result

    async def detect_from_page(self, page: Any) -> FormDetectionResult:
        """
        Détecte les sélecteurs depuis une page Playwright.

        Args:
            page: Page Playwright

        Returns:
            FormDetectionResult avec sélecteurs détectés
        """
        logger.info("Starting selector detection from live page")

        result = FormDetectionResult()

        # Récupérer tous les inputs
        inputs = await page.query_selector_all("input")
        buttons = await page.query_selector_all("button, input[type='submit']")

        # Analyser chaque input
        input_data = []
        for inp in inputs:
            try:
                attrs = {
                    "id": await inp.get_attribute("id"),
                    "name": await inp.get_attribute("name"),
                    "type": await inp.get_attribute("type"),
                    "placeholder": await inp.get_attribute("placeholder"),
                    "class": await inp.get_attribute("class"),
                    "autocomplete": await inp.get_attribute("autocomplete")
                }
                input_data.append(attrs)
            except Exception as e:
                logger.warning(f"Error getting input attributes: {e}")

        # Analyser chaque bouton
        button_data = []
        for btn in buttons:
            try:
                attrs = {
                    "id": await btn.get_attribute("id"),
                    "name": await btn.get_attribute("name"),
                    "type": await btn.get_attribute("type"),
                    "class": await btn.get_attribute("class"),
                    "text": await btn.inner_text()
                }
                button_data.append(attrs)
            except Exception as e:
                logger.warning(f"Error getting button attributes: {e}")

        # Détecter sélecteurs
        result.card_number = self._detect_card_number(input_data)
        result.expiry_combined, result.expiry_month, result.expiry_year = self._detect_expiry(input_data)
        result.cvv = self._detect_cvv(input_data)
        result.cardholder_name = self._detect_cardholder_name(input_data)
        result.submit_button = self._detect_submit_button(button_data)

        # Warnings
        if not result.card_number:
            result.warnings.append("Could not detect card number field")
        if not result.cvv:
            result.warnings.append("Could not detect CVV field")

        logger.info(f"Detection complete: {len(result.warnings)} warnings")

        return result

    def _find_inputs(self, html: str) -> List[Dict[str, Optional[str]]]:
        """Extrait les inputs du HTML."""
        inputs = []
        pattern = r'<input([^>]*)>'

        for match in re.finditer(pattern, html, re.IGNORECASE):
            attrs_str = match.group(1)
            attrs = self._parse_attributes(attrs_str)
            inputs.append(attrs)

        return inputs

    def _find_buttons(self, html: str) -> List[Dict[str, Optional[str]]]:
        """Extrait les boutons du HTML."""
        buttons = []
        pattern = r'<button([^>]*)>(.*?)</button>'

        for match in re.finditer(pattern, html, re.IGNORECASE | re.DOTALL):
            attrs_str = match.group(1)
            text = match.group(2)
            attrs = self._parse_attributes(attrs_str)
            attrs["text"] = text.strip()
            buttons.append(attrs)

        return buttons

    def _find_divs(self, html: str) -> List[Dict[str, Optional[str]]]:
        """Extrait les divs du HTML."""
        divs = []
        pattern = r'<div([^>]*)>'

        for match in re.finditer(pattern, html, re.IGNORECASE):
            attrs_str = match.group(1)
            attrs = self._parse_attributes(attrs_str)
            divs.append(attrs)

        return divs

    def _parse_attributes(self, attrs_str: str) -> Dict[str, Optional[str]]:
        """Parse les attributs HTML."""
        attrs = {}

        # Pattern pour attributs
        attr_pattern = r'(\w+)=["\']?([^"\'>\s]+)["\']?'

        for match in re.finditer(attr_pattern, attrs_str):
            key = match.group(1).lower()
            value = match.group(2)
            attrs[key] = value

        return attrs

    def _detect_card_number(self, inputs: List[Dict]) -> Optional[DetectedSelector]:
        """Détecte le champ numéro de carte."""
        candidates = []

        for inp in inputs:
            confidence = 0.0
            method = "unknown"

            # Check autocomplete
            if inp.get("autocomplete") == "cc-number":
                confidence = 0.95
                method = "autocomplete"

            # Check ID
            elif inp.get("id"):
                for pattern in self.CARD_NUMBER_PATTERNS:
                    if re.search(pattern, inp["id"], re.IGNORECASE):
                        confidence = 0.9
                        method = "id"
                        break

            # Check name
            elif inp.get("name"):
                for pattern in self.CARD_NUMBER_PATTERNS:
                    if re.search(pattern, inp["name"], re.IGNORECASE):
                        confidence = 0.85
                        method = "name"
                        break

            # Check placeholder
            elif inp.get("placeholder"):
                for pattern in self.CARD_NUMBER_PATTERNS:
                    if re.search(pattern, inp["placeholder"], re.IGNORECASE):
                        confidence = 0.7
                        method = "placeholder"
                        break

            # Check type et maxlength (carte = 16-19 chiffres)
            if inp.get("type") == "text" and inp.get("maxlength") in ["16", "19"]:
                confidence += 0.1

            if confidence > 0:
                selector = self._build_selector(inp, method)
                candidates.append(DetectedSelector(
                    selector=selector,
                    confidence=confidence,
                    method=method,
                    element_type="input"
                ))

        # Retourner le meilleur candidat
        if candidates:
            best = max(candidates, key=lambda x: x.confidence)
            # Log selector info only, never the actual value
            logger.info(f"Detected card number field: selector={best.selector}, confidence={best.confidence}")
            return best

        return None

    def _detect_expiry(
        self,
        inputs: List[Dict]
    ) -> Tuple[Optional[DetectedSelector], Optional[DetectedSelector], Optional[DetectedSelector]]:
        """Détecte les champs d'expiration."""
        combined = None
        month = None
        year = None

        for inp in inputs:
            confidence = 0.0
            method = "unknown"

            # Check autocomplete
            autocomplete = inp.get("autocomplete", "")
            if autocomplete == "cc-exp":
                combined = DetectedSelector(
                    selector=self._build_selector(inp, "autocomplete"),
                    confidence=0.95,
                    method="autocomplete",
                    element_type="input"
                )
                continue
            elif autocomplete == "cc-exp-month":
                month = DetectedSelector(
                    selector=self._build_selector(inp, "autocomplete"),
                    confidence=0.95,
                    method="autocomplete",
                    element_type="input"
                )
                continue
            elif autocomplete == "cc-exp-year":
                year = DetectedSelector(
                    selector=self._build_selector(inp, "autocomplete"),
                    confidence=0.95,
                    method="autocomplete",
                    element_type="input"
                )
                continue

            # Check ID/name pour expiry
            text = f"{inp.get('id', '')} {inp.get('name', '')} {inp.get('placeholder', '')}".lower()

            for pattern in self.EXPIRY_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    if "month" in text or "mm" in text:
                        month = DetectedSelector(
                            selector=self._build_selector(inp, "pattern"),
                            confidence=0.8,
                            method="pattern",
                            element_type="input"
                        )
                    elif "year" in text or "yy" in text:
                        year = DetectedSelector(
                            selector=self._build_selector(inp, "pattern"),
                            confidence=0.8,
                            method="pattern",
                            element_type="input"
                        )
                    else:
                        combined = DetectedSelector(
                            selector=self._build_selector(inp, "pattern"),
                            confidence=0.75,
                            method="pattern",
                            element_type="input"
                        )
                    break

        if combined:
            logger.info(f"Detected combined expiry: {combined}")
        if month and year:
            logger.info(f"Detected expiry month: {month}, year: {year}")

        return combined, month, year

    def _detect_cvv(self, inputs: List[Dict]) -> Optional[DetectedSelector]:
        """Détecte le champ CVV."""
        candidates = []

        for inp in inputs:
            confidence = 0.0
            method = "unknown"

            # Check autocomplete
            if inp.get("autocomplete") == "cc-csc":
                confidence = 0.95
                method = "autocomplete"

            # Check ID/name/placeholder
            text = f"{inp.get('id', '')} {inp.get('name', '')} {inp.get('placeholder', '')}".lower()

            for pattern in self.CVV_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    confidence = 0.9 if confidence == 0 else confidence
                    method = "pattern"
                    break

            # Check maxlength (CVV = 3-4 chiffres)
            if inp.get("maxlength") in ["3", "4"]:
                confidence += 0.1

            if confidence > 0:
                selector = self._build_selector(inp, method)
                candidates.append(DetectedSelector(
                    selector=selector,
                    confidence=confidence,
                    method=method,
                    element_type="input"
                ))

        if candidates:
            best = max(candidates, key=lambda x: x.confidence)
            # Log selector info only, never the actual CVV value
            logger.info(f"Detected CVV field: selector={best.selector}, confidence={best.confidence}")
            return best

        return None

    def _detect_cardholder_name(self, inputs: List[Dict]) -> Optional[DetectedSelector]:
        """Détecte le champ nom du titulaire."""
        for inp in inputs:
            text = f"{inp.get('id', '')} {inp.get('name', '')} {inp.get('placeholder', '')}".lower()

            for pattern in self.NAME_PATTERNS:
                if re.search(pattern, text, re.IGNORECASE):
                    selector = self._build_selector(inp, "pattern")
                    logger.info(f"Detected cardholder name: {selector}")
                    return DetectedSelector(
                        selector=selector,
                        confidence=0.85,
                        method="pattern",
                        element_type="input"
                    )

        return None

    def _detect_submit_button(self, buttons: List[Dict]) -> Optional[DetectedSelector]:
        """Détecte le bouton de soumission."""
        candidates = []

        for btn in buttons:
            confidence = 0.0
            text = btn.get("text", "").lower()
            btn_id = btn.get("id", "").lower()
            btn_class = btn.get("class", "").lower()

            # Patterns de texte
            submit_patterns = ["pay", "submit", "continue", "confirm", "buy", "purchase"]

            for pattern in submit_patterns:
                if pattern in text or pattern in btn_id or pattern in btn_class:
                    confidence = 0.8
                    break

            if confidence > 0:
                selector = self._build_selector(btn, "pattern")
                candidates.append(DetectedSelector(
                    selector=selector,
                    confidence=confidence,
                    method="pattern",
                    element_type="button"
                ))

        if candidates:
            best = max(candidates, key=lambda x: x.confidence)
            logger.info(f"Detected submit button: {best}")
            return best

        return None

    def _detect_error_message(self, divs: List[Dict]) -> Optional[DetectedSelector]:
        """Détecte le conteneur de message d'erreur."""
        for div in divs:
            div_id = div.get("id", "").lower()
            div_class = div.get("class", "").lower()

            for pattern in self.ERROR_PATTERNS:
                if re.search(pattern, f"{div_id} {div_class}", re.IGNORECASE):
                    selector = self._build_selector(div, "pattern")
                    logger.info(f"Detected error message: {selector}")
                    return DetectedSelector(
                        selector=selector,
                        confidence=0.75,
                        method="pattern",
                        element_type="div"
                    )

        return None

    def _build_selector(self, attrs: Dict[str, Optional[str]], method: str) -> str:
        """Construit un sélecteur CSS."""
        # Priorité : ID > name > class

        if attrs.get("id"):
            return f"#{attrs['id']}"

        if attrs.get("name"):
            return f"[name='{attrs['name']}']"

        if attrs.get("class"):
            classes = attrs["class"].split()
            if classes:
                return f".{classes[0]}"

        # Fallback
        return "input"


# Export
__all__ = ['SelectorDetector', 'FormDetectionResult', 'DetectedSelector']
