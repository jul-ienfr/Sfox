# -*- coding: utf-8 -*-
"""
Card Clustering - Regroupement de cartes similaires
"""

import hashlib
import time
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import numpy as np

# Essayer d'importer sklearn
try:
    from sklearn.cluster import KMeans, DBSCAN
    from sklearn.preprocessing import StandardScaler
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False


@dataclass
class CardCluster:
    """Représente un cluster de cartes"""
    cluster_id: int
    name: str
    description: str
    size: int
    centroid: Dict[str, float]
    avg_success_rate: float
    card_ids: List[str]


@dataclass
class Card:
    """Représente une carte pour le clustering"""
    card_id: str
    bin_number: str
    network: str
    card_type: str
    level: str
    country: str
    success_rate: float
    total_transactions: int
    features: Dict[str, float]


class SimpleKMeans:
    """
    Implémentation simple de K-Means sans sklearn.
    """
    
    def __init__(self, n_clusters: int = 5, max_iter: int = 100):
        self.n_clusters = n_clusters
        self.max_iter = max_iter
        self.centroids: Optional[np.ndarray] = None
        self.labels_: Optional[np.ndarray] = None
    
    def fit(self, X: np.ndarray) -> 'SimpleKMeans':
        """Entraîne le modèle."""
        n_samples, n_features = X.shape
        
        # Initialisation aléatoire des centroïdes
        indices = np.random.choice(n_samples, self.n_clusters, replace=False)
        self.centroids = X[indices].copy()
        
        for _ in range(self.max_iter):
            # Assigner les points aux clusters
            distances = self._compute_distances(X)
            new_labels = np.argmin(distances, axis=1)
            
            # Vérifier la convergence
            if self.labels_ is not None and np.array_equal(new_labels, self.labels_):
                break
            
            self.labels_ = new_labels
            
            # Mettre à jour les centroïdes
            for k in range(self.n_clusters):
                mask = self.labels_ == k
                if np.any(mask):
                    self.centroids[k] = X[mask].mean(axis=0)
        
        return self
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Prédit les clusters pour de nouvelles données."""
        if self.centroids is None:
            raise ValueError("Le modèle n'est pas entraîné")
        
        distances = self._compute_distances(X)
        return np.argmin(distances, axis=1)
    
    def fit_predict(self, X: np.ndarray) -> np.ndarray:
        """Entraîne et prédit."""
        self.fit(X)
        return self.labels_
    
    def _compute_distances(self, X: np.ndarray) -> np.ndarray:
        """Calcule les distances aux centroïdes."""
        n_samples = X.shape[0]
        distances = np.zeros((n_samples, self.n_clusters))
        
        for k in range(self.n_clusters):
            diff = X - self.centroids[k]
            distances[:, k] = np.sqrt(np.sum(diff ** 2, axis=1))
        
        return distances


class CardClusterer:
    """
    Clustering de cartes pour identifier des groupes similaires.
    """
    
    def __init__(self, n_clusters: int = 5):
        self.n_clusters = n_clusters
        self.clusters: Dict[int, CardCluster] = {}
        self.card_to_cluster: Dict[str, int] = {}
        self.model = None
        self.scaler = None
        self.feature_names: List[str] = []
        self._last_clustered = 0
    
    def cluster_cards(
        self,
        cards: List[Dict[str, Any]],
        method: str = "auto"
    ) -> List[CardCluster]:
        """
        Groupe les cartes en clusters.
        
        Args:
            cards: Liste de cartes avec leurs features
            method: Méthode de clustering ('kmeans', 'dbscan', 'auto')
            
        Returns:
            Liste de CardCluster
        """
        if len(cards) < self.n_clusters:
            # Pas assez de cartes, chaque carte est son propre cluster
            return self._one_card_per_cluster(cards)
        
        # Extraire les features
        X, card_ids = self._extract_features(cards)
        
        if X.shape[0] == 0:
            return []
        
        # Normaliser
        if SKLEARN_AVAILABLE:
            self.scaler = StandardScaler()
            X_scaled = self.scaler.fit_transform(X)
        else:
            # Normalisation simple
            self.scaler = None
            X_mean = np.mean(X, axis=0)
            X_std = np.std(X, axis=0) + 1e-8
            X_scaled = (X - X_mean) / X_std
        
        # Sélectionner la méthode
        if method == "auto":
            method = "kmeans"
        
        # Clustering
        if method == "kmeans":
            labels = self._kmeans_cluster(X_scaled)
        elif method == "dbscan" and SKLEARN_AVAILABLE:
            labels = self._dbscan_cluster(X_scaled)
        else:
            labels = self._kmeans_cluster(X_scaled)
        
        # Créer les clusters
        self.clusters = self._build_clusters(cards, card_ids, labels, X)
        
        # Mapper les cartes aux clusters
        for i, card_id in enumerate(card_ids):
            self.card_to_cluster[card_id] = labels[i]
        
        self._last_clustered = time.time()
        
        return list(self.clusters.values())
    
    def _extract_features(
        self,
        cards: List[Dict[str, Any]]
    ) -> Tuple[np.ndarray, List[str]]:
        """Extrait les features des cartes."""
        features_list = []
        card_ids = []
        
        # Déterminer les noms de features
        all_feature_names = set()
        for card in cards:
            if 'features' in card:
                all_feature_names.update(card['features'].keys())
        
        # Features par défaut si pas de features explicites
        if not all_feature_names:
            all_feature_names = {
                'network_visa', 'network_mastercard', 'network_amex',
                'card_type', 'level', 'success_rate', 'total_transactions'
            }
        
        self.feature_names = sorted(all_feature_names)
        
        for card in cards:
            card_id = card.get('card_id') or card.get('bin_number', str(len(card_ids)))
            
            if 'features' in card:
                features = card['features']
            else:
                # Construire les features à partir des données de la carte
                features = self._card_to_features(card)
            
            feature_vector = [
                features.get(name, 0.0)
                for name in self.feature_names
            ]
            
            features_list.append(feature_vector)
            card_ids.append(card_id)
        
        return np.array(features_list), card_ids
    
    def _card_to_features(self, card: Dict[str, Any]) -> Dict[str, float]:
        """Convertit une carte en features."""
        features = {}
        
        # Réseau
        network = card.get('network', '').lower()
        for net in ['visa', 'mastercard', 'amex', 'discover']:
            features[f'network_{net}'] = 1.0 if network == net else 0.0
        
        # Type de carte
        card_type = card.get('card_type', 'credit').lower()
        type_map = {'credit': 1.0, 'debit': 0.5, 'prepaid': 0.0}
        features['card_type'] = type_map.get(card_type, 0.5)
        
        # Niveau
        level = card.get('level', 'standard').lower()
        level_map = {'standard': 0.2, 'gold': 0.4, 'platinum': 0.6, 'infinite': 0.8, 'black': 1.0}
        features['level'] = level_map.get(level, 0.3)
        
        # Métriques
        features['success_rate'] = card.get('success_rate', 0.5)
        features['total_transactions'] = min(card.get('total_transactions', 0) / 100, 1.0)
        
        return features
    
    def _kmeans_cluster(self, X: np.ndarray) -> np.ndarray:
        """Clustering K-Means."""
        n_clusters = min(self.n_clusters, len(X))
        
        if SKLEARN_AVAILABLE:
            model = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        else:
            model = SimpleKMeans(n_clusters=n_clusters)
        
        self.model = model
        return model.fit_predict(X)
    
    def _dbscan_cluster(self, X: np.ndarray) -> np.ndarray:
        """Clustering DBSCAN."""
        model = DBSCAN(eps=0.5, min_samples=2)
        labels = model.fit_predict(X)
        
        # DBSCAN peut retourner -1 pour le bruit
        # Assigner le bruit au cluster le plus proche
        if -1 in labels:
            valid_labels = labels[labels >= 0]
            if len(valid_labels) > 0:
                for i, label in enumerate(labels):
                    if label == -1:
                        labels[i] = 0
        
        self.model = model
        return labels
    
    def _build_clusters(
        self,
        cards: List[Dict[str, Any]],
        card_ids: List[str],
        labels: np.ndarray,
        X: np.ndarray
    ) -> Dict[int, CardCluster]:
        """Construit les objets CardCluster."""
        clusters = {}
        
        unique_labels = np.unique(labels)
        
        for cluster_id in unique_labels:
            mask = labels == cluster_id
            cluster_indices = np.where(mask)[0]
            cluster_cards = [cards[i] for i in cluster_indices]
            cluster_card_ids = [card_ids[i] for i in cluster_indices]
            
            # Calculer le centroïde
            centroid_vector = X[mask].mean(axis=0)
            centroid = {
                name: float(centroid_vector[i])
                for i, name in enumerate(self.feature_names)
            }
            
            # Calculer le taux de succès moyen
            success_rates = [
                c.get('success_rate', 0.5)
                for c in cluster_cards
            ]
            avg_success = sum(success_rates) / len(success_rates) if success_rates else 0.5
            
            # Générer le nom et la description
            name, description = self._describe_cluster(cluster_cards, centroid)
            
            clusters[int(cluster_id)] = CardCluster(
                cluster_id=int(cluster_id),
                name=name,
                description=description,
                size=len(cluster_cards),
                centroid=centroid,
                avg_success_rate=avg_success,
                card_ids=cluster_card_ids
            )
        
        return clusters
    
    def _describe_cluster(
        self,
        cards: List[Dict[str, Any]],
        centroid: Dict[str, float]
    ) -> Tuple[str, str]:
        """Génère un nom et une description pour le cluster."""
        # Trouver le réseau dominant
        networks = {}
        for card in cards:
            net = card.get('network', 'unknown')
            networks[net] = networks.get(net, 0) + 1
        
        dominant_network = max(networks.keys(), key=lambda k: networks[k]) if networks else "Mixed"
        
        # Trouver le type dominant
        types = {}
        for card in cards:
            t = card.get('card_type', 'unknown')
            types[t] = types.get(t, 0) + 1
        
        dominant_type = max(types.keys(), key=lambda k: types[k]) if types else "Mixed"
        
        # Évaluer le niveau de performance
        avg_success = sum(c.get('success_rate', 0.5) for c in cards) / len(cards) if cards else 0.5
        
        if avg_success >= 0.7:
            performance = "Haute Performance"
        elif avg_success >= 0.4:
            performance = "Performance Moyenne"
        else:
            performance = "Faible Performance"
        
        name = f"{dominant_network.capitalize()} {dominant_type.capitalize()}"
        description = f"{performance} - {len(cards)} cartes - Taux moyen: {avg_success*100:.1f}%"
        
        return name, description
    
    def _one_card_per_cluster(self, cards: List[Dict[str, Any]]) -> List[CardCluster]:
        """Crée un cluster par carte quand il y a peu de cartes."""
        clusters = []
        
        for i, card in enumerate(cards):
            card_id = card.get('card_id') or card.get('bin_number', str(i))
            
            clusters.append(CardCluster(
                cluster_id=i,
                name=f"Carte {card_id[:8]}",
                description=f"Cluster individuel",
                size=1,
                centroid=self._card_to_features(card),
                avg_success_rate=card.get('success_rate', 0.5),
                card_ids=[card_id]
            ))
            
            self.card_to_cluster[card_id] = i
        
        return clusters
    
    def get_cluster(self, card: Dict[str, Any]) -> Optional[CardCluster]:
        """
        Trouve le cluster d'une carte.
        
        Args:
            card: Carte à classifier
            
        Returns:
            CardCluster ou None
        """
        card_id = card.get('card_id') or card.get('bin_number', '')
        
        # Vérifier si déjà clusterisé
        if card_id in self.card_to_cluster:
            cluster_id = self.card_to_cluster[card_id]
            return self.clusters.get(cluster_id)
        
        # Sinon, prédire le cluster
        if self.model is None:
            return None
        
        # Extraire les features
        if 'features' in card:
            features = card['features']
        else:
            features = self._card_to_features(card)
        
        feature_vector = np.array([
            features.get(name, 0.0)
            for name in self.feature_names
        ]).reshape(1, -1)
        
        # Normaliser si nécessaire
        if self.scaler is not None:
            feature_vector = self.scaler.transform(feature_vector)
        
        # Prédire
        if hasattr(self.model, 'predict'):
            cluster_id = int(self.model.predict(feature_vector)[0])
        else:
            # Fallback: trouver le centroïde le plus proche
            cluster_id = self._find_nearest_cluster(feature_vector[0])
        
        # Ajouter au mapping
        self.card_to_cluster[card_id] = cluster_id
        
        return self.clusters.get(cluster_id)
    
    def _find_nearest_cluster(self, feature_vector: np.ndarray) -> int:
        """Trouve le cluster le plus proche."""
        min_distance = float('inf')
        nearest_cluster = 0
        
        for cluster_id, cluster in self.clusters.items():
            centroid_vector = np.array([
                cluster.centroid.get(name, 0.0)
                for name in self.feature_names
            ])
            
            distance = np.sqrt(np.sum((feature_vector - centroid_vector) ** 2))
            
            if distance < min_distance:
                min_distance = distance
                nearest_cluster = cluster_id
        
        return nearest_cluster
    
    def get_similar_cards(
        self,
        card: Dict[str, Any],
        limit: int = 10
    ) -> List[str]:
        """
        Trouve les cartes similaires.
        
        Args:
            card: Carte de référence
            limit: Nombre max de résultats
            
        Returns:
            Liste de card_ids
        """
        cluster = self.get_cluster(card)
        
        if cluster is None:
            return []
        
        card_id = card.get('card_id') or card.get('bin_number', '')
        
        # Retourner les autres cartes du cluster
        similar = [
            cid for cid in cluster.card_ids
            if cid != card_id
        ]
        
        return similar[:limit]
    
    def get_cluster_stats(self) -> Dict[str, Any]:
        """Retourne les statistiques des clusters."""
        if not self.clusters:
            return {
                'total_clusters': 0,
                'total_cards': 0,
                'last_clustered': None
            }
        
        return {
            'total_clusters': len(self.clusters),
            'total_cards': sum(c.size for c in self.clusters.values()),
            'cluster_sizes': {
                c.cluster_id: c.size
                for c in self.clusters.values()
            },
            'avg_success_rates': {
                c.cluster_id: c.avg_success_rate
                for c in self.clusters.values()
            },
            'last_clustered': self._last_clustered,
            'sklearn_available': SKLEARN_AVAILABLE
        }
