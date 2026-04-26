#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Profile.py - Gestion des profils (création et suppression)
- Création : mode virtuel (données fictives) ou mode cartes de test
- Suppression : suppression d'un profil (dossier profiles/NomProfil)
Interface unifiée, compatible fingerprint v33.
"""

import json
import random
import os
import sys
import shutil
import time
import ctypes  # OPTIMISATION: Import au niveau module pour _enable_colors
from pathlib import Path
from datetime import datetime

from core import Colors, UI_WIDTH, PROFILES_DIR, DATA_DIR, list_profile_names, list_profiles_for_display, display_profiles, print_separator, print_header as common_print_header, resize_console
from fingerprint import generate_stable_fingerprint


def _msg(key: str, default: str) -> str:
    """Message traduit si addon-i18n chargé, sinon default."""
    try:
        from addons_loader import get_i18n_message
        return get_i18n_message(key, default) or default
    except Exception:
        return default


# ==================== CONFIGURATION ====================
TEST_CARDS_FILE = DATA_DIR / "test_cards.json"
REAL_CARDS_FILE = DATA_DIR / "reel.json"
POINTS_RELAIS_FILE = DATA_DIR / "points_relais.json"
IDENTITY_DATA_FILE = DATA_DIR / "identity_data.json"
FINGERPRINT_DATA_FILE = DATA_DIR / "fingerprint_data.json"

# Cache pour les données d'identité
_identity_data_cache = None

def _load_identity_data():
    """Charge les données d'identité depuis le JSON (avec cache)."""
    global _identity_data_cache
    if _identity_data_cache is not None:
        return _identity_data_cache
    
    if IDENTITY_DATA_FILE.exists():
        try:
            with open(IDENTITY_DATA_FILE, 'r', encoding='utf-8') as f:
                _identity_data_cache = json.load(f)
        except (OSError, json.JSONDecodeError) as e:
            print(f"[profile_manager] Erreur chargement {IDENTITY_DATA_FILE.name}: {e}")
            _identity_data_cache = _get_fallback_identity_data()
    else:
        _identity_data_cache = _get_fallback_identity_data()
    
    return _identity_data_cache

def _get_fallback_identity_data():
    """Données par défaut si le fichier JSON n'existe pas."""
    return {
        "first_names": ["Jean", "Sophie", "Pierre", "Marie", "Lucas"],
        "last_names": ["Dupont", "Bernard", "Dubois", "Martin"],
        "company_names": ["Tech Solutions", "Global Services"],
        "cities": {
            "FR": [{"city": "Paris", "zip": "75001"}],
            "TR": [{"city": "Istanbul", "zip": "34000"}]
        },
        "street_prefixes": ["Rue", "Avenue"],
        "street_names": ["de la République", "Victor Hugo"],
        "email_domains": ["gmail.com"]
    }

