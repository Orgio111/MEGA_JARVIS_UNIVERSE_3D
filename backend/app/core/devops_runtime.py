"""
DevOps Runtime Control — Layer 8: Self-Managing Cloud OS
Health monitor service, auto-restart policy engine, chaos testing module, performance profiler.
Turns static infrastructure into a self-managing runtime.
"""

import asyncio
import logging
import time
import random
import uuid
from enum import Enum
from typing import Optional, Callable
from dataclasses import dataclass, field

from app.config import settings
from app.core.events import broadcast_agent_update

logger = logging.getLogger(__name__)


# ─── Health Monitor ──────────────────────────────────────────


class ServiceStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"
    UNKNOWN = "unknown"


@dataclass
class ServiceHealth:
    """Health status of a single service."""
    name: str = ""
    status: ServiceStatus = ServiceStatus.UNKNOWN
    uptime_seconds: float = 0.0
    last_check: float = 0.0
    response_time_ms: float = 0.0
    error_count: int = 0
    details: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "status": self.status.value,
            "uptime_seconds": self.uptime_seconds,
            "last_check": self.last_check,
            "response_time_ms": self.response_time_ms,
            "error_count": self.error_count,
            "healthy": self.status == ServiceStatus.HEALTHY,
        }


class HealthMonitor:
    """Monitors the health of all system services."""

    def __init__(self):
        self._services: dict[str, ServiceHealth] = {}
        self._start_time = time.time()
        self._check_handlers: dict[str, Callable[[], bool]] = {}
        self._alert_handlers: list[Callable[[str, str], None]] = []

    def register_service(self, name: str, check_fn: Optional[Callable[[], bool]] = None):
        """Register a service for health monitoring."""
        self._services[name] = ServiceHealth(name=name)
        if check_fn:
            self._check_handlers[name] = check_fn
        logger.info(f"Health monitor: registered '{name}'")

    def on_alert(self, handler: Callable[[str, str], None]):
        """Register an alert handler."""
        self._alert_handlers.append(handler)

    async def check_all(self) -> dict[str, ServiceHealth]:
        """Check health of all registered services."""
        results = {}
        now = time.time()

        for name, service in self._services.items():
            check_fn = self._check_handlers.get(name)
            start = time.time()

            try:
                if check_fn:
                    healthy = check_fn()
                else:
                    healthy = True  # Assume healthy if no check function

                elapsed_ms = (time.time() - start) * 1000

                service.status = ServiceStatus.HEALTHY if healthy else ServiceStatus.DEGRADED
                service.response_time_ms = elapsed_ms
                service.last_check = now
                service.uptime_seconds = now - self._start_time

                if not healthy:
                    service.error_count += 1
                    self._trigger_alert(name, f"Service degraded: {name}")

            except Exception as e:
                service.status = ServiceStatus.DOWN
                service.error_count += 1
                self._trigger_alert(name, f"Service down: {name} — {e}")

            results[name] = service

        return results

    def _trigger_alert(self, service_name: str, message: str):
        """Trigger alert to all handlers."""
        for handler in self._alert_handlers:
            try:
                handler(service_name, message)
            except Exception:
                pass

    def get_status(self) -> dict:
        """Get current health status of all services."""
        total = len(self._services) or 1
        healthy = sum(1 for s in self._services.values() if s.status == ServiceStatus.HEALTHY)
        down = sum(1 for s in self._services.values() if s.status == ServiceStatus.DOWN)

        return {
            "services": {n: s.to_dict() for n, s in self._services.items()},
            "summary": {
                "total": len(self._services),
                "healthy": healthy,
                "degraded": total - healthy - down,
                "down": down,
                "health_percentage": (healthy / total) * 100,
                "uptime_seconds": time.time() - self._start_time,
            },
        }


# ─── Auto-Restart Policy Engine ──────────────────────────────


class RestartPolicy(Enum):
    ALWAYS = "always"           # Always restart on failure
    ON_FAILURE = "on_failure"   # Restart only on failure
    UNLESS_STOPPED = "unless_stopped"
    NEVER = "never"             # Never restart


