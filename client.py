import asyncio
import json
import os
import sys
import requests
from getpass import getpass
import websockets
from websockets.exceptions import ConnectionClosed


async def main(room: str, username: str):
    password = getpass("Password: ")  
    response = requests.post(
        "http://localhost:8000/login",
        json={"username": username, "password": password}
    )

    if response.status_code != 200:
        print("Invalid username or password")
        return

    token = response.json()["token"] 
    uri = f"ws://localhost:8000/ws/{room}/{username}"
    async with websockets.connect(
        uri,
        additional_headers={"Authorization": f"Bearer {token}"}
    ) as ws:
        async def receive():
            try:
                
                async for raw in ws:
                    data = json.loads(raw)
                    if data["type"] == "system":
                        print(f"* {data['text']}")
                    elif data["type"] == "error":
                        print(f"! {data['text']}")
                    else:
                        print(f"{data['user']}: {data['text']}")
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
    try:
        asyncio.run(main(room, username))
    except KeyboardInterrupt:
        pass