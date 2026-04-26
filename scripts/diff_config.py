#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Outil de diff session vs site_config - Sprint 4 Phase 2.8
Compare une session d'enregistrement (output du recorder) avec un site_config genere.
Identifie les evenements couverts / non couverts, les selecteurs inutilises,
et calcule un score de couverture.

Usage:
    python scripts/diff_config.py --session recordings/xxx/session.json --config site_configs/xxx.json
    python scripts/diff_config.py --session recordings/xxx/session.json --config site_configs/xxx.json --suggest
    python scripts/diff_config.py --session recordings/xxx/session.json --config site_configs/xxx.json --json
"""
import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent

# Import Colors depuis le projet si disponible, sinon fallback ANSI direct
try:
    _src = ROOT / "src"
    if str(_src) not in sys.path:
        sys.path.insert(0, str(_src))
    from ui.colors import Colors
except ImportError:
    class Colors:
        """Fallback ANSI colors."""
        RED = "\033[91m"
        GREEN = "\033[92m"
        YELLOW = "\033[93m"
        CYAN = "\033[96m"
        MAGENTA = "\033[95m"
        BLUE = "\033[94m"
        WHITE = "\033[97m"
        RESET = "\033[0m"
        BOLD = "\033[1m"
        END = "\033[0m"
        HEADER = "\033[95m"


# ---------------------------------------------------------------------------
# Chargement des donnees
# ---------------------------------------------------------------------------

def load_session(path: str) -> List[Dict]:
    """
    Charge les evenements d'une session d'enregistrement.

    Args:
        path: chemin vers le fichier session JSON.

    Returns:
        Liste des evenements de la session.

    Raises:
        FileNotFoundError: si le fichier n'existe pas.
        json.JSONDecodeError: si le fichier n'est pas du JSON valide.
    """
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise FileNotFoundError(f"Fichier session introuvable: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "events" in data:
        return data["events"]
    if isinstance(data, list):
        return data
    raise ValueError(f"Format de session non reconnu dans {p}")


def load_config(path: str) -> Dict:
    """
    Charge un fichier site_config JSON.

    Args:
        path: chemin vers le fichier site_config JSON.

    Returns:
        Dictionnaire du site_config.

    Raises:
        FileNotFoundError: si le fichier n'existe pas.
        json.JSONDecodeError: si le fichier n'est pas du JSON valide.
    """
    p = Path(path)
    if not p.is_absolute():
        p = ROOT / p
    if not p.exists():
        raise FileNotFoundError(f"Fichier config introuvable: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Le fichier config doit etre un objet JSON: {p}")
    return data


# ---------------------------------------------------------------------------
# Matching helpers
# ---------------------------------------------------------------------------

def _normalize_selector(sel: str) -> str:
    """Normalise un selecteur pour la comparaison (strip, lower partiel)."""
    return sel.strip()


def _extract_id_from_selector(sel: str) -> Optional[str]:
    """Extrait un id depuis un selecteur CSS (#xxx)."""
    m = re.match(r'^#([\w-]+)', sel)
    return m.group(1) if m else None


def _extract_name_from_selector(sel: str) -> Optional[str]:
    """Extrait un attribut name depuis un selecteur CSS ([name='xxx'] ou [name*='xxx'])."""
    m = re.search(r"""\[name[*^~|]?=["']([^"']+)["']\]""", sel)
    return m.group(1) if m else None


def _extract_type_from_selector(sel: str) -> Optional[str]:
    """Extrait un type de champ depuis un selecteur CSS (input[type='xxx'])."""
    m = re.search(r"""\[type=["']([^"']+)["']\]""", sel)
    return m.group(1) if m else None


def _selectors_for_config_entry(entry: Dict) -> List[str]:
    """Retourne tous les selecteurs associes a une entree de config (principal + alt)."""
    sels = []
    if entry.get("selector"):
        sels.append(entry["selector"])
    for alt in entry.get("selector_alt", []):
        sels.append(alt)
    return sels


def _event_matches_config_entry(event: Dict, entry_name: str, entry: Dict) -> bool:
    """
    Verifie si un evenement de session correspond a une entree du config.

    Strategies de matching :
      1. Match exact du selecteur principal ou alternatif
      2. Match par attribut name de l'element
      3. Match par type de champ (radio, text, email, etc.)
      4. Match par ID de l'element
      5. Match partiel (le selecteur de l'event contient une partie du config ou vice-versa)
    """
    event_selector = event.get("selector", "")
    event_alts = event.get("selector_alternatives", [])
    event_name = event.get("element_name", "") or ""
    event_type = event.get("element_type", "") or ""
    event_id = event.get("element_id", "") or ""
    event_tag = (event.get("element_tag", "") or "").lower()

    config_selectors = _selectors_for_config_entry(entry)
    config_interaction = entry.get("interaction", "")

    # 1. Match exact : selecteur de l'event == un selecteur du config
    all_event_selectors = [event_selector] + event_alts
    for esel in all_event_selectors:
        esel_norm = _normalize_selector(esel)
        for csel in config_selectors:
            csel_norm = _normalize_selector(csel)
            if esel_norm == csel_norm:
                return True

    # 2. Match par attribut name
    if event_name:
        for csel in config_selectors:
            cname = _extract_name_from_selector(csel)
            if cname and (cname == event_name or cname in event_name or event_name in cname):
                return True

    # 3. Match par type de champ
    if event_type:
        for csel in config_selectors:
            ctype = _extract_type_from_selector(csel)
            if ctype and ctype == event_type:
                # Aussi verifier que le tag correspond
                tag_in_sel = "input" in csel.lower() or "select" in csel.lower()
                if tag_in_sel and event_tag in ("input", "select", "textarea"):
                    return True

    # 4. Match par ID
    if event_id:
        for csel in config_selectors:
            cid = _extract_id_from_selector(csel)
            if cid and event_id:
                # Match si l'id commence pareil (ids dynamiques avec suffixes numeriques)
                # Ex: config "#f-firstname" vs event "f-firstname_62560"
                base_cid = re.sub(r'_?\d+$', '', cid)
                base_eid = re.sub(r'_?\d+$', '', event_id)
                if base_cid and base_eid and (base_cid == base_eid or base_cid.startswith(base_eid) or base_eid.startswith(base_cid)):
                    return True
            # Aussi verifier [id^='xxx'] pattern
            id_prefix_match = re.search(r"""\[id\^=["']([^"']+)["']\]""", csel)
            if id_prefix_match:
                prefix = id_prefix_match.group(1)
                if event_id.startswith(prefix):
                    return True

    # 5. Match partiel : selecteur de session contient des parties du config
    for esel in all_event_selectors:
        for csel in config_selectors:
            # Verifier si le selecteur config utilise un pattern [id^=...] qui matche
            id_prefix_match = re.search(r"""\[id\^=["']([^"']+)["']\]""", csel)
            if id_prefix_match:
                prefix = id_prefix_match.group(1)
                if prefix in esel:
                    return True
            # Verifier match name dans les alternatives
            name_match = re.search(r"""\[name=["']([^"']+)["']\]""", csel)
            if name_match:
                name_val = name_match.group(1)
                if name_val in esel:
                    return True

    return False


# ---------------------------------------------------------------------------
# Diff principal
# ---------------------------------------------------------------------------

def diff_session_vs_config(session_events: List[Dict], config: Dict) -> Dict:
    """
    Compare les evenements d'une session avec les selecteurs d'un site_config.

    Args:
        session_events: liste des evenements de la session.
        config: dictionnaire du site_config.

    Returns:
        Dictionnaire contenant :
          - covered_events: evenements couverts par un selecteur
          - uncovered_events: evenements sans selecteur correspondant
          - unused_selectors: selecteurs sans evenement correspondant
          - coverage_score: pourcentage de couverture (covered / total * 100)
          - summary: resume textuel
    """
    selectors = config.get("selectors", {})

    # Filtrer uniquement les evenements pertinents (input + click)
    relevant_events = []
    seen_signatures = set()
    for ev in session_events:
        ev_type = ev.get("type", "")
        if ev_type not in ("input", "click"):
            continue
        # Deduplication : meme selecteur + meme type = un seul evenement logique
        sig = (ev_type, ev.get("selector", ""), ev.get("element_name", ""))
        if sig in seen_signatures:
            continue
        seen_signatures.add(sig)
        relevant_events.append(ev)

    covered_events: List[Dict] = []
    uncovered_events: List[Dict] = []
    # Tracker quels selecteurs du config ont ete utilises
    used_selector_names: set = set()

    for ev in relevant_events:
        matched = False
        for sel_name, sel_entry in selectors.items():
            if not isinstance(sel_entry, dict):
                continue
            if _event_matches_config_entry(ev, sel_name, sel_entry):
                covered_events.append({
                    "event_type": ev.get("type"),
                    "event_selector": ev.get("selector", ""),
                    "element_name": ev.get("element_name", ""),
                    "element_tag": ev.get("element_tag", ""),
                    "matched_config_key": sel_name,
                    "matched_config_selector": sel_entry.get("selector", ""),
                })
                used_selector_names.add(sel_name)
                matched = True
                break
        if not matched:
            uncovered_events.append({
                "event_type": ev.get("type"),
                "event_selector": ev.get("selector", ""),
                "selector_alternatives": ev.get("selector_alternatives", []),
                "element_name": ev.get("element_name", ""),
                "element_id": ev.get("element_id", ""),
                "element_tag": ev.get("element_tag", ""),
                "element_type": ev.get("element_type", ""),
                "element_text": (ev.get("element_text", "") or "")[:80],
                "field_label": ev.get("field_label", ""),
            })

    # Selecteurs du config jamais utilises
    unused_selectors: List[Dict] = []
    for sel_name, sel_entry in selectors.items():
        if not isinstance(sel_entry, dict):
            continue
        if sel_name not in used_selector_names:
            unused_selectors.append({
                "config_key": sel_name,
                "selector": sel_entry.get("selector", ""),
                "interaction": sel_entry.get("interaction", ""),
            })

    total = len(relevant_events)
    covered = len(covered_events)
    score = (covered / total * 100) if total > 0 else 0.0

    # Resume textuel
    summary_lines = [
        f"Session: {total} evenements pertinents (input + click dedupliques)",
        f"Config: {len(selectors)} selecteurs definis",
        f"Couverts: {covered}/{total} ({score:.1f}%)",
        f"Non couverts: {len(uncovered_events)} evenements sans selecteur",
        f"Selecteurs inutilises: {len(unused_selectors)} selecteurs sans evenement",
    ]
    summary = "\n".join(summary_lines)

    return {
        "covered_events": covered_events,
        "uncovered_events": uncovered_events,
        "unused_selectors": unused_selectors,
        "coverage_score": round(score, 2),
        "summary": summary,
    }


# ---------------------------------------------------------------------------
# Suggestion de selecteurs pour evenements non couverts
# ---------------------------------------------------------------------------

def suggest_selectors_for_uncovered(uncovered_events: List[Dict]) -> List[Dict]:
    """
    Propose des selecteurs pour les evenements non couverts,
    bases sur les attributs de l'evenement.

    Args:
        uncovered_events: liste des evenements non couverts (sortie de diff_session_vs_config).

    Returns:
        Liste de suggestions, chacune contenant :
          - event_selector: selecteur original de l'evenement
          - suggested_key: nom de cle suggeree pour le site_config
          - suggested_selector: selecteur suggere
          - suggested_alts: selecteurs alternatifs suggeres
          - interaction: type d'interaction suggere
    """
    suggestions = []
    for ev in uncovered_events:
        ev_type = ev.get("event_type", "")
        ev_name = ev.get("element_name", "") or ""
        ev_id = ev.get("element_id", "") or ""
        ev_tag = (ev.get("element_tag", "") or "").lower()
        ev_field_type = ev.get("element_type", "") or ""
        ev_selector = ev.get("event_selector", "")
        ev_label = ev.get("field_label", "") or ""
        ev_text = ev.get("element_text", "") or ""
        ev_alts = ev.get("selector_alternatives", [])

        # Determiner un nom de cle
        key = ""
        if ev_name:
            key = ev_name.lower().replace(" ", "_").replace("-", "_")
        elif ev_id:
            # Nettoyer les ids dynamiques
            clean_id = re.sub(r'[_-]?\d{3,}', '', ev_id)
            key = clean_id.lower().replace("-", "_").strip("_")
        elif ev_label:
            key = re.sub(r'[^a-zA-Z0-9]+', '_', ev_label.lower()).strip("_")
        elif ev_text:
            truncated = ev_text[:30].strip()
            key = re.sub(r'[^a-zA-Z0-9]+', '_', truncated.lower()).strip("_")
        else:
            key = f"unknown_{ev_type}"

        # Construire le selecteur suggere
        suggested_sel = ""
        suggested_alts = []

        if ev_type == "input":
            # Pour les inputs, privilegier name puis id
            if ev_name:
                if ev_tag == "select":
                    suggested_sel = f"select[name='{ev_name}']"
                else:
                    suggested_sel = f"input[name='{ev_name}']"
            elif ev_id:
                # Utiliser id^= pour gerer les suffixes dynamiques
                base_id = re.sub(r'[_-]?\d{3,}', '', ev_id)
                if base_id and base_id != ev_id:
                    suggested_sel = f"[id^='{base_id}']"
                else:
                    suggested_sel = f"#{ev_id}"
            elif ev_selector:
                suggested_sel = ev_selector

            # Alternatives
            if ev_name and ev_id:
                base_id = re.sub(r'[_-]?\d{3,}', '', ev_id)
                if base_id:
                    suggested_alts.append(f"[id^='{base_id}']")
            if ev_name:
                suggested_alts.append(f"[name*='{ev_name}']")
            if ev_field_type and ev_field_type not in ("text",):
                suggested_alts.append(f"input[type='{ev_field_type}']")
            if ev_label:
                suggested_alts.append(f"label:has-text('{ev_label}') + input")

            # Ajouter alternatives de l'event lui-meme
            for alt in ev_alts:
                if alt not in suggested_alts and alt != suggested_sel:
                    suggested_alts.append(alt)

            interaction = "input"
            if ev_field_type == "radio":
                interaction = "input"
            elif ev_tag == "select":
                interaction = "dropdown"

        else:
            # Pour les clicks (boutons)
            if ev_selector:
                suggested_sel = ev_selector
            elif ev_id:
                suggested_sel = f"#{ev_id}"

            if ev_text:
                clean_text = ev_text.strip()[:40]
                if clean_text and len(clean_text) > 1:
                    suggested_alts.append(f"button:has-text('{clean_text}')")
                    suggested_alts.append(f"a:has-text('{clean_text}')")
            if ev_name:
                suggested_alts.append(f"[name='{ev_name}']")

            for alt in ev_alts:
                if alt not in suggested_alts and alt != suggested_sel:
                    suggested_alts.append(alt)

            interaction = "button"

        if not suggested_sel:
            continue

        # Filtrer les alts vides ou dupliques du selecteur principal
        suggested_alts = [a for a in suggested_alts if a and a != suggested_sel]
        # Limiter a 5 alternatives
        suggested_alts = suggested_alts[:5]

        suggestions.append({
            "event_selector": ev_selector,
            "suggested_key": key,
            "suggested_selector": suggested_sel,
            "suggested_alts": suggested_alts,
            "interaction": interaction,
        })

    return suggestions


# ---------------------------------------------------------------------------
# Affichage console
# ---------------------------------------------------------------------------

def print_report(diff_result: Dict, suggest: bool = False) -> None:
    """
    Affiche le rapport de diff avec couleurs ANSI.

    Args:
        diff_result: resultat de diff_session_vs_config.
        suggest: si True, affiche aussi les suggestions de selecteurs.
    """
    C = Colors

    print()
    print(f"{C.BOLD}{C.HEADER}{'=' * 70}{C.RESET}")
    print(f"{C.BOLD}{C.HEADER}  DIFF SESSION vs SITE_CONFIG{C.RESET}")
    print(f"{C.BOLD}{C.HEADER}{'=' * 70}{C.RESET}")
    print()

    score = diff_result["coverage_score"]
    covered = diff_result["covered_events"]
    uncovered = diff_result["uncovered_events"]
    unused = diff_result["unused_selectors"]

    # Score global
    if score >= 80:
        score_color = C.GREEN
    elif score >= 50:
        score_color = C.YELLOW
    else:
        score_color = C.RED
    print(f"  {C.BOLD}Score de couverture: {score_color}{score:.1f}%{C.RESET}")
    print()

    # Resume
    total_events = len(covered) + len(uncovered)
    print(f"  Evenements pertinents (input + click): {C.BOLD}{total_events}{C.RESET}")
    print(f"  Selecteurs dans le config:             {C.BOLD}{len(covered) + len(unused)}{C.RESET}")
    print()

    # Section verte : evenements couverts
    print(f"{C.GREEN}{C.BOLD}  EVENEMENTS COUVERTS ({len(covered)}){C.RESET}")
    print(f"{C.GREEN}  {'-' * 50}{C.RESET}")
    if covered:
        for ev in covered:
            ev_type_label = "INPUT" if ev["event_type"] == "input" else "CLICK"
            name_info = f" [{ev['element_name']}]" if ev.get("element_name") else ""
            print(f"    {C.GREEN}[OK]{C.RESET} {ev_type_label}{name_info}")
            print(f"         session:  {ev['event_selector'][:60]}")
            print(f"         config:   {ev['matched_config_key']} -> {ev['matched_config_selector'][:60]}")
    else:
        print(f"    {C.YELLOW}(aucun){C.RESET}")
    print()

    # Section rouge : evenements non couverts
    print(f"{C.RED}{C.BOLD}  EVENEMENTS NON COUVERTS ({len(uncovered)}){C.RESET}")
    print(f"{C.RED}  {'-' * 50}{C.RESET}")
    if uncovered:
        for ev in uncovered:
            ev_type_label = "INPUT" if ev["event_type"] == "input" else "CLICK"
            name_info = f" [{ev.get('element_name', '')}]" if ev.get("element_name") else ""
            label_info = f" label=\"{ev['field_label']}\"" if ev.get("field_label") else ""
            text_info = f" text=\"{ev['element_text'][:30]}\"" if ev.get("element_text") else ""
            print(f"    {C.RED}[MANQUE]{C.RESET} {ev_type_label}{name_info}{label_info}{text_info}")
            print(f"             selector: {ev['event_selector'][:70]}")
    else:
        print(f"    {C.GREEN}(tous couverts){C.RESET}")
    print()

    # Section jaune : selecteurs non utilises
    print(f"{C.YELLOW}{C.BOLD}  SELECTEURS NON UTILISES ({len(unused)}){C.RESET}")
    print(f"{C.YELLOW}  {'-' * 50}{C.RESET}")
    if unused:
        for sel in unused:
            print(f"    {C.YELLOW}[?]{C.RESET} {sel['config_key']}: {sel['selector'][:60]}")
            if sel.get("interaction"):
                print(f"         interaction: {sel['interaction']}")
    else:
        print(f"    {C.GREEN}(tous utilises){C.RESET}")
    print()

    # Suggestions si demandees
    if suggest and uncovered:
        suggestions = suggest_selectors_for_uncovered(uncovered)
        if suggestions:
            print(f"{C.CYAN}{C.BOLD}  SUGGESTIONS DE SELECTEURS ({len(suggestions)}){C.RESET}")
            print(f"{C.CYAN}  {'-' * 50}{C.RESET}")
            for s in suggestions:
                print(f"    {C.CYAN}[+]{C.RESET} \"{s['suggested_key']}\": {{")
                print(f"          \"selector\": \"{s['suggested_selector']}\",")
                if s["suggested_alts"]:
                    alts_str = ", ".join(f'"{a}"' for a in s["suggested_alts"])
                    print(f"          \"selector_alt\": [{alts_str}],")
                print(f"          \"interaction\": \"{s['interaction']}\"")
                print(f"        }}")
            print()

    print(f"{C.BOLD}{C.HEADER}{'=' * 70}{C.RESET}")
    print()


# ---------------------------------------------------------------------------
# Point d'entree CLI
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        prog="diff_config",
        description="Compare une session d'enregistrement avec un site_config genere.",
        epilog="Exemple: python scripts/diff_config.py --session recordings/xxx/session.json --config site_configs/xxx.json --suggest",
    )
    parser.add_argument(
        "--session", "-s",
        required=True,
        help="Chemin vers le fichier session JSON (output du recorder).",
    )
    parser.add_argument(
        "--config", "-c",
        required=True,
        help="Chemin vers le fichier site_config JSON.",
    )
    parser.add_argument(
        "--suggest",
        action="store_true",
        default=False,
        help="Proposer des selecteurs pour les evenements non couverts.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        default=False,
        help="Sortie au format JSON (pour integration CI / scripts).",
    )

    args = parser.parse_args()

    try:
        session_events = load_session(args.session)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as e:
        print(f"Erreur session: {e}", file=sys.stderr)
        return 1

    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as e:
        print(f"Erreur config: {e}", file=sys.stderr)
        return 1

    result = diff_session_vs_config(session_events, config)

    if args.suggest:
        result["suggestions"] = suggest_selectors_for_uncovered(result["uncovered_events"])

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print_report(result, suggest=args.suggest)

    return 0


