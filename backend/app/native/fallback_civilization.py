"""
Python fallback implementation of the CivilizationWorker contract.

Wraps the existing civilization simulation logic into the contract API
so the rest of the system can use it without depending on the module
implementation language.
"""

import logging
import random
import time

from app.native.contracts import (
    CivilizationWorker,
    CivilizationInput,
    CivilizationOutput,
    Building,
    TaskOutcome,
)

logger = logging.getLogger(__name__)


class CivilizationFallbackWorker(CivilizationWorker):
    """Python fallback that mirrors civilization_engine logic.

    Satisfies the CivilizationWorker contract. A future Rust/Go module
    can replicate this computation at higher throughput.
    """

    def __init__(self):
        self._state: dict = {
            "population": 0,
            "economy": 0.0,
            "stability": 1.0,
            "culture_score": 0.0,
            "cities": 0,
            "technology_level": 1,
            "collapse_risk": False,
            "age": 0,
            "successful_tasks": 0,
            "failed_tasks": 0,
            "buildings": [],
        }

    async def update(self, input_data: CivilizationInput) -> CivilizationOutput:
        """Run one update step."""
        start = time.perf_counter()
        self._state["age"] += 1

        outcome = input_data.task_outcome
        if outcome:
            if outcome.success:
                self._state["successful_tasks"] += 1
                self._state["economy"] += outcome.score / 10
                self._state["population"] = min(
                    self._state["population"] + 0.5, 100
                )
            else:
                self._state["failed_tasks"] += 1
                self._state["economy"] = max(0, self._state["economy"] - 5)
                self._state["population"] = max(
                    0, self._state["population"] - 0.2
                )

        # Recalculate derived values
        total = self._state["successful_tasks"] + self._state["failed_tasks"]
        if total > 0:
            self._state["stability"] = self._state["successful_tasks"] / total

        self._state["culture_score"] = min(
            100, self._state["economy"] * 0.5 + self._state["stability"] * 30
        )
        self._state["technology_level"] = max(
            1, int(self._state["economy"] / 20) + 1
        )

        # Cities
        expected_cities = max(0, int(self._state["economy"] / 50))
        if expected_cities > self._state["cities"]:
            for _ in range(expected_cities - self._state["cities"]):
                self._state["buildings"].append({
                    "type": random.choice(
                        ["research_lab", "data_center", "knowledge_hub", "agent_academy"]
                    ),
                    "level": self._state["technology_level"],
                    "productivity": random.uniform(0.5, 1.0),
                })
            self._state["cities"] = expected_cities

        self._state["collapse_risk"] = (
            self._state["stability"] < 0.3 or self._state["economy"] < 5
        )

        elapsed = (time.perf_counter() - start) * 1000
        return self._build_output(elapsed)

    async def reset(self) -> None:
        self.__init__()

    def get_state_dict(self) -> dict:
        return dict(self._state)

    def _build_output(self, elapsed_ms: float) -> CivilizationOutput:
        era = self._get_era()
        buildings = [
            Building(
                type=b["type"],
                level=b["level"],
                productivity=b["productivity"],
            )
            for b in self._state["buildings"]
        ]
        return CivilizationOutput(
            population=int(self._state["population"]),
            economy=round(self._state["economy"], 2),
            stability=round(self._state["stability"], 3),
            culture_score=round(self._state["culture_score"], 2),
            cities=self._state["cities"],
            technology_level=self._state["technology_level"],
            collapse_risk=self._state["collapse_risk"],
            buildings=buildings,
            era=era,
            processing_time_ms=round(elapsed_ms, 2),
        )

    def _get_era(self) -> str:
        tl = self._state["technology_level"]
        if tl <= 2:
            return "Information Age"
        elif tl <= 4:
            return "AI Age"
        elif tl <= 6:
            return "Singularity Era"
        else:
            return "Transcendent Era"
