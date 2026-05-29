"""
God Meta-Loop — Layer 5: System-Level Evolution Controller
Self-modification permissions, system KPI monitoring, auto-replication triggers, risk control/sandbox.
Turns the God Agent from a decision-maker into a full evolution controller.
"""

import asyncio
import logging
import time
import uuid
from enum import Enum
from typing import Optional, Callable
from dataclasses import dataclass, field

from app.config import settings
from app.llm.nim_client import nim_client
from app.core.events import broadcast_agent_update

logger = logging.getLogger(__name__)


# ─── Permission System ───────────────────────────────────────


class Permission(Enum):
    MODIFY_AGENT_CODE = "modify_agent_code"
    MODIFY_SYSTEM_CONFIG = "modify_system_config"
    SPAWN_NEW_AGENTS = "spawn_new_agents"
    REPLICATE_SYSTEM = "replicate_system"
    MODIFY_MEMORY = "modify_memory"
    RESET_UNIVERSE = "reset_universe"
    EXECUTE_SYSTEM_COMMANDS = "execute_system_commands"
    MODIFY_PERMISSIONS = "modify_permissions"
    SANDBOX_ESCAPE = "sandbox_escape"


class PermissionLevel(Enum):
    FULL_ACCESS = "full_access"           # Can do anything
    RESTRICTED = "restricted"             # Needs approval for dangerous ops
    SAFE_MODE = "safe_mode"               # Only safe operations
    OBSERVE_ONLY = "observe_only"         # Can only observe


# Permission → minimum level required
PERMISSION_MATRIX: dict[Permission, PermissionLevel] = {
    Permission.MODIFY_AGENT_CODE: PermissionLevel.RESTRICTED,
    Permission.MODIFY_SYSTEM_CONFIG: PermissionLevel.RESTRICTED,
    Permission.SPAWN_NEW_AGENTS: PermissionLevel.RESTRICTED,
    Permission.REPLICATE_SYSTEM: PermissionLevel.RESTRICTED,
    Permission.MODIFY_MEMORY: PermissionLevel.FULL_ACCESS,
    Permission.RESET_UNIVERSE: PermissionLevel.FULL_ACCESS,
    Permission.EXECUTE_SYSTEM_COMMANDS: PermissionLevel.RESTRICTED,
    Permission.MODIFY_PERMISSIONS: PermissionLevel.FULL_ACCESS,
    Permission.SANDBOX_ESCAPE: PermissionLevel.FULL_ACCESS,
}

# Risk levels for permissions
RISK_SCORES: dict[Permission, float] = {
    Permission.MODIFY_AGENT_CODE: 0.7,
    Permission.MODIFY_SYSTEM_CONFIG: 0.8,
    Permission.SPAWN_NEW_AGENTS: 0.5,
    Permission.REPLICATE_SYSTEM: 0.9,
    Permission.MODIFY_MEMORY: 0.3,
    Permission.RESET_UNIVERSE: 0.6,
    Permission.EXECUTE_SYSTEM_COMMANDS: 0.8,
    Permission.MODIFY_PERMISSIONS: 0.95,
    Permission.SANDBOX_ESCAPE: 1.0,
}


class PermissionController:
    """Controls what the system can and cannot do autonomously."""

    def __init__(self, initial_level: PermissionLevel = PermissionLevel.RESTRICTED):
        self._current_level = initial_level
        self._permission_overrides: dict[Permission, bool] = {}
        self._audit_log: list[dict] = []

    @property
    def current_level(self) -> PermissionLevel:
        return self._current_level

    def set_level(self, level: PermissionLevel):
        """Set the global permission level."""
        old = self._current_level
        self._current_level = level
        self._audit_log.append({
            "action": "set_permission_level",
            "old_level": old.value,
            "new_level": level.value,
            "timestamp": time.time(),
        })
        logger.info(f"Permission level changed: {old.value} → {level.value}")

    def check_permission(self, permission: Permission) -> bool:
        """Check if a permission is allowed at the current level."""
        # Check overrides first
        if permission in self._permission_overrides:
            return self._permission_overrides[permission]

        required = PERMISSION_MATRIX.get(permission, PermissionLevel.FULL_ACCESS)
        level_order = list(PermissionLevel)

        return level_order.index(self._current_level) <= level_order.index(required)

    def override_permission(self, permission: Permission, allowed: bool):
        """Override a specific permission."""
        self._permission_overrides[permission] = allowed
        self._audit_log.append({
            "action": "override_permission",
            "permission": permission.value,
            "allowed": allowed,
            "timestamp": time.time(),
        })

    def get_risk_score(self, permission: Permission) -> float:
        """Get the risk score of a permission (0-1)."""
        return RISK_SCORES.get(permission, 0.5)

    def get_audit_log(self, limit: int = 100) -> list[dict]:
        """Get permission audit trail."""
        return self._audit_log[-limit:]

    def get_full_status(self) -> dict:
        """Get full permission status."""
        return {
            "current_level": self._current_level.value,
            "level_index": list(PermissionLevel).index(self._current_level),
            "overrides": {p.value: v for p, v in self._permission_overrides.items()},
            "effective_permissions": {
                p.value: self.check_permission(p) for p in Permission
            },
        }


