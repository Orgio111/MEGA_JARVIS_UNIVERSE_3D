"""
Agent Communication Protocol — Layer 1: Parallel Swarm Brain
Enables agent-to-agent messaging, task arbitration, conflict resolution, and priority scheduling.
"""

import asyncio
import logging
import uuid
import time
from enum import Enum
from typing import Optional, Callable, Awaitable
from dataclasses import dataclass, field

from app.core.events import broadcast_agent_update

logger = logging.getLogger(__name__)


# ─── Message Types ───────────────────────────────────────────


class MessagePriority(Enum):
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


class MessageType(Enum):
    TASK_REQUEST = "task_request"
    TASK_OFFER = "task_offer"
    TASK_ACCEPT = "task_accept"
    TASK_REJECT = "task_reject"
    TASK_RESULT = "task_result"
    INFO = "info"
    QUERY = "query"
    RESPONSE = "response"
    CONFLICT_RESOLUTION = "conflict_resolution"
    COORDINATION = "coordination"
    HEARTBEAT = "heartbeat"


@dataclass
class AgentMessage:
    """A message sent between agents in the swarm."""
    id: str = field(default_factory=lambda: f"msg-{uuid.uuid4().hex[:8]}")
    sender_id: str = ""
    recipient_id: str = ""  # Empty = broadcast
    msg_type: MessageType = MessageType.INFO
    priority: MessagePriority = MessagePriority.NORMAL
    payload: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    ttl: float = 30.0  # seconds before message expires
    correlation_id: str = ""  # For request/response pairing
    reply_to: str = ""  # Channel/agent to reply to

    def is_expired(self) -> bool:
        return time.time() - self.timestamp > self.ttl

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "sender_id": self.sender_id,
            "recipient_id": self.recipient_id,
            "msg_type": self.msg_type.value,
            "priority": self.priority.value,
            "payload": self.payload,
            "timestamp": self.timestamp,
            "ttl": self.ttl,
            "correlation_id": self.correlation_id,
            "reply_to": self.reply_to,
        }


# ─── Priority Task Queue ─────────────────────────────────────


@dataclass
class QueuedTask:
    """A task in the priority queue."""
    id: str = field(default_factory=lambda: f"task-{uuid.uuid4().hex[:8]}")
    description: str = ""
    priority: MessagePriority = MessagePriority.NORMAL
    agent_type: str = "general"
    payload: dict = field(default_factory=dict)
    submitted_at: float = field(default_factory=time.time)
    assigned_to: str = ""
    status: str = "queued"  # queued, assigned, running, completed, failed


class PriorityTaskQueue:
    """Priority-based task queue with arbitration."""

    def __init__(self):
        self._queue: list[QueuedTask] = []
        self._running: dict[str, QueuedTask] = {}
        self._lock = asyncio.Lock()

    async def submit(self, task: QueuedTask) -> str:
        """Submit a task to the queue."""
        async with self._lock:
            self._queue.append(task)
            self._queue.sort(key=lambda t: (t.priority.value, -t.submitted_at), reverse=True)
            logger.info(f"Task {task.id} queued with priority {task.priority.name}")
        return task.id

    async def claim_next(self, agent_id: str, agent_type: str) -> Optional[QueuedTask]:
        """Claim the next available task for an agent."""
        async with self._lock:
            for i, task in enumerate(self._queue):
                if task.status != "queued":
                    continue
                if task.agent_type != "general" and task.agent_type != agent_type:
                    continue
                task.status = "assigned"
                task.assigned_to = agent_id
                self._running[task.id] = task
                self._queue.pop(i)
                logger.info(f"Task {task.id} assigned to {agent_id}")
                return task
        return None

    async def complete(self, task_id: str, result: dict):
        """Mark a task as completed."""
        async with self._lock:
            if task_id in self._running:
                task = self._running.pop(task_id)
                task.status = "completed"
                return task

    async def fail(self, task_id: str, error: str):
        """Mark a task as failed and potentially re-queue."""
        async with self._lock:
            if task_id in self._running:
                task = self._running.pop(task_id)
                task.status = "failed"
                # Re-queue if high priority
                if task.priority.value >= MessagePriority.HIGH.value:
                    new_task = QueuedTask(
                        description=task.description,
                        priority=task.priority,
                        agent_type=task.agent_type,
                        payload={**task.payload, "previous_error": error},
                    )
                    self._queue.append(new_task)
                    logger.info(f"Task {task_id} re-queued as {new_task.id} after failure")
                return task

    async def get_queue_stats(self) -> dict:
        """Get queue statistics."""
        async with self._lock:
            return {
                "queued": len(self._queue),
                "running": len(self._running),
                "by_priority": {
                    p.name: sum(1 for t in self._queue if t.priority == p)
                    for p in MessagePriority
                },
            }


