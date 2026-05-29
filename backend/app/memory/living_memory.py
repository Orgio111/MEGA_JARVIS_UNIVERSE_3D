"""
Living Memory System — Layer 3: Memory Lifecycle Engine
Intelligent memory management with decay, importance scoring, compression, and cross-agent sharing.
Memory is not just stored — it lives, evolves, and dies.
"""

import asyncio
import logging
import math
import time
import uuid
from enum import Enum
from typing import Optional
from dataclasses import dataclass, field

from app.config import settings
from app.memory.qdrant_client import memory_client
from app.core.events import broadcast_memory_event

logger = logging.getLogger(__name__)


# ─── Memory Types ────────────────────────────────────────────


class MemoryType(Enum):
    EPISODIC = "episodic"        # Specific events/experiences
    SEMANTIC = "semantic"        # General knowledge/patterns
    PROCEDURAL = "procedural"    # How to do things
    STRATEGIC = "strategic"      # High-level strategies
    EMOTIONAL = "emotional"      # Emotion-tagged experiences


class MemoryAccess(Enum):
    PUBLIC = "public"            # Accessible by all agents
    SHARED = "shared"            # Accessible by agent groups
    PRIVATE = "private"          # Only accessible by originating agent


# ─── Memory Record ───────────────────────────────────────────


@dataclass
class MemoryRecord:
    """A living memory entry with lifecycle tracking."""
    id: str = field(default_factory=lambda: f"mem-{uuid.uuid4().hex[:10]}")
    type: MemoryType = MemoryType.EPISODIC
    access: MemoryAccess = MemoryAccess.SHARED
    task: str = ""
    content: str = ""
    source_agent: str = ""
    tags: list[str] = field(default_factory=list)
    embedding: Optional[list[float]] = None

    # Importance & decay
    importance_score: float = 0.5        # 0.0 - 1.0
    access_count: int = 0                 # How many times retrieved
    last_accessed: float = field(default_factory=time.time)
    created_at: float = field(default_factory=time.time)
    decay_rate: float = 0.01              # How fast it fades per day

    # Compression
    compressed: bool = False
    parent_memory_id: Optional[str] = None  # If compressed, link to parent
    child_memory_ids: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "type": self.type.value,
            "access": self.access.value,
            "task": self.task[:100],
            "content_preview": self.content[:200],
            "source_agent": self.source_agent,
            "tags": self.tags,
            "importance_score": self.importance_score,
            "access_count": self.access_count,
            "last_accessed": self.last_accessed,
            "created_at": self.created_at,
            "decay_rate": self.decay_rate,
            "compressed": self.compressed,
            "parent_memory_id": self.parent_memory_id,
        }

    def current_importance(self, current_time: Optional[float] = None) -> float:
        """Calculate current importance accounting for decay over time."""
        if current_time is None:
            current_time = time.time()
        elapsed_days = (current_time - self.created_at) / 86400
        decay_factor = math.exp(-self.decay_rate * elapsed_days)
        access_bonus = math.log2(self.access_count + 1) * 0.05
        return min(1.0, self.importance_score * decay_factor + access_bonus)


# ─── Importance Scorer ───────────────────────────────────────


class ImportanceScorer:
    """Scores memory importance for long-term vs short-term retention."""

    def score_memory(self, content: str, task: str,
                     access_count: int, age_days: float) -> float:
        """Calculate importance score for a memory."""
        score = 0.5  # Base

        # Content length → substance
        if len(content) > 100:
            score += 0.1
        if len(content) > 500:
            score += 0.1

        # Successful patterns are more important
        if any(w in content.lower() for w in ["success", "solved", "completed", "fixed"]):
            score += 0.15
        if any(w in content.lower() for w in ["error", "failed", "bug", "crash"]):
            score += 0.1  # Failures are also important to remember

        # Task complexity
        if len(task) > 50:
            score += 0.05

        # Access frequency bonus
        if access_count > 5:
            score += 0.1
        if access_count > 20:
            score += 0.1

        # Age penalty (old memories less relevant unless frequently accessed)
        if age_days > 7 and access_count < 3:
            score -= 0.1
        if age_days > 30 and access_count < 10:
            score -= 0.1

        # Boost very recently created memories
        if age_days < 1:
            score += 0.1

        return max(0.0, min(1.0, score))

    def classify_lifecycle(self, score: float) -> str:
        """Classify where this memory belongs in the lifecycle."""
        if score >= 0.8:
            return "long_term"    # Core knowledge, kept forever
        elif score >= 0.5:
            return "medium_term"  # Useful knowledge, kept for a while
        elif score >= 0.2:
            return "short_term"   # Recent but not critical
        else:
            return "ephemeral"    # Will be decayed/filtered soon


# ─── Memory Decay Engine ─────────────────────────────────────


