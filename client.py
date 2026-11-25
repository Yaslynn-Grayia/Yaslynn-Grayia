import asyncio
import json
import os
import sys

import websockets
from websockets.exceptions import ConnectionClosed


async def main(room: str, username: str, host: str, port: int):
    uri = f"ws://{host}:{port}/ws/{room}/{username}"
    
    print(f"Connecting to {uri}...")
    
    async with websockets.connect(uri) as ws:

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
    host = sys.argv[3]
    port = int(sys.argv[4])
    
    try:
        asyncio.run(main(room, username, host, port))
    except KeyboardInterrupt:
        pass