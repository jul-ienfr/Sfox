#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Cookie Consent (section 37) : bannières cookies / consentement GDPR.

La détection et la génération du step accept_cookies en phase 1 sont gérées par le core
(auto_to_site_config) : lors de la conversion session → site_config, un clic sur une bannière
cookies est détecté (sélecteurs ou textes courants) et généré comme step "accept_cookies"
avec skip_if_not_found. Les patterns sont dans data/platform_templates.json (generic.cookie_consent_selectors).

Cet add-on documente la prise en charge et peut étendre la config (ex. liste de sélecteurs
supplémentaires par site) si besoin. Hooks : config_loaded (pour cohérence avec le core).
"""


def _on_config_loaded(config=None, **kwargs):
    """Optionnel : enrichir la config avec des sélecteurs cookies par site (non utilisé par défaut)."""
    if not config:
        return
    # Le core exécute déjà les steps de injection_phases ; accept_cookies est un step comme les autres.
    # Ici on pourrait merger execution_settings.cookie_consent_selectors depuis un fichier addon.
    pass


def register(register_hook):
    register_hook("config_loaded", _on_config_loaded)
