#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Camoufox Checkout System - Module helpers d'interface utilisateur

Ce module contient les fonctions d'affichage et d'interface utilisateur.
"""

from typing import List

from core import Colors, UI_WIDTH, print_header, print_separator
from .utils import parse_url_line


def wrap_text(text: str, max_width: int = 76, indent: str = "    ") -> List[str]:
    """Découpe un texte long en plusieurs lignes"""
    if len(text) <= max_width:
        return [text]

    lines = []
    while len(text) > max_width:
        # Trouver le dernier espace avant max_width
        split_pos = text.rfind('/', 0, max_width)
        if split_pos == -1 or split_pos < max_width // 2:
            split_pos = max_width

        lines.append(text[:split_pos + 1])
        text = indent + text[split_pos + 1:]

    if text:
        lines.append(text)

    return lines


def display_urls(url_lines: List[str]):
    """
    Affiche la liste des URLs disponibles avec détection des commandes groupées
    Affiche les URLs complètes sur plusieurs lignes si nécessaire
    """
    print_header("URLs disponibles")

    for idx, line in enumerate(url_lines, 1):
        urls_in_line = parse_url_line(line)

        if len(urls_in_line) > 1:
            print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.MAGENTA}Commande groupée ({len(urls_in_line)} articles){Colors.RESET}")
            for i, url in enumerate(urls_in_line, 1):
                wrapped_lines = wrap_text(url, max_width=UI_WIDTH - 12, indent="       ")
                for j, wrapped in enumerate(wrapped_lines):
                    if j == 0:
                        print(f"       {Colors.WHITE}Article {i}: {wrapped}{Colors.RESET}")
                    else:
                        print(f"       {wrapped}")
        else:
            url = urls_in_line[0]
            wrapped_lines = wrap_text(url, max_width=UI_WIDTH - 10, indent="  ")
            for j, wrapped in enumerate(wrapped_lines):
                if j == 0:
                    print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.WHITE}{wrapped}{Colors.RESET}")
                else:
                    print(f"    {wrapped}")

    print_separator()
    print(f"{Colors.YELLOW}  Numero(s) de commande (ex: 1 ou 1,3,5)   [N] URL manuelle   [O] Ouvrir le navigateur seul   [Entree] Quitter{Colors.RESET}")
    print_separator()
