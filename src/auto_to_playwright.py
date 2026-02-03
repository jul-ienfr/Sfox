#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Auto to Playwright Generator
Génère du code Python Playwright exécutable à partir des fichiers auto.json.

Usage:
- Sélectionner un fichier auto.json depuis data/auto/
- Génère un script Python Playwright prêt à l'emploi
"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any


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


def list_auto_files():
    """Liste tous les fichiers auto.json disponibles."""
    auto_dir = get_base_dir() / "data" / "auto"
    if not auto_dir.exists():
        return []
    
    files = []
    for f in sorted(auto_dir.glob("*_auto.json"), reverse=True):
        files.append({
            "name": f.stem,
            "path": f
        })
    return files


def load_auto_json(path: Path) -> dict:
    """Charge un fichier auto.json."""
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def sanitize_function_name(name: str) -> str:
    """Convertit un nom en nom de fonction Python valide."""
    # Remplacer les caractères non valides
    result = ""
    for c in name:
        if c.isalnum():
            result += c
        elif c in "-_ ":
            result += "_"
    
    # S'assurer que ça ne commence pas par un chiffre
    if result and result[0].isdigit():
        result = "test_" + result
    
    return result.lower() or "test_auto"


def escape_string(s: str) -> str:
    """Échappe une chaîne pour Python."""
    return s.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')


