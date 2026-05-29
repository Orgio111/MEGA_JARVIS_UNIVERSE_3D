"""
Jarvis-Friday Swarm v5 — AI OS Backend
Self-evolving multi-agent system with memory-driven physics.
"""

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.websocket import ws_router
from app.config import settings

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Jarvis Swarm v5",
    description="Self-evolving AI Operating System — Multi-agent swarm with 3D universe simulation",
    version="5.0.0",
)

# CORS — allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount routes
app.include_router(router, prefix="/api")
app.include_router(ws_router)


@app.on_event("startup")
async def startup_validation():
    """Validate critical configuration on startup."""
    if not settings.NVIDIA_API_KEY:
        logger.warning(
            "⚠️  NVIDIA_API_KEY is not set! LLM brain will use fallback mode. "
            "Set NVIDIA_API_KEY in .env to enable full AI capabilities."
        )
    else:
        logger.info("✅ NVIDIA NIM API key configured")

    logger.info(f"🌐 NIM model: {settings.NIM_MODEL}")
    logger.info(f"🧠 Qdrant: {settings.QDRANT_HOST}:{settings.QDRANT_PORT}")
    logger.info(f"⚡ Redis: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    logger.info("🚀 Jarvis Swarm v5 startup complete")


@app.get("/")
async def health():
    return {
        "status": "Jarvis Swarm v5 online",
        "version": "5.0.0",
        "model": settings.NIM_MODEL,
        "nim_configured": bool(settings.NVIDIA_API_KEY),
    }


@app.get("/api/status")
async def system_status():
    return {
        "system": "Jarvis-Friday Swarm v5",
        "status": "operational",
        "nim_configured": bool(settings.NVIDIA_API_KEY),
        "modules": [
            "swarm_engine",
            "devin_agent",
            "memory_physics",
            "universe_engine",
            "civilization_engine",
            "self_healing",
            "self_replication",
            "god_agent",
        ],
    }
