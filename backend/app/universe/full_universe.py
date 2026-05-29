"""
Full Universe Simulation — Layer 4: Evolving Simulation System
Multi-region zones, simulation tick engine, physics mutation, civilization interaction.
The universe is no longer just a visualization — it's a living, evolving simulation.
"""

import asyncio
import logging
import math
import random
import time
import uuid
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field

from app.config import settings
from app.memory.qdrant_client import memory_client
from app.core.events import broadcast_universe_state
from app.native import (
    native_worker_registry,
    WorkerType,
    PhysicsInput,
    TickInput,
    MemorySample,
    ZoneState as ContractZoneState,
)

logger = logging.getLogger(__name__)


# ─── Region Types ────────────────────────────────────────────


class ZoneType(Enum):
    CORE = "core"               # High stability, high gravity
    WILD = "wild"               # High chaos, exploration
    VOID = "void"               # Empty, expanding
    NEXUS = "nexus"             # Agent convergence point
    RUINS = "ruins"             # Failed civilizations
    BIRTH = "birth"             # New system formation


@dataclass
class UniverseZone:
    """A region of the universe with its own physics and civilization."""
    id: str = field(default_factory=lambda: f"zone-{uuid.uuid4().hex[:6]}")
    name: str = "Unknown Zone"
    zone_type: ZoneType = ZoneType.CORE
    position: list[float] = field(default_factory=lambda: [0.0, 0.0, 0.0])
    size: float = 10.0
    gravity: float = 0.01
    chaos: float = 0.05
    stability: float = 1.0
    population: int = 0
    civilization_level: int = 1
    discovered: bool = True
    color: str = "#00d4ff"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "zone_type": self.zone_type.value,
            "position": self.position,
            "size": self.size,
            "gravity": self.gravity,
            "chaos": self.chaos,
            "stability": self.stability,
            "population": self.population,
            "civilization_level": self.civilization_level,
            "discovered": self.discovered,
            "color": self.color,
        }


# ─── Simulation Tick Engine ──────────────────────────────────


class TickPhase(Enum):
    PHYSICS = "physics"                    # Update physics
    CIVILIZATION = "civilization"          # Update civilizations
    MUTATION = "mutation"                  # Check for physics mutations
    INTERACTION = "interaction"            # Zone interactions
    CLEANUP = "cleanup"                    # Remove dead zones


@dataclass
class TickResult:
    """Result of a single simulation tick."""
    tick: int
    duration_ms: float
    phases_completed: list[str]
    mutations: list[dict]
    interactions: list[dict]
    zones_created: int
    zones_destroyed: int


