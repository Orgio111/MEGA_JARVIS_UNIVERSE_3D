"""
Event-Driven OS Kernel — Layer 2: Distributed Event Bus
Redis-backed pub/sub system with event replay, versioning, and persistence.
Acts as the central nervous system of the Jarvis OS.
"""

import asyncio
import json
import logging
import time
import uuid
from enum import Enum
from typing import Optional, Callable, Awaitable, Any
from dataclasses import dataclass, field, asdict

logger = logging.getLogger(__name__)


# ─── Event Types ─────────────────────────────────────────────


class EventType(Enum):
    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_HEALTH = "system.health"
    SYSTEM_CONFIG_CHANGE = "system.config_change"

    # Agent events
    AGENT_SPAWNED = "agent.spawned"
    AGENT_DIED = "agent.died"
    AGENT_STATE_CHANGE = "agent.state_change"
    AGENT_MESSAGE = "agent.message"
    AGENT_CONFLICT = "agent.conflict"

    # Task events
    TASK_SUBMITTED = "task.submitted"
    TASK_ASSIGNED = "task.assigned"
    TASK_STARTED = "task.started"
    TASK_COMPLETED = "task.completed"
    TASK_FAILED = "task.failed"

    # Memory events
    MEMORY_STORED = "memory.stored"
    MEMORY_DECAYED = "memory.decayed"
    MEMORY_COMPRESSED = "memory.compressed"
    MEMORY_IMPORTANCE_CHANGE = "memory.importance_change"

    # Universe events
    UNIVERSE_TICK = "universe.tick"
    UNIVERSE_PHYSICS_MUTATION = "universe.physics_mutation"
    UNIVERSE_ZONE_CREATED = "universe.zone_created"
    UNIVERSE_CIVILIZATION_EVENT = "universe.civilization_event"

    # God Agent events
    GOD_COMMAND = "god.command"
    GOD_DECISION = "god.decision"
    GOD_SELF_MODIFICATION = "god.self_modification"

    # DevOps events
    HEALTH_CHECK = "devops.health_check"
    AUTO_RESTART = "devops.auto_restart"
    CHAOS_TEST = "devops.chaos_test"
    PERFORMANCE_METRIC = "devops.performance_metric"


@dataclass
class Event:
    """A single event in the system."""
    id: str = field(default_factory=lambda: f"evt-{uuid.uuid4().hex[:12]}")
    type: EventType = EventType.SYSTEM_HEALTH
    source: str = "system"
    version: int = 1
    data: dict = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    parent_id: Optional[str] = None  # For event chains/causality
    ttl_days: int = 30  # How long to keep this event

    def to_json(self) -> str:
        return json.dumps({
            "id": self.id,
            "type": self.type.value,
            "source": self.source,
            "version": self.version,
            "data": self.data,
            "metadata": self.metadata,
            "timestamp": self.timestamp,
            "parent_id": self.parent_id,
            "ttl_days": self.ttl_days,
        })

    @classmethod
    def from_json(cls, raw: str) -> "Event":
        data = json.loads(raw)
        data["type"] = EventType(data["type"])
        return cls(**data)


# ─── Event Store (In-Memory + Redis-backed) ──────────────────


