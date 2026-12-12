
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.chat import router as chat_router
from app.config import settings
from app.database import init_db
from app.auth import router as auth_router
from app.api.conversations import router as conversations_router


app = FastAPI(
    title=settings.APP_NAME,
    description="BM.DEVELOPERS Artificial Intelligence API",
    version=settings.APP_VERSION
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    await init_db()


app.include_router(
    chat_router,
    prefix="/api",
    tags=["AI Chat"]
)
app.include_router(
    conversations_router,
    prefix="/api",
    tags=["Conversations"]
)
app.include_router(
    auth_router,
    prefix="/api"
)


@app.get("/")
async def home():
    return {
        "name": settings.APP_NAME,
        "company": "BM.DEVELOPERS",
        "status": "online",
        "version": settings.APP_VERSION
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "BM AI Backend",
        "ai_engine": "Groq",
        "database": "connected"
    }


@app.get("/api/models")
async def models():
    from app.intelligence.router import get_available_providers

    return {
        "providers": get_available_providers(),
        "routing_modes": ["auto", "manual"]
}