def _load_fingerprint_data():
    """Charge les données fingerprint depuis le JSON."""
    if FINGERPRINT_DATA_FILE.exists():
        try:
            with open(FINGERPRINT_DATA_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            pass
    return {"screen_resolutions": {"desktop": ["1920x1080"], "mobile": ["390x844"]}}

# Fonctions d'accès aux données (remplacent les constantes hardcodées)
def get_first_names():
    return _load_identity_data().get("first_names", ["Jean"])

def get_last_names():
    return _load_identity_data().get("last_names", ["Dupont"])

def get_company_names():
    return _load_identity_data().get("company_names", ["Tech Solutions"])

def get_cities(country: str):
    cities = _load_identity_data().get("cities", {})
    return cities.get(country, cities.get("FR", [{"city": "Paris", "zip": "75001"}]))

def get_street_prefixes():
    return _load_identity_data().get("street_prefixes", ["Rue"])

def get_street_names():
    return _load_identity_data().get("street_names", ["de la République"])

def get_email_domains():
    return _load_identity_data().get("email_domains", ["gmail.com"])

def get_phone_prefix(country: str):
    prefixes = _load_identity_data().get("phone_prefixes", {})
    return prefixes.get(country, "+33")

def get_screen_resolutions(device_type: str = "desktop"):
    data = _load_fingerprint_data()
    resolutions = data.get("screen_resolutions", {})
    return resolutions.get(device_type, ["1920x1080"])

# ==================== FONCTIONS UTILITAIRES ====================
def clear_screen():
    """Efface l'ecran"""
    os.system('cls' if os.name == 'nt' else 'clear')


def print_menu_lines(lines):
    """Affiche des lignes de menu (sans boîte)"""
    if not lines:
        return
    for line in lines:
        print(f"  {line}")

def print_success(message):
    """Message de succes"""
    print(f"{Colors.GREEN}[OK]{Colors.RESET} {message}")

def print_error(message):
    """Message d'erreur"""
    print(f"{Colors.RED}[ERREUR]{Colors.RESET} {message}")

def print_info(message):
    """Message d'info"""
    print(f"{Colors.YELLOW}[INFO]{Colors.RESET} {message}")

def print_table(headers, rows):
    """Affiche un tableau formate"""
    col_widths = [max(len(str(row[i])) for row in [headers] + rows) for i in range(len(headers))]
    header_line = " | ".join(f"{headers[i]:<{col_widths[i]}}" for i in range(len(headers)))
    separator = "-+-".join("-" * w for w in col_widths)
    print(f"\n{Colors.CYAN}{header_line}{Colors.RESET}")
    print(f"{Colors.CYAN}{separator}{Colors.RESET}")
    for row in rows:
        row_line = " | ".join(f"{str(row[i]):<{col_widths[i]}}" for i in range(len(row)))
        print(row_line)
    print()

# ==================== CHARGEMENT CARTES TEST ====================
def load_test_cards():
    """Charge le fichier cards_test.json"""
    if not TEST_CARDS_FILE.exists():
        print_error(f"Fichier {TEST_CARDS_FILE.name} introuvable !")
        return None
    try:
        with open(TEST_CARDS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print_error(f"Lecture {TEST_CARDS_FILE.name} : {e}")
        return None


# ==================== CHARGEMENT CARTES REELLES ====================
def load_real_cards():
    """Charge le fichier cards.json (cartes réelles)"""
    if not REAL_CARDS_FILE.exists():
        print_error(f"Fichier {REAL_CARDS_FILE.name} introuvable !")
        print_info(f"Creez-le dans : {REAL_CARDS_FILE}")
        return None
    try:
        with open(REAL_CARDS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print_error(f"Lecture {REAL_CARDS_FILE.name} : {e}")
        return None


def load_points_relais():
    """Charge le fichier points_relais.json"""
    if not POINTS_RELAIS_FILE.exists():
        return None
    try:
        with open(POINTS_RELAIS_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def select_point_relais():
    """
    Affiche un menu pour sélectionner un point relais.
    Retourne une chaîne "transporteur, nom_point" ou None si annulé.
    """
    data = load_points_relais()
    if not data or "transporteurs" not in data:
        print(f"\n  {Colors.YELLOW}[!] Fichier points_relais.json non trouve ou vide{Colors.RESET}")
        print(f"  {Colors.WHITE}Vous pouvez saisir manuellement (ex: chronopost, Creation M){Colors.RESET}")
        return input(f"\n  {Colors.CYAN}Point relais : {Colors.RESET}").strip() or None
    
    transporteurs = data["transporteurs"]
    transp_keys = list(transporteurs.keys())
    
    # Étape 1 : Sélection du transporteur
    print(f"\n  {Colors.BOLD}{Colors.YELLOW}TRANSPORTEUR{Colors.RESET}")
    for i, key in enumerate(transp_keys, 1):
        nom = transporteurs[key].get("nom", key)
        nb_points = len(transporteurs[key].get("points", []))
        print(f"  {Colors.CYAN}[{i}]{Colors.RESET} {nom} ({nb_points} points)")
    print(f"  {Colors.CYAN}[M]{Colors.RESET} Saisie manuelle")
    print(f"  {Colors.RED}[0]{Colors.RESET} Annuler")
    
    choice = input(f"\n  {Colors.CYAN}Choix : {Colors.RESET}").strip().upper()
    
    if choice == "0" or choice == "":
        return None
    
    if choice == "M":
        return input(f"\n  {Colors.CYAN}Point relais (ex: chronopost, Creation M) : {Colors.RESET}").strip() or None
    
    try:
        idx = int(choice) - 1
        if idx < 0 or idx >= len(transp_keys):
            print_error(_msg("prompt_invalid_choice", "Choix invalide"))
            return None
        transp_key = transp_keys[idx]
    except ValueError:
        print_error(_msg("prompt_invalid_choice", "Choix invalide"))
        return None
    
    transp_data = transporteurs[transp_key]
    transp_nom = transp_data.get("nom", transp_key)
    points = transp_data.get("points", [])
    
    if not points:
        print(f"  {Colors.YELLOW}[!] Aucun point relais pour {transp_nom}{Colors.RESET}")
        return None
    
    # Étape 2 : Sélection du point
    print(f"\n  {Colors.BOLD}{Colors.YELLOW}POINTS RELAIS - {transp_nom.upper()}{Colors.RESET}")
    for i, pt in enumerate(points, 1):
        nom = pt.get("nom", "???")
        ville = pt.get("ville", "")
        print(f"  {Colors.CYAN}[{i}]{Colors.RESET} {nom} - {ville}")
    print(f"  {Colors.RED}[0]{Colors.RESET} Annuler")
    
    pt_choice = input(f"\n  {Colors.CYAN}Choix : {Colors.RESET}").strip()
    
    if pt_choice == "0" or pt_choice == "":
        return None
    
    try:
        pt_idx = int(pt_choice) - 1
        if pt_idx < 0 or pt_idx >= len(points):
            print_error(_msg("prompt_invalid_choice", "Choix invalide"))
            return None
        point = points[pt_idx]
    except ValueError:
        print_error(_msg("prompt_invalid_choice", "Choix invalide"))
        return None
    
    # Retourner au format "transporteur, nom_point"
    return f"{transp_key}, {point.get('nom', '')}"


def generate_missing_data(profile_data: dict, device_type: str = "desktop") -> tuple:
    """
    Génère les données manquantes pour un profil réel.
    Format attendu (nouveau format plat) :
    {
      "type": "INDIVIDUAL",
      "first_name": "...",
      "last_name": "...",
      "email": "...",           // optionnel, généré si absent
      "address": "...",         // optionnel, généré si absent
      "zip": "...",             // optionnel, généré si absent
      "city": "...",            // optionnel, généré si absent
      "country": "FR",
      "phone": "...",           // optionnel, généré si absent
      "promo_code": "",         // optionnel
      "payment": {
        "card_number": "...",
        "card_expiry": "...",
        "cvv": "..."
      }
    }
    Retourne (identity, payment)
    """
    # Extraire le nom (format plat ou ancien format avec "name")
    first_name = profile_data.get("first_name", "")
    last_name = profile_data.get("last_name", "")
    
    # Fallback : ancien format avec "name"
    if not first_name and not last_name:
        full_name = profile_data.get("name", "Utilisateur Inconnu")
        name_parts = full_name.split(" ", 1)
        first_name = name_parts[0] if name_parts else "Utilisateur"
        last_name = name_parts[1] if len(name_parts) > 1 else "Inconnu"
    
    # Extraire les infos de carte (nouveau format plat ou ancien format)
    payment_data = profile_data.get("payment", {})
    if payment_data:
        # Nouveau format : payment.card_number
        card_number = payment_data.get("card_number", "")
        card_expiry = payment_data.get("card_expiry", "") or payment_data.get("expiry", "")
        cvv = payment_data.get("cvv", "")
        card_titre = payment_data.get("card_titre", "")
    else:
        # Ancien format : card.number
        card = profile_data.get("card", {})
        card_number = card.get("number", "")
        card_expiry = card.get("expiry", "")
        cvv = card.get("cvv", "")
        card_titre = ""
    
    # Extraire les infos d'adresse (nouveau format plat ou ancien format billing)
    # Nouveau format : directement à la racine
    country = profile_data.get("country", "").upper()
    city = profile_data.get("city", "")
    zip_code = profile_data.get("zip", "")
    address = profile_data.get("address", "")
    phone = profile_data.get("phone", "")
    email = profile_data.get("email", "")
    promo_code = profile_data.get("promo_code", "")
    
    # Fallback : ancien format avec billing
    if not country:
        billing = profile_data.get("billing", {})
        country = billing.get("country", "FR").upper()
        if not city:
            city = billing.get("city", "")
        if not zip_code:
            zip_code = billing.get("zip", "")
        if not address:
            address = billing.get("address", "")
        if not phone:
            phone = billing.get("phone", "")
    
    if not country:
        country = "FR"
    
    # Générer les données manquantes (depuis identity_data.json)
    if not city or not zip_code:
        cities = get_cities(country)
        location = random.choice(cities) if cities else {"city": "Paris", "zip": "75001"}
        if not city:
            city = location.get("city", "Paris")
        if not zip_code:
            zip_code = location.get("zip", "75001")
    
    if not address:
        prefixes = get_street_prefixes()
        street_names = get_street_names()
        prefix = random.choice(prefixes) if prefixes else "Rue"
        street = random.choice(street_names) if street_names else "de la République"
        address = f"{random.randint(1, 150)} {prefix} {street}"
    
    if not phone:
        phone_prefix = get_phone_prefix(country)
        if country == "FR":
            phone = f"{phone_prefix}6{random.randint(10000000, 99999999)}"
        elif country == "TR":
            phone = f"{phone_prefix}5{random.randint(100000000, 999999999)}"
        else:
            phone = f"{phone_prefix}{random.randint(100000000, 999999999)}"
    
    # Générer email si absent
    if not email:
        email_suffix = random.randint(10, 999)
        email = f"{first_name.lower()}.{last_name.lower()}{email_suffix}@gmail.com"
        email = email.replace(" ", "").replace("é", "e").replace("è", "e").replace("ê", "e")
        email = email.replace("à", "a").replace("ç", "c").replace("ô", "o").replace("û", "u")
    
    # Déterminer le type d'entité (perso ou pro)
    ptype = profile_data.get("type", "").upper()
    entity_type = "pro" if ptype in ("COMPANY", "PRO") else "perso"
    
    # Déterminer l'OS selon le device (résolutions depuis fingerprint_data.json)
    if device_type == "mobile":
        os_type = "android"
        resolutions = get_screen_resolutions("mobile")
        screen_resolution = random.choice(resolutions) if resolutions else "390x844"
    else:
        os_type = "windows"
        resolutions = get_screen_resolutions("desktop")
        screen_resolution = random.choice(resolutions) if resolutions else "1920x1080"
    
    # Déterminer la locale
    if country == "FR":
        locale = "fr-FR"
    elif country == "TR":
        locale = "tr-TR"
    else:
        locale = "en-US"
    
    # Extraire le commentaire (optionnel)
    commentaire = profile_data.get("commentaire", "")
    
    # Extraire les options de livraison (nouvelle structure)
    livraison_data = profile_data.get("livraison", {})
    livraison = {
        "type": livraison_data.get("type", "domicile"),
        "transporteur": livraison_data.get("transporteur", ""),
        "strategy": livraison_data.get("strategy", "preferred_list"),
        "preferred_points": livraison_data.get("preferred_points", []),
        "fallback_to_first": livraison_data.get("fallback_to_first", True)
    }
    # Compatibilité avec l'ancien format point_relais_preference
    if not livraison["preferred_points"] and livraison_data.get("point_relais_preference"):
        old_pref = livraison_data["point_relais_preference"]
        parts = [p.strip() for p in old_pref.split(",", 1)]
        if parts:
            livraison["transporteur"] = parts[0].lower()
        if len(parts) > 1:
            livraison["preferred_points"] = [parts[1]]
    
    # Construire l'identité
    identity = {
        "entity_type": entity_type,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone": phone,
        "address": address,
        "city": city,
        "zip_code": zip_code,
        "country": country,
        "os": os_type,
        "screen": screen_resolution,
        "device_type": device_type,
        "locale": locale,
        "promo_code": promo_code,
        "commentaire": commentaire,
        "livraison": livraison
    }
    
    # Ajouter infos entreprise si pro (noms depuis identity_data.json)
    if entity_type == "pro":
        company_names = get_company_names()
        company_name = f"{random.choice(company_names)} {last_name}" if company_names else f"Company {last_name}"
        identity["invoice_title"] = f"{company_name} Ltd."
        identity["tax_office"] = f"{city} Tax Office"
        identity["tax_number"] = ''.join(str(random.randint(0, 9)) for _ in range(10))
    
    # Construire le paiement
    payment = {
        "card_number": card_number,
        "card_expiry": card_expiry,
        "cvv": cvv,
        "card_titre": card_titre
    }
    
    return identity, payment

# ==================== GENERATION VIRTUELLE ====================
def generate_fake_card():
    """Genere une fausse carte (format valide mais fictive)"""
    prefixes = ["4532", "5425", "3782", "6011"]
    prefix = random.choice(prefixes)
    # OPTIMISATION: Générateur au lieu de liste pour join()
    number = prefix + ''.join(str(random.randint(0, 9)) for _ in range(12))
    month = str(random.randint(1, 12)).zfill(2)
    year = str(random.randint(26, 30))
    expiry = f"{month}/{year}"
    cvv = ''.join(str(random.randint(0, 9)) for _ in range(3))
    return {"card_number": number, "card_expiry": expiry, "cvv": cvv}

def generate_virtual_identity(entity_type, country, device_type="desktop"):
    """Génère une identité virtuelle complète (données depuis identity_data.json).
    device_type: 'desktop' | 'mobile'."""
    # Charger les données depuis JSON
    first_names = get_first_names()
    last_names = get_last_names()
    cities = get_cities(country)
    prefixes = get_street_prefixes()
    street_names = get_street_names()
    email_domains = get_email_domains()
    company_names = get_company_names()
    
    first_name = random.choice(first_names) if first_names else "Jean"
    last_name = random.choice(last_names) if last_names else "Dupont"
    location = random.choice(cities) if cities else {"city": "Paris", "zip": "75001"}
    
    # Téléphone
    phone_prefix = get_phone_prefix(country)
    if country == "FR":
        phone = f"{phone_prefix}6{random.randint(10000000, 99999999)}"
    elif country == "TR":
        phone = f"{phone_prefix}5{random.randint(100000000, 999999999)}"
    else:
        phone = f"{phone_prefix}{random.randint(100000000, 999999999)}"
    
    os_type = "windows" if device_type == "desktop" else "android"
    
    # Email
    domain = random.choice(email_domains) if email_domains else "gmail.com"
    email = f"{first_name.lower()}.{last_name.lower()}{random.randint(100, 999)}@{domain}"
    email = email.replace(" ", "").replace("é", "e").replace("è", "e").replace("ê", "e")
    email = email.replace("à", "a").replace("ç", "c").replace("ô", "o").replace("û", "u")
    
    # Adresse
    prefix = random.choice(prefixes) if prefixes else "Rue"
    street = random.choice(street_names) if street_names else "de la République"
    address = f"{random.randint(1, 999)} {prefix} {street}"
    
    # Résolution d'écran
    resolutions = get_screen_resolutions("mobile" if device_type == "mobile" else "desktop")
    screen_resolution = random.choice(resolutions) if resolutions else "1920x1080"
    
    # Locale
    locale_map = {"FR": "fr-FR", "TR": "tr-TR", "DE": "de-DE", "ES": "es-ES", "IT": "it-IT"}
    locale = locale_map.get(country, "en-US")
    
    identity = {
        "entity_type": entity_type,
        "first_name": first_name,
        "last_name": last_name,
        "email": email,
        "phone": phone,
        "address": address,
        "city": location.get("city", "Paris"),
        "zip_code": location.get("zip", "75001"),
        "country": country,
        "os": os_type,
        "screen": screen_resolution,
        "device_type": device_type,
        "locale": locale,
        "promo_code": "",
        "commentaire": "",
        "livraison": {
            "type": "domicile",
            "transporteur": "",
            "strategy": "preferred_list",
            "preferred_points": [],
            "fallback_to_first": True
        }
    }
    
    if entity_type in ("company", "pro"):
        company_name = f"{random.choice(company_names) if company_names else 'Company'} {last_name}"
        identity["invoice_title"] = f"{company_name} Ltd."
        identity["tax_office"] = f"{location.get('city', 'City')} Tax Office"
        identity["tax_number"] = ''.join(str(random.randint(0, 9)) for _ in range(10))
    
    return identity

# ==================== EXTRACTION CARTES TEST ====================
def list_platforms(test_cards_db):
    return list(test_cards_db["test_cards_database"].keys())

def list_card_types(test_cards_db, platform):
    return list(test_cards_db["test_cards_database"][platform].keys())

def get_cards_from_platform(test_cards_db, platform, card_type):
    return test_cards_db["test_cards_database"][platform][card_type]

def extract_card_info(card_data):
    return {
        "card_number": card_data["number"],
        "card_expiry": card_data["expiry"],
        "cvv": card_data["cvv"]
    }


def get_all_success_cards(test_cards_db):
    """Retourne la liste de toutes les cartes 'success' (qui passent) : (platform, card_type, card_name, card_data)."""
    out = []
    db = test_cards_db.get("test_cards_database", {})
    for platform, types in db.items():
        if "success" not in types:
            continue
        for card_name, card_data in types["success"].items():
            out.append((platform, "success", card_name, card_data))
    return out


# ==================== CREATION / SUPPRESSION PROFIL ====================
def create_profile_on_disk(profile_id: str, identity: dict, payment: dict):
    """DEPRECATED: Redirige vers create_unified_profile_from_identity pour créer des profils unifiés."""
    return create_unified_profile_from_identity(profile_id, identity, payment)


def create_unified_profile_from_identity(profile_id: str, identity: dict, payment: dict):
    """
    Crée un profil unifié (Desktop + Mobile) à partir d'une identité et d'un paiement.
    Utilisé par les modes VIRTUEL, TEST CARDS, etc.
    """
    profile_dir = PROFILES_DIR / profile_id
    profile_dir.mkdir(parents=True, exist_ok=True)
    
    # Extraire les données communes de l'identité
    country = identity.get("country", "FR")
    entity_type = identity.get("entity_type", "perso")
    
    # Générer fingerprint desktop
    identity_desktop = identity.copy()
    identity_desktop["device_type"] = "desktop"
    identity_desktop["os"] = "windows"
    fingerprint_desktop = generate_stable_fingerprint(identity_desktop)
    screen_desktop = f"{fingerprint_desktop['screen']['width']}x{fingerprint_desktop['screen']['height']}"
    
    # Générer fingerprint mobile
    identity_mobile = identity.copy()
    identity_mobile["device_type"] = "mobile"
    identity_mobile["os"] = "android"
    fingerprint_mobile = generate_stable_fingerprint(identity_mobile)
    screen_mobile = f"{fingerprint_mobile['screen']['width']}x{fingerprint_mobile['screen']['height']}"
    
    # Construire l'identité commune (sans champs spécifiques au device)
    identity_common = {k: v for k, v in identity.items() 
                       if k not in ['os', 'screen', 'device_type', 'locale']}
    
    # Structure unifiée
    metadata = {
        "identity": identity_common,
        "payment": payment,
        "proxy": {
            "enabled": False,
            "type": "socks5",
            "address": "",
            "port": "",
            "username": "",
            "password": ""
        },
        "devices": {
            "desktop": {
                "os": "windows",
                "screen": screen_desktop,
                "device_type": "desktop",
                "locale": identity_desktop.get("locale", "fr-FR"),
                "fingerprint": fingerprint_desktop,
                "last_used": None
            },
            "mobile": {
                "os": "android",
                "screen": screen_mobile,
                "device_type": "mobile",
                "locale": identity_mobile.get("locale", "fr-FR"),
                "fingerprint": fingerprint_mobile,
                "last_used": None
            }
        }
    }
    
    metadata_file = profile_dir / "metadata.json"
    with open(metadata_file, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=4, ensure_ascii=False)
    
    card_num = payment.get('card_number', '')
    card_display = f"****{card_num[-4:]}" if len(card_num) >= 4 else card_num
    
    print(f"\n  {Colors.GREEN}[PROFIL UNIFIE CREE]{Colors.RESET} {profile_id}")
    print(f"  {'.'*60}")
    print(f"    Email      : {identity_common.get('email', '')}")
    print(f"    Carte      : {card_display}")
    print(f"    Type       : {entity_type.upper()} | Pays: {country}")
    print(f"    Desktop    : {screen_desktop} (Windows)")
    print(f"    Mobile     : {screen_mobile} (Android)")
    if identity_common.get('commentaire'):
        print(f"    Commentaire: {identity_common['commentaire']}")
    print(f"  {'.'*60}")


def create_unified_profile(profile_id: str, profile_data: dict):
    """
    Crée un profil unifié avec Desktop + Mobile dans un seul fichier.
    Structure:
    {
        "identity": { données communes },
        "payment": { ... },
        "devices": {
            "desktop": { fingerprint, screen, os, device_type, last_used },
            "mobile": { fingerprint, screen, os, device_type, last_used }
        }
    }
    """
    profile_dir = PROFILES_DIR / profile_id
    profile_dir.mkdir(parents=True, exist_ok=True)
    
    # Générer les données pour desktop
    identity_desktop, payment = generate_missing_data(profile_data, "desktop")
    fingerprint_desktop = generate_stable_fingerprint(identity_desktop)
    screen_desktop = f"{fingerprint_desktop['screen']['width']}x{fingerprint_desktop['screen']['height']}"
    
    # Générer les données pour mobile
    identity_mobile, _ = generate_missing_data(profile_data, "mobile")
    fingerprint_mobile = generate_stable_fingerprint(identity_mobile)
    screen_mobile = f"{fingerprint_mobile['screen']['width']}x{fingerprint_mobile['screen']['height']}"
    
    # Données communes (prendre de desktop, enlever les champs spécifiques au device)
    identity_common = {k: v for k, v in identity_desktop.items() 
                       if k not in ['os', 'screen', 'device_type', 'locale']}
    
    # Structure unifiée
    metadata = {
        "identity": identity_common,
        "payment": payment,
        "devices": {
            "desktop": {
                "os": "windows",
                "screen": screen_desktop,
                "device_type": "desktop",
                "locale": identity_desktop.get("locale", "fr-FR"),
                "fingerprint": fingerprint_desktop,
                "last_used": None
            },
            "mobile": {
                "os": "android",
                "screen": screen_mobile,
                "device_type": "mobile",
                "locale": identity_mobile.get("locale", "fr-FR"),
                "fingerprint": fingerprint_mobile,
                "last_used": None
            }
        }
    }
    
    metadata_file = profile_dir / "metadata.json"
    with open(metadata_file, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=4, ensure_ascii=False)
    
    print(f"\n  {Colors.GREEN}[PROFIL UNIFIE CREE]{Colors.RESET} {profile_id}")
    print(f"  {'.'*60}")
    print(f"    Email      : {identity_common.get('email', '')}")
    card_num = payment.get('card_number', '')
    card_display = f"****{card_num[-4:]}" if len(card_num) >= 4 else card_num
    print(f"    Carte      : {card_display}")
    print(f"    Desktop    : {screen_desktop} (Windows)")
    print(f"    Mobile     : {screen_mobile} (Android)")
    if identity_common.get('commentaire'):
        print(f"    Commentaire: {identity_common['commentaire']}")
    print(f"  {'.'*60}")

def mode_delete():
    """Suppression d'un ou plusieurs profils : tableau unifié, choix multiple ou tous."""
    clear_screen()
    common_print_header("SUPPRIMER DES PROFILS")
    print()

    profiles = list_profiles_for_display()
    if not profiles:
        print_info("Aucun profil a supprimer.")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    print(f"  {Colors.BOLD}{Colors.YELLOW}SELECTION DES PROFILS A SUPPRIMER{Colors.RESET}\n")
    display_profiles(profiles)
    print(f"\n  {Colors.GREEN}[A]{Colors.RESET} Tous les profils   {Colors.GREEN}[M]{Colors.RESET} Plusieurs (ex: 1,3,5)   {Colors.RED}[0]{Colors.RESET} Annuler")
    print_separator()

    try:
        choix = input(f"\n  {Colors.CYAN}Numero(s) des profils a supprimer : {Colors.RESET}").strip()
        if not choix or choix == "0":
            print_info("Annule.")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return

        if choix.upper() == "A":
            to_delete = [p["name"] for p in profiles]
        elif choix.upper() == "M" or "," in choix:
            indices_str = input(f"  {Colors.CYAN}Indices (ex: 1,3,5) : {Colors.RESET}").strip() if choix.upper() == "M" else choix
            indices = [int(i.strip()) for i in indices_str.split(",") if i.strip()]
            to_delete = [profiles[i - 1]["name"] for i in indices if 1 <= i <= len(profiles)]
            if not to_delete:
                print_error("Aucun indice valide (ex: 1,2,3).")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                return
        else:
            idx = int(choix)
            if idx < 1 or idx > len(profiles):
                print_error("Numero invalide.")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                return
            to_delete = [profiles[idx - 1]["name"]]

        confirm = input(f"\n  Supprimer {len(to_delete)} profil(s) ? (o/N) : ").strip().lower()
        if confirm not in ("o", "oui"):
            print_info("Annule.")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return

        for name in to_delete:
            path = PROFILES_DIR / name
            try:
                shutil.rmtree(path)
                print_success(f"Profil '{name}' supprime.")
            except OSError as e:
                print_error(f"Impossible de supprimer '{name}': {e}")

        last_run_file = DATA_DIR / "last_run.json"
        if last_run_file.exists():
            try:
                with open(last_run_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if set(data.get("profiles") or []) & set(to_delete):
                    last_run_file.unlink()
            except (OSError, IOError, json.JSONDecodeError):
                pass
    except ValueError:
        print_error("Saisie invalide (numero ou 1,3,5 ou A).")
    except OSError as e:
        print_error(str(e))
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))


def reset_profile(profile_name: str) -> bool:
    """Remet un profil comme neuf : supprime cookies, logs, screenshots ; efface last_used. Garde identity/payment/fingerprint."""
    path = PROFILES_DIR / profile_name
    if not path.is_dir() or not (path / "metadata.json").exists():
        return False
    try:
        if (path / "cookies.json").exists():
            (path / "cookies.json").unlink()
        if (path / "logs").is_dir():
            shutil.rmtree(path / "logs")
        if (path / "screenshots").is_dir():
            shutil.rmtree(path / "screenshots")
        with open(path / "metadata.json", "r", encoding="utf-8") as f:
            data = json.load(f)
        data["last_used"] = None
        with open(path / "metadata.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except (OSError, json.JSONDecodeError):
        return False


def mode_edit():
    """Modifier un profil existant."""
    profiles = list_profile_names()
    if not profiles:
        print_error("Aucun profil disponible")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    # Adapter la taille de la console
    resize_console(len(profiles) + 10, min_cols=90)
    
    clear_screen()
    common_print_header("MODIFIER UN PROFIL")
    print()
    
    # Afficher les profils avec indication si unifié
    print(f"  {Colors.BOLD}{Colors.YELLOW}PROFILS DISPONIBLES{Colors.RESET}\n")
    for idx, name in enumerate(profiles, 1):
        # Vérifier si c'est un profil unifié
        meta_path = PROFILES_DIR / name / "metadata.json"
        is_unified = False
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
                is_unified = "devices" in meta
        except Exception:
            pass
        marker = f"{Colors.GREEN}[U]{Colors.RESET}" if is_unified else "   "
        print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {marker} {name}")
    print(f"\n  {Colors.GREEN}[U]{Colors.RESET} = Profil unifié (Desktop + Mobile)")
    print(f"\n  {Colors.RED}[0]{Colors.RESET} Annuler")
    print_separator()
    
    choice = input(f"\n  {Colors.CYAN}Profil a modifier : {Colors.RESET}").strip()
    
    if choice == "0" or choice == "":
        return
    
    try:
        idx = int(choice) - 1
        if idx < 0 or idx >= len(profiles):
            print_error(_msg("prompt_invalid_choice", "Choix invalide"))
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return
        profile_name = profiles[idx]
    except ValueError:
        print_error("Entrez un numero valide")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    # Charger les données du profil
    profile_path = PROFILES_DIR / profile_name / "metadata.json"
    try:
        with open(profile_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print_error(f"Erreur lecture profil: {e}")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    # Détecter si c'est un profil unifié
    is_unified = "devices" in data
    
    # Pour les anciens profils : détecter le profil jumeau (Mobile <-> PC)
    twin_profile_name = None
    twin_profile_path = None
    if not is_unified:
        if profile_name.endswith("_Mobile"):
            base_name = profile_name[:-7]  # Enlever "_Mobile"
            twin_profile_name = f"{base_name}_PC"
        elif profile_name.endswith("_PC"):
            base_name = profile_name[:-3]  # Enlever "_PC"
            twin_profile_name = f"{base_name}_Mobile"
        
        if twin_profile_name:
            potential_twin_path = PROFILES_DIR / twin_profile_name / "metadata.json"
            if potential_twin_path.exists():
                twin_profile_path = potential_twin_path
    
    ident = data.get("identity", {})
    payment = data.get("payment", {})
    livraison = ident.get("livraison", {})
    
    # Menu d'édition
    while True:
        # Adapter la taille pour voir tout le menu (ajout section proxy)
        menu_height = 48 if is_unified else 45
        resize_console(menu_height, min_cols=90)
        
        clear_screen()
        common_print_header(f"MODIFIER : {profile_name}")
        print()
        
        # Afficher le type de profil
        if is_unified:
            print(f"  {Colors.GREEN}[UNIFIE] Profil avec Desktop + Mobile integres{Colors.RESET}")
            devices = data.get("devices", {})
            desktop = devices.get("desktop", {})
            mobile = devices.get("mobile", {})
            print(f"  {Colors.CYAN}Desktop:{Colors.RESET} {desktop.get('screen', '?')} ({desktop.get('os', '?')})")
            print(f"  {Colors.MAGENTA}Mobile:{Colors.RESET}  {mobile.get('screen', '?')} ({mobile.get('os', '?')})")
        elif twin_profile_path:
            print(f"  {Colors.MAGENTA}[LIEN] Synchronise avec : {twin_profile_name}{Colors.RESET}")
        print(f"  {Colors.WHITE}Tapez le numero du champ a modifier, puis entrez la nouvelle valeur{Colors.RESET}")
        print()
        
        # Afficher les valeurs actuelles
        print(f"  {Colors.BOLD}{Colors.YELLOW}IDENTITE{Colors.RESET}")
        print(f"  {Colors.CYAN}[1]{Colors.RESET} Prenom       : {Colors.WHITE}{ident.get('first_name', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[2]{Colors.RESET} Nom          : {Colors.WHITE}{ident.get('last_name', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[3]{Colors.RESET} Email        : {Colors.WHITE}{ident.get('email', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[4]{Colors.RESET} Telephone    : {Colors.WHITE}{ident.get('phone', '')}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}{Colors.YELLOW}ADRESSE{Colors.RESET}")
        print(f"  {Colors.CYAN}[5]{Colors.RESET} Adresse      : {Colors.WHITE}{ident.get('address', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[6]{Colors.RESET} Code postal  : {Colors.WHITE}{ident.get('zip_code', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[7]{Colors.RESET} Ville        : {Colors.WHITE}{ident.get('city', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[8]{Colors.RESET} Pays         : {Colors.WHITE}{ident.get('country', '')}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}{Colors.YELLOW}PAIEMENT{Colors.RESET}")
        card_num = payment.get('card_number', '')
        card_display = f"****{card_num[-4:]}" if len(card_num) >= 4 else "Non defini"
        print(f"  {Colors.CYAN}[9]{Colors.RESET} Carte (apercu)    : {Colors.WHITE}{card_display}{Colors.RESET}")
        print(f"  {Colors.CYAN}[10]{Colors.RESET} N° carte complet : {Colors.MAGENTA}(modifier pour changer){Colors.RESET}")
        print(f"  {Colors.CYAN}[11]{Colors.RESET} Expiration       : {Colors.WHITE}{payment.get('card_expiry', '')}{Colors.RESET}")
        print(f"  {Colors.CYAN}[12]{Colors.RESET} CVV              : {Colors.WHITE}{'***' if payment.get('cvv') else 'Non defini'}{Colors.RESET}")
        print(f"  {Colors.CYAN}[13]{Colors.RESET} Titre carte      : {Colors.WHITE}{payment.get('card_titre', '')}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}{Colors.YELLOW}LIVRAISON{Colors.RESET}")
        liv_type = livraison.get('type', 'domicile')
        print(f"  {Colors.CYAN}[14]{Colors.RESET} Type             : {Colors.WHITE}{liv_type}{Colors.RESET}  {Colors.MAGENTA}(domicile/point_relais){Colors.RESET}")
        
        # Afficher les options de point relais seulement si type = point_relais
        if liv_type == "point_relais":
            transporteur = livraison.get('transporteur', '') or '(non défini)'
            print(f"  {Colors.CYAN}[15]{Colors.RESET} Transporteur     : {Colors.WHITE}{transporteur}{Colors.RESET}  {Colors.MAGENTA}(chronopost/colissimo/mondial){Colors.RESET}")
            
            strategy = livraison.get('strategy', 'preferred_list')
            strategy_label = "Premier disponible" if strategy == "first_available" else "Points préférés"
            print(f"  {Colors.CYAN}[16]{Colors.RESET} Stratégie        : {Colors.WHITE}{strategy_label}{Colors.RESET}")
            
            # Afficher les options de points préférés seulement si stratégie = preferred_list
            if strategy == "preferred_list":
                preferred = livraison.get('preferred_points', [])
                preferred_display = ', '.join(preferred) if preferred else '(aucun)'
                print(f"  {Colors.CYAN}[17]{Colors.RESET} Points préférés  : {Colors.WHITE}{preferred_display}{Colors.RESET}")
                
                fallback = livraison.get('fallback_to_first', True)
                fallback_label = f"{Colors.GREEN}OUI{Colors.RESET}" if fallback else f"{Colors.RED}NON{Colors.RESET}"
                print(f"  {Colors.CYAN}[18]{Colors.RESET} Fallback premier : {fallback_label}  {Colors.MAGENTA}(si aucun préféré trouvé){Colors.RESET}")
        else:
            print(f"  {Colors.WHITE}[--]{Colors.RESET} (Options point relais masquées)")
        
        print()
        print(f"  {Colors.BOLD}{Colors.YELLOW}PROXY{Colors.RESET}")
        proxy = data.get("proxy", {})
        proxy_enabled = proxy.get("enabled", False)
        proxy_status = f"{Colors.GREEN}ACTIF{Colors.RESET}" if proxy_enabled else f"{Colors.RED}INACTIF{Colors.RESET}"
        print(f"  {Colors.CYAN}[20]{Colors.RESET} Proxy            : {proxy_status}")
        proxy_type = proxy.get("type", "http")
        print(f"  {Colors.CYAN}[21]{Colors.RESET} Type             : {Colors.WHITE}{proxy_type}{Colors.RESET}  {Colors.MAGENTA}(http/https/socks5){Colors.RESET}")
        proxy_addr = proxy.get("address", "") or "(non configure)"
        print(f"  {Colors.CYAN}[22]{Colors.RESET} Adresse:Port     : {Colors.WHITE}{proxy_addr}{Colors.RESET}")
        proxy_user = proxy.get("username", "") or "(vide)"
        print(f"  {Colors.CYAN}[23]{Colors.RESET} Username         : {Colors.WHITE}{proxy_user}{Colors.RESET}")
        proxy_pass = "***" if proxy.get("password") else "(vide)"
        print(f"  {Colors.CYAN}[24]{Colors.RESET} Password         : {Colors.WHITE}{proxy_pass}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}{Colors.YELLOW}AUTRES{Colors.RESET}")
        print(f"  {Colors.CYAN}[25]{Colors.RESET} Code promo       : {Colors.WHITE}{ident.get('promo_code', '') or '(vide)'}{Colors.RESET}")
        print(f"  {Colors.CYAN}[26]{Colors.RESET} Commentaire      : {Colors.WHITE}{ident.get('commentaire', '') or '(vide)'}{Colors.RESET}")
        _ap = ident.get('account_password', '')
        _sp = ident.get('site_passwords', {})
        _pwd_disp = '***' if _ap else (f'{len(_sp)} site(s)' if _sp else '(vide)')
        print(f"  {Colors.CYAN}[27]{Colors.RESET} Mot de passe compte : {Colors.WHITE}{_pwd_disp}{Colors.RESET}")
        print()
        print(f"  {Colors.BOLD}{Colors.YELLOW}INFORMATIONS (lecture seule){Colors.RESET}")
        last_ip = data.get("last_ip", "(jamais connecte)")
        print(f"  {Colors.WHITE}[--]{Colors.RESET} Derniere IP      : {Colors.CYAN}{last_ip}{Colors.RESET}")
        print_separator()
        print(f"  {Colors.GREEN}[S]{Colors.RESET} Sauvegarder    {Colors.RED}[0]{Colors.RESET} Annuler")
        print_separator()
        
        edit_choice = input(f"\n  {Colors.CYAN}Numero du champ (1-26) ou S/0 : {Colors.RESET}").strip().upper()
        
        if edit_choice == "0":
            return
        
        if edit_choice == "S":
            # Sauvegarder le profil
            data["identity"] = ident
            data["payment"] = payment
            try:
                with open(profile_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                print(f"\n  {Colors.GREEN}[OK] Profil sauvegarde : {profile_name}{Colors.RESET}")
                
                if is_unified:
                    print(f"  {Colors.CYAN}[INFO] Profil unifie - Desktop et Mobile mis a jour{Colors.RESET}")
            except Exception as e:
                print_error(f"Erreur sauvegarde: {e}")
            
            # Synchroniser avec le profil jumeau (seulement pour anciens profils non-unifiés)
            if not is_unified and twin_profile_path:
                try:
                    with open(twin_profile_path, "r", encoding="utf-8") as f:
                        twin_data = json.load(f)
                    
                    # Copier les champs partagés (identité, paiement, livraison)
                    # MAIS conserver les champs spécifiques au device (os, screen, device_type, fingerprint)
                    twin_ident = twin_data.get("identity", {})
                    
                    # Champs à synchroniser
                    sync_fields = ["first_name", "last_name", "email", "phone", "address", 
                                   "zip_code", "city", "country", "entity_type", "promo_code", 
                                   "commentaire", "livraison"]
                    for field in sync_fields:
                        if field in ident:
                            twin_ident[field] = ident[field]
                    
                    twin_data["identity"] = twin_ident
                    twin_data["payment"] = payment.copy()  # Copier tout le paiement
                    
                    # Synchroniser le proxy s'il existe
                    if "proxy" in data:
                        twin_data["proxy"] = data["proxy"]
                    elif "proxy" in twin_data:
                        del twin_data["proxy"]  # Supprimer si le principal n'en a pas
                    
                    with open(twin_profile_path, "w", encoding="utf-8") as f:
                        json.dump(twin_data, f, indent=2, ensure_ascii=False)
                    print(f"  {Colors.GREEN}[OK] Profil jumeau synchronise : {twin_profile_name}{Colors.RESET}")
                except Exception as e:
                    print(f"  {Colors.YELLOW}[!] Erreur sync jumeau: {e}{Colors.RESET}")
            
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return
        
        # Modifier un champ
        field_map = {
            "1": ("identity", "first_name", "Prenom"),
            "2": ("identity", "last_name", "Nom"),
            "3": ("identity", "email", "Email"),
            "4": ("identity", "phone", "Telephone"),
            "5": ("identity", "address", "Adresse"),
            "6": ("identity", "zip_code", "Code postal"),
            "7": ("identity", "city", "Ville"),
            "8": ("identity", "country", "Pays (code 2 lettres)"),
            "9": None,  # Lecture seule
            "10": ("payment", "card_number", "Numero de carte"),
            "11": ("payment", "card_expiry", "Expiration (MM/YY)"),
            "12": ("payment", "cvv", "CVV"),
            "13": ("payment", "card_titre", "Titre de la carte"),
            "14": ("livraison", "type", "Type (domicile/point_relais)"),
            "15": ("livraison", "transporteur", "Transporteur"),
            "16": ("livraison", "strategy", "Strategie"),
            "17": ("livraison", "preferred_points", "Points preferes"),
            "18": ("livraison", "fallback_to_first", "Fallback premier"),
            "20": ("proxy", "enabled", "Proxy actif"),
            "21": ("proxy", "type", "Type proxy (http/https/socks5)"),
            "22": ("proxy", "address", "Adresse:Port (ex: 192.168.1.1:8080)"),
            "23": ("proxy", "username", "Username proxy"),
            "24": ("proxy", "password", "Password proxy"),
            "25": ("identity", "promo_code", "Code promo"),
            "26": ("identity", "commentaire", "Commentaire"),
            "27": ("identity", "account_password", "Mot de passe compte (optionnel, sinon genere par site)"),
        }
        
        # Initialiser le proxy si nécessaire
        if "proxy" not in data:
            data["proxy"] = {"enabled": False, "type": "http", "address": "", "username": "", "password": ""}
        proxy = data["proxy"]
        
        if edit_choice == "9":
            print(f"\n  {Colors.YELLOW}[!] Champ en lecture seule - modifiez [10] pour changer le numero{Colors.RESET}")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            continue
        
        # Champ [15] : sélection transporteur (menu)
        if edit_choice == "15":
            if livraison.get("type") != "point_relais":
                print(f"\n  {Colors.YELLOW}[!] Changez d'abord le type en 'point_relais' (champ 14){Colors.RESET}")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                continue
            current = livraison.get("transporteur", "")
            print(f"\n  Valeur actuelle : {Colors.YELLOW}{current or '(vide)'}{Colors.RESET}")
            print(f"\n  {Colors.CYAN}[1]{Colors.RESET} chronopost")
            print(f"  {Colors.CYAN}[2]{Colors.RESET} colissimo")
            print(f"  {Colors.CYAN}[3]{Colors.RESET} mondial_relay")
            choice = input(f"\n  {Colors.CYAN}Choix (1-3) : {Colors.RESET}").strip()
            transporteurs = {"1": "chronopost", "2": "colissimo", "3": "mondial_relay"}
            if choice in transporteurs:
                livraison["transporteur"] = transporteurs[choice]
                ident["livraison"] = livraison
                print(f"  {Colors.GREEN}[OK] Transporteur : {transporteurs[choice]}{Colors.RESET}")
            else:
                print(f"  {Colors.YELLOW}[--] Valeur conservee{Colors.RESET}")
            time.sleep(0.5)
            continue
        
        # Champ [16] : sélection stratégie (menu)
        if edit_choice == "16":
            if livraison.get("type") != "point_relais":
                print(f"\n  {Colors.YELLOW}[!] Changez d'abord le type en 'point_relais' (champ 14){Colors.RESET}")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                continue
            current = livraison.get("strategy", "preferred_list")
            print(f"\n  Valeur actuelle : {Colors.YELLOW}{current}{Colors.RESET}")
            print(f"\n  {Colors.CYAN}[1]{Colors.RESET} first_available  - Toujours prendre le premier disponible")
            print(f"  {Colors.CYAN}[2]{Colors.RESET} preferred_list   - Chercher dans une liste de préférés")
            choice = input(f"\n  {Colors.CYAN}Choix (1-2) : {Colors.RESET}").strip()
            strategies = {"1": "first_available", "2": "preferred_list"}
            if choice in strategies:
                livraison["strategy"] = strategies[choice]
                ident["livraison"] = livraison
                print(f"  {Colors.GREEN}[OK] Stratégie : {strategies[choice]}{Colors.RESET}")
            else:
                print(f"  {Colors.YELLOW}[--] Valeur conservee{Colors.RESET}")
            time.sleep(0.5)
            continue
        
        # Champ [17] : édition des points préférés
        if edit_choice == "17":
            if livraison.get("type") != "point_relais" or livraison.get("strategy") != "preferred_list":
                print(f"\n  {Colors.YELLOW}[!] Cette option nécessite type='point_relais' et strategy='preferred_list'{Colors.RESET}")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                continue
            current = livraison.get("preferred_points", [])
            print(f"\n  Points préférés actuels : {Colors.YELLOW}{current if current else '(aucun)'}{Colors.RESET}")
            print(f"\n  {Colors.MAGENTA}Entrez les noms des points séparés par des virgules{Colors.RESET}")
            print(f"  {Colors.MAGENTA}Exemple: Créatio'M, TABAC PRESSE, Autre Point{Colors.RESET}")
            print(f"  {Colors.MAGENTA}(vide = conserver){Colors.RESET}")
            new_value = input(f"\n  {Colors.CYAN}Points préférés : {Colors.RESET}").strip()
            if new_value:
                # Parser les points séparés par des virgules
                points = [p.strip() for p in new_value.split(",") if p.strip()]
                livraison["preferred_points"] = points
                ident["livraison"] = livraison
                print(f"  {Colors.GREEN}[OK] Points préférés : {points}{Colors.RESET}")
            else:
                print(f"  {Colors.YELLOW}[--] Valeur conservee{Colors.RESET}")
            time.sleep(0.5)
            continue
        
        # Champ [18] : toggle fallback_to_first
        if edit_choice == "18":
            if livraison.get("type") != "point_relais" or livraison.get("strategy") != "preferred_list":
                print(f"\n  {Colors.YELLOW}[!] Cette option nécessite type='point_relais' et strategy='preferred_list'{Colors.RESET}")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                continue
            current = livraison.get("fallback_to_first", True)
            new_value = not current
            livraison["fallback_to_first"] = new_value
            ident["livraison"] = livraison
            status = f"{Colors.GREEN}ACTIVE{Colors.RESET}" if new_value else f"{Colors.RED}DESACTIVE{Colors.RESET}"
            print(f"\n  {Colors.GREEN}[OK] Fallback premier disponible : {status}{Colors.RESET}")
            time.sleep(0.5)
            continue
        
        # Champ [20] : toggle proxy on/off
        if edit_choice == "20":
            current_state = proxy.get("enabled", False)
            new_state = not current_state
            proxy["enabled"] = new_state
            data["proxy"] = proxy
            status = f"{Colors.GREEN}ACTIVE{Colors.RESET}" if new_state else f"{Colors.RED}DESACTIVE{Colors.RESET}"
            print(f"\n  {Colors.GREEN}[OK] Proxy {status}{Colors.RESET}")
            time.sleep(0.5)
            continue
        
        # Entrée vide = retour au menu précédent
        if edit_choice == "":
            return
        
        if edit_choice not in field_map or field_map[edit_choice] is None:
            print_error(_msg("prompt_invalid_choice", "Choix invalide"))
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            continue
        
        section, field, label = field_map[edit_choice]
        
        # Obtenir la valeur actuelle
        if section == "identity":
            current = ident.get(field, "")
        elif section == "payment":
            current = payment.get(field, "")
        elif section == "livraison":
            current = livraison.get(field, "")
        elif section == "proxy":
            current = proxy.get(field, "")
        else:
            current = ""
        
        # Champs avec menu de sélection
        choice_fields = {
            ("livraison", "type"): ["domicile", "point_relais"],
            ("identity", "country"): ["FR", "BE", "CH", "LU", "CA", "DE", "ES", "IT", "UK", "US"],
            ("identity", "entity_type"): ["perso", "pro"],
            ("proxy", "type"): ["http", "https", "socks5"],
        }
        
        field_key = (section, field)
        if field_key in choice_fields:
            options = choice_fields[field_key]
            print(f"\n  Valeur actuelle : {Colors.YELLOW}{current}{Colors.RESET}")
            print(f"\n  {Colors.BOLD}Choisissez une option :{Colors.RESET}")
            for i, opt in enumerate(options, 1):
                marker = f"{Colors.GREEN}*{Colors.RESET}" if opt == current else " "
                print(f"  {marker} {Colors.CYAN}[{i}]{Colors.RESET} {opt}")
            print(f"    {Colors.CYAN}[0]{Colors.RESET} Conserver la valeur actuelle")
            
            opt_choice = input(f"\n  {Colors.CYAN}Votre choix : {Colors.RESET}").strip()
            
            if opt_choice == "0" or opt_choice == "":
                print(f"  {Colors.YELLOW}[--] Valeur conservee{Colors.RESET}")
            else:
                try:
                    opt_idx = int(opt_choice) - 1
                    if 0 <= opt_idx < len(options):
                        new_value = options[opt_idx]
                        if section == "identity":
                            ident[field] = new_value
                        elif section == "livraison":
                            livraison[field] = new_value
                            ident["livraison"] = livraison
                        elif section == "proxy":
                            proxy[field] = new_value
                            data["proxy"] = proxy
                        print(f"  {Colors.GREEN}[OK] Modifie : {new_value}{Colors.RESET}")
                    else:
                        print_error(_msg("prompt_invalid_choice", "Choix invalide"))
                except ValueError:
                    print_error(_msg("prompt_invalid_choice", "Choix invalide"))
        else:
            # Saisie libre pour les autres champs
            print(f"\n  Valeur actuelle : {Colors.YELLOW}{current}{Colors.RESET}")
            new_value = input(f"  Nouvelle valeur pour {label} (vide = conserver) : ").strip()
            
            if new_value:
                if section == "identity":
                    ident[field] = new_value
                elif section == "payment":
                    payment[field] = new_value
                elif section == "livraison":
                    livraison[field] = new_value
                    ident["livraison"] = livraison
                elif section == "proxy":
                    proxy[field] = new_value
                    data["proxy"] = proxy
                print(f"  {Colors.GREEN}[OK] Modifie !{Colors.RESET}")
            else:
                print(f"  {Colors.YELLOW}[--] Valeur conservee{Colors.RESET}")
        
        time.sleep(0.5)


def mode_reset():
    """Reset d'un ou plusieurs profils : supprime cookies, logs, screenshots ; efface derniere execution. Donnees du profil conservees."""
    clear_screen()
    common_print_header("RESET DES PROFILS")
    print()
    print(f"  {Colors.YELLOW}Remet le(s) profil(s) comme neuf(s) :{Colors.RESET}")
    print("  - Cookies, logs et screenshots supprimes")
    print("  - Derniere execution effacee (affichage \"Jamais\")")
    print("  - Identite, carte et fingerprint conserves")
    print()

    profiles = list_profiles_for_display()
    if not profiles:
        print_info("Aucun profil a reset.")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    print(f"  {Colors.BOLD}{Colors.YELLOW}SELECTION DES PROFILS A RESET{Colors.RESET}\n")
    display_profiles(profiles)
    print(f"\n  {Colors.GREEN}[A]{Colors.RESET} Tous les profils   {Colors.GREEN}[M]{Colors.RESET} Plusieurs (ex: 1,3,5)   {Colors.RED}[0]{Colors.RESET} Annuler")
    print_separator()

    try:
        choix = input(f"\n  {Colors.CYAN}Numero(s) des profils a reset : {Colors.RESET}").strip()
        if not choix or choix == "0":
            print_info("Annule.")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return

        if choix.upper() == "A":
            to_reset = [p["name"] for p in profiles]
        elif choix.upper() == "M" or "," in choix:
            indices_str = input(f"  {Colors.CYAN}Indices (ex: 1,3,5) : {Colors.RESET}").strip() if choix.upper() == "M" else choix
            indices = [int(i.strip()) for i in indices_str.split(",") if i.strip()]
            to_reset = [profiles[i - 1]["name"] for i in indices if 1 <= i <= len(profiles)]
            if not to_reset:
                print_error("Aucun indice valide (ex: 1,2,3).")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                return
        else:
            idx = int(choix)
            if idx < 1 or idx > len(profiles):
                print_error("Numero invalide.")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                return
            to_reset = [profiles[idx - 1]["name"]]

        confirm = input(f"\n  Reset {len(to_reset)} profil(s) ? (o/N) : ").strip().lower()
        if confirm not in ("o", "oui"):
            print_info("Annule.")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return

        for name in to_reset:
            if reset_profile(name):
                print_success(f"Profil '{name}' reset.")
            else:
                print_error(f"Impossible de reset '{name}'.")
    except ValueError:
        print_error("Saisie invalide (numero ou 1,3,5 ou A).")
    except OSError as e:
        print_error(str(e))
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))


# ==================== MENUS CREATION ====================
def mode_real():
    """Mode création avec cartes réelles depuis reel.json - Crée automatiquement Desktop + Mobile"""
    real_cards_data = load_real_cards()
    if not real_cards_data:
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    profiles_list = real_cards_data.get("payment_profiles", [])
    if not profiles_list:
        print_error("Aucun profil trouve dans reel.json")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    # Calculer la taille nécessaire : 6 lignes par profil + header/footer
    lines_needed = len(profiles_list) * 6 + 10
    resize_console(lines_needed, min_cols=105)
    
    clear_screen()
    common_print_header("MODE REEL - DONNEES DE REEL.JSON")
    print()
    
    # Afficher les profils disponibles avec plus de détails
    print(f"  {Colors.BOLD}{Colors.YELLOW}PROFILS DISPONIBLES{Colors.RESET}\n")
    
    for idx, p in enumerate(profiles_list, 1):
        # Nom
        first = p.get("first_name", "")
        last = p.get("last_name", "")
        name = f"{first} {last}".strip() if (first or last) else p.get("name", "Inconnu")
        
        # Type court : Perso (individual) ou Pro (company)
        ptype_raw = p.get("type", "").upper()
        ptype = "Pro" if ptype_raw == "COMPANY" else "Perso"
        
        # Carte : afficher le titre si disponible
        payment = p.get("payment", {})
        card_titre = payment.get("titre", "")
        if not card_titre:
            card_num = payment.get("card_number", "")
            card_titre = f"****{card_num[-4:]}" if len(card_num) >= 4 else "????"
        
        # Adresse
        address = p.get("address", "")[:30]
        city = p.get("city", "")
        country = p.get("country", "FR")
        
        # Téléphone
        phone = p.get("phone", "")
        
        # Code promo
        promo = p.get("promo_code", "")
        promo_display = f"{Colors.GREEN}[PROMO]{Colors.RESET}" if promo else ""
        
        # Livraison
        livraison = p.get("livraison", {})
        liv_type = livraison.get("type", "domicile")
        if liv_type == "domicile":
            liv_display = "Domicile"
        elif liv_type == "chronopost":
            liv_display = f"Chronopost"
        elif liv_type == "colissimo":
            liv_display = f"Colissimo"
        else:
            liv_display = liv_type
        
        # Commentaire
        comment = p.get("commentaire", "")
        comment_display = f" [{comment}]" if comment else ""
        
        print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {Colors.BOLD}{name}{Colors.RESET} ({ptype}) {promo_display}{comment_display}")
        print(f"      Carte    : {card_titre}")
        print(f"      Adresse  : {address}, {city} ({country})")
        print(f"      Tel      : {phone}")
        print(f"      Livraison: {liv_display}")
        print()
    
    print(f"  {'-'*70}")
    print(f"  {Colors.GREEN}[A]{Colors.RESET} Tous   {Colors.GREEN}[M]{Colors.RESET} Plusieurs (ex: 1,3,5)   {Colors.RED}[0]{Colors.RESET} Annuler")
    print(f"  {Colors.MAGENTA}Chaque profil contient Desktop + Mobile dans un seul fichier{Colors.RESET}")
    print_separator()
    
    # Sélection des profils (plus de question Desktop/Mobile)
    choix = input(f"\n  {Colors.CYAN}Profil(s) a creer : {Colors.RESET}").strip()
    if not choix or choix == "0":
        print_info("Annule.")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    selected_profiles = []
    if choix.upper() == "A":
        selected_profiles = profiles_list
    elif choix.upper() == "M" or "," in choix:
        indices_str = input(f"  {Colors.CYAN}Indices (ex: 1,3,5) : {Colors.RESET}").strip() if choix.upper() == "M" else choix
        indices = [int(i.strip()) for i in indices_str.split(",") if i.strip().isdigit()]
        selected_profiles = [profiles_list[i - 1] for i in indices if 1 <= i <= len(profiles_list)]
        if not selected_profiles:
            print_error("Aucun indice valide.")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return
    else:
        try:
            idx = int(choix)
            if 1 <= idx <= len(profiles_list):
                selected_profiles = [profiles_list[idx - 1]]
            else:
                print_error("Numero invalide.")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                return
        except ValueError:
            print_error("Saisie invalide.")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return
    
    print(f"\n  {Colors.YELLOW}[GENERATION EN COURS]{Colors.RESET}\n")
    
    created_count = 0
    for profile_data in selected_profiles:
        # Générer un ID de profil basé sur le nom
        first = profile_data.get("first_name", "")
        last = profile_data.get("last_name", "")
        raw_name = f"{first} {last}".strip() if (first or last) else profile_data.get("name", f"Real_{created_count+1}")
        
        # Nettoyer le nom pour l'ID
        base_id = raw_name.replace(" ", "_").replace("é", "e").replace("è", "e")
        base_id = base_id.replace("à", "a").replace("ç", "c").replace("ô", "o")
        base_id = ''.join(c for c in base_id if c.isalnum() or c == '_')
        
        # Créer un profil unifié (Desktop + Mobile dans un seul fichier)
        profile_id = f"Real_{base_id}"
        
        # Vérifier si le profil existe déjà
        if (PROFILES_DIR / profile_id).exists():
            print(f"  {Colors.YELLOW}[SKIP]{Colors.RESET} Profil '{profile_id}' existe deja")
            continue
        
        # Créer le profil unifié
        create_unified_profile(profile_id, profile_data)
        created_count += 1
    
    print(f"\n  {Colors.GREEN}TERMINE : {created_count} profil(s) unifie(s) cree(s) (Desktop + Mobile).{Colors.RESET}\n")
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))


def mode_virtual():
    """Mode generation virtuelle - Crée des profils unifiés (Desktop + Mobile)"""
    clear_screen()
    common_print_header("MODE VIRTUEL - GENERATION FICTIVE")
    print()
    print(f"  {Colors.YELLOW}Chaque profil contiendra Desktop + Mobile automatiquement{Colors.RESET}")
    print()
    print(f"  {Colors.CYAN}[1]{Colors.RESET} Melange FR/TR + Perso/Pro   {Colors.CYAN}[2]{Colors.RESET} FR Perso")
    print(f"  {Colors.CYAN}[3]{Colors.RESET} TR Perso   {Colors.CYAN}[4]{Colors.RESET} Pro FR")
    print_separator()

    try:
        count = int(input(f"\n  {Colors.CYAN}Nombre de profils a generer : {Colors.RESET}").strip() or "5")
    except (ValueError, TypeError):
        count = 5
    choice = input(f"  {Colors.CYAN}Votre choix (1-4) : {Colors.RESET}").strip() or "1"
    print(f"\n  {Colors.YELLOW}[GENERATION EN COURS]{Colors.RESET}\n")

    for i in range(count):
        profile_id = f"Virtual_{str(i+1).zfill(3)}"
        if choice == "1":
            entity_type = random.choice(["perso", "pro"])
            country = random.choice(["FR", "TR"])
        elif choice == "2":
            entity_type, country = "perso", "FR"
        elif choice == "3":
            entity_type, country = "perso", "TR"
        elif choice == "4":
            entity_type, country = "pro", "FR"
        else:
            entity_type, country = "perso", "FR"
        # Génère l'identité de base (le device_type n'est plus important car profil unifié)
        identity = generate_virtual_identity(entity_type, country, "desktop")
        payment = generate_fake_card()
        create_unified_profile_from_identity(profile_id, identity, payment)

    print(f"\n  {Colors.GREEN}TERMINE : {count} profils unifies crees (Desktop + Mobile).{Colors.RESET}\n")
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))