class EventStore:
    """Persistent event store with in-memory cache and optional Redis backend."""

    def __init__(self, max_events: int = 10000):
        self._events: list[Event] = []
        self._max_events = max_events
        self._event_index: dict[str, int] = {}  # event_id → index
        self._redis_client = None
        self._redis_available = False

    async def _init_redis(self):
        """Try to connect to Redis."""
        try:
            import redis.asyncio as aioredis
            from app.config import settings
            self._redis_client = aioredis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                decode_responses=True,
            )
            await self._redis_client.ping()
            self._redis_available = True
            logger.info("Redis event store connected")
        except Exception:
            self._redis_available = False
            logger.info("Redis unavailable — using in-memory event store only")

    async def append(self, event: Event):
        """Append an event to the store."""
        idx = len(self._events)
        self._events.append(event)
        self._event_index[event.id] = idx

        # Trim oldest events
        if len(self._events) > self._max_events:
            removed = self._events.pop(0)
            self._event_index.pop(removed.id, None)

        # Store in Redis if available
        if self._redis_available and self._redis_client:
            try:
                key = f"event:{event.id}"
                await self._redis_client.setex(
                    key, event.ttl_days * 86400, event.to_json()
                )
                # Add to event stream
                await self._redis_client.xadd(
                    "event_stream",
                    {"event_id": event.id, "event_type": event.type.value},
                    maxlen=10000,
                )
            except Exception:
                pass

    async def get(self, event_id: str) -> Optional[Event]:
        """Get an event by ID."""
        # Check in-memory first
        idx = self._event_index.get(event_id)
        if idx is not None:
            return self._events[idx]

        # Try Redis
        if self._redis_available and self._redis_client:
            try:
                raw = await self._redis_client.get(f"event:{event_id}")
                if raw:
                    return Event.from_json(raw)
            except Exception:
                pass

        return None

    async def replay(self, event_type: Optional[EventType] = None,
                     since: float = 0.0, limit: int = 100) -> list[Event]:
        """Replay events, optionally filtered by type and time."""
        filtered = [
            e for e in self._events
            if (event_type is None or e.type == event_type)
            and e.timestamp >= since
        ]
        return filtered[-limit:]

    async def replay_by_type(self, event_type: EventType, limit: int = 50) -> list[Event]:
        """Replay events of a specific type."""
        return await self.replay(event_type=event_type, limit=limit)

    def get_stats(self) -> dict:
        """Get event store statistics."""
        type_counts = {}
        for e in self._events:
            t = e.type.value
            type_counts[t] = type_counts.get(t, 0) + 1

        return {
            "total_events": len(self._events),
            "redis_available": self._redis_available,
            "event_types": type_counts,
            "oldest_event": self._events[0].timestamp if self._events else 0,
            "newest_event": self._events[-1].timestamp if self._events else 0,
        }


# ─── Event Bus (Pub/Sub) ─────────────────────────────────────


