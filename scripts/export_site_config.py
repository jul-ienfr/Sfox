#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Export / conversion site_config (plan §55).
Convertit un site_config JSON vers YAML ou JSON (indenté), ou YAML vers JSON.

Usage:
  python scripts/export_site_config.py site_configs/norev.json [--format yaml|json] [--out FICHIER]
  python scripts/export_site_config.py site_configs/norev.yaml [--format json] [--out norev.json]

Sans --out : sortie sur stdout.
YAML nécessite PyYAML : pip install pyyaml
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_config(path: Path) -> dict:
    """Charge un config depuis JSON ou YAML."""
    path = path.resolve()
    if not path.exists():
        raise FileNotFoundError(f"Fichier introuvable: {path}")
    text = path.read_text(encoding="utf-8")
    suf = path.suffix.lower()
    if suf == ".json":
        return json.loads(text)
    if suf in (".yaml", ".yml"):
        try:
            import yaml
            return yaml.safe_load(text) or {}
        except ImportError:
            print("Pour lire du YAML, installez PyYAML : pip install pyyaml", file=sys.stderr)
            sys.exit(1)
    # Par défaut tenter JSON
    return json.loads(text)


def save_config(data: dict, out_path: Path, fmt: str) -> None:
    """Écrit le config en JSON ou YAML."""
    out_path = out_path.resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if fmt == "json":
        out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return
    if fmt == "yaml":
        try:
            import yaml
            out_path.write_text(yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False), encoding="utf-8")
        except ImportError:
            print("Pour exporter en YAML, installez PyYAML : pip install pyyaml", file=sys.stderr)
            sys.exit(1)
        return
    raise ValueError(f"Format non supporté: {fmt}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Export site_config JSON <-> YAML (plan §55)")
    ap.add_argument("config", help="Fichier site_config (.json ou .yaml)")
    ap.add_argument("--format", "-f", choices=["json", "yaml"], default=None, help="Format de sortie (défaut: inverse de l'entrée)")
    ap.add_argument("--out", "-o", type=str, default=None, help="Fichier de sortie (sinon stdout)")
    args = ap.parse_args()
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = (ROOT / args.config).resolve()
    try:
        data = load_config(config_path)
    except FileNotFoundError as e:
        print(e, file=sys.stderr)
        return 1
    except (json.JSONDecodeError, Exception) as e:
        print(f"Erreur lecture config: {e}", file=sys.stderr)
        return 1
    suf = config_path.suffix.lower()
    out_fmt = args.format
    if out_fmt is None:
        out_fmt = "yaml" if suf == ".json" else "json"
    if args.out is None:
        if out_fmt == "json":
            print(json.dumps(data, indent=2, ensure_ascii=False))
        else:
            try:
                import yaml
                print(yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False))
            except ImportError:
                print("Pour exporter en YAML, installez PyYAML : pip install pyyaml", file=sys.stderr)
                return 1
        return 0
    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = (ROOT / args.out).resolve()
    try:
        save_config(data, out_path, out_fmt)
    except Exception as e:
        print(f"Erreur écriture: {e}", file=sys.stderr)
        return 1
    print(f"  Exporté: {out_path} ({out_fmt})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
