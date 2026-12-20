"""Local Semantic Memory Engine for JARVIS using Ollama embeddings + SQLite.

Uses `nomic-embed-text` (or configured embedding model) to rank approved long-term
memories by semantic similarity, with automatic keyword fallback if Ollama is
offline or the embedding model is unavailable.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import datetime
import json
import math
import pathlib
import sqlite3
import typing
from typing import Any

import httpx

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
OLLAMA_EMBED_URL = "http://127.0.0.1:11434/api/embeddings"
DEFAULT_EMBED_MODEL = "nomic-embed-text"
PathLike = typing.Union[str, pathlib.Path]


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _resolve_db_path(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = pathlib.Path(db_path).expanduser() if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect(db_path: typing.Optional[PathLike] = None) -> sqlite3.Connection:
    path = _resolve_db_path(db_path)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_embeddings_table(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = _resolve_db_path(db_path)
    conn = _connect(path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS memory_embeddings (
                    memory_id TEXT PRIMARY KEY,
                    model TEXT NOT NULL,
                    text_hash TEXT NOT NULL,
                    vector_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
    finally:
        conn.close()
    return path


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_score(query: str, memory: dict[str, Any]) -> float:
    q_tokens = {tok for tok in query.lower().split() if len(tok) > 1}
    if not q_tokens:
        return 0.0
    hay = f"{memory.get('category', '')} {memory.get('key', '')} {memory.get('value', '')}".lower()
    hits = sum(1 for tok in q_tokens if tok in hay)
    return hits / len(q_tokens)


async def fetch_embedding(
    text: str,
    model: str = DEFAULT_EMBED_MODEL,
    timeout: float = 30.0,
) -> list[float] | None:
    clean = (text or "").strip()
    if not clean:
        return None
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                OLLAMA_EMBED_URL,
                json={"model": model, "prompt": clean[:2000]},
            )
            if resp.status_code != 200:
                return None
            vec = resp.json().get("embedding")
            if isinstance(vec, list) and vec:
                return [float(v) for v in vec]
    except Exception:
        return None
    return None


def _get_cached_vector(
    memory_id: str,
    model: str,
    text_value: str,
    db_path: typing.Optional[PathLike] = None,
) -> list[float] | None:
    init_embeddings_table(db_path)
    conn = _connect(db_path)
    try:
        row = conn.execute(
            "SELECT model, text_hash, vector_json FROM memory_embeddings WHERE memory_id = ?",
            (memory_id,),
        ).fetchone()
        if not row or row["model"] != model or row["text_hash"] != text_value[:200]:
            return None
        vec = json.loads(row["vector_json"])
        return [float(v) for v in vec] if isinstance(vec, list) else None
    except Exception:
        return None
    finally:
        conn.close()


def _save_cached_vector(
    memory_id: str,
    model: str,
    text_value: str,
    vector: list[float],
    db_path: typing.Optional[PathLike] = None,
) -> None:
    init_embeddings_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO memory_embeddings (memory_id, model, text_hash, vector_json, updated_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT (memory_id) DO UPDATE SET
                    model = excluded.model,
                    text_hash = excluded.text_hash,
                    vector_json = excluded.vector_json,
                    updated_at = excluded.updated_at
                """,
                (memory_id, model, text_value[:200], json.dumps(vector), _utc_now()),
            )
    finally:
        conn.close()


async def rank_memories_semantic(
    query: str,
    memories: list[dict[str, Any]],
    *,
    model: str = DEFAULT_EMBED_MODEL,
    top_k: int = 8,
    min_score: float = 0.25,
    db_path: typing.Optional[PathLike] = None,
) -> list[dict[str, Any]]:
    """Return top-k memories ranked by semantic cosine similarity (with keyword fallback)."""
    if not memories:
        return []
    query_vec = await fetch_embedding(query, model=model)
    if query_vec is None:
        scored = sorted(
            ((_keyword_score(query, m), m) for m in memories),
            key=lambda pair: pair[0],
            reverse=True,
        )
        matched = [m for sc, m in scored if sc > 0][:top_k]
        return matched or memories[:top_k]

    scored_sem: list[tuple[float, dict[str, Any]]] = []
    for m in memories:
        text_repr = f"[{m.get('category', '')}] {m.get('key', '')}: {m.get('value', '')}"
        mem_id = str(m.get("id") or "")
        vec = _get_cached_vector(mem_id, model, text_repr, db_path=db_path) if mem_id else None
        if vec is None:
            vec = await fetch_embedding(text_repr, model=model)
            if vec is not None and mem_id:
                _save_cached_vector(mem_id, model, text_repr, vec, db_path=db_path)
        if vec is not None:
            sim = cosine_similarity(query_vec, vec)
            scored_sem.append((sim, {**m, "similarity": round(sim, 3)}))
        else:
            scored_sem.append((_keyword_score(query, m), m))

    scored_sem.sort(key=lambda pair: pair[0], reverse=True)
    top = [m for sc, m in scored_sem if sc >= min_score][:top_k]
    return top or [m for _, m in scored_sem[: min(top_k, len(scored_sem))]]


if __name__ == "__main__":
    assert round(cosine_similarity([1.0, 0.0], [1.0, 0.0]), 4) == 1.0
    assert round(cosine_similarity([1.0, 0.0], [0.0, 1.0]), 4) == 0.0
    assert _keyword_score("favorite editor", {"category": "pref", "key": "editor", "value": "VS Code"}) > 0
    print("All semantic_memory self-tests passed.")
