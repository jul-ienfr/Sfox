#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI unifié (sections 43 et 49 du plan) : point d'entrée unique pour les commandes.
À lancer depuis la racine du projet : python scripts/cli.py <sous-commande> [options...]

Sous-commandes :
  record      Lancer le Site Recorder (--url pour préremplir l'URL)
  generate    Générer site_config depuis auto.json (--auto fichier, --report, --strict)
  checkout    Lancer le checkout (menu interactif)
  backup      Sauvegarde site_configs/ (et optionnellement data/, profiles/)
  diff        Comparer deux site_config (addon-diff)
  diff-session Comparer une session d'enregistrement vs un site_config (couverture)
  merge       Fusionner base + override (addon-diff) ; --out pour écrire le résultat
  lint        Lint d'une config site (addon-lint)
  validate    Valider les sélecteurs d'une config (option --live pour navigateur)
  verify-env  Vérification environnement ; --site-configs pour valider chaque config
  export      Exporter un site_config en YAML ou JSON (plan §55) ; --format yaml|json, --out FICHIER
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
SRC = ROOT / "src"


def _run(script_name: str, args: list) -> int:
    """Exécute un script du dossier scripts/ avec les arguments donnés. Retourne le code de sortie."""
    cmd = [sys.executable, str(SCRIPTS / script_name)] + args
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def _run_src(script_name: str, args: list) -> int:
    """Exécute un script du dossier src/ avec les arguments donnés. Retourne le code de sortie."""
    cmd = [sys.executable, str(SRC / script_name)] + args
    return subprocess.run(cmd, cwd=str(ROOT)).returncode


def cmd_record(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("--url", type=str, default="", help="URL de départ (écrite dans lien.txt pour le recorder)")
    p = parser.parse_args(args.unknown)
    if p.url:
        lien_file = ROOT / "lien.txt"
        try:
            lien_file.write_text(p.url.strip(), encoding="utf-8")
        except Exception:
            pass
    return _run_src("site_recorder.py", [])


def cmd_generate(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("--auto", type=str, default="", help="Fichier auto.json (sinon menu interactif)")
    parser.add_argument("--merge-sessions", nargs="+", default=[], metavar="FILE", help="Fusionner plusieurs session/auto JSON puis générer (plan §50)")
    parser.add_argument("--report", action="store_true", help="Générer rapport diagnostic")
    parser.add_argument("--strict", action="store_true", help="Validation stricte (score 100 requis)")
    parser.add_argument("--preserve-comments", action="store_true", help="Préserver les _comment du fichier existant (plan §52)")
    parser.add_argument("--minimal", action="store_true", help="Générer une config minimale depuis le template (plan §54)")
    p = parser.parse_args(args.unknown)
    a = []
    if p.auto:
        a.extend(["--auto", p.auto])
    if p.minimal:
        a.append("--minimal")
    if getattr(p, "merge_sessions", []):
        a.append("--merge-sessions")
        a.extend(p.merge_sessions)
    if p.report:
        a.append("--report")
    if p.strict:
        a.append("--strict")
    if p.preserve_comments:
        a.append("--preserve-comments")
    return _run_src("auto_to_site_config.py", a)


def cmd_checkout(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    return _run_src("checkout_runner.py", [])


def cmd_backup(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("--data", action="store_true", help="Inclure data/")
    parser.add_argument("--profiles", action="store_true", help="Inclure profiles/")
    parser.add_argument("--out", type=str, default="backups", help="Dossier de destination")
    p = parser.parse_args(args.unknown)
    a = ["--out", p.out]
    if p.data:
        a.append("--data")
    if p.profiles:
        a.append("--profiles")
    return _run("backup_configs.py", a)


def cmd_diff(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("old", help="Ancien fichier site_config (ex. site_configs/norev.json)")
    parser.add_argument("new", help="Nouveau fichier site_config")
    parser.add_argument("--json", action="store_true", help="Sortie JSON")
    p = parser.parse_args(args.unknown)
    a = [p.old, p.new]
    if p.json:
        a.append("--json")
    return _run("diff_config_v1.py", a)


def cmd_diff_session(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("--session", "-s", required=True, help="Fichier session JSON (output du recorder)")
    parser.add_argument("--config", "-c", required=True, help="Fichier site_config JSON")
    parser.add_argument("--suggest", action="store_true", help="Proposer des sélecteurs pour les événements non couverts")
    parser.add_argument("--json", action="store_true", help="Sortie JSON")
    p = parser.parse_args(args.unknown)
    a = ["--session", p.session, "--config", p.config]
    if p.suggest:
        a.append("--suggest")
    if p.json:
        a.append("--json")
    return _run("diff_config.py", a)


def cmd_lint(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("config", help="Fichier site_config (ex. site_configs/norev.json)")
    p = parser.parse_args(args.unknown)
    return _run("lint_config.py", [p.config])


def cmd_validate(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("config", help="Fichier site_config")
    parser.add_argument("--live", nargs="?", const="", metavar="URL", help="Test navigateur (optionnel URL)")
    parser.add_argument("--no-headless", action="store_true", help="Afficher le navigateur (avec --live)")
    parser.add_argument("--json", action="store_true", help="Sortie JSON")
    p = parser.parse_args(args.unknown)
    a = [p.config]
    if p.live is not None:
        a.append("--live")
        if p.live:
            a.append(p.live)
    if p.no_headless:
        a.append("--no-headless")
    if p.json:
        a.append("--json")
    return _run("validate_selectors.py", a)


def cmd_merge(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("base", help="Fichier site_config de base")
    parser.add_argument("override", help="Fichier site_config override")
    parser.add_argument("--out", type=str, default="", help="Fichier de sortie (sinon stdout)")
    p = parser.parse_args(args.unknown)
    a = [p.base, p.override]
    if p.out:
        a.extend(["--out", p.out])
    return _run("merge_config.py", a)


def cmd_verify_env(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("--site-configs", action="store_true", help="Valider chaque site_config")
    p = parser.parse_args(args.unknown)
    a = ["--site-configs"] if p.site_configs else []
    return _run("verify_environment.py", a)


def cmd_export(parser: argparse.ArgumentParser, args: argparse.Namespace) -> int:
    parser.add_argument("config", help="Fichier site_config (ex. site_configs/norev.json)")
    parser.add_argument("--format", "-f", choices=["json", "yaml"], default=None, help="Format de sortie (défaut: inverse de l'entrée)")
    parser.add_argument("--out", "-o", type=str, default=None, help="Fichier de sortie (sinon stdout)")
    p = parser.parse_args(args.unknown)
    a = [p.config]
    if p.format:
        a.extend(["--format", p.format])
    if p.out:
        a.extend(["--out", p.out])
    return _run("export_site_config.py", a)


def main():
    ap = argparse.ArgumentParser(
        prog="python scripts/cli.py",
        description="CLI unifié : record, generate, checkout, backup, diff, diff-session, merge, lint, validate, verify-env, export",
    )
    choices = ["record", "generate", "checkout", "backup", "diff", "diff-session", "merge", "lint", "validate", "verify-env", "export"]
    ap.add_argument("subcommand", choices=choices, help="Sous-commande")
    ap.add_argument("unknown", nargs=argparse.REMAINDER, default=[], help=argparse.SUPPRESS)
    args, _ = ap.parse_known_args()
    args.unknown = sys.argv[sys.argv.index(args.subcommand) + 1:]

    parser = argparse.ArgumentParser()
    if args.subcommand == "record":
        return cmd_record(parser, args)
    if args.subcommand == "generate":
        return cmd_generate(parser, args)
    if args.subcommand == "checkout":
        return cmd_checkout(parser, args)
    if args.subcommand == "backup":
        return cmd_backup(parser, args)
    if args.subcommand == "diff":
        return cmd_diff(parser, args)
    if args.subcommand == "diff-session":
        return cmd_diff_session(parser, args)
    if args.subcommand == "merge":
        return cmd_merge(parser, args)
    if args.subcommand == "lint":
        return cmd_lint(parser, args)
    if args.subcommand == "validate":
        return cmd_validate(parser, args)
    if args.subcommand == "verify-env":
        return cmd_verify_env(parser, args)
    if args.subcommand == "export":
        return cmd_export(parser, args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
