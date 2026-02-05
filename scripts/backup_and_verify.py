#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script one-shot (section 68, idées 65–120) : enchaîne backup puis verify-env --site-configs.
À lancer depuis la racine du projet : python scripts/backup_and_verify.py [--data] [--profiles] [--out DEST]

Options pour backup : --data, --profiles, --out (défaut : backups).
Puis exécute : python scripts/cli.py verify-env --site-configs.
Retourne le premier code de sortie non nul si une étape échoue.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


def main() -> int:
    backup_args = sys.argv[1:]  # --data, --profiles, --out DEST (passés à cli.py backup)
    cmd_backup = [sys.executable, str(SCRIPTS / "cli.py"), "backup"] + backup_args
    r1 = subprocess.run(cmd_backup, cwd=str(ROOT))
    if r1.returncode != 0:
        return r1.returncode

    cmd_verify = [sys.executable, str(SCRIPTS / "cli.py"), "verify-env", "--site-configs"]
    r2 = subprocess.run(cmd_verify, cwd=str(ROOT))
    return r2.returncode


if __name__ == "__main__":
    sys.exit(main())
