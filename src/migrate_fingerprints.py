#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de migration des fingerprints vers la nouvelle structure.

Convertit les anciens fingerprints (Firefox uniquement) vers la nouvelle structure
avec common/chrome/camoufox pour supporter les deux navigateurs.

Usage:
    python migrate_fingerprints.py [--dry-run]
"""

import sys
import json
import shutil
from pathlib import Path
from datetime import datetime

# Ajouter le dossier src au path
sys.path.insert(0, str(Path(__file__).parent))

from core import Colors, PROFILES_DIR, print_header


def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé (addons_loader), sinon default."""
    try:
        from addons_loader import get_i18n_message
        return get_i18n_message(key, default) or default
    except Exception:
        return default

def generate_chrome_ua_from_firefox(firefox_ua: str) -> str:
    """Génère un User-Agent Chrome à partir d'un User-Agent Firefox."""
    if "Android" in firefox_ua:
        return "Mozilla/5.0 (Linux; Android 11; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Mobile Safari/537.36"
    elif "Macintosh" in firefox_ua or "Mac OS" in firefox_ua:
        return "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
    elif "Linux" in firefox_ua and "Android" not in firefox_ua:
        return "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"
    else:
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0.0.0 Safari/537.36"


def migrate_fingerprint(old_fp: dict) -> dict:
    """
    Convertit un ancien fingerprint vers la nouvelle structure.
    
    Ancien format:
    {
        "userAgent": "...Firefox...",
        "platform": "Win32",
        "screen": {...},
        ...
    }
    
    Nouveau format:
    {
        "common": {
            "platform": "Win32",
            "screen": {...},
            "window": {...},
            "hardwareConcurrency": 8,
            ...
        },
        "chrome": {
            "userAgent": "...Chrome...",
            "vendor": "Google Inc.",
            "productSub": "20030107",
            "webGl:vendor": "Google Inc. (...)",
            "webGl:renderer": "ANGLE (...)"
        },
        "camoufox": {
            "userAgent": "...Firefox...",
            "vendor": "",
            "productSub": "20100101",
            "webGl:vendor": "...",
            "webGl:renderer": "..."
        }
    }
    """
    if not old_fp:
        return old_fp
    
    # Si déjà migré (a une section common, chrome ou camoufox)
    if "common" in old_fp or "chrome" in old_fp:
        return old_fp
    
    # Extraire les valeurs communes
    common = {}
    chrome = {}
    camoufox = {}
    
    # Valeurs communes (partagées entre les navigateurs)
    common_keys = ["platform", "screen", "window", "hardwareConcurrency", 
                   "deviceMemory", "devicePixelRatio", "maxTouchPoints"]
    
    for key in common_keys:
        if key in old_fp:
            common[key] = old_fp[key]
    
    # User-Agent Firefox (original)
    firefox_ua = old_fp.get("userAgent", "")
    camoufox["userAgent"] = firefox_ua
    camoufox["vendor"] = ""
    camoufox["productSub"] = "20100101"
    
    # WebGL Firefox
    if "webGl:vendor" in old_fp:
        camoufox["webGl:vendor"] = old_fp["webGl:vendor"]
    if "webGl:renderer" in old_fp:
        camoufox["webGl:renderer"] = old_fp["webGl:renderer"]
    
    # Générer les valeurs Chrome
    chrome["userAgent"] = generate_chrome_ua_from_firefox(firefox_ua)
    chrome["vendor"] = "Google Inc."
    chrome["productSub"] = "20030107"
    
    # WebGL Chrome (format ANGLE)
    webgl_vendor = old_fp.get("webGl:vendor", "")
    webgl_renderer = old_fp.get("webGl:renderer", "")
    if webgl_vendor:
        chrome["webGl:vendor"] = f"Google Inc. ({webgl_vendor})"
    if webgl_renderer:
        chrome["webGl:renderer"] = f"ANGLE ({webgl_vendor}, {webgl_renderer} Direct3D11 vs_5_0 ps_5_0)"
    
    # Conserver la date de génération
    if "generated_at" in old_fp:
        common["generated_at"] = old_fp["generated_at"]
    
    # Ajouter la date de migration
    common["migrated_at"] = datetime.now().isoformat()
    
    return {
        "common": common,
        "chrome": chrome,
        "camoufox": camoufox
    }


