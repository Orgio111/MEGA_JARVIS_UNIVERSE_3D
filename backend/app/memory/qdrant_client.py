"""
Qdrant vector memory system — Jarvis's long-term memory.
Stores task results, patterns, and embeddings for semantic recall.
"""

import hashlib
import uuid
from typing import Optional

from app.config import settings


class MemoryClient:
    """Memory system using Qdrant vector database.
    
    Stores:
    - Task results and patterns
    - Success/failure records
    - Agent strategies that worked
    - Embeddings for semantic search
    """

    def __init__(self):
        self.collection = settings.QDRANT_COLLECTION
        self._client = None
        self._local_store: list = []  # Fallback when Qdrant is unavailable

    @property
    def client(self):
        """Lazy-init Qdrant client (allows startup without Qdrant running)."""
        if self._client is None:
            try:
                from qdrant_client import QdrantClient
                from qdrant_client.http import models
                self._client = QdrantClient(
                    host=settings.QDRANT_HOST,
                    port=settings.QDRANT_PORT,
                )
                # Ensure collection exists
                collections = self._client.get_collections().collections
                names = [c.name for c in collections]
                if self.collection not in names:
                    self._client.create_collection(
                        collection_name=self.collection,
                        vectors_config=models.VectorParams(
                            size=settings.EMBEDDING_DIM,
                            distance=models.Distance.COSINE,
                        ),
                    )
            except Exception:
                self._client = None  # Use local fallback
        return self._client

    def _hash(self, text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()

    def _mock_embedding(self, text: str) -> list:
        """Generate a deterministic mock embedding (for when no embedding model is available)."""
        h = hashlib.md5(text.encode()).hexdigest()
        return [int(h[i:i+2], 16) / 255.0 for i in range(0, min(settings.EMBEDDING_DIM * 2, len(h)), 2)]

    def store(self, task: str, result: str, score: float, metadata: Optional[dict] = None):
        """Store a memory entry."""
        point_id = self._hash(task + str(score))
        payload = {
            "task": task,
            "result": result,
            "score": score,
            "metadata": metadata or {},
        }

        if self.client:
            try:
                from qdrant_client.http import models
                self.client.upsert(
                    collection_name=self.collection,
                    points=[
                        models.PointStruct(
                            id=hash(point_id) % (2**63),
                            vector=self._mock_embedding(task),
                            payload=payload,
                        )
                    ],
                )
            except Exception:
                self._local_store.append(payload)
        else:
            self._local_store.append(payload)

    def search(self, query: str, limit: int = 10) -> list:
        """Search memories by semantic similarity."""
        if self.client:
            try:
                results = self.client.search(
                    collection_name=self.collection,
                    query_vector=self._mock_embedding(query),
                    limit=limit,
                )
                return [r.payload for r in results if hasattr(r, 'payload')]
            except Exception:
                pass

        # Fallback: simple keyword matching
        query_lower = query.lower()
        matches = [
            m for m in self._local_store
            if query_lower in m.get("task", "").lower()
            or query_lower in m.get("result", "").lower()
        ]
        return sorted(matches, key=lambda m: m.get("score", 0), reverse=True)[:limit]

    def get_stats(self) -> dict:
        """Get memory system statistics."""
        count = len(self._local_store)
        if self.client:
            try:
                collection_info = self.client.get_collection(self.collection)
                count = collection_info.points_count
            except Exception:
                pass
        return {
            "total_memories": count,
            "collection": self.collection,
            "backend": "qdrant" if self.client else "local_fallback",
        }

    def store_success_pattern(self, task: str, result: str, score: float):
        """Store a successful execution pattern (promotes it in memory)."""
        self.store(task, result, min(score * 1.1, 100), {"type": "success_pattern"})

    def store_failure(self, task: str, error: str):
        """Store a failure for learning."""
        self.store(task, error, 0, {"type": "failure"})


memory_client = MemoryClient()
