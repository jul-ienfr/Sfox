#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Codes promo / coupon (section 40).

Le core (injection_engine) gère déjà le step apply_promo_code : lorsque la phase
contient ce step et que le profil a une valeur identity.promo_code, le moteur
remplit le champ promo_code_input, clique sur promo_code_apply_button, avec
sélecteurs effectifs (selector_mobile / selector_alt_mobile) en mode mobile.

Cet add-on documente la convention (steps, selectors, profil) et peut étendre
la config (config_loaded) ou des steps optionnels (validate_promo, remove_promo).
"""


def _on_config_loaded(config=None, **kwargs):
    """Optionnel : merger des sélecteurs promo par site ou des steps optionnels."""
    if not config:
        return
    # Le core exécute déjà apply_promo_code avec promo_code_input et promo_code_apply_button.
    # Ici on pourrait ajouter execution_settings.promo_skip_if_not_found ou
    # des overrides de sélecteurs par domaine.
    pass


def register(register_hook):
    register_hook("config_loaded", _on_config_loaded)
