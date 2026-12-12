
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.intelligence.router import select_provider
from app.providers.provider_a import generate_response

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    mode: str = "auto"
    preferred_provider: Optional[str] = None


class ChatResponse(BaseModel):
    brand: str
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
            raise ValueError("This provider is not integrated yet.")

        result = await generate_response([
            {
                "role": "system",
                "content": (
                    "You are BM AI, an intelligent conversational "
                    "assistant developed by BM.DEVELOPERS. "
                    "Communicate naturally, clearly and helpfully. "
                    "Maintain context within the conversation provided."
                )
            },
            {
                "role": "user",
                "content": request.message
            }
        ])

        return ChatResponse(
            brand="BM AI",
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
    
