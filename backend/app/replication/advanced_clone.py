"""
Advanced Self-Replication — Layer 6: Evolving Organism Replication
Network deployment, versioned replication (v1→v2→v3), clone divergence tracking, rollback system.
From simple copy to evolving organism replication.
"""

import asyncio
import json
import logging
import os
import shutil
import time
import uuid
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field

from app.config import settings
from app.llm.nim_client import nim_client
from app.core.events import broadcast_agent_update

logger = logging.getLogger(__name__)


# ─── Version Management ──────────────────────────────────────


@dataclass
class SystemVersion:
    """A version of the system."""
    version: int = 1
    name: str = "jarvis"
    generation: int = 1
    mutations: list[str] = field(default_factory=list)
    parent_version: Optional[int] = None
    health_score: float = 1.0
    created_at: float = field(default_factory=time.time)
    config_snapshot: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "name": self.name,
            "generation": self.generation,
            "mutations": self.mutations,
            "parent_version": self.parent_version,
            "health_score": self.health_score,
            "created_at": self.created_at,
        }


class VersionManager:
    """Manages system version history and evolution tracking."""

    def __init__(self):
        self._versions: list[SystemVersion] = [SystemVersion()]
        self._current_version_index = 0

    @property
    def current(self) -> SystemVersion:
        return self._versions[self._current_version_index]

    def create_version(self, name: str, mutations: Optional[list[str]] = None) -> SystemVersion:
        """Create a new system version."""
        parent = self.current
        new_version = SystemVersion(
            version=len(self._versions) + 1,
            name=name,
            generation=parent.generation + 1,
            mutations=mutations or [],
            parent_version=parent.version,
            created_at=time.time(),
        )
        self._versions.append(new_version)
        self._current_version_index = len(self._versions) - 1
        logger.info(f"New version created: v{new_version.version} '{name}' (gen {new_version.generation})")
        return new_version

    def rollback_to(self, version_number: int) -> Optional[SystemVersion]:
        """Rollback to a previous version."""
        for i, v in enumerate(self._versions):
            if v.version == version_number:
                self._current_version_index = i
                logger.info(f"Rolled back to v{version_number}")
                return v
        logger.warning(f"Version {version_number} not found for rollback")
        return None

    def get_version(self, version_number: int) -> Optional[SystemVersion]:
        for v in self._versions:
            if v.version == version_number:
                return v
        return None

    def get_version_tree(self) -> list[dict]:
        """Get the evolution tree of all versions."""
        return [v.to_dict() for v in self._versions]

    def calculate_divergence(self, version_a: int, version_b: int) -> float:
        """Calculate divergence score between two versions."""
        va = self.get_version(version_a)
        vb = self.get_version(version_b)
        if not va or not vb:
            return 0.0

        # Simple divergence based on generation gap
        gen_gap = abs(va.generation - vb.generation)
        mutation_diff = len(set(va.mutations) ^ set(vb.mutations))
        return min(1.0, (gen_gap * 0.1) + (mutation_diff * 0.05))


# ─── Divergence Tracker ──────────────────────────────────────


@dataclass
class DivergenceRecord:
    """Tracks how a clone has diverged from its parent."""
    clone_id: str = ""
    parent_version: int = 0
    clone_version: int = 0
    divergence_score: float = 0.0
    diverged_components: list[str] = field(default_factory=list)
    detected_at: float = field(default_factory=time.time)
    resolved: bool = False

    def to_dict(self) -> dict:
        return {
            "clone_id": self.clone_id,
            "parent_version": self.parent_version,
            "clone_version": self.clone_version,
            "divergence_score": self.divergence_score,
            "diverged_components": self.diverged_components,
            "detected_at": self.detected_at,
            "resolved": self.resolved,
        }


class DivergenceTracker:
    """Tracks how clones diverge from their parent over time."""

    def __init__(self):
        self._records: list[DivergenceRecord] = []

    def track_divergence(self, clone_id: str, parent_version: int,
                         clone_version: int, components: list[str]) -> DivergenceRecord:
        """Record a divergence event."""
        score = min(1.0, len(components) * 0.1)
        record = DivergenceRecord(
            clone_id=clone_id,
            parent_version=parent_version,
            clone_version=clone_version,
            divergence_score=score,
            diverged_components=components,
        )
        self._records.append(record)
        logger.info(f"Divergence tracked: {clone_id} (score={score:.2f})")
        return record

    def get_divergence_history(self) -> list[dict]:
        return [r.to_dict() for r in self._records]


# ─── Network Deployer ────────────────────────────────────────


class DeploymentStatus(Enum):
    PENDING = "pending"
    DEPLOYING = "deploying"
    RUNNING = "running"
    FAILED = "failed"
    STOPPED = "stopped"
    ROLLED_BACK = "rolled_back"


@dataclass
class Deployment:
    """A deployment of a system clone."""
    id: str = field(default_factory=lambda: f"deploy-{uuid.uuid4().hex[:8]}")
    instance_name: str = ""
    version: int = 1
    status: DeploymentStatus = DeploymentStatus.PENDING
    host: str = "localhost"
    port: int = 8000
    config: dict = field(default_factory=dict)
    health_check_url: str = ""
    deployed_at: float = 0.0
    last_heartbeat: float = 0.0

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "instance_name": self.instance_name,
            "version": self.version,
            "status": self.status.value,
            "host": self.host,
            "port": self.port,
            "health_check_url": self.health_check_url,
            "deployed_at": self.deployed_at,
        }