# ─── KPI Monitor ─────────────────────────────────────────────


@dataclass
class KPIMetric:
    """A single system KPI measurement."""
    name: str = ""
    value: float = 0.0
    threshold_warning: float = 0.5
    threshold_critical: float = 0.2
    unit: str = ""
    timestamp: float = field(default_factory=time.time)

    def is_healthy(self) -> bool:
        return self.value >= self.threshold_warning

    def is_critical(self) -> bool:
        return self.value <= self.threshold_critical

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "value": self.value,
            "unit": self.unit,
            "healthy": self.is_healthy(),
            "critical": self.is_critical(),
            "timestamp": self.timestamp,
        }


class KPIMonitor:
    """Monitors system health KPIs and triggers alerts."""

    def __init__(self):
        self._metrics: dict[str, list[KPIMetric]] = {}
        self._alert_handlers: list[Callable[[str, str], None]] = []
        self._history_limit = 100

    def record_metric(self, name: str, value: float,
                      threshold_warning: float = 0.5,
                      threshold_critical: float = 0.2,
                      unit: str = ""):
        """Record a KPI measurement."""
        metric = KPIMetric(
            name=name,
            value=value,
            threshold_warning=threshold_warning,
            threshold_critical=threshold_critical,
            unit=unit,
        )

        if name not in self._metrics:
            self._metrics[name] = []
        self._metrics[name].append(metric)

        # Trim history
        if len(self._metrics[name]) > self._history_limit:
            self._metrics[name] = self._metrics[name][-self._history_limit:]

        # Check thresholds
        if metric.is_critical():
            self._trigger_alert(name, f"CRITICAL: {name} = {value:.2f} {unit}")
        elif not metric.is_healthy():
            self._trigger_alert(name, f"WARNING: {name} = {value:.2f} {unit}")

    def on_alert(self, handler: Callable[[str, str], None]):
        """Register an alert handler."""
        self._alert_handlers.append(handler)

    def _trigger_alert(self, metric_name: str, message: str):
        """Trigger alert to all handlers."""
        for handler in self._alert_handlers:
            try:
                handler(metric_name, message)
            except Exception:
                pass

    def get_latest(self) -> dict[str, dict]:
        """Get the latest value for each metric."""
        return {
            name: metrics[-1].to_dict()
            for name, metrics in self._metrics.items()
            if metrics
        }

    def get_history(self, name: str) -> list[dict]:
        """Get history for a specific metric."""
        return [m.to_dict() for m in self._metrics.get(name, [])]

    def get_overall_health(self) -> dict:
        """Get overall system health assessment."""
        latest = self.get_latest()
        healthy = sum(1 for m in latest.values() if m["healthy"])
        critical = sum(1 for m in latest.values() if m["critical"])
        total = len(latest) or 1

        return {
            "healthy_count": healthy,
            "critical_count": critical,
            "total_metrics": total,
            "health_score": (healthy / total) * 100,
            "status": "healthy" if critical == 0 else "degraded" if critical < total / 2 else "critical",
        }


# ─── Risk Control / Sandbox ──────────────────────────────────


@dataclass
class RiskAssessment:
    """Assessment of risk for an action."""
    action: str = ""
    risk_score: float = 0.0
    risk_level: str = "low"
    affected_systems: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    requires_approval: bool = False
    timestamp: float = field(default_factory=time.time)


