#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Phase Panier (Cart)

Ce module gère la phase d'ajout au panier:
- Navigation vers les pages produit
- Clic sur le bouton "Ajouter au panier"
- Gestion intelligente du panier (articles existants, suppression, ajout)
- Vérification du tiroir panier
- Navigation vers le checkout

NOTE: Les fonctions principales sont encore dans injection_engine.py.
      Ce module sera enrichi progressivement lors de la migration.
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass

try:
    from addons_loader import emit_hook
except ImportError:
    def emit_hook(*args, **kwargs):
        pass


@dataclass
class CartItem:
    """Représente un article dans le panier."""
    url: str
    handle: str  # Identifiant unique (dernière partie de l'URL)
    quantity: int = 1
    price: Optional[float] = None
    title: Optional[str] = None
    
    @classmethod
    def from_url(cls, url: str, quantity: int = 1) -> "CartItem":
        """Crée un CartItem depuis une URL."""
        clean_url = url.split('?')[0].rstrip('/')
        handle = clean_url.split('/')[-1]
        return cls(url=url, handle=handle, quantity=quantity)


@dataclass
class CartState:
    """État du panier à un instant donné."""
    items: List[CartItem]
    total_count: int
    is_empty: bool
    
    @property
    def handles(self) -> set:
        """Retourne les handles des articles."""
        return {item.handle for item in self.items}


def get_cart_phase_info(config: Dict[str, Any]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Extrait les informations de la phase panier depuis la config.
    
    Args:
        config: Configuration du site
        
    Returns:
        Tuple (cart_phase_name, add_to_cart_step, proceed_to_checkout_step)
    """
    phases = config.get("checkout_phases", {})
    
    # Chercher la phase panier
    for phase_name, phase_data in phases.items():
        if phase_data.get("type") == "cart" or "cart" in phase_name.lower():
            steps = phase_data.get("steps", [])
            add_to_cart = None
            proceed_checkout = None
            
            for step in steps:
                step_lower = step.lower()
                if "add_to_cart" in step_lower or "ajouter" in step_lower:
                    add_to_cart = step
                elif "checkout" in step_lower or "proceed" in step_lower:
                    proceed_checkout = step
            
            return (phase_name, add_to_cart, proceed_checkout)
    
    # Fallback: chercher dans les sélecteurs
    selectors = config.get("selectors", {})
    add_to_cart_step = None
    proceed_checkout_step = None
    
    for key in selectors:
        key_lower = key.lower()
        if "add_to_cart" in key_lower and not add_to_cart_step:
            add_to_cart_step = key
        elif ("proceed" in key_lower or "checkout" in key_lower) and not proceed_checkout_step:
            proceed_checkout_step = key
    
    if add_to_cart_step:
        return ("cart", add_to_cart_step, proceed_checkout_step)
    
    return (None, None, None)


def should_skip_cart_phase(
    phase: str,
    cart_phase_name: Optional[str],
    urls_count: int,
    cart_already_handled: bool
) -> bool:
    """
    Détermine si la phase panier doit être sautée.
    
    Args:
        phase: Nom de la phase actuelle
        cart_phase_name: Nom de la phase panier dans la config
        urls_count: Nombre d'URLs à traiter
        cart_already_handled: Si le panier a déjà été géré
        
    Returns:
        True si la phase doit être sautée
    """
    if not cart_phase_name or phase != cart_phase_name:
        return False
    
    # Si on a géré le panier via smart_cart, skip
    if cart_already_handled:
        return True
    
    return False


def analyze_cart_state(
    page,
    config: Dict[str, Any],
    logger=None
) -> CartState:
    """
    Analyse l'état actuel du panier.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        logger: Logger optionnel
        
    Returns:
        CartState avec les articles présents
    """
    cart_config = config.get("execution_settings", {}).get("cart_verification", {})
    item_container = cart_config.get("cart_item_container_selector", ".cart-item, .line-item, tr")
    item_link = cart_config.get("cart_item_link_selector", "a[href*='/products/']")
    
    items = []
    
    try:
        all_rows = page.locator(item_container)
        cart_items = all_rows.filter(has=page.locator(item_link)) if item_link else all_rows
        item_count = cart_items.count()
        
        for i in range(item_count):
            link_element = cart_items.nth(i).locator(item_link)
            if link_element.count() > 0:
                href = link_element.first.get_attribute('href')
                if href:
                    # Nettoyer l'URL
                    if href.startswith('/'):
                        # URL relative - on ne connaît pas le domaine ici
                        full_href = href
                    else:
                        full_href = href
                    
                    items.append(CartItem.from_url(full_href))
        
        if logger and items:
            logger.write("INFO", f"Panier: {len(items)} article(s) détecté(s)", "CYAN")
            
    except Exception as e:
        if logger:
            logger.write("WARN", f"Erreur analyse panier: {e}", "YELLOW")
    
    return CartState(
        items=items,
        total_count=len(items),
        is_empty=len(items) == 0
    )


def compute_cart_diff(
    current_state: CartState,
    desired_urls: List[str]
) -> Tuple[set, set, set]:
    """
    Calcule la différence entre l'état actuel et l'état désiré.
    
    Args:
        current_state: État actuel du panier
        desired_urls: URLs des produits désirés
        
    Returns:
        Tuple (handles_to_keep, handles_to_add, handles_to_remove)
    """
    desired_handles = {
        url.split('?')[0].rstrip('/').split('/')[-1]
        for url in desired_urls
    }
    
    current_handles = current_state.handles
    
    to_keep = desired_handles & current_handles
    to_add = desired_handles - current_handles
    to_remove = current_handles - desired_handles
    
    return (to_keep, to_add, to_remove)


def wait_for_cart_drawer(
    page,
    config: Dict[str, Any],
    timeout_ms: int = 6000,
    logger=None
) -> bool:
    """
    Attend l'apparition du tiroir panier après ajout.
    
    Args:
        page: Page Playwright
        config: Configuration du site
        timeout_ms: Timeout en millisecondes
        logger: Logger optionnel
        
    Returns:
        True si le tiroir est apparu
    """
    cart_config = config.get("execution_settings", {}).get("cart_verification", {})
    drawer_sel = cart_config.get("cart_drawer_selector")
    
    if not drawer_sel:
        return True  # Pas de vérification si pas de sélecteur
    
    selectors = [drawer_sel] if isinstance(drawer_sel, str) else list(drawer_sel)
    
    for selector in selectors:
        try:
            page.wait_for_selector(selector, state="visible", timeout=timeout_ms)
            if logger:
                logger.write("OK", "Tiroir panier détecté", "GREEN")
            return True
        except Exception:
            continue
    
    if logger:
        logger.write("WARN", "Tiroir panier non détecté", "YELLOW")
    return False


__all__ = [
    "CartItem",
    "CartState",
    "get_cart_phase_info",
    "should_skip_cart_phase",
    "analyze_cart_state",
    "compute_cart_diff",
    "wait_for_cart_drawer",
]