def migrate_profile(profile_path: Path, dry_run: bool = False) -> bool:
    """Migre un profil vers la nouvelle structure de fingerprint."""
    metadata_path = profile_path / "metadata.json"
    
    if not metadata_path.exists():
        return False
    
    try:
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
    except Exception as e:
        print(f"  {Colors.RED}[!] {_msg('fp_error_read', 'Erreur lecture: {err}').format(err=e)}{Colors.RESET}")
        return False
    
    modified = False
    
    # Profils unifiés avec devices
    if "devices" in metadata:
        for device_key in ["desktop", "mobile"]:
            if device_key in metadata["devices"]:
                device = metadata["devices"][device_key]
                if "fingerprint" in device:
                    old_fp = device["fingerprint"]
                    
                    # Vérifier si déjà migré
                    if "common" in old_fp or "chrome" in old_fp:
                        print(f"  {Colors.YELLOW}[~] {_msg('fp_device_migrated', '{device}: migré').format(device=device_key)}: {_msg('fp_already_migrated', 'déjà migré')}{Colors.RESET}")
                        continue
                    
                    new_fp = migrate_fingerprint(old_fp)
                    
                    if not dry_run:
                        metadata["devices"][device_key]["fingerprint"] = new_fp
                    
                    modified = True
                    print(f"  {Colors.GREEN}[+] {_msg('fp_device_migrated', '{device}: migré').format(device=device_key)}{Colors.RESET}")
                    
                    # Afficher les User-Agents
                    print(f"      Chrome: {new_fp['chrome']['userAgent'][:60]}...")
                    print(f"      Camoufox: {new_fp['camoufox']['userAgent'][:60]}...")
    
    # Anciens profils avec fingerprint à la racine
    elif "fingerprint" in metadata:
        old_fp = metadata["fingerprint"]
        
        if "common" in old_fp or "chrome" in old_fp:
            print(f"  {Colors.YELLOW}[~] déjà migré{Colors.RESET}")
        else:
            new_fp = migrate_fingerprint(old_fp)
            
            if not dry_run:
                metadata["fingerprint"] = new_fp
            
            modified = True
            print(f"  {Colors.GREEN}[+] {_msg('fp_migrated', 'migré')}{Colors.RESET}")
    
    # Sauvegarder si modifié
    if modified and not dry_run:
        # Backup
        backup_path = metadata_path.with_suffix('.json.backup')
        shutil.copy(metadata_path, backup_path)
        
        # Sauvegarder
        with open(metadata_path, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)
        
        print(f"  {Colors.CYAN}[*] {_msg('fp_saved', 'Sauvegardé (backup: {name})').format(name=backup_path.name)}{Colors.RESET}")
    
    return modified


def main():
    """Point d'entrée principal."""
    try:
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    dry_run = "--dry-run" in sys.argv
    
    print_header(_msg("fp_title", "MIGRATION FINGERPRINTS"))
    
    if dry_run:
        print(f"\n{Colors.YELLOW}[!] {_msg('fp_dry_run', 'MODE DRY-RUN - Aucune modification ne sera effectuée')}{Colors.RESET}\n")
    else:
        print(f"\n{Colors.CYAN}[*] {_msg('fp_intro', 'Migration des fingerprints vers la nouvelle structure')}{Colors.RESET}")
        print(f"{Colors.CYAN}    {_msg('fp_intro_sub', '(common/chrome/camoufox)')}{Colors.RESET}\n")
    
    # Lister les profils
    if not PROFILES_DIR.exists():
        print(f"{Colors.RED}[!] {_msg('fp_profiles_dir_not_found', 'Dossier profiles non trouvé: {path}').format(path=PROFILES_DIR)}{Colors.RESET}")
        return
    
    profiles = [p for p in PROFILES_DIR.iterdir() if p.is_dir() and (p / "metadata.json").exists()]
    
    if not profiles:
        print(f"{Colors.YELLOW}[!] {_msg('fp_no_profiles', 'Aucun profil trouvé')}{Colors.RESET}")
        return
    
    print(f"{Colors.WHITE}{_msg('fp_profiles_found', 'Profils trouvés: {count}').format(count=len(profiles))}{Colors.RESET}\n")
    
    migrated = 0
    skipped = 0
    
    for profile_path in sorted(profiles):
        print(f"\n{Colors.BOLD}[{profile_path.name}]{Colors.RESET}")
        
        if migrate_profile(profile_path, dry_run):
            migrated += 1
        else:
            skipped += 1
    
    # Résumé
    print(f"\n{Colors.GREEN}{'='*60}{Colors.RESET}")
    print(f"{Colors.GREEN}{_msg('fp_migration_done', 'Migration terminée !')}{Colors.RESET}")
    print(f"  {_msg('fp_migrated_count', 'Migrés: {count}').format(count=migrated)}")
    print(f"  {_msg('fp_skipped_count', 'Ignorés/déjà migrés: {count}').format(count=skipped)}")
    
    if dry_run:
        print(f"\n{Colors.YELLOW}{_msg('fp_apply_hint', 'Pour appliquer les modifications, relancez sans --dry-run')}{Colors.RESET}")


if __name__ == "__main__":
    main()