def mode_test_cards():
    """Mode generation avec cartes de test"""
    clear_screen()
    common_print_header("MODE TEST CARDS - CARTES OFFICIELLES")
    print()

    test_cards_db = load_test_cards()
    if not test_cards_db:
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    platforms = list_platforms(test_cards_db)
    for idx, platform in enumerate(platforms, 1):
        print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {platform.upper()}")
    print_separator()
    try:
        platform_choice = int(input(f"\n  {Colors.CYAN}Choix de la plateforme : {Colors.RESET}"))
        platform = platforms[platform_choice - 1]
    except (ValueError, IndexError, TypeError):
        print_error(_msg("prompt_invalid_choice", "Choix invalide"))
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    clear_screen()
    common_print_header(f"TYPES DE CARTES - {platform.upper()}")
    print()
    card_types = list_card_types(test_cards_db, platform)
    for idx, card_type in enumerate(card_types, 1):
        print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {card_type.upper()}")
    print_separator()
    try:
        type_choice = int(input(f"\n  {Colors.CYAN}Choix du type : {Colors.RESET}"))
        card_type = card_types[type_choice - 1]
    except (ValueError, IndexError, TypeError):
        print_error(_msg("prompt_invalid_choice", "Choix invalide"))
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    clear_screen()
    common_print_header(f"CARTES DISPONIBLES - {platform.upper()} / {card_type.upper()}")
    print()
    cards = get_cards_from_platform(test_cards_db, platform, card_type)
    card_list = []
    rows = []
    for idx, (card_name, card_data) in enumerate(cards.items(), 1):
        is_recommended = card_data.get("recommended", False)
        rec_mark = "[*]" if is_recommended else "   "
        rows.append([f"[{idx}]", rec_mark, card_name.upper(), card_data['brand'], card_data['number']])
        card_list.append((card_name, card_data))
    print_table(["", "REC", "NOM", "TYPE", "NUMERO"], rows)
    print(f"  {Colors.GREEN}[A]{Colors.RESET} Toutes   {Colors.GREEN}[R]{Colors.RESET} Recommandees   {Colors.CYAN}[1,2,3...]{Colors.RESET} Numero(s)")
    print_separator()
    selection = input(f"\n  {Colors.CYAN}Votre choix : {Colors.RESET}").strip().upper()

    selected_cards = []
    if selection == "A":
        selected_cards = card_list
    elif selection == "R":
        selected_cards = [(n, d) for n, d in card_list if d.get("recommended", False)]
    else:
        try:
            idx = int(selection) - 1
            selected_cards = [card_list[idx]]
        except (ValueError, IndexError, TypeError):
            print_error(_msg("prompt_invalid_choice", "Choix invalide"))
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return

    if not selected_cards:
        print_error("Aucune carte selectionnee")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    clear_screen()
    common_print_header("CONFIGURATION DES IDENTITES")
    print()
    print(f"  {Colors.YELLOW}Chaque profil contiendra Desktop + Mobile automatiquement{Colors.RESET}")
    print()
    print(f"  {Colors.CYAN}[1]{Colors.RESET} FR   {Colors.CYAN}[2]{Colors.RESET} TR   {Colors.CYAN}[3]{Colors.RESET} Melange")
    print(f"  {Colors.CYAN}[1]{Colors.RESET} Perso   {Colors.CYAN}[2]{Colors.RESET} Pro   {Colors.CYAN}[3]{Colors.RESET} Melange")
    print_separator()
    country_choice = input(f"\n  {Colors.CYAN}Choix pays : {Colors.RESET}").strip() or "1"
    entity_choice = input(f"  Choix type : {Colors.RESET}").strip() or "1"

    print(f"\n  {Colors.YELLOW}[GENERATION EN COURS]{Colors.RESET}\n")
    for idx, (card_name, card_data) in enumerate(selected_cards, 1):
        profile_id = f"Test_{platform.capitalize()}_{card_type.capitalize()}_{str(idx).zfill(3)}"
        country = "FR" if country_choice == "1" else ("TR" if country_choice == "2" else random.choice(["FR", "TR"]))
        entity_type = "perso" if entity_choice == "1" else ("pro" if entity_choice == "2" else random.choice(["perso", "pro"]))
        identity = generate_virtual_identity(entity_type, country, "desktop")
        payment = extract_card_info(card_data)
        create_unified_profile_from_identity(profile_id, identity, payment)

    print(f"\n  {Colors.GREEN}TERMINE : {len(selected_cards)} profils unifies crees (Desktop + Mobile).{Colors.RESET}\n")
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))


