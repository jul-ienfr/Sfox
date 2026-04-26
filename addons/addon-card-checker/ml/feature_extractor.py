# -*- coding: utf-8 -*-
"""
Feature Extractor - Extraction de caractéristiques pour le ML
"""

import re
import hashlib
import time
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

# BIN ranges connus pour différents types de cartes
BIN_PATTERNS = {
    'visa': [r'^4'],
    'mastercard': [r'^5[1-5]', r'^2[2-7]'],
    'amex': [r'^3[47]'],
    'discover': [r'^6(?:011|5)'],
    'diners': [r'^3(?:0[0-5]|[68])'],
    'jcb': [r'^(?:2131|1800|35)'],
    'unionpay': [r'^62'],
    'maestro': [r'^(?:50|5[6-9]|6)']
}

# Niveaux de carte connus
CARD_LEVELS = {
    'standard': 1.0,
    'classic': 1.0,
    'gold': 1.5,
    'platinum': 2.0,
    'signature': 2.5,
    'infinite': 3.0,
    'world': 2.5,
    'world elite': 3.0,
    'black': 3.0,
    'centurion': 3.5
}

# Catégories de sites
SITE_CATEGORIES = {
    'ecommerce': ['amazon', 'ebay', 'walmart', 'target', 'aliexpress', 'wish'],
    'tech': ['newegg', 'bestbuy', 'apple', 'microsoft', 'dell', 'hp'],
    'fashion': ['nike', 'adidas', 'zara', 'hm', 'asos', 'nordstrom'],
    'travel': ['booking', 'expedia', 'airbnb', 'hotels', 'kayak'],
    'food': ['ubereats', 'doordash', 'grubhub', 'instacart'],
    'streaming': ['netflix', 'spotify', 'hulu', 'disney', 'hbo'],
    'gaming': ['steam', 'playstation', 'xbox', 'epicgames', 'nintendo']
}


@dataclass
class BINInfo:
    """Informations sur un BIN"""
    bin_number: str
    card_network: str
    card_type: str  # credit, debit, prepaid
    card_level: str
    issuer: str
    country: str
    is_commercial: bool