class MemoryDecayEngine:
    """Manages memory decay — old and unimportant memories fade away."""

    def __init__(self):
        self._memories: dict[str, MemoryRecord] = {}
        self._decay_task: Optional[asyncio.Task] = None
        self._running = False

    def register_memory(self, memory: MemoryRecord):
        """Register a memory for lifecycle tracking."""
        self._memories[memory.id] = memory

    def get_memory(self, memory_id: str) -> Optional[MemoryRecord]:
        """Get a memory by ID."""
        memory = self._memories.get(memory_id)
        if memory:
            memory.access_count += 1
            memory.last_accessed = time.time()
        return memory

    def decay_cycle(self) -> list[str]:
        """Run one decay cycle. Returns IDs of memories that have faded."""
        now = time.time()
        faded = []

        for mem_id, memory in list(self._memories.items()):
            current_imp = memory.current_importance(now)
            if current_imp < 0.1:
                faded.append(mem_id)

            # Update decay rate based on importance
            if current_imp > 0.8:
                memory.decay_rate = max(0.001, memory.decay_rate * 0.99)
            elif current_imp < 0.3:
                memory.decay_rate = min(0.1, memory.decay_rate * 1.01)

        # Remove faded memories
        for mem_id in faded:
            del self._memories[mem_id]

        if faded:
            logger.info(f"Memory decay: {len(faded)} memories faded")

        return faded

    async def start_decay_loop(self, interval_seconds: int = 3600):
        """Start the background decay loop."""
        self._running = True
        self._decay_task = asyncio.create_task(self._decay_loop(interval_seconds))
        logger.info(f"Memory decay loop started (interval={interval_seconds}s)")

    async def stop_decay_loop(self):
        """Stop the decay loop."""
        self._running = False
        if self._decay_task:
            self._decay_task.cancel()
            self._decay_task = None

    async def _decay_loop(self, interval: int):
        """Background loop that runs decay cycles."""
        while self._running:
            await asyncio.sleep(interval)
            try:
                faded = self.decay_cycle()
                if faded:
                    await broadcast_memory_event({
                        "type": "memory_decay",
                        "faded_count": len(faded),
                        "faded_ids": faded[:10],
                    })
            except Exception as e:
                logger.error(f"Decay cycle error: {e}")

    def get_stats(self) -> dict:
        """Get decay engine statistics."""
        now = time.time()
        importance_distribution = {"ephemeral": 0, "short_term": 0,
                                   "medium_term": 0, "long_term": 0}
        for mem in self._memories.values():
            imp = mem.current_importance(now)
            if imp < 0.2:
                importance_distribution["ephemeral"] += 1
            elif imp < 0.5:
                importance_distribution["short_term"] += 1
            elif imp < 0.8:
                importance_distribution["medium_term"] += 1
            else:
                importance_distribution["long_term"] += 1

        return {
            "total_memories": len(self._memories),
            "importance_distribution": importance_distribution,
        }


# ─── Memory Compression Engine ───────────────────────────────


class MemoryCompressionEngine:
    """Compresses similar memories into higher-level abstractions."""

    def __init__(self, decay_engine: MemoryDecayEngine):
        self._decay = decay_engine
        self._compression_stats = {"runs": 0, "total_compressed": 0, "total_saved": 0}

    def find_similar_memories(self, threshold: float = 0.7) -> list[tuple[str, str]]:
        """Find pairs of similar memories that could be compressed."""
        memories = list(self._decay._memories.values())
        pairs = []

        for i in range(len(memories)):
            for j in range(i + 1, len(memories)):
                a, b = memories[i], memories[j]
                # Simple text overlap similarity (could use embeddings)
                a_words = set(a.task.lower().split())
                b_words = set(b.task.lower().split())
                if len(a_words) > 0 and len(b_words) > 0:
                    overlap = len(a_words & b_words) / max(len(a_words | b_words), 1)
                    if overlap > threshold and a.type == b.type:
                        pairs.append((a.id, b.id))

        return pairs

    def compress_pair(self, mem_a: MemoryRecord, mem_b: MemoryRecord) -> MemoryRecord:
        """Compress two memories into one higher-level abstraction."""
        compressed = MemoryRecord(
            type=mem_a.type,
            access=MemoryAccess.PUBLIC,
            task=f"[Compressed] {mem_a.task} / {mem_b.task}",
            content=f"Compressed from:\n1. {mem_a.content[:200]}\n2. {mem_b.content[:200]}",
            source_agent="memory_compressor",
            tags=list(set(mem_a.tags + mem_b.tags)),
            importance_score=max(mem_a.importance_score, mem_b.importance_score),
            compressed=True,
            child_memory_ids=[mem_a.id, mem_b.id],
        )

        mem_a.parent_memory_id = compressed.id
        mem_b.parent_memory_id = compressed.id

        self._compression_stats["runs"] += 1
        self._compression_stats["total_compressed"] += 2
        self._compression_stats["total_saved"] += 1

        return compressed

    def get_stats(self) -> dict:
        """Get compression statistics."""
        return self._compression_stats


# ─── Cross-Agent Memory Sharing ──────────────────────────────


