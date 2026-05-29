"""
Native Workers Package — gateway contracts for Rust/Go high-performance modules.

This package defines the **contract boundary** between Python orchestration
and native computation. Each worker type has:

1. A set of dataclasses (serializable, protobuf-compatible)
2. An abstract base class (ABC)
3. A Python fallback implementation
4. A Go native implementation (via ctypes)
5. A registry entry

When a Rust or Go module is deployed, it registers through the same ABC
and the rest of the system is unaware of the language switch.
"""

import logging

from app.native.contracts import (
    # Worker types
    WorkerType,
    # Physics
    PhysicsWorker,
    PhysicsInput,
    PhysicsOutput,
    TerrainParams,
    CosmicPhenomenon,
    MemorySample,
    ZoneState,
    # Civilization
    CivilizationWorker,
    CivilizationInput,
    CivilizationOutput,
    TaskOutcome,
    Building,
    # Simulation
    SimulationWorker,
    TickInput,
    TickOutput,
    PhysicsMutation,
    ZoneInteraction,
    # Meta
    NativeModuleInfo,
)

from app.native.registry import NativeWorkerRegistry, native_worker_registry

from app.native.fallback_physics import PhysicsFallbackWorker
from app.native.fallback_civilization import CivilizationFallbackWorker
from app.native.fallback_simulation import SimulationFallbackWorker

from app.native.go_physics_bridge import GoPhysicsWorker

logger = logging.getLogger(__name__)


__all__ = [
    "WorkerType",
    "PhysicsWorker",
    "PhysicsInput",
    "PhysicsOutput",
    "TerrainParams",
    "CosmicPhenomenon",
    "MemorySample",
    "ZoneState",
    "CivilizationWorker",
    "CivilizationInput",
    "CivilizationOutput",
    "TaskOutcome",
    "Building",
    "SimulationWorker",
    "TickInput",
    "TickOutput",
    "PhysicsMutation",
    "ZoneInteraction",
    "NativeModuleInfo",
    "NativeWorkerRegistry",
    "native_worker_registry",
    "PhysicsFallbackWorker",
    "CivilizationFallbackWorker",
    "SimulationFallbackWorker",
    "GoPhysicsWorker",
]


async def init_native_workers():
    """Register workers into the global registry.

    Tries to load the Go physics worker first for maximum performance.
    Falls back to the Python implementation if the Go library is not
    available.  Civilization and Simulation use Python fallbacks (future
    native implementations can replace them through the same registry).

    Call once at application startup (main.py).
    """
    from app.config import settings

    # ─── Physics: Go native first, Python fallback ───────────
    go_worker = GoPhysicsWorker()
    if go_worker.available:
        native_worker_registry.register(
            WorkerType.PHYSICS,
            go_worker,
            info=NativeModuleInfo(
                name="go-physics-engine",
                language="go",
                version="1.0.0",
                healthy=True,
            ),
        )
        logger.info("Registered Go physics worker (native)")
    else:
        native_worker_registry.register(
            WorkerType.PHYSICS,
            PhysicsFallbackWorker(),
        )
        logger.info("Registered Python physics worker (fallback)")

    # ─── Civilization: Python fallback ───────────────────────
    native_worker_registry.register(
        WorkerType.CIVILIZATION,
        CivilizationFallbackWorker(),
    )

    # ─── Simulation: Python fallback ─────────────────────────
    native_worker_registry.register(
        WorkerType.SIMULATION,
        SimulationFallbackWorker(),
    )

    # Optionally scan for additional native (.so/.dll) modules
    if settings.NATIVE_MODULES_PATH:
        await native_worker_registry.discover_native_modules(
            [settings.NATIVE_MODULES_PATH]
        )
