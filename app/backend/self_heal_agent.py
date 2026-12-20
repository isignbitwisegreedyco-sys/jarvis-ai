"""Safe, approval-gated Self-Diagnostic Agent for JARVIS Local Assistant.

Inspects JARVIS's own modules, configuration, voice engine, SQLite stores, and
local Ollama reachability to detect glitches and propose actionable fixes.

Safety guarantee: this module is strictly read-only. It NEVER silently edits,
overwrites, or executes newly generated code without explicit user review.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import datetime
import http.client
import json
import py_compile
import sqlite3
from pathlib import Path
from typing import Any

import jarvis_guard
import voice_agent

BACKEND_DIR = Path(__file__).parent
OLLAMA_HOST = "127.0.0.1"
OLLAMA_PORT = 11434


def _check_python_syntax() -> dict[str, Any]:
    errors: list[str] = []
    checked = 0
    for py_file in sorted(BACKEND_DIR.glob("*.py")):
        checked += 1
        try:
            py_compile.compile(str(py_file), doraise=True)
        except Exception as exc:
            errors.append(f"{py_file.name}: {exc}")
    return {
        "name": "python_syntax",
        "ok": len(errors) == 0,
        "checked_files": checked,
        "errors": errors,
    }


def _check_config() -> dict[str, Any]:
    cfg_path = BACKEND_DIR / "jarvis_config.json"
    if not cfg_path.exists():
        return {
            "name": "config",
            "ok": False,
            "error": "jarvis_config.json is missing; using defaults.",
        }
    try:
        data = json.loads(cfg_path.read_text(encoding="utf-8"))
        return {
            "name": "config",
            "ok": isinstance(data, dict),
            "browser": data.get("browser"),
            "stt_language": data.get("stt_language"),
            "wake_word": data.get("wake_word"),
        }
    except Exception as exc:
        return {"name": "config", "ok": False, "error": f"Invalid JSON: {exc}"}


def _check_sqlite_dbs() -> dict[str, Any]:
    results: dict[str, Any] = {}
    ok = True
    try:
        import memory_store
        mem_db = Path(memory_store.DEFAULT_DB_PATH)
    except Exception:
        mem_db = WORKSPACE_DIR / "jarvis_memory.db"
    try:
        import tracker
        tracker_db = Path(tracker.DB_PATH)
    except Exception:
        tracker_db = BACKEND_DIR / "jarvis_tracker.db"

    for db_name, db_path in (("jarvis_memory.db", mem_db), ("jarvis_tracker.db", tracker_db)):
        if not db_path.exists():
            results[db_name] = f"missing at {db_path} (will be created on demand)"
            continue
        try:
            conn = sqlite3.connect(str(db_path))
            row = conn.execute("PRAGMA quick_check;").fetchone()
            conn.close()
            status = row[0] if row else "unknown"
            results[db_name] = f"{status} ({db_path})"
            if status != "ok":
                ok = False
        except Exception as exc:
            results[db_name] = f"error: {exc}"
            ok = False
    return {"name": "sqlite_integrity", "ok": ok, "databases": results}


def _check_ollama() -> dict[str, Any]:
    conn = None
    try:
        conn = http.client.HTTPConnection(OLLAMA_HOST, OLLAMA_PORT, timeout=3.0)
        conn.request("GET", "/api/tags")
        resp = conn.getresponse()
        body = resp.read().decode("utf-8", errors="replace")
        if resp.status != 200:
            return {"name": "ollama", "ok": False, "error": f"HTTP {resp.status}"}
        payload = json.loads(body)
        models = [m.get("name") for m in payload.get("models", []) if isinstance(m, dict)]
        return {"name": "ollama", "ok": True, "models": models}
    except Exception as exc:
        return {"name": "ollama", "ok": False, "error": str(exc)[:200]}
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _check_voice() -> dict[str, Any]:
    st = voice_agent.get_voice_status()
    return {
        "name": "voice_engine",
        "ok": bool(st.get("tts_available")) and bool(st.get("offline_stt_available")),
        "status": st,
    }


def _build_recommendations(checks: list[dict[str, Any]]) -> list[str]:
    recs: list[str] = []
    by_name = {c["name"]: c for c in checks}
    if not by_name.get("python_syntax", {}).get("ok", True):
        recs.append("Fix the reported Python syntax errors before restarting the backend.")
    if not by_name.get("ollama", {}).get("ok", True):
        recs.append("Start Ollama locally (`ollama serve`) so LLM planning works.")
    voice_st = by_name.get("voice_engine", {}).get("status", {})
    if not voice_st.get("offline_stt_available"):
        recs.append("Install faster-whisper in backend/.venv311 for offline Hindi + English speech recognition.")
    if voice_st.get("active_tts_provider") == "say":
        recs.append("For natural online Hindi/English voices, install `edge-tts` or set `OPENAI_API_KEY` in the backend environment.")
    if str(by_name.get("config", {}).get("stt_language", "")).lower().startswith("en"):
        recs.append("Set `stt_language` to `auto` in jarvis_config.json so Hindi transcripts are not filtered out.")
    if not recs:
        recs.append("All core JARVIS checks passed. No glitches detected.")
    return recs


def run_self_diagnostic() -> dict[str, Any]:
    """Run all read-only JARVIS health and configuration checks."""
    now = datetime.datetime.now().astimezone()
    checks = [
        _check_python_syntax(),
        _check_config(),
        _check_sqlite_dbs(),
        _check_ollama(),
        _check_voice(),
    ]
    overall_ok = all(c.get("ok", False) for c in checks)
    return {
        "timestamp": now.isoformat(),
        "local_time": now.strftime("%A, %d %B %Y %I:%M:%S %p %Z"),
        "overall_status": "healthy" if overall_ok else "issues_found",
        "checks": checks,
        "recommendations": _build_recommendations(checks),
        "guard_config_browser": jarvis_guard.get_preferred_browser(),
        "note": "Read-only diagnostic. Review any proposed changes before applying.",
    }


if __name__ == "__main__":
    report = run_self_diagnostic()
    print(json.dumps(report, indent=2))
