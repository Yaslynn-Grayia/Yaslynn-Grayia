# Yaslynn-Grayia
PythonTalk​ Chat Room Repository

PythonTalk is a realtime chat room application built with pythom, Websocket, Redis and FastAPI. It designed to allow user to connect to any number of server but communicate in the same room. 

[![CI]([https://github.com/<Ya>/<](https://github.com/Yaslynn-Grayia/Yaslynn-Grayia/actions/workflows/ci.yml/badge.svg)

## Architecture

```mermaid
flowchart LR
A[Browser A] <-- WebSocket --> S1 [App Server 1]
B[Browser B] <-- WebSocket --> S2 [App Server 2]
S1 <-- Pub/Sub + state --> R[(Redis)]
S2 <-- Pub/Sub + state --> R
```

-Every event (message, join, leave) is published to a per-room Redis channel.
-A server subscribes to a room's channel when its first local user joins and subscribes when the last one leaves.
-Room metadata, presence, and the last 50 messages per room live in Redis, so any server can answer any request.

|Redis key                | Type | Purpose                                | 
| ------------------------| ---- | ---------------------------------------|
| 'chat:rooms'            | ZSET | Room index (score = creation time)     |
| 'chat:room:<id>'        | HASH | Room metadata                          |
| 'chat:members:<id>'     | HASH | 'conn_id -> username' (presence)       |
| 'chat:history:<id>'     | LIST | Recent messages, newest first          |
| 'chat:ch:<id>'          | chan | Pub/Sub channel for the room           |

## Quick start (Docker)

```bash
docker compose up --build
```

## WebSocket Server

`server.py` is the real-time chat server, built with Python and FastAPI. Users connect to a room over a WebSocket, and every message sent in a room is delivered instantly to everyone else connected to that room on the same server.

### How it works

- - Each user opens one WebSocket connection to `ws://localhost:8000/ws/{room}/{username}`. The server supports any number of users and rooms at the same time. It sets no limit in the code, and the practical limit is the machine it runs on.
- The server keeps a dictionary of rooms, and each room holds the users currently connected to it. Joining a room that doesn't exist yet creates it, and a room is removed when its last user leaves.
- Connections are handled with Python's `async`/`await`, so the server handles many users at once without making one user wait for another.
- When a message arrives, the server passes it to `broadcast_local(room, message)`, which sends it to every user in that room on this server. This function is also where messages arriving from other servers (through Redis Pub/Sub) are delivered.
- The server announces when users join or leave a room.
- Empty messages are ignored. If a username is already in use in the room, the server sends an error message and closes that connection.

### Message format

Each chat message is JSON with four fields: `type` (`"message"`), `room`, `user`, and `text`. Join and leave notices use `"type": "system"`, and rejected connections receive `"type": "error"`, both with a `text` field.

```json
{"type": "message", "room": "general", "user": "grace", "text": "hi"}
```

### Setup and running

1. Create and activate a virtual environment:
   ```
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. Install the dependencies:
   ```
   pip install -r requirements.txt
   pip install requests "websockets>=14"
   ```
3. Start Redis (on macOS, install it with `brew install redis` if needed):
   ```bash
   brew services start redis
   redis-cli ping
   ```
4. Generate a secret key:
   ```bash
   export SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
   ```
   All server instances must use the same secret key. Do not commit the key.
5. Start the server (leave this terminal open):
   ```bash
   uvicorn server:app
   ```
6. In a second terminal, activate the environment and run the command line client:
 ```bash
   source .venv/bin/activate
   python client.py general alice localhost 8000
```

### Authentication

- Open `http://127.0.0.1:8000/docs` and use `POST /register` to create an account with a username and password.
- `POST /login` verifies credentials and returns a JWT that expires after 60 minutes.
- Passwords are hashed using Argon2 and stored in Redis. Duplicate usernames are rejected.
- WebSocket connections require a valid bearer token matching the username.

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

- The username check and room membership only cover users connected to the same server. Sharing them across servers requires the Redis integration.
- The terminal client currently connects to port 8000. Cross-server messaging and authentication integration still need testing.
