"""SQLite-backed approval queue for sensitive JARVIS operations (Python 3.9+)."""

from __future__ import annotations
from paths import WORKSPACE_DIR

import datetime
import json
import pathlib
import sqlite3
import typing
import uuid

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
PathLike = typing.Union[str, pathlib.Path]
VALID_STATUSES = {"pending", "approved", "rejected", "executed"}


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


def init_approvals_table(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = _resolve_db_path(db_path)
    conn = _connect(path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS approvals (
                    id TEXT PRIMARY KEY,
                    agent TEXT NOT NULL,
                    action TEXT NOT NULL,
                    description TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    resolution_note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    resolved_at TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_approvals_status
                    ON approvals (status, created_at);
                """
            )
    finally:
        conn.close()
    return path


def create_approval(
    agent: str,
    action: str,
    description: str,
    payload: dict[str, typing.Any],
    db_path: typing.Optional[PathLike] = None,
) -> dict[str, typing.Any]:
    init_approvals_table(db_path)
    approval_id = str(uuid.uuid4())
    now = _utc_now()
    serialized = json.dumps(payload, ensure_ascii=False)
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO approvals (id, agent, action, description, payload_json, status, resolution_note, created_at, resolved_at)
                VALUES (?, ?, ?, ?, ?, 'pending', '', ?, NULL)
                """,
                (approval_id, agent, action, description[:500], serialized, now),
            )
    finally:
        conn.close()
    return {
        "id": approval_id,
        "agent": agent,
        "action": action,
        "description": description[:500],
        "payload": payload,
        "status": "pending",
        "resolution_note": "",
        "created_at": now,
        "resolved_at": None,
    }


def list_approvals(
    status: typing.Optional[str] = "pending",
    db_path: typing.Optional[PathLike] = None,
) -> list[dict[str, typing.Any]]:
    init_approvals_table(db_path)
    conn = _connect(db_path)
    try:
        if status and status.lower() in VALID_STATUSES:
            rows = conn.execute(
                "SELECT * FROM approvals WHERE status = ? ORDER BY created_at DESC",
                (status.lower(),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM approvals ORDER BY created_at DESC LIMIT 100").fetchall()
    finally:
        conn.close()
    items: list[dict[str, typing.Any]] = []
    for row in rows:
        item = dict(row)
        try:
            item["payload"] = json.loads(item.pop("payload_json", "{}"))
        except (TypeError, ValueError):
            item["payload"] = {}
        items.append(item)
    return items


def get_approval(
    approval_id: str,
    db_path: typing.Optional[PathLike] = None,
) -> typing.Optional[dict[str, typing.Any]]:
    init_approvals_table(db_path)
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    item = dict(row)
    try:
        item["payload"] = json.loads(item.pop("payload_json", "{}"))
    except (TypeError, ValueError):
        item["payload"] = {}
    return item


def update_approval_status(
    approval_id: str,
    status: str,
    resolution_note: str = "",
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    clean = (status or "").strip().lower()
    if clean not in VALID_STATUSES:
        raise ValueError(f"Invalid approval status: {status}")
    init_approvals_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            cur = conn.execute(
                "UPDATE approvals SET status = ?, resolution_note = ?, resolved_at = ? WHERE id = ?",
                (clean, (resolution_note or "")[:1000], _utc_now(), approval_id),
            )
            return cur.rowcount > 0
    finally:
        conn.close()
