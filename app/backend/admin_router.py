"""Pre-LLM Admin Master Router & Self-Learning Safe Shortcut Cache for JARVIS.

- Instantly splits compound commands ("open VS Code, check status, and research React 19").
- Routes safe, direct actions straight to skilled agents in < 5 ms (zero LLM wait).
- Learns repeated non-destructive command -> (agent, skill, action) mappings in SQLite.
- Strictly blocks auto-execution of destructive/external actions without approval.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from paths import WORKSPACE_DIR as WORKSPACE

SHORTCUT_DB_PATH = WORKSPACE / "jarvis_shortcuts.db"

_DESTRUCTIVE_RE = re.compile(
    r"\b(?:delete|remove|rm|erase|wipe|format|uninstall|sudo|kill\s+-9|overwrite|drop\s+table|"
    r"send\s+email|mail\s+to|submit|purchase|buy|transfer|password|secret|token|"
    r"hatao|mita|delete\s+karo|bhejo)\b|हटाओ|मिटाओ|डिलीट",
    re.IGNORECASE,
)

_COMPOUND_SPLIT_RE = re.compile(
    r"(?:\s*,\s*(?:and|then|also|aur|phir)?\s*|\s+(?:and|then|also|aur|phir)\s+|;\s*)",
    re.IGNORECASE,
)

# Direct pre-LLM safe action rules mapped to real skills_registry.py IDs.
_DIRECT_RULES: list[tuple[re.Pattern[str], str, str, str, dict[str, Any]]] = [
    (
        re.compile(r"^(?:please\s+)?(?:open|launch|start|kholo)\s+(?:the\s+)?(?:app\s+)?([a-zA-Z0-9 .+\-]{2,40})$", re.IGNORECASE),
        "mac",
        "mac_control",
        "open_app",
        {},
    ),
    (
        re.compile(r"\b(?:research|deep\s+search|look\s+up|search\s+(?:the\s+)?web\s+for)\s+(.{2,140})$", re.IGNORECASE),
        "research",
        "web_research",
        "research",
        {},
    ),
    (
        re.compile(r"\b(?:list|show)\s+(?:my\s+)?(?:workspace\s+)?files\b|\bfiles\s+dikhao\b", re.IGNORECASE),
        "file",
        "workspace_files",
        "list_files",
        {},
    ),
    (
        re.compile(r"\b(?:system\s+status|cpu\s+(?:and\s+)?(?:ram|memory)|memory\s+usage|check\s+(?:cpu|ram|battery|system))\b", re.IGNORECASE),
        "mac",
        "mac_control",
        "system_status",
        {},
    ),
    (
        re.compile(r"\b(?:list|show|check)\s+(?:my\s+)?(?:pending\s+)?tasks\b|\btasks\s+dikhao\b", re.IGNORECASE),
        "task",
        "task_tracker",
        "list",
        {},
    ),
    (
        re.compile(r"\b(?:add|create)\s+(?:a\s+)?task[:\s]+(.{2,140})$", re.IGNORECASE),
        "task",
        "task_tracker",
        "create",
        {},
    ),
    (
        re.compile(r"\b(?:take\s+a\s+note|save\s+note|note\s+down)[:\s]+(.{2,300})$", re.IGNORECASE),
        "file",
        "workspace_files",
        "create_note",
        {},
    ),
    (
        re.compile(r"\b(?:show|list|check)\s+(?:my\s+)?memories\b", re.IGNORECASE),
        "memory",
        "memory_manager",
        "list",
        {},
    ),
    (
        re.compile(r"\b(?:take\s+(?:a\s+)?screenshot|check\s+(?:my\s+)?screen|what(?:'s|\s+is)\s+on\s+my\s+screen)\b", re.IGNORECASE),
        "vision",
        "screen_vision",
        "capture_screen",
        {},
    ),
]

# Skill trigger index aligned to real skills_registry.py IDs (EN + HI/Hinglish).
SKILL_TRIGGERS: list[tuple[str, str, tuple[str, ...]]] = [
    ("research", "web_research", ("research", "search", "latest", "news", "web", "google", "lookup", "compare", "sources")),
    ("browser", "browser_reader", ("open url", "website", "browse", "webpage", "tab", "http", "https", "youtube", "github")),
    ("document", "document_writer", ("pdf", "docx", "report", "document", "resume", "summarize pdf", "export")),
    ("file", "workspace_files", ("file", "folder", "workspace", "note", "backup", "list files", "read file")),
    ("mac", "mac_control", ("open app", "launch", "safari", "chrome", "edge", "vscode", "finder", "volume", "battery", "cpu", "ram", "system status")),
    ("memory", "memory_manager", ("remember", "preference", "memory", "forget", "yaad", "mera", "meri")),
    ("task", "task_tracker", ("task", "todo", "reminder", "remind", "pending", "deadline")),
    ("developer", "code_inspector", ("code", "python", "debug", "bug", "script", "refactor", "compile", "test", "function")),
    ("architect", "architect_learner", ("architecture", "benchmark", "roadmap", "project status", "audit")),
    ("vision", "screen_vision", ("screen", "screenshot", "look at", "error on screen", "see my screen")),
    ("voice", "voice_briefing", ("speak", "voice", "briefing", "hindi", "hinglish", "english", "bilingual")),
    ("automation", "automation_scheduler", ("schedule", "automate", "cron", "routine", "workflow", "daily")),
    ("remote", "remote_task", ("form", "remote", "ai expert", "extract fields")),
    ("synthesis", "deep_synthesis", ("synthesize", "combine", "deep summary", "detailed analysis")),
    ("swarm", "swarm_sync", ("swarm", "parallel", "all agents", "sync")),
]


def _normalize(text: str) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip().lower())
    return re.sub(r"[.!?,]+$", "", clean)


def _hash_cmd(normalized: str) -> str:
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:24]


def _ensure_db() -> None:
    SHORTCUT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(SHORTCUT_DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS shortcuts (
                cmd_hash TEXT PRIMARY KEY,
                command_text TEXT NOT NULL,
                agent TEXT NOT NULL,
                skill TEXT NOT NULL,
                action TEXT NOT NULL,
                payload_json TEXT NOT NULL DEFAULT '{}',
                hit_count INTEGER NOT NULL DEFAULT 1,
                updated_at REAL NOT NULL
            )
            """
        )
        conn.commit()


