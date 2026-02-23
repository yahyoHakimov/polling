from fastapi import WebSocket
import logging
from app.protocol import WSMessage, MessageType

logger = logging.getLogger(__name__)

class ConnectionManager:
    
    def __init__(self):
        self._connections: set[WebSocket] = set()
    
    @property
    def client_count(self) -> int:
        """We use property, because it is derived value, not an action."""
        return len(self._connections)
    
    async def connect(self, websocket: WebSocket):
        """Accept a new WebSocket connection and start traking it"""
        await websocket.accept()
        self._connections.add(websocket)
        logger.info(f"Client connected. Total: {self.client_count}")

        await self._broadcast_client_count()
    
    async def disconnect(self, websocket: WebSocket):
        """Remove a connection. When client leaves or connection drops"""
        self._connections.discard(websocket)
        logger.info(f"Client disconnect. Total: {self.client_count}")

        await self._broadcast_client_count()
    
    async def send_to(self, websocket: WebSocket, message: WSMessage):
        """Send message to one specific user"""
        try:
            await websocket.send_text(message.to_json())
        except Exception as e:
            logger.error(f"Failed to send to client: {e}")
            self._connections.discard(websocket)
    
    async def broadcast(self, message: WSMessage):
        """We send message to all, like increasing percentages or decreasing it to all at once.
           We need to remove dead connections.
        """

        dead: List[WebSocket] = []

        for conn in self._connections:
            try:
                await conn.send_text(message.to_json())
            except Exception:
                dead.append(conn)
            
            for d in dead:
                self._connections.discard(d)
                logger.warning("Remove dead connection during broadcast")
            
    async def _broadcast_client_count(self):
        """Helper to notif all connections to update info of poll"""
        msg = WSMessage.create(
            MessageType.CLIENT_COUNT,
            {"count": self.client_count}
        )

        dead: list[WebSocket] = []
        for conn in self._connections:
            try:
                await conn.send_text(msg.to_json())
            except Exception:
                dead.append(conn)
        
        for d in dead:
            self._connections.discard()