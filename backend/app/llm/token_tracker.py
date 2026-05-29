"""
Token Usage Optimization — tracks, caches, and optimizes token consumption.

Features:
- Per-model token counting and cost tracking
- Response caching (exact prompt matches skip LLM call)
- Cost-aware model routing analytics
- Usage reports for monitoring/budgeting
"""

import hashlib
import json
import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field, replace
from typing import Optional

logger = logging.getLogger(__name__)


# ─── Token Usage Record ──────────────────────────────────────


@dataclass
class TokenUsage:
    """Token usage for a single LLM call."""
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost: float = 0.0
    duration_ms: float = 0.0
    category: str = "unknown"
    timestamp: float = field(default_factory=time.time)


# ─── Response Cache Entry ────────────────────────────────────


@dataclass
class CacheEntry:
    """A cached LLM response."""
    key: str
    response: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    created_at: float = field(default_factory=time.time)
    access_count: int = 0
    last_accessed: float = field(default_factory=time.time)

    @property
    def age_hours(self) -> float:
        return (time.time() - self.created_at) / 3600


# ─── Token Usage Tracker ─────────────────────────────────────


class TokenUsageTracker:
    """Tracks token usage across all models with cost estimation."""

    # Estimated cost per 1K tokens (USD) — rough NIM pricing
    MODEL_COST_PER_1K: dict[str, float] = {
        "deepseek-ai/deepseek-v4-flash": 0.0001,
        "mistralai/mixtral-8x22b-instruct-v0.1": 0.0004,
        "meta/llama-3.1-70b-instruct": 0.0002,
        "meta/llama-3.1-8b-instruct": 0.00005,
    }
    DEFAULT_COST: float = 0.0002

    def __init__(self):
        self._usage_history: deque[TokenUsage] = deque(maxlen=10000)
        self._daily_stats: dict[str, dict] = defaultdict(lambda: {
            "total_prompt_tokens": 0,
            "total_completion_tokens": 0,
            "total_calls": 0,
            "total_cost": 0.0,
            "avg_duration_ms": 0.0,
        })
        self._session_start = time.time()
        self._lock_available = True  # Simple flag since no async needed for most ops

    def record_usage(self, model: str, prompt_tokens: int = 0,
                     completion_tokens: int = 0, duration_ms: float = 0.0,
                     category: str = "unknown"):
        """Record token usage for a single call."""
        cost_per_1k = self.MODEL_COST_PER_1K.get(model, self.DEFAULT_COST)
        total_tokens = prompt_tokens + completion_tokens
        estimated_cost = (total_tokens / 1000) * cost_per_1k

        usage = TokenUsage(
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            estimated_cost=estimated_cost,
            duration_ms=duration_ms,
            category=category,
        )

        self._usage_history.append(usage)

        # Update daily stats
        day_key = time.strftime("%Y-%m-%d")
        stats = self._daily_stats[day_key]
        stats["total_prompt_tokens"] += prompt_tokens
        stats["total_completion_tokens"] += completion_tokens
        stats["total_calls"] += 1
        stats["total_cost"] += estimated_cost
        # Running avg
        n = stats["total_calls"]
        stats["avg_duration_ms"] = (
            (stats["avg_duration_ms"] * (n - 1) + duration_ms) / n
        )

    def estimate_tokens(self, text: str) -> int:
        """Rough token count estimation (~4 chars per token for English)."""
        return max(1, len(text) // 4)

    def get_session_stats(self) -> dict:
        """Get statistics for the current session."""
        total_calls = len(self._usage_history)
        if total_calls == 0:
            return {"total_calls": 0, "session_duration_hours": 0}

        total_tokens = sum(u.total_tokens for u in self._usage_history)
        total_cost = sum(u.estimated_cost for u in self._usage_history)
        durations = [u.duration_ms for u in self._usage_history if u.duration_ms > 0]

        # Model breakdown
        model_breakdown: dict = {}
        for u in self._usage_history:
            if u.model not in model_breakdown:
                model_breakdown[u.model] = {"calls": 0, "tokens": 0, "cost": 0.0}
            model_breakdown[u.model]["calls"] += 1
            model_breakdown[u.model]["tokens"] += u.total_tokens
            model_breakdown[u.model]["cost"] += u.estimated_cost

        session_hours = (time.time() - self._session_start) / 3600

        return {
            "total_calls": total_calls,
            "total_tokens": total_tokens,
            "total_cost_usd": round(total_cost, 6),
            "avg_duration_ms": round(sum(durations) / len(durations), 2) if durations else 0,
            "session_duration_hours": round(session_hours, 2),
            "tokens_per_hour": round(total_tokens / session_hours, 1) if session_hours > 0 else 0,
            "cost_per_hour_usd": round(total_cost / session_hours, 6) if session_hours > 0 else 0,
            "model_breakdown": model_breakdown,
        }

    def get_daily_stats(self, days: int = 7) -> list[dict]:
        """Get daily usage stats for the last N days."""
        results = []
        for i in range(days):
            day_key = (time.localtime(time.time() - i * 86400))
            day_str = time.strftime("%Y-%m-%d", day_key)
            stats = self._daily_stats.get(day_str, {})
            results.append({
                "date": day_str,
                **stats,
            })
        return results

# ─── Response Cache ──────────────────────────────────────────


class ResponseCache:
    """Caches LLM responses for exact prompt matches to save tokens."""

    def __init__(self, max_entries: int = 500, ttl_hours: int = 24):
        self._cache: dict[str, CacheEntry] = {}
        self._max_entries = max_entries
        self._ttl_hours = ttl_hours
        self._hits = 0
        self._misses = 0

    def _make_key(self, prompt: str, system_prompt: Optional[str],
                  model: str, temperature: float) -> str:
        """Create a deterministic cache key."""
        raw = f"{prompt}||{system_prompt or ''}||{model}||{temperature}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def get(self, prompt: str, system_prompt: Optional[str] = None,
            model: str = "", temperature: float = 0.7) -> Optional[str]:
        """Get cached response if available and not expired."""
        key = self._make_key(prompt, system_prompt, model, temperature)
        entry = self._cache.get(key)

        if entry is None:
            self._misses += 1
            return None

        # Check TTL
        if entry.age_hours > self._ttl_hours:
            del self._cache[key]
            self._misses += 1
            return None

        entry.access_count += 1
        entry.last_accessed = time.time()
        self._hits += 1
        logger.debug(f"Cache HIT for key={key[:12]}... ({entry.model})")
        return entry.response

    def set(self, prompt: str, response: str, model: str = "",
            system_prompt: Optional[str] = None, temperature: float = 0.7,
            prompt_tokens: int = 0, completion_tokens: int = 0):
        """Cache a response."""
        key = self._make_key(prompt, system_prompt, model, temperature)

        # Evict oldest entries if at capacity
        if len(self._cache) >= self._max_entries:
            oldest = min(self._cache.items(), key=lambda x: x[1].last_accessed)
            del self._cache[oldest[0]]

        self._cache[key] = CacheEntry(
            key=key,
            response=response,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    @property
    def hit_rate(self) -> float:
        total = self._hits + self._misses
        return self._hits / total if total > 0 else 0.0

    def get_stats(self) -> dict:
        return {
            "entries": len(self._cache),
            "max_entries": self._max_entries,
            "hits": self._hits,
            "misses": self._misses,
            "hit_rate": round(self.hit_rate, 3),
            "ttl_hours": self._ttl_hours,
        }

    def clear(self):
        """Clear the entire cache."""
        self._cache.clear()
        self._hits = 0
        self._misses = 0


# ─── Singleton ───────────────────────────────────────────────

token_tracker = TokenUsageTracker()
response_cache = ResponseCache()
