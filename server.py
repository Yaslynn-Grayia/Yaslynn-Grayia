import json
import asyncio
from contextlib import asynccontextmanager

import redis.asyncio as redis
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from fastapi import HTTPException
from auth import register_user, authenticate_user, create_token, verify_token
#shared redis client for all connections
redis_client = None

rooms: dict[str, dict[str, WebSocket]] = {}

CHANNEL = "chat:messages"
app = FastAPI()

redis_client = redis.Redis(
    host="localhost",
    port=6379,
    decode_responses=True
)
class UserCredentials(BaseModel):
    username: str
    password: str
@app.post("/register")
async def register(credentials: UserCredentials):
    created = await register_user(
        redis_client,
        credentials.username,
        credentials.password
    )

    if not created:
        raise HTTPException(
            status_code=400,
            detail="Username already exists"
        )

    return {"message": "Registration successful"}
@app.post("/login")
async def login(credentials: UserCredentials):
    valid = await authenticate_user(
        redis_client,
        credentials.username,
        credentials.password
    )

    if not valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password"
        )

    return {"token": create_token(credentials.username)}
async def broadcast_local(room: str, message: dict):
    """Send a message to everyone in this room on this server."""
    for name, ws in list(rooms.get(room, {}).items()):
        try:
            await ws.send_text(json.dumps(message))
        except Exception:
            rooms[room].pop(name, None)


@app.websocket("/ws/{room}/{username}")
async def chat(ws: WebSocket, room: str, username: str):
    await ws.accept()
    token = ws.headers.get("Authorization", "").removeprefix("Bearer ")

    if verify_token(token) != username:
        await ws.close(code=1008)
        return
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