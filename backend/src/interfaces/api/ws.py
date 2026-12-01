from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from src.interfaces.api.event_dependencies import dashboard_connections

router = APIRouter(tags=["realtime"])


@router.websocket("/api/ws")
async def dashboard_websocket(websocket: WebSocket) -> None:
    await dashboard_connections.connect(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        dashboard_connections.disconnect(websocket)