def generate_playwright_code(auto_data: dict) -> str:
    """Génère le code Playwright Python à partir des données auto.json."""
    
    name = auto_data.get("name", "auto_test")
    func_name = sanitize_function_name(name)
    viewport = auto_data.get("viewport", {"width": 1920, "height": 1080})
    is_touch = auto_data.get("is_touch", False)
    device_type = auto_data.get("device_type", "desktop")
    steps = auto_data.get("steps", [])
    
    # En-tête du fichier
    code_lines = [
        '#!/usr/bin/env python3',
        '# -*- coding: utf-8 -*-',
        '"""',
        f'Test Playwright généré automatiquement',
        f'Source: {auto_data.get("source_session", "unknown")}',
        f'Généré le: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        '"""',
        '',
        'import asyncio',
        'from playwright.async_api import async_playwright, Page, expect',
        '',
        '',
    ]
    
    # Fonction principale asynchrone
    code_lines.append(f'async def {func_name}(page: Page):')
    code_lines.append(f'    """Test automatisé: {name}"""')
    code_lines.append('')
    
    # Générer le code pour chaque étape
    for step in steps:
        action = step.get("action", "")
        step_id = step.get("id", 0)
        
        if action == "goto":
            url = escape_string(step.get("url", ""))
            code_lines.append(f'    # Étape {step_id}: Navigation')
            code_lines.append(f'    await page.goto("{url}")')
            code_lines.append(f'    await page.wait_for_load_state("domcontentloaded")')
            code_lines.append('')
            
        elif action == "click":
            selector = escape_string(step.get("selector", ""))
            text = step.get("text", "")
            alternatives = step.get("selector_alternatives", [])
            wait_ms = step.get("wait_after_ms", 500)
            
            comment = f'Clic'
            if text:
                comment += f': "{text[:40]}"'
            code_lines.append(f'    # Étape {step_id}: {comment}')
            
            # Utiliser le sélecteur principal avec fallback sur les alternatives
            if alternatives:
                code_lines.append(f'    # Sélecteurs alternatifs: {alternatives[:2]}')
            
            code_lines.append(f'    await page.click("{selector}")')
            
            if wait_ms > 0:
                code_lines.append(f'    await page.wait_for_timeout({wait_ms})')
            code_lines.append('')
            
        elif action == "tap":
            # Touch/tap pour mobile
            selector = escape_string(step.get("selector", ""))
            text = step.get("text", "")
            alternatives = step.get("selector_alternatives", [])
            wait_ms = step.get("wait_after_ms", 500)
            
            comment = f'Tap (mobile)'
            if text:
                comment += f': "{text[:40]}"'
            code_lines.append(f'    # Étape {step_id}: {comment}')
            
            if alternatives:
                code_lines.append(f'    # Sélecteurs alternatifs: {alternatives[:2]}')
            
            code_lines.append(f'    await page.tap("{selector}")')
            
            if wait_ms > 0:
                code_lines.append(f'    await page.wait_for_timeout({wait_ms})')
            code_lines.append('')
            
        elif action == "fill":
            selector = escape_string(step.get("selector", ""))
            value = escape_string(step.get("value", ""))
            label = step.get("field_label", "")
            
            comment = f'Saisie'
            if label:
                comment += f' ({label[:30]})'
            code_lines.append(f'    # Étape {step_id}: {comment}')
            code_lines.append(f'    await page.fill("{selector}", "{value}")')
            code_lines.append('')
    
    # Fermer la fonction
    code_lines.append('')
    
    # Fonction de lancement
    code_lines.append('')
    code_lines.append('async def main():')
    code_lines.append('    """Lance le test avec un navigateur."""')
    code_lines.append('    async with async_playwright() as p:')
    code_lines.append('        browser = await p.chromium.launch(headless=False)')
    
    # Contexte avec ou sans touch selon le type de device
    if is_touch:
        code_lines.append(f'        # Device: {device_type} (touch enabled)')
        code_lines.append(f'        context = await browser.new_context(')
        code_lines.append(f'            viewport={{"width": {viewport.get("width", 1920)}, "height": {viewport.get("height", 1080)}}},')
        code_lines.append(f'            has_touch=True,')
        code_lines.append(f'            is_mobile=True')
        code_lines.append(f'        )')
    else:
        code_lines.append(f'        context = await browser.new_context(')
        code_lines.append(f'            viewport={{"width": {viewport.get("width", 1920)}, "height": {viewport.get("height", 1080)}}}')
        code_lines.append(f'        )')
    
    code_lines.extend([
        '        page = await context.new_page()',
        '',
        '        try:',
        f'            await {func_name}(page)',
        '            print("[OK] Test terminé avec succès")',
        '        except Exception as e:',
        '            print(f"[ERREUR] {e}")',
        '            raise',
        '        finally:',
        '            await browser.close()',
        '',
        '',
        'if __name__ == "__main__":',
        '    asyncio.run(main())',
        '',
    ])
    
    return '\n'.join(code_lines)


def save_playwright_script(code: str, output_path: Path):
    """Sauvegarde le script Playwright."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(code)
    
    return output_path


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
    print("   " + _msg("playwright_title", "GÉNÉRATEUR DE CODE PLAYWRIGHT"))
    print("   ===========================================================================")
    print("   " + _msg("playwright_desc", "Génère un script Python Playwright exécutable à partir d'un auto.json."))
    print("   ===========================================================================")
    print()
    
    # Lister les fichiers auto.json disponibles
    auto_files = list_auto_files()
    
    if not auto_files:
        print("   [!] " + _msg("playwright_no_files", "Aucun fichier auto.json trouvé dans 'data/auto/'"))
        print("       " + _msg("playwright_no_files_hint", "Lancez d'abord la conversion session -> auto.json."))
        return 1
    
    print("   " + _msg("playwright_files_available", "Fichiers auto.json disponibles :"))
    print("   ─────────────────────────────────")
    for i, f in enumerate(auto_files, 1):
        print(f"   [{i}] {f['name']}")
    print(f"   [0] {_msg('session_cancel', 'Annuler')}")
    print()
    
    # Sélection
    try:
        choice = input("   " + _msg("prompt_choice", "Votre choix :") + " ").strip()
        if choice == "0":
            print("   " + _msg("session_cancelled", "Annulé."))
            return 0
        
        idx = int(choice) - 1
        if idx < 0 or idx >= len(auto_files):
            print("   [!] " + _msg("session_invalid_choice", "Choix invalide."))
            return 1
        
        selected = auto_files[idx]
    except (ValueError, KeyboardInterrupt):
        print("\n   " + _msg("session_cancelled", "Annulé."))
        return 0
    
    print()
    print("   " + _msg("playwright_generating", "Génération depuis : {name}").format(name=selected['name']))
    print("   ─────────────────────────────────")
    
    # Charger et générer
    try:
        auto_data = load_auto_json(selected['path'])
        code = generate_playwright_code(auto_data)
        
        # Générer le nom de sortie
        output_filename = f"{selected['name']}_test.py"
        output_path = get_base_dir() / "data" / "auto" / output_filename
        
        # Sauvegarder
        save_playwright_script(code, output_path)
        
        steps_count = len(auto_data.get("steps", []))
        print("\n   [OK] " + _msg("playwright_ok_generated", "Script généré : data/auto/{filename}").format(filename=output_filename))
        print("        " + _msg("playwright_steps_converted", "{count} étapes converties en code Playwright").format(count=steps_count))
        print()
        print("   " + _msg("playwright_run_hint", "Pour exécuter : python data/auto/{filename}").format(filename=output_filename))
        print()
        
        return 0
        
    except Exception as e:
        print("   [!] " + _msg("playwright_error", "Erreur lors de la génération : {err}").format(err=e))
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
