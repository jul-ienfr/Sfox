
logger = logging.getLogger("addon-card-checker.model_manager")
# -*- coding: utf-8 -*-
"""
Model Manager - Gestion des modèles ML
"""

import os
import json
import time
import pickle
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict
import numpy as np

# Essayer d'importer sklearn
try:
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score
    SKLEARN_AVAILABLE = True
except ImportError:
    SKLEARN_AVAILABLE = False

import logging


@dataclass
class ModelStats:
    """Statistiques du modèle"""
    model_type: str
    created_at: float
    last_trained: float
    training_samples: int
    accuracy: float
    precision: float
    recall: float
    f1_score: float
    feature_count: int
    feature_names: List[str]


class SimpleModel:
    """
    Modèle simple sans sklearn.
    Utilise une régression logistique basique.
    """
    
    def __init__(self):
        self.weights: Optional[np.ndarray] = None
        self.bias: float = 0.0
        self.feature_names: List[str] = []
        self.mean: Optional[np.ndarray] = None
        self.std: Optional[np.ndarray] = None
    
    def fit(self, X: np.ndarray, y: np.ndarray, learning_rate: float = 0.01, epochs: int = 1000):
        """Entraîne le modèle avec descente de gradient."""
        n_samples, n_features = X.shape
        
        # Normalisation
        self.mean = np.mean(X, axis=0)
        self.std = np.std(X, axis=0) + 1e-8
        X_normalized = (X - self.mean) / self.std
        
        # Initialisation
        self.weights = np.zeros(n_features)
        self.bias = 0.0
        
        # Descente de gradient
        for _ in range(epochs):
            # Forward pass
            linear = np.dot(X_normalized, self.weights) + self.bias
            predictions = self._sigmoid(linear)
            
            # Gradient
            dw = (1 / n_samples) * np.dot(X_normalized.T, (predictions - y))
            db = (1 / n_samples) * np.sum(predictions - y)
            
            # Update
            self.weights -= learning_rate * dw
            self.bias -= learning_rate * db
    
    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Prédit les probabilités."""
        if self.weights is None:
            return np.full(len(X), 0.5)
        
        X_normalized = (X - self.mean) / self.std
        linear = np.dot(X_normalized, self.weights) + self.bias
        return self._sigmoid(linear)
    
    def predict(self, X: np.ndarray) -> np.ndarray:
        """Prédit les classes."""
        return (self.predict_proba(X) >= 0.5).astype(int)
    
    def _sigmoid(self, z: np.ndarray) -> np.ndarray:
        """Fonction sigmoid."""
        return 1 / (1 + np.exp(-np.clip(z, -500, 500)))
    
    def get_feature_importance(self) -> Dict[str, float]:
        """Retourne l'importance des features."""
        if self.weights is None:
            return {}
        
        importance = np.abs(self.weights)
        total = np.sum(importance) + 1e-8
        
        result = {}
        for i, name in enumerate(self.feature_names):
            if i < len(importance):
                result[name] = float(importance[i] / total)
        
        return result