# ─── Agent Communication Bus ─────────────────────────────────


class AgentCommunicationBus:
    """In-memory message bus for agent-to-agent communication."""

    def __init__(self):
        self._subscribers: dict[str, list[Callable[[AgentMessage], Awaitable[None]]]] = {}
        self._message_history: list[AgentMessage] = []
        self._max_history = 500
        self._lock = asyncio.Lock()

    async def publish(self, message: AgentMessage):
        """Publish a message to the bus."""
        if message.is_expired():
            logger.debug(f"Message {message.id} expired, dropping")
            return

        async with self._lock:
            self._message_history.append(message)
            if len(self._message_history) > self._max_history:
                self._message_history = self._message_history[-self._max_history:]

        # Route to specific recipient or broadcast
        if message.recipient_id:
            handlers = self._subscribers.get(message.recipient_id, [])
            for handler in handlers:
                try:
                    await handler(message)
                except Exception as e:
                    logger.error(f"Handler error for {message.id}: {e}")
        else:
            # Broadcast to all subscribers matching sender or general
            for agent_id, handlers in self._subscribers.items():
                if agent_id == message.sender_id:
                    continue
                for handler in handlers:
                    try:
                        await handler(message)
                    except Exception as e:
                        logger.error(f"Broadcast handler error: {e}")

        await broadcast_agent_update(
            "message_bus", "message_routed",
            message_id=message.id,
            msg_type=message.msg_type.value,
            sender=message.sender_id,
            recipient=message.recipient_id or "broadcast",
        )

        logger.debug(f"Message {message.id} ({message.msg_type.value}) routed")

    async def subscribe(self, agent_id: str, handler: Callable[[AgentMessage], Awaitable[None]]):
        """Subscribe an agent to receive messages."""
        async with self._lock:
            if agent_id not in self._subscribers:
                self._subscribers[agent_id] = []
            self._subscribers[agent_id].append(handler)

    async def unsubscribe(self, agent_id: str, handler: Callable[[AgentMessage], Awaitable[None]]):
        """Unsubscribe an agent handler."""
        async with self._lock:
            if agent_id in self._subscribers:
                self._subscribers[agent_id] = [
                    h for h in self._subscribers[agent_id] if h != handler
                ]

    async def request(self, message: AgentMessage, timeout: float = 5.0) -> Optional[AgentMessage]:
        """Send a request and wait for a response (request/response pattern)."""
        response_event = asyncio.Event()
        response_data: list[Optional[AgentMessage]] = [None]

        async def response_handler(msg: AgentMessage):
            if msg.correlation_id == message.id:
                response_data[0] = msg
                response_event.set()

        await self.subscribe(message.sender_id, response_handler)
        await self.publish(message)

        try:
            await asyncio.wait_for(response_event.wait(), timeout=timeout)
        except asyncio.TimeoutError:
            logger.warning(f"Request {message.id} timed out")
        finally:
            await self.unsubscribe(message.sender_id, response_handler)

        return response_data[0]

    def get_recent_history(self, limit: int = 50) -> list[dict]:
        """Get recent message history."""
        return [m.to_dict() for m in self._message_history[-limit:]]


# ─── Conflict Resolution Engine ──────────────────────────────


class ConflictType(Enum):
    RESOURCE_CONTENTION = "resource_contention"
    TASK_OVERLAP = "task_overlap"
    DUPLICATE_WORK = "duplicate_work"
    GOAL_MISALIGNMENT = "goal_misalignment"


@dataclass
class ConflictRecord:
    """Record of a detected conflict between agents."""
    id: str = field(default_factory=lambda: f"conflict-{uuid.uuid4().hex[:8]}")
    conflict_type: ConflictType = ConflictType.RESOURCE_CONTENTION
    agent_ids: list[str] = field(default_factory=list)
    description: str = ""
    resolution: str = ""
    resolved: bool = False
    timestamp: float = field(default_factory=time.time)


