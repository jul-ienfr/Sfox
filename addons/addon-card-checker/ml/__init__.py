# -*- coding: utf-8 -*-
"""
ML Predictions Module
Prédictions basées sur l'apprentissage automatique pour le card checker.
"""

from .ml_predictor import MLPredictor
from .feature_extractor import (
    extract_bin_features,
    extract_site_features,
    extract_historical_features,
    FeatureExtractor
)
from .model_manager import ModelManager
from .clustering import CardClusterer
from .anomaly_detector import AnomalyDetector

__all__ = [
    'MLPredictor',
    'FeatureExtractor',
    'extract_bin_features',
    'extract_site_features',
    'extract_historical_features',
    'ModelManager',
    'CardClusterer',
    'AnomalyDetector'
]

__version__ = '1.0.0'
