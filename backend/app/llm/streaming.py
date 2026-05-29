"""
NIM Streaming Support — SSE-based token streaming for real-time responses.

Allows the swarm to stream LLM responses token-by-token to:
- Frontend for live display
- Agent-to-agent for progressive processing
- Long-running tasks for early error detection
"""

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import AsyncIterator, Optional

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


# ─── Stream Events ───────────────────────────────────────────


@dataclass
class StreamEvent:
    """A single streaming event (token, error, or done)."""
    type: str  # "token", "error", "done", "metadata"
    data: str = ""
    metadata: dict = field(default_factory=dict)
    ts: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "data": self.data,
            "metadata": self.metadata,
            "ts": self.ts,
        }


# ─── Stream Session ──────────────────────────────────────────


@dataclass
class StreamSession:
    """Tracks an active streaming session."""
    id: str
    model: str
    started_at: float = field(default_factory=time.time)
    token_count: int = 0
    full_response: list[str] = field(default_factory=list)
    finished: bool = False
    error: Optional[str] = None

    @property
    def duration_ms(self) -> float:
        return (time.time() - self.started_at) * 1000

    @property
    def text(self) -> str:
        return "".join(self.full_response)


# ─── Streaming Client ────────────────────────────────────────


class StreamingClient:
    """Handles SSE-based streaming from NIM API."""

    def __init__(self):
        self._active_sessions: dict[str, StreamSession] = {}

    async def stream_chat(
        self,
        messages: list,
        model: str = "",
        temperature: float = 0.7,
        max_tokens: int = 2048,
        session_id: Optional[str] = None,
    ) -> AsyncIterator[StreamEvent]:
        """Stream a chat completion from NIM, yielding tokens one by one.
        
        Usage:
            async for event in client.stream_chat(messages):
                if event.type == "token":
                    print(event.data, end="")
                elif event.type == "done":
                    break
        """
        import uuid

        session = StreamSession(
            id=session_id or f"stream-{uuid.uuid4().hex[:8]}",
            model=model or settings.NIM_MODEL,
        )
        self._active_sessions[session.id] = session

        if not settings.NVIDIA_API_KEY:
            yield StreamEvent(
                type="error",
                data="NVIDIA_API_KEY not configured",
            )
            session.finished = True
            session.error = "API key not configured"
            return

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                async with client.stream(
                    "POST",
                    settings.NIM_URL,
                    headers={
                        "Authorization": f"Bearer {settings.NVIDIA_API_KEY}",
                        "Content-Type": "application/json",
                        "Accept": "text/event-stream",
                    },
                    json={
                        "model": model or settings.NIM_MODEL,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                        "stream": True,
                    },
                ) as response:
                    response.raise_for_status()

                    # Yield metadata event first
                    yield StreamEvent(type="metadata", metadata={
                        "model": session.model,
                        "session_id": session.id,
                    })

                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        if line.startswith("data: "):
                            data_str = line[6:].strip()
                            if data_str == "[DONE]":
                                break
                            try:
                                chunk = json.loads(data_str)
                                delta = chunk.get("choices", [{}])[0].get("delta", {})
                                content = delta.get("content", "")
                                if content:
                                    session.token_count += 1
                                    session.full_response.append(content)
                                    yield StreamEvent(type="token", data=content)
                            except json.JSONDecodeError:
                                continue

                    session.finished = True
                    yield StreamEvent(type="done", metadata={
                        "tokens": session.token_count,
                        "duration_ms": session.duration_ms,
                    })

        except httpx.TimeoutException:
            session.finished = True
            session.error = "Stream timeout"
            yield StreamEvent(type="error", data="Stream timeout after 60s")
        except Exception as e:
            session.finished = True
            session.error = str(e)
            yield StreamEvent(type="error", data=str(e))

    async def stream_response(
        self,
        prompt: str,
        system_prompt: Optional[str] = None,
        model: Optional[str] = None,
        **kwargs,
    ) -> AsyncIterator[StreamEvent]:
        """Convenience wrapper: stream a simple prompt/response pair."""
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        async for event in self.stream_chat(messages, model=model or settings.NIM_MODEL, **kwargs):
            yield event

    def get_session(self, session_id: str) -> Optional[StreamSession]:
        """Get an active session by ID (for polling/progress tracking)."""
        return self._active_sessions.get(session_id)

    def cleanup_session(self, session_id: str):
        """Remove a completed/failed session from tracking."""
        self._active_sessions.pop(session_id, None)

    def get_active_count(self) -> int:
        """Get number of currently active streaming sessions."""
        return len(self._active_sessions)


# ─── Singleton ───────────────────────────────────────────────

streaming_client = StreamingClient()
