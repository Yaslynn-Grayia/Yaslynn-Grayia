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
