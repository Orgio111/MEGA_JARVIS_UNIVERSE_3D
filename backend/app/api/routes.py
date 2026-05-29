"""
REST API routes for Jarvis Swarm v5 operations.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.core.swarm_engine import run_swarm
from app.core.god_agent import GodAgent
from app.memory.qdrant_client import MemoryClient
from app.universe.physics_engine import UniversePhysics
from app.universe.civilization_engine import CivilizationEngine

router = APIRouter()
god_agent = GodAgent()
memory = MemoryClient()
physics = UniversePhysics()
civilization = CivilizationEngine()


class TaskRequest(BaseModel):
    task: str
    mode: str = "auto"  # auto, code, browser, research, system


class GodCommand(BaseModel):
    command: str
    payload: dict = {}


# ─── Swarm Execution ──────────────────────────────────────────


@router.post("/swarm/run")
async def run_task(req: TaskRequest):
    """Execute a task through the swarm intelligence layer."""
    try:
        result = await run_swarm(req.task, mode=req.mode)
        return {"status": "completed", "result": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/swarm/stop")
async def stop_swarm():
    """Stop all active swarm agents."""
    from app.core.swarm_engine import stop_all_agents
    await stop_all_agents()
    return {"status": "swarm stopped"}


# ─── God Agent Controls ──────────────────────────────────────


@router.post("/god/command")
async def god_command(cmd: GodCommand):
    """Send a command to the God Agent meta-controller."""
    result = await god_agent.process_command(cmd.command, cmd.payload)
    return {"status": "executed", "result": result}


@router.get("/god/status")
async def god_status():
    """Get God Agent's assessment of system state."""
    state = await god_agent.assess_system()
    return state


# ─── Memory ──────────────────────────────────────────────────


@router.get("/memory/search")
async def search_memory(q: str = "", limit: int = 10):
    """Search stored memories by semantic query."""
    results = memory.search(q, limit=limit)
    return {"results": results}


@router.get("/memory/stats")
async def memory_stats():
    """Get memory system statistics."""
    return memory.get_stats()


# ─── Universe ────────────────────────────────────────────────


@router.get("/universe/state")
async def universe_state():
    """Get current universe physics state."""
    state = physics.get_state()
    return state


@router.get("/universe/civilization")
async def civilization_state():
    """Get civilization simulation state."""
    return civilization.get_state()


@router.post("/universe/reset")
async def reset_universe():
    """Reset the universe to initial state."""
    physics.reset()
    civilization.reset()
    return {"status": "universe reset"}


# ─── System ──────────────────────────────────────────────────


@router.post("/system/spawn-agent")
async def spawn_agent(role: str = "general"):
    """Spawn a new agent into the swarm."""
    from app.core.swarm_engine import spawn_agent
    agent = await spawn_agent(role)
    return {"status": "spawned", "agent": agent}


@router.post("/system/clone")
async def clone_system(name: str = "jarvis-replica"):
    """Clone the entire system instance."""
    from app.replication.clone_engine import clone_system
    result = await clone_system(name)
    return {"status": "cloning", "result": result}
