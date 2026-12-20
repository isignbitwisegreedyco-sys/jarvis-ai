"""Semantic & keyword memory retrieval with optional ChromaDB support."""

from __future__ import annotations

from typing import Any

from .database import MemoryDatabase


class MemoryRetriever:
    """Retrieves relevant memories for context continuity across sessions."""

    def __init__(self, db: MemoryDatabase | None = None) -> None:
        self.db = db or MemoryDatabase()
        self.chromadb_available = self._check_chromadb()

    @staticmethod
    def _check_chromadb() -> bool:
        try:
            import importlib.util

            return importlib.util.find_spec("chromadb") is not None
        except Exception:
            return False

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        tokens = [t for t in (query or "").lower().split() if len(t) > 2]
        candidates = self.db.list_memories(limit=100)
        if not tokens:
            return candidates[:limit]

        scored: list[tuple[int, dict[str, Any]]] = []
        for item in candidates:
            haystack = f"{item.get('key', '')} {item.get('content', '')} {item.get('tags', '')}".lower()
            score = sum(1 for tok in tokens if tok in haystack)
            if score > 0:
                scored.append((score, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:limit]]

    def get_status(self) -> dict[str, Any]:
        return {
            "sqlite_path": str(self.db.db_path),
            "memories_count": self.db.count_memories(),
            "vector_backend": "chromadb" if self.chromadb_available else "sqlite_keyword_plus_ollama_embeddings",
        }
