
logger = logging.getLogger("addon-card-checker.ml_predictor")
# -*- coding: utf-8 -*-
"""
ML Predictor - Prédicteur principal basé sur ML
"""

import time
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from .feature_extractor import FeatureExtractor
from .model_manager import ModelManager
import logging

@dataclass
class Prediction:
    """Résultat d'une prédiction"""
    score: float  # 0-100
    confidence: float  # 0-1
    recommendation: str
    factors: Dict[str, float]
    timestamp: float

@dataclass
class SiteRecommendation:
    """Recommandation de site"""
    site: str
    score: float
    confidence: float
    success_rate: float
    sample_size: int

class MLPredictor:
    """
    Prédicteur ML pour estimer le succès des transactions.
    Utilise un modèle entraîné ou des heuristiques si pas de modèle.
    """
    
    def __init__(self, data_dir: str = "data/ml"):
        self.data_dir = data_dir
        self.feature_extractor = FeatureExtractor()
        self.model_manager = ModelManager(data_dir)
        
        # Cache des prédictions récentes
        self._prediction_cache: Dict[str, Prediction] = {}
        self._cache_ttl = 300  # 5 minutes
        
        # Historique pour calculs
        self._history: Dict[str, List[Dict]] = {
            'bins': {},
            'sites': {},
            'bin_site_pairs': {}
        }
        
        # Poids des facteurs pour scoring heuristique
        self._factor_weights = {
            'historical_success': 0.35,
            'bin_reputation': 0.20,
            'site_reliability': 0.20,
            'psp_compatibility': 0.15,
            'recency_bonus': 0.10
        }
    
    def predict_success(
        self,
        bin_number: str,
        site: str,
        psp: Optional[str] = None,
        use_cache: bool = True
    ) -> Prediction:
        """
        Prédit le taux de succès pour une combinaison BIN/site/PSP.
        
        Args:
            bin_number: Numéro BIN (6-8 premiers chiffres)
            site: Nom/domaine du site
            psp: Payment Service Provider (optionnel)
            use_cache: Utiliser le cache
            
        Returns:
            Prediction avec score 0-100%
        """
        cache_key = f"{bin_number}:{site}:{psp or 'any'}"
        
        # Vérifier le cache
        if use_cache and cache_key in self._prediction_cache:
            cached = self._prediction_cache[cache_key]
            if time.time() - cached.timestamp < self._cache_ttl:
                return cached
        
        # Extraire les features
        features = self._extract_all_features(bin_number, site, psp)
        
        # Essayer le modèle ML d'abord
        if self.model_manager.is_loaded():
            score, factors = self._predict_with_model(features)
        else:
            # Fallback sur heuristiques
            score, factors = self._predict_heuristic(features, bin_number, site, psp)
        
        # Calculer la confiance
        confidence = self._calculate_confidence(bin_number, site)
        
        # Générer la recommandation
        recommendation = self.get_recommendation(score, confidence)
        
        prediction = Prediction(
            score=round(score, 1),
            confidence=round(confidence, 3),
            recommendation=recommendation,
            factors=factors,
            timestamp=time.time()
        )
        
        # Mettre en cache
        self._prediction_cache[cache_key] = prediction
        
        return prediction
    
    def _extract_all_features(
        self,
        bin_number: str,
        site: str,
        psp: Optional[str]
    ) -> Dict[str, float]:
        """Extrait toutes les features pour la prédiction."""
        features = {}
        
        # Features du BIN
        bin_features = self.feature_extractor.extract_bin_features(bin_number)
        features.update({f"bin_{k}": v for k, v in bin_features.items()})
        
        # Features du site
        site_features = self.feature_extractor.extract_site_features(site)
        features.update({f"site_{k}": v for k, v in site_features.items()})
        
        # Features historiques
        hist_features = self.feature_extractor.extract_historical_features(bin_number, site)
        features.update({f"hist_{k}": v for k, v in hist_features.items()})
        
        # Features PSP si disponible
        if psp:
            features['psp_known'] = 1.0
            features['psp_hash'] = hash(psp.lower()) % 1000 / 1000
        else:
            features['psp_known'] = 0.0
            features['psp_hash'] = 0.5
        
        return features
    
    def _predict_with_model(
        self,
        features: Dict[str, float]
    ) -> Tuple[float, Dict[str, float]]:
        """Prédiction avec le modèle ML."""
        try:
            # Convertir en vecteur pour le modèle
            feature_vector = self.model_manager.features_to_vector(features)
            
            # Prédiction
            raw_score = self.model_manager.predict(feature_vector)
            
            # Normaliser en 0-100
            score = max(0, min(100, raw_score * 100))
            
            # Extraire l'importance des facteurs
            factors = self.model_manager.get_feature_importance()
            
            return score, factors
            
        except Exception:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            # Fallback sur heuristiques
            return self._predict_heuristic(features, "", "", None)
    
    def _predict_heuristic(
        self,
        features: Dict[str, float],
        bin_number: str,
        site: str,
        psp: Optional[str]
    ) -> Tuple[float, Dict[str, float]]:
        """Prédiction basée sur des heuristiques."""
        factors = {}
        
        # 1. Score historique (si données disponibles)
        hist_success = features.get('hist_success_rate', 0.5)
        hist_samples = features.get('hist_sample_count', 0)
        
        if hist_samples > 0:
            # Plus de samples = plus de poids
            sample_weight = min(1.0, hist_samples / 100)
            factors['historical_success'] = hist_success * sample_weight
        else:
            factors['historical_success'] = 0.5  # Neutre si pas de données
        
        # 2. Réputation du BIN
        bin_type = features.get('bin_card_type', 0.5)
        bin_level = features.get('bin_level', 0.5)
        factors['bin_reputation'] = (bin_type * 0.6 + bin_level * 0.4)
        
        # 3. Fiabilité du site
        site_trust = features.get('site_trust_score', 0.5)
        site_security = features.get('site_security', 0.5)
        factors['site_reliability'] = (site_trust * 0.7 + site_security * 0.3)
        
        # 4. Compatibilité PSP
        if psp:
            # Score basé sur la compatibilité connue
            psp_compat = self._get_psp_compatibility(bin_number, psp)
            factors['psp_compatibility'] = psp_compat
        else:
            factors['psp_compatibility'] = 0.5
        
        # 5. Bonus récence
        last_success = features.get('hist_last_success_hours', float('inf'))
        if last_success < 24:
            factors['recency_bonus'] = 0.9
        elif last_success < 72:
            factors['recency_bonus'] = 0.7
        elif last_success < 168:  # 1 semaine
            factors['recency_bonus'] = 0.5
        else:
            factors['recency_bonus'] = 0.3
        
        # Calculer le score pondéré
        total_score = sum(
            factors[k] * self._factor_weights[k]
            for k in self._factor_weights
            if k in factors
        )
        
        # Normaliser en 0-100
        score = total_score * 100
        
        return score, factors
    
    def _get_psp_compatibility(self, bin_number: str, psp: str) -> float:
        """Calcule la compatibilité BIN/PSP."""
        # Heuristiques basiques
        psp_lower = psp.lower()
        
        # PSPs connus pour être stricts
        strict_psps = ['stripe', 'adyen', 'checkout.com']
        lenient_psps = ['paypal', 'braintree', 'worldpay']
        
        base_score = 0.5
        
        if any(s in psp_lower for s in strict_psps):
            base_score = 0.35
        elif any(s in psp_lower for s in lenient_psps):
            base_score = 0.65
        
        return base_score
    
    def _calculate_confidence(self, bin_number: str, site: str) -> float:
        """Calcule le niveau de confiance basé sur les données disponibles."""
        pair_key = f"{bin_number}:{site}"
        
        # Données disponibles
        bin_samples = len(self._history.get('bins', {}).get(bin_number, []))
        site_samples = len(self._history.get('sites', {}).get(site, []))
        pair_samples = len(self._history.get('bin_site_pairs', {}).get(pair_key, []))
        
        # Plus de données = plus de confiance
        data_points = bin_samples + site_samples + pair_samples * 2
        
        # Récence des données
        recency = self._get_data_recency(bin_number, site)
        
        return self.get_confidence(data_points, recency)
    
    def _get_data_recency(self, bin_number: str, site: str) -> float:
        """Calcule la récence des données (0-1, 1 = très récent)."""
        pair_key = f"{bin_number}:{site}"
        
        latest_timestamp = 0
        
        # Chercher la donnée la plus récente
        for source in [
            self._history.get('bins', {}).get(bin_number, []),
            self._history.get('sites', {}).get(site, []),
            self._history.get('bin_site_pairs', {}).get(pair_key, [])
        ]:
            for entry in source:
                if isinstance(entry, dict) and 'timestamp' in entry:
                    latest_timestamp = max(latest_timestamp, entry['timestamp'])
        
        if latest_timestamp == 0:
            return 0.0
        
        # Calculer l'âge en heures
        age_hours = (time.time() - latest_timestamp) / 3600
        
        # Décroissance exponentielle
        if age_hours < 1:
            return 1.0
        elif age_hours < 24:
            return 0.9
        elif age_hours < 168:  # 1 semaine
            return 0.7
        elif age_hours < 720:  # 1 mois
            return 0.4
        else:
            return 0.2
    
    def get_confidence(self, data_points: int, recency: float) -> float:
        """
        Calcule le score de confiance.
        
        Args:
            data_points: Nombre de points de données
            recency: Score de récence (0-1)
            
        Returns:
            Confiance entre 0 et 1
        """
        # Confiance basée sur le volume de données
        if data_points == 0:
            data_confidence = 0.1
        elif data_points < 5:
            data_confidence = 0.3
        elif data_points < 20:
            data_confidence = 0.5
        elif data_points < 50:
            data_confidence = 0.7
        elif data_points < 100:
            data_confidence = 0.85
        else:
            data_confidence = 0.95
        
        # Combiner avec la récence
        confidence = data_confidence * 0.6 + recency * 0.4
        
        return min(1.0, max(0.0, confidence))
    
    def get_recommendation(self, score: float, confidence: float) -> str:
        """
        Génère une recommandation textuelle.
        
        Args:
            score: Score de prédiction (0-100)
            confidence: Niveau de confiance (0-1)
            
        Returns:
            Texte de recommandation
        """
        # Qualifier la confiance
        if confidence < 0.3:
            conf_text = "⚠️ Données limitées"
        elif confidence < 0.6:
            conf_text = "📊 Confiance moyenne"
        else:
            conf_text = "✅ Haute confiance"
        
        # Recommandation basée sur le score
        if score >= 80:
            if confidence >= 0.6:
                return f"🟢 EXCELLENT - Très haute probabilité de succès. {conf_text}"
            else:
                return f"🟢 PROMETTEUR - Bons indicateurs mais {conf_text.lower()}"
        
        elif score >= 60:
            if confidence >= 0.6:
                return f"🟡 BON - Chances raisonnables de succès. {conf_text}"
            else:
                return f"🟡 POSSIBLE - Résultats mitigés. {conf_text}"
        
        elif score >= 40:
            return f"🟠 RISQUÉ - Taux de succès modéré attendu. {conf_text}"
        
        elif score >= 20:
            return f"🔴 DÉCONSEILLÉ - Faible probabilité de succès. {conf_text}"
        
        else:
            return f"⛔ À ÉVITER - Très haute probabilité d'échec. {conf_text}"
    
    def get_best_sites(
        self,
        bin_number: str,
        limit: int = 10
    ) -> List[SiteRecommendation]:
        """
        Trouve les meilleurs sites pour un BIN donné.
        
        Args:
            bin_number: Numéro BIN
            limit: Nombre max de résultats
            
        Returns:
            Liste de recommandations de sites
        """
        recommendations = []
        
        # Récupérer tous les sites avec historique pour ce BIN
        bin_history = self._history.get('bins', {}).get(bin_number, [])
        
        # Agréger par site
        site_stats: Dict[str, Dict] = {}
        
        for entry in bin_history:
            if not isinstance(entry, dict):
                continue
            
            site = entry.get('site', '')
            if not site:
                continue
            
            if site not in site_stats:
                site_stats[site] = {
                    'successes': 0,
                    'total': 0,
                    'timestamps': []
                }
            
            site_stats[site]['total'] += 1
            if entry.get('success', False):
                site_stats[site]['successes'] += 1
            if 'timestamp' in entry:
                site_stats[site]['timestamps'].append(entry['timestamp'])
        
        # Calculer les scores pour chaque site
        for site, stats in site_stats.items():
            if stats['total'] == 0:
                continue
            
            success_rate = stats['successes'] / stats['total']
            
            # Prédiction complète
            prediction = self.predict_success(bin_number, site, use_cache=True)
            
            recommendations.append(SiteRecommendation(
                site=site,
                score=prediction.score,
                confidence=prediction.confidence,
                success_rate=round(success_rate * 100, 1),
                sample_size=stats['total']
            ))
        
        # Si pas assez de données historiques, ajouter des sites connus
        if len(recommendations) < limit:
            known_sites = self._get_known_good_sites()
            for site in known_sites:
                if not any(r.site == site for r in recommendations):
                    prediction = self.predict_success(bin_number, site, use_cache=True)
                    recommendations.append(SiteRecommendation(
                        site=site,
                        score=prediction.score,
                        confidence=prediction.confidence,
                        success_rate=0.0,
                        sample_size=0
                    ))
                    
                    if len(recommendations) >= limit * 2:
                        break
        
        # Trier par score décroissant
        recommendations.sort(key=lambda x: (x.score, x.confidence), reverse=True)
        
        return recommendations[:limit]
    
    def get_sites_to_avoid(
        self,
        bin_number: str,
        limit: int = 5
    ) -> List[SiteRecommendation]:
        """
        Trouve les sites à éviter pour un BIN donné.
        
        Args:
            bin_number: Numéro BIN
            limit: Nombre max de résultats
            
        Returns:
            Liste de sites à éviter
        """
        recommendations = []
        
        # Récupérer l'historique
        bin_history = self._history.get('bins', {}).get(bin_number, [])
        
        # Agréger par site
        site_stats: Dict[str, Dict] = {}
        
        for entry in bin_history:
            if not isinstance(entry, dict):
                continue
            
            site = entry.get('site', '')
            if not site:
                continue
            
            if site not in site_stats:
                site_stats[site] = {'successes': 0, 'total': 0}
            
            site_stats[site]['total'] += 1
            if entry.get('success', False):
                site_stats[site]['successes'] += 1
        
        # Trouver les sites avec mauvais taux de succès
        for site, stats in site_stats.items():
            if stats['total'] < 2:  # Besoin d'au moins 2 essais
                continue
            
            success_rate = stats['successes'] / stats['total']
            
            if success_rate < 0.3:  # Moins de 30% de succès
                prediction = self.predict_success(bin_number, site, use_cache=True)
                
                recommendations.append(SiteRecommendation(
                    site=site,
                    score=prediction.score,
                    confidence=prediction.confidence,
                    success_rate=round(success_rate * 100, 1),
                    sample_size=stats['total']
                ))
        
        # Trier par score croissant (pires en premier)
        recommendations.sort(key=lambda x: x.score)
        
        return recommendations[:limit]
    
    def _get_known_good_sites(self) -> List[str]:
        """Retourne une liste de sites connus pour être fiables."""
        return [
            'amazon.com',
            'ebay.com',
            'walmart.com',
            'target.com',
            'bestbuy.com',
            'newegg.com',
            'homedepot.com',
            'lowes.com',
            'costco.com',
            'macys.com'
        ]
    
    def add_result(
        self,
        bin_number: str,
        site: str,
        success: bool,
        psp: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> None:
        """
        Ajoute un résultat pour améliorer les prédictions.
        
        Args:
            bin_number: Numéro BIN
            site: Site testé
            success: Si la transaction a réussi
            psp: PSP utilisé
            metadata: Données additionnelles
        """
        entry = {
            'bin': bin_number,
            'site': site,
            'success': success,
            'psp': psp,
            'timestamp': time.time(),
            'metadata': metadata or {}
        }
        
        # Ajouter à l'historique des BINs
        if bin_number not in self._history['bins']:
            self._history['bins'][bin_number] = []
        self._history['bins'][bin_number].append(entry)
        
        # Ajouter à l'historique des sites
        if site not in self._history['sites']:
            self._history['sites'][site] = []
        self._history['sites'][site].append(entry)
        
        # Ajouter à l'historique des paires
        pair_key = f"{bin_number}:{site}"
        if pair_key not in self._history['bin_site_pairs']:
            self._history['bin_site_pairs'][pair_key] = []
        self._history['bin_site_pairs'][pair_key].append(entry)
        
        # Invalider le cache pour cette combinaison
        cache_keys_to_remove = [
            k for k in self._prediction_cache
            if k.startswith(f"{bin_number}:{site}")
        ]
        for key in cache_keys_to_remove:
            del self._prediction_cache[key]
    
    def get_stats(self) -> Dict[str, Any]:
        """Retourne les statistiques du prédicteur."""
        return {
            'bins_tracked': len(self._history.get('bins', {})),
            'sites_tracked': len(self._history.get('sites', {})),
            'pairs_tracked': len(self._history.get('bin_site_pairs', {})),
            'cache_size': len(self._prediction_cache),
            'model_loaded': self.model_manager.is_loaded(),
            'model_stats': self.model_manager.get_model_stats()
        }
