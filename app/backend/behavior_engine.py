"""Lightweight Local Behavior & Habit Engine for JARVIS.

Tracks command intents and agent usage locally in SQLite so JARVIS can
surface your most-used workflows and adapt suggestions over time.
Strictly local — never leaves your Mac.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import datetime
import pathlib
import sqlite3
import typing

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
PathLike = typing.Union[str, pathlib.Path]


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _resolve_db_path(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = pathlib.Path(db_path).expanduser() if db_path is not None else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _connect(db_path: typing.Optional[PathLike] = None) -> sqlite3.Connection:
    conn = sqlite3.connect(str(_resolve_db_path(db_path)), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_habits_table(db_path: typing.Optional[PathLike] = None) -> None:
    conn = _connect(db_path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS command_habits (
                    intent_key TEXT PRIMARY KEY,
                    sample_command TEXT NOT NULL,
                    use_count INTEGER NOT NULL DEFAULT 1,
                    last_used_at TEXT NOT NULL
                );
                """
            )
    finally:
        conn.close()


def record_habit(
    intent_key: str,
    sample_command: str,
    db_path: typing.Optional[PathLike] = None,
) -> None:
    key = (intent_key or "").strip().lower()[:80]
    if not key:
        return
    init_habits_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO command_habits (intent_key, sample_command, use_count, last_used_at)
                VALUES (?, ?, 1, ?)
                ON CONFLICT (intent_key) DO UPDATE SET
                    sample_command = excluded.sample_command,
                    use_count = command_habits.use_count + 1,
                    last_used_at = excluded.last_used_at
                """,
                (key, (sample_command or "")[:160], _utc_now()),
            )
    finally:
        conn.close()


def get_top_habits(limit: int = 8, db_path: typing.Optional[PathLike] = None) -> list[dict[str, typing.Any]]:
    init_habits_table(db_path)
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            "SELECT intent_key, sample_command, use_count, last_used_at FROM command_habits "
            "ORDER BY use_count DESC, last_used_at DESC LIMIT ?",
            (max(1, min(limit, 30)),),
        ).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="jarvis_habit_test_") as tmp:
        db = pathlib.Path(tmp) / "h.db"
        record_habit("get_time", "what time is it?", db_path=db)
        record_habit("get_time", "time now", db_path=db)
        top = get_top_habits(5, db_path=db)
        assert len(top) == 1 and top[0]["use_count"] == 2
        print("All behavior_engine self-tests passed.")