class FeatureExtractor:
    """
    Extracteur de features pour les prédictions ML.
    Transforme les données brutes en vecteurs numériques.
    """
    
    def __init__(self):
        self._bin_cache: Dict[str, Dict] = {}
        self._site_cache: Dict[str, Dict] = {}
        self._history_store: Dict[str, List[Dict]] = {}
    
    def extract_bin_features(self, bin_number: str) -> Dict[str, float]:
        """
        Extrait les features d'un numéro BIN.
        
        Args:
            bin_number: Numéro BIN (6-8 chiffres)
            
        Returns:
            Dictionnaire de features numériques
        """
        # Normaliser le BIN
        bin_clean = re.sub(r'\D', '', str(bin_number))[:8]
        
        if len(bin_clean) < 6:
            return self._empty_bin_features()
        
        # Vérifier le cache
        if bin_clean in self._bin_cache:
            return self._bin_cache[bin_clean]
        
        features = {}
        
        # 1. Réseau de carte (one-hot encoding simplifié)
        network = self._detect_card_network(bin_clean)
        networks = ['visa', 'mastercard', 'amex', 'discover', 'other']
        for net in networks:
            features[f'network_{net}'] = 1.0 if network == net else 0.0
        
        # 2. Type de carte estimé
        features['card_type'] = self._estimate_card_type(bin_clean)
        
        # 3. Niveau de carte estimé
        features['level'] = self._estimate_card_level(bin_clean)
        
        # 4. Pays d'émission (heuristique)
        features['country_code'] = self._estimate_country(bin_clean)
        
        # 5. BIN numérique normalisé (pour patterns)
        features['bin_normalized'] = int(bin_clean[:6]) / 999999
        
        # 6. Préfixe du BIN (catégorisation)
        features['prefix_1'] = int(bin_clean[0]) / 9
        features['prefix_2'] = int(bin_clean[:2]) / 99
        features['prefix_3'] = int(bin_clean[:3]) / 999
        
        # 7. Score de réputation estimé
        features['reputation_score'] = self._estimate_bin_reputation(bin_clean, network)
        
        # 8. Indicateur de carte commerciale
        features['is_commercial'] = self._is_commercial_bin(bin_clean)
        
        # 9. Indicateur de carte prépayée
        features['is_prepaid'] = self._is_prepaid_bin(bin_clean)
        
        # Cache
        self._bin_cache[bin_clean] = features
        
        return features
    
    def _detect_card_network(self, bin_number: str) -> str:
        """Détecte le réseau de la carte."""
        for network, patterns in BIN_PATTERNS.items():
            for pattern in patterns:
                if re.match(pattern, bin_number):
                    return network
        return 'other'
    
    def _estimate_card_type(self, bin_number: str) -> float:
        """
        Estime le type de carte.
        0.0 = prepaid, 0.5 = debit, 1.0 = credit
        """
        # Heuristiques basées sur les préfixes connus
        prefix = bin_number[:4]
        
        # Cartes prépayées connues
        prepaid_prefixes = ['4000', '4111', '5274', '5200']
        if any(prefix.startswith(p[:len(prefix)]) for p in prepaid_prefixes):
            return 0.0
        
        # Cartes débit communes
        debit_prefixes = ['4026', '4508', '4844', '4913', '4917']
        if any(prefix.startswith(p[:len(prefix)]) for p in debit_prefixes):
            return 0.5
        
        # Par défaut, assumer crédit
        return 1.0
    
    def _estimate_card_level(self, bin_number: str) -> float:
        """
        Estime le niveau de la carte (0-1 normalisé).
        """
        # Sans données BIN détaillées, utiliser des heuristiques
        prefix = int(bin_number[:2])
        
        # AMEX a tendance à être premium
        if bin_number.startswith('37'):
            return 0.8  # Corporate/Premium
        elif bin_number.startswith('34'):
            return 0.6  # Standard AMEX
        
        # Visa Infinite/Signature ranges
        if bin_number.startswith('4'):
            fourth_digit = int(bin_number[3]) if len(bin_number) > 3 else 0
            if fourth_digit >= 7:
                return 0.7
            elif fourth_digit >= 5:
                return 0.5
        
        # Mastercard World Elite ranges
        if bin_number.startswith('5'):
            if bin_number.startswith('55'):
                return 0.7
            elif bin_number.startswith('54'):
                return 0.6
        
        return 0.4  # Standard par défaut
    
    def _estimate_country(self, bin_number: str) -> float:
        """
        Estime le code pays (normalisé 0-1).
        Sans base de données BIN, retourne une valeur neutre.
        """
        # Hash du BIN pour créer une valeur pseudo-aléatoire mais déterministe
        hash_val = int(hashlib.md5(bin_number.encode()).hexdigest()[:8], 16)
        return (hash_val % 1000) / 1000
    
    def _estimate_bin_reputation(self, bin_number: str, network: str) -> float:
        """Estime la réputation du BIN."""
        base_score = 0.5
        
        # Bonus par réseau
        network_scores = {
            'visa': 0.6,
            'mastercard': 0.6,
            'amex': 0.7,
            'discover': 0.5,
            'other': 0.4
        }
        base_score = network_scores.get(network, 0.5)
        
        # Ajustement basé sur le level
        level = self._estimate_card_level(bin_number)
        base_score = base_score * 0.7 + level * 0.3
        
        return base_score
    
    def _is_commercial_bin(self, bin_number: str) -> float:
        """Détecte si c'est une carte commerciale."""
        # Préfixes commerciaux connus
        commercial_prefixes = ['4000', '4500', '5500', '5555']
        if any(bin_number.startswith(p) for p in commercial_prefixes):
            return 1.0
        return 0.0
    
    def _is_prepaid_bin(self, bin_number: str) -> float:
        """Détecte si c'est une carte prépayée."""
        prepaid_prefixes = ['4000', '4111', '5274', '5200', '6011']
        if any(bin_number.startswith(p) for p in prepaid_prefixes):
            return 1.0
        return 0.0
    
    def _empty_bin_features(self) -> Dict[str, float]:
        """Retourne des features vides pour un BIN invalide."""
        return {
            'network_visa': 0.0,
            'network_mastercard': 0.0,
            'network_amex': 0.0,
            'network_discover': 0.0,
            'network_other': 1.0,
            'card_type': 0.5,
            'level': 0.3,
            'country_code': 0.5,
            'bin_normalized': 0.5,
            'prefix_1': 0.0,
            'prefix_2': 0.0,
            'prefix_3': 0.0,
            'reputation_score': 0.3,
            'is_commercial': 0.0,
            'is_prepaid': 0.0
        }
    
    def extract_site_features(self, site: str) -> Dict[str, float]:
        """
        Extrait les features d'un site.
        
        Args:
            site: Nom de domaine ou URL du site
            
        Returns:
            Dictionnaire de features numériques
        """
        # Normaliser le site
        site_clean = self._normalize_site(site)
        
        if not site_clean:
            return self._empty_site_features()
        
        # Vérifier le cache
        if site_clean in self._site_cache:
            return self._site_cache[site_clean]
        
        features = {}
        
        # 1. Catégorie du site
        category = self._detect_site_category(site_clean)
        categories = ['ecommerce', 'tech', 'fashion', 'travel', 'food', 'streaming', 'gaming', 'other']
        for cat in categories:
            features[f'category_{cat}'] = 1.0 if category == cat else 0.0
        
        # 2. Score de confiance estimé
        features['trust_score'] = self._estimate_site_trust(site_clean)
        
        # 3. Indicateurs de sécurité
        features['security'] = self._estimate_site_security(site_clean)
        
        # 4. Taille estimée (0 = petit, 1 = grand)
        features['size'] = self._estimate_site_size(site_clean)
        
        # 5. Complexité du domaine
        features['domain_length'] = min(len(site_clean) / 30, 1.0)
        features['has_subdomain'] = 1.0 if site_clean.count('.') > 1 else 0.0
        
        # 6. TLD
        tld = site_clean.split('.')[-1] if '.' in site_clean else ''
        common_tlds = ['com', 'org', 'net', 'edu', 'gov']
        features['common_tld'] = 1.0 if tld in common_tlds else 0.0
        
        # 7. Hash pour consistance
        features['site_hash'] = int(hashlib.md5(site_clean.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
        
        # Cache
        self._site_cache[site_clean] = features
        
        return features
    
    def _normalize_site(self, site: str) -> str:
        """Normalise un nom de site."""
        site = site.lower().strip()
        
        # Retirer le protocole
        site = re.sub(r'^https?://', '', site)
        
        # Retirer www
        site = re.sub(r'^www\.', '', site)
        
        # Retirer le path
        site = site.split('/')[0]
        
        # Retirer le port
        site = site.split(':')[0]
        
        return site
    
    def _detect_site_category(self, site: str) -> str:
        """Détecte la catégorie du site."""
        for category, keywords in SITE_CATEGORIES.items():
            for keyword in keywords:
                if keyword in site:
                    return category
        return 'other'
    
    def _estimate_site_trust(self, site: str) -> float:
        """Estime le score de confiance d'un site."""
        # Sites très connus
        top_sites = ['amazon', 'ebay', 'walmart', 'apple', 'google', 'microsoft']
        if any(s in site for s in top_sites):
            return 0.9
        
        # Sites connus
        known_sites = ['netflix', 'spotify', 'paypal', 'bestbuy', 'target']
        if any(s in site for s in known_sites):
            return 0.8
        
        # TLD de confiance
        if site.endswith('.gov') or site.endswith('.edu'):
            return 0.85
        
        # TLD standard
        if site.endswith('.com') or site.endswith('.org'):
            return 0.5
        
        # TLD moins courants
        return 0.3
    
    def _estimate_site_security(self, site: str) -> float:
        """Estime le niveau de sécurité d'un site."""
        trust = self._estimate_site_trust(site)
        
        # Indicateurs de sécurité
        security = trust * 0.7
        
        # Grands sites ont généralement plus de sécurité
        if self._estimate_site_size(site) > 0.7:
            security += 0.2
        
        return min(1.0, security)
    
    def _estimate_site_size(self, site: str) -> float:
        """Estime la taille relative d'un site."""
        large_sites = ['amazon', 'ebay', 'walmart', 'apple', 'google', 'facebook', 'microsoft']
        medium_sites = ['netflix', 'spotify', 'uber', 'airbnb', 'booking']
        
        if any(s in site for s in large_sites):
            return 1.0
        elif any(s in site for s in medium_sites):
            return 0.7
        else:
            return 0.3
    
    def _empty_site_features(self) -> Dict[str, float]:
        """Retourne des features vides pour un site invalide."""
        features = {
            'trust_score': 0.3,
            'security': 0.3,
            'size': 0.3,
            'domain_length': 0.5,
            'has_subdomain': 0.0,
            'common_tld': 0.0,
            'site_hash': 0.5
        }
        categories = ['ecommerce', 'tech', 'fashion', 'travel', 'food', 'streaming', 'gaming', 'other']
        for cat in categories:
            features[f'category_{cat}'] = 0.0
        features['category_other'] = 1.0
        return features
    
    def extract_historical_features(
        self,
        bin_number: str,
        site: str
    ) -> Dict[str, float]:
        """
        Extrait les features historiques pour une paire BIN/site.
        
        Args:
            bin_number: Numéro BIN
            site: Site
            
        Returns:
            Features basées sur l'historique
        """
        features = {}
        
        # Clé de la paire
        pair_key = f"{bin_number}:{self._normalize_site(site)}"
        
        # Récupérer l'historique
        history = self._history_store.get(pair_key, [])
        
        if not history:
            return self._empty_historical_features()
        
        # 1. Taux de succès
        successes = sum(1 for h in history if h.get('success', False))
        total = len(history)
        features['success_rate'] = successes / total if total > 0 else 0.5
        
        # 2. Nombre d'échantillons
        features['sample_count'] = min(total / 100, 1.0)  # Normalisé
        
        # 3. Tendance récente (dernières 10 tentatives)
        recent = history[-10:]
        recent_successes = sum(1 for h in recent if h.get('success', False))
        features['recent_success_rate'] = recent_successes / len(recent) if recent else 0.5
        
        # 4. Dernière tentative réussie (en heures)
        last_success_time = None
        for h in reversed(history):
            if h.get('success', False) and 'timestamp' in h:
                last_success_time = h['timestamp']
                break
        
        if last_success_time:
            hours_ago = (time.time() - last_success_time) / 3600
            features['last_success_hours'] = min(hours_ago / 168, 1.0)  # Max 1 semaine
        else:
            features['last_success_hours'] = 1.0  # Jamais réussi
        
        # 5. Variabilité du taux de succès
        if total >= 5:
            # Calculer l'écart-type du taux de succès par fenêtres
            window_size = max(1, total // 5)
            window_rates = []
            for i in range(0, total, window_size):
                window = history[i:i+window_size]
                if window:
                    rate = sum(1 for h in window if h.get('success', False)) / len(window)
                    window_rates.append(rate)
            
            if len(window_rates) > 1:
                mean_rate = sum(window_rates) / len(window_rates)
                variance = sum((r - mean_rate) ** 2 for r in window_rates) / len(window_rates)
                features['rate_stability'] = 1.0 - min(variance ** 0.5, 1.0)
            else:
                features['rate_stability'] = 0.5
        else:
            features['rate_stability'] = 0.5
        
        # 6. Durée de l'historique (en jours)
        if len(history) >= 2:
            first_ts = history[0].get('timestamp', time.time())
            last_ts = history[-1].get('timestamp', time.time())
            duration_days = (last_ts - first_ts) / 86400
            features['history_duration'] = min(duration_days / 30, 1.0)  # Max 30 jours
        else:
            features['history_duration'] = 0.0
        
        return features
    
    def _empty_historical_features(self) -> Dict[str, float]:
        """Retourne des features historiques vides."""
        return {
            'success_rate': 0.5,
            'sample_count': 0.0,
            'recent_success_rate': 0.5,
            'last_success_hours': 1.0,
            'rate_stability': 0.5,
            'history_duration': 0.0
        }
    
    def add_history_entry(
        self,
        bin_number: str,
        site: str,
        success: bool,
        metadata: Optional[Dict] = None
    ) -> None:
        """Ajoute une entrée à l'historique."""
        pair_key = f"{bin_number}:{self._normalize_site(site)}"
        
        if pair_key not in self._history_store:
            self._history_store[pair_key] = []
        
        self._history_store[pair_key].append({
            'success': success,
            'timestamp': time.time(),
            'metadata': metadata or {}
        })
        
        # Limiter la taille de l'historique
        if len(self._history_store[pair_key]) > 1000:
            self._history_store[pair_key] = self._history_store[pair_key][-1000:]


# Fonctions d'accès rapide
_default_extractor = None

def _get_extractor() -> FeatureExtractor:
    """Obtient l'extracteur par défaut."""
    global _default_extractor
    if _default_extractor is None:
        _default_extractor = FeatureExtractor()
    return _default_extractor

def extract_bin_features(bin_number: str) -> Dict[str, float]:
    """Extrait les features d'un BIN."""
    return _get_extractor().extract_bin_features(bin_number)

def extract_site_features(site: str) -> Dict[str, float]:
    """Extrait les features d'un site."""
    return _get_extractor().extract_site_features(site)

def extract_historical_features(bin_number: str, site: str) -> Dict[str, float]:
    """Extrait les features historiques."""
    return _get_extractor().extract_historical_features(bin_number, site)
