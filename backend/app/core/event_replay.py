"""
Event Replay System — allows replaying past events for debugging,
system recovery, and historical analysis.

Stores events in an append-only log (ring buffer + optional Redis streams)
and provides query/replay capabilities.
"""

import asyncio
import json
import logging
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

EventHandler = Callable[[dict], Any]


# ─── Replay Event ────────────────────────────────────────────


@dataclass
class ReplayEvent:
    """A single event recorded for replay."""
    id: str = field(default_factory=lambda: f"replay-{uuid.uuid4().hex[:8]}")
    event_type: str = ""
    source: str = ""
    data: dict = field(default_factory=dict)
    timestamp: float = field(default_factory=time.time)
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "event_type": self.event_type,
            "source": self.source,
            "data": self.data,
            "timestamp": self.timestamp,
            "tags": self.tags,
        }


# ─── Event Log Store ─────────────────────────────────────────


class EventLogStore:
    """Ring-buffer storage for replay events with optional Redis persistence."""

    def __init__(self, max_events: int = 5000):
        self._log: deque[ReplayEvent] = deque(maxlen=max_events)
        self._max_events = max_events
        self._redis_available = False

    def append(self, event: ReplayEvent):
        """Append an event to the log."""
        self._log.append(event)

    def query(self, event_type: Optional[str] = None,
              source: Optional[str] = None,
              tag: Optional[str] = None,
              since: Optional[float] = None,
              until: Optional[float] = None,
              limit: int = 100) -> list[dict]:
        """Query events with filters."""
        results = []

        for event in reversed(self._log):
            if len(results) >= limit:
                break

            if event_type and event.event_type != event_type:
                continue
            if source and event.source != source:
                continue
            if tag and tag not in event.tags:
                continue
            if since and event.timestamp < since:
                continue
            if until and event.timestamp > until:
                continue

            results.append(event.to_dict())

        return results

    def get_by_id(self, event_id: str) -> Optional[dict]:
        """Get a specific event by ID."""
        for event in self._log:
            if event.id == event_id:
                return event.to_dict()
        return None

    def get_event_types(self) -> list[str]:
        """Get all distinct event types in the log."""
        return list(set(e.event_type for e in self._log))

    def get_stats(self) -> dict:
        """Get log statistics."""
        if not self._log:
            return {"total_events": 0}

        time_range = self._log[-1].timestamp - self._log[0].timestamp
        return {
            "total_events": len(self._log),
            "max_events": self._max_events,
            "time_range_hours": round(time_range / 3600, 2),
            "unique_types": len(set(e.event_type for e in self._log)),
            "earliest": datetime.fromtimestamp(self._log[0].timestamp).isoformat(),
            "latest": datetime.fromtimestamp(self._log[-1].timestamp).isoformat(),
        }

    def clear(self):
        """Clear the event log."""
        self._log.clear()


# ─── Event Replay Engine ─────────────────────────────────────


class EventReplayEngine:
    """Replays stored events at normal or accelerated speed."""

    def __init__(self, store: EventLogStore):
        self._store = store
        self._handlers: dict[str, list[EventHandler]] = {}

    def on(self, event_type: str, handler: EventHandler):
        """Register a handler for a specific event type during replay."""
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    async def replay(self, event_type: Optional[str] = None,
                     speed: float = 1.0,
                     source: Optional[str] = None,
                     since: Optional[float] = None,
                     until: Optional[float] = None,
                     limit: int = 100) -> dict:
        """Replay events at the given speed multiplier.
        
        Args:
            speed: 1.0 = real-time, 2.0 = 2x, 0.5 = 0.5x, 0 = instant
            event_type: Optional event type filter
        """
        events = self._store.query(
            event_type=event_type,
            source=source,
            since=since,
            until=until,
            limit=limit,
        )

        if not events:
            return {"replayed": 0, "message": "No events to replay"}

        replayed = 0
        errors = 0
        previous_ts = None

        for event in events:
            # Calculate delay based on speed
            if previous_ts is not None and speed > 0:
                original_delta = event["timestamp"] - previous_ts
                replay_delay = original_delta / speed
                if replay_delay > 0:
                    await asyncio.sleep(min(replay_delay, 2.0))  # Cap at 2s

            # Trigger handlers
            handlers = self._handlers.get(event["event_type"], []) + self._handlers.get("*", [])
            for handler in handlers:
                try:
                    if asyncio.iscoroutinefunction(handler):
                        await handler(event)
                    else:
                        handler(event)
                except Exception as e:
                    logger.error(f"Replay handler error: {e}")
                    errors += 1

            replayed += 1
            previous_ts = event["timestamp"]

        return {
            "replayed": replayed,
            "errors": errors,
            "speed": speed,
            "filters": {
                "event_type": event_type,
                "source": source,
                "since": since,
                "until": until,
            },
        }

    async def replay_last(self, count: int = 10, speed: float = 0) -> dict:
        """Replay the last N events instantly (speed=0)."""
        return await self.replay(limit=count, speed=speed)


# ─── Event Recorder ──────────────────────────────────────────


class EventRecorder:
    """Records events from the distributed bus into the replay log."""

    def __init__(self, store: EventLogStore, bus=None):
        self._store = store
        self._bus = bus
        self._recording = False
        self._filter_types: set[str] = set()
        self._exclude_types: set[str] = {"heartbeat", "metrics"}

    def set_filters(self, include: Optional[list[str]] = None,
                    exclude: Optional[list[str]] = None):
        """Set event type filters."""
        if include:
            self._filter_types = set(include)
        if exclude:
            self._exclude_types = set(exclude)

    async def start_recording(self):
        """Start recording events from the bus."""
        if not self._bus:
            logger.warning("No event bus provided; recording requires a bus reference")
            return

        self._recording = True
        await self._bus.subscribe("*", self._on_event)
        logger.info("Event recording started (listening on all topics)")

    async def stop_recording(self):
        """Stop recording."""
        self._recording = False
        logger.info("Event recording stopped")

    async def _on_event(self, event):
        """Callback: record a bus event to the replay log."""
        if not self._recording:
            return

        # Apply filters
        if self._filter_types and event.topic not in self._filter_types:
            return
        if event.topic in self._exclude_types:
            return

        replay_event = ReplayEvent(
            event_type=event.topic,
            source=event.source,
            data=event.payload,
            timestamp=event.timestamp,
            tags=[event.topic],
        )
        self._store.append(replay_event)

    def get_recording_status(self) -> dict:
        return {
            "recording": self._recording,
            "filters": {
                "include": list(self._filter_types),
                "exclude": list(self._exclude_types),
            },
        }


# ─── Singleton ───────────────────────────────────────────────

event_log_store = EventLogStore()
event_replay_engine = EventReplayEngine(event_log_store)
event_recorder = EventRecorder(event_log_store)
