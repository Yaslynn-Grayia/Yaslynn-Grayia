import asyncio
import json
import os
import sys
from getpass import getpass

import requests
import websockets
from websockets.exceptions import ConnectionClosed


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


async def main(room: str, username: str, port: int):
    password = getpass("Password: ")
    response = requests.post(
        f"http://localhost:{port}/login",
        json={"username": username, "password": password},
    )

    if response.status_code != 200:
        print("Invalid username or password")
        return

    token = response.json()["token"]
    uri = f"ws://localhost:{port}/ws/{room}/{username}"
    async with websockets.connect(
        uri,
        additional_headers={"Authorization": f"Bearer {token}"},
    ) as ws:

        async def receive():
            try:
                async for raw in ws:
                    show(json.loads(raw))
            except ConnectionClosed:
                pass
            print("Disconnected.")
            os._exit(0)

        asyncio.create_task(receive())

        loop = asyncio.get_running_loop()
        while True:
            line = await loop.run_in_executor(None, input)
            await ws.send(line)


if __name__ == "__main__":
    room = sys.argv[1]
    username = sys.argv[2]
    host = sys.argv[3]
    port = int(sys.argv[4])
    
    try:
        asyncio.run(main(room, username, host, port))
    except KeyboardInterrupt:
        pass