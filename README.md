# Yaslynn-Grayia
Slither Chat Room Repository

#Redis chat

A Websocket chat server with separate rooms that can be joined by users. Each room scales horizontally. An infinite number of app servers can run side by side; Slither Redis Pub/Sub carries messages between them so a user on server 1 and a user on server 2 can chat in the same room.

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