def mode_test_cards_random():
    """Cree N profils unifies avec cartes de test qui passent : carte, pays, type au hasard."""
    clear_screen()
    common_print_header("MODE TEST CARDS ALEATOIRE")
    print()
    print(f"  {Colors.YELLOW}Chaque profil contiendra Desktop + Mobile automatiquement{Colors.RESET}")
    print(f"  Carte success, pays FR/TR, type Perso/Pro (au hasard).")
    print_separator()

    test_cards_db = load_test_cards()
    if not test_cards_db:
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    success_cards = get_all_success_cards(test_cards_db)
    if not success_cards:
        print_error("Aucune carte 'success' dans test_cards.json")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return

    try:
        count = int(input(f"\n  {Colors.CYAN}Nombre de profils a creer : {Colors.RESET}").strip())
        if count < 1:
            count = 1
        if count > 200:
            count = 200
    except (ValueError, TypeError):
        count = 5

    countries = ["FR", "TR"]
    entity_types = ["perso", "pro"]

    print(f"\n  {Colors.YELLOW}[GENERATION EN COURS]{Colors.RESET}\n")
    for i in range(count):
        platform, card_type, card_name, card_data = random.choice(success_cards)
        country = random.choice(countries)
        entity_type = random.choice(entity_types)
        identity = generate_virtual_identity(entity_type, country, "desktop")
        payment = extract_card_info(card_data)
        profile_id = f"Test_Random_{str(i + 1).zfill(3)}"
        create_unified_profile_from_identity(profile_id, identity, payment)
        print(f"    -> {profile_id}  | {country} | {entity_type} | {platform}/{card_name}")

    print(f"\n  {Colors.GREEN}TERMINE : {count} profils unifies crees (Desktop + Mobile).{Colors.RESET}\n")
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))


