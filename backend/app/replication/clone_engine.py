"""
Self-Replication Engine — clones the system to spawn new instances.
Enables distributed AI civilization growth and scaling.
"""

import asyncio
import logging
import os
import shutil
from typing import Optional

from app.config import settings
from app.llm.nim_client import nim_client

logger = logging.getLogger(__name__)


class CloneEngine:
    """System self-replication and cloning engine."""

    def __init__(self):
        self.instances = {}

    async def clone_system(self, name: str = "jarvis-replica") -> dict:
        """Clone the entire system to a new instance."""
        source = os.path.abspath(".")
        target = os.path.join(settings.REPLICATION_BASE_PATH, name)

        logger.info(f"Cloning system from {source} to {target}")

        try:
            # Create replica directory
            os.makedirs(target, exist_ok=True)

            # Copy backend
            shutil.copytree(
                os.path.join(source, "backend"),
                os.path.join(target, "backend"),
                dirs_exist_ok=True,
            )

            # Copy infra
            if os.path.exists(os.path.join(source, "infra")):
                shutil.copytree(
                    os.path.join(source, "infra"),
                    os.path.join(target, "infra"),
                    dirs_exist_ok=True,
                )

            # Mutate config for new instance
            config_mutation = self._generate_mutation(name)

            self.instances[name] = {
                "path": target,
                "status": "cloned",
                "config_mutation": config_mutation,
                "created_at": asyncio.get_event_loop().time(),
            }

            return {
                "status": "cloned",
                "name": name,
                "path": target,
                "mutation": config_mutation,
            }

        except Exception as e:
            logger.error(f"Clone failed: {e}")
            return {"status": "failed", "error": str(e)}

    def _generate_mutation(self, instance_name: str) -> dict:
        """Generate configuration mutations for the cloned instance."""
        return {
            "instance_name": instance_name,
            "agent_count_bonus": 2,
            "memory_weight_multiplier": 1.1,
            "exploration_rate_increase": 0.05,
            "architecture_version": 5,
        }

    async def should_replicate(self, metrics: dict) -> bool:
        """Determine if the system should self-replicate based on metrics."""
        load = metrics.get("load", 0)
        complexity = metrics.get("complexity", 0)
        innovation = metrics.get("innovation_score", 0)

        if load > settings.REPLICATION_THRESHOLD_LOAD:
            return True
        if complexity > 0.7:
            return True
        if innovation > 0.9:
            return True

        return False

    async def deploy_instance(self, name: str) -> dict:
        """Deploy a cloned instance (simulated Docker compose up)."""
        instance = self.instances.get(name)
        if not instance:
            return {"status": "failed", "error": "Instance not found"}

        instance["status"] = "deploying"

        # Simulate deployment
        await asyncio.sleep(1)

        instance["status"] = "running"
        return {"status": "deployed", "name": name, "url": f"http://localhost:{8100 + len(self.instances)}"}

    def get_all_instances(self) -> dict:
        """Get all cloned instances."""
        return {
            name: {"status": info["status"], "path": info["path"]}
            for name, info in self.instances.items()
        }

    async def evolve_system_config(self, config: dict) -> dict:
        """Evolve system configuration through mutation."""
        response = await nim_client.structured_response(
            prompt=f"""Evolve this AI system configuration:

Current config:
{config}

Suggest improvements for:
- Agent behaviors
- Memory weights
- Exploration rates
- Architecture version""",
            system_prompt="You are a system evolution engineer. Suggest beneficial mutations.",
        )
        return response if isinstance(response, dict) else config


clone_engine = CloneEngine()
