#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WebSocket Handler pour Dashboard Camoufox
Gère les connexions temps réel pour logs, checkouts, et notifications.

Utilise asyncio et le module websockets (fallback sur polling si non disponible).
"""

import asyncio
import json
import logging
import threading
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Set, Optional, Any, Callable

logger = logging.getLogger("websocket-handler")

# État global des connexions
_connections: Dict[str, Set] = defaultdict(set)
_message_handlers: Dict[str, Callable] = {}
_broadcast_queue: asyncio.Queue = None
_server = None
_server_thread = None


class WebSocketMessage:
    """Message WebSocket standardisé."""
    
    def __init__(self, msg_type: str, data: Any = None, channel: str = None):
        self.type = msg_type
        self.data = data or {}
        self.channel = channel
        self.timestamp = datetime.now().isoformat()
    
    def to_json(self) -> str:
        return json.dumps({
            "type": self.type,
            "data": self.data,
            "channel": self.channel,
            "timestamp": self.timestamp
        }, ensure_ascii=False)
    
    @classmethod
    def from_json(cls, json_str: str) -> "WebSocketMessage":
        data = json.loads(json_str)
        return cls(
            msg_type=data.get("type", "unknown"),
            data=data.get("data"),
            channel=data.get("channel")
        )


def broadcast_to_channel(channel: str, msg_type: str, data: Any = None):
    """
    Envoyer un message à tous les clients connectés sur un canal.
    Thread-safe, peut être appelé depuis n'importe quel thread.
    """
    message = WebSocketMessage(msg_type, data, channel)
    
    if _broadcast_queue:
        try:
            _broadcast_queue.put_nowait((channel, message))
        except asyncio.QueueFull:
            logger.warning(f"Broadcast queue full, message dropped: {msg_type}")
    else:
        # Fallback si le serveur WebSocket n'est pas démarré
        logger.debug(f"WebSocket not running, message not sent: {msg_type}")


def broadcast_log(level: str, message: str, source: str = "system"):
    """Raccourci pour broadcaster un log."""
    broadcast_to_channel("logs", "log", {
        "level": level,
        "message": message,
        "source": source,
        "timestamp": datetime.now().isoformat()
    })


def broadcast_checkout_update(checkout_id: str, status: str, progress: int, log_line: str = None):
    """Raccourci pour broadcaster une mise à jour de checkout."""
    broadcast_to_channel("checkout", "update", {
        "checkout_id": checkout_id,
        "status": status,
        "progress": progress,
        "log": log_line
    })


def broadcast_notification(title: str, message: str, level: str = "info"):
    """Raccourci pour broadcaster une notification."""
    broadcast_to_channel("notifications", "notification", {
        "title": title,
        "message": message,
        "level": level,
        "id": f"notif_{int(time.time() * 1000)}"
    })


async def _handle_client(websocket, path: str):
    """Gérer un client WebSocket."""
    # Extraire le canal du path (ex: /ws/logs -> logs)
    channel = path.strip("/").replace("ws/", "") or "default"
    
    _connections[channel].add(websocket)
    logger.info(f"Client connected to channel '{channel}' ({len(_connections[channel])} clients)")
    
    try:
        # Envoyer un message de bienvenue
        welcome = WebSocketMessage("connected", {"channel": channel}, channel)
        await websocket.send(welcome.to_json())
        
        # Écouter les messages du client
        async for message in websocket:
            try:
                msg = WebSocketMessage.from_json(message)
                
                # Appeler le handler si défini
                handler = _message_handlers.get(f"{channel}:{msg.type}")
                if handler:
                    response = await handler(msg, websocket)
                    if response:
                        await websocket.send(response.to_json())
                
            except json.JSONDecodeError:
                error = WebSocketMessage("error", {"message": "Invalid JSON"}, channel)
                await websocket.send(error.to_json())
                
    except Exception as e:
        logger.debug(f"Client disconnected: {e}")
    finally:
        _connections[channel].discard(websocket)
        logger.info(f"Client disconnected from '{channel}' ({len(_connections[channel])} clients)")


async def _broadcast_worker():
    """Worker qui envoie les messages de broadcast."""
    global _broadcast_queue
    _broadcast_queue = asyncio.Queue(maxsize=1000)
    
    while True:
        try:
            channel, message = await _broadcast_queue.get()
            
            if channel in _connections and _connections[channel]:
                # Envoyer à tous les clients du canal
                dead_connections = set()
                
                for ws in _connections[channel]:
                    try:
                        await ws.send(message.to_json())
                    except Exception:
                        dead_connections.add(ws)
                
                # Nettoyer les connexions mortes
                _connections[channel] -= dead_connections
                
        except Exception as e:
            logger.error(f"Broadcast worker error: {e}")
            await asyncio.sleep(0.1)


async def _run_server(host: str, port: int):
    """Démarrer le serveur WebSocket."""
    global _server
    
    try:
        import websockets
        
        logger.info(f"Starting WebSocket server on ws://{host}:{port}")
        
        # Démarrer le worker de broadcast
        asyncio.create_task(_broadcast_worker())
        
        # Démarrer le serveur
        _server = await websockets.serve(_handle_client, host, port)
        
        logger.info(f"WebSocket server running on ws://{host}:{port}")
        await _server.wait_closed()
        
    except ImportError:
        logger.warning("websockets module not installed. Install with: pip install websockets")
    except Exception as e:
        logger.error(f"WebSocket server error: {e}")


def start_websocket_server(host: str = "127.0.0.1", port: int = 8767):
    """
    Démarrer le serveur WebSocket dans un thread séparé.
    """
    global _server_thread
    
    def run_loop():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_run_server(host, port))
    
    _server_thread = threading.Thread(target=run_loop, daemon=True)
    _server_thread.start()
    
    return _server_thread


def stop_websocket_server():
    """Arrêter le serveur WebSocket."""
    global _server, _server_thread
    
    if _server:
        _server.close()
        _server = None
    
    _server_thread = None


def register_message_handler(channel: str, msg_type: str, handler: Callable):
    """
    Enregistrer un handler pour un type de message sur un canal.
    
    Le handler reçoit (message, websocket) et peut retourner un WebSocketMessage.
    """
    _message_handlers[f"{channel}:{msg_type}"] = handler


def get_connection_stats() -> Dict[str, int]:
    """Obtenir les statistiques de connexion."""
    return {channel: len(clients) for channel, clients in _connections.items()}


# Handlers par défaut

async def _handle_ping(msg: WebSocketMessage, websocket) -> WebSocketMessage:
    """Répondre aux pings."""
    return WebSocketMessage("pong", {"received": msg.timestamp}, msg.channel)


async def _handle_subscribe(msg: WebSocketMessage, websocket) -> WebSocketMessage:
    """Gérer les abonnements."""
    topics = msg.data.get("topics", [])
    return WebSocketMessage("subscribed", {"topics": topics}, msg.channel)


# Enregistrer les handlers par défaut
register_message_handler("*", "ping", _handle_ping)
register_message_handler("*", "subscribe", _handle_subscribe)
