import json
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

app = FastAPI()

rooms: dict[str, set[WebSocket]] = {}

async def broadcast_local(room: str, message: dict):
    """Send a message to everyone in this room on this server."""
    for ws in list(rooms.get(room, [])):
        try:
            await ws.send_text(json.dumps(message))
        except Exception:
            rooms[room].discard(ws)


@app.websocket("/ws/{room}/{username}")
async def chat(ws: WebSocket, room: str, username: str):
    await ws.accept()
    rooms.setdefault(room, set()).add(ws)
    await broadcast_local(room, {"type": "system", "text": f"{username} joined"})
    try:
        while True:
            text = await ws.receive_text()
            await broadcast_local(room, {
                "type": "message",
                "room": room,
                "user": username,
                "text": text,
            })
    except WebSocketDisconnect:
        rooms[room].discard(ws)
        await broadcast_local(room, {"type": "system", "text": f"{username} left"})