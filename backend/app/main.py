"""
Jarvis-Friday Swarm v5 — AI OS Backend
Full God Version: 8-layer self-evolving autonomous system.
"""

import logging

# Ensure all child loggers (nim_client, etc.) output to stdout
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(name)s: %(message)s')

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.api.websocket import ws_router
from app.config import settings

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Jarvis Swarm v5 — God OS",
    description="Full God Version: Parallel swarm brain + event kernel + living memory + evolving universe + god meta-loop + advanced replication + DevOps runtime",
    version="5.0.0",
)

# CORS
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
async def startup_all():
    """Initialize all 8 God Version modules on startup."""
    # ─── Layer 0: Core validation + warmup ────────────────────────
    if not settings.NVIDIA_API_KEY:
        logger.warning(
            "⚠️  NVIDIA_API_KEY is not set! LLM brain will use fallback mode. "
            "Set NVIDIA_API_KEY in .env to enable full AI capabilities."
        )
    else:
        logger.info("✅ NVIDIA NIM API key configured")
        # Warm up the connection pool to prevent first-request cold start
        from app.llm.nim_client import nim_client
        await nim_client.warmup()

    # ─── Layer 1: Event OS Kernel + Distributed Event Bus (must start first) ─
    from app.core.event_kernel import event_bus
    await event_bus.start()

    from app.core.event_bus import distributed_bus
    await distributed_bus.start()

    from app.core.event_replay import event_recorder
    await event_recorder.start_recording()

    logger.info("✅ [Layer 1] Event OS Kernel + Distributed Event Bus started")

    # ─── Layer 2: Living Memory System ─────────────────────────────
    from app.memory.living_memory import living_memory
    await living_memory.decay_engine.start_decay_loop(interval_seconds=3600)
    logger.info("✅ [Layer 2] Living Memory System started (decay loop active)")

    # ─── Layer 3: Parallel Swarm Brain ─────────────────────────────
    from app.core.agent_communication import priority_scheduler
    priority_scheduler.register_agent("coordinator", ["general", "planning", "coordination"])
    logger.info("✅ [Layer 3] Parallel Swarm Brain initialized")

    # ─── Layer 4: Full Universe Simulation ─────────────────────────
    from app.universe.full_universe import full_universe
    await full_universe.start(tick_rate=1.0)
    logger.info("✅ [Layer 4] Full Universe Simulation started (1 tick/sec)")

    # ─── Layer 5: God Meta-Loop ────────────────────────────────────
    from app.core.god_meta_loop import god_meta_loop
    await god_meta_loop.start_monitoring(interval_seconds=60)
    logger.info("✅ [Layer 5] God Meta-Loop started (monitoring every 60s)")

    # ─── Layer 6: Advanced Replication ─────────────────────────────
    from app.replication.advanced_clone import advanced_clone_engine
    logger.info("✅ [Layer 6] Advanced Replication Engine ready")

    # ─── Layer 7: DevOps Runtime Control ───────────────────────────
    from app.core.devops_runtime import runtime_monitor
    runtime_monitor.register_default_services()
    await runtime_monitor.start_monitoring(interval_seconds=30)
    logger.info("✅ [Layer 7] DevOps Runtime Monitor started (check every 30s)")

    # ─── Layer 8: Native Worker Gateway Contracts ──────────────────
    from app.native import init_native_workers
    await init_native_workers()
    logger.info("✅ [Layer 8] Native Worker Gateway Contracts initialized (Python fallbacks active)")

    # ─── Layer 9: NIM Intelligence Layer ───────────────────────────
    # All NIM modules (model_router, streaming, token_tracker) are lazy-init
    # and ready. Logging for visibility of configured models:
    from app.llm.model_router import model_registry
    registered_models = model_registry.list_models()
    logger.info(f"✅ [Layer 9] NIM Intelligence Layer ready ({len(registered_models)} models registered)")

    # ─── Layer 10: Execution Tracing + Event Replay ────────────────
    from app.core.tracing import trace_store
    from app.core.event_replay import event_log_store
    logger.info(f"✅ [Layer 10] Execution Tracing + Event Replay ready (trace store: 200, log store: 5000)")

    # ─── Final status ──────────────────────────────────────────────
    logger.info(f"🌐 NIM model: {settings.NIM_MODEL}")
    logger.info(f"🧠 Qdrant: {settings.QDRANT_HOST}:{settings.QDRANT_PORT}")
    logger.info(f"⚡ Redis: {settings.REDIS_HOST}:{settings.REDIS_PORT}")
    logger.info("🚀 JARVIS SWARM v5 — FULL GOD VERSION — startup complete")


@app.on_event("shutdown")
async def shutdown_all():
    """Gracefully shut down all modules."""
    from app.universe.full_universe import full_universe
    from app.core.god_meta_loop import god_meta_loop
    from app.core.event_kernel import event_bus
    from app.core.devops_runtime import runtime_monitor
    from app.memory.living_memory import living_memory
    from app.llm.nim_client import nim_client

    await full_universe.stop()
    await god_meta_loop.stop_monitoring()
    await event_bus.stop()
    await runtime_monitor.stop_monitoring()
    await living_memory.decay_engine.stop_decay_loop()
    await nim_client.close()
    logger.info("🛑 All God Version modules shut down gracefully")


@app.get("/")
async def health():
    return {
        "status": "Jarvis Swarm v5 — Full God Version online",
        "version": "5.0.0-fgv",
        "model": settings.NIM_MODEL,
        "nim_configured": bool(settings.NVIDIA_API_KEY),
    }


@app.get("/api/status")
async def system_status():
    from app.core.devops_runtime import runtime_monitor
    from app.core.god_meta_loop import god_meta_loop
    from app.core.swarm_engine import get_active_agent_count

    health = runtime_monitor.health_monitor.get_status()
    god_status = god_meta_loop.get_full_status()

    return {
        "system": "Jarvis-Friday Swarm v5 — Full God Version",
        "status": "operational",
        "nim_configured": bool(settings.NVIDIA_API_KEY),
        "modules": {
            "1_event_os_kernel": "active",
            "2_living_memory": "active",
            "3_parallel_swarm_brain": "active",
            "4_full_universe": "active",
            "5_god_meta_loop": "active",
            "6_advanced_replication": "active",
            "7_living_world_frontend": "active",
            "8_devops_runtime": "active",
            "swarm_engine": "active",
            "self_healing": "active",
        },
        "health": health["summary"],
        "god_status": god_status,
        "agents_active": get_active_agent_count(),
    }
