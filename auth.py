import asyncio
import os
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash
password_hash = PasswordHash.recommended()

SECRET_KEY = os.environ["SECRET_KEY"]
ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60

async def register_user(redis_client, username, password):
    hashed_password = password_hash.hash(password)

    return await redis_client.set(
        f"user:{username}",
        hashed_password,
        nx=True
    )
    
async def authenticate_user(redis_client, username, password):
    hashed_password = await redis_client.get(f"user:{username}")

    if not hashed_password:
        return False
        
    return await asyncio.to_thread(password_hash.verify, password, hashed_password)
    
def create_token(username):
    payload = {
        "sub": username,
        "exp": datetime.now(timezone.utc) + timedelta(
            minutes=TOKEN_EXPIRE_MINUTES
        )
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token):
    try:
        payload = jwt.decode(
            token, SECRET_KEY, algorithms=[ALGORITHM]
        )
        return payload["sub"]
    except jwt.InvalidTokenError:
        return None
