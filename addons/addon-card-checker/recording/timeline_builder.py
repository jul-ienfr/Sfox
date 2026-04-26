"""
Timeline Builder - Construction de timelines d'événements.

Génère des timelines JSON détaillées pour l'analyse des sessions.
"""

import json
import time
from pathlib import Path
from typing import Optional, Dict, Any, List, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum


class EventType(Enum):
    """Types d'événements dans la timeline."""
    NAVIGATION = "navigation"
    CLICK = "click"
    INPUT = "input"
    FORM_SUBMIT = "form_submit"
    NETWORK_REQUEST = "network_request"
    NETWORK_RESPONSE = "network_response"
    SCREENSHOT = "screenshot"
    ERROR = "error"
    WARNING = "warning"
    CONSOLE = "console"
    CARD_CHECK = "card_check"
    RESULT = "result"
    CUSTOM = "custom"


@dataclass
class TimelineEvent:
    """Un événement dans la timeline."""
    type: str
    timestamp: float
    data: Dict[str, Any]
    id: Optional[str] = None
    parent_id: Optional[str] = None
    duration_ms: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def __post_init__(self):
        if self.id is None:
            self.id = f"{self.type}_{int(self.timestamp * 1000)}"


@dataclass
class NetworkRequestEvent:
    """Événement de requête réseau."""
    url: str
    method: str
    status: Optional[int] = None
    request_headers: Dict[str, str] = field(default_factory=dict)
    response_headers: Dict[str, str] = field(default_factory=dict)
    request_body: Optional[str] = None
    response_body: Optional[str] = None
    timing: Dict[str, float] = field(default_factory=dict)
    resource_type: Optional[str] = None
    error: Optional[str] = None


@dataclass
class ScreenshotEvent:
    """Événement de capture d'écran."""
    path: str
    thumbnail_path: Optional[str] = None
    width: int = 0
    height: int = 0
    description: Optional[str] = None


