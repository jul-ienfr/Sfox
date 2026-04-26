"""
Realtime Dashboard - Dashboard temps réel avec WebSocket.

Diffuse les événements de test en temps réel via WebSocket.
Support multi-clients avec broadcast et filtres.

Amélioration #4
"""

import logging
import json
import asyncio
import time
from dataclasses import dataclass, field, asdict
from typing import Dict, Set, Optional, Any, List
from datetime import datetime
from enum import Enum

logger = logging.getLogger("addon-card-checker.realtime_dashboard")


class EventType(Enum):
    """Types d'événements diffusés."""
    TEST_STARTED = "test_started"
    TEST_COMPLETED = "test_completed"
    TEST_ERROR = "test_error"
    BATCH_STARTED = "batch_started"
    BATCH_PROGRESS = "batch_progress"
    BATCH_COMPLETED = "batch_completed"
    STATS_UPDATE = "stats_update"
    ALERT = "alert"
    SYSTEM_STATUS = "system_status"


@dataclass
class DashboardEvent:
    """Événement du dashboard."""
    event_type: EventType
    timestamp: float
    data: Dict[str, Any]
    session_id: Optional[str] = None

    def to_json(self) -> str:
        """Sérialise l'événement en JSON."""
        return json.dumps({
            "event_type": self.event_type.value,
            "timestamp": self.timestamp,
            "data": self.data,
            "session_id": self.session_id
        })


@dataclass
class ClientConnection:
    """Représente une connexion client."""
    client_id: str
    connected_at: float
    websocket: Any  # WebSocket object
    filters: Dict[str, Any] = field(default_factory=dict)
    last_ping: float = field(default_factory=time.time)

    def matches_filter(self, event: DashboardEvent) -> bool:
        """Vérifie si l'événement matche les filtres du client."""
        if not self.filters:
            return True  # Pas de filtre = tout recevoir

        # Filtre par type d'événement
        if "event_types" in self.filters:
            if event.event_type.value not in self.filters["event_types"]:
                return False

        # Filtre par session
        if "session_id" in self.filters:
            if event.session_id != self.filters["session_id"]:
                return False

        # Filtre par site
        if "sites" in self.filters:
            site = event.data.get("site")
            if site and site not in self.filters["sites"]:
                return False

        return True


