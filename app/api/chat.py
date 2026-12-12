
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from uuid import uuid4, UUID

import psycopg
import json

from app.config import settings
from app.auth import get_current_user
from app.intelligence.router import select_provider
from app.providers.provider_a import generate_response

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[str] = None
    mode: str = "auto"
    preferred_provider: Optional[str] = None


class ChatResponse(BaseModel):
    brand: str
    conversation_id: str
    selected_provider: str
    model: str
    message: str
    status: str


async def generate_conversation_title(history, user_message):

    title_messages = [
        {
            "role": "system",
            "content": (
                "Create a concise, descriptive title for this "
                "conversation. Identify its main topic or goal. "
                "Return ONLY the title, without quotation marks, "
                "explanations or punctuation at the end. "
                "Use no more than 8 words."
            )
        }
    ]

    title_messages.extend(history[-10:])

    title_messages.append({
        "role": "user",
        "content": user_message
    })

    try:
        result = await generate_response(title_messages)

        title = result.get("content", "").strip()
        title = title.strip('"').strip("'")

        if not title:
            return "New conversation"

        return title[:100]

    except Exception:
        return "New conversation"


@router.post("/chat", response_model=ChatResponse)
async def chat(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    if len(request.message) > 12000:
        raise HTTPException(
            status_code=400,
            detail="Message is too long."
        )

    if request.mode not in ["auto", "manual"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid routing mode."
        )

    try:
        provider = select_provider(
            message=request.message,
            mode=request.mode,
            preferred_provider=request.preferred_provider
        )

        if provider != "provider_a":
            raise ValueError(
                "This provider is not integrated yet."
            )

        if request.conversation_id:
            try:
                conversation_id = UUID(
                    request.conversation_id
                )
            except ValueError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid conversation ID."
                )
        else:
            conversation_id = uuid4()

        async with await psycopg.AsyncConnection.connect(
            settings.DATABASE_URL
        ) as conn:

            is_new = not bool(request.conversation_id)

            if is_new:
                await conn.execute(
                    """
                    INSERT INTO conversations
                    (id, user_id, title)
                    VALUES (%s, %s, %s)
                    """,
                    (
                        conversation_id,
                        UUID(current_user["id"]),
                        "Generating title..."
                    )
                )

            else:
                existing = await (
                    await conn.execute(
                        """
                        SELECT id
                        FROM conversations
                        WHERE id = %s
                        AND user_id = %s
                        """,
                        (
                            conversation_id,
                            UUID(current_user["id"])
                        )
                    )
                ).fetchone()

                if not existing:
                    raise HTTPException(
                        status_code=404,
                        detail="Conversation not found."
                    )

            rows = await (
                await conn.execute(
                    """
                    SELECT role, content
                    FROM messages
                    WHERE conversation_id = %s
                    ORDER BY id DESC
                    LIMIT 20
                    """,
                    (conversation_id,)
                )
            ).fetchall()

            history = [
                {
                    "role": row[0],
                    "content": row[1]
                }
                for row in reversed(rows)
            ]

            messages = [
                {
                    "role": "system",
                    "content": (
                        "You are BM AI, an intelligent "
                        "conversational assistant developed "
                        "by BM.DEVELOPERS. Communicate "
                        "naturally, clearly and helpfully. "
                        "Remember the conversation context "
                        "provided. Answer follow-up questions "
                        "using previous messages."
                    )
                }
            ]

            messages.extend(history)

            messages.append({
                "role": "user",
                "content": request.message
            })

            result = await generate_response(messages)

            await conn.execute(
                """
                INSERT INTO messages
                (conversation_id, role, content)
                VALUES (%s, %s, %s), (%s, %s, %s)
                """,
                (
                    conversation_id,
                    "user",
                    request.message,
                    conversation_id,
                    "assistant",
                    result["content"]
                )
            )

            if is_new:
                title = await generate_conversation_title(
                    history,
                    request.message
                )

                await conn.execute(
                    """
                    UPDATE conversations
                    SET title = %s
                    WHERE id = %s
                    AND user_id = %s
                    """,
                    (
                        title,
                        conversation_id,
                        UUID(current_user["id"])
                    )
                )

            await conn.execute(
                """
                UPDATE conversations
                SET updated_at = NOW()
                WHERE id = %s
                AND user_id = %s
                """,
                (
                    conversation_id,
                    UUID(current_user["id"])
                )
            )

            await conn.commit()

        return ChatResponse(
            brand="BM AI",
            conversation_id=str(conversation_id),
            selected_provider=provider,
            model=result["model"],
            message=result["content"],
            status="success"
        )

    except HTTPException:
        raise

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except RuntimeError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        )

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="BM AI database operation failed."
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="BM AI encountered an unexpected error."
)
