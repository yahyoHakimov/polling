from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse
import logging
from app.store import InMemoryPollStore
from app.auth import InMemoryUserStore
from app.connection_manager import ConnectionManager
from app.handlers import handle_message, remove_authenticated_client

logging.basicConfig(
    level = logging.INFO, 
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Real-Time Polling APP")

store = InMemoryPollStore()
user_store = InMemoryUserStore()
manager = ConnectionManager()

@app.get("/")
async def get_client():
    with open("./client/index.html", "r") as f:
        return HTMLResponse(f.read())
    
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)

    try:
        while True:
            raw = await websocket.receive_text()
            await handle_message(raw, websocket, store, user_store, manager)
    except WebSocketDisconnect:
        logger.info("Client disconnected normally")
    except Exception as e:
        logger.error(f"Unexpected WebSocket error: {e}")
    finally:
        remove_authenticated_client(websocket)
        await manager.disconnect(websocket)