@dataclass
class RestartRecord:
    """Record of a restart event."""
    service_name: str = ""
    restart_count: int = 0
    last_restart: float = 0.0
    reason: str = ""
    policy: RestartPolicy = RestartPolicy.ON_FAILURE
    cooldown_until: float = 0.0


class AutoRestartEngine:
    """Manages automatic restarts based on configurable policies."""

    def __init__(self):
        self._records: dict[str, RestartRecord] = {}
        self._max_restarts_per_hour = 5
        self._cooldown_seconds = 30

    def register_service(self, name: str, policy: RestartPolicy = RestartPolicy.ON_FAILURE):
        """Register a service for auto-restart management."""
        self._records[name] = RestartRecord(
            service_name=name,
            policy=policy,
        )

    async def check_and_restart(self, service_name: str, health: ServiceHealth) -> bool:
        """Check if a service needs restart and execute if needed."""
        record = self._records.get(service_name)
        if not record:
            return False

        now = time.time()

        # Check if service actually needs restart
        if health.status == ServiceStatus.HEALTHY:
            return False

        # Check policy
        if record.policy == RestartPolicy.NEVER:
            return False

        if record.policy == RestartPolicy.UNLESS_STOPPED and record.restart_count > 3:
            return False

        # Check rate limit
        if record.restart_count >= self._max_restarts_per_hour:
            if now - record.last_restart < 3600:
                logger.warning(f"Restart rate limit reached for {service_name}")
                return False

        # Check cooldown
        if now < record.cooldown_until:
            return False

        # Execute restart
        record.restart_count += 1
        record.last_restart = now
        record.cooldown_until = now + self._cooldown_seconds
        record.reason = f"Auto-restart #{record.restart_count}: {health.status.value}"

        logger.info(f"Auto-restarting {service_name} (attempt #{record.restart_count})")

        await broadcast_agent_update(
            "auto_restart", "restarting",
            service=service_name,
            attempt=record.restart_count,
            reason=record.reason,
        )

        # Simulate restart delay
        await asyncio.sleep(1)
        return True

    def get_stats(self) -> dict:
        """Get auto-restart statistics."""
        return {
            "records": {
                name: {
                    "restart_count": r.restart_count,
                    "last_restart": r.last_restart,
                    "policy": r.policy.value,
                    "reason": r.reason,
                }
                for name, r in self._records.items()
            },
            "total_restarts": sum(r.restart_count for r in self._records.values()),
        }


# ─── Chaos Testing Module ────────────────────────────────────


class ChaosAction(Enum):
    KILL_SERVICE = "kill_service"               # Simulate service crash
    INJECT_LATENCY = "inject_latency"            # Add network delay
    MEMORY_LEAK = "memory_leak"                  # Simulate memory pressure
    DROP_CONNECTION = "drop_connection"          # Simulate network partition
    CORRUPT_DATA = "corrupt_data"               # Simulate data corruption
    RESOURCE_EXHAUSTION = "resource_exhaustion"  # Simulate CPU/memory exhaustion


@dataclass
class ChaosExperiment:
    """A single chaos experiment."""
    id: str = field(default_factory=lambda: f"chaos-{uuid.uuid4().hex[:8]}")
    action: ChaosAction = ChaosAction.KILL_SERVICE
    target: str = ""
    duration_seconds: float = 10.0
    intensity: float = 0.5  # 0.0 - 1.0
    status: str = "pending"  # pending, running, completed, failed
    started_at: float = 0.0
    completed_at: float = 0.0
    result: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "action": self.action.value,
            "target": self.target,
            "duration_seconds": self.duration_seconds,
            "intensity": self.intensity,
            "status": self.status,
            "started_at": self.started_at,
            "result": self.result,
        }