class ModelManager:
    """
    Gestionnaire de modèles ML.
    Gère le chargement, la sauvegarde et l'entraînement des modèles.
    """
    
    def __init__(self, data_dir: str = "data/ml"):
        self.data_dir = data_dir
        self.model = None
        self.scaler = None
        self.feature_names: List[str] = []
        self.stats: Optional[ModelStats] = None
        self._model_path = os.path.join(data_dir, "model.pkl")
        self._stats_path = os.path.join(data_dir, "model_stats.json")
        
        # Créer le répertoire si nécessaire
        os.makedirs(data_dir, exist_ok=True)
        
        # Essayer de charger un modèle existant
        self._try_load()
    
    def _try_load(self):
        """Essaie de charger un modèle existant."""
        try:
            self.load_model()
        except Exception as e:
            logger.error(f"Error: {e}", exc_info=True)
    def is_loaded(self) -> bool:
        """Vérifie si un modèle est chargé."""
        return self.model is not None
    
    def load_model(self) -> bool:
        """
        Charge le modèle depuis le disque.
        
        Returns:
            True si le chargement a réussi
        """
        if not os.path.exists(self._model_path):
            return False
        
        try:
            with open(self._model_path, 'rb') as f:
                data = pickle.load(f)
            
            self.model = data.get('model')
            self.scaler = data.get('scaler')
            self.feature_names = data.get('feature_names', [])
            
            # Charger les stats
            if os.path.exists(self._stats_path):
                with open(self._stats_path, 'r', encoding='utf-8') as f:
                    stats_data = json.load(f)
                self.stats = ModelStats(**stats_data)
            
            return True
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            print(f"Erreur chargement modèle: {e}")
            return False
    
    def save_model(self) -> bool:
        """
        Sauvegarde le modèle sur le disque.
        
        Returns:
            True si la sauvegarde a réussi
        """
        if self.model is None:
            return False
        
        try:
            # Sauvegarder le modèle
            data = {
                'model': self.model,
                'scaler': self.scaler,
                'feature_names': self.feature_names
            }
            
            with open(self._model_path, 'wb') as f:
                pickle.dump(data, f)
            
            # Sauvegarder les stats
            if self.stats:
                with open(self._stats_path, 'w', encoding='utf-8') as f:
                    json.dump(asdict(self.stats), f, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"Error in exception handler: {e}", exc_info=True)
            print(f"Erreur sauvegarde modèle: {e}")
            return False
    
    def train(
        self,
        data: List[Dict[str, Any]],
        model_type: str = "auto"
    ) -> ModelStats:
        """
        Entraîne un nouveau modèle.
        
        Args:
            data: Liste de dictionnaires avec 'features' et 'label'
            model_type: Type de modèle ('auto', 'rf', 'gb', 'lr', 'simple')
            
        Returns:
            Statistiques du modèle entraîné
        """
        if len(data) < 10:
            raise ValueError("Besoin d'au moins 10 échantillons pour l'entraînement")
        
        # Extraire features et labels
        X_list = []
        y_list = []
        
        for entry in data:
            features = entry.get('features', {})
            label = entry.get('label', entry.get('success', 0))
            
            if features:
                X_list.append(features)
                y_list.append(1 if label else 0)
        
        if len(X_list) < 10:
            raise ValueError("Pas assez de données avec features valides")
        
        # Obtenir les noms de features
        self.feature_names = sorted(set().union(*[set(f.keys()) for f in X_list]))
        
        # Convertir en array numpy
        X = np.array([
            [f.get(name, 0.0) for name in self.feature_names]
            for f in X_list
        ])
        y = np.array(y_list)
        
        # Sélectionner le type de modèle
        if model_type == "auto":
            if SKLEARN_AVAILABLE:
                model_type = "rf" if len(data) > 100 else "lr"
            else:
                model_type = "simple"
        
        # Split train/test
        if len(X) > 20:
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42
            ) if SKLEARN_AVAILABLE else self._simple_split(X, y, 0.2)
        else:
            X_train, X_test = X, X
            y_train, y_test = y, y
        
        # Entraîner le modèle
        if SKLEARN_AVAILABLE and model_type != "simple":
            self.stats = self._train_sklearn(X_train, y_train, X_test, y_test, model_type)
        else:
            self.stats = self._train_simple(X_train, y_train, X_test, y_test)
        
        # Sauvegarder
        self.save_model()
        
        return self.stats
    
    def _simple_split(
        self,
        X: np.ndarray,
        y: np.ndarray,
        test_size: float
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Split simple sans sklearn."""
        n = len(X)
        n_test = max(1, int(n * test_size))  # Au moins 1 pour éviter split vide
        n_test = min(n_test, n - 1)  # Garder au moins 1 pour train
        indices = np.random.permutation(n)
        
        test_idx = indices[:n_test]
        train_idx = indices[n_test:]
        
        return X[train_idx], X[test_idx], y[train_idx], y[test_idx]
    
    def _train_sklearn(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_test: np.ndarray,
        y_test: np.ndarray,
        model_type: str
    ) -> ModelStats:
        """Entraîne avec sklearn."""
        # Normalisation
        self.scaler = StandardScaler()
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_test_scaled = self.scaler.transform(X_test)
        
        # Créer le modèle
        if model_type == "rf":
            self.model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                n_jobs=-1
            )
        elif model_type == "gb":
            self.model = GradientBoostingClassifier(
                n_estimators=100,
                max_depth=5,
                random_state=42
            )
        else:  # lr
            self.model = LogisticRegression(
                max_iter=1000,
                random_state=42
            )
        
        # Entraîner
        self.model.fit(X_train_scaled, y_train)
        
        # Évaluer
        y_pred = self.model.predict(X_test_scaled)
        
        return ModelStats(
            model_type=model_type,
            created_at=time.time(),
            last_trained=time.time(),
            training_samples=len(X_train),
            accuracy=accuracy_score(y_test, y_pred),
            precision=precision_score(y_test, y_pred, zero_division=0.0),
            recall=recall_score(y_test, y_pred, zero_division=0.0),
            f1_score=f1_score(y_test, y_pred, zero_division=0.0),
            feature_count=len(self.feature_names),
            feature_names=self.feature_names
        )
    
    def _train_simple(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray,
        X_test: np.ndarray,
        y_test: np.ndarray
    ) -> ModelStats:
        """Entraîne avec le modèle simple."""
        self.model = SimpleModel()
        self.model.feature_names = self.feature_names
        self.model.fit(X_train, y_train)
        
        # Évaluer
        y_pred = self.model.predict(X_test)
        
        # Calculer les métriques manuellement
        accuracy = np.mean(y_pred == y_test)
        
        # Precision
        true_positives = np.sum((y_pred == 1) & (y_test == 1))
        predicted_positives = np.sum(y_pred == 1)
        precision = true_positives / predicted_positives if predicted_positives > 0 else 0.0
        
        # Recall
        actual_positives = np.sum(y_test == 1)
        recall = true_positives / actual_positives if actual_positives > 0 else 0.0
        
        # F1
        f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0
        
        return ModelStats(
            model_type="simple",
            created_at=time.time(),
            last_trained=time.time(),
            training_samples=len(X_train),
            accuracy=accuracy,
            precision=precision,
            recall=recall,
            f1_score=f1,
            feature_count=len(self.feature_names),
            feature_names=self.feature_names
        )
    
    def predict(self, feature_vector: np.ndarray) -> float:
        """
        Prédit le score pour un vecteur de features.
        
        Args:
            feature_vector: Vecteur de features
            
        Returns:
            Score de probabilité (0-1)
        """
        if self.model is None:
            return 0.5
        
        # Reshape si nécessaire
        if len(feature_vector.shape) == 1:
            feature_vector = feature_vector.reshape(1, -1)
        
        # Appliquer le scaler si sklearn
        if self.scaler is not None:
            feature_vector = self.scaler.transform(feature_vector)
        
        # Prédire
        if hasattr(self.model, 'predict_proba'):
            proba = self.model.predict_proba(feature_vector)
            if len(proba.shape) > 1:
                return proba[0, 1]
            return proba[0]
        else:
            return float(self.model.predict(feature_vector)[0])
    
    def features_to_vector(self, features: Dict[str, float]) -> np.ndarray:
        """
        Convertit un dictionnaire de features en vecteur.
        
        Args:
            features: Dictionnaire de features
            
        Returns:
            Vecteur numpy
        """
        if not self.feature_names:
            # Utiliser les clés du dictionnaire
            self.feature_names = sorted(features.keys())
        
        return np.array([
            features.get(name, 0.0)
            for name in self.feature_names
        ])
    
    def get_feature_importance(self) -> Dict[str, float]:
        """
        Retourne l'importance des features.
        
        Returns:
            Dictionnaire feature -> importance
        """
        if self.model is None:
            return {}
        
        if hasattr(self.model, 'feature_importances_'):
            # RandomForest, GradientBoosting
            importances = self.model.feature_importances_
        elif hasattr(self.model, 'coef_'):
            # LogisticRegression
            importances = np.abs(self.model.coef_[0])
        elif isinstance(self.model, SimpleModel):
            return self.model.get_feature_importance()
        else:
            return {}
        
        # Normaliser
        total = np.sum(importances) + 1e-8
        
        return {
            name: float(importances[i] / total)
            for i, name in enumerate(self.feature_names)
            if i < len(importances)
        }
    
    def get_model_stats(self) -> Dict[str, Any]:
        """
        Retourne les statistiques du modèle.
        
        Returns:
            Dictionnaire de statistiques
        """
        if self.stats is None:
            return {
                'loaded': False,
                'sklearn_available': SKLEARN_AVAILABLE
            }
        
        return {
            'loaded': True,
            'sklearn_available': SKLEARN_AVAILABLE,
            **asdict(self.stats)
        }
    
    def delete_model(self) -> bool:
        """Supprime le modèle sauvegardé."""
        try:
            if os.path.exists(self._model_path):
                os.remove(self._model_path)
            if os.path.exists(self._stats_path):
                os.remove(self._stats_path)
            
            self.model = None
            self.scaler = None
            self.stats = None
            
            return True
        except Exception:
            return False
