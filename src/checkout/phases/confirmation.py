#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Phase Confirmation

Ce module gère la phase de confirmation de commande:
- Détection de la page de confirmation
- Extraction du numéro de commande
- Capture des informations de livraison
- Sauvegarde des preuves (screenshot)
- Notification de succès

NOTE: Les fonctions principales sont encore dans injection_engine.py.
      Ce module sera enrichi progressivement lors de la migration.
"""

import datetime
import re
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field

try:
    from addons_loader import emit_hook
except ImportError:
    def emit_hook(*args, **kwargs):
        pass


@dataclass
class OrderConfirmation:
    """Informations de confirmation de commande."""
    success: bool = False
    order_number: Optional[str] = None
    order_date: Optional[str] = None
    total_amount: Optional[str] = None
    currency: str = "EUR"
    estimated_delivery: Optional[str] = None
    shipping_address: Optional[str] = None
    billing_address: Optional[str] = None
    payment_method: Optional[str] = None
    confirmation_url: Optional[str] = None
    screenshot_path: Optional[str] = None
    raw_text: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit en dictionnaire."""
        return {
            "success": self.success,
            "order_number": self.order_number,
            "order_date": self.order_date,
            "total_amount": self.total_amount,
            "currency": self.currency,
            "estimated_delivery": self.estimated_delivery,
            "shipping_address": self.shipping_address,
            "billing_address": self.billing_address,
            "payment_method": self.payment_method,
            "confirmation_url": self.confirmation_url,
            "screenshot_path": self.screenshot_path,
        }


def detect_confirmation_page(page, config: Dict[str, Any]) -> bool:
    """
    Détecte si on est sur une page de confirmation.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        
    Returns:
        True si c'est une page de confirmation
    """
    # Indicateurs depuis la config
    indicators = config.get("confirmation_indicators", {})
    url_patterns = indicators.get("url_patterns", [
        "/confirmation",
        "/thank-you",
        "/order-complete",
        "/order-received",
        "/success",
        "/merci",
    ])
    text_patterns = indicators.get("text_patterns", [
        "merci pour votre commande",
        "thank you for your order",
        "commande confirmée",
        "order confirmed",
        "votre commande a été",
        "your order has been",
        "numéro de commande",
        "order number",
    ])
    selectors = indicators.get("selectors", [
        ".order-confirmation",
        ".thank-you",
        "[data-testid='confirmation']",
        "#order-confirmation",
    ])
    
    try:
        # Vérifier l'URL
        current_url = page.url.lower()
        for pattern in url_patterns:
            if pattern in current_url:
                return True
        
        # Vérifier le texte de la page
        body_text = page.evaluate("document.body.innerText || ''").lower()
        for pattern in text_patterns:
            if pattern in body_text:
                return True
        
        # Vérifier les sélecteurs
        for selector in selectors:
            if page.locator(selector).count() > 0:
                return True
                
    except Exception:
        pass
    
    return False


def extract_order_number(page, config: Dict[str, Any]) -> Optional[str]:
    """
    Extrait le numéro de commande de la page.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        
    Returns:
        Numéro de commande ou None
    """
    extraction = config.get("order_extraction", {})
    
    # Sélecteurs spécifiques
    selectors = extraction.get("order_number_selectors", [
        "[data-order-number]",
        ".order-number",
        "#order-number",
        ".confirmation-number",
        "[class*='order-id']",
    ])
    
    for selector in selectors:
        try:
            element = page.locator(selector).first
            if element.count() > 0:
                # Attribut data-order-number
                order_num = element.get_attribute("data-order-number")
                if order_num:
                    return order_num
                
                # Texte de l'élément
                text = element.text_content() or ""
                # Nettoyer et extraire le numéro
                cleaned = extract_number_from_text(text)
                if cleaned:
                    return cleaned
        except Exception:
            continue
    
    # Fallback: regex sur le texte de la page
    try:
        body_text = page.evaluate("document.body.innerText || ''")
        
        # Patterns courants
        patterns = extraction.get("order_number_patterns", [
            r"[Nn]uméro\s*(?:de\s*)?commande\s*[:#]?\s*([A-Z0-9-]+)",
            r"[Oo]rder\s*(?:number|#|id)\s*[:#]?\s*([A-Z0-9-]+)",
            r"[Cc]ommande\s*[:#]?\s*([A-Z0-9-]+)",
            r"[Rr]éférence\s*[:#]?\s*([A-Z0-9-]+)",
            r"#\s*([A-Z0-9-]{5,})",
        ])
        
        for pattern in patterns:
            match = re.search(pattern, body_text)
            if match:
                return match.group(1)
                
    except Exception:
        pass
    
    return None


