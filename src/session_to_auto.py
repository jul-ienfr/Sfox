#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Session to Auto Converter
Convertit un fichier session.json (enregistrement complet) en auto.json simplifié
pour la génération de tests Playwright automatisés.

Filtrage :
- Navigation (premier uniquement comme goto initial)
- Clics sur éléments interactifs (BUTTON, A, INPUT[type=submit/button])
- Exclure : pointer, mousedown, focus, iframe_detected, scroll (doublons)

Déduplication :
- Si 2 clics sur le même sélecteur dans 500ms, garder le premier
- Préférer selector_alternatives quand disponibles (plus robustes)
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import urlparse


def get_base_dir():
    """Retourne le répertoire racine du projet."""
    return Path(__file__).parent.parent


def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        src = get_base_dir() / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons, get_i18n_message
        load_addons()
        return get_i18n_message(key, default) or default
    except Exception:
        return default


def list_recordings():
    """Liste tous les enregistrements disponibles."""
    recordings_dir = get_base_dir() / "recordings"
    if not recordings_dir.exists():
        return []
    
    recordings = []
    for folder in sorted(recordings_dir.iterdir(), reverse=True):
        if folder.is_dir():
            session_file = folder / "session.json"
            if session_file.exists():
                recordings.append({
                    "name": folder.name,
                    "path": session_file,
                    "folder": folder
                })
    return recordings


