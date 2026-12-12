
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from typing import Optional
from uuid import uuid4, UUID
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from app.config import settings
from app.auth import get_current_user
from app.intelligence.router import select_provider
from app.providers.provider_a import generate_response

router = APIRouter()

DAILY_QUESTION_LIMIT = 10
SOUTH_AFRICA = ZoneInfo("Africa/Johannesburg")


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


class UsageResponse(BaseModel):
    daily_limit: int
    questions_used: int
    questions_remaining: int
    limit_reached: bool
    reset_at: str
    unlimited: bool = False


def get_day_boundaries():
    now = datetime.now(SOUTH_AFRICA)

    day_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0
    )

    next_day = day_start + timedelta(days=1)

    return day_start, next_day


async def count_daily_questions(conn, user_id):
    day_start, next_day = get_day_boundaries()

    result = await (
        await conn.execute(
            """
            SELECT COUNT(*)
            FROM messages m
            JOIN conversations c
            ON c.id = m.conversation_id
            WHERE c.user_id = %s
            AND m.role = 'user'
            AND m.created_at >= %s
            AND m.created_at < %s
            """,
            (
                user_id,
                day_start,
                next_day
            )
        )
    ).fetchone()

    return result[0], next_day


@router.get("/usage", response_model=UsageResponse)
async def get_usage(
    current_user: dict = Depends(get_current_user)
):
    try:
        user_id = UUID(current_user["id"])
        is_master = bool(
            current_user.get("is_master", False)
        )

        async with await psycopg.AsyncConnection.connect(
            settings.DATABASE_URL
        ) as conn:

            questions_used, next_day = (
                await count_daily_questions(conn, user_id)
            )

        if is_master:
            return UsageResponse(
                daily_limit=DAILY_QUESTION_LIMIT,
                questions_used=questions_used,
                questions_remaining=-1,
                limit_reached=False,
                reset_at=next_day.isoformat(),
                unlimited=True
            )

        remaining = max(
            0,
            DAILY_QUESTION_LIMIT - questions_used
        )

        return UsageResponse(
            daily_limit=DAILY_QUESTION_LIMIT,
            questions_used=questions_used,
            questions_remaining=remaining,
            limit_reached=remaining == 0,
            reset_at=next_day.isoformat(),
            unlimited=False
        )

    except HTTPException:
        raise

    except (ValueError, KeyError):
        raise HTTPException(
            status_code=401,
            detail="Invalid user account."
        )

    except psycopg.Error:
        raise HTTPException(
            status_code=503,
            detail="BM AI database operation failed."
        )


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

        user_id = UUID(current_user["id"])
        is_master = bool(
            current_user.get("is_master", False)
        )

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

            # Lock the account row to prevent simultaneous
            # requests from bypassing the daily limit.
            locked_user = await (
                await conn.execute(
                    """
                    SELECT id
                    FROM users
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (user_id,)
                )
            ).fetchone()

            if not locked_user:
                raise HTTPException(
                    status_code=401,
                    detail="User account not found."
                )

            questions_used, next_day = (
                await count_daily_questions(conn, user_id)
            )

            # Master Account has unlimited access.
            # Ordinary accounts remain limited to 10.
            if (
                not is_master
                and questions_used >= DAILY_QUESTION_LIMIT
            ):
                raise HTTPException(
                    status_code=429,
                    detail=(
                        "You have reached your daily limit "
                        "of 10 questions. Please try again "
                        "tomorrow."
                    )
                )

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
                        user_id,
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
                            user_id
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
                        user_id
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
                    user_id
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
    