def diff_configs(config_a: Dict, config_b: Dict) -> Dict:
    """Compare deux site_configs (#25). Retourne selecteurs ajoutes/supprimes/modifies."""
    sel_a = config_a.get("selectors", {})
    sel_b = config_b.get("selectors", {})
    keys_a = set(sel_a.keys())
    keys_b = set(sel_b.keys())

    added = sorted(keys_b - keys_a)
    removed = sorted(keys_a - keys_b)
    changed = []
    unchanged = []
    for key in sorted(keys_a & keys_b):
        a_sel = sel_a[key].get("selector", "") if isinstance(sel_a[key], dict) else sel_a[key]
        b_sel = sel_b[key].get("selector", "") if isinstance(sel_b[key], dict) else sel_b[key]
        if a_sel != b_sel:
            changed.append({"name": key, "old": a_sel, "new": b_sel})
        else:
            unchanged.append(key)

    # Phases diff
    phases_a = config_a.get("phases_order", [])
    phases_b = config_b.get("phases_order", [])

    return {
        "added": added,
        "removed": removed,
        "changed": changed,
        "unchanged": unchanged,
        "phases_a": phases_a,
        "phases_b": phases_b,
        "count_a": len(sel_a),
        "count_b": len(sel_b),
    }


def print_config_diff(result: Dict):
    """Affiche le diff entre 2 configs."""
    print(f"\n{Colors.BOLD}  CONFIG DIFF{Colors.RESET}")
    print(f"  Config A: {result['count_a']} selecteurs, {len(result['phases_a'])} phases")
    print(f"  Config B: {result['count_b']} selecteurs, {len(result['phases_b'])} phases\n")

    if result["added"]:
        print(f"  {Colors.GREEN}Ajoutes (+{len(result['added'])}):{Colors.RESET}")
        for name in result["added"]:
            print(f"    + {name}")
    if result["removed"]:
        print(f"  {Colors.RED}Supprimes (-{len(result['removed'])}):{Colors.RESET}")
        for name in result["removed"]:
            print(f"    - {name}")
    if result["changed"]:
        print(f"  {Colors.YELLOW}Modifies ({len(result['changed'])}):{Colors.RESET}")
        for c in result["changed"]:
            print(f"    ~ {c['name']}: {c['old'][:40]} -> {c['new'][:40]}")
    if result["unchanged"]:
        print(f"  {Colors.CYAN}Inchanges: {len(result['unchanged'])}{Colors.RESET}")
    print()


if __name__ == "__main__":
    # Support --config2 pour diff config-vs-config (#25)
    if "--config2" in sys.argv:
        idx = sys.argv.index("--config2")
        config2_path = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else None
        config1_path = None
        for i, a in enumerate(sys.argv):
            if a in ("--config", "-c") and i + 1 < len(sys.argv):
                config1_path = sys.argv[i + 1]
                break
        if config1_path and config2_path:
            ca = load_config(config1_path)
            cb = load_config(config2_path)
            result = diff_configs(ca, cb)
            if "--json" in sys.argv:
                print(json.dumps(result, indent=2, ensure_ascii=False))
            else:
                print_config_diff(result)
            sys.exit(0)
        else:
            print("Usage: --config A.json --config2 B.json", file=sys.stderr)
            sys.exit(1)
    sys.exit(main())
