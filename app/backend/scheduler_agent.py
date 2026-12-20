"""Zero-dependency SQLite Automation Scheduler for JARVIS Local Assistant (Python 3.9+)."""

from __future__ import annotations
from paths import WORKSPACE_DIR

import datetime
import pathlib
import sqlite3
import typing
import uuid

DEFAULT_DB_PATH = WORKSPACE_DIR / "jarvis_memory.db"
PathLike = typing.Union[str, pathlib.Path]
VALID_CADENCES = {"once", "hourly", "daily", "weekly"}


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


def init_automations_table(db_path: typing.Optional[PathLike] = None) -> pathlib.Path:
    path = _resolve_db_path(db_path)
    conn = _connect(path)
    try:
        with conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS automations (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    command TEXT NOT NULL,
                    cadence TEXT NOT NULL DEFAULT 'daily',
                    run_at TEXT,
                    enabled INTEGER NOT NULL DEFAULT 1,
                    last_run_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_automations_enabled
                    ON automations (enabled, cadence);
                """
            )
            # Safe schema migration for execution tracking columns.
            existing_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(automations)").fetchall()
            }
            if "last_status" not in existing_cols:
                conn.execute("ALTER TABLE automations ADD COLUMN last_status TEXT")
            if "last_result" not in existing_cols:
                conn.execute("ALTER TABLE automations ADD COLUMN last_result TEXT")
            if "run_count" not in existing_cols:
                conn.execute("ALTER TABLE automations ADD COLUMN run_count INTEGER NOT NULL DEFAULT 0")
    finally:
        conn.close()
    return path


def create_automation(
    name: str,
    command: str,
    cadence: str = "daily",
    run_at: typing.Optional[str] = None,
    enabled: bool = True,
    db_path: typing.Optional[PathLike] = None,
) -> dict[str, typing.Any]:
    clean_name = (name or "").strip()
    clean_cmd = (command or "").strip()
    if not clean_name or not clean_cmd:
        raise ValueError("Automation name and command are required.")
    clean_cadence = (cadence or "daily").strip().lower()
    if clean_cadence not in VALID_CADENCES:
        raise ValueError(f"Invalid cadence: {cadence}. Use one of {sorted(VALID_CADENCES)}.")

    auto_id = str(uuid.uuid4())
    now = _utc_now()
    init_automations_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO automations (id, name, command, cadence, run_at, enabled, last_run_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?)
                """,
                (auto_id, clean_name[:120], clean_cmd[:2000], clean_cadence, (run_at or "").strip() or None, 1 if enabled else 0, now, now),
            )
    finally:
        conn.close()
    return {
        "id": auto_id,
        "name": clean_name[:120],
        "command": clean_cmd[:2000],
        "cadence": clean_cadence,
        "run_at": (run_at or "").strip() or None,
        "enabled": bool(enabled),
        "last_run_at": None,
        "created_at": now,
        "updated_at": now,
    }


