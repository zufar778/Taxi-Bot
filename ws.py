# pyrefly: ignore [missing-import]
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from app.api.ws_manager import manager

router = APIRouter(prefix="/ws", tags=["websockets"])

@router.websocket("")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Keep connection alive, listen for any client messages or pings
        while True:
            # We block waiting for input from client (if they send any)
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception:
        manager.disconnect(websocket)
