#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Memory Management Module (P3 item #47)
Gestion memoire inter-phases pour eviter les fuites.
"""

import gc
import os
import sys
import logging
from typing import Optional

_logger = logging.getLogger("checkout.memory")


class MemoryManager:
    """Gere la memoire entre les phases du checkout.

    Seuils configurables pour warning et critical.
    Appelle gc.collect() entre les phases et verifie la RSS.
    """

    def __init__(self, warning_mb: int = 512, critical_mb: int = 1024):
        self.warning_mb = warning_mb
        self.critical_mb = critical_mb
        self._initial_rss: Optional[int] = None
        self._last_rss: int = 0
        self._collections: int = 0

    def _get_rss_mb(self) -> int:
        """Retourne la RSS (Resident Set Size) en MB.

        Utilise /proc/self/status sur Linux, psutil ou fallback.
        """
        # Linux: lire /proc/self/status
        try:
            with open("/proc/self/status", "r") as f:
                for line in f:
                    if line.startswith("VmRSS:"):
                        # VmRSS est en kB
                        return int(line.split()[1]) // 1024
        except (FileNotFoundError, ValueError):
            pass

        # Windows: ctypes
        if sys.platform == "win32":
            try:
                import ctypes
                from ctypes import wintypes
                kernel32 = ctypes.windll.kernel32
                process = kernel32.GetCurrentProcess()

                class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                    _fields_ = [
                        ("cb", wintypes.DWORD),
                        ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t),
                    ]

                counters = PROCESS_MEMORY_COUNTERS()
                counters.cb = ctypes.sizeof(counters)
                psapi = ctypes.windll.psapi
                if psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
                    return counters.WorkingSetSize // (1024 * 1024)
            except Exception:
                pass

        return 0

    def collect_between_phases(self, phase_name: str = "", logger=None) -> dict:
        """Execute un gc.collect() et verifie la memoire.

        Args:
            phase_name: Nom de la phase pour le log.
            logger: Logger optionnel.

        Returns:
            Dict avec rss_mb, collected, status.
        """
        # GC
        collected = gc.collect()
        self._collections += 1

        rss = self._get_rss_mb()
        if self._initial_rss is None:
            self._initial_rss = rss
        self._last_rss = rss

        status = "ok"
        if rss >= self.critical_mb:
            status = "critical"
            if logger:
                logger.write("MEM", f"CRITICAL: {rss}MB RSS (seuil={self.critical_mb}MB) apres {phase_name}", "RED")
        elif rss >= self.warning_mb:
            status = "warning"
            if logger:
                logger.write("MEM", f"Warning: {rss}MB RSS (seuil={self.warning_mb}MB) apres {phase_name}", "YELLOW")

        return {
            "rss_mb": rss,
            "collected": collected,
            "status": status,
            "delta_mb": rss - (self._initial_rss or 0),
        }

    @property
    def should_restart(self) -> bool:
        """True si la memoire depasse le seuil critique."""
        return self._last_rss >= self.critical_mb

    def get_summary(self) -> dict:
        """Resume de l'utilisation memoire."""
        return {
            "initial_rss_mb": self._initial_rss or 0,
            "current_rss_mb": self._last_rss,
            "delta_mb": self._last_rss - (self._initial_rss or 0),
            "gc_collections": self._collections,
        }
