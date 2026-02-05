#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Suggestion de sélecteurs - Section 110
Analyse une page et suggère des sélecteurs optimaux pour un champ.
"""

import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def analyze_element(page, label: str):
    """
    Analyser les éléments possibles pour un label donné.
    
    Args:
        page: Page Playwright
        label: Label du champ (ex: "email", "password", "submit")
    
    Returns:
        Liste de suggestions de sélecteurs avec scores
    """
    suggestions = []
    
    # Patterns de recherche selon le label
    patterns = {
        "email": [
            "[data-testid*='email']",
            "input[name='email']",
            "input[type='email']",
            "#email",
            "input[placeholder*='email' i]",
            "[aria-label*='email' i]"
        ],
        "password": [
            "[data-testid*='password']",
            "input[name='password']",
            "input[type='password']",
            "#password",
            "[aria-label*='password' i]"
        ],
        "submit": [
            "[data-testid*='submit']",
            "button[type='submit']",
            "input[type='submit']",
            "button:has-text('Submit')",
            "[aria-label*='submit' i]"
        ]
    }
    
    # Obtenir patterns pour ce label
    label_patterns = patterns.get(label.lower(), [
        f"[data-testid*='{label}']",
        f"[name='{label}']",
        f"#{label}"
    ])
    
    # Tester chaque pattern
    for i, pattern in enumerate(label_patterns):
        try:
            count = page.locator(pattern).count()
            if count > 0:
                # Score basé sur priorité et unicité
                priority_score = len(label_patterns) - i
                uniqueness_score = 10 if count == 1 else max(1, 10 - count)
                total_score = priority_score * 10 + uniqueness_score
                
                suggestions.append({
                    "selector": pattern,
                    "count": count,
                    "score": total_score,
                    "priority": priority_score,
                    "unique": count == 1
                })
        except Exception:
            pass
    
    # Trier par score
    suggestions.sort(key=lambda x: x["score"], reverse=True)
    return suggestions


def suggest_selectors_interactive():
    """Interface interactive pour suggestion de sélecteurs."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("❌ Playwright non installé")
        print("Installer: pip install playwright && playwright install")
        return 1
    
    print("=" * 60)
    print("🔍 SUGGESTION DE SÉLECTEURS")
    print("=" * 60)
    
    url = input("\nURL de la page: ").strip()
    if not url:
        print("❌ URL requise")
        return 1
    
    label = input("Label du champ (ex: email, password, submit): ").strip()
    if not label:
        print("❌ Label requis")
        return 1
    
    print(f"\n🌐 Ouverture de {url}...")
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        try:
            page = browser.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=30000)
            
            print(f"🔍 Analyse des sélecteurs pour '{label}'...")
            suggestions = analyze_element(page, label)
            
            if not suggestions:
                print(f"\n❌ Aucun sélecteur trouvé pour '{label}'")
                return 1
            
            print(f"\n✅ {len(suggestions)} sélecteurs trouvés:\n")
            
            for i, sugg in enumerate(suggestions[:10], 1):  # Top 10
                unique_mark = "⭐" if sugg["unique"] else ""
                print(f"{i}. {unique_mark} {sugg['selector']}")
                print(f"   Score: {sugg['score']} | Éléments: {sugg['count']} | Priorité: {sugg['priority']}")
                print()
            
            # Recommandation
            best = suggestions[0]
            print("=" * 60)
            print("📌 RECOMMANDATION:")
            print(f"   {best['selector']}")
            print("=" * 60)
            
            return 0
        finally:
            browser.close()


if __name__ == "__main__":
    sys.exit(suggest_selectors_interactive())