class SimulationTickEngine:
    """Drives the universe simulation forward in discrete time steps."""

    def __init__(self):
        self._tick_count = 0
        self._running = False
        self._tick_task: Optional[asyncio.Task] = None
        self._tick_rate = 1.0  # ticks per second
        self._last_tick_time = time.time()
        self._tick_history: list[TickResult] = []
        self._max_history = 100

    def get_current_tick(self) -> int:
        return self._tick_count

    def get_simulation_speed(self) -> float:
        return self._tick_rate

    def set_speed(self, ticks_per_second: float):
        """Change simulation speed (paused if 0)."""
        self._tick_rate = max(0, ticks_per_second)
        logger.info(f"Simulation speed set to {ticks_per_second} ticks/sec")

    async def start(self, tick_rate: float = 1.0):
        """Start the simulation loop."""
        self._tick_rate = tick_rate
        self._running = True
        self._tick_task = asyncio.create_task(self._tick_loop())
        logger.info(f"Simulation tick engine started at {tick_rate} ticks/sec")

    async def stop(self):
        """Stop the simulation."""
        self._running = False
        if self._tick_task:
            self._tick_task.cancel()
            self._tick_task = None

    async def _tick_loop(self):
        """Main simulation loop."""
        while self._running:
            tick_start = time.time()

            if self._tick_rate > 0:
                result = await self._execute_tick()
                self._tick_history.append(result)
                if len(self._tick_history) > self._max_history:
                    self._tick_history = self._tick_history[-self._max_history:]

            elapsed = time.time() - tick_start
            sleep_time = max(0, (1.0 / self._tick_rate) - elapsed) if self._tick_rate > 0 else 0.1
            await asyncio.sleep(sleep_time)

    async def _execute_tick(self) -> TickResult:
        """Execute one simulation tick."""
        self._tick_count += 1
        phases = []
        mutations = []
        interactions = []
        zones_created = 0
        zones_destroyed = 0

        try:
            # Phase 1: Physics
            phases.append(TickPhase.PHYSICS.value)
            # (handled by universe_physics update)

            # Phase 2: Civilization
            phases.append(TickPhase.CIVILIZATION.value)
            # (handled by civilization_engine update)

            # Phase 3: Mutation
            phases.append(TickPhase.MUTATION.value)
            if random.random() < 0.05:  # 5% chance per tick
                mutation = {
                    "type": random.choice(["gravity_shift", "chaos_wave", "stability_boost"]),
                    "magnitude": random.uniform(0.01, 0.1),
                    "tick": self._tick_count,
                }
                mutations.append(mutation)

            # Phase 4: Interaction
            phases.append(TickPhase.INTERACTION.value)
            if random.random() < 0.03:  # 3% chance
                interaction = {
                    "type": random.choice(["trade", "exploration", "merge"]),
                    "tick": self._tick_count,
                }
                interactions.append(interaction)

            # Phase 5: Cleanup
            phases.append(TickPhase.CLEANUP.value)

        except Exception as e:
            logger.error(f"Tick {self._tick_count} error: {e}")

        duration_ms = (time.time() - self._last_tick_time) * 1000
        self._last_tick_time = time.time()

        return TickResult(
            tick=self._tick_count,
            duration_ms=duration_ms,
            phases_completed=phases,
            mutations=mutations,
            interactions=interactions,
            zones_created=zones_created,
            zones_destroyed=zones_destroyed,
        )

    def get_tick_history(self) -> list[dict]:
        """Get recent tick history."""
        return [
            {
                "tick": r.tick,
                "duration_ms": r.duration_ms,
                "mutations": len(r.mutations),
                "interactions": len(r.interactions),
            }
            for r in self._tick_history[-20:]
        ]


# ─── Zone Manager ────────────────────────────────────────────


class ZoneManager:
    """Manages multiple universe zones/regions."""

    def __init__(self):
        self.zones: dict[str, UniverseZone] = {}

        # Create initial zones
        self._create_initial_zones()

    def _create_initial_zones(self):
        """Create the starting set of universe zones."""
        zones_data = [
            ("Jarvis Prime", ZoneType.CORE, [0, 0, 0], 15.0, 0.02, 0.03, 0.95, "#00d4ff"),
            ("Chaos Frontier", ZoneType.WILD, [25, 0, 10], 12.0, 0.005, 0.3, 0.4, "#ff3355"),
            ("Void Expanse", ZoneType.VOID, [-20, 5, -15], 20.0, 0.001, 0.01, 0.99, "#1a1a3e"),
            ("Nexus Point", ZoneType.NEXUS, [5, 10, -5], 8.0, 0.03, 0.01, 0.98, "#7c3aed"),
        ]

        for name, ztype, pos, size, grav, chaos, stab, color in zones_data:
            zone = UniverseZone(
                name=name,
                zone_type=ztype,
                position=pos,
                size=size,
                gravity=grav,
                chaos=chaos,
                stability=stab,
                color=color,
            )
            self.zones[zone.id] = zone

    def discover_zone(self, zone_id: str) -> Optional[UniverseZone]:
        """Mark a zone as discovered."""
        zone = self.zones.get(zone_id)
        if zone:
            zone.discovered = True
        return zone

    def create_zone(self, zone_type: ZoneType, position: list[float]) -> UniverseZone:
        """Create a new zone."""
        names = {
            ZoneType.CORE: "New Core",
            ZoneType.WILD: "Wild Territory",
            ZoneType.VOID: "Deep Void",
            ZoneType.NEXUS: "Emerging Nexus",
            ZoneType.RUINS: "Ancient Ruins",
            ZoneType.BIRTH: "New Dawn",
        }

        zone = UniverseZone(
            name=f"{names.get(zone_type, 'Unknown')} {len(self.zones) + 1}",
            zone_type=zone_type,
            position=position,
            discovered=False,
        )
        self.zones[zone.id] = zone
        logger.info(f"Zone created: {zone.name} ({zone_type.value})")
        return zone

    def get_all_zones(self) -> list[dict]:
        """Get all zones."""
        return [z.to_dict() for z in self.zones.values()]

    def get_discovered_zones(self) -> list[dict]:
        """Get only discovered zones."""
        return [z.to_dict() for z in self.zones.values() if z.discovered]

    def get_zone(self, zone_id: str) -> Optional[UniverseZone]:
        return self.zones.get(zone_id)


