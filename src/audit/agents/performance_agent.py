#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Agent d'audit Performance - Analyse les problèmes de performance.
"""

import ast
import re
from pathlib import Path
from typing import List, Optional
from .base_agent import BaseAgent, Finding


class PerformanceAgent(BaseAgent):
    """Analyse les problèmes de performance dans le code."""
    
    def __init__(self):
        super().__init__("Performance Agent")
    
    def analyze_file(self, file_path: Path, content: str) -> List[Finding]:
        """Analyse un fichier pour les problèmes de performance."""
        findings = []
        
        # Parser l'AST
        tree = self.parse_ast(content)
        if tree is None:
            return findings
        
        # Analyser les nœuds AST
        for node in ast.walk(tree):
            # Chercher les boucles avec des appels I/O ou lourds
            if isinstance(node, (ast.For, ast.While)):
                findings.extend(self._check_loop_performance(node, content, file_path))
            
            # Chercher les imports dans les boucles/fonctions
            elif isinstance(node, ast.Import):
                findings.extend(self._check_import_position(node, content, file_path))
            
            # Chercher les concaténations de chaînes dans des boucles
            elif isinstance(node, ast.AugAssign):
                findings.extend(self._check_string_concat(node, content, file_path))
            
            # Chercher les appels de fonctions dans les boucles
            elif isinstance(node, ast.Call):
                findings.extend(self._check_call_performance(node, content, file_path))
            
            # Chercher les listes dans les conditions d'appartenance
            elif isinstance(node, ast.Compare):
                findings.extend(self._check_list_membership(node, content, file_path))
        
        # Recherche regex de patterns problématiques
        findings.extend(self._regex_performance_checks(content, file_path))
        
        return findings
    
    def _check_loop_performance(self, node: ast.For | ast.While, content: str, file_path: Path) -> List[Finding]:
        """Vérifie les problèmes de performance dans les boucles."""
        findings = []
        lines = content.split('\n')
        
        # Chercher des patterns comme file operations dans la boucle
        loop_content = ast.get_source_segment(content, node) or ""
        
        # Pattern: open() dans une boucle
        if re.search(r'\bopen\s*\(', loop_content):
            findings.append(Finding(
                severity="high",
                category="performance",
                file=str(file_path.name),
                line=node.lineno,
                message="Appel à open() dans une boucle - utilisation intensive de fichiers",
                suggestion="Déplacez l'ouverture de fichier hors de la boucle ou utilisez un générateur",
                code_snippet=self._get_line_snippet(lines, node.lineno)
            ))
        
        # Pattern: time.sleep() avec durée variable dans boucle
        if re.search(r'time\.sleep\s*\(', loop_content):
            findings.append(Finding(
                severity="medium",
                category="performance",
                file=str(file_path.name),
                line=node.lineno,
                message="time.sleep() dans une boucle peut ralentir l'exécution",
                suggestion="Utilisez un mécanisme d'attente plus intelligent ou reducez la fréquence",
                code_snippet=self._get_line_snippet(lines, node.lineno)
            ))
        
        return findings
    
    def _check_import_position(self, node: ast.Import, content: str, file_path: Path) -> List[Finding]:
        """Vérifie si les imports sont dans une fonction."""
        findings = []
        
        # Trouver le contexte parent
        parent = self._get_parent_function(node)
        if parent:
            findings.append(Finding(
                severity="medium",
                category="performance",
                file=str(file_path.name),
                line=node.lineno,
                message=f"Import à l'intérieur d'une fonction ({parent.name})",
                suggestion="Déplacez les imports au niveau module pour éviter la ré-exécution",
                code_snippet=self._get_line_snippet(content.split('\n'), node.lineno)
            ))
        
        return findings
    
    def _check_string_concat(self, node: ast.AugAssign, content: str, file_path: Path) -> List[Finding]:
        """Vérifie les concaténations de chaînes potentiellement inefficaces."""
        findings = []
        
        if isinstance(node.target, ast.Name) and isinstance(node.op, ast.Add):
            # Vérifier si c'est une concaténation de chaînes
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                findings.append(Finding(
                    severity="low",
                    category="performance",
                    file=str(file_path.name),
                    line=node.lineno,
                    message="Concaténation de chaînes dans une boucle potentielle",
                    suggestion="Utilisez str.join() ou StringIO pour les concaténations répétées",
                    code_snippet=self._get_line_snippet(content.split('\n'), node.lineno)
                ))
        
        return findings
    
    def _check_call_performance(self, node: ast.Call, content: str, file_path: Path) -> List[Finding]:
        """Vérifie les appels de fonctions potentiellement coûteux."""
        findings = []
        
        if isinstance(node.func, ast.Attribute):
            method_name = node.func.attr
            
            # Méthodes coûteuses dans des contextes potentiellement répétés
            costly_methods = {
                'append': 'medium',
                'insert': 'medium',
                'remove': 'high',
                'index': 'medium',
                'count': 'low'
            }
            
            # Vérifier si c'est un appel sur une liste dans une boucle
            if method_name in costly_methods and self._is_in_loop(node):
                findings.append(Finding(
                    severity=costly_methods[method_name],
                    category="performance",
                    file=str(file_path.name),
                    line=node.lineno,
                    message=f"Méthode de liste '{method_name}' potentiellement dans une boucle",
                    suggestion="Considérez l'utilisation de structures de données alternatives (set, dict)",
                    code_snippet=self._get_line_snippet(content.split('\n'), node.lineno)
                ))
        
        return findings
    
    def _check_list_membership(self, node: ast.Compare, content: str, file_path: Path) -> List[Finding]:
        """Vérifie les tests d'appartenance sur des listes."""
        findings = []
        
        for op in node.ops:
            if isinstance(op, (ast.In, ast.NotIn)):
                # Vérifier si le comparateur est une liste
                for comparator in node.comparators:
                    if isinstance(comparator, (ast.List, ast.Tuple)):
                        findings.append(Finding(
                            severity="medium",
                            category="performance",
                            file=str(file_path.name),
                            line=node.lineno,
                            message="Test d'appartenance sur une liste/tuple",
                            suggestion="Convertissez en set pour des recherches O(1) au lieu de O(n)",
                            code_snippet=self._get_line_snippet(content.split('\n'), node.lineno)
                        ))
        
        return findings
    
    def _regex_performance_checks(self, content: str, file_path: Path) -> List[Finding]:
        """Vérifications regex pour les problèmes de performance."""
        findings = []
        lines = content.split('\n')
        
        # Pattern: regex compilée à chaque appel
        for i, line in enumerate(lines, 1):
            # re.compile dans une fonction appelée souvent
            if 're.compile(' in line:
                findings.append(Finding(
                    severity="low",
                    category="performance",
                    file=str(file_path.name),
                    line=i,
                    message="re.compile() détecté - vérifier si elle est au niveau module",
                    suggestion="Déclarez les regex précompilées au niveau module",
                    code_snippet=line.strip()
                ))
            
            # String concatenation with + in loops
            if re.search(r'\w+\s*\+=\s*["\']', line):
                findings.append(Finding(
                    severity="low",
                    category="performance",
                    file=str(file_path.name),
                    line=i,
                    message="Concaténation de chaînes avec += détectée",
                    suggestion="Utilisez str.join() ou StringIO",
                    code_snippet=line.strip()
                ))
            
            # Nested loops potential
            if line.strip().startswith('for ') and lines[min(i, len(lines)-1)].strip().startswith('for '):
                findings.append(Finding(
                    severity="info",
                    category="performance",
                    file=str(file_path.name),
                    line=i,
                    message="Boucles imbriquées détectées",
                    suggestion="Vérifiez la complexité algorithmique (O(n²) ou pire)",
                    code_snippet=line.strip()
                ))
        
        return findings
    
    def _get_parent_function(self, node: ast.AST) -> Optional[ast.FunctionDef]:
        """Trouve la fonction parente d'un nœud."""
        # Cette implémentation est simplifiée
        # Dans une version complète, on utiliserait un visitor
        return None
    
    def _is_in_loop(self, node: ast.AST) -> bool:
        """Vérifie si un nœud est dans une boucle."""
        # Implémentation simplifiée
        return False
    
    def _get_line_snippet(self, lines: List[str], line_num: int, context: int = 1) -> str:
        """Extrait un extrait du code avec contexte."""
        start = max(0, line_num - context - 1)
        end = min(len(lines), line_num + context)
        return '\n'.join(lines[start:end])
    
    def get_recommendations(self) -> List[str]:
        """Retourne les recommandations de performance."""
        return [
            "Utilisez des sets pour les tests d'appartenance fréquents",
            "Précompilez les regex au niveau module",
            "Déplacez les imports au niveau module",
            "Évitez les opérations I/O dans les boucles",
            "Utilisez str.join() pour concaténer des chaînes",
            "Cachez les résultats des appels de fonction coûteux",
            "Utilisez des générateurs pour les grandes séquences",
            "Optimisez les boucles imbriquées (O(n²) → O(n))",
            "Utilisez time.monotonic() au lieu de time.time() pour les mesures"
        ]