class ConflictResolver:
    """Detects and resolves conflicts between swarm agents."""

    def __init__(self):
        self._conflicts: list[ConflictRecord] = []
        self._lock = asyncio.Lock()

    async def detect_conflict(self, agent_a_id: str, agent_b_id: str,
                              conflict_type: ConflictType, description: str) -> Optional[ConflictRecord]:
        """Detect and optionally resolve a conflict."""
        async with self._lock:
            conflict = ConflictRecord(
                conflict_type=conflict_type,
                agent_ids=[agent_a_id, agent_b_id],
                description=description,
            )

            # Auto-resolve based on type
            resolution = self._auto_resolve(conflict)
            conflict.resolution = resolution
            conflict.resolved = True

            self._conflicts.append(conflict)
            logger.info(f"Conflict resolved: {conflict_type.value} between {agent_a_id} and {agent_b_id} → {resolution}")

            await broadcast_agent_update(
                "conflict_resolver", "conflict_resolved",
                conflict_type=conflict_type.value,
                agents=[agent_a_id, agent_b_id],
                resolution=resolution,
            )

            return conflict

    def _auto_resolve(self, conflict: ConflictRecord) -> str:
        """Auto-resolve a conflict based on priority and heuristics."""
        if conflict.conflict_type == ConflictType.DUPLICATE_WORK:
            return f"Agent {conflict.agent_ids[0]} takes lead, {conflict.agent_ids[1]} switches to support role"
        elif conflict.conflict_type == ConflictType.RESOURCE_CONTENTION:
            return f"Resources allocated to highest-priority agent ({conflict.agent_ids[0]}), other agent uses fallback"
        elif conflict.conflict_type == ConflictType.TASK_OVERLAP:
            return "Task split between agents with clear boundaries"
        elif conflict.conflict_type == ConflictType.GOAL_MISALIGNMENT:
            return "Agents re-aligned to primary system goal"
        return "Auto-resolved via arbitration"

    def get_conflict_history(self) -> list[dict]:
        """Get history of all conflicts and resolutions."""
        return [
            {
                "id": c.id,
                "type": c.conflict_type.value,
                "agents": c.agent_ids,
                "description": c.description,
                "resolution": c.resolution,
                "resolved": c.resolved,
                "timestamp": c.timestamp,
            }
            for c in self._conflicts
        ]


# ─── Priority Scheduler ──────────────────────────────────────


class PriorityScheduler:
    """Priority-aware scheduler that decides which agent gets which task when."""

    def __init__(self):
        self.task_queue = PriorityTaskQueue()
        self.communication_bus = AgentCommunicationBus()
        self.conflict_resolver = ConflictResolver()
        self._agent_capabilities: dict[str, list[str]] = {}
        self._agent_load: dict[str, float] = {}

    def register_agent(self, agent_id: str, capabilities: list[str]):
        """Register an agent's capabilities with the scheduler."""
        self._agent_capabilities[agent_id] = capabilities
        self._agent_load[agent_id] = 0.0

    def update_agent_load(self, agent_id: str, load: float):
        """Update an agent's current load (0.0 - 1.0)."""
        self._agent_load[agent_id] = max(0.0, min(1.0, load))

    async def schedule_task(self, task: QueuedTask) -> Optional[str]:
        """Schedule a task to the best available agent."""
        # Find best agent based on capability, load, and priority
        best_agent = None
        best_score = float('-inf')

        for agent_id, capabilities in self._agent_capabilities.items():
            if not self._can_handle(capabilities, task.agent_type):
                continue

            load = self._agent_load.get(agent_id, 0.0)
            if load >= 0.9 and task.priority.value < MessagePriority.HIGH.value:
                continue

            # Score: lower load + capability match + priority bonus
            score = (1.0 - load) * 10
            if task.agent_type in capabilities:
                score += 5
            if task.priority.value >= MessagePriority.HIGH.value:
                score += 3

            if score > best_score:
                best_score = score
                best_agent = agent_id

        if best_agent:
            task_id = await self.task_queue.submit(task)
            logger.info(f"Task {task_id} scheduled to agent {best_agent} (score={best_score:.1f})")

            await broadcast_agent_update(
                "scheduler", "task_scheduled",
                task_id=task.id,
                agent_id=best_agent,
                priority=task.priority.name,
            )

            return task_id

        # If no agent available, queue for later
        task_id = await self.task_queue.submit(task)
        logger.info(f"Task {task_id} queued (no suitable agent available)")
        return task_id

    def _can_handle(self, capabilities: list[str], agent_type: str) -> bool:
        """Check if an agent type matches or is general."""
        return agent_type == "general" or agent_type in capabilities or "general" in capabilities

    def get_system_status(self) -> dict:
        """Get scheduler system status."""
        return {
            "agent_count": len(self._agent_capabilities),
            "agents": {
                aid: {
                    "capabilities": caps,
                    "load": self._agent_load.get(aid, 0.0),
                }
                for aid, caps in self._agent_capabilities.items()
            },
            "queue_stats": asyncio.run_coroutine_threadsafe(
                self.task_queue.get_queue_stats(), asyncio.get_event_loop()
            ).result() if hasattr(asyncio, 'get_event_loop') else {},
        }


# ─── Singleton ───────────────────────────────────────────────

priority_scheduler = PriorityScheduler()
conflict_resolver = ConflictResolver()
communication_bus = AgentCommunicationBus()
task_queue = PriorityTaskQueue()