# ─── Physics Mutation Engine ─────────────────────────────────


@dataclass
class PhysicsMutation:
    """A change in universe physics rules."""
    id: str = field(default_factory=lambda: f"mut-{uuid.uuid4().hex[:8]}")
    zone_id: str = ""
    property: str = "gravity"  # gravity, chaos, stability, expansion
    old_value: float = 0.0
    new_value: float = 0.0
    cause: str = "natural"     # natural, civilization_collapse, god_intervention, memory_driven
    tick: int = 0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "zone_id": self.zone_id,
            "property": self.property,
            "old_value": self.old_value,
            "new_value": self.new_value,
            "delta": self.new_value - self.old_value,
            "cause": self.cause,
            "tick": self.tick,
        }


class PhysicsMutationEngine:
    """Manages changes to universe physics over time."""

    def __init__(self):
        self._mutations: list[PhysicsMutation] = []
        self._mutation_rate = 0.02  # 2% chance per tick per zone

    def check_mutation(self, zone: UniverseZone, tick: int,
                       memories: Optional[list] = None) -> Optional[PhysicsMutation]:
        """Check if a mutation should occur."""
        if random.random() > self._mutation_rate:
            return None

        # Determine which property mutates
        property_choices = ["gravity", "chaos", "stability"]
        weights = [0.3, 0.4, 0.3]

        # Memory-driven mutations
        cause = "natural"
        if memories:
            scores = [m.get("score", 50) for m in memories[:5] if m]
            avg_score = sum(scores) / max(len(scores), 1)
            if avg_score > 80:
                weights = [0.4, 0.1, 0.5]  # More stability
                cause = "memory_driven"
            elif avg_score < 30:
                weights = [0.2, 0.7, 0.1]  # More chaos
                cause = "memory_driven"

        property_name = random.choices(property_choices, weights=weights)[0]
        old_value = getattr(zone, property_name)
        delta = random.uniform(-0.05, 0.05)
        new_value = max(0.0, min(1.0, old_value + delta))

        setattr(zone, property_name, new_value)

        mutation = PhysicsMutation(
            zone_id=zone.id,
            property=property_name,
            old_value=old_value,
            new_value=new_value,
            cause=cause,
            tick=tick,
        )

        self._mutations.append(mutation)
        logger.info(f"Physics mutation: {zone.name}.{property_name}: {old_value:.3f} → {new_value:.3f}")
        return mutation

    def get_mutation_history(self, limit: int = 50) -> list[dict]:
        """Get mutation history."""
        return [m.to_dict() for m in self._mutations[-limit:]]


# ─── Civilization Interaction Engine ─────────────────────────


class InteractionType(Enum):
    TRADE = "trade"             # Exchange resources
    WAR = "war"                 # Conflict
    MERGE = "merge"             # Combine civilizations
    EXPLORE = "explore"         # Discover new zones
    AID = "aid"                 # Help struggling civilization


@dataclass
class CivilizationInteraction:
    """An interaction between two civilizations in different zones."""
    id: str = field(default_factory=lambda: f"interact-{uuid.uuid4().hex[:8]}")
    zone_a_id: str = ""
    zone_b_id: str = ""
    interaction_type: InteractionType = InteractionType.TRADE
    description: str = ""
    impact: dict = field(default_factory=dict)
    tick: int = 0
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "zone_a_id": self.zone_a_id,
            "zone_b_id": self.zone_b_id,
            "interaction_type": self.interaction_type.value,
            "description": self.description,
            "impact": self.impact,
            "tick": self.tick,
        }


