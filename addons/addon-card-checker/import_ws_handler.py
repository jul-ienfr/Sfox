"""
Import WebSocket Handler - Real-time import progress notifications.
Phase 6: WebSocket endpoint for import multi-format feature.
"""

import json
import logging
import asyncio
import sys
from typing import Dict, Any, Set, Optional
from datetime import datetime
import threading
import time

try:
    import websockets
    from websockets.server import WebSocketServerProtocol
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False
    WebSocketServerProtocol = None

logger = logging.getLogger("addon-card-checker.import_ws_handler")


class ImportProgressEvent:
    """Import progress event data."""
    
    def __init__(self, event_type: str, import_id: str, data: Dict[str, Any]):
        self.event_type = event_type  # 'progress', 'completed', 'error', 'cancelled'
        self.import_id = import_id
        self.data = data
        self.timestamp = datetime.utcnow().isoformat() + "Z"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            'type': self.event_type,
            'import_id': self.import_id,
            'data': self.data,
            'timestamp': self.timestamp
        }
    
    def to_json(self) -> str:
        """Convert to JSON string."""
        return json.dumps(self.to_dict())


class ImportWebSocketServer:
    """
    WebSocket server for real-time import progress updates.
    
    This server handles connections from clients and broadcasts
    import progress events to connected clients.
    """
    
    def __init__(self, host: str = "localhost", port: int = 8765):
        self.host = host
        self.port = port
        self.clients: Set[WebSocketServerProtocol] = set()
        self.import_subscriptions: Dict[str, Set[WebSocketServerProtocol]] = {}
        self.running = False
        self.server = None
        self._thread = None
        
    async def register_client(self, websocket: WebSocketServerProtocol, import_id: Optional[str] = None):
        """Register a new client connection."""
        self.clients.add(websocket)
        
        if import_id:
            if import_id not in self.import_subscriptions:
                self.import_subscriptions[import_id] = set()
            self.import_subscriptions[import_id].add(websocket)
            
            # Send welcome message
            await websocket.send(ImportProgressEvent(
                'connected',
                import_id,
                {'message': 'Subscribed to import updates'}
            ).to_json())
        
        logger.info(f"Client registered. Total clients: {len(self.clients)}")
    
    async def unregister_client(self, websocket: WebSocketServerProtocol):
        """Unregister a client connection."""
        self.clients.discard(websocket)
        
        # Remove from import subscriptions
        for import_id, subscribers in list(self.import_subscriptions.items()):
            subscribers.discard(websocket)
            if not subscribers:
                del self.import_subscriptions[import_id]
        
        logger.info(f"Client unregistered. Total clients: {len(self.clients)}")
    
    async def broadcast_to_import(self, import_id: str, event: ImportProgressEvent):
        """Broadcast an event to all clients subscribed to an import."""
        if import_id not in self.import_subscriptions:
            return
        
        message = event.to_json()
        dead_clients = set()
        
        for client in self.import_subscriptions[import_id]:
            try:
                await client.send(message)
            except Exception as e:
                logger.warning(f"Failed to send to client: {e}")
                dead_clients.add(client)
        
        # Clean up dead clients
        for client in dead_clients:
            await self.unregister_client(client)
    
    async def broadcast_to_all(self, event: ImportProgressEvent):
        """Broadcast an event to all connected clients."""
        message = event.to_json()
        dead_clients = set()
        
        for client in self.clients:
            try:
                await client.send(message)
            except Exception as e:
                logger.warning(f"Failed to send to client: {e}")
                dead_clients.add(client)
        
        # Clean up dead clients
        for client in dead_clients:
            await self.unregister_client(client)
    
    async def handle_client(self, websocket: WebSocketServerProtocol, path: str):
        """Handle a client connection."""
        import_id = None
        
        try:
            # Handle subscription message
            async for message in websocket:
                try:
                    data = json.loads(message)
                    
                    if data.get('action') == 'subscribe':
                        import_id = data.get('import_id')
                        if import_id:
                            await self.register_client(websocket, import_id)
                    
                    elif data.get('action') == 'unsubscribe':
                        if import_id:
                            await self.unregister_client(websocket)
                            import_id = None
                    
                    elif data.get('action') == 'ping':
                        await websocket.send(json.dumps({'type': 'pong'}))
                
                except json.JSONDecodeError:
                    logger.warning("Invalid JSON from client")
        
        except Exception as e:
            logger.error(f"Error handling client: {e}")
        finally:
            await self.unregister_client(websocket)
    
    async def start_server(self):
        """Start the WebSocket server."""
        if not WEBSOCKETS_AVAILABLE:
            logger.warning("websockets library not available, WebSocket server disabled")
            return
        
        self.server = await websockets.serve(
            self.handle_client,
            self.host,
            self.port,
            ping_interval=30,
            ping_timeout=10
        )
        
        self.running = True
        logger.info(f"WebSocket server started on ws://{self.host}:{self.port}")
    
    def start_in_thread(self):
        """Start the server in a background thread."""
        if not WEBSOCKETS_AVAILABLE:
            logger.warning("Cannot start WebSocket server - library not available")
            return
        
        def run_server():
            # Windows requires SelectorEventLoop for websockets compatibility
            if sys.platform == 'win32':
                asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                loop.run_until_complete(self.start_server())
                loop.run_forever()
            finally:
                loop.close()
        
        self._thread = threading.Thread(target=run_server, daemon=True)
        self._thread.start()
    
    async def stop_server(self):
        """Stop the WebSocket server."""
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            self.running = False
            logger.info("WebSocket server stopped")


