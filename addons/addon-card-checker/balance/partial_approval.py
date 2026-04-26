"""
Partial Approval Detection

Détection et extraction des approbations partielles dans les réponses de paiement.
Les approbations partielles révèlent directement le solde disponible.
"""

import re
from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ResponseType(Enum):
    """Type de réponse de paiement."""
    APPROVED = "approved"
    DECLINED = "declined"
    PARTIAL = "partial"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass
class PartialApprovalResult:
    """Résultat de la détection d'approbation partielle."""
    detected: bool
    approved_amount: Optional[float]
    requested_amount: Optional[float]
    remaining_amount: Optional[float]
    response_code: Optional[str]
    confidence: float
    raw_data: Dict[str, Any]


class PartialApprovalDetector:
    """
    Détecteur d'approbations partielles dans les réponses de transaction.
    
    Les approbations partielles se produisent quand :
    - Le solde est insuffisant pour le montant total
    - Le processeur approuve jusqu'au solde disponible
    - La réponse contient le montant réellement approuvé
    """
    
    # Codes de réponse indiquant une approbation partielle
    PARTIAL_RESPONSE_CODES = {
        "10": "Partial Approval",
        "87": "Partial Authorization",
        "00": "Approved (check amount)",  # Parfois utilisé avec montant différent
        "85": "No reason to decline (partial possible)",
    }
    
    # Patterns pour extraire les montants des réponses
    AMOUNT_PATTERNS = [
        # Format: approved_amount=12.34
        r'approved[_\s]?amount[:\s=]+[\$€£]?(\d+[.,]\d{2})',
        # Format: auth_amount: 12.34
        r'auth[_\s]?amount[:\s=]+[\$€£]?(\d+[.,]\d{2})',
        # Format: Amount Approved: $12.34
        r'amount\s+approved[:\s]+[\$€£]?(\d+[.,]\d{2})',
        # Format: Authorized: 12.34 EUR
        r'authorized[:\s]+[\$€£]?(\d+[.,]\d{2})',
        # Format: balance_used=12.34
        r'balance[_\s]?used[:\s=]+[\$€£]?(\d+[.,]\d{2})',
        # Format JSON: "approved": 12.34
        r'"approved"[:\s]+(\d+[.,]\d{2})',
        r'"amount_approved"[:\s]+(\d+[.,]\d{2})',
        r'"auth_amount"[:\s]+(\d+[.,]\d{2})',
    ]
    
    # Patterns pour le solde restant
    BALANCE_PATTERNS = [
        r'available[_\s]?balance[:\s=]+[\$€£]?(\d+[.,]\d{2})',
        r'remaining[_\s]?balance[:\s=]+[\$€£]?(\d+[.,]\d{2})',
        r'balance[_\s]?remaining[:\s=]+[\$€£]?(\d+[.,]\d{2})',
        r'"available_balance"[:\s]+(\d+[.,]\d{2})',
        r'"remaining"[:\s]+(\d+[.,]\d{2})',
    ]
    
    # Indicateurs textuels d'approbation partielle
    PARTIAL_INDICATORS = [
        "partial approval",
        "partial authorization",
        "partially approved",
        "partial auth",
        "approved for less",
        "insufficient funds - partial",
        "balance approved",
    ]
    
    def __init__(self):
        self._compile_patterns()
    
    def _compile_patterns(self):
        """Compile les regex pour de meilleures performances."""
        self.compiled_amount_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.AMOUNT_PATTERNS
        ]
        self.compiled_balance_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.BALANCE_PATTERNS
        ]
    
    def detect(self, response: Dict[str, Any]) -> PartialApprovalResult:
        """
        Détecte si la réponse contient une approbation partielle.
        
        Args:
            response: Réponse de la transaction (dict ou structure similaire)
        
        Returns:
            PartialApprovalResult avec les détails
        """
        result = PartialApprovalResult(
            detected=False,
            approved_amount=None,
            requested_amount=None,
            remaining_amount=None,
            response_code=None,
            confidence=0.0,
            raw_data=response
        )
        
        # Extraire les données pertinentes
        response_code = self._extract_response_code(response)
        response_text = self._get_response_text(response)
        
        result.response_code = response_code
        
        # Vérifier le code de réponse
        if response_code and response_code in self.PARTIAL_RESPONSE_CODES:
            result.confidence += 0.4
            logger.debug(f"Code partiel détecté: {response_code}")
        
        # Vérifier les indicateurs textuels
        text_lower = response_text.lower()
        for indicator in self.PARTIAL_INDICATORS:
            if indicator in text_lower:
                result.confidence += 0.3
                logger.debug(f"Indicateur partiel trouvé: {indicator}")
                break
        
        # Extraire les montants
        approved = self.extract_approved_amount(response)
        requested = self._extract_requested_amount(response)
        remaining = self._extract_remaining_balance(response)
        
        if approved is not None:
            result.approved_amount = approved
            result.confidence += 0.3
        
        if requested is not None:
            result.requested_amount = requested
            
            # Si montant approuvé < montant demandé → partiel
            if approved is not None and approved < requested:
                result.detected = True
                result.confidence = max(result.confidence, 0.9)
                logger.info(f"Approbation partielle: {approved}/{requested}")
        
        if remaining is not None:
            result.remaining_amount = remaining
            result.confidence += 0.1
        
        # Seuil de détection
        if result.confidence >= 0.5 and result.approved_amount is not None:
            result.detected = True
        
        return result
    
    def extract_approved_amount(self, response: Dict[str, Any]) -> Optional[float]:
        """
        Extrait le montant approuvé de la réponse.
        
        Args:
            response: Réponse de la transaction
        
        Returns:
            Montant approuvé ou None
        """
        # Chercher dans les champs structurés
        structured_fields = [
            'approved_amount', 'auth_amount', 'amount_approved',
            'authorized_amount', 'balance_used', 'partial_amount'
        ]
        
        for field in structured_fields:
            if field in response:
                try:
                    return float(response[field])
                except (ValueError, TypeError):
                    pass
            
            # Chercher aussi dans les sous-objets courants
            for sub_key in ['transaction', 'auth', 'response', 'data']:
                if isinstance(response.get(sub_key), dict):
                    if field in response[sub_key]:
                        try:
                            return float(response[sub_key][field])
                        except (ValueError, TypeError):
                            pass
        
        # Chercher avec les patterns regex
        response_text = self._get_response_text(response)
        for pattern in self.compiled_amount_patterns:
            match = pattern.search(response_text)
            if match:
                try:
                    amount_str = match.group(1).replace(',', '.')
                    return float(amount_str)
                except (ValueError, IndexError):
                    continue
        
        return None
    
    def _extract_requested_amount(self, response: Dict[str, Any]) -> Optional[float]:
        """Extrait le montant demandé originellement."""
        fields = ['amount', 'requested_amount', 'transaction_amount', 'total_amount']
        
        for field in fields:
            if field in response:
                try:
                    return float(response[field])
                except (ValueError, TypeError):
                    pass
        
        return None
    
    def _extract_remaining_balance(self, response: Dict[str, Any]) -> Optional[float]:
        """Extrait le solde restant si disponible."""
        fields = ['available_balance', 'remaining_balance', 'balance_remaining', 'new_balance']
        
        for field in fields:
            if field in response:
                try:
                    return float(response[field])
                except (ValueError, TypeError):
                    pass
        
        # Chercher avec patterns
        response_text = self._get_response_text(response)
        for pattern in self.compiled_balance_patterns:
            match = pattern.search(response_text)
            if match:
                try:
                    return float(match.group(1).replace(',', '.'))
                except (ValueError, IndexError):
                    continue
        
        return None
    
    def _extract_response_code(self, response: Dict[str, Any]) -> Optional[str]:
        """Extrait le code de réponse."""
        code_fields = ['response_code', 'code', 'result_code', 'auth_code', 'status_code']
        
        for field in code_fields:
            if field in response:
                return str(response[field])
        
        return None
    
    def _get_response_text(self, response: Dict[str, Any]) -> str:
        """Convertit la réponse en texte pour recherche regex."""
        import json
        try:
            return json.dumps(response, default=str)
        except Exception as e:
            logger.warning(f"Failed to JSON serialize response: {e}")
            return str(response)
    
    def analyze_response_type(self, response: Dict[str, Any]) -> ResponseType:
        """
        Analyse le type global de la réponse.
        
        Args:
            response: Réponse de transaction
        
        Returns:
            ResponseType indiquant le résultat
        """
        # Vérifier d'abord l'approbation partielle
        partial_result = self.detect(response)
        if partial_result.detected:
            return ResponseType.PARTIAL
        
        # Codes et textes d'approbation
        approved_indicators = ['approved', 'success', 'accepted', '00', '10']
        declined_indicators = ['declined', 'denied', 'rejected', 'insufficient', '51', '05']
        error_indicators = ['error', 'failed', 'timeout', 'invalid']
        
        response_text = self._get_response_text(response).lower()
        
        # Vérifier dans l'ordre de priorité
        for indicator in error_indicators:
            if indicator in response_text:
                return ResponseType.ERROR
        
        for indicator in declined_indicators:
            if indicator in response_text:
                return ResponseType.DECLINED
        
        for indicator in approved_indicators:
            if indicator in response_text:
                return ResponseType.APPROVED
        
        return ResponseType.UNKNOWN