# ==================== MENU PRINCIPAL ====================
def _enable_colors():
    """Active les couleurs ANSI sur Windows."""
    if os.name == 'nt':
        os.system('color')
        # Activation mode VT100 (Windows 10+)
        # OPTIMISATION: ctypes importé au niveau module
        try:
            kernel32 = ctypes.windll.kernel32
            kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)
        except Exception:
            pass


def _print_menu_box(title: str, sections: list, footer: str = None):
    """
    Affiche un menu stylisé avec bordures et couleurs.
    sections: liste de dict {'title': str, 'items': list of (key, label, color)}
    """
    width = UI_WIDTH - 4  # Marge intérieure
    
    # Caractères de bordure
    TL, TR, BL, BR = "╔", "╗", "╚", "╝"
    H, V = "═", "║"
    ML, MR = "╠", "╣"
    
    C = Colors.CYAN
    R = Colors.RESET
    B = Colors.BOLD
    
    # Haut
    print(f"  {C}{TL}{H * width}{TR}{R}")
    
    # Titre centré
    title_pad = (width - len(title)) // 2
    print(f"  {C}{V}{R}{B}{Colors.WHITE}{' ' * title_pad}{title}{' ' * (width - title_pad - len(title))}{R}{C}{V}{R}")
    
    # Ligne séparatrice après titre
    print(f"  {C}{ML}{H * width}{MR}{R}")
    
    # Sections
    for i, section in enumerate(sections):
        # Titre de section
        if section.get('title'):
            section_title = f" {section['title']} "
            left_pad = 2
            print(f"  {C}{V}{R}{' ' * left_pad}{Colors.YELLOW}{B}{section['title']}{R}{' ' * (width - left_pad - len(section['title']))}{C}{V}{R}")
            print(f"  {C}{V}{' ' * width}{V}{R}")
        
        # Items
        for key, label, color in section.get('items', []):
            key_str = f"[{key}]"
            item_color = getattr(Colors, color, Colors.CYAN)
            line = f"    {item_color}{key_str}{R} {label}"
            # Calculer la longueur visible (sans codes ANSI)
            visible_len = len(f"    [{key}] {label}")
            padding = width - visible_len
            print(f"  {C}{V}{R}{line}{' ' * padding}{C}{V}{R}")
        
        # Espacement entre sections
        if i < len(sections) - 1:
            print(f"  {C}{V}{' ' * width}{V}{R}")
    
    # Footer (bouton quitter)
    if footer:
        print(f"  {C}{V}{' ' * width}{V}{R}")
        key, label = footer
        key_str = f"[{key}]"
        line = f"    {Colors.RED}{key_str}{R} {label}"
        visible_len = len(f"    [{key}] {label}")
        padding = width - visible_len
        print(f"  {C}{V}{R}{line}{' ' * padding}{C}{V}{R}")
    
    # Bas
    print(f"  {C}{BL}{H * width}{BR}{R}")


