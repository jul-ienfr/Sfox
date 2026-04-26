#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Phase Paiement

Ce module gère la phase de paiement:
- Sélection de la méthode de paiement (CB, PayPal, etc.)
- Remplissage des informations de carte
- Gestion des iframes de paiement (Stripe, Payline, Mollie)
- Validation 3D Secure
- Gestion du mode test

NOTE: Les fonctions principales sont encore dans injection_engine.py.
      Ce module sera enrichi progressivement lors de la migration.
"""

from typing import Any, Callable, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

try:
    from addons_loader import emit_hook
except ImportError:
    def emit_hook(*args, **kwargs):
        pass


class PaymentMethod(Enum):
    """Types de méthodes de paiement supportées."""
    CARD = "card"
    PAYPAL = "paypal"
    APPLE_PAY = "apple_pay"
    GOOGLE_PAY = "google_pay"
    SHOP_PAY = "shop_pay"
    KLARNA = "klarna"
    AFTERPAY = "afterpay"
    SEPA = "sepa"
    BANK_TRANSFER = "bank_transfer"
    OTHER = "other"


class PaymentProvider(Enum):
    """Fournisseurs de paiement (pour les iframes)."""
    STRIPE = "stripe"
    PAYLINE = "payline"
    MOLLIE = "mollie"
    PAYTR = "paytr"
    ADYEN = "adyen"
    BRAINTREE = "braintree"
    CHECKOUT_COM = "checkout_com"
    NATIVE = "native"  # Formulaire natif sans iframe


@dataclass
class CardInfo:
    """Informations de carte bancaire."""
    number: str
    expiry: str  # Format MM/YY ou MM/YYYY
    cvv: str
    holder_name: str = ""
    
    @property
    def expiry_month(self) -> str:
        """Retourne le mois d'expiration."""
        parts = self.expiry.replace('/', ' ').replace('-', ' ').split()
        return parts[0] if parts else ""
    
    @property
    def expiry_year(self) -> str:
        """Retourne l'année d'expiration (2 ou 4 chiffres)."""
        parts = self.expiry.replace('/', ' ').replace('-', ' ').split()
        return parts[1] if len(parts) > 1 else ""
    
    @property
    def expiry_year_full(self) -> str:
        """Retourne l'année complète (4 chiffres)."""
        year = self.expiry_year
        if len(year) == 2:
            return f"20{year}"
        return year
    
    @property
    def number_clean(self) -> str:
        """Retourne le numéro sans espaces."""
        return ''.join(c for c in self.number if c.isdigit())
    
    def validate(self) -> Tuple[bool, Optional[str]]:
        """Valide les informations de carte."""
        # Vérifier le numéro
        if len(self.number_clean) < 13 or len(self.number_clean) > 19:
            return (False, "Numéro de carte invalide")
        
        # Vérifier l'expiration
        if not self.expiry_month or not self.expiry_year:
            return (False, "Date d'expiration invalide")
        
        try:
            month = int(self.expiry_month)
            if month < 1 or month > 12:
                return (False, "Mois d'expiration invalide")
        except ValueError:
            return (False, "Mois d'expiration invalide")
        
        # Vérifier le CVV
        if len(self.cvv) < 3 or len(self.cvv) > 4:
            return (False, "CVV invalide")
        
        return (True, None)


@dataclass
class PaymentContext:
    """Contexte pour l'exécution de la phase paiement."""
    card_info: CardInfo
    method: PaymentMethod = PaymentMethod.CARD
    provider: PaymentProvider = PaymentProvider.NATIVE
    test_mode: bool = False
    iframe_selector: str = ""
    steps: List[str] = field(default_factory=list)


def detect_payment_provider(page, config: Dict[str, Any]) -> PaymentProvider:
    """
    Détecte le fournisseur de paiement depuis la page.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        
    Returns:
        Le fournisseur de paiement détecté
    """
    # D'abord vérifier la config
    provider_name = config.get("payment_provider", "").lower()
    if provider_name:
        try:
            return PaymentProvider(provider_name)
        except ValueError:
            pass
    
    # Sinon détecter depuis la page
    try:
        # Stripe
        if page.locator("iframe[name*='stripe'], iframe[src*='stripe']").count() > 0:
            return PaymentProvider.STRIPE
        
        # Payline
        if page.locator("iframe[src*='payline']").count() > 0:
            return PaymentProvider.PAYLINE
        
        # Mollie
        if page.locator("iframe[src*='mollie']").count() > 0:
            return PaymentProvider.MOLLIE
        
        # PayTR
        if page.locator("iframe[src*='paytr']").count() > 0:
            return PaymentProvider.PAYTR
        
        # Adyen
        if page.locator("[class*='adyen'], iframe[src*='adyen']").count() > 0:
            return PaymentProvider.ADYEN
        
    except Exception:
        pass
    
    return PaymentProvider.NATIVE


