#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Mobile (section 39) : sélecteurs alternatifs pour le mode mobile.

Le core (injection_engine) utilise déjà _is_mobile (profil device_type mobile)
pour tap au lieu de click et paramètres typing mobile. En section 39, lorsqu’un
profil mobile est actif, le moteur utilise pour chaque step les champs
selector_mobile et selector_alt_mobile s’ils sont présents dans la config du
sélecteur (sinon selector et selector_alt).

Cet add-on documente la convention et peut enrichir la config (config_loaded)
avec des sélecteurs mobile par site ou depuis un fichier externe.
"""


def _on_config_loaded(config=None, **kwargs):
    """Optionnel : merger des selector_mobile / selector_alt_mobile depuis un fichier ou une clé dédiée."""
    if not config:
        return
    # Le core applique déjà selector_mobile / selector_alt_mobile dans injection_engine.
    # Ici on pourrait merger config["selectors"] avec des overrides mobile depuis
    # execution_settings.selectors_mobile_overrides ou un fichier addon-mobile par site.
    pass


def register(register_hook):
    register_hook("config_loaded", _on_config_loaded)