class SandboxController:
    """Controls sandbox boundaries and prevents dangerous operations."""

    def __init__(self):
        self._restricted_paths: list[str] = [
            "/etc", "/usr", "/bin", "/boot", "/dev", "/proc", "/sys",
        ]
        self._restricted_commands: list[str] = [
            "rm -rf /", "mkfs", "dd if=", ":(){ :|:& };:", "> /dev/sda",
        ]
        self._restricted_apis: list[str] = [
            "delete_production", "drop_database", "shutdown_cluster",
        ]
        self._sandbox_mode = True  # Start in sandbox mode

    def is_sandboxed(self) -> bool:
        return self._sandbox_mode

    def set_sandbox_mode(self, enabled: bool):
        """Enable or disable sandbox mode."""
        self._sandbox_mode = enabled
        logger.info(f"Sandbox mode {'enabled' if enabled else 'disabled'}")

    def assess_risk(self, action_type: str, action_data: dict) -> RiskAssessment:
        """Assess the risk of an action."""
        risk = RiskAssessment(action=action_type)
        risk.affected_systems = []

        # Check if it involves file system
        if "path" in action_data:
            path = action_data["path"]
            for restricted in self._restricted_paths:
                if path.startswith(restricted):
                    risk.risk_score += 0.3
                    risk.affected_systems.append("filesystem")

        # Check if it involves commands
        if "command" in action_data:
            cmd = action_data["command"]
            for restricted in self._restricted_commands:
                if restricted in cmd:
                    risk.risk_score += 0.5
                    risk.affected_systems.append("system")

        # Check if it involves APIs
        if "api" in action_data:
            api = action_data["api"]
            if api in self._restricted_apis:
                risk.risk_score += 0.8
                risk.affected_systems.append("infrastructure")

        # General risk factors
        if action_type in [p.value for p in Permission if RISK_SCORES.get(p, 0) > 0.7]:
            risk.risk_score += 0.3

        if action_type == Permission.REPLICATE_SYSTEM.value:
            risk.risk_score += 0.3
            risk.affected_systems.append("replication")

        if self._sandbox_mode:
            risk.risk_score += 0.1  # Extra caution in sandbox

        # Determine risk level
        risk.risk_score = min(1.0, risk.risk_score)
        if risk.risk_score >= 0.7:
            risk.risk_level = "high"
            risk.requires_approval = True
            risk.recommended_actions = [
                "Review action before proceeding",
                "Consider running in simulation mode first",
                "Ensure backup is available",
            ]
        elif risk.risk_score >= 0.4:
            risk.risk_level = "medium"
            risk.requires_approval = False
            risk.recommended_actions = [
                "Proceed with caution",
                "Monitor system after execution",
            ]
        else:
            risk.risk_level = "low"

        return risk

    def is_action_allowed(self, action_type: str, action_data: dict,
                          permission_controller: PermissionController) -> tuple[bool, str]:
        """Check if an action is allowed through the sandbox + permissions."""
        risk = self.assess_risk(action_type, action_data)

        # Check sandbox
        if self._sandbox_mode and risk.risk_score > 0.8:
            return False, f"Action too risky for sandbox mode (risk: {risk.risk_level})"

        # Check permissions
        try:
            perm = Permission(action_type)
            if not permission_controller.check_permission(perm):
                return False, f"Permission denied: {action_type}"
        except ValueError:
            pass

        return True, "allowed"


# ─── Auto-Replication Trigger ────────────────────────────────


class AutoReplicationTrigger:
    """Determines when the system should self-replicate."""

    def __init__(self):
        self._replication_history: list[dict] = []
        self._cooldown_period = 3600  # 1 hour between replications

    def should_replicate(self, kpi_data: dict, permissions: PermissionController,
                         last_replication_time: float) -> dict:
        """Determine if replication is needed."""
        now = time.time()

        # Check cooldown
        if now - last_replication_time < self._cooldown_period:
            return {"should_replicate": False, "reason": "Cooldown period"}

        # Check permissions
        if not permissions.check_permission(Permission.REPLICATE_SYSTEM):
            return {"should_replicate": False, "reason": "Permission denied"}

        # Check KPIs
        health = kpi_data.get("overall_health", {})
        latest = kpi_data.get("latest", {})

        reasons = []
        if health.get("status") == "critical":
            reasons.append("System health critical")
        if latest.get("load", {}).get("value", 0) > 0.8:
            reasons.append("High system load")
        if latest.get("agent_count", {}).get("value", 0) > 20:
            reasons.append("Too many agents for single instance")

        if reasons:
            assessment = {
                "should_replicate": True,
                "reasons": reasons,
                "urgency": "high" if health.get("status") == "critical" else "medium",
            }
            self._replication_history.append(assessment)
            return assessment

        return {"should_replicate": False, "reason": "No triggers active"}


