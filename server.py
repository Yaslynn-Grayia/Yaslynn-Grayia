import json
import asyncio
import contextlib
import logging
import os
import re
import secrets
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import redis.asyncio as redis
from redis.exceptions import RedisError
from fastapi import Depends, FastAPI, Header, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
 
from auth import register_user, authenticate_user, create_token, verify_token
#shared redis client for all connections

log = logging.getLogger("chat")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

#=====================================================================================
# CONFIG
#=====================================================================================
# settings for running two or more servers side by side
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
# Every server is given it's own SERVER_ID and kept stable across restarts.
SERVER_ID = os.getenv("SERVER_ID") or uuid.uuid4().hex[ :6]
HISTORY_LIMIT = 50   # messages replayed to someone who joins 
MAX_MESSAGE_LEN = 2000
SEND_TIMEOUT = 5.0   # seconds before a slow client is skipped 
ROOM_RE = re.compile(r"^[a-z0-9][a-z0)-9-]{0,39}$") # room codes are slugs, e.g. "general"

CHANNEL = "chat:messages"

# Redis keys for state that every server must be able to see
ROOMS_INDEX = "chat:rooms"                            # ZSET room index
def room_key(room): return f"chat:room:{room}"        # HASH room metadata
def members_key(room): return f"chat:members:{room}"  # HASH username -> conn_id (who is online, all servers)
def history_key(room): return f"chat:history:{room}"  # LIST recent messages, newest first

# Shared redis client for all connections
# (host/port now come from REDIS_URL so Docker can point both servers at one Redis)
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

# Sockets connected to THIS server only: room -> username
rooms: dict[str, dict[str, WebSocket]] = {}

# The dedicated Pub/Sub connection and the task that reads from it
pubsub = None
listener_task: asyncio.Task | None = None

#====================================================================================
# REDIS PUB/SUB BACKEND
#====================================================================================
async def broadcast_local(room: str, message: dict):
    """Send a message to everyone in this room on this server."""
    data = json.dumps(message)
    sockets = list(rooms.get(room, {}).values())
    if not sockets:
        return

    async def send(ws: WebSocket):
        with contextlib.suppress(Exception):  # a dead socket cleans itself up in its own task
            await asyncio.wait_for(ws.send_text(data), SEND_TIMEOUT)

    await asyncio.gather(*(send(ws) for ws in sockets))

def build_event(type_: str, room: str, user: str, text: str, **extra) -> dict:
    """Your message shape (type/room/user/text) plus id, ts and the server it came from."""
    return {"id": uuid.uuid4().hex, "type": type_, "room": room, "user": user,
            "text": text, "ts": time.time(), "origin": SERVER_ID, **extra}

async def publish(room: str, message: dict):
    """Publish to Redis. EVERY server, this one included, receives it from the listener
    below and calls broadcast_local, so local and remote clients take the same path."""
    async with redis_client.pipeline(transaction=False) as pipe:
        if message["type"] == "message":  # keep chat messages (not join/leave notices) as history
            pipe.lpush(history_key(room), json.dumps(message))
            pipe.ltrim(history_key(room), 0, HISTORY_LIMIT - 1)
        pipe.publish(CHANNEL, json.dumps({"room": room, "message": message}))
        await pipe.execute()

async def listen_for_messages():
    """Runs for the life of the server: Redis -> broadcast_local -> local sockets."""
    while True:
        try:
            msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if msg is None:
                continue
            try:
                payload = json.loads(msg["data"])
                room, message = payload["room"], payload["message"]
            except (ValueError, KeyError, TypeError):
                log.warning("Ignoring malformed Pub/Sub payload")
                continue
            await broadcast_local(room, message)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Pub/Sub listener error; reconnecting")
            await resubscribe()


async def resubscribe():
    global pubsub
    while True:
        await asyncio.sleep(1)
        try:
            with contextlib.suppress(Exception):
                await pubsub.aclose()
            pubsub = redis_client.pubsub()
            await pubsub.subscribe(CHANNEL)
            log.info("Pub/Sub reconnected")
            return
        except Exception:
            log.warning("Reconnect failed, retrying...")


async def purge_stale_members():
    """After a crash this server's users would stay 'online' (and their names locked).
    On startup, remove entries that belong to this SERVER_ID."""
    prefix = f"{SERVER_ID}:"
    for room in await redis_client.zrange(ROOMS_INDEX, 0, -1):
        for user, conn_id in (await redis_client.hgetall(members_key(room))).items():
            if conn_id.startswith(prefix):
                await redis_client.hdel(members_key(room), user)


async def get_members(room: str) -> list[str]:
    return sorted(await redis_client.hkeys(members_key(room)))


async def get_history(room: str) -> list[dict]:
    raw = await redis_client.lrange(history_key(room), 0, -1)
    return [json.loads(r) for r in reversed(raw)]

async def ensure_room(room: str):
    """Joining a room that doesn't exist yet creates it."""
    #HSETNX is atomic: if two servers race to create the room, exactly one wins.
    if await redis_client.hsetnx(room_key(room), "name", room):
        now = time.time()
        await redis_client.hset(room_key(room), "created_at", now)
        await redis_client.zadd(ROOMS_INDEX, {room: now})

