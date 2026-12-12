
from uuid import uuid4, UUID

import psycopg

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from app.config import settings
from app.auth import get_current_user


router = APIRouter()


class RenameRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)


@router.post("/conversations")
async def create_conversation(
    current_user: dict = Depends(get_current_user)
):
    conversation_id = uuid4()

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:
        await conn.execute(
            """
            INSERT INTO conversations
            (id, user_id, title)
            VALUES (%s, %s, %s)
            """,
            (
                conversation_id,
                UUID(current_user["id"]),
                "New conversation"
            )
        )
        await conn.commit()

    return {
        "status": "success",
        "conversation_id": str(conversation_id),
        "title": "New conversation"
    }


@router.get("/conversations")
async def list_conversations(
    current_user: dict = Depends(get_current_user)
):
    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:
        rows = await (
            await conn.execute(
                """
                SELECT id, title, created_at, updated_at
                FROM conversations
                WHERE user_id = %s
                ORDER BY updated_at DESC
                """,
                (UUID(current_user["id"]),)
            )
        ).fetchall()

    return {
        "status": "success",
        "conversations": [
            {
                "id": str(row[0]),
                "title": row[1],
                "created_at": row[2].isoformat(),
                "updated_at": row[3].isoformat()
            }
            for row in rows
        ]
    }


@router.get("/conversations/{conversation_id}/messages")
async def get_messages(
    conversation_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        conversation_uuid = UUID(conversation_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID."
        )

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:

        conversation = await (
            await conn.execute(
                """
                SELECT id
                FROM conversations
                WHERE id = %s AND user_id = %s
                """,
                (
                    conversation_uuid,
                    UUID(current_user["id"])
                )
            )
        ).fetchone()

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        rows = await (
            await conn.execute(
                """
                SELECT id, role, content, created_at
                FROM messages
                WHERE conversation_id = %s
                ORDER BY id ASC
                """,
                (conversation_uuid,)
            )
        ).fetchall()

    return {
        "status": "success",
        "conversation_id": conversation_id,
        "messages": [
            {
                "id": row[0],
                "role": row[1],
                "content": row[2],
                "created_at": row[3].isoformat()
            }
            for row in rows
        ]
    }


@router.patch("/conversations/{conversation_id}")
async def rename_conversation(
    conversation_id: str,
    request: RenameRequest,
    current_user: dict = Depends(get_current_user)
):
    try:
        conversation_uuid = UUID(conversation_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID."
        )

    title = request.title.strip()

    if not title:
        raise HTTPException(
            status_code=400,
            detail="Conversation title cannot be empty."
        )

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:
        result = await conn.execute(
            """
            UPDATE conversations
            SET title = %s, updated_at = NOW()
            WHERE id = %s AND user_id = %s
            """,
            (
                title,
                conversation_uuid,
                UUID(current_user["id"])
            )
        )

        if result.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        await conn.commit()

    return {
        "status": "success",
        "conversation_id": conversation_id,
        "title": title
    }


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    current_user: dict = Depends(get_current_user)
):
    try:
        conversation_uuid = UUID(conversation_id)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid conversation ID."
        )

    async with await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL
    ) as conn:
        result = await conn.execute(
            """
            DELETE FROM conversations
            WHERE id = %s AND user_id = %s
            """,
            (
                conversation_uuid,
                UUID(current_user["id"])
            )
        )

        if result.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        await conn.commit()

    return {
        "status": "success",
        "message": "Conversation deleted successfully."
    }
