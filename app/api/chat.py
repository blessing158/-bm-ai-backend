
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from app.intelligence.router import (
    select_provider,
    get_available_providers
)

router = APIRouter()


class ChatRequest(BaseModel):
    message: str
    mode: str = "auto"
    preferred_provider: Optional[str] = None


class ChatResponse(BaseModel):
    brand: str
    selected_provider: str
    message: str
    status: str


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):

    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    if request.mode not in ["auto", "manual"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid routing mode"
        )

    try:
        provider = select_provider(
            message=request.message,
            mode=request.mode,
            preferred_provider=request.preferred_provider
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    providers = get_available_providers()

    if not providers[provider]["enabled"]:
        raise HTTPException(
            status_code=503,
            detail="AI provider is not connected yet."
        )

    return ChatResponse(
        brand="BM AI",
        selected_provider=provider,
        message="Provider connection is ready.",
        status="ready"
)
  