class RealtimeDashboard:
    """
    Dashboard temps réel avec WebSocket.

    Features:
    - Broadcast d'événements en temps réel
    - Support multi-clients
    - Filtres par client
    - Buffer d'événements récents
    - Gestion automatique des déconnexions
    - Heartbeat/ping pour keep-alive
    """

    def __init__(
        self,
        event_buffer_size: int = 100,
        ping_interval: int = 30,
        client_timeout: int = 60
    ):
        """
        Initialize realtime dashboard.

        Args:
            event_buffer_size: Taille du buffer d'événements récents
            ping_interval: Intervalle de ping (secondes)
            client_timeout: Timeout avant déconnexion client (secondes)
        """
        self.event_buffer_size = event_buffer_size
        self.ping_interval = ping_interval
        self.client_timeout = client_timeout

        # Clients connectés
        self.clients: Dict[str, ClientConnection] = {}

        # Buffer d'événements récents (pour nouveaux clients)
        self.event_buffer: List[DashboardEvent] = []

        # Stats temps réel
        self.stats = {
            "total_events_sent": 0,
            "total_clients_connected": 0,
            "total_broadcast": 0,
            "active_sessions": {}
        }

        # Tâche de maintenance
        self._maintenance_task: Optional[asyncio.Task] = None

        logger.info("Realtime Dashboard initialized")

    async def start(self):
        """Démarre le dashboard (tâches de fond)."""
        self._maintenance_task = asyncio.create_task(self._maintenance_loop())
        logger.info("Realtime Dashboard started")

    async def stop(self):
        """Arrête le dashboard."""
        if self._maintenance_task:
            self._maintenance_task.cancel()
            try:
                await self._maintenance_task
            except asyncio.CancelledError:
                pass

        # Fermer toutes les connexions
        for client in list(self.clients.values()):
            await self._disconnect_client(client.client_id)

        logger.info("Realtime Dashboard stopped")

    async def connect_client(
        self,
        client_id: str,
        websocket: Any,
        filters: Optional[Dict[str, Any]] = None
    ):
        """
        Connecte un nouveau client.

        Args:
            client_id: ID unique du client
            websocket: Objet WebSocket
            filters: Filtres optionnels pour ce client
        """
        client = ClientConnection(
            client_id=client_id,
            connected_at=time.time(),
            websocket=websocket,
            filters=filters or {}
        )

        self.clients[client_id] = client
        self.stats["total_clients_connected"] += 1

        logger.info(f"Client connected: {client_id} (filters={filters})")

        # Envoyer le buffer d'événements récents
        await self._send_event_buffer(client)

        # Envoyer les stats actuelles
        await self._send_stats_update(client)

    async def disconnect_client(self, client_id: str):
        """Déconnecte un client."""
        await self._disconnect_client(client_id)

    async def _disconnect_client(self, client_id: str):
        """Déconnecte un client (interne)."""
        if client_id in self.clients:
            try:
                client = self.clients[client_id]
                await client.websocket.close()
            except Exception as e:
                logger.warning(f"Error closing websocket for {client_id}: {e}")

            del self.clients[client_id]
            logger.info(f"Client disconnected: {client_id}")

    async def update_client_filters(self, client_id: str, filters: Dict[str, Any]):
        """
        Met à jour les filtres d'un client.

        Args:
            client_id: ID du client
            filters: Nouveaux filtres
        """
        if client_id in self.clients:
            self.clients[client_id].filters = filters
            logger.debug(f"Updated filters for {client_id}: {filters}")

    async def broadcast_event(self, event: DashboardEvent):
        """
        Diffuse un événement à tous les clients concernés.

        Args:
            event: Événement à diffuser
        """
        # Ajouter au buffer
        self.event_buffer.append(event)
        if len(self.event_buffer) > self.event_buffer_size:
            self.event_buffer.pop(0)

        # Diffuser aux clients
        sent_count = 0
        dead_clients = []

        for client_id, client in self.clients.items():
            # Vérifier filtres
            if not client.matches_filter(event):
                continue

            # Envoyer
            try:
                await client.websocket.send(event.to_json())
                sent_count += 1
            except Exception as e:
                logger.warning(f"Failed to send event to {client_id}: {e}")
                dead_clients.append(client_id)

        # Nettoyer clients morts
        for client_id in dead_clients:
            await self._disconnect_client(client_id)

        self.stats["total_events_sent"] += sent_count
        self.stats["total_broadcast"] += 1

        logger.debug(f"Event broadcasted: {event.event_type.value} (sent to {sent_count} clients)")

    async def emit_test_started(
        self,
        card_id: str,
        site: str,
        session_id: Optional[str] = None
    ):
        """Émet un événement de début de test."""
        event = DashboardEvent(
            event_type=EventType.TEST_STARTED,
            timestamp=time.time(),
            data={
                "card_id": card_id,
                "site": site
            },
            session_id=session_id
        )
        await self.broadcast_event(event)

    async def emit_test_completed(
        self,
        card_id: str,
        site: str,
        result: Dict[str, Any],
        duration_ms: int,
        session_id: Optional[str] = None
    ):
        """Émet un événement de fin de test."""
        event = DashboardEvent(
            event_type=EventType.TEST_COMPLETED,
            timestamp=time.time(),
            data={
                "card_id": card_id,
                "site": site,
                "result": result,
                "duration_ms": duration_ms
            },
            session_id=session_id
        )
        await self.broadcast_event(event)

    async def emit_test_error(
        self,
        card_id: str,
        site: str,
        error: str,
        session_id: Optional[str] = None
    ):
        """Émet un événement d'erreur de test."""
        event = DashboardEvent(
            event_type=EventType.TEST_ERROR,
            timestamp=time.time(),
            data={
                "card_id": card_id,
                "site": site,
                "error": error
            },
            session_id=session_id
        )
        await self.broadcast_event(event)

    async def emit_batch_progress(
        self,
        session_id: str,
        completed: int,
        total: int,
        current_rate: float,
        eta_seconds: Optional[int] = None
    ):
        """Émet un événement de progression de batch."""
        event = DashboardEvent(
            event_type=EventType.BATCH_PROGRESS,
            timestamp=time.time(),
            data={
                "completed": completed,
                "total": total,
                "progress": completed / total if total > 0 else 0,
                "current_rate": current_rate,
                "eta_seconds": eta_seconds
            },
            session_id=session_id
        )
        await self.broadcast_event(event)

    async def emit_stats_update(self, stats: Dict[str, Any]):
        """Émet une mise à jour des statistiques globales."""
        event = DashboardEvent(
            event_type=EventType.STATS_UPDATE,
            timestamp=time.time(),
            data=stats
        )
        await self.broadcast_event(event)

    async def emit_alert(
        self,
        level: str,
        message: str,
        details: Optional[Dict[str, Any]] = None
    ):
        """Émet une alerte."""
        event = DashboardEvent(
            event_type=EventType.ALERT,
            timestamp=time.time(),
            data={
                "level": level,
                "message": message,
                "details": details or {}
            }
        )
        await self.broadcast_event(event)

    async def emit_system_status(self, status: Dict[str, Any]):
        """Émet le statut système."""
        event = DashboardEvent(
            event_type=EventType.SYSTEM_STATUS,
            timestamp=time.time(),
            data=status
        )
        await self.broadcast_event(event)

    async def _send_event_buffer(self, client: ClientConnection):
        """Envoie le buffer d'événements à un client."""
        for event in self.event_buffer:
            if client.matches_filter(event):
                try:
                    await client.websocket.send(event.to_json())
                except Exception as e:
                    logger.warning(f"Failed to send buffered event to {client.client_id}: {e}")

    async def _send_stats_update(self, client: ClientConnection):
        """Envoie une mise à jour des stats à un client."""
        stats_event = DashboardEvent(
            event_type=EventType.STATS_UPDATE,
            timestamp=time.time(),
            data={
                "connected_clients": len(self.clients),
                "total_events_sent": self.stats["total_events_sent"],
                "total_broadcast": self.stats["total_broadcast"]
            }
        )

        try:
            await client.websocket.send(stats_event.to_json())
        except Exception as e:
            logger.warning(f"Failed to send stats to {client.client_id}: {e}")

    async def _maintenance_loop(self):
        """Boucle de maintenance (ping, cleanup)."""
        while True:
            try:
                await asyncio.sleep(self.ping_interval)

                # Ping clients et nettoyer timeouts
                now = time.time()
                dead_clients = []

                for client_id, client in self.clients.items():
                    # Vérifier timeout
                    if now - client.last_ping > self.client_timeout:
                        logger.warning(f"Client timeout: {client_id}")
                        dead_clients.append(client_id)
                        continue

                    # Envoyer ping
                    try:
                        ping_event = DashboardEvent(
                            event_type=EventType.SYSTEM_STATUS,
                            timestamp=now,
                            data={"ping": True}
                        )
                        await client.websocket.send(ping_event.to_json())
                        client.last_ping = now
                    except Exception as e:
                        logger.warning(f"Ping failed for {client_id}: {e}")
                        dead_clients.append(client_id)

                # Nettoyer clients morts
                for client_id in dead_clients:
                    await self._disconnect_client(client_id)

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in maintenance loop: {e}")

    def get_connected_clients(self) -> List[Dict[str, Any]]:
        """Retourne la liste des clients connectés."""
        return [
            {
                "client_id": client.client_id,
                "connected_at": client.connected_at,
                "filters": client.filters,
                "connected_duration": time.time() - client.connected_at
            }
            for client in self.clients.values()
        ]

    def get_statistics(self) -> Dict[str, Any]:
        """Retourne les statistiques du dashboard."""
        return {
            "connected_clients": len(self.clients),
            "total_clients_connected": self.stats["total_clients_connected"],
            "total_events_sent": self.stats["total_events_sent"],
            "total_broadcast": self.stats["total_broadcast"],
            "event_buffer_size": len(self.event_buffer),
            "clients": self.get_connected_clients()
        }


# Export
__all__ = ['RealtimeDashboard', 'DashboardEvent', 'EventType', 'ClientConnection']
