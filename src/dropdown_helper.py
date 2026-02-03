#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dropdown_helper.py - Gestion des listes déroulantes complexes (Radix UI / Shadcn).

Contient handle_complex_dropdown() pour les listes déroulantes interactives.
La création de profils se fait via profile_manager.py (menu du launcher).
"""

import sys
Je voudrais savoir, est-ce qu'il serait possible de créer un navigateur anti-détect sur la base de Camufox, en fait avoir toutes les mêmes options, toutes les mêmes fonctionnalités que Camufox. Donc il faut que tu regardes la documentation de Camufox. mais ce navigateur moi je voudrais qu'il soit sous Chrome à la place de Camufox qui est basé sur Firefox à la basefrom typing import Any, Optional

# Cache des timeouts globaux depuis settings.json
_dropdown_timeouts_cache: Optional[dict] = None

def _get_dropdown_timeout(key: str, default: Any) -> Any:
    """Récupère un timeout depuis le profil de vitesse actif dans settings.json."""
    global _dropdown_timeouts_cache
    if _dropdown_timeouts_cache is None:
        try:
            from config_loader import get_settings
            settings = get_settings()
            active_profile = settings.get("active_speed_profile", "rapide")
            profiles = settings.get("speed_profiles", {})
            _dropdown_timeouts_cache = profiles.get(active_profile, {}).get("timeouts", {})
        except Exception:
            _dropdown_timeouts_cache = {}
    return _dropdown_timeouts_cache.get(key, default)


def handle_complex_dropdown(page, dropdown_settings, value_to_select):
    """
    Gère les dropdowns interactifs (Radix UI / Shadcn) :
    1. Clique sur le bouton déclencheur.
    2. Attend l'apparition du champ de recherche et tape la valeur.
    3. Sélectionne l'option correspondante dans la liste.
    """
    try:
        trigger_sel = dropdown_settings.get("trigger_selector")
        search_sel = dropdown_settings.get("search_selector")
        option_sel = dropdown_settings.get("option_selector")
        
        print(f"🔹 Tentative de sélection dropdown pour : {value_to_select}")

        # 1. Ouvrir le menu
        # On utilise force=True au cas où un label transparent recouvre le bouton
        trigger = page.locator(trigger_sel).first
        trigger.scroll_into_view_if_needed()
        trigger.click(force=True)

        # 2. Attendre le champ de recherche puis remplir
        search_input = page.locator(search_sel)
        search_input.wait_for(state="visible", timeout=_get_dropdown_timeout("dropdown_search_input_wait_ms", 5000))
        
        search_input.fill("")
        search_input.type(value_to_select, delay=100)

        # 3. Attendre que l'option filtrée soit visible puis la sélectionner
        target_option = page.locator(option_sel).filter(has_text=value_to_select).first
        target_option.wait_for(state="visible", timeout=_get_dropdown_timeout("dropdown_target_option_wait_ms", 5000))
        
        if target_option.is_visible():
            target_option.click()
            print(f"✅ Option '{value_to_select}' sélectionnée.")
            return True
        else:
            print(f"⚠️ Option '{value_to_select}' introuvable après recherche.")
            # Tentative de secours : appuyer sur Entrée si c'est le seul résultat
            search_input.press("Enter")
            return True

    except Exception as e:
        print(f"❌ Erreur critique Dropdown ({value_to_select}) : {str(e)}")
        return False

# --- EXEMPLE D'UTILISATION ---
# if field_name in config["dropdown_config"]["fields"]:
#     settings = config["dropdown_config"]["fields"][field_name]
#     handle_complex_dropdown(page, settings, "...")


if __name__ == "__main__":
    print("La creation de profils se fait via profile_manager.py (option [2] du launcher).")
    print("Ce script expose handle_complex_dropdown() pour usage dans injection_engine / configs.")
    sys.exit(0)
