# Yaslynn-Grayia
PythonTalk​ Chat Room Repository

PythonTalk is a realtime chat room application built with python, Websocket, Redis and FastAPI. It designed to allow user to connect to any number of server but communicate in the same room. 

[![CI]([https://github.com/<Ya>/<](https://github.com/Yaslynn-Grayia/Yaslynn-Grayia/actions/workflows/ci.yml/badge.svg)

## Architecture

```mermaid
flowchart LR
A[Browser A] <-- WebSocket --> S1[App Server 1]
B[Browser B] <-- WebSocket --> S2[App Server 2]
S1 <-- Pub/Sub + state --> R[(Redis)]
S2 <-- Pub/Sub + state --> R
```

-Every event (message, join, leave) is published to a per-room Redis channel.
-A server subscribes to a room's channel when its first local user joins and subscribes when the last one leaves.
-Room metadata, presence, and the last 50 messages per room live in Redis, so any server can answer any request.

|Redis key | Type | Purpose | 
| ---| ---| ---|
| `chat:rooms` | ZSET | Room index (score = creation time) |
| `chat:room:<id>` | HASH | Room metadata |
| `chat:members:<id>` | HASH | 'username ->conn_id (who is online, on any server) |
| `chat:history:<id>` | LIST | Recent messages, newest first |
| `chat:messages` | channel | Pub/Sub channel carryin events for every room |
| `user:<username>' | string | Argon2 password hash (written by `auth.py`) |

## Quick start (Docker)

```bash
export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
docker compose up --build
```

Open <http://localhost:8000> and <http://localhost:8001> in two browser tabs. Both servers must receive the same `SECRET_KEY`, so it is passed to each one in `docker-compose.yml`.

## WebSocket Server

`server.py` is the real-time chat server, built with Python and FastAPI. Users connect to a room over a WebSocket, and every message sent in a room is delivered instantly to everyone else connected to that room on the same server.

### How it works

- Each user opens one WebSocket connection to `ws://localhost:8000/ws/{room}/{username}`. The server supports any number of users and rooms at the same time. It sets no limit in the code, and the practical limit is the machine it runs on.
- Joining a room that doesn't exist yet creates it. Room names use lowercase letters, numbers and hyphens (the web page and client turn `General Chat` into `general-chat`). Rooms stay in Redis after everyone has left. 
- Each server keeps a dictionary of rooms, and each room holds the users currently connected to it. 
- Connections are handled with Python's async/await, so the server handles many users at once without making one user wait for another.
- When a message arrives, the server passes it to `broadcast_local(room, message)`, which sends it to every user in that room on this server. This function is also where messages arriving from other servers (through Redis Pub/Sub) are delivered.
- The server announces when users join or leave a room.
- Empty messages are ignored. If a username is already in use in the room, the server sends an error message and closes that connection.

### Message format

Each chat message is JSON with four fields: `type` (`"message"`), `room`, `user`, and `text`. Join and leave notices use `"type": "system"`, and rejected connections receive `"type": "error"`, both with a `text` field.

```json
{"type": "message", "room": "general", "user": "grace", "text": "hi"}
```

Other message types from the server:
- `"type": "system"` for join and leave notices, with `text` and a `members` list.
- `"type": "error"` for rejected connections and messages, with `text`.
- `"type": "init"` sent once on joining, with `room`, `name`, `server`, `history` and `members`.

Clients can send that JSON(`room` and `user` are optional, but if they are included they must match the connection or the server will rely with an error) or plain text. Sending `{"type": "ping"}` returns `{"type": "pong"}`.

### Setup and running

1. Go to the project folder, which contains `server.py`, `auth.py`, `index.html` and `requirements.txt`:

```bash
   cd path/to/your/project
```
2. Create and activate a virtual environment:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Install the dependencies:
   ```
   pip install -r requirements.txt
   pip install requests "websockets>=14"
   ```
4. Install and Start Redis (on macOS, install it with `brew install redis` if needed):
   
   **macOS (Homebrew):**
   ```bash
   brew install redis
   brew services start redis
   ```
   **Ubuntu or Debian:**
   ```bash
   sudo apt install redis-server
   sudo systemctl start redis-server
   ```
   **Any system with Docker:**
   ```bash
   docker run -d --name chat-redis -p 6379:6379 redis:7-alpine
   ```
   **Windows:** use the Docker command above, or install WSL and follow the Ubuntu steps.
   Then check that it's running. You should see `PONG`:

   ```bash
   redis-cli ping
   ```
   With the Docker option, `redis-cli` may not be installed on your machine. Run `docker exec chat-redis redis-cli ping` instead.
   
6. Generate a secret key:
   ```bash
   export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
   ```
   All server instances must use the same secret key. Do not commit the key.

7. Start the server (leave this terminal open):
   ```bash
   uvicorn server:app
   ```
8. Open <http://localhost:8000> in a browser to use the webpage, or in a second terminal run the terminal client:
 ```bash
   source .venv/bin/activate
   python client.py general alice localhost 8000
```
To run a second server, open another terminal, activate the environment, export the same `SECRET_KEY`, and start it on another port with it's own ID:

```bash
SERVER_ID=server-2 uvicorn server:app --port 8001
```

### Configuration

|Variable | Default | Purpose |
| --- | --- | --- |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection address |
| `SERVER_ID` | random | Name for this server. Keep it strong and unique per server |
| `SECRET_KEY` | none, required | Signs login tokens. Must be the same on every server |

### Authentication

- Open <http://127.0.0.1:8000/docs> and use `POST /register` to create an account with a username and password. The webpage and terminal client can also create accounts.
- `POST /login` verifies credentials and returns a JWT that expires after 60 minutes.
- Passwords are hashed using Argon2 and stored in Redis. Duplicate usernames are rejected.
- WebSocket connections require a valid bearer token matching the username. The terminal client sends it in an `Authorization` header. Browsers cannot set headers on a Websocket, so the web page sends it as a `?token=` parameter instead.
- The room endpoints (`/api/rooms`) need the same token.

### Test client

`client.py` is a terminal client for trying the server without a browser. Open a separate terminal for each user (with the virtual environment activated) and run one command in each, using any room name and a registered username. You can connect as many users as you like:

```
python client.py general grace
python client.py general ayslynn
python client.py general trayia
python client.py general yasemin
```

Enter your account password when prompted. The client logs in and automatically sends the authentication token when connecting to the chat.

The first argument is the room name and the second is the username. Users with the same room name can see each other's messages, and users in different rooms cannot. Usernames must be unique within a room. Type a message and press Enter to send it. Press Ctrl+C to quit.

### Current limitations

-Redis Pub/Sub does not store messages. A server that loses its Redis connection misses anything sent in that window, although it reconnects on its own.
-If a server crashes, its users stay listed as online and their usernames stay locked until that server restarts with the same `SERVER_ID`.
- The username check and room membership only cover users connected to the same server. Sharing them across servers requires the Redis integration.
- The terminal client currently connects to port 8000. Cross-server messaging and authentication integration still need testing.