def mode_migrate():
    """Migrer les anciens profils _Mobile/_PC vers la nouvelle structure unifiée."""
    clear_screen()
    common_print_header("MIGRATION VERS PROFILS UNIFIES")
    print()
    
    # Trouver les paires de profils à migrer
    profiles = list_profile_names()
    pairs_to_migrate = []
    processed = set()
    
    for name in profiles:
        if name in processed:
            continue
        
        # Vérifier si c'est un ancien format (_Mobile ou _PC)
        if name.endswith("_Mobile"):
            base = name[:-7]
            twin = f"{base}_PC"
        elif name.endswith("_PC"):
            base = name[:-3]
            twin = f"{base}_Mobile"
        else:
            continue
        
        # Vérifier que les deux existent
        mobile_path = PROFILES_DIR / f"{base}_Mobile" / "metadata.json"
        pc_path = PROFILES_DIR / f"{base}_PC" / "metadata.json"
        
        if mobile_path.exists() and pc_path.exists():
            pairs_to_migrate.append(base)
            processed.add(f"{base}_Mobile")
            processed.add(f"{base}_PC")
    
    if not pairs_to_migrate:
        print(f"  {Colors.YELLOW}Aucune paire de profils a migrer.{Colors.RESET}")
        print(f"  {Colors.WHITE}(Les profils doivent avoir les suffixes _Mobile et _PC){Colors.RESET}")
        input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
        return
    
    print(f"  {Colors.BOLD}{Colors.YELLOW}PAIRES DE PROFILS A MIGRER{Colors.RESET}\n")
    for idx, base in enumerate(pairs_to_migrate, 1):
        print(f"  {Colors.CYAN}[{idx}]{Colors.RESET} {base}_Mobile + {base}_PC -> {base}")
    
    print(f"\n  {Colors.GREEN}[A]{Colors.RESET} Migrer toutes les paires")
    print(f"  {Colors.RED}[0]{Colors.RESET} Annuler")
    print_separator()
    
    choice = input(f"\n  {Colors.CYAN}Votre choix : {Colors.RESET}").strip()
    
    if choice == "0" or choice == "":
        return
    
    # Sélectionner les paires à migrer
    if choice.upper() == "A":
        to_migrate = pairs_to_migrate
    else:
        try:
            indices = [int(i.strip()) for i in choice.split(",") if i.strip()]
            to_migrate = [pairs_to_migrate[i-1] for i in indices if 1 <= i <= len(pairs_to_migrate)]
            if not to_migrate:
                print_error("Aucun indice valide")
                input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
                return
        except (ValueError, IndexError):
            print_error("Saisie invalide")
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))
            return
    
    print(f"\n  {Colors.YELLOW}[MIGRATION EN COURS]{Colors.RESET}\n")
    
    migrated = 0
    for base in to_migrate:
        try:
            mobile_dir = PROFILES_DIR / f"{base}_Mobile"
            pc_dir = PROFILES_DIR / f"{base}_PC"
            new_dir = PROFILES_DIR / base
            
            # Charger les deux profils
            with open(mobile_dir / "metadata.json", "r", encoding="utf-8") as f:
                mobile_data = json.load(f)
            with open(pc_dir / "metadata.json", "r", encoding="utf-8") as f:
                pc_data = json.load(f)
            
            # Créer la structure unifiée
            # Utiliser l'identité du profil PC comme base (ou Mobile, ils devraient être identiques)
            unified = {
                "identity": pc_data.get("identity", {}),
                "payment": pc_data.get("payment", {}),
                "devices": {
                    "desktop": {
                        "os": pc_data.get("identity", {}).get("os", "windows"),
                        "screen": pc_data.get("identity", {}).get("screen", "1920x1080"),
                        "device_type": "desktop",
                        "locale": pc_data.get("identity", {}).get("locale", "fr-FR"),
                        "fingerprint": pc_data.get("fingerprint", {}),
                        "last_used": pc_data.get("last_used")
                    },
                    "mobile": {
                        "os": mobile_data.get("identity", {}).get("os", "android"),
                        "screen": mobile_data.get("identity", {}).get("screen", "412x915"),
                        "device_type": "mobile",
                        "locale": mobile_data.get("identity", {}).get("locale", "fr-FR"),
                        "fingerprint": mobile_data.get("fingerprint", {}),
                        "last_used": mobile_data.get("last_used")
                    }
                }
            }
            
            # Copier le proxy s'il existe
            if "proxy" in pc_data:
                unified["proxy"] = pc_data["proxy"]
            elif "proxy" in mobile_data:
                unified["proxy"] = mobile_data["proxy"]
            
            # Nettoyer l'identité (enlever les champs spécifiques au device)
            for field in ["os", "screen", "device_type", "locale"]:
                if field in unified["identity"]:
                    del unified["identity"][field]
            
            # Créer le nouveau dossier
            new_dir.mkdir(exist_ok=True)
            
            # Sauvegarder le profil unifié
            with open(new_dir / "metadata.json", "w", encoding="utf-8") as f:
                json.dump(unified, f, indent=2, ensure_ascii=False)
            
            # Copier les cookies si existants (avec préfixe device)
            # OPTIMISATION: shutil déjà importé au niveau module
            for src_dir, prefix in [(mobile_dir, "mobile_"), (pc_dir, "desktop_")]:
                cookies_file = src_dir / "cookies.json"
                if cookies_file.exists():
                    shutil.copy(cookies_file, new_dir / f"{prefix}cookies.json")
            
            # Supprimer les anciens dossiers
            shutil.rmtree(mobile_dir)
            shutil.rmtree(pc_dir)
            
            print(f"  {Colors.GREEN}[OK]{Colors.RESET} {base}_Mobile + {base}_PC -> {base}")
            migrated += 1
            
        except Exception as e:
            print(f"  {Colors.RED}[ERREUR]{Colors.RESET} {base}: {e}")
    
    print(f"\n  {Colors.GREEN}TERMINE : {migrated} paire(s) migree(s).{Colors.RESET}")
    input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))