def list_automations(
    enabled_only: bool = False,
    db_path: typing.Optional[PathLike] = None,
) -> list[dict[str, typing.Any]]:
    init_automations_table(db_path)
    conn = _connect(db_path)
    try:
        if enabled_only:
            rows = conn.execute(
                "SELECT * FROM automations WHERE enabled = 1 ORDER BY created_at DESC"
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM automations ORDER BY created_at DESC").fetchall()
    finally:
        conn.close()
    items = []
    for row in rows:
        item = dict(row)
        item["enabled"] = bool(item["enabled"])
        items.append(item)
    return items


def set_automation_enabled(
    automation_id: str,
    enabled: bool,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    init_automations_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            cur = conn.execute(
                "UPDATE automations SET enabled = ?, updated_at = ? WHERE id = ?",
                (1 if enabled else 0, _utc_now(), automation_id),
            )
            return cur.rowcount > 0
    finally:
        conn.close()


def delete_automation(
    automation_id: str,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    init_automations_table(db_path)
    conn = _connect(db_path)
    try:
        with conn:
            cur = conn.execute("DELETE FROM automations WHERE id = ?", (automation_id,))
            return cur.rowcount > 0
    finally:
        conn.close()


def get_automation(
    automation_id: str,
    db_path: typing.Optional[PathLike] = None,
) -> typing.Optional[dict[str, typing.Any]]:
    init_automations_table(db_path)
    conn = _connect(db_path)
    try:
        row = conn.execute("SELECT * FROM automations WHERE id = ?", (automation_id,)).fetchone()
    finally:
        conn.close()
    if not row:
        return None
    item = dict(row)
    item["enabled"] = bool(item["enabled"])
    return item


def record_automation_run(
    automation_id: str,
    status: str,
    result_summary: str,
    disable_after: bool = False,
    db_path: typing.Optional[PathLike] = None,
) -> bool:
    init_automations_table(db_path)
    now = _utc_now()
    conn = _connect(db_path)
    try:
        with conn:
            if disable_after:
                cur = conn.execute(
                    """
                    UPDATE automations
                    SET last_run_at = ?, last_status = ?, last_result = ?,
                        run_count = COALESCE(run_count, 0) + 1,
                        enabled = 0, updated_at = ?
                    WHERE id = ?
                    """,
                    (now, status[:40], (result_summary or "")[:1000], now, automation_id),
                )
            else:
                cur = conn.execute(
                    """
                    UPDATE automations
                    SET last_run_at = ?, last_status = ?, last_result = ?,
                        run_count = COALESCE(run_count, 0) + 1,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (now, status[:40], (result_summary or "")[:1000], now, automation_id),
                )
            return cur.rowcount > 0
    finally:
        conn.close()


def _parse_hhmm(run_at: typing.Optional[str]) -> typing.Optional[tuple[int, int]]:
    if not run_at:
        return None
    parts = run_at.strip().split(":")
    if len(parts) != 2:
        return None
    try:
        h, m = int(parts[0]), int(parts[1])
        if 0 <= h <= 23 and 0 <= m <= 59:
            return h, m
    except ValueError:
        return None
    return None


def is_automation_due(
    item: dict[str, typing.Any],
    now: typing.Optional[datetime.datetime] = None,
) -> bool:
    if not item.get("enabled"):
        return False
    current = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone()
    cadence = str(item.get("cadence") or "daily").lower()
    last_raw = item.get("last_run_at")
    last_dt: typing.Optional[datetime.datetime] = None
    if last_raw:
        try:
            last_dt = datetime.datetime.fromisoformat(str(last_raw).replace("Z", "+00:00")).astimezone()
        except ValueError:
            last_dt = None

    hhmm = _parse_hhmm(item.get("run_at"))
    if hhmm is not None:
        target_h, target_m = hhmm
        if (current.hour, current.minute) < (target_h, target_m):
            return False

    if cadence == "once":
        return last_dt is None
    if cadence == "hourly":
        if last_dt is None:
            return True
        return (current - last_dt).total_seconds() >= 3600
    if cadence == "daily":
        if last_dt is None:
            return True
        return last_dt.date() < current.date()
    if cadence == "weekly":
        if last_dt is None:
            return True
        return (current - last_dt).total_seconds() >= 7 * 86400
    return False


async def run_automation_agent(task: dict[str, typing.Any]) -> dict[str, typing.Any]:
    action = str(task.get("action") or "list").strip().lower()
    try:
        if action in {"create", "schedule", "add"}:
            item = create_automation(
                name=str(task.get("name") or task.get("title") or "Scheduled workflow"),
                command=str(task.get("command") or task.get("prompt") or ""),
                cadence=str(task.get("cadence") or "daily"),
                run_at=task.get("run_at"),
            )
            return {"agent": "Automation Agent", "status": "completed", "result": item}
        if action in {"list", "get"}:
            items = list_automations()
            return {"agent": "Automation Agent", "status": "completed", "result": {"count": len(items), "automations": items}}
        if action in {"pause", "disable", "resume", "enable"}:
            auto_id = str(task.get("id") or task.get("automation_id") or "").strip()
            enabled = action in {"resume", "enable"}
            if not auto_id or not set_automation_enabled(auto_id, enabled):
                return {"agent": "Automation Agent", "status": "failed", "result": f"Automation not found: {auto_id}"}
            return {"agent": "Automation Agent", "status": "completed", "result": {"id": auto_id, "enabled": enabled}}
        if action in {"delete", "remove"}:
            auto_id = str(task.get("id") or task.get("automation_id") or "").strip()
            if not auto_id or not delete_automation(auto_id):
                return {"agent": "Automation Agent", "status": "failed", "result": f"Automation not found: {auto_id}"}
            return {"agent": "Automation Agent", "status": "completed", "result": {"deleted": auto_id}}
        return {"agent": "Automation Agent", "status": "rejected", "result": f"Unsupported automation action: {action}"}
    except ValueError as exc:
        return {"agent": "Automation Agent", "status": "rejected", "result": str(exc)}


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="jarvis_auto_test_") as tmp_dir:
        test_db = pathlib.Path(tmp_dir) / "auto.db"
        a1 = create_automation("Morning Research", "Research AI news", cadence="daily", run_at="09:00", db_path=test_db)
        assert len(list_automations(db_path=test_db)) == 1
        assert set_automation_enabled(a1["id"], False, db_path=test_db) is True
        assert len(list_automations(enabled_only=True, db_path=test_db)) == 0
        assert delete_automation(a1["id"], db_path=test_db) is True
        assert len(list_automations(db_path=test_db)) == 0
        print("All scheduler_agent self-tests passed.")
