"""
Video Recording Module - Capture et analyse des sessions de vérification de cartes.

Ce module fournit des outils pour :
- Enregistrement vidéo des sessions browser
- Gestion avancée des screenshots
- Construction de timelines d'événements
- Snapshots DOM avec comparaison
- OCR sur les captures d'écran
"""

from .video_recorder import VideoRecorder
from .screenshot_manager import ScreenshotManager
from .timeline_builder import TimelineBuilder
from .dom_snapshot import DOMSnapshotter
from .ocr_engine import OCREngine

__all__ = [
    "VideoRecorder",
    "ScreenshotManager",
    "TimelineBuilder",
    "DOMSnapshotter",
    "OCREngine",
]

__version__ = "1.0.0"
