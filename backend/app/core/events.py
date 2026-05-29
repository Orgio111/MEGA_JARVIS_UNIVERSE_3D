"""
Shared WebSocket event bus — breaks circular import between swarm_engine and websocket.
Both modules import broadcast functions from here instead of from each other.
"""

import json
import logging
from typing import Set, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages active WebSocket connections."""

    def __init__(self):
        self.active: Set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket):
        self.active.discard(ws)

    async def broadcast(self, message: dict):
        """Send a message to all connected clients."""
        dead = set()
        for ws in self.active:
            try:
                await ws.send_json(message)
            except Exception:
                dead.add(ws)
        self.active -= dead

    @property
    def connection_count(self) -> int:
        return len(self.active)


# Singleton manager
manager = ConnectionManager()


# ─── Broadcast helper functions ──────────────────────────────


async def broadcast_agent_update(agent_id: str, status: str, **kwargs):
    """Broadcast an agent state update to all connected clients."""
    await manager.broadcast({
        "type": "agent_update",
        "data": {
            "agent_id": agent_id,
            "status": status,
            **kwargs
        }
    })


async def broadcast_universe_state(state: dict):
    """Broadcast universe physics state update."""
    await manager.broadcast({
        "type": "universe_update",
        "data": state
    })


async def broadcast_memory_event(event: dict):
    """Broadcast a memory storage event."""
    await manager.broadcast({
        "type": "memory_event",
        "data": event
    })


async def broadcast_swarm_update(agents: list):
    """Broadcast full swarm state."""
    await manager.broadcast({
        "type": "swarm_update",
        "data": {"agents": agents}
    })


async def broadcast_task_event(event_type: str, task: str, **kwargs):
    """Broadcast a task lifecycle event (start/complete/error)."""
    await manager.broadcast({
        "type": f"task_{event_type}",
        "data": {
            "task": task,
            "status": kwargs.pop("status", event_type),
            **kwargs
        }
    })