class CrossAgentMemorySharing:
    """Manages memory sharing rules between different agent types."""

    def __init__(self, decay_engine: MemoryDecayEngine):
        self._decay = decay_engine
        # Default sharing matrix
        self._sharing_rules: dict[str, dict[str, bool]] = {
            "coder": {"coder": True, "browser": True, "research": True, "system": True},
            "browser": {"coder": True, "browser": True, "research": True, "system": False},
            "research": {"coder": True, "browser": True, "research": True, "system": True},
            "system": {"coder": True, "browser": False, "research": True, "system": True},
            "coordinator": {"coder": True, "browser": True, "research": True, "system": True},
        }

    def can_share(self, source_type: str, target_type: str) -> bool:
        """Check if a memory from source_type can be shared with target_type."""
        return self._sharing_rules.get(source_type, {}).get(target_type, False)

    def get_shared_memories(self, agent_type: str) -> list[MemoryRecord]:
        """Get all memories shareable with this agent type."""
        shared = []
        for mem in self._decay._memories.values():
            if mem.access == MemoryAccess.PUBLIC:
                shared.append(mem)
            elif mem.access == MemoryAccess.SHARED:
                source_type = mem.source_agent.split("-")[0] if mem.source_agent else ""
                if self.can_share(source_type, agent_type):
                    shared.append(mem)
        return shared

    def set_sharing_rule(self, source_type: str, target_type: str, allowed: bool):
        """Set a sharing rule between agent types."""
        if source_type not in self._sharing_rules:
            self._sharing_rules[source_type] = {}
        self._sharing_rules[source_type][target_type] = allowed

    def get_sharing_matrix(self) -> dict:
        """Get the full sharing matrix."""
        return dict(self._sharing_rules)


# ─── Living Memory Orchestrator ──────────────────────────────


class LivingMemorySystem:
    """Orchestrates the complete living memory lifecycle."""

    def __init__(self):
        self.decay_engine = MemoryDecayEngine()
        self.importance_scorer = ImportanceScorer()
        self.compression_engine = MemoryCompressionEngine(self.decay_engine)
        self.sharing_manager = CrossAgentMemorySharing(self.decay_engine)

    def store(self, task: str, content: str, source_agent: str = "",
              mem_type: MemoryType = MemoryType.EPISODIC,
              access: MemoryAccess = MemoryAccess.SHARED,
              tags: Optional[list[str]] = None) -> MemoryRecord:
        """Store a memory with full lifecycle tracking."""
        memory = MemoryRecord(
            type=mem_type,
            access=access,
            task=task,
            content=content,
            source_agent=source_agent,
            tags=tags or [],
            importance_score=self.importance_scorer.score_memory(
                content, task, 0, 0
            ),
        )

        self.decay_engine.register_memory(memory)

        # Also store in Qdrant for vector search
        try:
            memory_client.store(
                task=task,
                result=content,
                score=memory.importance_score * 100,
                metadata={
                    "memory_id": memory.id,
                    "type": mem_type.value,
                    "access": access.value,
                    "source_agent": source_agent,
                    "importance": memory.importance_score,
                    "tags": tags or [],
                },
            )
        except Exception:
            pass

        logger.debug(f"Memory stored: {memory.id} ({mem_type.value}, imp={memory.importance_score:.2f})")

        asyncio.ensure_future(
            broadcast_memory_event({
                "type": "memory_stored",
                "memory_id": memory.id,
                "task": task[:100],
                "importance": memory.importance_score,
                "mem_type": mem_type.value,
            })
        )

        return memory

    def search(self, query: str, limit: int = 10,
               agent_type: Optional[str] = None) -> list[MemoryRecord]:
        """Search memories with lifecycle awareness."""
        results = []

        # Search in memory store
        if agent_type:
            results = self.sharing_manager.get_shared_memories(agent_type)
            results.sort(key=lambda m: m.current_importance(), reverse=True)
        else:
            results = sorted(
                self.decay_engine._memories.values(),
                key=lambda m: m.current_importance(),
                reverse=True,
            )

        # Text filter
        query_lower = query.lower()
        if query:
            results = [
                m for m in results
                if query_lower in m.task.lower()
                or query_lower in m.content.lower()
                or any(query_lower in t.lower() for t in m.tags)
            ]

        # Update access counts
        for m in results[:limit]:
            m.access_count += 1
            m.last_accessed = time.time()

        return results[:limit]

    async def run_compression(self):
        """Run a compression cycle."""
        pairs = self.compression_engine.find_similar_memories()
        for a_id, b_id in pairs:
            mem_a = self.decay_engine.get_memory(a_id)
            mem_b = self.decay_engine.get_memory(b_id)
            if mem_a and mem_b:
                compressed = self.compression_engine.compress_pair(mem_a, mem_b)
                self.decay_engine.register_memory(compressed)

                await broadcast_memory_event({
                    "type": "memory_compressed",
                    "parent_ids": [a_id, b_id],
                    "compressed_id": compressed.id,
                })

        if pairs:
            logger.info(f"Compression: {len(pairs)} pairs merged")

    def get_full_stats(self) -> dict:
        """Get complete memory system statistics."""
        return {
            "decay": self.decay_engine.get_stats(),
            "compression": self.compression_engine.get_stats(),
            "qdrant": memory_client.get_stats(),
        }


# ─── Singleton ───────────────────────────────────────────────

living_memory = LivingMemorySystem()
