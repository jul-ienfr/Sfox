#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Field Patterns - Shared constants for field identification.

Used by:
- auto_to_site_config.py (config generation from recordings)
- universal_field_scanner.py (runtime field detection on unknown sites)
"""

import re
from typing import Dict, List

# HTML autocomplete attribute -> standard field name (highest priority)
AUTOCOMPLETE_MAP: Dict[str, str] = {
    "email": "email",
    "given-name": "first_name",
    "family-name": "last_name",
    "name": "full_name",
    "address-line1": "address",
    "address-line2": "address_2",
    "postal-code": "zip_code",
    "address-level2": "city",
    "address-level1": "state",
    "country": "country",
    "country-name": "country",
    "tel": "phone",
    "tel-national": "phone",
    "organization": "company",
    "cc-number": "card_number",
    "cc-name": "card_name",
    "cc-exp": "expiry",
    "cc-exp-month": "expiry_month",
    "cc-exp-year": "expiry_year",
    "cc-csc": "cvv",
    "new-password": "password",
    "current-password": "password",
}

# Regex patterns for field identification (multi-language: fr/en/de/es)
FIELD_MAPPING_PATTERNS: Dict[str, List[str]] = {
    "email": [
        r"email", r"e-mail", r"courriel", r"mail"
    ],
    "first_name": [
        r"pr[ée]nom", r"firstname", r"first_name", r"first-name", r"given.?name", r"vorname"
    ],
    "last_name": [
        r"(?<!pr[ée])nom(?!bre)", r"lastname", r"last_name", r"last-name", r"family.?name", r"surname", r"nachname"
    ],
    "address": [
        r"adresse(?!.*mail)", r"address(?!.*email)", r"street", r"rue", r"address1", r"line1", r"strasse"
    ],
    "address_2": [
        r"adresse.*2", r"address.*2", r"address2", r"line2", r"compl[ée]ment"
    ],
    "zip_code": [
        r"code.?postal", r"postcode", r"zip", r"postal", r"cp", r"plz", r"codigo.?postal"
    ],
    "city": [
        r"ville", r"city", r"localit[ée]", r"stadt", r"ciudad"
    ],
    "country": [
        r"pays", r"country", r"land", r"pais"
    ],
    "state": [
        r"[ée]tat", r"state", r"province", r"r[ée]gion", r"d[ée]partement", r"bundesland"
    ],
    "phone": [
        r"t[ée]l[ée]phone", r"phone", r"mobile", r"gsm", r"portable", r"telefon", r"telefono"
    ],
    "card_number": [
        r"card.?number", r"num[ée]ro.?carte", r"cardnumber", r"cardNumber", r"cc.?number", r"credit.?card"
    ],
    "card_name": [
        r"card.?holder", r"card.?name", r"titulaire", r"nom.?carte", r"cc.?name"
    ],
    "expiry": [
        r"expir", r"date.?exp", r"exp.?date", r"validit[ée]", r"mm.?yy", r"mm.?aa"
    ],
    "cvv": [
        r"cvv", r"cvc", r"csc", r"cvx", r"security.?code", r"crypto"
    ],
    "password": [
        r"mot.?de.?passe", r"password", r"pwd", r"passwort", r"contrase[ñn]a"
    ],
    "gender": [
        r"civilit[ée]", r"gender", r"titre", r"monsieur", r"madame", r"anrede"
    ],
    "company": [
        r"soci[ée]t[ée]", r"company", r"entreprise", r"raison.?sociale", r"firma", r"empresa"
    ],
    "chronorelais": [
        r"chronorelais", r"chronorelaisSelect", r"point.?relais", r"relais"
    ],
    "apply_promo_code": [
        r"promo", r"coupon", r"code.?promo", r"discount", r"reduction", r"voucher", r"gutschein"
    ],
    "donation_message": [
        r"donation", r"message", r"don", r"comment", r"note.?commande"
    ],
    "newsletter": [
        r"newsletter", r"news.?letter", r"inscription.?news"
    ],
    "accept_terms": [
        r"cgv", r"terms", r"conditions", r"accept", r"agree", r"consent"
    ]
}

# Types d'interaction par defaut selon le tag/type HTML
INTERACTION_MAP: Dict[str, str] = {
    "BUTTON": "button",
    "A": "button",
    "INPUT:submit": "button",
    "INPUT:button": "button",
    "INPUT:text": "input",
    "INPUT:email": "input",
    "INPUT:password": "input",
    "INPUT:tel": "input",
    "INPUT:number": "input",
    "INPUT:radio": "input",
    "INPUT:checkbox": "input",
    "SELECT": "dropdown",
    "TEXTAREA": "input"
}

# Button text patterns for universal detection (multi-language)
BUTTON_PATTERNS: Dict[str, List[str]] = {
    "add_to_cart": [
        r"add.?to.?cart", r"ajouter.?au.?panier", r"in.?den.?warenkorb",
        r"a[ñn]adir.?al.?carrito", r"buy.?now", r"acheter"
    ],
    "proceed_checkout": [
        r"proceed.?to.?checkout", r"commander", r"checkout",
        r"passer.?commande", r"zur.?kasse", r"tramitar.?pedido"
    ],
    "continue": [
        r"continue", r"continuer", r"next", r"suivant", r"weiter",
        r"siguiente", r"proceed", r"go.?to"
    ],
    "submit_order": [
        r"place.?order", r"confirmer.?la.?commande", r"submit.?order",
        r"valider", r"pay.?now", r"payer", r"bezahlen", r"finaliser"
    ],
    "go_to_payment": [
        r"continuer.?vers.?le.?paiement", r"go.?to.?payment",
        r"proceed.?to.?payment", r"paiement"
    ],
    "go_to_shipping": [
        r"continuer.?vers.?la.?livraison", r"go.?to.?shipping",
        r"proceed.?to.?shipping", r"livraison", r"exp[ée]dition"
    ],
}

# Payment iframe detection patterns (matched against src, name, title, data-testid)
PAYMENT_IFRAME_PATTERNS: Dict[str, List[str]] = {
    "stripe": [
        r"js\.stripe\.com", r"stripe\.com/v3", r"checkout\.stripe\.com",
        r"stripe\.com", r"__privateStripeFrame",
    ],
    "mollie": [
        r"mollie\.com", r"js\.mollie\.com",
        r"mollie-container", r"mollie.*card",
    ],
    "adyen": [
        r"adyen\.com", r"checkoutshopper",
        r"adyen-checkout", r"adyen.*iframe",
    ],
    "paypal": [
        r"paypal\.com", r"paypalobjects\.com",
        r"paypal.*sdk", r"paypal.*buttons",
    ],
    "braintree": [
        r"braintreegateway\.com", r"braintree-payments",
        r"braintree.*hosted",
    ],
    "payline": [r"payline\.com", r"worldline"],
    "paytr": [r"paytr\.com"],
}

# Iframe field type detection: maps provider + iframe attribute clues to card field types.
# Each entry is: provider -> list of (regex_pattern, field_type).
# The patterns are matched against the iframe src, name, id, title, data-testid
# and parent data-testid (all concatenated into a single search string).
PAYMENT_IFRAME_FIELD_MAP: Dict[str, List[tuple]] = {
    "stripe": [
        (r"cardNumber|card-number|card.number", "cardNumber"),
        (r"cardExpiry|card-expiry|card.expiry|expir", "expiryDate"),
        (r"cardCvc|card-cvc|cvc|cvv", "cvv"),
    ],
    "mollie": [
        (r"cardNumber|card.?number|mollie-container--cardNumber", "cardNumber"),
        (r"expiryDate|expiry.?date|mollie-container--expiryDate", "expiryDate"),
        (r"verificationCode|cvv|cvc|mollie-container--verificationCode", "cvv"),
    ],
    "adyen": [
        (r"encryptedCardNumber|card.?number", "cardNumber"),
        (r"encryptedExpiryDate|expiry", "expiryDate"),
        (r"encryptedSecurityCode|cvc|cvv", "cvv"),
    ],
    "braintree": [
        (r"braintree-hosted-field-number|credit-card-number|card.?number", "cardNumber"),
        (r"braintree-hosted-field-expiration|expiration", "expiryDate"),
        (r"braintree-hosted-field-cvv|cvv", "cvv"),
    ],
    "paypal": [
        (r"card.?number|credit-card-number", "cardNumber"),
        (r"expir", "expiryDate"),
        (r"cvv|cvc|security.?code", "cvv"),
    ],
    "payline": [
        (r"card.?number|cardNumber", "cardNumber"),
        (r"expir|expiryDate", "expiryDate"),
        (r"cvv|cvc|cryptogram", "cvv"),
    ],
    "paytr": [
        (r"card.?number|cardNumber", "cardNumber"),
        (r"expir|expiryDate", "expiryDate"),
        (r"cvv|cvc", "cvv"),
    ],
}

# Additional iframe attribute patterns for detecting payment iframes.
# These match on name, id, or data-testid when the src URL is empty or generic.
PAYMENT_IFRAME_ATTR_PATTERNS: Dict[str, List[str]] = {
    "stripe": [
        r"__privateStripeFrame", r"__stripe_card_", r"stripe.?element",
    ],
    "mollie": [
        r"mollie-container--cardNumber", r"mollie-container--expiryDate",
        r"mollie-container--verificationCode", r"mollie.*card",
    ],
    "adyen": [
        r"adyen-checkout-encryptedCardNumber", r"adyen-checkout-encryptedExpiryDate",
        r"adyen-checkout-encryptedSecurityCode",
    ],
    "braintree": [
        r"braintree-hosted-field-number", r"braintree-hosted-field-expiration",
        r"braintree-hosted-field-cvv",
    ],
}

# Confirmation page patterns
CONFIRMATION_URL_PATTERNS = [
    r"/thank.?you", r"/confirmation", r"/success",
    r"/order.?received", r"/order.?complete", r"/merci",
    r"/commande.?valid[ée]e", r"/bestellung.?best[aä]tigt",
    r"/checkout/complete", r"/commande.?confirm[ée]e",
]

CONFIRMATION_TEXT_PATTERNS = [
    r"thank\s*you", r"merci", r"order\s*confirmed",
    r"commande\s*valid[ée]e", r"commande\s*confirm[ée]e",
    r"order\s*number", r"your\s*order",
    r"votre\s*commande", r"num[ée]ro\s*de\s*commande",
    r"confirmation\s*email", r"bestellung\s*best[aä]tigt",
    r"pedido\s*confirmado",
]

CONFIRMATION_SELECTORS = [
    "[class*='confirmation']",
    "[class*='thank-you']",
    "[class*='thankyou']",
    "[class*='success']",
    "[class*='order-complete']",
    "[class*='order-confirmation']",
    "[id*='confirmation']",
    "[id*='thank-you']",
    "[id*='order-confirmation']",
    "[class*='checkout-success']",
    "[class*='order-success']",
]