def get_payment_iframe_selector(provider: PaymentProvider, config: Dict[str, Any]) -> str:
    """
    Retourne le sélecteur d'iframe pour le fournisseur.
    
    Args:
        provider: Fournisseur de paiement
        config: Configuration du site
        
    Returns:
        Sélecteur CSS de l'iframe
    """
    # Vérifier la config d'abord
    custom_selector = config.get("payment_iframe_selector")
    if custom_selector:
        return custom_selector
    
    # Sélecteurs par défaut
    default_selectors = {
        PaymentProvider.STRIPE: "iframe[name*='__privateStripeFrame'], iframe[title*='Secure card number input']",
        PaymentProvider.PAYLINE: "iframe[name='paymentFrame'], iframe[src*='payline']",
        PaymentProvider.MOLLIE: "iframe[src*='mollie']",
        PaymentProvider.PAYTR: "iframe[name*='paytr'], iframe[src*='paytr']",
        PaymentProvider.ADYEN: "iframe[class*='adyen'], iframe[title*='adyen']",
        PaymentProvider.BRAINTREE: "iframe[id*='braintree']",
    }
    
    return default_selectors.get(provider, "")


def get_payment_method_for_phase(config: Dict[str, Any], phase: str) -> Optional[Dict[str, Any]]:
    """
    Récupère la configuration de méthode de paiement pour une phase.
    
    Args:
        config: Configuration du site
        phase: Nom de la phase
        
    Returns:
        Configuration de la méthode de paiement ou None
    """
    payment_methods = config.get("payment_methods", {})
    preference = config.get("settings", {}).get("payment_method_preference", "card")
    
    # Vérifier si c'est une phase de paiement
    phases = config.get("checkout_phases", {})
    phase_data = phases.get(phase, {})
    
    if phase_data.get("type") != "payment" and "payment" not in phase.lower():
        return None
    
    # Retourner la méthode préférée
    return payment_methods.get(preference)


def prepare_card_fields(
    card_info: CardInfo,
    provider: PaymentProvider,
    config: Dict[str, Any]
) -> Dict[str, str]:
    """
    Prépare les valeurs des champs carte selon le fournisseur.
    
    Args:
        card_info: Informations de carte
        provider: Fournisseur de paiement
        config: Configuration du site
        
    Returns:
        Dict avec les valeurs formatées par champ
    """
    fields = {
        "card_number": card_info.number_clean,
        "card_expiry": card_info.expiry,
        "card_expiry_month": card_info.expiry_month,
        "card_expiry_year": card_info.expiry_year,
        "card_expiry_year_full": card_info.expiry_year_full,
        "card_cvv": card_info.cvv,
        "cvv": card_info.cvv,
        "card_name": card_info.holder_name,
    }
    
    # Formatage spécifique par fournisseur
    if provider == PaymentProvider.STRIPE:
        # Stripe attend parfois l'expiration dans un seul champ
        fields["card_expiry"] = f"{card_info.expiry_month}/{card_info.expiry_year}"
    
    elif provider == PaymentProvider.PAYLINE:
        # Payline attend l'année sur 4 chiffres
        fields["card_expiry_year"] = card_info.expiry_year_full
    
    return fields


def should_stop_for_test_mode(
    test_mode: bool,
    phase: str,
    step: str,
    config: Dict[str, Any]
) -> bool:
    """
    Détermine si le checkout doit s'arrêter en mode test.
    
    Args:
        test_mode: Si le mode test est activé
        phase: Phase actuelle
        step: Étape actuelle
        config: Configuration du site
        
    Returns:
        True si on doit s'arrêter
    """
    if not test_mode:
        return False
    
    # Étapes de validation finale
    final_steps = config.get("test_mode_stop_steps", [
        "confirm_order",
        "place_order",
        "submit_payment",
        "validate_payment",
        "pay_now",
        "complete_order",
    ])
    
    step_lower = step.lower()
    for final_step in final_steps:
        if final_step in step_lower:
            return True
    
    return False


def wait_for_payment_iframe(
    page,
    provider: PaymentProvider,
    config: Dict[str, Any],
    timeout_ms: int = 15000,
    logger=None
) -> bool:
    """
    Attend que l'iframe de paiement soit chargée.
    
    Args:
        page: Page Playwright
        provider: Fournisseur de paiement
        config: Configuration du site
        timeout_ms: Timeout en millisecondes
        logger: Logger optionnel
        
    Returns:
        True si l'iframe est prête
    """
    if provider == PaymentProvider.NATIVE:
        return True  # Pas d'iframe
    
    iframe_selector = get_payment_iframe_selector(provider, config)
    if not iframe_selector:
        if logger:
            logger.write("WARN", f"Pas de sélecteur iframe pour {provider.value}", "YELLOW")
        return True
    
    try:
        page.wait_for_selector(iframe_selector, state="attached", timeout=timeout_ms)
        if logger:
            logger.write("OK", f"Iframe {provider.value} détectée", "GREEN")
        return True
    except Exception as e:
        if logger:
            logger.write("ERR", f"Timeout iframe {provider.value}: {e}", "RED")
        return False


def get_3ds_handler(provider: PaymentProvider) -> Optional[Callable]:
    """
    Retourne le handler pour la validation 3D Secure.
    
    Args:
        provider: Fournisseur de paiement
        
    Returns:
        Fonction de gestion 3DS ou None
    """
    # TODO: Implémenter les handlers 3DS spécifiques
    # Pour l'instant, retourner None (gestion manuelle)
    return None


__all__ = [
    "PaymentMethod",
    "PaymentProvider",
    "CardInfo",
    "PaymentContext",
    "detect_payment_provider",
    "get_payment_iframe_selector",
    "get_payment_method_for_phase",
    "prepare_card_fields",
    "should_stop_for_test_mode",
    "wait_for_payment_iframe",
    "get_3ds_handler",
]