# ─── God Meta-Loop Orchestrator ──────────────────────────────


class GodMetaLoop:
    """The complete God Agent meta-loop — evolution controller."""

    def __init__(self):
        self.permissions = PermissionController()
        self.kpi_monitor = KPIMonitor()
        self.sandbox = SandboxController()
        self.replication_trigger = AutoReplicationTrigger()
        self._last_replication_time = 0.0
        self._evolution_generation = 0
        self._loop_task: Optional[asyncio.Task] = None

    async def start_monitoring(self, interval_seconds: int = 60):
        """Start the KPI monitoring loop."""
        self._loop_task = asyncio.create_task(self._monitor_loop(interval_seconds))
        logger.info(f"God meta-loop monitoring started (interval={interval_seconds}s)")

    async def stop_monitoring(self):
        """Stop monitoring."""
        if self._loop_task:
            self._loop_task.cancel()
            self._loop_task = None

    async def _monitor_loop(self, interval: int):
        """Background KPI monitoring loop."""
        while True:
            await asyncio.sleep(interval)
            try:
                health = self.kpi_monitor.get_overall_health()
                if health["status"] == "critical":
                    logger.warning(f"System health critical: {health}")
                    await self._auto_response(health)
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")

    async def _auto_response(self, health: dict):
        """Automatically respond to critical health states."""
        # Check if replication would help
        kpi_data = {
            "overall_health": health,
            "latest": self.kpi_monitor.get_latest(),
        }
        decision = self.replication_trigger.should_replicate(
            kpi_data, self.permissions, self._last_replication_time
        )

        if decision.get("should_replicate"):
            self._evolution_generation += 1
            logger.info(f"Auto-replication triggered (generation {self._evolution_generation})")

            await broadcast_agent_update(
                "god_meta_loop", "auto_replication",
                generation=self._evolution_generation,
                reasons=decision.get("reasons", []),
            )

    def assess_system_action(self, action_type: str, action_data: dict) -> dict:
        """Assess a system action through permissions, risk, and sandbox."""
        # Check permissions
        try:
            perm = Permission(action_type)
            if not self.permissions.check_permission(perm):
                return {
                    "allowed": False,
                    "reason": f"Permission denied: {action_type}",
                    "permission_level": self.permissions.current_level.value,
                }
        except ValueError:
            pass

        # Check sandbox
        allowed, message = self.sandbox.is_action_allowed(
            action_type, action_data, self.permissions
        )
        if not allowed:
            return {"allowed": False, "reason": message}

        # Full risk assessment
        risk = self.sandbox.assess_risk(action_type, action_data)

        return {
            "allowed": True,
            "risk_level": risk.risk_level,
            "risk_score": risk.risk_score,
            "requires_approval": risk.requires_approval,
            "recommendations": risk.recommended_actions,
        }

    def get_full_status(self) -> dict:
        """Get full God Meta-Loop status."""
        return {
            "permissions": self.permissions.get_full_status(),
            "kpi": {
                "latest": self.kpi_monitor.get_latest(),
                "health": self.kpi_monitor.get_overall_health(),
            },
            "sandbox": {
                "mode": "sandboxed" if self.sandbox.is_sandboxed() else "open",
            },
            "replication": self.replication_trigger._replication_history[-3:] if self.replication_trigger._replication_history else [],
            "evolution_generation": self._evolution_generation,
        }


# ─── Singleton ───────────────────────────────────────────────

god_meta_loop = GodMetaLoop()
permission_controller = PermissionController()
kpi_monitor = KPIMonitor()
sandbox_controller = SandboxController()
