#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Exceptions personnalisées pour le système checkout.
Permet une gestion d'erreurs plus précise et un meilleur débogage.
"""

from typing import Optional, Any, Dict


# ========== EXCEPTIONS DE BASE ==========

class CheckoutError(Exception):
    """Exception de base pour toutes les erreurs de checkout."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        self.message = message
        self.details = details or {}
        super().__init__(self.message)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convertit l'exception en dictionnaire pour logging."""
        return {
            "type": self.__class__.__name__,
            "message": self.message,
            "details": self.details
        }


# ========== EXCEPTIONS D'INJECTION ==========

class InjectionError(CheckoutError):
    """Erreur lors de l'injection de données."""
    pass


class SelectorNotFound(InjectionError):
    """Sélecteur CSS non trouvé sur la page."""
    
    def __init__(self, selector: str, phase: Optional[str] = None):
        self.selector = selector
        self.phase = phase
        super().__init__(
            f"Sélecteur non trouvé: {selector}",
            {"selector": selector, "phase": phase}
        )


class ElementNotVisible(InjectionError):
    """Élément trouvé mais non visible/interactif."""
    
    def __init__(self, selector: str, reason: Optional[str] = None):
        self.selector = selector
        self.reason = reason
        super().__init__(
            f"Élément non visible: {selector}" + (f" ({reason})" if reason else ""),
            {"selector": selector, "reason": reason}
        )


class ElementNotInteractable(InjectionError):
    """Élément trouvé mais non interactif (bloqué, disabled, etc.)."""
    
    def __init__(self, selector: str, reason: Optional[str] = None):
        self.selector = selector
        self.reason = reason
        super().__init__(
            f"Élément non interactif: {selector}",
            {"selector": selector, "reason": reason}
        )


class CheckoutTimeoutError(InjectionError):
    """Timeout lors de l'attente d'un élément ou d'une action.
    
    Note: Renommé de TimeoutError pour éviter de masquer la classe built-in Python.
    L'alias TimeoutError est maintenu en fin de fichier pour rétro-compatibilité.
    """
    
    def __init__(self, selector: str, timeout_ms: int, action: str = "wait"):
        self.selector = selector
        self.timeout_ms = timeout_ms
        self.action = action
        super().__init__(
            f"Timeout {action}: {selector} ({timeout_ms}ms)",
            {"selector": selector, "timeout_ms": timeout_ms, "action": action}
        )


class IframeNotFoundError(InjectionError):
    """Iframe attendu non trouvé."""
    
    def __init__(self, iframe_selector: Optional[str] = None):
        self.iframe_selector = iframe_selector
        super().__init__(
            f"Iframe non trouvé: {iframe_selector}" if iframe_selector else "Iframe non trouvé",
            {"iframe_selector": iframe_selector}
        )


class DropdownError(InjectionError):
    """Erreur lors de la manipulation d'un dropdown."""
    
    def __init__(self, dropdown_type: str, value: Optional[str] = None, reason: Optional[str] = None):
        self.dropdown_type = dropdown_type
        self.value = value
        self.reason = reason
        super().__init__(
            f"Erreur dropdown {dropdown_type}" + (f" pour {value}" if value else ""),
            {"dropdown_type": dropdown_type, "value": value, "reason": reason}
        )


# ========== EXCEPTIONS DE CONFIGURATION ==========

class ConfigurationError(CheckoutError):
    """Erreur dans la configuration."""
    pass


class InvalidConfigError(ConfigurationError):
    """Configuration invalide."""
    
    def __init__(self, config_file: str, reason: str):
        self.config_file = config_file
        self.reason = reason
        super().__init__(
            f"Configuration invalide: {config_file} - {reason}",
            {"config_file": config_file, "reason": reason}
        )


class MissingConfigError(ConfigurationError):
    """Configuration manquante."""
    
    def __init__(self, key: str, config_file: Optional[str] = None):
        self.key = key
        self.config_file = config_file
        super().__init__(
            f"Configuration manquante: {key}" + (f" dans {config_file}" if config_file else ""),
            {"key": key, "config_file": config_file}
        )