def load_session(session_path: Path) -> dict:
    """Charge un fichier session.json."""
    with open(session_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def get_base_url(url: str) -> str:
    """Extrait l'URL de base (protocole + domaine)."""
    try:
        parsed = urlparse(url)
        return f"{parsed.scheme}://{parsed.netloc}"
    except Exception:
        return url


def is_interactive_element(event: dict) -> bool:
    """Détermine si le clic est sur un élément interactif."""
    if event.get("type") != "click":
        return False
    
    tag = event.get("element_tag", "").upper()
    element_type = (event.get("element_type") or "").lower()
    
    # Éléments toujours interactifs
    if tag in ("BUTTON", "A"):
        return True
    
    # Input de type submit ou button
    if tag == "INPUT" and element_type in ("submit", "button"):
        return True
    
    # Éléments avec texte significatif (probablement des boutons stylisés)
    element_text = event.get("element_text", "")
    if element_text and tag in ("SPAN", "DIV") and len(element_text) < 50:
        # Vérifier si le parent est un bouton (via classes communes)
        classes = event.get("element_classes", [])
        if isinstance(classes, list):
            class_str = " ".join(classes).lower()
            if any(kw in class_str for kw in ["btn", "button", "submit", "cta"]):
                return True
    
    return False


def extract_best_selector(event: dict) -> tuple:
    """
    Extrait le meilleur sélecteur et ses alternatives.
    Retourne (selector_principal, [alternatives])
    Priorité Playwright : data-testid, puis name (formulaires), puis ID.
    """
    selector = event.get("selector", "")
    alternatives = list(event.get("selector_alternatives") or [])
    element_name = event.get("element_name", "")
    element_tag = (event.get("element_tag") or "").lower()
    element_testid = (event.get("element_testid") or event.get("data-testid") or "").strip()

    # Priorité 1 : data-testid (Playwright recommande pour la résilience)
    if element_testid:
        testid_sel = f'[data-testid="{element_testid.replace(chr(34), "")}"]'
        if selector and selector != testid_sel and selector not in alternatives:
            alternatives.insert(0, selector)
        return testid_sel, alternatives

    # Chrono Relais : #bt868BQ -> préférer input[name='chronorelaisSelect']
    if element_name == "chronorelaisSelect" and element_tag == "input":
        name_sel = "input[name='chronorelaisSelect']"
        if selector and selector not in alternatives:
            alternatives.append(selector)
        return name_sel, alternatives

    # Boutons avec name (confirm-addresses, confirmDeliveryOption)
    if element_name and element_tag in ("button", "input"):
        name_sel = f"{element_tag}[name='{element_name}']"
        if selector and selector not in alternatives:
            alternatives.append(selector)
        return name_sel, alternatives

    # Priorité : ID > selector court > selector long
    element_id = event.get("element_id")
    if element_id:
        id_selector = f"#{element_id}"
        if id_selector != selector:
            alternatives = [selector] + [a for a in alternatives if a != id_selector]
        return id_selector, alternatives

    return selector, alternatives


def deduplicate_clicks(events: List[dict], threshold_ms: int = 500) -> List[dict]:
    """
    Déduplique les clics/taps sur le même sélecteur dans un intervalle court.
    Garde le premier clic/tap de chaque groupe.
    """
    if not events:
        return events
    
    result = []
    last_click_by_selector = {}
    
    for event in events:
        # Gérer click ET tap
        if event.get("action") not in ("click", "tap"):
            result.append(event)
            continue
        
        selector = event.get("selector", "")
        timestamp = event.get("_timestamp", 0)
        
        # Vérifier si un clic récent existe sur le même sélecteur
        if selector in last_click_by_selector:
            last_ts = last_click_by_selector[selector]
            if timestamp - last_ts < threshold_ms:
                # Doublon détecté, on ignore
                continue
        
        last_click_by_selector[selector] = timestamp
        result.append(event)
    
    return result


def convert_session_to_auto(session_data: dict, source_name: str) -> dict:
    """
    Convertit les données de session en format auto.json.
    
    Format de sortie conforme au plan :
    - steps[] avec action: "goto", "click"/"tap", "fill"
    - selector + selector_alternatives
    - Déduplication intelligente
    - tap pour mobile (is_touch), click pour desktop
    """
    events = session_data.get("events", [])
    start_url = session_data.get("start_url", "")
    site_name = session_data.get("site", "unknown")
    is_touch = session_data.get("is_touch", False)
    device_type = session_data.get("device_type", "desktop")
    
    # Action pour les clics : tap si mobile/touch, click sinon
    click_action = "tap" if is_touch else "click"
    
    # Structure de sortie selon le plan
    auto_data = {
        "name": f"{site_name}_checkout_test",
        "source_session": source_name,
        "generated_at": datetime.now().isoformat(),
        "base_url": get_base_url(start_url),
        "viewport": session_data.get("viewport", {"width": 1920, "height": 1080}),
        "device_type": device_type,
        "is_touch": is_touch,
        "steps": []
    }
    
    steps = []
    step_id = 0
    first_navigation_done = False
    input_tracker = {}  # Pour garder la dernière valeur par sélecteur
    
    for event in events:
        event_type = event.get("type", "")
        timestamp = event.get("timestamp", 0)
        
        # Navigation -> goto (premier uniquement)
        if event_type == "navigation" and not first_navigation_done:
            step_id += 1
            steps.append({
                "id": step_id,
                "action": "goto",
                "url": event.get("url", start_url),
                "_timestamp": timestamp
            })
            first_navigation_done = True
            continue
        
        # Clics/taps sur éléments interactifs
        if is_interactive_element(event):
            selector, alternatives = extract_best_selector(event)
            
            step_data = {
                "action": click_action,  # "tap" pour mobile, "click" pour desktop
                "selector": selector,
                "text": (event.get("element_text") or "")[:100].strip(),
                "wait_after_ms": 500,
                "_timestamp": timestamp,
                "element_tag": event.get("element_tag"),
                "element_name": event.get("element_name"),
                "element_text": event.get("element_text"),
                "selector_alternatives": alternatives[:5] if alternatives else []
            }
            if not step_data["selector_alternatives"]:
                del step_data["selector_alternatives"]
            
            steps.append(step_data)
            continue
        
        # Inputs de formulaire (garder dernière valeur par sélecteur)
        if event_type in ("input", "change"):
            tag = event.get("element_tag", "").upper()
            if tag in ("INPUT", "SELECT", "TEXTAREA"):
                selector, alternatives = extract_best_selector(event)
                value = event.get("value_entered") or event.get("selected_value") or event.get("new_value") or ""
                
                if value:  # Ignorer les valeurs vides
                    input_tracker[selector] = {
                        "action": "fill",
                        "selector": selector,
                        "value": value,
                        "field_label": event.get("field_label") or "",
                        "_timestamp": timestamp,
                        "_alternatives": alternatives,
                        "element_name": event.get("element_name"),
                        "element_tag": event.get("element_tag"),
                        "selector_alternatives": alternatives[:5] if alternatives else []
                    }
    
    # Ajouter les inputs (dernière valeur uniquement)
    for selector, input_data in input_tracker.items():
        alternatives = input_data.pop("_alternatives", [])
        step_data = {
            "action": input_data["action"],
            "selector": input_data["selector"],
            "value": input_data["value"],
            "_timestamp": input_data["_timestamp"],
            "element_name": input_data.get("element_name"),
            "element_tag": input_data.get("element_tag"),
            "selector_alternatives": alternatives[:5] if alternatives else []
        }
        if input_data.get("field_label"):
            step_data["field_label"] = input_data["field_label"]
        for k in ("element_testid", "element_placeholder"):
            if input_data.get(k):
                step_data[k] = input_data[k]
        for k in ("element_name", "element_tag", "selector_alternatives", "element_testid", "element_placeholder"):
            if step_data.get(k) in (None, []):
                step_data.pop(k, None)
        steps.append(step_data)
    
    # Trier par timestamp
    steps.sort(key=lambda x: x.get("_timestamp", 0))
    
    # Déduplication des clics
    steps = deduplicate_clicks(steps)
    
    # Numéroter et nettoyer
    for i, step in enumerate(steps, 1):
        step["id"] = i
        step.pop("_timestamp", None)
    
    auto_data["steps"] = steps
    return auto_data


def save_auto_json(auto_data: dict, output_path: Path):
    """Sauvegarde le fichier auto.json."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(auto_data, f, indent=2, ensure_ascii=False)
    
    return output_path


def display_summary(auto_data: dict):
    """Affiche un résumé de la conversion."""
    steps = auto_data.get("steps", [])
    
    goto_count = sum(1 for s in steps if s["action"] == "goto")
    click_count = sum(1 for s in steps if s["action"] == "click")
    fill_count = sum(1 for s in steps if s["action"] == "fill")
    
    print(f"\n   {_msg('session_summary_title', 'Résumé de la conversion :')}")
    print(f"   ─────────────────────────")
    print(f"   {_msg('session_summary_name', 'Nom'):<11} : {auto_data.get('name', 'N/A')}")
    print(f"   {_msg('session_summary_base_url', 'Base URL'):<11} : {auto_data.get('base_url', 'N/A')}")
    print(f"   {_msg('session_summary_nav', 'Navigations'):<11} : {goto_count}")
    print(f"   {_msg('session_summary_clicks', 'Clics'):<11} : {click_count}")
    print(f"   {_msg('session_summary_fills', 'Saisies'):<11} : {fill_count}")
    print(f"   ─────────────────────────")
    steps_label = _msg("session_summary_steps", "étapes")
    print(f"   {_msg('session_summary_total', 'Total'):<11} : {len(steps)} {steps_label}")


def main():
    """Point d'entrée principal."""
    try:
        src = get_base_dir() / "src"
        if str(src) not in sys.path:
            sys.path.insert(0, str(src))
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    print()
    print("   ===========================================================================")
    print("   " + _msg("session_title", "CONVERTISSEUR SESSION -> AUTO.JSON"))
    print("   ===========================================================================")
    print("   " + _msg("session_desc_1", "Convertit un enregistrement session.json en format simplifié pour"))
    print("   " + _msg("session_desc_2", "la génération de tests Playwright automatisés."))
    print("   ===========================================================================")
    print()
    
    # Lister les enregistrements disponibles
    recordings = list_recordings()
    
    if not recordings:
        print("   [!] " + _msg("session_no_recordings", "Aucun enregistrement trouvé dans le dossier 'recordings/'"))
        print("       " + _msg("session_no_recordings_hint", "Lancez d'abord le Site Recorder pour capturer une session."))
        return 1
    
    print("   " + _msg("session_recordings_available", "Enregistrements disponibles :"))
    print("   ─────────────────────────────")
    for i, rec in enumerate(recordings, 1):
        print(f"   [{i}] {rec['name']}")
    print(f"   [0] {_msg('session_cancel', 'Annuler')}")
    print()
    
    # Sélection
    try:
        choice = input("   " + _msg("prompt_choice", "Votre choix :") + " ").strip()
        if choice == "0":
            print("   " + _msg("session_cancelled", "Annulé."))
            return 0
        
        idx = int(choice) - 1
        if idx < 0 or idx >= len(recordings):
            print("   [!] " + _msg("session_invalid_choice", "Choix invalide."))
            return 1
        
        selected = recordings[idx]
    except (ValueError, KeyboardInterrupt):
        print("\n   " + _msg("session_cancelled", "Annulé."))
        return 0
    
    print()
    print("   " + _msg("session_converting", "Conversion de : {name}").format(name=selected['name']))
    print("   ─────────────────────────────")
    
    # Charger et convertir
    try:
        session_data = load_session(selected['path'])
        source_name = f"{selected['name']}/session.json"
        auto_data = convert_session_to_auto(session_data, source_name)
        
        # Générer le nom de sortie
        site_name = session_data.get("site", "unknown")
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        output_filename = f"{site_name}_{timestamp}_auto.json"
        output_path = get_base_dir() / "data" / "auto" / output_filename
        
        # Sauvegarder
        save_auto_json(auto_data, output_path)
        
        display_summary(auto_data)
        
        print()
        print("   [OK] " + _msg("session_ok_generated", "Fichier généré : data/auto/{filename}").format(filename=output_filename))
        print()
        
        return 0
        
    except Exception as e:
        print("   [!] " + _msg("session_error", "Erreur lors de la conversion : {err}").format(err=e))
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
