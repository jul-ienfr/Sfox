#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Analyseur statique local - Audit sans appel API externe.
Utilise AST et pattern matching pour détecter les problèmes.
"""

import ast
import re
import json
import sys
from pathlib import Path
from datetime import datetime
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Set
from collections import defaultdict, Counter

# Fix encodage console Windows
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


@dataclass
class Issue:
    """Représente un problème détecté."""
    severity: str  # critical, high, medium, low, info
    category: str  # performance, reliability, resources, bugs, architecture
    file: str
    line: int
    function: str = ""
    issue: str = ""
    impact: str = ""
    fix: str = ""
    code_before: str = ""
    code_after: str = ""
    effort: str = "medium"  # quick, low, medium, high


class StaticAnalyzer:
    """Analyseur statique de code Python."""
    
    def __init__(self, source_dir: Path):
        self.source_dir = source_dir
        self.issues: List[Issue] = []
        self.metrics: Dict[str, Any] = {}
        self._cache: Dict[str, Any] = {}
        
        # Regex patterns pré-compilés
        self.patterns = {
            'time_sleep': re.compile(r'time\.sleep\s*\('),
            're_compile': re.compile(r're\.compile\s*\('),
            'open_call': re.compile(r'\bopen\s*\('),
            'string_concat': re.compile(r'\w+\s*\+=\s*["\']'),
            'list_append': re.compile(r'\.append\s*\('),
            'list_in': re.compile(r'in\s+\['),
            'global_var': re.compile(r'^[A-Z_][A-Z0-9_]*\s*=', re.MULTILINE),
            'bare_except': re.compile(r'except\s*:'),
            'broad_except': re.compile(r'except\s+Exception\s*:'),
            'import_in_func': re.compile(r'^\s+(import|from)\s+', re.MULTILINE),
        }
    
    def analyze_all(self) -> Dict[str, Any]:
        """Analyse tous les fichiers Python."""
        py_files = list(self.source_dir.glob("*.py"))
        
        for py_file in py_files:
            self.analyze_file(py_file)
        
        return self._generate_report()
    
    def analyze_file(self, file_path: Path) -> List[Issue]:
        """Analyse un fichier Python."""
        try:
            content = file_path.read_text(encoding='utf-8')
            tree = ast.parse(content, filename=str(file_path))
            
            visitor = AuditVisitor(str(file_path), content, self.patterns)
            visitor.visit(tree)
            
            self.issues.extend(visitor.issues)
            return visitor.issues
            
        except SyntaxError as e:
            self.issues.append(Issue(
                severity="high",
                category="bugs",
                file=str(file_path.name),
                line=e.lineno or 0,
                issue=f"Erreur de syntaxe: {e.msg}",
                impact="Le fichier ne peut pas être exécuté",
                fix="Corriger la syntaxe Python"
            ))
            return []
        except Exception as e:
            return []
    
    def _generate_report(self) -> Dict[str, Any]:
        """Génère le rapport d'audit."""
        # Compter par sévérité
        severity_counts = Counter(i.severity for i in self.issues)
        category_counts = Counter(i.category for i in self.issues)
        
        # Grouper par catégorie
        by_category = defaultdict(list)
        for issue in self.issues:
            by_category[issue.category].append({
                "severity": issue.severity,
                "file": issue.file,
                "line": issue.line,
                "function": issue.function,
                "issue": issue.issue,
                "impact": issue.impact,
                "fix": issue.fix,
                "effort": issue.effort
            })
        
        # Quick wins (high/medium severity + quick/low effort)
        quick_wins = [
            {
                "fix": i.issue,
                "impact": i.impact,
                "effort": i.effort,
                "file": i.file,
                "line": i.line
            }
            for i in self.issues
            if i.severity in ["critical", "high", "medium"] and i.effort in ["quick", "low"]
        ]
        quick_wins.sort(key=lambda x: (x["effort"], x["file"]))
        
        return {
            "summary": {
                "total_findings": len(self.issues),
                "by_severity": dict(severity_counts),
                "by_category": dict(category_counts),
                "files_analyzed": len(list(self.source_dir.glob("*.py")))
            },
            "performance": {
                "findings": by_category["performance"],
                "count": len(by_category["performance"])
            },
            "reliability": {
                "findings": by_category["reliability"],
                "count": len(by_category["reliability"])
            },
            "resources": {
                "findings": by_category["resources"],
                "count": len(by_category["resources"])
            },
            "bugs": {
                "findings": by_category["bugs"],
                "count": len(by_category["bugs"])
            },
            "architecture": {
                "findings": by_category["architecture"],
                "count": len(by_category["architecture"])
            },
            "quick_wins": quick_wins[:20],  # Top 20
            "metrics": {
                "estimated_speed_gain": self._estimate_speed_gain(),
                "estimated_memory_reduction": self._estimate_memory_reduction(),
                "estimated_reliability_improvement": self._estimate_reliability_improvement()
            }
        }
    
    def _estimate_speed_gain(self) -> str:
        """Estime le gain de performance potentiel."""
        perf_issues = sum(1 for i in self.issues if i.category == "performance")
        if perf_issues > 20:
            return "30-50%"
        elif perf_issues > 10:
            return "15-30%"
        elif perf_issues > 5:
            return "5-15%"
        return "<5%"
    
    def _estimate_memory_reduction(self) -> str:
        """Estime la réduction de mémoire potentielle."""
        mem_issues = sum(1 for i in self.issues if i.category == "resources")
        if mem_issues > 10:
            return "20-40%"
        elif mem_issues > 5:
            return "10-20%"
        return "<10%"
    
    def _estimate_reliability_improvement(self) -> str:
        """Estime l'amélioration de fiabilité."""
        bug_issues = sum(1 for i in self.issues 
                        if i.category in ["bugs", "reliability"] and i.severity in ["critical", "high"])
        if bug_issues > 10:
            return "Significative (50-70% moins de bugs)"
        elif bug_issues > 5:
            return "Modérée (30-50% moins de bugs)"
        return "Limitée (<30%)"


