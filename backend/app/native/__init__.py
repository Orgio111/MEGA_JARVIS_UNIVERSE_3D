"""
Native Workers Package — gateway contracts for Rust/Go high-performance modules.

This package defines the **contract boundary** between Python orchestration
and native computation. Each worker type has:

1. A set of dataclasses (serializable, protobuf-compatible)
2. An abstract base class (ABC)
3. A Python fallback implementation
4. A registry entry

When a Rust or Go module is deployed, it registers through the same ABC
and the rest of the system is unaware of the language switch.
"""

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
]


async def init_native_workers():
    """Register all Python fallback workers into the global registry.

    Call once at application startup (main.py) to ensure the registry
    is populated before any dispatch call.
    """
    from app.config import settings

    native_worker_registry.register(
        WorkerType.PHYSICS,
        PhysicsFallbackWorker(),
    )
    native_worker_registry.register(
        WorkerType.CIVILIZATION,
        CivilizationFallbackWorker(),
    )
    native_worker_registry.register(
        WorkerType.SIMULATION,
        SimulationFallbackWorker(),
    )

    # Optionally scan for native (.so/.dll) modules
    if settings.NATIVE_MODULES_PATH:
        await native_worker_registry.discover_native_modules(
            [settings.NATIVE_MODULES_PATH]
        )