class NetworkDeployer:
    """Deploys cloned instances across the network."""

    def __init__(self):
        self._deployments: dict[str, Deployment] = {}
        self._base_port = 8100

    async def deploy(self, instance_name: str, version: SystemVersion,
                     config: Optional[dict] = None) -> Deployment:
        """Deploy a new instance."""
        port = self._base_port + len(self._deployments)

        deployment = Deployment(
            instance_name=instance_name,
            version=version.version,
            status=DeploymentStatus.DEPLOYING,
            port=port,
            config=config or {},
            health_check_url=f"http://localhost:{port}/",
            deployed_at=time.time(),
        )

        # Simulate deployment (in production, would use Docker SDK)
        await asyncio.sleep(0.5)

        deployment.status = DeploymentStatus.RUNNING
        deployment.last_heartbeat = time.time()
        self._deployments[deployment.id] = deployment

        logger.info(f"Deployed {instance_name} on port {port} (v{version.version})")

        await broadcast_agent_update(
            "network_deployer", "instance_deployed",
            instance_name=instance_name,
            version=version.version,
            port=port,
        )

        return deployment

    async def stop_instance(self, deploy_id: str) -> bool:
        """Stop a deployed instance."""
        deploy = self._deployments.get(deploy_id)
        if deploy:
            deploy.status = DeploymentStatus.STOPPED
            return True
        return False

    async def health_check(self, deploy_id: str) -> bool:
        """Check if a deployed instance is healthy."""
        deploy = self._deployments.get(deploy_id)
        if not deploy or deploy.status != DeploymentStatus.RUNNING:
            return False

        # Simulate health check
        import random
        healthy = random.random() > 0.1  # 90% healthy
        if healthy:
            deploy.last_heartbeat = time.time()
        return healthy

    def get_all_deployments(self) -> list[dict]:
        return [d.to_dict() for d in self._deployments.values()]

    def get_deployment(self, deploy_id: str) -> Optional[Deployment]:
        return self._deployments.get(deploy_id)


# ─── Rollback System ─────────────────────────────────────────


class RollbackSystem:
    """Manages rollback operations for failed deployments."""

    def __init__(self, version_mgr: VersionManager):
        self._version_mgr = version_mgr
        self._rollback_history: list[dict] = []

    async def rollback_deployment(self, deployment: Deployment,
                                  target_version: Optional[int] = None) -> dict:
        """Rollback a deployment to a previous version."""
        target = target_version or (deployment.version - 1)
        version = self._version_mgr.get_version(target)

        if not version:
            return {"success": False, "error": f"Version {target} not found"}

        # Simulate rollback
        await asyncio.sleep(0.3)

        deployment.version = target
        deployment.status = DeploymentStatus.ROLLED_BACK

        record = {
            "deployment_id": deployment.id,
            "instance_name": deployment.instance_name,
            "from_version": deployment.version,
            "to_version": target,
            "timestamp": time.time(),
        }
        self._rollback_history.append(record)

        logger.info(f"Rolled back {deployment.instance_name} to v{target}")
        return {"success": True, "rollback": record}

    def get_rollback_history(self) -> list[dict]:
        return self._rollback_history


# ─── Advanced Clone Orchestrator ─────────────────────────────


class AdvancedCloneEngine:
    """Complete advanced self-replication system."""

    def __init__(self):
        self.version_manager = VersionManager()
        self.divergence_tracker = DivergenceTracker()
        self.network_deployer = NetworkDeployer()
        self.rollback_system = RollbackSystem(self.version_manager)

    async def replicate(self, name: str, mutations: Optional[list[str]] = None) -> dict:
        """Full replication flow: version → deploy → track."""
        # 1. Create new version
        version = self.version_manager.create_version(name, mutations)

        # 2. Deploy
        deployment = await self.network_deployer.deploy(name, version)

        # 3. Track initial divergence
        self.divergence_tracker.track_divergence(
            clone_id=deployment.id,
            parent_version=version.parent_version or 1,
            clone_version=version.version,
            components=["config", "deployment"],
        )

        return {
            "version": version.to_dict(),
            "deployment": deployment.to_dict(),
            "status": "replicated",
        }

    async def evolve_config(self, current_config: dict) -> dict:
        """Evolve system configuration through LLM mutation."""
        response = await nim_client.structured_response(
            prompt=f"""Evolve this AI system configuration. Suggest beneficial mutations:
            
Current config:
{json.dumps(current_config, indent=2)}

Suggest improvements for:
1. Agent behaviors and capabilities
2. Memory weights and decay rates
3. Exploration vs exploitation balance
4. New features to add

Return as JSON with 'mutations' (list of strings) and 'new_config' (updated config object).""",
            system_prompt="You are a system evolution engineer. Suggest beneficial mutations for self-improvement.",
        )

        mutations = response.get("mutations", ["System config evolved"]) if isinstance(response, dict) else ["Config evolved"]
        return {"mutations": mutations, "new_config": response}

    def get_full_status(self) -> dict:
        """Get complete replication system status."""
        return {
            "version_tree": self.version_manager.get_version_tree(),
            "current_version": self.version_manager.current.to_dict(),
            "deployments": self.network_deployer.get_all_deployments(),
            "divergence_history": self.divergence_tracker.get_divergence_history()[-10:],
            "rollback_history": self.rollback_system.get_rollback_history()[-10:],
        }


# ─── Singleton ───────────────────────────────────────────────

advanced_clone_engine = AdvancedCloneEngine()
version_manager = VersionManager()
divergence_tracker = DivergenceTracker()
network_deployer = NetworkDeployer()
rollback_system = RollbackSystem(version_manager)