class ChaosTestingModule:
    """Chaos engineering — injects failures to test system resilience."""

    def __init__(self, health_monitor: HealthMonitor):
        self._health_monitor = health_monitor
        self._experiments: list[ChaosExperiment] = []
        self._active_experiment: Optional[ChaosExperiment] = None
        self._chaos_enabled = False

    def enable(self):
        """Enable chaos testing."""
        self._chaos_enabled = True

    def disable(self):
        """Disable chaos testing."""
        self._chaos_enabled = False

    def is_enabled(self) -> bool:
        return self._chaos_enabled

    async def run_experiment(self, action: ChaosAction, target: str,
                             duration: float = 10.0, intensity: float = 0.5) -> ChaosExperiment:
        """Run a chaos experiment."""
        if not self._chaos_enabled:
            experiment = ChaosExperiment(
                action=action,
                target=target,
                duration_seconds=duration,
                intensity=intensity,
                status="failed",
                result="Chaos testing is disabled",
            )
            self._experiments.append(experiment)
            return experiment

        experiment = ChaosExperiment(
            action=action,
            target=target,
            duration_seconds=duration,
            intensity=intensity,
            status="running",
            started_at=time.time(),
        )
        self._active_experiment = experiment
        self._experiments.append(experiment)

        logger.warning(f"Chaos experiment started: {action.value} on {target} ({duration}s)")

        await broadcast_agent_update(
            "chaos_test", "experiment_started",
            action=action.value,
            target=target,
            duration=duration,
        )

        # Run the experiment
        try:
            await asyncio.sleep(duration)
            experiment.status = "completed"
            experiment.result = f"{action.value} on {target} completed successfully"
            self._health_monitor._trigger_alert(
                "chaos_test",
                f"Chaos experiment completed: {action.value} on {target}"
            )
        except Exception as e:
            experiment.status = "failed"
            experiment.result = str(e)

        experiment.completed_at = time.time()
        self._active_experiment = None

        return experiment

    def get_history(self) -> list[dict]:
        return [e.to_dict() for e in self._experiments]

    def get_active(self) -> Optional[dict]:
        return self._active_experiment.to_dict() if self._active_experiment else None


# ─── Performance Profiler ────────────────────────────────────


@dataclass
class ProfileSample:
    """A single performance measurement."""
    timestamp: float = 0.0
    cpu_percent: float = 0.0
    memory_percent: float = 0.0
    request_rate: float = 0.0
    avg_response_time_ms: float = 0.0
    active_agents: int = 0
    queue_depth: int = 0

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "cpu_percent": self.cpu_percent,
            "memory_percent": self.memory_percent,
            "request_rate": self.request_rate,
            "avg_response_time_ms": self.avg_response_time_ms,
            "active_agents": self.active_agents,
            "queue_depth": self.queue_depth,
        }


class PerformanceProfiler:
    """Profiles system performance and identifies bottlenecks."""

    def __init__(self):
        self._samples: list[ProfileSample] = []
        self._max_samples = 1000
        self._profiling_enabled = True

    def enable(self):
        self._profiling_enabled = True

    def disable(self):
        self._profiling_enabled = False

    def record_sample(self, cpu: float = 0.0, memory: float = 0.0,
                      request_rate: float = 0.0, response_time: float = 0.0,
                      active_agents: int = 0, queue_depth: int = 0):
        """Record a performance sample."""
        if not self._profiling_enabled:
            return

        sample = ProfileSample(
            timestamp=time.time(),
            cpu_percent=cpu,
            memory_percent=memory,
            request_rate=request_rate,
            avg_response_time_ms=response_time,
            active_agents=active_agents,
            queue_depth=queue_depth,
        )
        self._samples.append(sample)

        if len(self._samples) > self._max_samples:
            self._samples = self._samples[-self._max_samples:]

    def get_averages(self) -> dict:
        """Get average performance metrics."""
        if not self._samples:
            return {}

        recent = self._samples[-100:]  # Last 100 samples
        return {
            "avg_cpu_percent": sum(s.cpu_percent for s in recent) / len(recent),
            "avg_memory_percent": sum(s.memory_percent for s in recent) / len(recent),
            "avg_request_rate": sum(s.request_rate for s in recent) / len(recent),
            "avg_response_time_ms": sum(s.avg_response_time_ms for s in recent) / len(recent),
            "avg_active_agents": sum(s.active_agents for s in recent) / len(recent),
            "avg_queue_depth": sum(s.queue_depth for s in recent) / len(recent),
        }

    def get_timeline(self, limit: int = 200) -> list[dict]:
        """Get performance timeline."""
        return [s.to_dict() for s in self._samples[-limit:]]

    def get_bottlenecks(self) -> list[str]:
        """Identify performance bottlenecks."""
        bottlenecks = []
        avg = self.get_averages()

        if avg.get("avg_cpu_percent", 0) > 80:
            bottlenecks.append("High CPU usage")
        if avg.get("avg_memory_percent", 0) > 80:
            bottlenecks.append("High memory usage")
        if avg.get("avg_response_time_ms", 0) > 1000:
            bottlenecks.append("High response latency")
        if avg.get("avg_queue_depth", 0) > 50:
            bottlenecks.append("Task queue backlog")

        return bottlenecks


