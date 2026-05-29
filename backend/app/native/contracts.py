"""
High-Performance Worker Contracts — gateway definitions for Rust/Go native modules.

Each contract defines:
- Input/output dataclasses (serializable, protobuf-compatible shape)
- An abstract base class that native implementations must satisfy
- Default/fallback Python implementations in companion modules

These contracts form the **gateway boundary**: as long as a native module
satisfies the ABC, the rest of the system works without changes.
"""

import abc
import math
import random
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


# ─── Physics Worker Contracts ─────────────────────────────────


@dataclass
class MemorySample:
    """A single memory entry used as physics input."""
    task: str = ""
    result: str = ""
    score: float = 50.0
    metadata: dict = field(default_factory=dict)


@dataclass
class ZoneState:
    """Current state of a universe zone."""
    id: str = ""
    name: str = ""
    zone_type: str = "core"
    position: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    size: float = 10.0
    gravity: float = 0.01
    chaos: float = 0.05
    stability: float = 1.0
    population: int = 0
    civilization_level: int = 1


@dataclass
class PhysicsInput:
    """Input to a physics computation."""
    memories: list[MemorySample] = field(default_factory=list)
    tick: int = 0
    zone: Optional[ZoneState] = None
    global_gravity_base: float = 0.01
    global_chaos_factor: float = 0.05


@dataclass
class TerrainParams:
    """Terrain generation parameters derived from physics state."""
    height: float = 0.0
    roughness: float = 0.0
    density: float = 0.0
    expansion: float = 0.0
    color_intensity: float = 0.5


@dataclass
class CosmicPhenomenon:
    """A cosmic phenomenon (black hole, galaxy, nebula, etc.)."""
    type: str = ""
    intensity: float = 0.5
    position: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])


@dataclass
class PhysicsOutput:
    """Output of a physics computation."""
    gravity: float = 0.01
    chaos: float = 0.05
    stability: float = 1.0
    expansion_rate: float = 0.01
    complexity: float = 0.5
    temperature: float = 0.7
    emotion: str = "calm"
    terrain: TerrainParams = field(default_factory=TerrainParams)
    phenomena: list[CosmicPhenomenon] = field(default_factory=list)
    processing_time_ms: float = 0.0


class PhysicsWorker(abc.ABC):
    """Contract for a physics engine worker.

    Can be implemented in Python (fallback) or Rust/Go (native) —
    the rest of the system calls these methods through the contract only.
    """

    @abc.abstractmethod
    async def compute_physics(self, input_data: PhysicsInput) -> PhysicsOutput:
        """Compute the universe physics state from memories and zone data."""
        ...

    @abc.abstractmethod
    async def get_terrain(self, physics_output: PhysicsOutput) -> TerrainParams:
        """Derive terrain parameters from the current physics state."""
        ...

    @abc.abstractmethod
    async def get_phenomena(self, physics_output: PhysicsOutput) -> list[CosmicPhenomenon]:
        """Generate cosmic phenomena based on the physics state."""
        ...

    @abc.abstractmethod
    async def reset(self) -> None:
        """Reset the physics engine to initial state."""
        ...


# ─── Civilization Worker Contracts ───────────────────────────


@dataclass
class TaskOutcome:
    """A single task execution outcome fed into civilization."""
    score: float = 0.0
    success: bool = True
    task: str = ""
    agent_id: str = ""


@dataclass
class CivilizationInput:
    """Input to a civilization update."""
    task_outcome: Optional[TaskOutcome] = None
    zone_id: str = "default"
    current_population: int = 0
    current_economy: float = 0.0
    current_stability: float = 1.0
    successful_tasks: int = 0
    failed_tasks: int = 0


@dataclass
class Building:
    """A building in a civilization."""
    type: str = "research_lab"
    level: int = 1
    productivity: float = 0.5


@dataclass
class CivilizationOutput:
    """Output of a civilization update."""
    population: int = 0
    economy: float = 0.0
    stability: float = 1.0
    culture_score: float = 0.0
    cities: int = 0
    technology_level: int = 1
    collapse_risk: bool = False
    buildings: list[Building] = field(default_factory=list)
    era: str = "Information Age"
    processing_time_ms: float = 0.0


class CivilizationWorker(abc.ABC):
    """Contract for a civilization simulation worker."""

    @abc.abstractmethod
    async def update(self, input_data: CivilizationInput) -> CivilizationOutput:
        """Run one update step of civilization simulation."""
        ...

    @abc.abstractmethod
    async def reset(self) -> None:
        """Reset civilization to initial state."""
        ...


# ─── Simulation Tick Worker Contracts ────────────────────────


@dataclass
class TickInput:
    """Input to a simulation tick."""
    current_tick: int = 0
    zones: list[ZoneState] = field(default_factory=list)
    memories: list[MemorySample] = field(default_factory=list)
    tick_rate: float = 1.0


@dataclass
class PhysicsMutation:
    """A mutation of a physics property in a zone."""
    zone_id: str = ""
    property: str = "gravity"
    old_value: float = 0.0
    new_value: float = 0.0
    cause: str = "natural"


@dataclass
class ZoneInteraction:
    """An interaction between two zones."""
    zone_a_id: str = ""
    zone_b_id: str = ""
    interaction_type: str = "trade"
    description: str = ""
    impact: dict = field(default_factory=dict)


@dataclass
class TickOutput:
    """Output of a simulation tick."""
    tick: int = 0
    zones_updated: list[ZoneState] = field(default_factory=list)
    mutations: list[PhysicsMutation] = field(default_factory=list)
    interactions: list[ZoneInteraction] = field(default_factory=list)
    duration_ms: float = 0.0
    zones_created: int = 0
    zones_destroyed: int = 0


class SimulationWorker(abc.ABC):
    """Contract for a high-performance simulation tick worker.

    A native Rust/Go implementation should be able to run
    hundreds or thousands of ticks per second for large-scale
    simulations without blocking the Python event loop.
    """

    @abc.abstractmethod
    async def execute_tick(self, input_data: TickInput) -> TickOutput:
        """Execute one complete simulation tick (physics + mutations + interactions)."""
        ...

    @abc.abstractmethod
    async def get_tick_history(self, limit: int = 20) -> list[dict]:
        """Return recent tick history as serializable dicts."""
        ...

    @abc.abstractmethod
    async def reset(self) -> None:
        """Reset simulation state."""
        ...


# ─── Native Module Descriptor ────────────────────────────────


@dataclass
class NativeModuleInfo:
    """Information about a registered native module."""
    name: str = ""               # e.g. "physics_worker"
    language: str = ""           # "rust" | "go" | "python"
    version: str = "0.1.0"
    path: str = ""               # Filesystem path or shared lib path
    healthy: bool = False
    last_heartbeat: float = 0.0


# ─── Enums for worker types ──────────────────────────────────


class WorkerType(Enum):
    PHYSICS = "physics"
    CIVILIZATION = "civilization"
    SIMULATION = "simulation"
