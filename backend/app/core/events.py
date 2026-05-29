"""
Shared WebSocket event bus — breaks circular import between swarm_engine and websocket.
Both modules import broadcast functions from here instead of from each other.

Includes:
- Consistent message framing (MessageFrame)
- Per-connection send queues with backpressure
- Connection-scoped task tracking for safe cleanup
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass
class MessageFrame:
    """Consistent message frame for all WebSocket communication."""
    frame_type: str
    payload: dict = field(default_factory=dict)
    agent_id: Optional[str] = None
    ts: float = field(default_factory=time.time)


class ConnectionManager:
    """Manages active WebSocket connections with per-client send queues.
    
    Each connection gets an async send queue + background sender loop so
    that a slow consumer never blocks the entire broadcast. When a queue
    is full, the **oldest** message is dropped (backpressure policy).
    """

    def __init__(self, send_queue_maxsize: int = 50):
        self._connections: dict[str, dict] = {}  # conn_id → {ws, queue, sender_task, active_tasks}
        self._send_queue_maxsize = send_queue_maxsize

    async def connect(self, ws: WebSocket) -> str:
        """Accept a WebSocket and return a unique connection ID."""
        await ws.accept()
        conn_id = f"conn-{uuid.uuid4().hex[:8]}"
        queue: asyncio.Queue[MessageFrame] = asyncio.Queue(maxsize=self._send_queue_maxsize)
        sender_task = asyncio.create_task(self._sender_loop(conn_id, ws, queue))
        self._connections[conn_id] = {
            "ws": ws,
            "queue": queue,
            "sender_task": sender_task,
            "active_tasks": set(),
        }
        logger.info(f"WebSocket connected: {conn_id}")
        return conn_id

    def disconnect(self, conn_id: str):
        """Disconnect a client and cancel all its active tasks."""
        conn = self._connections.pop(conn_id, None)
        if conn:
            conn["sender_task"].cancel()
            for task in list(conn["active_tasks"]):
                task.cancel()
            logger.info(f"WebSocket disconnected: {conn_id}")

    async def _sender_loop(self, conn_id: str, ws: WebSocket, queue: asyncio.Queue):
        """Background task: drain the send queue and write to the WebSocket."""
        try:
            while True:
                frame = await queue.get()
                try:
                    msg = {
                        "frame_type": frame.frame_type,
                        "ts": frame.ts,
                        "payload": frame.payload,
                    }
                    if frame.agent_id:
                        msg["agent_id"] = frame.agent_id
                    await ws.send_json(msg)
                except Exception:
                    self.disconnect(conn_id)
                    break
        except asyncio.CancelledError:
            pass

    async def broadcast(self, message: dict):
        """Send a message to all connected clients via their per-connection queues.
        
        If a client's queue is full, the **oldest** queued message is dropped
        to prevent backpressure from propagating to the producer.
        """
        frame = MessageFrame(
            frame_type=message.get("type", "unknown"),
            payload=message.get("data", {}),
        )
        # Extract agent_id from nested data if present
        data = message.get("data", {})
        if isinstance(data, dict):
            frame.agent_id = data.get("agent_id")

        dead = []
        for conn_id, conn in self._connections.items():
            try:
                conn["queue"].put_nowait(frame)
            except asyncio.QueueFull:
                # Backpressure: drop oldest queued message
                try:
                    conn["queue"].get_nowait()
                    conn["queue"].put_nowait(frame)
                except (asyncio.QueueEmpty, asyncio.QueueFull):
                    pass
            except Exception:
                dead.append(conn_id)

        for conn_id in dead:
            self.disconnect(conn_id)

    def track_task(self, conn_id: str, task: asyncio.Task):
        """Associate a task with a connection so it can be cancelled on disconnect."""
        conn = self._connections.get(conn_id)
        if conn:
            conn["active_tasks"].add(task)
            task.add_done_callback(lambda t: conn["active_tasks"].discard(t))

    @property
    def connection_count(self) -> int:
        return len(self._connections)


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
