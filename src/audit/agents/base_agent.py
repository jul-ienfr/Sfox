#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Agent de base pour l'audit multi-agent.
"""

import ast
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Any, Optional

@dataclass
class Finding:
    """Représente une découverte d'audit."""
    severity: str  # "critical", "high", "medium", "low", "info"
    category: str
    file: str
    line: int
    message: str
    suggestion: str = ""
    code_snippet: str = ""

@dataclass
class AgentReport:
    """Rapport produit par un agent."""
    agent_name: str
    findings: List[Finding] = field(default_factory=list)
    summary: Dict[str, int] = field(default_factory=dict)
    recommendations: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


class BaseAgent(ABC):
    """Agent de base pour l'audit du code."""
    
    def __init__(self, name: str):
        self.name = name
        self.findings: List[Finding] = []
        self.metrics: Dict[str, Any] = {}
    
    @abstractmethod
    def analyze_file(self, file_path: Path, content: str) -> List[Finding]:
        """Analyse un fichier et retourne les problèmes trouvés."""
        pass
    
    @abstractmethod
    def get_recommendations(self) -> List[str]:
        """Retourne les recommandations basées sur l'analyse."""
        pass
    
    def analyze(self, source_dir: Path) -> AgentReport:
        """Analyse tous les fichiers Python du répertoire."""
        self.findings = []
        
        python_files = list(source_dir.glob("*.py"))
        for file_path in python_files:
            try:
                content = file_path.read_text(encoding='utf-8')
                file_findings = self.analyze_file(file_path, content)
                self.findings.extend(file_findings)
            except Exception as e:
                self.findings.append(Finding(
                    severity="info",
                    category="error",
                    file=str(file_path),
                    line=0,
                    message=f"Erreur lors de l'analyse: {e}"
                ))
        
        # Générer le résumé
        summary = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
            "info": 0
        }
        for finding in self.findings:
            summary[finding.severity] = summary.get(finding.severity, 0) + 1
        
        return AgentReport(
            agent_name=self.name,
            findings=self.findings,
            summary=summary,
            recommendations=self.get_recommendations(),
            metrics=self.metrics
        )
    
    def parse_ast(self, content: str) -> Optional[ast.Module]:
        """Parse le contenu en AST Python."""
        try:
            return ast.parse(content)
        except SyntaxError:
            return None
    
    def count_lines(self, content: str) -> Dict[str, int]:
        """Compte les différents types de lignes."""
        lines = content.split('\n')
        total = len(lines)
        blank = sum(1 for line in lines if not line.strip())
        comments = sum(1 for line in lines if line.strip().startswith('#'))
        docstrings = len(re.findall(r'""".*?"""', content, re.DOTALL))
        
        return {
            "total": total,
            "blank": blank,
            "comments": comments,
            "docstrings": docstrings,
            "code": total - blank - comments
        }
