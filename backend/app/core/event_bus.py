"""
Distributed Event Bus — Redis Pub/Sub for cross-node agent communication.

Provides:
- Topic-based publish/subscribe
- Event persistence with Redis Streams
- Cross-node message routing
- Backpressure-aware event consumption

Falls back gracefully to an in-memory bus when Redis is unavailable.
"""

import asyncio
import json
import logging
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


# ─── Event Types ─────────────────────────────────────────────


@dataclass
class BusEvent:
    """A single event on the distributed bus."""
    id: str = field(default_factory=lambda: f"evt-{uuid.uuid4().hex[:10]}")
    topic: str = ""
    source: str = ""
    payload: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    ttl_seconds: float = 60.0

    def is_expired(self) -> bool:
        return time.time() - self.timestamp > self.ttl_seconds

    def to_json(self) -> str:
        return json.dumps({
            "id": self.id,
            "topic": self.topic,
            "source": self.source,
            "payload": self.payload,
            "timestamp": self.timestamp,
        })

    @classmethod
    def from_json(cls, data: str) -> Optional["BusEvent"]:
        try:
            obj = json.loads(data)
            return cls(
                id=obj.get("id", ""),
                topic=obj.get("topic", ""),
                source=obj.get("source", ""),
                payload=obj.get("payload", {}),
                timestamp=obj.get("timestamp", time.time()),
            )
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Failed to parse BusEvent: {e}")
            return None


# ─── Event Handler Type ──────────────────────────────────────

EventHandler = Callable[[BusEvent], Any]


# ─── In-Memory Event Bus (fallback) ──────────────────────────


class InMemoryEventBus:
    """Simple in-memory event bus (fallback when Redis is unavailable)."""

    def __init__(self):
        self._handlers: dict[str, list[EventHandler]] = {}
        self._event_history: list[BusEvent] = []
        self._max_history = 500

    def publish(self, event: BusEvent):
        """Publish an event to local subscribers."""
        handlers = self._handlers.get(event.topic, []) + self._handlers.get("*", [])
        for handler in handlers:
            try:
                if asyncio.iscoroutinefunction(handler):
                    asyncio.ensure_future(handler(event))
                else:
                    handler(event)
            except Exception as e:
                logger.error(f"Event handler error on topic '{event.topic}': {e}")

        self._event_history.append(event)
        if len(self._event_history) > self._max_history:
            self._event_history = self._event_history[-self._max_history:]

    def subscribe(self, topic: str, handler: EventHandler):
        """Subscribe to a topic (use '*' for all events)."""
        if topic not in self._handlers:
            self._handlers[topic] = []
        self._handlers[topic].append(handler)

    def unsubscribe(self, topic: str, handler: EventHandler):
        """Unsubscribe from a topic."""
        if topic in self._handlers:
            self._handlers[topic] = [h for h in self._handlers[topic] if h != handler]

    def get_history(self, topic: Optional[str] = None, limit: int = 100) -> list[dict]:
        """Get recent event history."""
        events = self._event_history
        if topic:
            events = [e for e in events if e.topic == topic]
        return [
            {
                "id": e.id,
                "topic": e.topic,
                "source": e.source,
                "payload": e.payload,
                "timestamp": e.timestamp,
            }
            for e in events[-limit:]
        ]


# ─── Distributed Event Bus ───────────────────────────────────


class DistributedEventBus:
    """Distributed event bus backed by Redis Pub/Sub with in-memory fallback."""

    def __init__(self):
        self._local_bus = InMemoryEventBus()
        self._redis: Any = None  # Reusable Redis connection
        self._redis_pubsub = None
        self._redis_listener_task: Optional[asyncio.Task] = None
        self._running = False
        self._redis_available = False
        self._instance_id = f"node-{uuid.uuid4().hex[:6]}"

    async def _connect_redis(self) -> bool:
        """Attempt to connect to Redis and store the reusable connection."""
        try:
            import redis.asyncio as aioredis
            from app.config import settings

            self._redis = aioredis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=0,
                decode_responses=True,
            )
            await self._redis.ping()
            self._redis_pubsub = self._redis.pubsub()
            logger.info("✅ Distributed event bus connected to Redis")
            return True
        except ImportError:
            logger.warning("redis.asyncio not installed; using in-memory event bus")
        except Exception as e:
            logger.warning(f"Redis unavailable ({e}); using in-memory event bus")
        return False

    async def start(self):
        """Start the event bus."""
        self._running = True
        self._redis_available = await self._connect_redis()

        if self._redis_available and self._redis_pubsub:
            self._redis_listener_task = asyncio.create_task(self._redis_listener())
            logger.info(f"Distributed event bus started (instance: {self._instance_id})")
        else:
            logger.info(f"In-memory event bus started (instance: {self._instance_id})")

    async def stop(self):
        """Stop the event bus."""
        self._running = False
        if self._redis_listener_task:
            self._redis_listener_task.cancel()
            try:
                await self._redis_listener_task
            except asyncio.CancelledError:
                pass
        # Close Redis connection
        if self._redis:
            try:
                await self._redis.aclose()
            except Exception:
                pass
        logger.info("Event bus stopped")

    async def publish(self, event: BusEvent):
        """Publish an event to the bus (both Redis and local)."""
        event.source = event.source or self._instance_id

        # Always publish locally first
        self._local_bus.publish(event)

        # Also publish to Redis for other nodes (reuse stored connection)
        if self._redis_available and hasattr(self, '_redis') and self._redis is not None:
            try:
                await self._redis.publish(event.topic, event.to_json())
                await self._redis.xadd(
                    f"event_stream:{event.topic}",
                    {"data": event.to_json()},
                    maxlen=1000,
                )
            except Exception as e:
                logger.debug(f"Redis publish failed (non-critical): {e}")

    async def subscribe(self, topic: str, handler: EventHandler):
        """Subscribe to a topic locally."""
        self._local_bus.subscribe(topic, handler)

        # Also subscribe via Redis Pub/Sub
        if self._redis_available and self._redis_pubsub:
            try:
                await self._redis_pubsub.subscribe(topic)
                logger.debug(f"Subscribed to Redis topic: {topic}")
            except Exception as e:
                logger.warning(f"Redis subscribe failed for '{topic}': {e}")

    async def unsubscribe(self, topic: str, handler: EventHandler):
        """Unsubscribe from a topic."""
        self._local_bus.unsubscribe(topic, handler)

    def _get_local_handlers(self, topic: str) -> list:
        """Get all local handlers for a topic (including wildcard)."""
        return (
            self._local_bus._handlers.get(topic, []) +
            self._local_bus._handlers.get("*", [])
        )

    async def _redis_listener(self):
        """Background task: listen for Redis Pub/Sub messages."""
        if not self._redis_pubsub:
            return

        try:
            async for message in self._redis_pubsub.listen():
                if not self._running:
                    break
                if message["type"] != "message":
                    continue

                event = BusEvent.from_json(message["data"])
                if event and event.source != self._instance_id:
                    # Route to local subscribers (skip handler that published to Redis)
                    for handler in self._get_local_handlers(event.topic):
                        try:
                            if asyncio.iscoroutinefunction(handler):
                                await handler(event)
                            else:
                                handler(event)
                        except Exception as e:
                            logger.error(f"Redis handler error: {e}")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"Redis listener error: {e}")

    def get_history(self, topic: Optional[str] = None, limit: int = 100) -> list[dict]:
        """Get recent event history from local bus."""
        return self._local_bus.get_history(topic, limit)


# ─── Singleton ───────────────────────────────────────────────

distributed_bus = DistributedEventBus()
