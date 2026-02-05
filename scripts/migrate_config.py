#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Migration de configurations - Sections 12 & 107
Permet de migrer les configs d'une version à une autre.
"""

import json
from pathlib import Path
from typing import Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent


def migrate_v1_0_to_v1_1(config: Dict[str, Any]) -> Dict[str, Any]:
    """Migrer config v1.0 → v1.1: ajouter phase_element_wait_ms."""
    if config.get("config_version") != "1.0":
        return config
    
    # Ajouter champ manquant
    if "execution_settings" not in config:
        config["execution_settings"] = {}
    
    if "phase_element_wait_ms" not in config["execution_settings"]:
        config["execution_settings"]["phase_element_wait_ms"] = 1000
    
    config["config_version"] = "1.1"
    return config


def migrate_v1_1_to_v1_2(config: Dict[str, Any]) -> Dict[str, Any]:
    """Migrer config v1.1 → v1.2: renommer phase_5_ready_timeout_ms."""
    if config.get("config_version") != "1.1":
        return config
    
    if "execution_settings" not in config:
        config["execution_settings"] = {}
    
    # Renommer si présent
    if "phase_5_ready_timeout_ms" in config["execution_settings"]:
        config["execution_settings"]["payment_ready_timeout_ms"] = \
            config["execution_settings"].pop("phase_5_ready_timeout_ms")
    
    config["config_version"] = "1.2"
    return config


def get_migration_chain(from_version: str, to_version: str):
    """Retourne la chaîne de migrations à appliquer."""
    migrations = {
        ("1.0", "1.1"): migrate_v1_0_to_v1_1,
        ("1.1", "1.2"): migrate_v1_1_to_v1_2,
    }
    
    chain = []
    current = from_version
    
    while current != to_version:
        key = (current, None)  # Chercher migration suivante
        for (src, dst), func in migrations.items():
            if src == current:
                chain.append(func)
                current = dst
                break
        else:
            raise ValueError(f"Aucune migration trouvée depuis v{current}")
    
    return chain


def migrate_config_file(config_path: str, target_version: str = "1.2") -> bool:
    """
    Migrer un fichier de configuration.
    
    Args:
        config_path: Chemin fichier config
        target_version: Version cible
    
    Returns:
        True si migration réussie, False sinon
    """
    path = Path(config_path)
    if not path.is_absolute():
        path = BASE_DIR / config_path
    
    if not path.exists():
        print(f"❌ Fichier introuvable: {path}")
        return False
    
    try:
        with open(path, 'r', encoding='utf-8') as f:
            config = json.load(f)
    except json.JSONDecodeError as e:
        print(f"❌ JSON invalide: {e}")
        return False
    
    current_version = config.get("config_version", "1.0")
    
    if current_version == target_version:
        print(f"✅ Config déjà en version {target_version}")
        return True
    
    try:
        chain = get_migration_chain(current_version, target_version)
        
        for migration_func in chain:
            config = migration_func(config)
            print(f"✅ Migration → {config['config_version']}")
        
        # Sauvegarder version migrée
        backup_path = path.with_suffix('.backup')
        with open(backup_path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"✅ Backup créé: {backup_path}")
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
        print(f"✅ Config migrée: {path}")
        return True
    
    except Exception as e:
        print(f"❌ Erreur migration: {e}")
        return False


def migrate_all_configs(target_version: str = "1.2") -> int:
    """Migrer tous les configs du répertoire site_configs/."""
    site_configs_dir = BASE_DIR / "site_configs"
    if not site_configs_dir.exists():
        print("❌ Répertoire site_configs/ manquant")
        return 1
    
    migrated = 0
    for config_file in site_configs_dir.glob("*.json"):
        if migrate_config_file(str(config_file), target_version):
            migrated += 1
    
    print(f"\n✅ {migrated} configs migrées")
    return 0


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        config_path = sys.argv[1]
        target = sys.argv[2] if len(sys.argv) > 2 else "1.2"
        success = migrate_config_file(config_path, target)
        sys.exit(0 if success else 1)
    else:
        sys.exit(migrate_all_configs())
