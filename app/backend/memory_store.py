"""Zero-dependency SQLite persistence layer for JARVIS Local Assistant (Python 3.9+)."""
from paths import WORKSPACE_DIR

import datetime
import json
import pathlib
import sqlite3
import typing
import uuid

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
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
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.execute("PRAGMA busy_timeout=5000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def init_db(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    """Create the database file, parent directory, and required tables if missing."""
    path = _resolve_db_path(db_path)
    conn = _connect(path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_conversations_session_time
                    ON conversations (session_id, created_at);

                CREATE TABLE IF NOT EXISTS memories (
                    id TEXT PRIMARY KEY,
                    category TEXT NOT NULL,
                    key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    approved INTEGER NOT NULL DEFAULT 1,
                    updated_at TEXT NOT NULL,
                    UNIQUE (category, key)
                );
                CREATE INDEX IF NOT EXISTS idx_memories_approved_category
                    ON memories (approved, category);

                CREATE TABLE IF NOT EXISTS task_logs (
                    id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    command TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    agents_used TEXT NOT NULL,
                    status TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    results_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_task_logs_session_time
                    ON task_logs (session_id, created_at);
                CREATE INDEX IF NOT EXISTS idx_task_logs_created_at
                    ON task_logs (created_at);
                """
            )
    finally:
        conn.close()
    return path


def add_message(
    session_id: str,
    role: str,
    content: str,
    db_path: typing.Optional[PathLike] = None,
) -> str:
    """Append a conversation message and return its generated ID."""
    msg_id = str(uuid.uuid4())
    created_at = _utc_now()
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO conversations (id, session_id, role, content, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (msg_id, session_id, role, content, created_at),
            )
    finally:
        conn.close()
    return msg_id


def get_recent_history(
    session_id: str,
    limit: int = 12,
    db_path: typing.Optional[PathLike] = None,
) -> typing.List[typing.Dict[str, str]]:
    """Return the most recent messages for a session in chronological order."""
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, session_id, role, content, created_at
            FROM conversations
            WHERE session_id = ?
            ORDER BY created_at DESC, rowid DESC
            LIMIT ?
            """,
            (session_id, max(0, int(limit))),
        ).fetchall()
    finally:
        conn.close()
    rows.reverse()
    return [dict(row) for row in rows]


def search_history(
    query: str,
    limit: int = 20,
    session_id: typing.Optional[str] = None,
    db_path: typing.Optional[PathLike] = None,
) -> typing.List[typing.Dict[str, str]]:
    """Case-insensitive substring search across stored conversation messages."""
    pattern = f"%{_escape_like(query.strip())}%"
    conn = _connect(db_path)
    try:
        if session_id is not None:
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, created_at
                FROM conversations
                WHERE session_id = ? AND content LIKE ? ESCAPE '\\' COLLATE NOCASE
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (session_id, pattern, max(0, int(limit))),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, session_id, role, content, created_at
                FROM conversations
                WHERE content LIKE ? ESCAPE '\\' COLLATE NOCASE
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (pattern, max(0, int(limit))),
            ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def list_sessions(
    limit: int = 30,
    db_path: typing.Optional[PathLike] = None,
) -> typing.List[typing.Dict[str, typing.Any]]:
    """List conversation sessions ordered by most recent activity."""
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT
                c.session_id,
                COUNT(*) AS message_count,
                MAX(c.created_at) AS last_message_at,
                COALESCE(
                    (
                        SELECT content FROM conversations u
                        WHERE u.session_id = c.session_id AND u.role = 'user'
                        ORDER BY u.created_at ASC, u.rowid ASC
                        LIMIT 1
                    ),
                    (
                        SELECT content FROM conversations a
                        WHERE a.session_id = c.session_id
                        ORDER BY a.created_at ASC, a.rowid ASC
                        LIMIT 1
                    ),
                    c.session_id
                ) AS first_message
            FROM conversations c
            GROUP BY c.session_id
            ORDER BY last_message_at DESC
            LIMIT ?
            """,
            (max(1, int(limit)),),
        ).fetchall()
    finally:
        conn.close()

    sessions: typing.List[typing.Dict[str, typing.Any]] = []
    for row in rows:
        item = dict(row)
        raw_title = " ".join(str(item.pop("first_message", "") or "").split())
        if len(raw_title) > 48:
            raw_title = raw_title[:45].rstrip() + "..."
        item["title"] = raw_title or item["session_id"]
        sessions.append(item)
    return sessions


