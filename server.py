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
    
async def subscribe_messages():
    """listen for messages from other servers and broadcast them locally"""
    
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(CHANNEL)
    
    print("Subscribed to channel", CHANNEL)
    
    try:
        async for event in pubsub.listen():
            if event["type"] != "message":
                continue
            
            message = json.loads(event["data"])
            room = message.pop("room")
            
            #check
            print("recied message for room", room, ":", message)
            
            #broadcast the message to local clients
            await broadcast_local(room, message)
            
    finally:
        await pubsub.aclose()
        
@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client

    #connect to redis
    redis_client = redis.Redis(
        host="localhost", port=6379, decode_responses=True
        )
    
    #verify the connection
    try:
        await redis_client.ping()
    except Exception as e:
        print("Failed to connect to Redis:", e)
        raise e
    
    #start the subscription task
    subscribe_task = asyncio.create_task(subscribe_messages())
    yield
    
    #cleanup
    subscribe_task.cancel()
    
    try:
        await subscribe_task
    except asyncio.CancelledError:
        pass
    
    await redis_client.aclose()
    
app = FastAPI(lifespan=lifespan)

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
    
    #join room notification
    await publish_message(room, {"type": "system", "text": f"{username} joined"})
    
    await broadcast_local(room, {"type": "system", "text": f"{username} joined"})
    try:
        while True:
            text = (await ws.receive_text()).strip()
            if not text: 
                continue
            
            #check
            await publish_message(room, {
                "type": "message",
                "user": username,
                "text": text,
            })
            
    except WebSocketDisconnect:
        rooms[room].pop(username, None)
        if not rooms[room]:  
            del rooms[room]
        await broadcast_local(room, {"type": "system", "text": f"{username} left"})