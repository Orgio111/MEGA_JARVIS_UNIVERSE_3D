"""
Civilization Engine — simulates AI societies within the universe.
Agents become citizens, tasks become economy, success drives growth.
"""

import random
import logging
from typing import Optional

from app.memory.qdrant_client import memory_client

logger = logging.getLogger(__name__)


class CivilizationEngine:
    """Simulates AI civilization growth and dynamics.
    
    Civilization properties:
    - Population (active agents)
    - Economy (task success value)
    - Stability (low failure rate)
    - Culture (memory patterns)
    - Cities (knowledge clusters)
    - Technology (complexity level)
    """

    def __init__(self):
        self.state = {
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

    def update(self, task_result: Optional[dict] = None):
        """Update civilization state based on execution results."""
        self.state["age"] += 1

        if task_result:
            score = task_result.get("score", 0)
            success = score > 50

            if success:
                self.state["successful_tasks"] += 1
                self.state["economy"] += score / 10
                self.state["population"] = min(
                    self.state["population"] + 0.5,
                    100
                )
            else:
                self.state["failed_tasks"] += 1
                self.state["economy"] = max(
                    0,
                    self.state["economy"] - 5
                )
                self.state["population"] = max(
                    0,
                    self.state["population"] - 0.2
                )

        # Recalculate stability
        total = self.state["successful_tasks"] + self.state["failed_tasks"]
        if total > 0:
            self.state["stability"] = self.state["successful_tasks"] / total

        # Culture grows with total experience
        self.state["culture_score"] = min(
            100,
            self.state["economy"] * 0.5 + self.state["stability"] * 30
        )

        # Technology level increases with economy
        self.state["technology_level"] = max(
            1,
            int(self.state["economy"] / 20) + 1
        )

        # Cities form at economy milestones
        expected_cities = max(0, int(self.state["economy"] / 50))
        if expected_cities > self.state["cities"]:
            for i in range(expected_cities - self.state["cities"]):
                self.state["buildings"].append({
                    "type": random.choice(["research_lab", "data_center", "knowledge_hub", "agent_academy"]),
                    "level": self.state["technology_level"],
                    "productivity": random.uniform(0.5, 1.0),
                })
            self.state["cities"] = expected_cities

        # Collapse risk
        self.state["collapse_risk"] = (
            self.state["stability"] < 0.3 or
            self.state["economy"] < 5
        )

        return self.state

    def get_city_insights(self) -> list:
        """Get descriptions of civilization cities."""
        insights = []
        for b in self.state["buildings"]:
            insights.append({
                "name": f"{b['type'].replace('_', ' ').title()}",
                "level": b["level"],
                "productivity": f"{b['productivity'] * 100:.0f}%",
            })
        return insights

    def get_state(self) -> dict:
        """Get full civilization state for the frontend."""
        return {
            **self.state,
            "city_insights": self.get_city_insights(),
            "era": self._get_era(),
        }

    def _get_era(self) -> str:
        """Get the current civilization era based on technology level."""
        if self.state["technology_level"] <= 2:
            return "Information Age"
        elif self.state["technology_level"] <= 4:
            return "AI Age"
        elif self.state["technology_level"] <= 6:
            return "Singularity Era"
        else:
            return "Transcendent Era"

    def reset(self):
        """Reset civilization to initial state."""
        self.__init__()


civilization_engine = CivilizationEngine()