class CivilizationInteractionEngine:
    """Manages interactions between civilizations in different zones."""

    def __init__(self, zone_manager: ZoneManager):
        self._zone_mgr = zone_manager
        self._interactions: list[CivilizationInteraction] = []

    def detect_interactions(self, tick: int) -> list[CivilizationInteraction]:
        """Detect potential interactions between zones."""
        interactions = []
        zones = list(self._zone_mgr.zones.values())

        for i in range(len(zones)):
            for j in range(i + 1, len(zones)):
                a, b = zones[i], zones[j]
                if not a.discovered or not b.discovered:
                    continue
                if a.population < 5 or b.population < 5:
                    continue

                # Distance-based interaction probability
                dist = math.sqrt(
                    (a.position[0] - b.position[0])**2 +
                    (a.position[1] - b.position[1])**2 +
                    (a.position[2] - b.position[2])**2
                )
                prob = max(0, 0.1 - dist * 0.001)

                if random.random() < prob:
                    interaction = self._create_interaction(a, b, tick)
                    if interaction:
                        interactions.append(interaction)
                        self._interactions.append(interaction)

        return interactions

    def _create_interaction(self, a: UniverseZone, b: UniverseZone,
                            tick: int) -> Optional[CivilizationInteraction]:
        """Create an interaction between two zones."""
        # Determine interaction type based on zone properties
        if a.stability > 0.8 and b.stability > 0.8:
            itype = random.choice([InteractionType.TRADE, InteractionType.MERGE])
        elif a.chaos > 0.5 or b.chaos > 0.5:
            itype = random.choice([InteractionType.WAR, InteractionType.EXPLORE])
        elif a.stability < 0.3 or b.stability < 0.3:
            itype = InteractionType.AID
        else:
            itype = InteractionType.TRADE

        descriptions = {
            InteractionType.TRADE: f"Trade route established between {a.name} and {b.name}",
            InteractionType.WAR: f"Conflict erupts between {a.name} and {b.name}",
            InteractionType.MERGE: f"{a.name} and {b.name} begin merger negotiations",
            InteractionType.EXPLORE: f"Explorers from {a.name} venture into {b.name} territory",
            InteractionType.AID: f"{a.name} sends aid to struggling {b.name}",
        }

        # Calculate impact
        impact = {}
        if itype == InteractionType.TRADE:
            boost = random.uniform(0.1, 0.3)
            impact = {a.id: {"economy": boost}, b.id: {"economy": boost}}
            a.civilization_level = max(1, a.civilization_level + random.choice([0, 1]))
            b.civilization_level = max(1, b.civilization_level + random.choice([0, 1]))
        elif itype == InteractionType.WAR:
            damage = random.uniform(0.05, 0.2)
            impact = {a.id: {"population": -damage}, b.id: {"population": -damage}}
            a.population = max(0, int(a.population * (1 - damage)))
            b.population = max(0, int(b.population * (1 - damage)))
        elif itype == InteractionType.MERGE:
            impact = {a.id: {"merged": True}, b.id: {"merged": True}}
            a.population += b.population // 2
            b.population = max(1, b.population // 2)

        return CivilizationInteraction(
            zone_a_id=a.id,
            zone_b_id=b.id,
            interaction_type=itype,
            description=descriptions.get(itype, ""),
            impact=impact,
            tick=tick,
        )

    def get_interaction_history(self, limit: int = 50) -> list[dict]:
        """Get interaction history."""
        return [i.to_dict() for i in self._interactions[-limit:]]


# ─── Full Universe Orchestrator ──────────────────────────────


class FullUniverse:
    """Orchestrates the complete universe simulation.
    
    Supports optional delegation to native (Rust/Go) worker contracts
    for high-performance physics and simulation computation.
    Set ``use_native_workers=True`` to enable; defaults to Python (no breakage).
    """

    def __init__(self, use_native_workers: bool = False):
        self.zone_manager = ZoneManager()
        self.tick_engine = SimulationTickEngine()
        self.physics_mutation = PhysicsMutationEngine()
        self.interaction_engine = CivilizationInteractionEngine(self.zone_manager)
        self._state_history: list[dict] = []
        self.use_native_workers = use_native_workers  # Opt-in: off by default, no API breakage

    async def start(self, tick_rate: float = 1.0):
        """Start the full universe simulation."""
        # Subscribe to tick engine events
        await self.tick_engine.start(tick_rate)
        logger.info("Full universe simulation started")

    async def stop(self):
        """Stop the universe simulation."""
        await self.tick_engine.stop()
        logger.info("Full universe simulation stopped")

    async def execute_tick(self, memories: Optional[list] = None) -> dict:
        """Execute one complete universe tick.
        
        When ``use_native_workers=True``, delegates physics and simulation
        computation to the registered native worker (fallback Python if none).
        """
        tick = self.tick_engine.get_current_tick()

        if self.use_native_workers and native_worker_registry.is_healthy(WorkerType.PHYSICS):
            return await self._execute_native_tick(tick, memories)

        # ── Standard Python path (unchanged) ──────────────────
        zone_updates = []
        for zone in self.zone_manager.zones.values():
            mutation = self.physics_mutation.check_mutation(zone, tick, memories)
            if mutation:
                zone_updates.append(mutation.to_dict())

        interactions = self.interaction_engine.detect_interactions(tick)

        state = {
            "tick": tick,
            "zones": self.zone_manager.get_discovered_zones(),
            "mutations": zone_updates,
            "interactions": [i.to_dict() for i in interactions],
        }
        self._state_history.append(state)
        if len(self._state_history) > 200:
            self._state_history = self._state_history[-200:]

        await broadcast_universe_state(state)
        return state

    async def _execute_native_tick(self, tick: int, memories: Optional[list] = None) -> dict:
        """Execute a tick through the native worker registry (contract gateway).
        
        Falls back to Python implementations when no native module is registered.
        This path will be used when Rust/Go workers ship.
        """
        # Convert memories to contract format
        memory_samples = []
        if memories:
            for m in memories:
                memory_samples.append(MemorySample(
                    task=m.get("task", ""),
                    result=m.get("result", ""),
                    score=m.get("score", 50),
                    metadata=m.get("metadata", {}),
                ))

        # Convert zones to contract format
        zone_states = []
        for z in self.zone_manager.zones.values():
            zone_states.append(ContractZoneState(
                id=z.id,
                name=z.name,
                zone_type=z.zone_type.value if hasattr(z.zone_type, 'value') else z.zone_type,
                position=list(z.position),
                size=z.size,
                gravity=z.gravity,
                chaos=z.chaos,
                stability=z.stability,
                population=z.population,
                civilization_level=z.civilization_level,
            ))

        # Dispatch through the simulation contract
        tick_output = await native_worker_registry.dispatch_tick(
            TickInput(
                current_tick=tick,
                zones=zone_states,
                memories=memory_samples,
            )
        )

        # Map contract output back to zone updates
        zone_updates = []
        for mut in tick_output.mutations:
            zone_updates.append({
                "zone_id": mut.zone_id,
                "property": mut.property,
                "old_value": mut.old_value,
                "new_value": mut.new_value,
                "cause": mut.cause,
            })

        state = {
            "tick": tick_output.tick,
            "zones": [zs.__dict__ for zs in tick_output.zones_updated],
            "mutations": zone_updates,
            "interactions": [i.__dict__ for i in tick_output.interactions],
            "native_duration_ms": tick_output.duration_ms,
        }
        self._state_history.append(state)
        if len(self._state_history) > 200:
            self._state_history = self._state_history[-200:]

        await broadcast_universe_state(state)
        return state

    def get_full_state(self) -> dict:
        """Get complete universe state."""
        return {
            "tick": self.tick_engine.get_current_tick(),
            "simulation_speed": self.tick_engine.get_simulation_speed(),
            "zones": self.zone_manager.get_discovered_zones(),
            "mutations": self.physics_mutation.get_mutation_history(),
            "interactions": self.interaction_engine.get_interaction_history(),
        }

    def reset(self):
        """Reset the universe to initial state."""
        self.__init__()


# ─── Singleton ───────────────────────────────────────────────

full_universe = FullUniverse()
zone_manager = ZoneManager()
tick_engine = SimulationTickEngine()
physics_mutation_engine = PhysicsMutationEngine()
interaction_engine = CivilizationInteractionEngine(zone_manager)
