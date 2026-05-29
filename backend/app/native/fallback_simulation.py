"""
Python fallback implementation of the SimulationWorker (tick engine) contract.

Wraps tick engine logic into the contract API so that a future Rust/Go
module can accelerate it transparently.
"""

import logging
import math
import random
import time

from app.native.contracts import (
    SimulationWorker,
    TickInput,
    TickOutput,
    PhysicsMutation,
    ZoneInteraction,
    ZoneState,
)

logger = logging.getLogger(__name__)


class SimulationFallbackWorker(SimulationWorker):
    """Python fallback tick engine.

    Mirrors the logic in SimulationTickEngine + ZoneManager +
    PhysicsMutationEngine + CivilizationInteractionEngine but
    operates through the contract dataclasses.
    """

    def __init__(self):
        self._tick = 0
        self._history: list[dict] = []

    async def execute_tick(self, input_data: TickInput) -> TickOutput:
        """Execute one simulation tick."""
        start = time.perf_counter()
        self._tick = input_data.current_tick

        zones_updated: list[ZoneState] = []
        mutations: list[PhysicsMutation] = []
        interactions: list[ZoneInteraction] = []
        zones_created = 0
        zones_destroyed = 0

        memories = input_data.memories
        scores = [m.score for m in memories] if memories else [50]

        for zone in input_data.zones:
            # Clone and maybe mutate
            updated = ZoneState(
                id=zone.id,
                name=zone.name,
                zone_type=zone.zone_type,
                position=list(zone.position),
                size=zone.size,
                gravity=zone.gravity,
                chaos=zone.chaos,
                stability=zone.stability,
                population=zone.population,
                civilization_level=zone.civilization_level,
            )

            # Physics mutation check
            if random.random() < 0.02:  # 2% chance per tick per zone
                avg_score = sum(scores) / len(scores) if scores else 50
                prop = random.choices(
                    ["gravity", "chaos", "stability"],
                    weights=[0.3, 0.4, 0.3],
                )[0]

                if avg_score > 80:
                    prop = random.choices(
                        ["gravity", "chaos", "stability"],
                        weights=[0.4, 0.1, 0.5],
                    )[0]
                elif avg_score < 30:
                    prop = random.choices(
                        ["gravity", "chaos", "stability"],
                        weights=[0.2, 0.7, 0.1],
                    )[0]

                old_val = getattr(updated, prop)
                delta = random.uniform(-0.05, 0.05)
                new_val = max(0.0, min(1.0, old_val + delta))
                setattr(updated, prop, new_val)

                mutations.append(PhysicsMutation(
                    zone_id=zone.id,
                    property=prop,
                    old_value=round(old_val, 4),
                    new_value=round(new_val, 4),
                    cause="memory_driven" if avg_score != 50 else "natural",
                ))

            zones_updated.append(updated)

        # Zone interactions (only if 2+ zones)
        if len(zones_updated) >= 2:
            for i in range(len(zones_updated)):
                for j in range(i + 1, len(zones_updated)):
                    a, b = zones_updated[i], zones_updated[j]
                    dist = math.sqrt(
                        (a.position[0] - b.position[0]) ** 2
                        + (a.position[1] - b.position[1]) ** 2
                        + (a.position[2] - b.position[2]) ** 2
                    )
                    prob = max(0, 0.1 - dist * 0.001)
                    if random.random() < prob:
                        itype = "trade"
                        desc = f"Trade route between {a.name} and {b.name}"
                        if a.chaos > 0.5 or b.chaos > 0.5:
                            itype = "explore"
                            desc = f"Explorers from {a.name} venture toward {b.name}"
                        interactions.append(ZoneInteraction(
                            zone_a_id=a.id,
                            zone_b_id=b.id,
                            interaction_type=itype,
                            description=desc,
                        ))

        elapsed = (time.perf_counter() - start) * 1000

        result = TickOutput(
            tick=self._tick,
            zones_updated=zones_updated,
            mutations=mutations,
            interactions=interactions,
            duration_ms=round(elapsed, 2),
            zones_created=zones_created,
            zones_destroyed=zones_destroyed,
        )

        # Record history
        self._history.append({
            "tick": result.tick,
            "duration_ms": result.duration_ms,
            "mutations": len(result.mutations),
            "interactions": len(result.interactions),
        })
        if len(self._history) > 100:
            self._history = self._history[-100:]

        return result

    async def get_tick_history(self, limit: int = 20) -> list[dict]:
        return self._history[-limit:]

    async def reset(self) -> None:
        self.__init__()
