"""
Execution Tracing System — Layer 1a: Fully Parallel Execution & Trace

Tracks every operation in the swarm with nested spans, timing, and
structured metadata. Provides a trace store for debugging and replay.

Design:
- TraceContext: one per top-level task
- TraceSpan: one per execution step (agent dispatch, LLM call, etc.)
- Rings a bell for every span so the system can be audited later
"""

import asyncio
import logging
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


# ─── Span / Trace dataclasses ────────────────────────────────


@dataclass
class TraceSpan:
    """A single span in an execution trace."""
    id: str = field(default_factory=lambda: f"span-{uuid.uuid4().hex[:8]}")
    trace_id: str = ""
    parent_id: Optional[str] = None
    operation: str = ""             # e.g. "plan", "dispatch.code", "nim.call"
    status: str = "pending"         # pending → running → ok | error
    started_at: float = 0.0
    finished_at: float = 0.0
    duration_ms: float = 0.0
    metadata: dict = field(default_factory=dict)
    error: Optional[str] = None

    def start(self):
        self.started_at = time.time()
        self.status = "running"

    def finish(self, error: Optional[str] = None):
        self.finished_at = time.time()
        self.duration_ms = (self.finished_at - self.started_at) * 1000
        self.status = "error" if error else "ok"
        self.error = error

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "trace_id": self.trace_id,
            "parent_id": self.parent_id,
            "operation": self.operation,
            "status": self.status,
            "started_at": self.started_at,
            "duration_ms": round(self.duration_ms, 2),
            "metadata": self.metadata,
            "error": self.error,
        }


@dataclass
class TraceContext:
    """Context for a full execution trace (one per top-level task)."""
    id: str = field(default_factory=lambda: f"trace-{uuid.uuid4().hex[:12]}")
    task: str = ""
    mode: str = "auto"
    started_at: float = field(default_factory=time.time)
    finished_at: float = 0.0
    total_duration_ms: float = 0.0
    spans: list[TraceSpan] = field(default_factory=list)
    result_score: float = 0.0
    metadata: dict = field(default_factory=dict)

    def create_span(self, operation: str, parent_id: Optional[str] = None,
                    metadata: Optional[dict] = None) -> TraceSpan:
        span = TraceSpan(
            trace_id=self.id,
            parent_id=parent_id,
            operation=operation,
            metadata=metadata or {},
        )
        span.start()
        self.spans.append(span)
        return span

    def finish(self, score: float = 0.0):
        self.finished_at = time.time()
        self.total_duration_ms = (self.finished_at - self.started_at) * 1000
        self.result_score = score

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "task": self.task[:200],
            "mode": self.mode,
            "total_duration_ms": round(self.total_duration_ms, 2),
            "result_score": round(self.result_score, 1),
            "span_count": len(self.spans),
            "spans": [s.to_dict() for s in self.spans],
            "started_at": self.started_at,
        }


# ─── Trace Store (ring buffer) ───────────────────────────────


class TraceStore:
    """In-memory trace store with a ring buffer of recent traces."""

    def __init__(self, max_traces: int = 200):
        self._traces: deque[TraceContext] = deque(maxlen=max_traces)
        self._lock = asyncio.Lock()

    async def store(self, trace: TraceContext):
        async with self._lock:
            self._traces.append(trace)

    async def get_recent(self, limit: int = 20) -> list[TraceContext]:
        async with self._lock:
            return list(self._traces)[-limit:]

    async def get_by_id(self, trace_id: str) -> Optional[TraceContext]:
        async with self._lock:
            for t in self._traces:
                if t.id == trace_id:
                    return t
            return None

    async def get_stats(self) -> dict:
        async with self._lock:
            if not self._traces:
                return {"total": 0}
            durations = [t.total_duration_ms for t in self._traces if t.total_duration_ms > 0]
            scores = [t.result_score for t in self._traces if t.result_score > 0]
            return {
                "total_traces": len(self._traces),
                "avg_duration_ms": round(sum(durations) / len(durations), 2) if durations else 0,
                "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
                "max_duration_ms": round(max(durations), 2) if durations else 0,
                "min_duration_ms": round(min(durations), 2) if durations else 0,
            }


# ─── Singleton ───────────────────────────────────────────────

trace_store = TraceStore()
