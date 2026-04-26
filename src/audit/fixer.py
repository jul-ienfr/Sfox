#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de correction automatique des quick wins identifiés.
Génère des patches et suggestions de corrections.
"""

import sys
import ast
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple

# Fix encodage console Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


class QuickWinFixer:
    """Générateur de corrections pour quick wins."""
    
    def __init__(self, source_dir: Path):
        self.source_dir = source_dir
        self.fixes: List[Dict[str, Any]] = []
    
    def analyze_and_generate_fixes(self) -> List[Dict[str, Any]]:
        """Analyse et génère les corrections pour tous les quick wins."""
        
        print("=" * 80)
        print("GÉNÉRATION DES CORRECTIONS QUICK WINS")
        print("=" * 80)
        
        # Fichiers à corriger
        files_to_fix = [
            "auto_to_site_config.py",  # Boucles O(n²) et I/O dans boucles
            "core.py",  # Regex pré-compilées déjà OK, mais peut améliorer
            "checkout_runner.py",  # Imports, regex, error handling
            "injection_engine.py",  # Timeouts
        ]
        
        for filename in files_to_fix:
            file_path = self.source_dir / filename
            if file_path.exists():
                print(f"\n[Analyse] {filename}")
                fixes = self._analyze_file(file_path)
                self.fixes.extend(fixes)
                print(f"  -> {len(fixes)} corrections suggérées")
        
        print(f"\n[Total] {len(self.fixes)} corrections générées")
        return self.fixes
    
    def _analyze_file(self, file_path: Path) -> List[Dict[str, Any]]:
        """Analyse un fichier et génère les corrections."""
        fixes = []
        
        try:
            content = file_path.read_text(encoding='utf-8')
            lines = content.split('\n')
            
            # Détection et correction des patterns
            
            # 1. Imports dans fonctions
            fixes.extend(self._find_imports_in_functions(content, file_path))
            
            # 2. Regex non pré-compilées
            fixes.extend(self._find_uncompiled_regex(content, file_path))
            
            # 3. Tests d'appartenance sur listes
            fixes.extend(self._find_list_membership_tests(content, file_path))
            
            # 4. Concaténation avec +=
            fixes.extend(self._find_string_concatenations(content, file_path))
            
            # 5. Except Exception trop large
            fixes.extend(self._find_broad_excepts(content, file_path))
            
            # 6. open() dans boucles
            fixes.extend(self._find_open_in_loops(content, file_path))
            
        except Exception as e:
            print(f"  [Erreur] {e}")
        
        return fixes
    
    def _find_imports_in_functions(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Trouve les imports dans les fonctions."""
        fixes = []
        
        tree = ast.parse(content, filename=str(file_path))
        
        class ImportFinder(ast.NodeVisitor):
            def __init__(self):
                self.imports_in_func = []
                self.current_function = None
            
            def visit_FunctionDef(self, node):
                old_func = self.current_function
                self.current_function = node.name
                self.generic_visit(node)
                self.current_function = old_func
            
            def visit_Import(self, node):
                if self.current_function:
                    for alias in node.names:
                        self.imports_in_func.append({
                            'line': node.lineno,
                            'function': self.current_function,
                            'module': alias.name
                        })
            
            def visit_ImportFrom(self, node):
                if self.current_function:
                    module = node.module or ''
                    for alias in node.names:
                        self.imports_in_func.append({
                            'line': node.lineno,
                            'function': self.current_function,
                            'module': f'{module}.{alias.name}'
                        })
        
        finder = ImportFinder()
        finder.visit(tree)
        
        for imp in finder.imports_in_func:
            fixes.append({
                'file': file_path.name,
                'line': imp['line'],
                'function': imp['function'],
                'type': 'import_in_function',
                'severity': 'medium',
                'description': f"Import '{imp['module']}' dans la fonction '{imp['function']}'",
                'fix': f"Déplacer 'import {imp['module']}' au niveau module (en haut du fichier)",
                'effort': 'quick'
            })
        
        return fixes
    
    def _find_uncompiled_regex(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Trouve les re.compile() qui devraient être au niveau module."""
        fixes = []
        lines = content.split('\n')
        
        # Trouver tous les re.compile
        for i, line in enumerate(lines, 1):
            if 're.compile(' in line:
                # Vérifier si c'est déjà au niveau module
                stripped = line.strip()
                # Si ce n'est pas indenté, c'est déjà au niveau module
                if stripped.startswith('re.compile(') or not stripped.startswith(' '):
                    continue
                
                # Vérifier si c'est dans une fonction
                indent = len(line) - len(line.lstrip())
                if indent > 0:
                    # Trouver le nom de la variable
                    match = re.search(r'(\w+)\s*=\s*re\.compile\(', line)
                    if match:
                        var_name = match.group(1)
                        fixes.append({
                            'file': file_path.name,
                            'line': i,
                            'function': 'unknown',
                            'type': 'uncompiled_regex',
                            'severity': 'low',
                            'description': f"re.compile() pour '{var_name}' dans une fonction",
                            'fix': f"Déplacer '{var_name} = re.compile(...)' au niveau module",
                            'code_before': line.strip(),
                            'code_after': f"# Au niveau module: _{var_name.upper()}_PATTERN = re.compile(...)",
                            'effort': 'quick'
                        })
        
        return fixes
    
    def _find_list_membership_tests(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Trouve les tests d'appartenance sur listes."""
        fixes = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Pattern: if x in [ ... ]
            match = re.search(r'(\w+)\s+in\s+\[([^\]]+)\]', line)
            if match:
                var = match.group(1)
                list_content = match.group(2)
                if ',' in list_content:  # Plus d'un élément
                    fixes.append({
                        'file': file_path.name,
                        'line': i,
                        'function': 'unknown',
                        'type': 'list_membership',
                        'severity': 'medium',
                        'description': f"Test d'appartenance sur liste (O(n))",
                        'fix': f"Convertir la liste en set pour O(1)",
                        'code_before': f"if {var} in [{list_content}]",
                        'code_after': f"_ALLOWED_VALUES = {{{list_content}}}  # Au niveau module\nif {var} in _ALLOWED_VALUES",
                        'effort': 'quick'
                    })
        
        return fixes
    
    def _find_string_concatenations(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Trouve les concaténations avec +=."""
        fixes = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines, 1):
            # Pattern: var += "... "
            if '+=' in line and '"' in line:
                match = re.search(r'(\w+)\s*\+=\s*["\']', line)
                if match:
                    var = match.group(1)
                    fixes.append({
                        'file': file_path.name,
                        'line': i,
                        'function': 'unknown',
                        'type': 'string_concat',
                        'severity': 'low',
                        'description': f"Concaténation avec += pour '{var}'",
                        'fix': "Utiliser str.join() ou StringIO",
                        'code_before': line.strip(),
                        'code_after': f"# Utiliser: {var} = '\\n'.join(items)",
                        'effort': 'low'
                    })
        
        return fixes
    
    def _find_broad_excepts(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Trouve les except Exception trop larges."""
        fixes = []
        
        tree = ast.parse(content, filename=str(file_path))
        
        class ExceptFinder(ast.NodeVisitor):
            def __init__(self):
                self.broad_excepts = []
            
            def visit_ExceptHandler(self, node):
                if node.type is None:
                    self.broad_excepts.append({
                        'line': node.lineno,
                        'type': 'bare_except',
                        'description': 'Bare except: attrape toutes les exceptions'
                    })
                elif isinstance(node.type, ast.Name) and node.type.id == 'Exception':
                    self.broad_excepts.append({
                        'line': node.lineno,
                        'type': 'exception_too_broad',
                        'description': 'Exception trop large'
                    })
                self.generic_visit(node)
        
        finder = ExceptFinder()
        finder.visit(tree)
        
        for exc in finder.broad_excepts:
            fixes.append({
                'file': file_path.name,
                'line': exc['line'],
                'function': 'unknown',
                'type': exc['type'],
                'severity': 'high' if exc['type'] == 'bare_except' else 'medium',
                'description': exc['description'],
                'fix': "Spécifier les exceptions précises (FileNotFoundError, ValueError, etc.)",
                'effort': 'quick'
            })
        
        return fixes
    
    def _find_open_in_loops(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Trouve les appels open() dans les boucles."""
        fixes = []
        
        tree = ast.parse(content, filename=str(file_path))
        
        class OpenInLoopFinder(ast.NodeVisitor):
            def __init__(self):
                self.opens_in_loop = []
                self.in_loop = False
            
            def visit_For(self, node):
                old = self.in_loop
                self.in_loop = True
                self.generic_visit(node)
                self.in_loop = old
            
            def visit_While(self, node):
                old = self.in_loop
                self.in_loop = True
                self.generic_visit(node)
                self.in_loop = old
            
            def visit_Call(self, node):
                if self.in_loop and isinstance(node.func, ast.Name) and node.func.id == 'open':
                    self.opens_in_loop.append({
                        'line': node.lineno,
                        'description': 'Appel open() dans une boucle'
                    })
                self.generic_visit(node)
        
        finder = OpenInLoopFinder()
        finder.visit(tree)
        
        for open_call in finder.opens_in_loop:
            fixes.append({
                'file': file_path.name,
                'line': open_call['line'],
                'function': 'unknown',
                'type': 'open_in_loop',
                'severity': 'high',
                'description': open_call['description'],
                'fix': "Ouvrir le fichier une seule fois avant la boucle",
                'effort': 'low'
            })
        
        return fixes
    
    def generate_patch_report(self) -> str:
        """Génère un rapport des corrections à appliquer."""
        
        if not self.fixes:
            return "Aucune correction à générer."
        
        report = ["# RAPPORT DES CORRECTIONS SUGGÉRÉES\n"]
        
        # Grouper par fichier
        by_file: Dict[str, List[Dict]] = {}
        for fix in self.fixes:
            file = fix['file']
            if file not in by_file:
                by_file[file] = []
            by_file[file].append(fix)
        
        # Trier par sévérité
        severity_order = {'high': 0, 'medium': 1, 'low': 2}
        
        for filename, fixes in sorted(by_file.items()):
            fixes.sort(key=lambda f: severity_order.get(f['severity'], 99))
            
            report.append(f"\n## {filename}\n")
            report.append(f"**{len(fixes)} correction(s)**\n")
            
            for i, fix in enumerate(fixes, 1):
                severity_symbol = {'high': '🔴', 'medium': '🟠', 'low': '🟡'}.get(fix['severity'], '⚪')
                report.append(f"\n### {i}. {severity_symbol} {fix['description']} (Ligne {fix['line']})")
                report.append(f"**Type:** {fix['type']}")
                report.append(f"**Effort:** {fix['effort']}")
                report.append(f"\n**Correction:** {fix['fix']}")
                if 'code_before' in fix:
                    report.append(f"\n```python")
                    report.append(f"# AVANT")
                    report.append(fix['code_before'])
                    if 'code_after' in fix:
                        report.append(f"\n# APRÈS")
                        report.append(fix['code_after'])
                    report.append(f"```")
        
        return "\n".join(report)


def main():
    """Point d'entrée principal."""
    BASE_DIR = Path(__file__).parent.parent.parent
    SRC_DIR = BASE_DIR / "src"
    
    fixer = QuickWinFixer(SRC_DIR)
    fixes = fixer.analyze_and_generate_fixes()
    
    if fixes:
        print("\n" + "=" * 80)
        print("RAPPORT DES CORRECTIONS")
        print("=" * 80)
        
        report = fixer.generate_patch_report()
        print(report)
        
        # Sauvegarder le rapport
        from datetime import datetime
        AUDIT_DIR = BASE_DIR / "audit_reports"
        AUDIT_DIR.mkdir(exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = AUDIT_DIR / f"quick_wins_fixes_{timestamp}.md"
        report_file.write_text(report, encoding='utf-8')
        
        print(f"\n\nRapport sauvegardé: {report_file}")
    else:
        print("Aucune correction à appliquer.")
    
    print("=" * 80)


if __name__ == "__main__":
    main()
