"""
Events API Endpoint
"""
from typing import Optional, List
from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from tools.event_stream.publisher import EventPublisher

router = APIRouter(prefix="/events", tags=["事件流"])

publisher = EventPublisher()

connected_clients: List[WebSocket] = []


class EventPublishRequest(BaseModel):
    entity_type: str
    entity_id: str
    action: str
    payload: Optional[dict] = {}


@router.post("/publish")
def publish_event(req: EventPublishRequest):
    """Publish a new event"""
    try:
        event = publisher.publish(req.entity_type, req.entity_id, req.action, req.payload)
        return {"status": "published", "event": event}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/history")
def get_event_history(entity_type: Optional[str] = None, limit: int = 100):
    """Get event history"""
    events = publisher.get_events(entity_type, limit)
    return {"total": len(events), "events": events}


@router.get("/verify")
def verify_audit_log():
    """Verify audit log integrity"""
    is_valid = publisher.log.verify_integrity()
    return {"integrity": "valid" if is_valid else "invalid"}


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            await websocket.send_text(f"Server received: {data}")
    except WebSocketDisconnect:
        connected_clients.remove(websocket)


def notify_websockets(event: dict):
    import asyncio
    for client in connected_clients[:]:
        try:
            asyncio.get_event_loop().create_task(client.send_json(event))
        except Exception:
            connected_clients.remove(client)


publisher.subscribe(notify_websockets)
