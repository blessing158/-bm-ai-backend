
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import psycopg

from fastapi import APIRouter, HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, EmailStr
from pwdlib import PasswordHash

from app.config import settings


router = APIRouter(prefix="/auth", tags=["Authentication"])

password_hash = PasswordHash.recommended()

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login"
)

ALGORITHM = "HS256"
TOKEN_EXPIRE_MINUTES = 60


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def is_master_account(user_id: str) -> bool:
    master_id = os.getenv("MASTER_ACCOUNT_ID", "").strip()

    if not master_id:
        return False

    return user_id.strip().lower() == master_id.lower()


def create_access_token(user_id: str):
    expires = datetime.now(timezone.utc) + timedelta(
        minutes=TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": user_id,
        "exp": expires
    }

    return jwt.encode(
        payload,
        settings.SECRET_KEY,
        algorithm=ALGORITHM
    )


async def get_current_user(
    token: str = Depends(oauth2_scheme)
):
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")

        if not user_id:
            raise HTTPException(
                status_code=401,
                detail="Invalid authentication token."
            )

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token."
        )

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:

        user = await (
            await conn.execute(
                """
                SELECT id, email
                FROM users
                WHERE id = %s
                """,
                (user_id,)
            )
        ).fetchone()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User account not found."
        )

    actual_user_id = str(user[0])

    return {
        "id": actual_user_id,
        "email": user[1],
        "is_master": is_master_account(actual_user_id)
    }


@router.post("/register")
async def register(request: RegisterRequest):

    email = request.email.strip().lower()

    if len(request.password) < 8:
        raise HTTPException(
            status_code=400,
            detail="Password must contain at least 8 characters."
        )

    if len(request.password) > 128:
        raise HTTPException(
            status_code=400,
            detail="Password is too long."
        )

    hashed_password = password_hash.hash(
        request.password
    )

    user_id = uuid4()

    try:
        async with await psycopg.AsyncConnection.connect(
            settings.DATABASE_URL
        ) as conn:

            await conn.execute(
                """
                INSERT INTO users
                (id, email, password_hash)
                VALUES (%s, %s, %s)
                """,
                (
                    user_id,
                    email,
                    hashed_password
                )
            )

            await conn.commit()

    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            status_code=409,
            detail="An account with this email already exists."
        )

    token = create_access_token(str(user_id))

    return {
        "status": "success",
        "user_id": str(user_id),
        "email": email,
        "access_token": token,
        "token_type": "bearer"
    }


@router.post("/login")
async def login(request: LoginRequest):

    email = request.email.strip().lower()

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:

        user = await (
            await conn.execute(
                """
                SELECT id, email, password_hash
                FROM users
                WHERE email = %s
                """,
                (email,)
            )
        ).fetchone()

    if not user or not password_hash.verify(
        request.password,
        user[2]
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password."
        )

    token = create_access_token(str(user[0]))

    return {
        "status": "success",
        "user_id": str(user[0]),
        "email": user[1],
        "access_token": token,
        "token_type": "bearer"
    }
    
