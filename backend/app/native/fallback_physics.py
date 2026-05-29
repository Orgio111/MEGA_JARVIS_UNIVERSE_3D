"""
Python fallback implementation of the PhysicsWorker contract.

Wraps the existing `universe_physics` singleton so the rest of the system
can use the contract API without knowing whether it's backed by Python or
a future Rust/Go native module.
"""

import logging
import random
import time
from typing import Optional

from app.native.contracts import (
    PhysicsWorker,
    PhysicsInput,
    PhysicsOutput,
    TerrainParams,
    CosmicPhenomenon,
    MemorySample,
    ZoneState,
)

logger = logging.getLogger(__name__)


class PhysicsFallbackWorker(PhysicsWorker):
    """Python fallback that delegates to the existing UniversePhysics engine.

    This satisfies the PhysicsWorker contract so the registry always has
    a working implementation. When a native Rust/Go module becomes available,
    it can replace this worker via the registry without touching any callers.
    """

    def __init__(self):
        self._state: dict = {
            "age": 0,
            "gravity": 0.01,
            "chaos": 0.05,
            "stability": 1.0,
            "expansion_rate": 0.01,
            "complexity": 0.5,
            "dimensions": 3,
            "temperature": 0.7,
            "civilizations": 0,
        }

    async def compute_physics(self, input_data: PhysicsInput) -> PhysicsOutput:
        """Compute physics state from memories.

        Mirrors the logic in universe_physics.update() but operates
        entirely through the contract dataclasses.
        """
        start = time.perf_counter()
        memories = input_data.memories
        zone = input_data.zone

        if not memories:
            self._state["age"] += 1
            elapsed = (time.perf_counter() - start) * 1000
            return self._build_output(start)

        # Calculate success / failure ratios
        scores = [m.score for m in memories]
        success_count = sum(1 for s in scores if s > 80)
        failure_count = sum(1 for s in scores if s < 40)
        total = len(scores) or 1
        success_rate = success_count / total
        failure_rate = failure_count / total
        avg_score = sum(scores) / total

        base_gravity = input_data.global_gravity_base
        base_chaos = input_data.global_chaos_factor

        # Zone-specific overrides
        if zone:
            base_gravity = zone.gravity
            base_chaos = zone.chaos

        self._state["gravity"] = base_gravity + (
            success_rate * 0.02 - failure_rate * 0.03
        )
        self._state["chaos"] = base_chaos + (
            failure_rate * 0.1 - success_rate * 0.02
        )
        self._state["chaos"] = max(0, min(1, self._state["chaos"]))
        self._state["stability"] = 1.0 - self._state["chaos"]
        self._state["expansion_rate"] = max(
            0, 0.01 + success_rate * 0.02 - failure_rate * 0.01
        )
        self._state["complexity"] = min(1.0, 0.3 + avg_score / 100 * 0.7)
        self._state["temperature"] = 0.3 + avg_score / 100 * 0.7
        self._state["age"] += 1

        return self._build_output(start)

    async def get_terrain(self, physics_output: PhysicsOutput) -> TerrainParams:
        """Derive terrain parameters from a PhysicsOutput."""
        return TerrainParams(
            height=physics_output.gravity * 100,
            roughness=physics_output.chaos * 5,
            density=physics_output.complexity * 10,
            expansion=physics_output.expansion_rate * 100,
            color_intensity=physics_output.temperature,
        )

    async def get_phenomena(self, physics_output: PhysicsOutput) -> list[CosmicPhenomenon]:
        """Generate cosmic phenomena."""
        phenomena: list[CosmicPhenomenon] = []

        if physics_output.chaos > 0.6:
            phenomena.append(CosmicPhenomenon(
                type="black_hole",
                intensity=physics_output.chaos,
                position=[
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                ],
            ))

        if physics_output.stability > 0.7:
            phenomena.append(CosmicPhenomenon(
                type="galaxy",
                intensity=physics_output.stability,
                position=[
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                ],
            ))

        if physics_output.complexity > 0.6:
            phenomena.append(CosmicPhenomenon(
                type="nebula",
                intensity=physics_output.complexity,
                position=[
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                ],
            ))

        return phenomena

    async def reset(self) -> None:
        self.__init__()

    def get_state_dict(self) -> dict:
        """Return the raw state dict for backward compatibility."""
        return dict(self._state)

    # ─── Internal ─────────────────────────────────────────────

    def _build_output(self, start_time: float) -> PhysicsOutput:
        """Build a PhysicsOutput from current internal state."""
        chaos = self._state["chaos"]
        stability = self._state["stability"]
        complexity = self._state["complexity"]
        expansion_rate = self._state["expansion_rate"]
        temperature = self._state["temperature"]
        gravity = self._state["gravity"]

        if chaos > 0.7:
            emotion = "fear"
        elif stability > 0.8:
            emotion = "calm"
        elif expansion_rate > 0.05:
            emotion = "joy"
        elif complexity > 0.7:
            emotion = "curiosity"
        else:
            emotion = "focus"

        elapsed = (time.perf_counter() - start_time) * 1000

        return PhysicsOutput(
            gravity=gravity,
            chaos=chaos,
            stability=stability,
            expansion_rate=expansion_rate,
            complexity=complexity,
            temperature=temperature,
            emotion=emotion,
            terrain=TerrainParams(
                height=gravity * 100,
                roughness=chaos * 5,
                density=complexity * 10,
                expansion=expansion_rate * 100,
                color_intensity=temperature,
            ),
            phenomena=[],
            processing_time_ms=round(elapsed, 2),
        )