# start/stop the Pub/Sub listener with the app
@asynccontextmanager
async def lifespan(_: FastAPI):
    global pubsub, listener_task
    await redis_client.ping()
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(CHANNEL)
    await purge_stale_members()
    listener_task = asyncio.create_task(listen_for_messages())
    log.info("Server %s started, Redis OK", SERVER_ID)
    yield
    listener_task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await listener_task
    with contextlib.suppress(Exception):
        await pubsub.aclose()
    await redis_client.aclose()
    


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

app = FastAPI(lifespan=lifespan)

#==========================================================================
# AUTH ENDPOINTS
#==========================================================================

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

#=====================================================================
# ROOM ENDPOINTS
#=====================================================================
async def require_user(authorization: str = Header(default="")) -> str:
    user = verify_token(authorization.removedprefix("Bearer "))
    if not user:
        raise HTTPException(401, "Invalid or missing token")
    return user

class RoomCreate(BaseModel):
    name: str = Field(min_length=1, max_length=40)

def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:32].strip("-")
    return slug or "room"

@app.get("/")
async def index():
    return FileResponse(Path(__file__).parent / "index.html")

@app.post("/api/rooms", status_code=201)
async def create_room(body: RoomCreate, user: str = Depends(require_user)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Room name cannot be blank")
    base = slugify(name) # "General Chat" -> "general-chat"; this is the room code
    room_id = base
    for _ in range(5):
        if await redis_client.hsetnx(room_key(room_id), "name", name): # atomic claim
            break
        room_id = f"{base}-{secrets.token_hex(2)}" # name taken: "general-3fa9"
    else:
        raise HTTPException(409, "Could not allocate a room id, try again")
    now = time.time()
    await redis_client.hset(room_key(room_id), "created at", now)
    await redis_client.zadd(ROOMS_INDEX, {room_id: now})
    return {"id": room_id, "name": name}

@app.get("/api/rooms")
async def list_rooms(_user: str = Depends(require_user)):
    ids = await redis_client.zrevrange(ROOMS_INDEX, 0, 49)
    async with redis_client.pipeline(transaction=False) as pipe:
        for r in ids:
            pipe.hget(room_key(r), "name")
            pipe.hlen(members_key(r))
        res = await pipe.execute()
    return [
        {"id": r, "name": res[i * 2], "online": res[i * 2 +1]}
        for i, r in enumerate(ids)
        if res[i * 2] is not None
    ]
    
@app.get("/api/rooms/{room_id}")
async def get_room(room_id: str, _user: str = Depends(require_user)):
    if not ROOM_RE.match(room_id) or not await redis_client.exists(room_key(room_id)):
        raise HTTPException(404, "Room not found")
    return {"id": room_id, "name": await redis_client.hget(room_key(room_id), "name"),
            "members": await get_members(room_id)}

#======================================================================================
# WEBSOCKET ENDPOINT
#======================================================================================
@app.websocket("/ws/{room}/{username}")
async def chat(ws: WebSocket, room: str, username: str):
    await ws.accept()
    token = ws.headers.get("Authorization", "").removeprefix("Bearer ") or ws.query_params.get("token", "")

    if verify_token(token) != username:
        await ws.close(code=1008)
        return
    if not ROOM_RE.match(room):
        await ws.close(code=1008, reason="Invalid room code")
        return

    await ensure_room(room)

    conn_id = f"{SERVER_ID}:{uuid.uuid4().hex[:8]}"
    if not await redis_client.hsetnx(members_key(room), username, conn_id):
        await ws.send_text(json.dumps({
            "type": "error",
            "text": f"Username '{username}' is already taken in this room",
        }))
        await ws.close(code=1008)
        return

    rooms.setdefault(room, {})[username] = ws
    try:
        await ws.send_json({
            "type": "init", "room": room,
            "name": await redis_client.hget(room_key(room), "name"),
            "server": SERVER_ID,
            "history": await get_history(room),
            "members": await get_members(room),
        })
        await publish(room, build_event("system", room, username, f"{username} joined",
                                        members=await get_members(room)))
        while True:
            raw = (await ws.receive_text()).strip()
            if not raw:
                continue

            try:
                data = json.loads(raw)
            except ValueError:
                data = None

            if isinstance(data, dict):
                kind = data.get("type")
                if kind == "ping":
                    await ws.send_json({"type": "pong"})
                    continue
                if kind != "message":
                    continue
                if data.get("room", room) != room or data.get("user", username) != username:
                    await ws.send_json({"type": "error",
                                        "text": "room/user do not match this connection"})
                    continue
                text = str(data.get("text", "")).strip()
            else:
                text = raw

            text = text[:MAX_MESSAGE_LEN]
            if not text:
                continue

            try:
                await publish(room, build_event("message", room, username, text))
            except RedisError:
                await ws.send_json({"type": "error", "text": "Message not delivered, please retry"})
    except WebSocketDisconnect:
        pass
    finally:
        rooms.get(room, {}).pop(username, None)
        if room in rooms and not rooms[room]:
            del rooms[room]
        with contextlib.suppress(Exception):
            if await redis_client.hget(members_key(room), username) == conn_id:
                await redis_client.hdel(members_key(room), username)
        with contextlib.suppress(Exception):
            await publish(room, build_event("system", room, username, f"{username} left",
                                            members=await get_members(room)))