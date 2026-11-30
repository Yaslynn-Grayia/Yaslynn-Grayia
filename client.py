import asyncio
import json
import os
import sys
from getpass import getpass
from urllib.parse import quote

import requests
import websockets
from websockets.exceptions import ConnectionClosed

def slugify_room(name: str) -> str:
    """Same rule as the web page and server: "General Chat" -> "general-chat"."""
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")[:40].strip("-")


def show(data: dict):
    kind = data.get("type")
    if kind == "init":
        for old in data.get("history", []):
            print(f"{old['user']}: {old['text']}")
        print(f"* connected to server {data.get('server')} - online: {', '.join(data.get('members', []))}")
    elif kind == "system":
        print(f"* {data['text']}")
    elif kind == "error":
        print(f"! {data['text']}")
    elif kind == "message":
        print(f"{data['user']}: {data['text']}")

async def get_token(base: str, username: str, password: str):
    """Log in; if that fails, offer to create the account. Returns a token or None."""
    def post(path):
        return requests.post(f"http://{base}{path}", timeout=10,
                             json={"username": username, "password": password,})
        login = await asyncio.to_thread(post, "/login")
        if login.status_code == 200:
            return login.json()["token"]

        answer = input("Login failed. Create an account with this username and password? [y/N] ")
        if answer.strip().lower() != "y":
            return None
        reg = await asyncio.to_thread(post, "/register")
        if reg.status_code != 200:
            detail = reg.json().get("detail", "registration failed") if reg.headers.get(
                "content-type", "").startswith("application/json") else "registration failed"
            print(detail)
            return None
        login = await asyncio.to_thread(post, "/login")
        return login.json()["token"] if login.status_code == 200 else None


async def main(room: str, username: str, host: str, port: int):
    room = slugify_room(room)
    if not room:
        print("The room name needs at least one letter or number.")
        return
        
    password = os.getenv("CHAT_PASSWORD") or getpass("Password: ")
    base = f"{host}:{port}"
    try:
        token = await get_token(base, username, password)
    except requests.RequestException as e:
        print(f"Could not reach the server at {base}: {e}")
        retrun
    if not token:
        return
        

    uri = f"ws://{base}/ws/{quote(room, safe='')}/{quote(username, safe='')}"
    async with websockets.connect(
        uri, additional_headers={"Authorization": f"Bearer {token}"},
    ) as ws:

        async def receive():
            try:
                async for raw in ws:
                    show(json.loads(raw))
            except ConnectionClosed:
                pass
            code, reason = ws.close_code, ws.close_reason
            if code == 1008 and not reason:
                reason = "refused: check your login, the room name, and that this name isn't already in the room"
            print(f"Disconnected (code {code}{': ' + reason if reason else ''}).", flush=True)
            os._exit(0)

        receiver = asyncio.create_task(receive())

        loop = asyncio.get_running_loop()
        while True:
            try:
                line = await loop.run_in_executor(None, input)
            except EOFError:
                break
            line = line.strip()
            if line in ("/quit", "/exit"):
                break
            if not line:
                continue

            await ws.send(json.dumps({"type": "message", "room": room, "user": username, "text": line}))
        await ws.close()
        await receiver

    
if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Usage: python client.py <room> <username> [host] [port]")
    room, username = sys.argv[1], sys.argv[2]
    host = sys.argv[3] if len(sys.argv) > 3 else "localhost"
    port = int(sys.argv[4]) if len(sys.argv) . 4 else 8000
    
    try:
        asyncio.run(main(room, username, host, port))
    except KeyboardInterrupt:
        pass