def extract_number_from_text(text: str) -> Optional[str]:
    """
    Extrait un numéro de commande depuis un texte.
    
    Args:
        text: Texte contenant potentiellement un numéro
        
    Returns:
        Le numéro extrait ou None
    """
    text = text.strip()
    
    # Si le texte est déjà un numéro propre
    if re.match(r'^[A-Z0-9-]{5,30}$', text, re.IGNORECASE):
        return text
    
    # Chercher un pattern de numéro
    patterns = [
        r'([A-Z0-9]{2,}-[A-Z0-9-]+)',  # Format avec tirets
        r'#?\s*([A-Z0-9]{6,})',  # Format continu
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1)
    
    return None


def extract_total_amount(page, config: Dict[str, Any]) -> Optional[str]:
    """
    Extrait le montant total de la commande.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        
    Returns:
        Montant formaté ou None
    """
    extraction = config.get("order_extraction", {})
    selectors = extraction.get("total_amount_selectors", [
        ".order-total",
        ".total-amount",
        "[data-total]",
        ".grand-total",
    ])
    
    for selector in selectors:
        try:
            element = page.locator(selector).first
            if element.count() > 0:
                text = element.text_content() or ""
                # Chercher un montant
                match = re.search(r'([\d\s,]+[.,]\d{2})\s*[€$£]?', text)
                if match:
                    return match.group(1).strip()
        except Exception:
            continue
    
    return None


def capture_confirmation(
    page,
    config: Dict[str, Any],
    profile_name: str,
    screenshot_dir: str = None,
    logger=None
) -> OrderConfirmation:
    """
    Capture toutes les informations de confirmation.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        profile_name: Nom du profil pour le screenshot
        screenshot_dir: Dossier pour les screenshots
        logger: Logger optionnel
        
    Returns:
        OrderConfirmation avec toutes les infos
    """
    confirmation = OrderConfirmation()
    
    # Vérifier qu'on est sur une page de confirmation
    if not detect_confirmation_page(page, config):
        if logger:
            logger.write("WARN", "Page de confirmation non détectée", "YELLOW")
        return confirmation
    
    confirmation.success = True
    confirmation.confirmation_url = page.url
    confirmation.order_date = datetime.datetime.now().isoformat()
    
    # Extraire le numéro de commande
    order_number = extract_order_number(page, config)
    if order_number:
        confirmation.order_number = order_number
        if logger:
            logger.write("OK", f"Numéro de commande: {order_number}", "GREEN")
    
    # Extraire le montant
    total = extract_total_amount(page, config)
    if total:
        confirmation.total_amount = total
        if logger:
            logger.write("INFO", f"Montant total: {total}", "CYAN")
    
    # Capturer le texte brut pour référence
    try:
        confirmation.raw_text = page.evaluate("document.body.innerText || ''")[:2000]
    except Exception:
        pass
    
    # Prendre un screenshot
    if screenshot_dir:
        try:
            from pathlib import Path
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshot_path = Path(screenshot_dir) / f"confirmation_{profile_name}_{timestamp}.png"
            screenshot_path.parent.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(screenshot_path), full_page=True)
            confirmation.screenshot_path = str(screenshot_path)
            if logger:
                logger.write("OK", f"Screenshot sauvegardé: {screenshot_path.name}", "GREEN")
        except Exception as e:
            if logger:
                logger.write("WARN", f"Erreur screenshot: {e}", "YELLOW")
    
    # Émettre un événement
    emit_hook("order_confirmed", confirmation=confirmation.to_dict())
    
    return confirmation


def wait_for_confirmation(
    page,
    config: Dict[str, Any],
    timeout_ms: int = 30000,
    logger=None
) -> bool:
    """
    Attend l'apparition de la page de confirmation.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        timeout_ms: Timeout en millisecondes
        logger: Logger optionnel
        
    Returns:
        True si la confirmation est détectée
    """
    import time
    
    start_time = time.time()
    check_interval = 0.5  # Vérifier toutes les 500ms
    
    while (time.time() - start_time) * 1000 < timeout_ms:
        if detect_confirmation_page(page, config):
            if logger:
                logger.write("OK", "Page de confirmation détectée", "GREEN")
            return True
        time.sleep(check_interval)
    
    if logger:
        logger.write("WARN", f"Timeout attente confirmation ({timeout_ms}ms)", "YELLOW")
    return False


def get_confirmation_phase_steps(config: Dict[str, Any]) -> List[str]:
    """
    Récupère les étapes de la phase confirmation.
    
    Args:
        config: Configuration du site
        
    Returns:
        Liste des étapes
    """
    phases = config.get("checkout_phases", {})
    
    # Chercher la phase confirmation
    for phase_name, phase_data in phases.items():
        if phase_data.get("type") == "confirmation" or "confirm" in phase_name.lower():
            return phase_data.get("steps", [])
    
    return []


__all__ = [
    "OrderConfirmation",
    "detect_confirmation_page",
    "extract_order_number",
    "extract_number_from_text",
    "extract_total_amount",
    "capture_confirmation",
    "wait_for_confirmation",
    "get_confirmation_phase_steps",
]