def upsert_memory(
    category: str,
    key: str,
    value: str,
    approved: bool = True,
    db_path: typing.Optional[PathLike] = None,
) -> str:
    """Insert or update a memory by (category, key) and return its ID."""
    candidate_id = str(uuid.uuid4())
    updated_at = _utc_now()
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO memories (id, category, key, value, approved, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT (category, key) DO UPDATE SET
                    value = excluded.value,
                    approved = excluded.approved,
                    updated_at = excluded.updated_at
                """,
                (candidate_id, category, key, value, 1 if approved else 0, updated_at),
            )
            row = conn.execute(
                "SELECT id FROM memories WHERE category = ? AND key = ?",
                (category, key),
            ).fetchone()
            return str(row["id"])
    finally:
        conn.close()


def list_memories(
    approved_only: bool = True,
    category: typing.Optional[str] = None,
    db_path: typing.Optional[PathLike] = None,
) -> typing.List[typing.Dict[str, typing.Any]]:
    """List long-term memories, optionally filtered by approval status and category."""
    clauses: typing.List[str] = []
    params: typing.List[typing.Any] = []
    if approved_only:
        clauses.append("approved = 1")
    if category is not None:
        clauses.append("category = ?")
        params.append(category)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            f"""
            SELECT id, category, key, value, approved, updated_at
            FROM memories
            {where_sql}
            ORDER BY category ASC, key ASC
            """,
            params,
        ).fetchall()
    finally:
        conn.close()

    results: typing.List[typing.Dict[str, typing.Any]] = []
    for row in rows:
        item = dict(row)
        item["approved"] = bool(item["approved"])
        results.append(item)
    return results


def delete_memory(
    memory_id: str,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    """Delete a memory by ID. Returns True if a row was removed."""
    conn = _connect(db_path)
    try:
        with conn:
            cursor = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            return cursor.rowcount > 0
    finally:
        conn.close()


def log_task(
    session_id: str,
    command: str,
    mode: str,
    summary: str,
    agents_used: typing.Optional[typing.Union[typing.List[str], str]] = None,
    status: str = "ok",
    duration_ms: int = 0,
    results: typing.Any = None,
    db_path: typing.Optional[PathLike] = None,
) -> str:
    """Record a structured audit entry for a /api/command execution."""
    log_id = str(uuid.uuid4())
    created_at = _utc_now()

    if agents_used is None:
        agents_serialized = json.dumps([])
    elif isinstance(agents_used, str):
        agents_serialized = json.dumps([agents_used] if agents_used else [])
    else:
        agents_serialized = json.dumps(list(agents_used), ensure_ascii=False)

    if isinstance(results, str):
        results_serialized = results
    else:
        results_serialized = json.dumps({} if results is None else results, ensure_ascii=False)

    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO task_logs (
                    id, session_id, command, mode, summary,
                    agents_used, status, duration_ms, results_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    log_id,
                    session_id,
                    command,
                    mode,
                    summary,
                    agents_serialized,
                    status,
                    int(duration_ms),
                    results_serialized,
                    created_at,
                ),
            )
    finally:
        conn.close()
    return log_id


def _safe_json_loads(raw: str, fallback: typing.Any) -> typing.Any:
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return fallback


def get_recent_logs(
    limit: int = 25,
    session_id: typing.Optional[str] = None,
    db_path: typing.Optional[PathLike] = None,
) -> typing.List[typing.Dict[str, typing.Any]]:
    """Return recent task audit logs (newest first) with decoded JSON fields."""
    conn = _connect(db_path)
    try:
        if session_id is not None:
            rows = conn.execute(
                """
                SELECT id, session_id, command, mode, summary,
                       agents_used, status, duration_ms, results_json, created_at
                FROM task_logs
                WHERE session_id = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (session_id, max(0, int(limit))),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, session_id, command, mode, summary,
                       agents_used, status, duration_ms, results_json, created_at
                FROM task_logs
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (max(0, int(limit)),),
            ).fetchall()
    finally:
        conn.close()

    logs: typing.List[typing.Dict[str, typing.Any]] = []
    for row in rows:
        item = dict(row)
        item["agents_used"] = _safe_json_loads(item["agents_used"], [])
        item["results"] = _safe_json_loads(item["results_json"], item["results_json"])
        logs.append(item)
    return logs


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="jarvis_mem_test_") as tmp_dir:
        test_db = pathlib.Path(tmp_dir) / "test_jarvis_memory.db"
        init_db(db_path=test_db)

        add_message("sess-1", "user", "Summarize today's notes", db_path=test_db)
        add_message("sess-1", "assistant", "You have 3 action items.", db_path=test_db)
        history = get_recent_history("sess-1", limit=12, db_path=test_db)
        assert len(history) == 2 and history[0]["role"] == "user"
        hits = search_history("action items", db_path=test_db)
        assert len(hits) == 1 and hits[0]["session_id"] == "sess-1"

        mem_id = upsert_memory("preferences", "tone", "concise", approved=True, db_path=test_db)
        same_id = upsert_memory("preferences", "tone", "direct", approved=True, db_path=test_db)
        draft_id = upsert_memory("profile", "city", "Kanpur", approved=False, db_path=test_db)
        assert mem_id == same_id
        assert len(list_memories(approved_only=True, db_path=test_db)) == 1
        assert list_memories(approved_only=True, db_path=test_db)[0]["value"] == "direct"
        assert len(list_memories(approved_only=False, db_path=test_db)) == 2
        assert delete_memory(draft_id, db_path=test_db) is True
        assert delete_memory(draft_id, db_path=test_db) is False

        log_task(
            session_id="sess-1",
            command="Summarize today's notes",
            mode="local",
            summary="Summarized 3 action items",
            agents_used=["notes_agent"],
            status="ok",
            duration_ms=142,
            results={"count": 3},
            db_path=test_db,
        )
        recent_logs = get_recent_logs(limit=5, db_path=test_db)
        assert len(recent_logs) == 1
        assert recent_logs[0]["agents_used"] == ["notes_agent"]
        assert recent_logs[0]["results"] == {"count": 3}

        print("All memory_store self-tests passed.")