def is_safe_for_auto(text: str) -> bool:
    """True only when a command contains no destructive, external-send, or secret-handling intent."""
    return not bool(_DESTRUCTIVE_RE.search(text or ""))


def match_skills(text: str, top_k: int = 3) -> list[dict[str, Any]]:
    """Score and rank matching agent+skill pairs for a command in < 1 ms."""
    low = _normalize(text)
    if not low:
        return []
    scored: list[dict[str, Any]] = []
    for agent, skill, keywords in SKILL_TRIGGERS:
        hits = [kw for kw in keywords if kw in low]
        if hits:
            scored.append({"agent": agent, "skill": skill, "score": len(hits), "matches": hits})
    scored.sort(key=lambda x: (-x["score"], x["agent"]))
    return scored[:top_k]


def _parse_single_clause(clause: str) -> dict[str, Any] | None:
    clean = clause.strip()
    if not clean or len(clean) < 3 or not is_safe_for_auto(clean):
        return None
    for pattern, agent, skill, action, base_payload in _DIRECT_RULES:
        m = pattern.search(clean)
        if not m:
            continue
        task: dict[str, Any] = {"agent": agent, "skill": skill, "action": action, **base_payload}
        if action == "open_app":
            app_name = m.group(1).strip().strip("\"'")
            # Avoid accidentally matching conversational phrases like "open up" or "open my mind"
            if app_name.lower() in {"up", "it", "this", "that", "file", "files", "url", "website", "tab"}:
                return None
            task["app"] = app_name
            task["app_name"] = app_name
        elif action == "research":
            task["query"] = m.group(1).strip()
        elif action == "create":
            title = m.group(1).strip()
            task["title"] = title
            task["priority"] = "medium"
            task["due_date"] = None
            task["notes"] = ""
        elif action == "create_note":
            content = m.group(1).strip()
            slug = re.sub(r"[^a-z0-9]+", "_", content.lower())[:28].strip("_") or "quick"
            task["filename"] = f"note_{slug}.txt"
            task["content"] = content
        return task
    return None