class AuditVisitor(ast.NodeVisitor):
    """Visiteur AST pour l'audit."""
    
    def __init__(self, filename: str, source: str, patterns: Dict[str, re.Pattern]):
        self.filename = filename
        self.source = source
        self.lines = source.split('\n')
        self.patterns = patterns
        self.issues: List[Issue] = []
        self.current_function = ""
        self.imports_in_function = False
        self.current_class = ""
        
        # Track patterns
        self.has_time_sleep = False
        self.has_re_compile = False
        self.has_string_concat = False
        self.has_bare_except = False
        self.global_vars: Set[str] = set()
        
    def visit_Module(self, node: ast.Module):
        """Visite le module - détecte les variables globales."""
        for item in node.body:
            if isinstance(item, ast.Assign):
                for target in item.targets:
                    if isinstance(target, ast.Name) and target.id.isupper():
                        self.global_vars.add(target.id)
        self.generic_visit(node)
    
    def visit_FunctionDef(self, node: ast.FunctionDef):
        """Visite une fonction - détecte les problèmes."""
        old_function = self.current_function
        self.current_function = node.name
        
        # Vérifier la longueur de la fonction
        if hasattr(node, 'end_lineno') and node.end_lineno:
            func_lines = node.end_lineno - node.lineno
            if func_lines > 50:
                self.issues.append(Issue(
                    severity="medium",
                    category="architecture",
                    file=self.filename,
                    line=node.lineno,
                    function=node.name,
                    issue=f"Fonction trop longue ({func_lines} lignes)",
                    impact="Difficile à maintenir et tester",
                    fix="Diviser en fonctions plus petites et réutilisables",
                    effort="medium"
                ))
        
        # Vérifier le nombre de paramètres
        if len(node.args.args) > 7:
            self.issues.append(Issue(
                severity="low",
                category="architecture",
                file=self.filename,
                line=node.lineno,
                function=node.name,
                issue=f"Trop de paramètres ({len(node.args.args)})",
                impact="Signature difficile à utiliser",
                fix="Utiliser un objet de configuration ou un dataclass",
                effort="low"
            ))
        
        # Chercher les imports dans la fonction
        for item in ast.walk(node):
            if isinstance(item, (ast.Import, ast.ImportFrom)):
                self.issues.append(Issue(
                    severity="medium",
                    category="performance",
                    file=self.filename,
                    line=item.lineno,
                    function=node.name,
                    issue=f"Import dans la fonction '{node.name}'",
                    impact="Ré-exécution à chaque appel",
                    fix="Déplacer l'import au niveau module",
                    effort="quick",
                    code_before=self._get_line(item.lineno),
                    code_after="# Déplacer cet import en haut du fichier"
                ))
                break
        
        self.generic_visit(node)
        self.current_function = old_function
    
    def visit_For(self, node: ast.For):
        """Visite une boucle for - détecte les problèmes de performance."""
        # Analyser le corps de la boucle
        for stmt in node.body:
            # Chercher des appels problématiques dans la boucle
            for child in ast.walk(stmt):
                # open() dans la boucle
                if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                    if child.func.id == 'open':
                        self.issues.append(Issue(
                            severity="high",
                            category="performance",
                            file=self.filename,
                            line=child.lineno,
                            function=self.current_function,
                            issue="Appel à open() dans une boucle",
                            impact="I/O répété très lent",
                            fix="Ouvrir le fichier une fois avant la boucle",
                            effort="low",
                            code_before=self._get_line(child.lineno),
                            code_after="# Ouvrir le fichier avant la boucle"
                        ))
                
                # list.append dans la boucle
                elif isinstance(child, ast.Call) and isinstance(child.func, ast.Attribute):
                    if child.func.attr == 'append':
                        # Vérifier si c'est dans une boucle imbriquée
                        if self._is_in_nested_loop(node):
                            self.issues.append(Issue(
                                severity="medium",
                                category="performance",
                                file=self.filename,
                                line=child.lineno,
                                function=self.current_function,
                                issue="append() dans boucle imbriquée O(n²)",
                                impact="Complexité quadratique",
                                fix="Utiliser list comprehension ou pré-allouer",
                                effort="low"
                            ))
        
        self.generic_visit(node)
    
    def visit_While(self, node: ast.While):
        """Visite une boucle while."""
        self.visit_For(node)  # Même analyse que for
    
    def visit_Call(self, node: ast.Call):
        """Visite un appel de fonction."""
        # time.sleep()
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'sleep':
            if isinstance(node.func.value, ast.Name) and node.func.value.id == 'time':
                if node.args:
                    arg = node.args[0]
                    if isinstance(arg, ast.Constant):
                        delay = float(arg.value) if isinstance(arg.value, (int, float)) else 1.0
                        if delay > 1:
                            self.issues.append(Issue(
                                severity="medium",
                                category="performance",
                                file=self.filename,
                                line=node.lineno,
                                function=self.current_function,
                                issue=f"time.sleep({delay}s) bloque l'exécution",
                                impact="L'attente bloque le thread",
                                fix="Utiliser un timeout asynchrone ou réduire le délai",
                                effort="quick"
                            ))
        
        # re.compile()
        elif isinstance(node.func, ast.Attribute) and node.func.attr == 'compile':
            if isinstance(node.func.value, ast.Name) and node.func.value.id == 're':
                self.issues.append(Issue(
                    severity="low",
                    category="performance",
                    file=self.filename,
                    line=node.lineno,
                    function=self.current_function,
                    issue="re.compile() détecté (vérifier la portée)",
                    impact="Recompilation à chaque appel si dans une fonction",
                    fix="Déclarer la regex comme constante au niveau module",
                    effort="quick"
                ))
        
        self.generic_visit(node)
    
    def visit_Try(self, node: ast.Try):
        """Visite un bloc try - vérifie la gestion d'erreur."""
        # Bare except
        for handler in node.handlers:
            if handler.type is None:
                self.issues.append(Issue(
                    severity="high",
                    category="bugs",
                    file=self.filename,
                    line=handler.lineno,
                    function=self.current_function,
                    issue="Bare except: attrape toutes les exceptions",
                    impact="Masque les erreurs, difficile à déboguer",
                    fix="Spécifier les exceptions attendues",
                    effort="quick"
                ))
            elif isinstance(handler.type, ast.Name) and handler.type.id == 'Exception':
                self.issues.append(Issue(
                    severity="medium",
                    category="reliability",
                    file=self.filename,
                    line=handler.lineno,
                    function=self.current_function,
                    issue="Exception trop large",
                    impact="Peut attraper plus que prévu",
                    fix="Spécifier les exceptions précises",
                    effort="quick"
                ))
        
        self.generic_visit(node)
    
    def visit_Compare(self, node: ast.Compare):
        """Visite une comparaison - vérifie les performances."""
        for op in node.ops:
            if isinstance(op, (ast.In, ast.NotIn)):
                for comparator in node.comparators:
                    if isinstance(comparator, (ast.List, ast.Tuple)):
                        self.issues.append(Issue(
                            severity="medium",
                            category="performance",
                            file=self.filename,
                            line=node.lineno,
                            function=self.current_function,
                            issue="Test d'appartenance sur list/tuple (O(n))",
                            impact="Recherche linéaire lente",
                            fix="Convertir en set pour O(1)",
                            effort="quick",
                            code_before=self._get_line(node.lineno),
                            code_after=self._get_line(node.lineno).replace('[', '{').replace(']', '}')
                        ))
        
        self.generic_visit(node)
    
    def visit_AugAssign(self, node: ast.AugAssign):
        """Visite une assignation augmentée."""
        # String concatenation avec +=
        if isinstance(node.op, ast.Add):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                self.issues.append(Issue(
                    severity="low",
                    category="performance",
                    file=self.filename,
                    line=node.lineno,
                    function=self.current_function,
                    issue="Concaténation de chaînes avec += détectée",
                    impact="Crée un nouvel objet à chaque fois",
                    fix="Utiliser str.join() ou StringIO",
                    effort="low"
                ))
        
        self.generic_visit(node)
    
    def visit_ClassDef(self, node: ast.ClassDef):
        """Visite une classe."""
        old_class = self.current_class
        self.current_class = node.name
        
        # Trop de méthodes?
        methods = [n for n in node.body if isinstance(n, ast.FunctionDef)]
        if len(methods) > 20:
            self.issues.append(Issue(
                severity="medium",
                category="architecture",
                file=self.filename,
                line=node.lineno,
                function=node.name,
                issue=f"Classe avec {len(methods)} méthodes",
                impact="Classe trop complexe",
                fix="Diviser en plusieurs classes avec responsabilités séparées",
                effort="high"
            ))
        
        self.generic_visit(node)
        self.current_class = old_class
    
    def _get_line(self, line_num: int) -> str:
        """Récupère une ligne du code source."""
        if 0 < line_num <= len(self.lines):
            return self.lines[line_num - 1].strip()
        return ""
    
    def _is_in_nested_loop(self, node: ast.AST) -> bool:
        """Vérifie si un nœud est dans une boucle imbriquée."""
        parent_stack = []
        for child in ast.walk(node):
            if isinstance(child, (ast.For, ast.While)):
                parent_stack.append(child)
        return len(parent_stack) > 1


