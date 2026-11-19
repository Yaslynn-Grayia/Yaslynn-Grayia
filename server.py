import json
import asyncio
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

#shared redis client for all connections
redis_client = None

#local connections for this server instance
rooms: dict[str, dict[str, WebSocket]] = {}

CHANNEL = "chat:messages"

async def broadcast_local(room: str, message: dict):
    """Send a message to everyone in this room on this server."""
    for name, ws in list(rooms.get(room, {}).items()):
        try:
            await ws.send_text(json.dumps(message))
        except Exception:
            rooms[room].pop(name, None)
            
async def publish_message(room: str, message: dict):
    """Publish a message so every server get it"""
    message["room"] = room
    
    await redis_client.publish(
        CHANNEL, json.dumps(message)
    )
    


@app.websocket("/ws/{room}/{username}")
async def chat(ws: WebSocket, room: str, username: str):
    await ws.accept()

    if username in rooms.get(room, {}):
        await ws.send_text(json.dumps({
            "type": "error",
            "text": f"Username '{username}' is already taken in this room",
        }))
        await ws.close(code=1008)
        return

    rooms.setdefault(room, {})[username] = ws
    await broadcast_local(room, {"type": "system", "text": f"{username} joined"})
    try:
        while True:
            text = (await ws.receive_text()).strip()
            if not text: 
                continue
            await broadcast_local(room, {
                "type": "message",
                "room": room,
                "user": username,
                "text": text,
            })
    except WebSocketDisconnect:
        rooms[room].pop(username, None)
        if not rooms[room]:  
            del rooms[room]
        await broadcast_local(room, {"type": "system", "text": f"{username} left"})