def lookup_shortcut(command: str) -> dict[str, Any] | None:
    """Return a learned safe shortcut if the exact normalized command was previously seen."""
    norm = _normalize(command)
    if not norm or not is_safe_for_auto(norm):
        return None
    _ensure_db()
    h = _hash_cmd(norm)
    with sqlite3.connect(SHORTCUT_DB_PATH) as conn:
        row = conn.execute(
            "SELECT agent, skill, action, payload_json, hit_count FROM shortcuts WHERE cmd_hash = ?",
            (h,),
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE shortcuts SET hit_count = hit_count + 1, updated_at = ? WHERE cmd_hash = ?",
            (time.time(), h),
        )
        conn.commit()
    try:
        payload = json.loads(row[3] or "{}")
    except json.JSONDecodeError:
        payload = {}
    return {
        "agent": row[0],
        "skill": row[1],
        "action": row[2],
        **payload,
        "_shortcut_hits": int(row[4]) + 1,
    }


def learn_shortcut(command: str, task: dict[str, Any]) -> bool:
    """Save a validated safe single-task mapping for future instant admin dispatch."""
    norm = _normalize(command)
    if not norm or len(norm) > 120 or not is_safe_for_auto(norm):
        return False
    if not isinstance(task, dict):
        return False
    agent = str(task.get("agent") or "").strip().lower()
    skill = str(task.get("skill") or "").strip()
    action = str(task.get("action") or "").strip().lower()
    if not agent or not action or action in {"delete", "remove", "write", "overwrite", "send", "submit"}:
        return False
    payload = {k: v for k, v in task.items() if k not in {"agent", "skill", "action", "_shortcut_hits"}}
    _ensure_db()
    with sqlite3.connect(SHORTCUT_DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO shortcuts (cmd_hash, command_text, agent, skill, action, payload_json, hit_count, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(cmd_hash) DO UPDATE SET
                hit_count = hit_count + 1,
                updated_at = excluded.updated_at
            """,
            (_hash_cmd(norm), norm, agent, skill, action, json.dumps(payload, ensure_ascii=False), time.time()),
        )
        conn.commit()
    return True


def list_shortcuts(limit: int = 25) -> list[dict[str, Any]]:
    _ensure_db()
    with sqlite3.connect(SHORTCUT_DB_PATH) as conn:
        rows = conn.execute(
            "SELECT command_text, agent, skill, action, hit_count, updated_at FROM shortcuts ORDER BY hit_count DESC, updated_at DESC LIMIT ?",
            (max(1, min(limit, 100)),),
        ).fetchall()
    return [
        {
            "command": r[0],
            "agent": r[1],
            "skill": r[2],
            "action": r[3],
            "hits": r[4],
            "updated_at": r[5],
        }
        for r in rows
    ]


def route_admin_tasks(command: str) -> list[dict[str, Any]]:
    """Return a list of instant safe tasks if the command (or all compound clauses) match directly."""
    clean = (command or "").strip()
    if not clean or not is_safe_for_auto(clean):
        return []
    # Check learned single-command shortcut first
    learned = lookup_shortcut(clean)
    if learned:
        return [learned]
    # Try compound split first so "open VS Code, check system status, and research React 19" splits cleanly
    parts = [p.strip() for p in _COMPOUND_SPLIT_RE.split(clean) if p.strip()]
    if 2 <= len(parts) <= 8:
        parsed: list[dict[str, Any]] = []
        for part in parts:
            task = _parse_single_clause(part)
            if not task:
                parsed = []
                break
            parsed.append(task)
        if parsed:
            return parsed
    # Single-clause direct match
    single = _parse_single_clause(clean)
    return [single] if single else []