class TimelineBuilder:
    """
    Constructeur de timelines pour l'analyse des sessions.
    
    Permet de construire une timeline détaillée des événements
    pendant une session de vérification de carte.
    """
    
    def __init__(self, session_id: Optional[str] = None):
        """
        Initialise le builder.
        
        Args:
            session_id: Identifiant unique de la session
        """
        self.session_id = session_id or f"session_{int(time.time() * 1000)}"
        self.start_time = time.time()
        self.events: List[TimelineEvent] = []
        self.screenshots: List[ScreenshotEvent] = []
        self.network_requests: List[NetworkRequestEvent] = []
        
        self._event_counter = 0
        self._metadata: Dict[str, Any] = {
            "created_at": datetime.now().isoformat(),
            "session_id": self.session_id,
        }
    
    def _get_relative_timestamp(self, timestamp: Optional[float] = None) -> float:
        """Convertit un timestamp en temps relatif depuis le début."""
        ts = timestamp or time.time()
        return ts - self.start_time
    
    def _generate_event_id(self, event_type: str) -> str:
        """Génère un ID unique pour un événement."""
        self._event_counter += 1
        return f"{event_type}_{self._event_counter}"
    
    def add_event(
        self,
        event_type: Union[str, EventType],
        timestamp: Optional[float] = None,
        data: Optional[Dict[str, Any]] = None,
        parent_id: Optional[str] = None,
        duration_ms: Optional[float] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement générique à la timeline.
        
        Args:
            event_type: Type de l'événement
            timestamp: Timestamp (défaut: maintenant)
            data: Données de l'événement
            parent_id: ID de l'événement parent
            duration_ms: Durée en millisecondes
            
        Returns:
            L'événement créé
        """
        if isinstance(event_type, EventType):
            type_str = event_type.value
        else:
            type_str = event_type
        
        event = TimelineEvent(
            type=type_str,
            timestamp=self._get_relative_timestamp(timestamp),
            data=data or {},
            id=self._generate_event_id(type_str),
            parent_id=parent_id,
            duration_ms=duration_ms,
        )
        
        self.events.append(event)
        return event
    
    def add_navigation(
        self,
        url: str,
        timestamp: Optional[float] = None,
        duration_ms: Optional[float] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement de navigation.
        
        Args:
            url: URL de destination
            timestamp: Timestamp
            duration_ms: Durée du chargement
        """
        return self.add_event(
            EventType.NAVIGATION,
            timestamp=timestamp,
            data={"url": url},
            duration_ms=duration_ms
        )
    
    def add_click(
        self,
        selector: str,
        element_text: Optional[str] = None,
        timestamp: Optional[float] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement de clic.
        
        Args:
            selector: Sélecteur CSS de l'élément cliqué
            element_text: Texte de l'élément
            timestamp: Timestamp
        """
        return self.add_event(
            EventType.CLICK,
            timestamp=timestamp,
            data={
                "selector": selector,
                "text": element_text,
            }
        )
    
    def add_input(
        self,
        selector: str,
        value: str,
        input_type: str = "text",
        timestamp: Optional[float] = None,
        masked: bool = False
    ) -> TimelineEvent:
        """
        Ajoute un événement de saisie.
        
        Args:
            selector: Sélecteur CSS du champ
            value: Valeur saisie (masquée si sensible)
            input_type: Type de champ
            timestamp: Timestamp
            masked: Si True, masque la valeur dans les logs
        """
        display_value = "***" if masked else value
        return self.add_event(
            EventType.INPUT,
            timestamp=timestamp,
            data={
                "selector": selector,
                "value": display_value,
                "input_type": input_type,
                "masked": masked,
            }
        )
    
    def add_screenshot(
        self,
        path: str,
        timestamp: Optional[float] = None,
        thumbnail_path: Optional[str] = None,
        width: int = 0,
        height: int = 0,
        description: Optional[str] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement de capture d'écran.
        
        Args:
            path: Chemin du fichier screenshot
            timestamp: Timestamp
            thumbnail_path: Chemin du thumbnail
            width: Largeur de l'image
            height: Hauteur de l'image
            description: Description optionnelle
            
        Returns:
            L'événement créé
        """
        screenshot = ScreenshotEvent(
            path=path,
            thumbnail_path=thumbnail_path,
            width=width,
            height=height,
            description=description,
        )
        self.screenshots.append(screenshot)
        
        return self.add_event(
            EventType.SCREENSHOT,
            timestamp=timestamp,
            data={
                "path": path,
                "thumbnail": thumbnail_path,
                "dimensions": f"{width}x{height}" if width and height else None,
                "description": description,
            }
        )
    
    def add_network_request(
        self,
        timestamp: Optional[float] = None,
        url: str = "",
        method: str = "GET",
        status: Optional[int] = None,
        request_headers: Optional[Dict[str, str]] = None,
        response_headers: Optional[Dict[str, str]] = None,
        request_body: Optional[str] = None,
        response_body: Optional[str] = None,
        timing: Optional[Dict[str, float]] = None,
        resource_type: Optional[str] = None,
        error: Optional[str] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement de requête réseau.
        
        Args:
            timestamp: Timestamp
            url: URL de la requête
            method: Méthode HTTP
            status: Code de statut de la réponse
            request_headers: En-têtes de la requête
            response_headers: En-têtes de la réponse
            request_body: Corps de la requête
            response_body: Corps de la réponse (tronqué)
            timing: Informations de timing
            resource_type: Type de ressource
            error: Message d'erreur éventuel
            
        Returns:
            L'événement créé
        """
        request = NetworkRequestEvent(
            url=url,
            method=method,
            status=status,
            request_headers=request_headers or {},
            response_headers=response_headers or {},
            request_body=request_body,
            response_body=response_body[:1000] if response_body and len(response_body) > 1000 else response_body,
            timing=timing or {},
            resource_type=resource_type,
            error=error,
        )
        self.network_requests.append(request)
        
        # Calculate duration from timing if available
        duration_ms = None
        if timing and "responseEnd" in timing and "requestStart" in timing:
            duration_ms = timing["responseEnd"] - timing["requestStart"]
        
        event_type = EventType.NETWORK_RESPONSE if status else EventType.NETWORK_REQUEST
        
        return self.add_event(
            event_type,
            timestamp=timestamp,
            data={
                "url": url,
                "method": method,
                "status": status,
                "resource_type": resource_type,
                "error": error,
            },
            duration_ms=duration_ms
        )
    
    def add_error(
        self,
        message: str,
        error_type: str = "error",
        timestamp: Optional[float] = None,
        stack_trace: Optional[str] = None,
        source: Optional[str] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement d'erreur.
        
        Args:
            message: Message d'erreur
            error_type: Type d'erreur
            timestamp: Timestamp
            stack_trace: Stack trace
            source: Source de l'erreur
        """
        return self.add_event(
            EventType.ERROR,
            timestamp=timestamp,
            data={
                "message": message,
                "error_type": error_type,
                "stack_trace": stack_trace,
                "source": source,
            }
        )
    
    def add_console_log(
        self,
        message: str,
        level: str = "log",
        timestamp: Optional[float] = None
    ) -> TimelineEvent:
        """
        Ajoute un message de console.
        
        Args:
            message: Message
            level: Niveau (log, warn, error, info)
            timestamp: Timestamp
        """
        return self.add_event(
            EventType.CONSOLE,
            timestamp=timestamp,
            data={
                "message": message,
                "level": level,
            }
        )
    
    def add_card_check(
        self,
        card_number_masked: str,
        result: str,
        timestamp: Optional[float] = None,
        gate_used: Optional[str] = None,
        response_code: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> TimelineEvent:
        """
        Ajoute un événement de vérification de carte.
        
        Args:
            card_number_masked: Numéro de carte masqué (ex: 4111****1111)
            result: Résultat (live, dead, unknown)
            timestamp: Timestamp
            gate_used: Gate utilisée
            response_code: Code de réponse
            metadata: Métadonnées additionnelles
        """
        return self.add_event(
            EventType.CARD_CHECK,
            timestamp=timestamp,
            data={
                "card": card_number_masked,
                "result": result,
                "gate": gate_used,
                "response_code": response_code,
                **(metadata or {}),
            }
        )
    
    def set_metadata(self, key: str, value: Any):
        """Définit une métadonnée de session."""
        self._metadata[key] = value
    
    def get_events_by_type(self, event_type: Union[str, EventType]) -> List[TimelineEvent]:
        """Récupère tous les événements d'un type donné."""
        type_str = event_type.value if isinstance(event_type, EventType) else event_type
        return [e for e in self.events if e.type == type_str]
    
    def get_errors(self) -> List[TimelineEvent]:
        """Récupère tous les événements d'erreur."""
        return self.get_events_by_type(EventType.ERROR)
    
    def get_duration(self) -> float:
        """Retourne la durée totale de la timeline en secondes."""
        if not self.events:
            return 0.0
        return max(e.timestamp for e in self.events)
    
    def build(self, output_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Génère la timeline JSON complète.
        
        Args:
            output_path: Chemin pour sauvegarder le JSON (optionnel)
            
        Returns:
            Dictionnaire de la timeline
        """
        end_time = time.time()
        
        timeline = {
            "version": "1.0",
            "session": {
                "id": self.session_id,
                "start_time": datetime.fromtimestamp(self.start_time).isoformat(),
                "end_time": datetime.fromtimestamp(end_time).isoformat(),
                "duration_seconds": round(end_time - self.start_time, 3),
            },
            "metadata": self._metadata,
            "statistics": {
                "total_events": len(self.events),
                "screenshots": len(self.screenshots),
                "network_requests": len(self.network_requests),
                "errors": len(self.get_errors()),
                "events_by_type": self._count_events_by_type(),
            },
            "events": [
                {
                    "id": e.id,
                    "type": e.type,
                    "timestamp": round(e.timestamp, 3),
                    "duration_ms": e.duration_ms,
                    "parent_id": e.parent_id,
                    "data": e.data,
                    "metadata": e.metadata,
                }
                for e in sorted(self.events, key=lambda x: x.timestamp)
            ],
            "screenshots": [
                {
                    "path": s.path,
                    "thumbnail": s.thumbnail_path,
                    "width": s.width,
                    "height": s.height,
                    "description": s.description,
                }
                for s in self.screenshots
            ],
            "network_log": [
                {
                    "url": r.url,
                    "method": r.method,
                    "status": r.status,
                    "resource_type": r.resource_type,
                    "timing": r.timing,
                    "error": r.error,
                }
                for r in self.network_requests
            ],
        }
        
        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(timeline, indent=2, ensure_ascii=False), encoding='utf-8')
        
        return timeline
    
    def _count_events_by_type(self) -> Dict[str, int]:
        """Compte les événements par type."""
        counts: Dict[str, int] = {}
        for event in self.events:
            counts[event.type] = counts.get(event.type, 0) + 1
        return counts
    
    def build_summary(self) -> Dict[str, Any]:
        """
        Génère un résumé condensé de la timeline.
        
        Returns:
            Dictionnaire résumé
        """
        errors = self.get_errors()
        card_checks = self.get_events_by_type(EventType.CARD_CHECK)
        
        return {
            "session_id": self.session_id,
            "duration_seconds": round(self.get_duration(), 2),
            "total_events": len(self.events),
            "errors_count": len(errors),
            "screenshots_count": len(self.screenshots),
            "card_checks": [
                {
                    "card": e.data.get("card"),
                    "result": e.data.get("result"),
                    "timestamp": round(e.timestamp, 2),
                }
                for e in card_checks
            ],
            "error_messages": [
                e.data.get("message") for e in errors
            ],
            "key_events": self._extract_key_events(),
        }
    
    def _extract_key_events(self, max_events: int = 10) -> List[Dict[str, Any]]:
        """Extrait les événements clés de la timeline."""
        key_types = {
            EventType.NAVIGATION.value,
            EventType.FORM_SUBMIT.value,
            EventType.CARD_CHECK.value,
            EventType.ERROR.value,
            EventType.RESULT.value,
        }
        
        key_events = [e for e in self.events if e.type in key_types]
        key_events = sorted(key_events, key=lambda x: x.timestamp)[:max_events]
        
        return [
            {
                "type": e.type,
                "timestamp": round(e.timestamp, 2),
                "summary": self._summarize_event(e),
            }
            for e in key_events
        ]
    
    def _summarize_event(self, event: TimelineEvent) -> str:
        """Génère un résumé texte d'un événement."""
        if event.type == EventType.NAVIGATION.value:
            return f"Navigated to {event.data.get('url', 'unknown')}"
        elif event.type == EventType.CARD_CHECK.value:
            return f"Card {event.data.get('card', '****')} - {event.data.get('result', 'unknown')}"
        elif event.type == EventType.ERROR.value:
            return event.data.get('message', 'Unknown error')[:100]
        elif event.type == EventType.FORM_SUBMIT.value:
            return f"Form submitted"
        else:
            return event.type
