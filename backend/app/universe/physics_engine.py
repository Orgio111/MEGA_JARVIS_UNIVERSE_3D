"""
Universe Physics Engine — memory-driven 3D world simulation.
Converts memory patterns into gravitational fields, terrain topology, and cosmic phenomena.
"""

import math
import random
import logging
from typing import Optional

from app.config import settings
from app.memory.qdrant_client import memory_client

logger = logging.getLogger(__name__)


class UniversePhysics:
    """Memory-driven physics engine for the 3D universe.
    
    Memory patterns directly influence:
    - Gravity fields (success → stable, failure → chaotic)
    - Terrain topology (smooth vs spiky)
    - Space expansion/contraction
    - Cosmic phenomena (stars, black holes, nebulae)
    """

    def __init__(self):
        self.state = {
            "age": 0,
            "gravity": settings.UNIVERSE_GRAVITY_BASE,
            "chaos": settings.UNIVERSE_CHAOS_FACTOR,
            "stability": 1.0,
            "expansion_rate": 0.01,
            "complexity": 0.5,
            "dimensions": 3,
            "temperature": 0.7,
            "civilizations": 0,
        }

    def update(self, memories: Optional[list] = None):
        """Update universe physics based on memory patterns."""
        if not memories:
            memories = memory_client.search("", limit=20)

        if not memories:
            return self.state

        # Calculate success and failure ratios
        scores = [m.get("score", 50) for m in memories]
        success_count = sum(1 for s in scores if s > 80)
        failure_count = sum(1 for s in scores if s < 40)

        total = len(scores) or 1

        success_rate = success_count / total
        failure_rate = failure_count / total
        avg_score = sum(scores) / total

        # Gravity: success pulls things together, failure creates chaos
        self.state["gravity"] = settings.UNIVERSE_GRAVITY_BASE + (
            success_rate * 0.02 - failure_rate * 0.03
        )

        # Chaos: driven by failure rate
        self.state["chaos"] = settings.UNIVERSE_CHAOS_FACTOR + (
            failure_rate * 0.1 - success_rate * 0.02
        )
        self.state["chaos"] = max(0, min(1, self.state["chaos"]))

        # Stability: inverse of chaos
        self.state["stability"] = 1.0 - self.state["chaos"]

        # Expansion: success expands the universe
        self.state["expansion_rate"] = 0.01 + success_rate * 0.02 - failure_rate * 0.01
        self.state["expansion_rate"] = max(0, self.state["expansion_rate"])

        # Complexity: high scores increase complexity
        self.state["complexity"] = min(1.0, 0.3 + avg_score / 100 * 0.7)

        # Temperature: energy level of the universe
        self.state["temperature"] = 0.3 + avg_score / 100 * 0.7

        # Age
        self.state["age"] += 1

        return self.state

    def get_terrain_parameters(self) -> dict:
        """Get terrain generation parameters based on universe state."""
        return {
            "height": self.state["gravity"] * 100,
            "roughness": self.state["chaos"] * 5,
            "density": self.state["complexity"] * 10,
            "expansion": self.state["expansion_rate"] * 100,
            "color_intensity": self.state["temperature"],
        }

    def get_emotion(self) -> str:
        """Get the global emotional state of the universe."""
        if self.state["chaos"] > 0.7:
            return "fear"
        if self.state["stability"] > 0.8:
            return "calm"
        if self.state["expansion_rate"] > 0.05:
            return "joy"
        if self.state["complexity"] > 0.7:
            return "curiosity"
        return "focus"

    def get_phenomena(self) -> list:
        """Generate cosmic phenomena based on universe state."""
        phenomena = []

        if self.state["chaos"] > 0.6:
            phenomena.append({
                "type": "black_hole",
                "intensity": self.state["chaos"],
                "position": [
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                ],
            })

        if self.state["stability"] > 0.7:
            phenomena.append({
                "type": "galaxy",
                "intensity": self.state["stability"],
                "position": [
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                ],
            })

        if self.state["complexity"] > 0.6:
            phenomena.append({
                "type": "nebula",
                "intensity": self.state["complexity"],
                "position": [
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                    random.uniform(-10, 10),
                ],
            })

        return phenomena

    def get_state(self) -> dict:
        """Get full universe state for the frontend."""
        return {
            **self.state,
            "emotion": self.get_emotion(),
            "terrain": self.get_terrain_parameters(),
            "phenomena": self.get_phenomena(),
        }

    def reset(self):
        """Reset universe to initial state."""
        self.__init__()


universe_physics = UniversePhysics()
