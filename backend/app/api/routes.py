"""
REST API routes for Jarvis Swarm v5 — Full God Version.
Exposes all 8 upgraded layers through REST endpoints.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.swarm_engine import run_swarm, stop_all_agents, spawn_agent
from app.core.god_agent import GodAgent
from app.core.agent_communication import priority_scheduler, communication_bus, conflict_resolver
from app.core.event_kernel import event_bus, EventType
from app.core.god_meta_loop import god_meta_loop, PermissionLevel, Permission
from app.core.devops_runtime import runtime_monitor, ChaosAction
from app.memory.qdrant_client import MemoryClient
from app.memory.living_memory import living_memory
from app.universe.physics_engine import UniversePhysics
from app.universe.civilization_engine import CivilizationEngine
from app.universe.full_universe import full_universe
from app.replication.advanced_clone import advanced_clone_engine

router = APIRouter()
god_agent = GodAgent()
memory = MemoryClient()
physics = UniversePhysics()
civilization = CivilizationEngine()


# ─── Request Models ──────────────────────────────────────────


class TaskRequest(BaseModel):
    task: str
    mode: str = "auto"


class GodCommand(BaseModel):
    command: str
    payload: dict = {}


class MutationRequest(BaseModel):
    property: str = "gravity"
    value: float = 0.0
    zone_id: str = ""


class ChaosRequest(BaseModel):
    action: str = "kill_service"
    target: str = "api_server"
    duration: float = 10.0
    intensity: float = 0.5


class PermissionRequest(BaseModel):
    level: str = "restricted"


# ─── Layer 0: Swarm Execution (Original) ─────────────────────


@router.post("/swarm/run")
async def run_task(req: TaskRequest):
    try:
        result = await run_swarm(req.task, mode=req.mode)
        return {"status": "completed", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/swarm/stop")
async def stop_swarm():
    await stop_all_agents()
    return {"status": "swarm stopped"}


# ─── Layer 1: Agent Communication & Parallel Swarm Brain ─────


@router.get("/swarm/queue")
async def swarm_queue():
    """Get priority task queue status."""
    stats = await priority_scheduler.task_queue.get_queue_stats()
    return {"queue": stats}


@router.get("/swarm/scheduler")
async def scheduler_status():
    """Get scheduler system status."""
    return priority_scheduler.get_system_status()


@router.get("/swarm/conflicts")
async def conflict_history():
    """Get conflict resolution history."""
    return {"conflicts": conflict_resolver.get_conflict_history()}


@router.get("/swarm/messages")
async def message_history(limit: int = 50):
    """Get recent agent communication messages."""
    return {"messages": communication_bus.get_recent_history(limit=limit)}


# ─── Layer 2: Event OS Kernel ────────────────────────────────


@router.get("/events/timeline")
async def event_timeline(limit: int = 100):
    """Get event timeline for frontend display."""
    from app.core.event_kernel import event_replay
    timeline = await event_replay.get_timeline(limit=limit)
    return {"timeline": timeline}


@router.get("/events/stats")
async def event_stats():
    """Get event store statistics."""
    return event_bus.store.get_stats()


@router.get("/events/replay")
async def replay_events(event_type: str = "", since: float = 0.0, limit: int = 50):
    """Replay events filtered by type and time."""
    etype = None
    if event_type:
        try:
            etype = EventType(event_type)
        except ValueError:
            pass
    events = await event_bus.store.replay(event_type=etype, since=since, limit=limit)
    return {"events": [e.to_json() for e in events]}


# ─── Layer 3: Living Memory System ───────────────────────────


@router.get("/memory/search")
async def search_memory(q: str = "", limit: int = 10):
    results = living_memory.search(query=q, limit=limit)
    return {"results": [r.to_dict() for r in results]}


@router.get("/memory/stats")
async def memory_stats():
    return living_memory.get_full_stats()


@router.get("/memory/decay")
async def memory_decay_state():
    return {"decay": living_memory.decay_engine.get_stats()}


@router.get("/memory/compression")
async def memory_compression_stats():
    return {"compression": living_memory.compression_engine.get_stats()}


@router.get("/memory/sharing")
async def memory_sharing_matrix():
    return {"sharing_matrix": living_memory.sharing_manager.get_sharing_matrix()}


# ─── Layer 4: Full Universe Simulation ───────────────────────


@router.get("/universe/state")
async def universe_state():
    state = full_universe.get_full_state()
    return state


@router.get("/universe/zones")
async def universe_zones():
    return {"zones": full_universe.zone_manager.get_all_zones()}


@router.get("/universe/tick-history")
async def tick_history():
    return {"ticks": full_universe.tick_engine.get_tick_history()}


@router.get("/universe/mutations")
async def mutation_history():
    return {"mutations": full_universe.physics_mutation.get_mutation_history()}


@router.get("/universe/interactions")
async def interaction_history():
    return {"interactions": full_universe.interaction_engine.get_interaction_history()}


@router.post("/universe/speed")
async def set_simulation_speed(speed: float = 1.0):
    full_universe.tick_engine.set_speed(max(0.0, min(10.0, speed)))
    return {"speed": speed}


@router.post("/universe/mutate")
async def mutate_universe(req: MutationRequest):
    zone = full_universe.zone_manager.get_zone(req.zone_id) if req.zone_id else None
    if not zone and req.zone_id:
        return {"error": "Zone not found"}
    from app.universe.full_universe import UniverseZone
    if zone and hasattr(zone, req.property):
        setattr(zone, req.property, max(0.0, min(1.0, getattr(zone, req.property) + req.value)))
        return {"zone": zone.to_dict(), "mutation": {req.property: req.value}}
    return {"error": f"Cannot mutate property '{req.property}'"}


@router.get("/universe/civilization")
async def civilization_state():
    return civilization.get_state()


@router.post("/universe/reset")
async def reset_universe():
    full_universe.reset()
    physics.reset()
    civilization.reset()
    return {"status": "universe reset"}


# ─── Layer 5: God Meta-Loop ──────────────────────────────────


@router.get("/god/status")
async def god_status():
    return god_meta_loop.get_full_status()


@router.post("/god/command")
async def god_command(cmd: GodCommand):
    result = await god_agent.process_command(cmd.command, cmd.payload)
    return {"status": "executed", "result": result}


@router.get("/god/permissions")
async def permission_status():
    return god_meta_loop.permissions.get_full_status()


@router.post("/god/permissions")
async def set_permission_level(req: PermissionRequest):
    try:
        level = PermissionLevel(req.level)
        god_meta_loop.permissions.set_level(level)
        return {"level": level.value, "status": "updated"}
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid level: {req.level}")


@router.get("/god/audit")
async def permission_audit():
    return {"audit_log": god_meta_loop.permissions.get_audit_log()}


@router.get("/god/kpi")
async def kpi_status():
    return {
        "latest": god_meta_loop.kpi_monitor.get_latest(),
        "health": god_meta_loop.kpi_monitor.get_overall_health(),
    }


@router.post("/god/sandbox")
async def set_sandbox_mode(enabled: bool = True):
    god_meta_loop.sandbox.set_sandbox_mode(enabled)
    return {"sandbox_mode": enabled}


@router.post("/god/assess")
async def assess_action(cmd: GodCommand):
    assessment = god_meta_loop.assess_system_action(cmd.command, cmd.payload)
    return assessment


# ─── Layer 6: Advanced Replication ────────────────────────────


@router.get("/replication/status")
async def replication_status():
    return advanced_clone_engine.get_full_status()


@router.post("/replication/clone")
async def replicate_system(name: str = "jarvis-replica"):
    result = await advanced_clone_engine.replicate(name)
    return result


@router.post("/replication/evolve")
async def evolve_config():
    current = advanced_clone_engine.version_manager.current
    result = await advanced_clone_engine.evolve_config(current.config_snapshot if hasattr(current, 'config_snapshot') else {})
    return result


@router.post("/replication/rollback")
async def rollback_version(version: int):
    result = advanced_clone_engine.version_manager.rollback_to(version)
    if result:
        return {"version": result.to_dict(), "status": "rolled_back"}
    return {"error": f"Version {version} not found"}


@router.get("/replication/versions")
async def version_tree():
    return {"versions": advanced_clone_engine.version_manager.get_version_tree()}


@router.get("/replication/divergence")
async def divergence_history():
    return {"divergence": advanced_clone_engine.divergence_tracker.get_divergence_history()}


@router.get("/replication/deployments")
async def list_deployments():
    return {"deployments": advanced_clone_engine.network_deployer.get_all_deployments()}


# ─── Layer 7: DevOps Runtime Control ──────────────────────────


@router.get("/devops/health")
async def devops_health():
    return runtime_monitor.health_monitor.get_status()


@router.get("/devops/restarts")
async def devops_restarts():
    return runtime_monitor.auto_restart.get_stats()


@router.get("/devops/performance")
async def devops_performance():
    return {
        "averages": runtime_monitor.profiler.get_averages(),
        "bottlenecks": runtime_monitor.profiler.get_bottlenecks(),
        "timeline": runtime_monitor.profiler.get_timeline(limit=50),
    }


@router.get("/devops/chaos")
async def chaos_status():
    return {
        "enabled": runtime_monitor.chaos_testing.is_enabled(),
        "history": runtime_monitor.chaos_testing.get_history(),
        "active": runtime_monitor.chaos_testing.get_active(),
    }


@router.post("/devops/chaos/enable")
async def enable_chaos():
    runtime_monitor.chaos_testing.enable()
    return {"chaos_enabled": True}


@router.post("/devops/chaos/disable")
async def disable_chaos():
    runtime_monitor.chaos_testing.disable()
    return {"chaos_enabled": False}


@router.post("/devops/chaos/run")
async def run_chaos(req: ChaosRequest):
    try:
        action = ChaosAction(req.action)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid chaos action: {req.action}")
    experiment = await runtime_monitor.chaos_testing.run_experiment(
        action, req.target, req.duration, req.intensity
    )
    return {"experiment": experiment.to_dict()}


# ─── Original Routes (Keep for backward compat) ──────────────


@router.post("/system/spawn-agent")
async def spawn_agent_route(role: str = "general"):
    agent = await spawn_agent(role)
    return {"status": "spawned", "agent": agent}


@router.post("/system/clone")
async def clone_system_route(name: str = "jarvis-replica"):
    result = await advanced_clone_engine.replicate(name)
    return {"status": "cloning", "result": result}
