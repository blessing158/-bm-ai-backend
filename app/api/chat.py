
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from uuid import uuid4

from app.intelligence.router import select_provider
from app.providers.provider_a import generate_response

router = APIRouter()

# Temporary conversation storage
conversations = {}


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


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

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

    conversation_id = request.conversation_id

    if conversation_id:
        if conversation_id not in conversations:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )
    else:
        conversation_id = str(uuid4())
        conversations[conversation_id] = []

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

        history = conversations[conversation_id]

        messages = [
            {
                "role": "system",
                "content": (
                    "You are BM AI, an intelligent conversational "
                    "assistant developed by BM.DEVELOPERS. "
                    "Communicate naturally, clearly and helpfully. "
                    "Remember the conversation context provided. "
                    "Answer follow-up questions using previous messages."
                )
            }
        ]

        messages.extend(history[-20:])

        messages.append({
            "role": "user",
            "content": request.message
        })

        result = await generate_response(messages)

        history.append({
            "role": "user",
            "content": request.message
        })

        history.append({
            "role": "assistant",
            "content": result["content"]
        })

        return ChatResponse(
            brand="BM AI",
            conversation_id=conversation_id,
            selected_provider=provider,
            model=result["model"],
            message=result["content"],
            status="success"
        )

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

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="BM AI encountered an unexpected error."
)
    