class ImportProgressNotifier:
    """
    Helper class to send import progress notifications.
    
    This class provides a synchronous interface for sending
    notifications to WebSocket clients.
    """
    
    def __init__(self, ws_server: ImportWebSocketServer):
        self.ws_server = ws_server
        self._loop = None
        self._thread_local = threading.local()
    
    def _get_loop(self):
        """Get or create event loop for current thread."""
        if not hasattr(self._thread_local, 'loop'):
            self._thread_local.loop = asyncio.new_event_loop()
            threading.Thread(target=self._run_loop, args=(self._thread_local.loop,), daemon=True).start()
        return self._thread_local.loop
    
    def _run_loop(self, loop):
        """Run an event loop in a background thread."""
        asyncio.set_event_loop(loop)
        loop.run_forever()
    
    def _run_coroutine(self, coro):
        """Run a coroutine in the event loop thread."""
        loop = self._get_loop()
        asyncio.run_coroutine_threadsafe(coro, loop)
    
    def send_progress(self, import_id: str, current: int, total: int, message: str = ""):
        """Send a progress update."""
        event = ImportProgressEvent('progress', import_id, {
            'current': current,
            'total': total,
            'percentage': int((current / total * 100)) if total > 0 else 0,
            'message': message
        })
        self._run_coroutine(self.ws_server.broadcast_to_import(import_id, event))
    
    def send_completed(self, import_id: str, result: Dict[str, Any]):
        """Send a completion notification."""
        event = ImportProgressEvent('completed', import_id, result)
        self._run_coroutine(self.ws_server.broadcast_to_import(import_id, event))
    
    def send_error(self, import_id: str, error: str):
        """Send an error notification."""
        event = ImportProgressEvent('error', import_id, {'error': error})
        self._run_coroutine(self.ws_server.broadcast_to_import(import_id, event))
    
    def send_cancelled(self, import_id: str):
        """Send a cancellation notification."""
        event = ImportProgressEvent('cancelled', import_id, {})
        self._run_coroutine(self.ws_server.broadcast_to_import(import_id, event))


# Singleton instance
_ws_server: Optional[ImportWebSocketServer] = None
_notifier: Optional[ImportProgressNotifier] = None


def get_ws_server() -> ImportWebSocketServer:
    """Get or create the WebSocket server singleton."""
    global _ws_server
    if _ws_server is None:
        _ws_server = ImportWebSocketServer()
    return _ws_server


def get_progress_notifier() -> ImportProgressNotifier:
    """Get or create the progress notifier singleton."""
    global _notifier
    if _notifier is None:
        _notifier = ImportProgressNotifier(get_ws_server())
    return _notifier


def start_ws_server(host: str = "localhost", port: int = 8765):
    """Start the WebSocket server in a background thread."""
    server = get_ws_server()
    server.host = host
    server.port = port
    server.start_in_thread()


def stop_ws_server():
    """Stop the WebSocket server."""
    global _ws_server, _notifier
    if _ws_server and _ws_server.running:
        # Note: This would need proper async handling to stop
        logger.info("WebSocket server shutdown requested")


# Flask-compatible WebSocket handler
class FlaskImportWebSocketHandler:
    """
    Flask-compatible WebSocket handler for import progress.
    
    This can be used with Flask-SocketIO or similar libraries.
    """
    
    def __init__(self, socketio=None):
        self.socketio = socketio
        self.progress_store: Dict[str, Dict[str, Any]] = {}
    
    def on_connect(self, data=None):
        """Handle client connection."""
        logger.info("WebSocket client connected")
    
    def on_disconnect(self):
        """Handle client disconnection."""
        logger.info("WebSocket client disconnected")
    
    def on_subscribe(self, data):
        """Handle subscription to import updates."""
        import_id = data.get('import_id')
        if import_id:
            logger.info(f"Client subscribed to import: {import_id}")
            return {'status': 'subscribed', 'import_id': import_id}
        return {'status': 'error', 'message': 'import_id required'}
    
    def on_unsubscribe(self, data):
        """Handle unsubscription from import updates."""
        import_id = data.get('import_id')
        if import_id:
            logger.info(f"Client unsubscribed from import: {import_id}")
            return {'status': 'unsubscribed', 'import_id': import_id}
        return {'status': 'error', 'message': 'import_id required'}
    
    def emit_progress(self, import_id: str, current: int, total: int, message: str = ""):
        """Emit progress update to subscribed clients."""
        if self.socketio:
            self.socketio.emit('import_progress', {
                'import_id': import_id,
                'current': current,
                'total': total,
                'percentage': int((current / total * 100)) if total > 0 else 0,
                'message': message
            }, room=f'import_{import_id}')
    
    def emit_completed(self, import_id: str, result: Dict[str, Any]):
        """Emit completion notification."""
        if self.socketio:
            self.socketio.emit('import_completed', {
                'import_id': import_id,
                'result': result
            }, room=f'import_{import_id}')
    
    def emit_error(self, import_id: str, error: str):
        """Emit error notification."""
        if self.socketio:
            self.socketio.emit('import_error', {
                'import_id': import_id,
                'error': error
            }, room=f'import_{import_id}')
    
    def update_progress_store(self, import_id: str, data: Dict[str, Any]):
        """Update progress store for an import."""
        self.progress_store[import_id] = {
            **self.progress_store.get(import_id, {}),
            **data,
            'last_updated': datetime.utcnow().isoformat() + "Z"
        }
    
    def get_progress(self, import_id: str) -> Optional[Dict[str, Any]]:
        """Get current progress for an import."""
        return self.progress_store.get(import_id)


# Helper for integrating with existing code
def create_import_progress_callback(import_id: str):
    """
    Create a callback function for import progress updates.
    
    This can be passed to import functions to get automatic
    progress notifications.
    """
    notifier = get_progress_notifier()
    
    def progress_callback(current: int, total: int, message: str = ""):
        notifier.send_progress(import_id, current, total, message)
    
    return progress_callback