def run_static_audit():
    """Exécute l'audit statique complet."""
    print("=" * 80)
    print("AUDIT STATIQUE DU CORE - ANALYSE SANS API EXTERNE")
    print("=" * 80)
    
    BASE_DIR = Path(__file__).parent.parent.parent
    SRC_DIR = BASE_DIR / "src"
    AUDIT_DIR = BASE_DIR / "audit_reports"
    AUDIT_DIR.mkdir(exist_ok=True)
    
    print("\n[1/4] Analyse des fichiers Python...")
    analyzer = StaticAnalyzer(SRC_DIR)
    report = analyzer.analyze_all()
    
    print(f"  [OK] {report['summary']['files_analyzed']} fichiers analysés")
    print(f"  [OK] {report['summary']['total_findings']} problèmes détectés")
    
    print("\n[2/4] Resume par severite:")
    for sev, count in sorted(report['summary']['by_severity'].items(),
                             key=lambda x: {'critical': 0, 'high': 1, 'medium': 2, 'low': 3, 'info': 4}.get(x[0], 5)):
        symbol = {'critical': '[!]', 'high': '[!!]', 'medium': '[WARN]', 'low': '[INFO]', 'info': '[NOTE]'}.get(sev, '[?]')
        print(f"  {symbol} {sev.upper()}: {count}")
    
    print("\n[3/4] Resume par categorie:")
    for cat, count in sorted(report['summary']['by_category'].items(), key=lambda x: -x[1]):
        print(f"  - {cat}: {count}")
    
    print("\n[4/4] Quick Wins (impact eleve, effort faible):")
    for i, win in enumerate(report['quick_wins'][:10], 1):
        print(f"  {i}. [{win['effort']}] {win['file']}:{win['line']}")
        print(f"     {win['fix']}")
    
    print("\n" + "=" * 80)
    print("METRIQUE D'AMELIORATION")
    print("=" * 80)
    print(f"  - Gain vitesse estime: {report['metrics']['estimated_speed_gain']}")
    print(f"  - Reduction memoire: {report['metrics']['estimated_memory_reduction']}")
    print(f"  - Amelioration fiabilite: {report['metrics']['estimated_reliability_improvement']}")
    
    # Sauvegarder le rapport
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = AUDIT_DIR / f"static_audit_report_{timestamp}.json"
    report_file.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    
    print(f"\n  Rapport sauvegarde: {report_file}")
    print("=" * 80)
    
    return report


if __name__ == "__main__":
    run_static_audit()
