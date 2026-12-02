# Yaslynn-Grayia
PythonTalk​ Chat Room Repository

PythonTalk is a realtime chat room application built with python, Websocket, Redis and FastAPI. It is designed to allow users to connect to any number of servers but communicate in the same room. Websocket is used to maintain user and the user connection to the server established by FastAPI. Redis is used on the backend to manage the communication services between servers and create a central management system for message handling. 

## Technologies

- Python/HTML
- FastAPI
- WebSocket
- Redis

  #### Python/HTML
     Python is the main language used due to it having a lot of support for Redis and WebSocket and giving us access to FastAPI. HTML was used to give a basic layout function to the application for ease of use by the user.
  #### FastAPI
     A backend web framework used for handling the client server connection.
  #### WebSocket
     The application the facilitate the real time communication and provided the TCP protocol necessary for the transmitting of message
  #### Redis
     Used to manage data for servers to access, using the pub/sub messaging and pipelining implementation

## Architecture

```mermaid
flowchart LR
A[Browser A] <-- WebSocket --> S1[App Server 1]
B[Browser B] <-- WebSocket --> S2[App Server 2]
S1 <-- Pub/Sub + state --> R[(Redis)]
S2 <-- Pub/Sub + state --> R
```

| Redis key | Type | Purpose |
| --- | --- | --- |
| `chat:rooms` | ZSET | Room index (score = creation time) |
| `chat:room:<id>` | HASH | Room metadata (`name`, `created_at`) |
| `chat:members:<id>` | HASH | `username -> conn_id` (who is online, on any server) |
| `chat:history:<id>` | LIST | Recent messages, newest first |
| `chat:messages` | channel | Pub/Sub channel carrying events for every room |
| `user:<username>` | string | Argon2 password hash (written by `auth.py`) |

## Getting started

### Prerequisites

- Python 3.10 or newer
- A running Redis server

### 1. Install

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Start Redis

Pick whichever suits your system:

```bash
# macOS (Homebrew)
brew install redis && brew services start redis

# Ubuntu / Debian
sudo apt install redis-server && sudo systemctl start redis-server

# Any system with Docker
docker run -d --name chat-redis -p 6379:6379 redis:7-alpine
```

Check it is running (expect `PONG`):

```bash
redis-cli ping
# with the Docker option: docker exec chat-redis redis-cli ping
```

### 3. Set a secret key

```bash
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
```

The key signs login tokens. **Every server instance must use the same key.** Never commit it.

### 4. Run the server

```bash
uvicorn server:app
```

Open <http://localhost:8000>, create an account, and create or join a room.

### 5. Run a second server (optional)

In another terminal, activate the environment, export the **same** `SECRET_KEY`, and give the new server its own ID and port:

```bash
SERVER_ID=server-2 uvicorn server:app --port 8001
```

Open <http://localhost:8000> and <http://localhost:8001> in two tabs, sign in as different users, and join the same room. Messages cross between servers.

## Configuration

Set via environment variables.

| Variable | Default | Purpose |
| --- | --- | --- |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection address |
| `SERVER_ID` | random 6-character ID | Name for this server. Keep it unique per server and stable across restarts (see [Limitations](#limitations)) |
| `SECRET_KEY` | none, **required** | Signs login tokens. Must be identical on every server |
| `CHAT_PASSWORD` | none | Used by `client.py` to skip the password prompt |

Built-in limits (constants in `server.py`): 2000 characters per message, 50 messages of history per room, 5 seconds before a slow client is skipped when broadcasting.