# ========== EXCEPTIONS DE RÉSEAU/NAVIGATEUR ==========

class NetworkError(CheckoutError):
    """Erreur réseau ou de connexion."""
    pass


class PageLoadError(NetworkError):
    """Erreur lors du chargement d'une page."""
    
    def __init__(self, url: str, status: Optional[str] = None):
        self.url = url
        self.status = status
        super().__init__(
            f"Erreur chargement page: {url}" + (f" ({status})" if status else ""),
            {"url": url, "status": status}
        )


class NavigationError(NetworkError):
    """Erreur lors de la navigation."""
    
    def __init__(self, from_url: str, to_url: str, reason: Optional[str] = None):
        self.from_url = from_url
        self.to_url = to_url
        self.reason = reason
        super().__init__(
            f"Erreur navigation {from_url} -> {to_url}",
            {"from_url": from_url, "to_url": to_url, "reason": reason}
        )


# ========== EXCEPTIONS DE CAPTCHA ==========

class CaptchaError(CheckoutError):
    """Erreur liée au captcha."""
    pass


class CaptchaSolverError(CaptchaError):
    """Erreur lors de la résolution d'un captcha."""
    
    def __init__(self, captcha_type: str, reason: str):
        self.captcha_type = captcha_type
        self.reason = reason
        super().__init__(
            f"Erreur résolution captcha {captcha_type}: {reason}",
            {"captcha_type": captcha_type, "reason": reason}
        )


class CaptchaNotFoundError(CaptchaError):
    """Captcha attendu non trouvé."""
    
    def __init__(self, expected_type: str):
        self.expected_type = expected_type
        super().__init__(
            f"Captcha {expected_type} non trouvé",
            {"expected_type": expected_type}
        )


# ========== FONCTIONS UTILITAIRES ==========

def is_retriable_error(error: Exception) -> bool:
    """
    Détermine si une erreur est réessayable.
    
    Args:
        error: L'exception à vérifier
        
    Returns:
        True si l'erreur peut être réessayée
    """
    # Les erreurs de timeout sont réessayables
    if isinstance(error, CheckoutTimeoutError):
        return True
    
    # Les erreurs réseau peuvent être réessayées
    if isinstance(error, NetworkError):
        return True
    
    # Les éléments pas encore visibles peuvent être réessayés
    if isinstance(error, ElementNotVisible):
        return True
    
    return False


def get_error_category(error: Exception) -> str:
    """
    Retourne la catégorie d'une erreur pour le logging.
    
    Args:
        error: L'exception à catégoriser
        
    Returns:
        Chaîne représentant la catégorie
    """
    if isinstance(error, InjectionError):
        return "injection"
    elif isinstance(error, ConfigurationError):
        return "configuration"
    elif isinstance(error, NetworkError):
        return "network"
    elif isinstance(error, CaptchaError):
        return "captcha"
    else:
        return "unknown"


# ========== ALIAS POUR RÉTRO-COMPATIBILITÉ ==========

# Alias pour compatibilité avec l'ancien code utilisant des strings
ErrorCodes = {
    "SELECTOR_NOT_FOUND": SelectorNotFound,
    "ELEMENT_NOT_VISIBLE": ElementNotVisible,
    "TIMEOUT": CheckoutTimeoutError,
    "IFRAME_NOT_FOUND": IframeNotFoundError,
    "DROPDOWN_ERROR": DropdownError,
    "CONFIG_ERROR": ConfigurationError,
    "NETWORK_ERROR": NetworkError,
    "CAPTCHA_ERROR": CaptchaError,
}

# Alias pour rétro-compatibilité : TimeoutError -> CheckoutTimeoutError
# Attention : ceci masque le built-in Python TimeoutError dans ce module
# Le code devrait utiliser CheckoutTimeoutError ou importer comme:
#   from core.exceptions import CheckoutTimeoutError as TimeoutError
TimeoutError = CheckoutTimeoutError