class EventBus:
    """Central event bus with publish/subscribe pattern.
    Supports both in-process and Redis-backed distribution.
    """

    def __init__(self):
        self._handlers: dict[EventType, list[Callable[[Event], Awaitable[None]]]] = {}
        self._store = EventStore()
        self._redis_pubsub = None
        self._redis_available = False
        self._running = False

    async def start(self):
        """Start the event bus."""
        self._running = True
        await self._store._init_redis()
        self._redis_available = self._store._redis_available

        if self._redis_available:
            await self._start_redis_listener()

        logger.info("Event bus started")

    async def stop(self):
        """Stop the event bus."""
        self._running = False
        if self._redis_pubsub:
            await self._redis_pubsub.unsubscribe()
            await self._redis_pubsub.close()
        logger.info("Event bus stopped")

    async def _start_redis_listener(self):
        """Listen for events from Redis pub/sub."""
        if not self._store._redis_client:
            return

        try:
            self._redis_pubsub = self._store._redis_client.pubsub()
            await self._redis_pubsub.subscribe("jarvis:events")

            asyncio.create_task(self._redis_listen_loop())
        except Exception as e:
            logger.warning(f"Redis pub/sub listen failed: {e}")

    async def _redis_listen_loop(self):
        """Background loop to listen for Redis events."""
        while self._running:
            try:
                message = await self._redis_pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=1.0
                )
                if message and message.get("data"):
                    try:
                        event = Event.from_json(message["data"])
                        await self._dispatch_local(event)
                    except Exception:
                        pass
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error(f"Redis listen error: {e}")
                await asyncio.sleep(5)

    async def publish(self, event: Event):
        """Publish an event to all subscribers."""
        # Store the event
        await self._store.append(event)

        # Publish to Redis if available
        if self._redis_available and self._store._redis_client:
            try:
                await self._store._redis_client.publish(
                    "jarvis:events", event.to_json()
                )
            except Exception:
                pass

        # Dispatch to local handlers
        await self._dispatch_local(event)

        logger.debug(f"Event published: {event.type.value} from {event.source}")

    async def _dispatch_local(self, event: Event):
        """Dispatch event to local handlers."""
        handlers = self._handlers.get(event.type, [])
        for handler in handlers:
            try:
                await handler(event)
            except Exception as e:
                logger.error(f"Event handler error for {event.type.value}: {e}")

        # Also notify wildcard handlers (subscribed to all events)
        wildcard_handlers = self._handlers.get(None, [])
        for handler in wildcard_handlers:
            try:
                await handler(event)
            except Exception as e:
                logger.error(f"Wildcard handler error: {e}")

    def subscribe(self, event_type: Optional[EventType],
                  handler: Callable[[Event], Awaitable[None]]):
        """Subscribe a handler to an event type. event_type=None means all events."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.debug(f"Handler subscribed to {event_type.value if event_type else 'ALL'}")

    def unsubscribe(self, event_type: Optional[EventType],
                    handler: Callable[[Event], Awaitable[None]]):
        """Unsubscribe a handler."""
        if event_type in self._handlers:
            self._handlers[event_type] = [
                h for h in self._handlers[event_type] if h != handler
            ]

    @property
    def store(self) -> EventStore:
        return self._store


# ─── Event Versioning ────────────────────────────────────────


class EventVersioning:
    """Tracks event schema versions and provides migration."""

    CURRENT_VERSION = 1
    _migrations: dict[tuple[str, int, int], Callable[[dict], dict]] = {}

    @classmethod
    def register_migration(cls, event_type: str, from_version: int, to_version: int,
                           migration_fn: Callable[[dict], dict]):
        """Register a migration between versions."""
        cls._migrations[(event_type, from_version, to_version)] = migration_fn

    @classmethod
    def migrate(cls, event_data: dict, target_version: int = CURRENT_VERSION) -> dict:
        """Migrate event data to the target version."""
        event_type = event_data.get("type", "")
        current_version = event_data.get("version", 1)

        while current_version < target_version:
            key = (event_type, current_version, current_version + 1)
            if key in cls._migrations:
                event_data = cls._migrations[key](event_data)
                current_version += 1
            else:
                # No migration found, skip
                current_version = target_version

        event_data["version"] = target_version
        return event_data


# ─── Event Replay System ─────────────────────────────────────


class EventReplaySystem:
    """Replays past events to reconstruct system state or debug issues."""

    def __init__(self, event_store: EventStore):
        self._store = event_store
        self._replay_handlers: dict[EventType, Callable[[Event], Awaitable[None]]] = {}

    def register_handler(self, event_type: EventType,
                         handler: Callable[[Event], Awaitable[None]]):
        """Register a handler to be called during replay."""
        self._replay_handlers[event_type] = handler

    async def replay_since(self, timestamp: float,
                           event_types: Optional[list[EventType]] = None):
        """Replay all events since a given timestamp."""
        events = await self._store.replay(since=timestamp)

        for event in events:
            if event_types and event.type not in event_types:
                continue
            handler = self._replay_handlers.get(event.type)
            if handler:
                try:
                    await handler(event)
                except Exception as e:
                    logger.error(f"Replay handler error for {event.type.value}: {e}")

    async def reconstruct_state(self, target_type: EventType) -> list[Event]:
        """Reconstruct the current state by replaying all events of a type."""
        return await self._store.replay_by_type(target_type)

    async def get_timeline(self, event_types: Optional[list[EventType]] = None,
                           limit: int = 200) -> list[dict]:
        """Get a timeline of events for the frontend."""
        events = await self._store.replay(limit=limit)
        timeline = []
        for e in events:
            if event_types and e.type not in event_types:
                continue
            timeline.append({
                "id": e.id,
                "type": e.type.value,
                "source": e.source,
                "version": e.version,
                "summary": e.data.get("summary", str(e.data)[:100]),
                "timestamp": e.timestamp,
                "parent_id": e.parent_id,
            })
        return sorted(timeline, key=lambda x: x["timestamp"])


# ─── Singleton Instance ──────────────────────────────────────

event_bus = EventBus()
event_replay = EventReplaySystem(event_bus.store)
event_versioning = EventVersioning()
event_store = event_bus.store
