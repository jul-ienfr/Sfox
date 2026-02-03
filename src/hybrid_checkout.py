#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Checkout Hybride - Achat + Apprentissage sur blocage

Execute le checkout normalement. Quand une etape bloque (clic ou remplissage echoue),
passe en mode apprentissage : vous cliquez vous-meme, l'action est capturee.
En fin de session : revue interactive pour accepter/refuser chaque element appris.
"""

import json
import sys
import time
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).parent.parent))

from core import Colors, display_profiles, print_header, print_separator, resize_console
from core import BASE_DIR, DATA_DIR, SITE_CONFIGS_DIR, PROFILES_DIR

# ========== CONFIGURATION ==========
def load_urls_from_file() -> List[str]:
    """Charge les URLs depuis data/urls.txt."""
    urls_file = DATA_DIR / "urls.txt"
    if not urls_file.exists():
        return []
    lines = urls_file.read_text(encoding="utf-8").strip().splitlines()
    return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]

# ========== LEARN MODE ==========
_learned_items: List[Dict] = []
_steps_to_remove: List[str] = []
_user_choice: str = ""  # "retry" | "stop" | "drop" | "add"
_add_mode: bool = False
_undo_requested: bool = False

def _check_keys_win32():
    """Thread qui surveille R, S, D, A, U et P (Windows)."""
    global _user_choice, _add_mode, _undo_requested
    try:
        import ctypes
        user32 = ctypes.windll.user32
        VK_R, VK_S, VK_D, VK_A, VK_U, VK_P = 0x52, 0x53, 0x44, 0x41, 0x55, 0x50
        while not _user_choice:
            if (user32.GetAsyncKeyState(VK_S) & 0x8000) != 0:
                _user_choice = "stop"
                break
            if (user32.GetAsyncKeyState(VK_D) & 0x8000) != 0:
                _user_choice = "drop"
                break
            if (user32.GetAsyncKeyState(VK_P) & 0x8000) != 0:
                _user_choice = "pass"
                break
            if (user32.GetAsyncKeyState(VK_U) & 0x8000) != 0:
                _undo_requested = True
            if (user32.GetAsyncKeyState(VK_A) & 0x8000) != 0:
                _add_mode = True
            if (user32.GetAsyncKeyState(VK_R) & 0x8000) != 0:
                _user_choice = "add" if _add_mode else "retry"
                break
            time.sleep(0.05)
    except Exception:
        pass

def learn_mode_callback(page, step_name: str, phase: str, s_data: dict, config: dict, merged_config: dict, logger) -> str:
    """
    Callback invoque quand une etape echoue.
    Injecte le recorder, attend le clic utilisateur + touche R/S/D, capture l'evenement.
    [R] Reprendre (avec action capturee si clic) | [S] Arreter | [D] Supprimer l'etape du config
    Retourne "skip" pour reprendre, "stop" pour arreter.
    """
    global _user_choice, _learned_items, _steps_to_remove, _add_mode, _undo_requested
    _user_choice = ""
    _add_mode = False
    _undo_requested = False

    try:
        from recorder_script import CLICK_LISTENER_INIT_SCRIPT
    except ImportError:
        logger.write("ERR", "Module recorder_script introuvable", "RED")
        return "stop"

    captured_events = []
    captured_lock = threading.Lock()

    def _recorder_cb(json_str):
        """M7 - Callback direct depuis le JS (comme site_recorder)."""
        try:
            ev = json.loads(json_str)
            if ev.get("type") in ("click", "tap", "pointer", "mousedown", "input", "change"):
                with captured_lock:
                    captured_events.append(ev)
        except (json.JSONDecodeError, ValueError):
            pass

    def on_console(msg):
        """M6 - Fallback via console (backup)."""
        text = getattr(msg, "text", str(msg))
        if "[RECORDER_EVENT]" in text:
            try:
                json_start = text.find("{")
                if json_start >= 0:
                    event = json.loads(text[json_start:])
                    if event.get("type") in ("click", "tap", "pointer", "mousedown", "input", "change"):
                        with captured_lock:
                            if not any(e.get("timestamp") == event.get("timestamp") for e in captured_events):
                                captured_events.append(event)
            except (json.JSONDecodeError, ValueError):
                pass

    try:
        logger.write("APPRENTISSAGE", "=" * 50, "YELLOW")
        if step_name.startswith("verification_failed:"):
            elems = step_name.replace("verification_failed:", "").replace(",", ", ")
            logger.write("APPRENTISSAGE", f"VERIFICATION ECHOUEE - Corrigez manuellement : {elems}", "YELLOW")
            logger.write("APPRENTISSAGE", "(cochez les cases, remplissez les champs, etc.)", "YELLOW")
        else:
            logger.write("APPRENTISSAGE", f"ACTION ATTENDUE : {step_name}", "YELLOW")
            logger.write("APPRENTISSAGE", "Cliquez sur l'element cible (bouton, lien, champ...)", "YELLOW")
        logger.write("APPRENTISSAGE", "[R] Reprendre  |  [S] Arreter  |  [D] Supprimer  |  [A] Ajouter  |  [U] Annuler  |  [P] Passer cette action", "YELLOW")
        logger.write("APPRENTISSAGE", "=" * 50, "YELLOW")

        page.on("console", on_console)
        try:
            page.expose_function("_recorderCallback", _recorder_cb)
        except Exception:
            pass
        page.evaluate(CLICK_LISTENER_INIT_SCRIPT)

        if sys.platform == "win32":
            key_thread = threading.Thread(target=_check_keys_win32, daemon=True)
            key_thread.start()
            import injection_engine
            while not _user_choice:
                if getattr(injection_engine, "_stop_flag", False):
                    _user_choice = "stop"
                    break
                if _undo_requested:
                    with captured_lock:
                        if captured_events:
                            captured_events.pop()
                            logger.write("OK", "Action precedente annulee - cliquez a nouveau", "CYAN")
                        elif _learned_items:
                            removed = _learned_items.pop()
                            step = removed.get("step_name", "?")
                            logger.write("OK", f"Apprentissage precedent annule : {step}", "CYAN")
                        else:
                            logger.write("WARN", "Rien a annuler", "YELLOW")
                    _undo_requested = False
                try:
                    page.wait_for_timeout(100)
                except Exception:
                    time.sleep(0.1)
        else:
            while not _user_choice:
                rep = input("  [R] Reprendre  [S] Arreter  [D] Supprimer  [A] Ajouter  [U] Annuler  [P] Passer : ").strip().upper()
                if rep == "U":
                    with captured_lock:
                        if captured_events:
                            captured_events.pop()
                            logger.write("OK", "Action precedente annulee - cliquez a nouveau", "CYAN")
                        elif _learned_items:
                            removed = _learned_items.pop()
                            logger.write("OK", f"Apprentissage precedent annule : {removed.get('step_name', '?')}", "CYAN")
                        else:
                            logger.write("WARN", "Rien a annuler", "YELLOW")
                    continue
                _user_choice = "retry" if rep == "R" else ("stop" if rep == "S" else ("add" if rep == "A" else ("pass" if rep == "P" else "drop")))
                break

        if _user_choice == "stop":
            return "stop"

        if _user_choice == "pass":
            logger.write("OK", "Action passee - reprise sans apprentissage", "CYAN")
            return "skip"

        if _user_choice == "drop":
            if step_name.startswith("verification_failed:"):
                for s in step_name.replace("verification_failed:", "").split(","):
                    s = s.strip()
                    if s and s not in _steps_to_remove:
                        _steps_to_remove.append(s)
            elif step_name not in _steps_to_remove:
                _steps_to_remove.append(step_name)
            logger.write("OK", f"Etape '{step_name}' marquee pour suppression du config", "GREEN")
            return "skip"

        if _user_choice == "add":
            if captured_events:
                ev = next((e for e in captured_events if e.get("type") == "click"), captured_events[0])
                selector = ev.get("selector") or (ev.get("selector_alternatives") or [None])[0] or "unknown"
                element_tag = ev.get("element_tag", "")
                element_text = (ev.get("element_text") or "")[:80]
                try:
                    nom = input(f"  Nom de la nouvelle etape (ex: fermer_popup) : ").strip() or "etape_ajout"
                except (EOFError, KeyboardInterrupt):
                    nom = "etape_ajout"
                _learned_items.append({
                    "step_name": nom,
                    "phase": phase,
                    "selector": selector,
                    "element_tag": element_tag,
                    "element_text": element_text,
                    "event": ev
                })
                try:
                    from auto_to_site_config import generate_selector_config
                    cfg = generate_selector_config(ev, nom)
                    best = cfg.get("selector", selector)
                    logger.write("OK", f"Nouvelle etape '{nom}' capturee : {best}", "GREEN")
                except Exception:
                    logger.write("OK", f"Nouvelle etape '{nom}' capturee - ajoutee en phase {phase}", "GREEN")
            else:
                logger.write("WARN", "Aucun clic capture pour l'ajout - cliquez puis [A] puis [R]", "YELLOW")
            return "skip"

        if captured_events:
            ev = next((e for e in captured_events if e.get("type") == "click"), captured_events[0])
            selector = ev.get("selector") or (ev.get("selector_alternatives") or [None])[0] or "unknown"
            element_tag = ev.get("element_tag", "")
            element_text = (ev.get("element_text") or "")[:80]
            _learned_items.append({
                "step_name": step_name,
                "phase": phase,
                "selector": selector,
                "element_tag": element_tag,
                "element_text": element_text,
                "event": ev
            })
            try:
                from auto_to_site_config import generate_selector_config
                cfg = generate_selector_config(ev, step_name)
                best = cfg.get("selector", selector)
                alts = cfg.get("selector_alt", [])[:3]
                if alts:
                    logger.write("OK", f"Action capturee : {best} (alts: {', '.join(alts[:2])}{'...' if len(alts) > 2 else ''})", "GREEN")
                else:
                    logger.write("OK", f"Action capturee : {best}", "GREEN")
            except Exception:
                logger.write("OK", f"Action capturee : {selector[:50]}...", "GREEN")
        else:
            logger.write("WARN", "Aucune action capturee (reprise sans apprentissage)", "YELLOW")

    except Exception as e:
        logger.write("ERR", f"Mode apprentissage : {e}", "RED")
    finally:
        try:
            page.remove_listener("console", on_console)
        except Exception:
            pass

    return "skip"

# ========== REVUE ET MERGE ==========
def find_config_path_for_domain(domain: str) -> Optional[Path]:
    """Trouve le fichier site_config correspondant au domaine."""
    for p in SITE_CONFIGS_DIR.glob("*.json"):
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            if domain in c.get("domains", []):
                return p
        except Exception:
            pass
    return None

def remove_steps_from_config(domain: str, steps: List[str]) -> bool:
    """Supprime les etapes des phases d'injection (elles ne seront plus tentees)."""
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists() or not steps:
        return False
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        injection_phases = config.get("injection_phases", {})
        changed = False
        for phase_name, phase_steps in list(injection_phases.items()):
            if isinstance(phase_steps, list):
                new_steps = [s for s in phase_steps if s not in steps]
                if len(new_steps) != len(phase_steps):
                    injection_phases[phase_name] = new_steps
                    changed = True
        if changed:
            config["injection_phases"] = injection_phases
            with open(config_path, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
        return changed
    except Exception:
        return False

def merge_learned_into_config(domain: str, items_to_add: List[Dict]) -> bool:
    """Fusionne les elements acceptes dans site_config.json."""
    config_path = find_config_path_for_domain(domain)
    if not config_path or not config_path.exists():
        return False
    try:
        from auto_to_site_config import generate_selector_config, detect_interaction_type
    except ImportError:
        return False

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    selectors = config.get("selectors", {})
    injection_phases = config.get("injection_phases", {})
    phases_order = config.get("phases_order", [])

    for item in items_to_add:
        step_name = item["step_name"]
        phase = item["phase"]
        event = item.get("event", {})
        if not event:
            continue
        sel_config = generate_selector_config(event, step_name)
        if step_name in selectors:
            alt = selectors[step_name].get("selector_alt", [])
            new_sel = sel_config.get("selector", "")
            new_alts = sel_config.get("selector_alt", [])
            if new_sel and new_sel not in alt:
                alt.insert(0, new_sel)
            for a in new_alts:
                if a and a not in alt:
                    alt.append(a)
            selectors[step_name]["selector_alt"] = alt[:12]
        else:
            selectors[step_name] = sel_config
            if phase in injection_phases and step_name not in injection_phases[phase]:
                injection_phases[phase].append(step_name)
            elif phase not in injection_phases:
                injection_phases[phase] = [step_name]
                if phase not in phases_order:
                    phases_order.append(phase)

    config["selectors"] = selectors
    config["injection_phases"] = injection_phases
    config["phases_order"] = phases_order
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    return True

# ========== MAIN ==========
def main():
    global _learned_items, _steps_to_remove
    _learned_items = []
    _steps_to_remove = []

    from checkout_runner import (
        AppConfig, ProfileManager, load_country_codes,
        execute_profile, load_urls_from_file as cr_load_urls,
        load_last_run, load_site_config as cr_load_site_config,
        parse_url_line, save_last_run
    )

    AppConfig.load()
    profiles = sorted(ProfileManager.list_profiles(), key=lambda p: p["name"])
    url_lines = cr_load_urls()

    resize_console(30, 90)
    print_header("Checkout Hybride - Achat + Apprentissage")
    print()
    print(f"  {Colors.CYAN}En cas de blocage : vous cliquez, le script apprend.{Colors.RESET}")
    print(f"  {Colors.CYAN}En fin de session : revue des elements a ajouter au site_config.{Colors.RESET}")
    print_separator()
    display_profiles(profiles)
    print()
    print(f"  {Colors.GREEN}[A]{Colors.RESET} Tous   {Colors.GREEN}[P]{Colors.RESET} Plusieurs   {Colors.GREEN}[L]{Colors.RESET} Relancer dernier   {Colors.RED}[0]{Colors.RESET} Quitter")
    print_separator()

    choice = input(f"\n{Colors.CYAN}  Choix profil : {Colors.RESET}").strip()
    if choice == "0":
        return 0

    selected_profiles = []
    urls = []

    if choice.upper() == "L":
        last = load_last_run()
        if not last:
            print(f"{Colors.RED}[!] Aucun dernier lancement.{Colors.RESET}")
            return 1
        saved_profiles, saved_urls, _ = last
        selected_profiles = saved_profiles if isinstance(saved_profiles[0], dict) else [{"name": p, "device_key": None} for p in saved_profiles]
        urls = saved_urls
    elif choice.upper() == "A":
        selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")} for p in profiles]
    elif "," in choice:
        indices = [int(i.strip()) for i in choice.split(",") if i.strip()]
        selected_profiles = [{"name": profiles[i-1]["name"], "device_key": profiles[i-1].get("device_key")} for i in indices if 1 <= i <= len(profiles)]
    else:
        idx = int(choice)
        p = profiles[idx - 1]
        selected_profiles = [{"name": p["name"], "device_key": p.get("device_key")}]

    if not selected_profiles:
        print(f"{Colors.RED}[!] Choix invalide.{Colors.RESET}")
        return 1

    if not urls:
        if not url_lines:
            print(f"{Colors.RED}[!] urls.txt vide.{Colors.RESET}")
            return 1
        for i, line in enumerate(url_lines, 1):
            disp = line[:70] + "..." if len(line) > 70 else line
            print(f"  [{i}] {disp}")
        idx_str = input(f"{Colors.CYAN}  Numero commande (ex: 1 ou 1,2) : {Colors.RESET}").strip()
        urls = []
        for part in idx_str.replace(",", " ").split():
            idx = int(part)
            if 1 <= idx <= len(url_lines):
                urls.extend(parse_url_line(url_lines[idx - 1]))

    if not urls:
        print(f"{Colors.RED}[!] Aucune URL.{Colors.RESET}")
        return 1

    config = cr_load_site_config(urls[0])
    if not config:
        print(f"{Colors.RED}[!] Pas de config pour {urls[0]}{Colors.RESET}")
        return 1

    site_domain = config.get("domains", ["unknown"])[0]

    profile_name = selected_profiles[0]["name"]
    device_key = selected_profiles[0].get("device_key")

    try:
        save_last_run(selected_profiles, urls)
    except Exception:
        pass

    success = execute_profile(profile_name, urls, device_key, on_step_failed_callback=learn_mode_callback)

    if _learned_items:
        print()
        print(f"  {Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"  {Colors.CYAN}   REVUE DES ELEMENTS APPRIS ({len(_learned_items)}){Colors.RESET}")
        print(f"  {Colors.CYAN}{'='*60}{Colors.RESET}")
        to_add = []
        for i, item in enumerate(_learned_items, 1):
            step = item["step_name"]
            sel = (item.get("selector") or "?")[:60]
            print(f"\n  [{i}/{len(_learned_items)}] Etape '{step}' : {sel}")
            rep = input(f"      Ajouter au site_config ? [O/n] : ").strip().lower()
            if rep != "n":
                to_add.append(item)
        if to_add and merge_learned_into_config(site_domain, to_add):
            print(f"\n  {Colors.GREEN}[OK] {len(to_add)} element(s) ajoute(s) au site_config{Colors.RESET}")
        elif to_add:
            print(f"\n  {Colors.YELLOW}[!] Echec fusion (fichier absent ?){Colors.RESET}")

    if _steps_to_remove:
        print(f"\n  {Colors.CYAN}{'='*60}{Colors.RESET}")
        print(f"  {Colors.CYAN}   ETAPES MARQUEES POUR SUPPRESSION ({len(_steps_to_remove)}){Colors.RESET}")
        print(f"  {Colors.CYAN}{'='*60}{Colors.RESET}")
        for s in _steps_to_remove:
            print(f"     - {s}")
        rep = input(f"\n  Supprimer ces etapes du site_config ? [O/n] : ").strip().lower()
        if rep != "n" and remove_steps_from_config(site_domain, _steps_to_remove):
            print(f"  {Colors.GREEN}[OK] Etapes supprimees - elles ne seront plus tentees{Colors.RESET}")
        elif rep != "n":
            print(f"  {Colors.YELLOW}[!] Echec suppression{Colors.RESET}")
    elif not _learned_items:
        print(f"\n  {Colors.CYAN}Aucun element appris cette session.{Colors.RESET}")

    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
