#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Connectivity & Proxy Module (P4 items #36, #37)
- #36 : Rotation de proxy en cas de blocage
- #37 : Pre-check de connectivite avant checkout
"""

import socket
import time
import logging
import urllib.request
from urllib.parse import urlparse
from typing import Dict, Any, Optional, List

_logger = logging.getLogger("checkout.connectivity")


# ─────────────────────────────────────────────────────────
# #37 - Pre-check connectivity
# ─────────────────────────────────────────────────────────

def pre_check_connectivity(site_url: str, proxy: Optional[Dict] = None, timeout: int = 10, logger=None) -> Dict[str, bool]:
    """Verifie la connectivite avant de lancer le checkout.

    Args:
        site_url: URL du site cible.
        proxy: Config proxy optionnelle {"server": "...", "username": "...", "password": "..."}.
        timeout: Timeout en secondes.
        logger: Logger optionnel.

    Returns:
        Dict {dns: bool, site: bool, proxy: bool}.
    """
    checks = {"dns": False, "site": False, "proxy": True}

    # 1. Resolution DNS
    hostname = urlparse(site_url).netloc
    if ":" in hostname:
        hostname = hostname.split(":")[0]
    try:
        socket.getaddrinfo(hostname, 443, socket.AF_INET, socket.SOCK_STREAM)
        checks["dns"] = True
    except socket.gaierror:
        if logger:
            logger.write("CHECK", f"DNS: impossible de resoudre {hostname}", "RED")
        return checks

    # 2. Connectivite site (HEAD request)
    try:
        req = urllib.request.Request(site_url, method="HEAD")
        req.add_header("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36")
        opener = urllib.request.build_opener()
        if proxy and proxy.get("server"):
            handler = urllib.request.ProxyHandler({"https": proxy["server"], "http": proxy["server"]})
            opener = urllib.request.build_opener(handler)
        response = opener.open(req, timeout=timeout)
        checks["site"] = response.status < 400
        if not checks["site"] and logger:
            logger.write("CHECK", f"Site: HTTP {response.status}", "YELLOW")
    except Exception as e:
        if logger:
            logger.write("CHECK", f"Site: {str(e)[:60]}", "RED")
        # Si proxy et echec, c'est peut-etre le proxy
        if proxy:
            checks["proxy"] = False

    if logger:
        status = "OK" if all(checks.values()) else "WARN"
        color = "GREEN" if all(checks.values()) else "YELLOW"
        logger.write("CHECK", f"Connectivite: DNS={checks['dns']}, Site={checks['site']}, Proxy={checks['proxy']}", color)

    return checks


# ─────────────────────────────────────────────────────────
# #36 - Proxy rotation
# ─────────────────────────────────────────────────────────

class ProxyRotator:
    """Gere la rotation de proxy en cas de blocage."""

    def __init__(self, proxy_list: List[Dict], max_rotations: int = 3):
        """
        Args:
            proxy_list: Liste de {"server": "...", "username": "...", "password": "..."}.
            max_rotations: Nombre max de rotations.
        """
        self.proxies = proxy_list or []
        self.current_index = 0
        self.rotations = 0
        self.max_rotations = max_rotations
        self._blocked_indices: set = set()

    def get_current(self) -> Optional[Dict]:
        """Retourne le proxy courant."""
        if not self.proxies:
            return None
        return self.proxies[self.current_index % len(self.proxies)]

    def rotate(self, reason: str = "", logger=None) -> Optional[Dict]:
        """Passe au proxy suivant.

        Args:
            reason: Raison de la rotation.
            logger: Logger optionnel.

        Returns:
            Nouveau proxy ou None si max atteint.
        """
        if self.rotations >= self.max_rotations:
            if logger:
                logger.write("PROXY", f"Max rotations ({self.max_rotations}) atteint", "RED")
            return None

        self._blocked_indices.add(self.current_index)
        self.current_index += 1
        self.rotations += 1

        # Sauter les proxies deja bloques
        attempts = 0
        while self.current_index % len(self.proxies) in self._blocked_indices and attempts < len(self.proxies):
            self.current_index += 1
            attempts += 1

        proxy = self.get_current()
        if proxy and logger:
            server = proxy.get("server", "")[:30]
            logger.write("PROXY", f"Rotation #{self.rotations}: {server}... ({reason})", "YELLOW")

        return proxy

    def should_rotate(self, status_code: int) -> bool:
        """Determine si une rotation est necessaire selon le code HTTP.

        Args:
            status_code: Code HTTP recu.

        Returns:
            True si rotation recommandee.
        """
        return status_code in (403, 429, 407) and len(self.proxies) > 1

    @property
    def has_proxies(self) -> bool:
        return len(self.proxies) > 1

    @property
    def can_rotate(self) -> bool:
        return self.rotations < self.max_rotations and len(self.proxies) > 1
