"""SQLite structured memory store covering short-term, long-term, episodic, semantic, project, and procedural memory."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.core.config import settings

MEMORY_TYPES = ("short_term", "long_term", "episodic", "semantic", "project", "procedural")


class MemoryDatabase:
    """Manages persistent structured memory in SQLite."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path or settings.sqlite_db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    memory_type TEXT NOT NULL,
                    key TEXT NOT NULL,
                    content TEXT NOT NULL,
                    tags TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    intent TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def save_memory(self, memory_type: str, key: str, content: str, tags: str = "") -> dict[str, Any]:
        mtype = memory_type if memory_type in MEMORY_TYPES else "long_term"
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO memories (memory_type, key, content, tags, created_at) VALUES (?, ?, ?, ?, ?)",
                (mtype, key.strip(), content.strip(), tags.strip(), now),
            )
            conn.commit()
            return {"id": cur.lastrowid, "memory_type": mtype, "key": key, "content": content, "created_at": now}

    @staticmethod
    def should_remember(content: str) -> bool:
        """Selective memory policy: skip trivial greetings/noise and store meaningful facts/preferences."""
        cleaned = (content or "").strip().lower()
        if len(cleaned) < 8:
            return False
        noise = {"hi", "hello", "hey", "ok", "okay", "thanks", "thank you", "yes", "no", "stop", "wait"}
        return cleaned not in noise

    def remember_with_policy(self, memory_type: str, key: str, content: str, tags: str = "") -> dict[str, Any] | None:
        if not self.should_remember(content):
            return None
        return self.save_memory(memory_type, key, content, tags)

    def delete_memory(self, memory_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            conn.commit()
            return cur.rowcount > 0

    def list_memories(self, memory_type: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            if memory_type:
                rows = conn.execute(
                    "SELECT * FROM memories WHERE memory_type = ? ORDER BY id DESC LIMIT ?",
                    (memory_type, limit),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM memories ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def log_turn(self, role: str, content: str, intent: str = "") -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations (role, content, intent, created_at) VALUES (?, ?, ?, ?)",
                (role, content, intent, now),
            )
            conn.commit()

    def count_memories(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM memories").fetchone()
            return int(row["cnt"]) if row else 0