def display_main_menu():
    """Affiche le menu principal de gestion des profils (design unifié avec le reste)."""
    # Redimensionner pour le menu principal (taille fixe)
    resize_console(24)
    
    clear_screen()
    _enable_colors()
    
    print()
    
    sections = [
        {
            'title': _msg("profile_section_creation", "CREATION DE PROFILS"),
            'items': [
                ('1', _msg("profile_1_real", "Mode REEL - Depuis reel.json (vos vraies cartes)"), 'GREEN'),
                ('2', _msg("profile_2_test", "Mode TEST - Cartes sandbox (Stripe, Mollie...)"), 'CYAN'),
                ('3', _msg("profile_3_virtual", "Mode VIRTUEL - Donnees fictives aleatoires"), 'MAGENTA'),
                ('4', _msg("profile_4_random", "Mode ALEATOIRE - Test cards tous types/pays"), 'MAGENTA'),
            ]
        },
        {
            'title': _msg("profile_section_management", "GESTION"),
            'items': [
                ('5', _msg("profile_5_edit", "Modifier un profil"), 'GREEN'),
                ('6', _msg("profile_6_delete", "Supprimer des profils"), 'YELLOW'),
                ('7', _msg("profile_7_reset", "Reset (cookies, logs, screenshots, derniere exec)"), 'YELLOW'),
                ('8', _msg("profile_8_migrate", "Migrer anciens profils vers format unifie"), 'CYAN'),
            ]
        }
    ]
    
    _print_menu_box(_msg("profile_menu_title", "GESTION DES PROFILS"), sections, footer=('0', _msg("profile_footer_back", "Retour au menu principal")))
    print()

def main():
    PROFILES_DIR.mkdir(exist_ok=True)
    try:
        from addons_loader import load_addons
        load_addons()
    except Exception:
        pass
    if os.name == 'nt':
        os.system('color')

    while True:
        display_main_menu()
        choice = input(f"\n  {Colors.CYAN}{_msg('prompt_choice', 'Votre choix :')} {Colors.RESET}").strip()

        if choice == "1":
            mode_real()
        elif choice == "2":
            mode_test_cards()
        elif choice == "3":
            mode_virtual()
        elif choice == "4":
            mode_test_cards_random()
        elif choice == "5":
            mode_edit()
        elif choice == "6":
            mode_delete()
        elif choice == "7":
            mode_reset()
        elif choice == "8":
            mode_migrate()
        elif choice == "0" or choice == "":
            # 0 ou Entrée vide = retour menu principal
            clear_screen()
            return 0
        else:
            print_error(_msg("prompt_invalid_choice", "Choix invalide"))
            input("\n  " + _msg("prompt_press_enter", "Appuyez sur ENTREE pour continuer..."))

if __name__ == "__main__":
    sys.exit(main() or 0)