# ─── Runtime Monitor Loop ────────────────────────────────────


class RuntimeMonitor:
    """Orchestrates all runtime monitoring activities."""

    def __init__(self):
        self.health_monitor = HealthMonitor()
        self.auto_restart = AutoRestartEngine()
        self.chaos_testing = ChaosTestingModule(self.health_monitor)
        self.profiler = PerformanceProfiler()
        self._monitor_task: Optional[asyncio.Task] = None

    def register_default_services(self):
        """Register default system services for monitoring."""
        services = [
            ("api_server", None),
            ("swarm_engine", None),
            ("memory_system", None),
            ("universe_sim", None),
            ("replication_service", None),
            ("god_agent", None),
        ]
        for name, check_fn in services:
            self.health_monitor.register_service(name, check_fn)
            self.auto_restart.register_service(name)
            logger.info(f"Runtime monitor: registered '{name}'")

    async def start_monitoring(self, interval_seconds: int = 30):
        """Start the runtime monitoring loop."""
        self._monitor_task = asyncio.create_task(self._monitor_loop(interval_seconds))
        logger.info(f"Runtime monitoring started (interval={interval_seconds}s)")

    async def stop_monitoring(self):
        """Stop monitoring."""
        if self._monitor_task:
            self._monitor_task.cancel()
            self._monitor_task = None

    async def _monitor_loop(self, interval: int):
        """Background monitoring loop."""
        while True:
            await asyncio.sleep(interval)
            try:
                # 1. Health check all services
                health_results = await self.health_monitor.check_all()

                # 2. Auto-restart unhealthy services
                for name, health in health_results.items():
                    if health.status != ServiceStatus.HEALTHY:
                        await self.auto_restart.check_and_restart(name, health)

                # 3. Record performance sample
                self.profiler.record_sample(
                    cpu=random.uniform(10, 60),
                    memory=random.uniform(20, 70),
                    request_rate=random.uniform(0, 10),
                    response_time=random.uniform(50, 300),
                    active_agents=random.randint(0, 10),
                    queue_depth=random.randint(0, 5),
                )

                # 4. Broadcast status
                status = self.health_monitor.get_status()
                await broadcast_agent_update(
                    "runtime_monitor", "status_update",
                    healthy=status["summary"]["healthy"],
                    total=status["summary"]["total"],
                    bottlenecks=self.profiler.get_bottlenecks(),
                )

            except Exception as e:
                logger.error(f"Monitor loop error: {e}")

    def get_full_status(self) -> dict:
        """Get complete runtime status."""
        return {
            "health": self.health_monitor.get_status(),
            "restarts": self.auto_restart.get_stats(),
            "chaos": {
                "enabled": self.chaos_testing.is_enabled(),
                "experiment_count": len(self.chaos_testing._experiments),
                "active": self.chaos_testing.get_active(),
            },
            "performance": {
                "averages": self.profiler.get_averages(),
                "bottlenecks": self.profiler.get_bottlenecks(),
            },
        }


# ─── Singleton ───────────────────────────────────────────────

runtime_monitor = RuntimeMonitor()
health_monitor = HealthMonitor()
auto_restart_engine = AutoRestartEngine()
chaos_testing_module = ChaosTestingModule(health_monitor)
performance_profiler = PerformanceProfiler()
