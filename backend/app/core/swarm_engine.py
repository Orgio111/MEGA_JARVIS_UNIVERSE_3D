"""
Swarm Engine — the core execution layer of Jarvis.
Orchestrates agents, runs tasks, manages the self-improvement loop.
"""

import asyncio
import logging
import uuid
from typing import Optional

from app.core.planner import planner
from app.core.evaluator import evaluator
from app.core.self_improve import improvement_engine
from app.memory.qdrant_client import memory_client
from app.llm.nim_client import nim_client
from app.agents.coder import coder_agent
from app.agents.browser import browser_agent
from app.agents.system import system_agent
from app.agents.research import research_agent
from app.core.events import broadcast_agent_update

logger = logging.getLogger(__name__)

# Active agent tracking
_active_agents: dict = {}
_agent_counters = {"code": 0, "browser": 0, "system": 0, "research": 0, "general": 0}


class Agent:
    """Represents a single agent in the swarm."""

    def __init__(self, role: str = "general"):
        self.id = f"{role}-{uuid.uuid4().hex[:6]}"
        self.role = role
        self.status = "idle"
        self.score = 0.0
        self.energy = 1.0
        self.current_task = ""
        self.emotion = "calm"
        self.position = {"x": 0, "y": 0, "z": 0}

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "role": self.role,
            "status": self.status,
            "score": self.score,
            "energy": self.energy,
            "emotion": self.emotion,
            "current_task": self.current_task,
            "position": self.position,
        }


async def spawn_agent(role: str = "general") -> Agent:
    """Spawn a new agent into the swarm."""
    agent = Agent(role=role)
    _active_agents[agent.id] = agent
    _agent_counters[role] = _agent_counters.get(role, 0) + 1

    await broadcast_agent_update(agent.id, "spawned", role=role, energy=agent.energy)
    return agent


async def stop_all_agents():
    """Stop all active agents."""
    _active_agents.clear()


async def run_swarm(task: str, mode: str = "auto") -> dict:
    """Execute a task through the swarm intelligence layer.
    
    Flow:
    1. Plan the task
    2. Dispatch to appropriate agents
    3. Execute with self-improvement loop
    4. Evaluate results
    5. Store in memory
    6. Return best result
    """
    logger.info(f"Swarm executing task: {task[:100]}...")

    # 1. Spawn a coordinator agent
    agent = await spawn_agent("coordinator")
    agent.status = "running"
    agent.current_task = task

    await broadcast_agent_update(
        agent.id, "planning", task=task, emotion="focus"
    )

    # 2. Plan the task
    steps = planner.plan(task)

    # 3. Load relevant memory context
    memories = memory_client.search(task, limit=5)

    results = []
    for step in steps:
        await broadcast_agent_update(
            agent.id, "executing", task=step.get("payload", task)[:100],
            step=step["type"], emotion="focus"
        )

        # Dispatch to appropriate agent
        result = await _dispatch_agent(step["type"], step["payload"], memories)

        # Evaluate
        score = evaluator.evaluate(result, task)

        # Update agent emotion based on score
        emotion = "joy" if score > 80 else "fear" if score < 40 else "focus"
        agent.score = score
        agent.emotion = emotion

        await broadcast_agent_update(
            agent.id, "completed" if score > 50 else "failed",
            score=score, emotion=emotion
        )

        results.append({
            "type": step["type"],
            "result": result,
            "score": score,
        })

    # 4. Select best result
    best = max(results, key=lambda r: r["score"]) if results else {"result": "", "score": 0}

    # 5. Store in memory
    if best["score"] > 50:
        memory_client.store_success_pattern(task, str(best["result"]), best["score"])
    else:
        memory_client.store_failure(task, str(best.get("result", "")))

    # 6. Update agent status
    agent.status = "success" if best["score"] > 50 else "failed"

    return {
        "agent_id": agent.id,
        "task": task,
        "best_result": best["result"],
        "score": best["score"],
        "all_results": results,
        "agent_state": agent.to_dict(),
    }


async def _dispatch_agent(agent_type: str, payload: str, memories: list) -> str:
    """Dispatch to the appropriate specialist agent."""
    memory_context = ""
    if memories:
        memory_context = "\nRelevant past experiences:\n" + "\n".join(
            f"- {m.get('task', '')[:100]}: score={m.get('score', 0)}"
            for m in memories[:3]
        )

    if agent_type == "code":
        return await coder_agent.execute(payload, memory_context)
    elif agent_type == "browser":
        return await browser_agent.execute(payload, memory_context)
    elif agent_type == "system":
        return await system_agent.execute(payload, memory_context)
    elif agent_type == "research":
        return await research_agent.execute(payload, memory_context)
    else:
        # Default: use LLM brain
        response = nim_client.get_response(
            prompt=payload + memory_context,
            system_prompt="You are Jarvis, an expert AI assistant. Provide comprehensive, structured responses.",
        )
        return response


def get_active_agent_count() -> int:
    """Get the number of currently active agents."""
    return len(_active_agents)


async def run_competitive_swarm(task: str, num_agents: int = 3) -> dict:
    """Run multiple agents competitively on the same task."""
    agents = []
    tasks = []

    for i in range(num_agents):
        agent = await spawn_agent("competitor")
        agents.append(agent)

    # All agents run in parallel
    async def run_competitor(agent: Agent, index: int):
        agent.status = "running"
        agent.current_task = task
        result = await _dispatch_agent("llm", task, [])
        score = evaluator.evaluate(result, task)
        agent.score = score
        agent.status = "success" if score > 50 else "failed"
        return {"agent_id": agent.id, "result": result, "score": score, "index": index}

    results = await asyncio.gather(*[run_competitor(a, i) for i, a in enumerate(agents)])

    # Sort by score descending
    results.sort(key=lambda r: r["score"], reverse=True)

    # Store winner in memory
    if results:
        memory_client.store_success_pattern(
            task, results[0]["result"], results[0]["score"]
        )

    return {
        "task": task,
        "winner": results[0] if results else None,
        "all_results": results,
    }
