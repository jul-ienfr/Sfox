#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Add-on Autocomplete (section 38) : champs avec autocomplete navigateur.

La détection et le marquage autocomplete_aware sont gérés par le core :
- auto_to_site_config : lors de la génération, les champs listés dans
  data/platform_templates.json (generic.autocomplete_fields) reçoivent
  autocomplete_aware: true.
- injection_engine : pour ces champs, l'attente après fill est prolongée
  (wait_after_fill_min_autocomplete / wait_after_fill_max_autocomplete, défaut 0.6–1.2 s)
  pour laisser le temps au dropdown d’adresse/ville/etc. de s’afficher.

Cet add-on documente la prise en charge et peut enrichir la config
(config_loaded) avec des champs supplémentaires ou des paramètres typing.
"""


def _on_config_loaded(config=None, **kwargs):
    """Optionnel : enrichir typing_behavior avec des paramètres autocomplete par site."""
    if not config:
        return
    # Le core applique déjà autocomplete_aware depuis platform_templates.
    # Ici on pourrait merger execution_settings.typing_behavior avec
    # wait_after_fill_min_autocomplete / wait_after_fill_max_autocomplete par site.
    pass


def register(register_hook):
    register_hook("config_loaded", _on_config_loaded)
