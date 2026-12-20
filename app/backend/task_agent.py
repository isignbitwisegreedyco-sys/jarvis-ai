"""Zero-dependency SQLite Task Manager Agent for JARVIS Local Assistant (Python 3.9+)."""

from __future__ import annotations
from paths import WORKSPACE_DIR

import datetime
import pathlib
import sqlite3
import typing
import uuid

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
PathLike = typing.Union[str, pathlib.Path]
VALID_PRIORITIES = {"low", "medium", "high"}
VALID_STATUSES = {"pending", "in_progress", "done"}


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


def init_tasks_table(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = _resolve_db_path(db_path)
    conn = _connect(path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    priority TEXT NOT NULL DEFAULT 'medium',
                    due_date TEXT,
                    status TEXT NOT NULL DEFAULT 'pending',
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_tasks_status_priority
                    ON tasks (status, priority);
                """
            )
    finally:
        conn.close()
    return path


def create_task(
    title: str,
    priority: str = "medium",
    due_date: typing.Optional[str] = None,
    notes: str = "",
    db_path: typing.Optional[PathLike] = None,
) -> dict[str, typing.Any]:
    clean_title = (title or "").strip()
    if not clean_title:
        raise ValueError("Task title cannot be empty.")
    prio = (priority or "medium").strip().lower()
    if prio not in VALID_PRIORITIES:
        prio = "medium"

    task_id = str(uuid.uuid4())
    now = _utc_now()
    init_tasks_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO tasks (id, title, priority, due_date, status, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)
                """,
                (task_id, clean_title[:250], prio, (due_date or "").strip() or None, (notes or "")[:2000], now, now),
            )
    finally:
        conn.close()
    return {
        "id": task_id,
        "title": clean_title[:250],
        "priority": prio,
        "due_date": (due_date or "").strip() or None,
        "status": "pending",
        "notes": (notes or "")[:2000],
        "created_at": now,
        "updated_at": now,
    }


def list_tasks(
    status: typing.Optional[str] = None,
    db_path: typing.Optional[PathLike] = None,
) -> list[dict[str, typing.Any]]:
    init_tasks_table(db_path)
    conn = _connect(db_path)
    try:
        if status and status.lower() in VALID_STATUSES:
            rows = conn.execute(
                """
                SELECT id, title, priority, due_date, status, notes, created_at, updated_at
                FROM tasks
                WHERE status = ?
                ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END, created_at DESC
                """,
                (status.lower(),),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT id, title, priority, due_date, status, notes, created_at, updated_at
                FROM tasks
                ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'in_progress' THEN 1 ELSE 2 END,
                         CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END,
                         created_at DESC
                """
            ).fetchall()
    finally:
        conn.close()
    return [dict(row) for row in rows]


def update_task_status(
    task_id: str,
    status: str,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    clean_status = (status or "").strip().lower()
    if clean_status not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {status}. Use one of {sorted(VALID_STATUSES)}.")
    init_tasks_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
                (clean_status, _utc_now(), task_id),
            )
            return cursor.rowcount > 0
    finally:
        conn.close()


def delete_task(
    task_id: str,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    init_tasks_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
            return cursor.rowcount > 0
    finally:
        conn.close()


async def run_task_agent(task: dict[str, typing.Any]) -> dict[str, typing.Any]:
    action = str(task.get("action") or "list").strip().lower()
    try:
        if action in {"create", "add", "create_task"}:
            item = create_task(
                title=str(task.get("title") or task.get("task") or ""),
                priority=str(task.get("priority") or "medium"),
                due_date=task.get("due_date"),
                notes=str(task.get("notes") or ""),
            )
            return {"agent": "Task Manager Agent", "status": "completed", "result": item}

        if action in {"list", "list_tasks", "get"}:
            items = list_tasks(status=task.get("status"))
            return {
                "agent": "Task Manager Agent",
                "status": "completed",
                "result": {"count": len(items), "tasks": items},
            }

        if action in {"complete", "done", "update_status"}:
            task_id = str(task.get("id") or task.get("task_id") or "").strip()
            new_status = "done" if action in {"complete", "done"} else str(task.get("status") or "done")
            if not task_id:
                return {"agent": "Task Manager Agent", "status": "rejected", "result": "task_id is required."}
            ok = update_task_status(task_id, new_status)
            if not ok:
                return {"agent": "Task Manager Agent", "status": "failed", "result": f"Task not found: {task_id}"}
            return {"agent": "Task Manager Agent", "status": "completed", "result": {"id": task_id, "status": new_status}}

        if action in {"delete", "remove"}:
            task_id = str(task.get("id") or task.get("task_id") or "").strip()
            if not task_id:
                return {"agent": "Task Manager Agent", "status": "rejected", "result": "task_id is required."}
            ok = delete_task(task_id)
            if not ok:
                return {"agent": "Task Manager Agent", "status": "failed", "result": f"Task not found: {task_id}"}
            return {"agent": "Task Manager Agent", "status": "completed", "result": {"deleted": task_id}}

        return {"agent": "Task Manager Agent", "status": "rejected", "result": f"Unsupported task action: {action}"}
    except ValueError as exc:
        return {"agent": "Task Manager Agent", "status": "rejected", "result": str(exc)}
    except Exception as exc:
        return {"agent": "Task Manager Agent", "status": "failed", "result": str(exc)[:300]}


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="jarvis_task_test_") as tmp_dir:
        test_db = pathlib.Path(tmp_dir) / "tasks.db"
        t1 = create_task("Finish React 19 report", priority="high", due_date="2026-12-20", db_path=test_db)
        t2 = create_task("Clean backup files", priority="low", db_path=test_db)
        assert len(list_tasks(db_path=test_db)) == 2
        assert list_tasks(db_path=test_db)[0]["id"] == t1["id"]
        assert update_task_status(t1["id"], "done", db_path=test_db) is True
        assert len(list_tasks(status="done", db_path=test_db)) == 1
        assert delete_task(t2["id"], db_path=test_db) is True
        assert len(list_tasks(db_path=test_db)) == 1
        print("All task_agent self-tests passed.")
