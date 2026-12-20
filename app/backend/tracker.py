from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, Field
from urllib.parse import urlparse, urlunparse

from paths import DEFAULT_PLANNER_MODEL, DEFAULT_TRACKER_DB

DB_PATH = Path(os.getenv("JARVIS_TRACKER_DB", str(DEFAULT_TRACKER_DB)))
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
SCORER_MODEL = os.getenv("SCORER_MODEL", DEFAULT_PLANNER_MODEL)

DEFAULT_SKILLS_SUMMARY = (
    "Ankush Kushwaha | MCA 4th Sem (Uttaranchal Univ), B.Sc. CS (CSJMU). "
    "Skills: HTML5, CSS3, JavaScript (ES6+), TypeScript, React.js (Hooks), Vite, "
    "Python, FastAPI, C, C++, Data Structures, TCP/IP, Web Audio API, Git/GitHub. "
    "Experience: Associate Consultant at Policybazaar.ae (consultative sales, 50+ leads/day, 60% conversion). "
    "Target roles: SDE, Front-End/React Developer, Full Stack, Web Developer, Data/Business/Process Analyst."
)

ALLOWED_STATUSES = {
    "saved",
    "ready_for_review",
    "applied",
    "interview",
    "rejected",
    "offer",
    "skipped",
}


class MatchScoreOutput(BaseModel):
    score: int = Field(..., ge=1, le=10)
    matched_skills: list[str]
    missing_keywords: list[str]
    recommendation: str  # "apply", "tweak_resume", or "skip"
    reason: str


class ApplicationCreate(BaseModel):
    url: str = Field(min_length=1, max_length=2000)
    company: str = ""
    role: str = ""
    status: str = "ready_for_review"
    match_score: int | None = Field(default=None, ge=1, le=10)
    matched_skills: list[str] = Field(default_factory=list)
    missing_keywords: list[str] = Field(default_factory=list)
    resume_used: str | None = None
    notes: str = ""


class ApplicationUpdate(BaseModel):
    company: str | None = None
    role: str | None = None
    status: str | None = None
    match_score: int | None = Field(default=None, ge=1, le=10)
    notes: str | None = None


class ScoreRequest(BaseModel):
    job_description: str = Field(..., min_length=20)
    skills_summary: str | None = None


def normalize_url(url: str) -> str:
    """Strip query tracking params and trailing slash for reliable duplicate detection."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    clean_path = parsed.path.rstrip("/")
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), clean_path, "", "", ""))


@contextmanager
def get_conn():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                normalized_url TEXT NOT NULL,
                company TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'ready_for_review',
                match_score INTEGER,
                matched_skills TEXT NOT NULL DEFAULT '[]',
                missing_keywords TEXT NOT NULL DEFAULT '[]',
                resume_used TEXT,
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_norm_url ON applications (normalized_url)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_status_created ON applications (status, created_at)"
        )


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    data["matched_skills"] = json.loads(data.get("matched_skills") or "[]")
    data["missing_keywords"] = json.loads(data.get("missing_keywords") or "[]")
    return data


def find_duplicate(url: str, company: str = "", role: str = "") -> dict[str, Any] | None:
    norm = normalize_url(url)
    with get_conn() as conn:
        if norm:
            row = conn.execute(
                "SELECT * FROM applications WHERE normalized_url = ? ORDER BY id DESC LIMIT 1",
                (norm,),
            ).fetchone()
            if row:
                return _row_to_dict(row)

        if company.strip() and role.strip():
            row = conn.execute(
                """
                SELECT * FROM applications
                WHERE LOWER(TRIM(company)) = LOWER(TRIM(?))
                  AND LOWER(TRIM(role)) = LOWER(TRIM(?))
                ORDER BY id DESC LIMIT 1
                """,
                (company, role),
            ).fetchone()
            if row:
                return _row_to_dict(row)
    return None


def log_application(payload: ApplicationCreate) -> dict[str, Any]:
    status = payload.status if payload.status in ALLOWED_STATUSES else "ready_for_review"
    now = datetime.now(timezone.utc).isoformat()
    norm = normalize_url(payload.url)

    with get_conn() as conn:
        cursor = conn.execute(
            """
            INSERT INTO applications (
                url, normalized_url, company, role, status, match_score,
                matched_skills, missing_keywords, resume_used, notes,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                payload.url.strip(),
                norm,
                payload.company.strip(),
                payload.role.strip(),
                status,
                payload.match_score,
                json.dumps(payload.matched_skills),
                json.dumps(payload.missing_keywords),
                payload.resume_used,
                payload.notes.strip(),
                now,
                now,
            ),
        )
        row = conn.execute(
            "SELECT * FROM applications WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()
    return _row_to_dict(row)


def list_applications(status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if status:
            rows = conn.execute(
                "SELECT * FROM applications WHERE status = ? ORDER BY updated_at DESC LIMIT ?",
                (status, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM applications ORDER BY updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_application(app_id: int) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM applications WHERE id = ?",
            (app_id,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def update_application(app_id: int, patch: ApplicationUpdate) -> dict[str, Any] | None:
    fields: list[str] = []
    values: list[Any] = []

    if patch.company is not None:
        fields.append("company = ?")
        values.append(patch.company.strip())
    if patch.role is not None:
        fields.append("role = ?")
        values.append(patch.role.strip())
    if patch.status is not None and patch.status in ALLOWED_STATUSES:
        fields.append("status = ?")
        values.append(patch.status)
    if patch.match_score is not None:
        fields.append("match_score = ?")
        values.append(patch.match_score)
    if patch.notes is not None:
        fields.append("notes = ?")
        values.append(patch.notes.strip())

    if not fields:
        return get_application(app_id)

    fields.append("updated_at = ?")
    values.append(datetime.now(timezone.utc).isoformat())
    values.append(app_id)

    with get_conn() as conn:
        conn.execute(
            f"UPDATE applications SET {', '.join(fields)} WHERE id = ?",
            values,
        )
        row = conn.execute(
            "SELECT * FROM applications WHERE id = ?",
            (app_id,),
        ).fetchone()
    return _row_to_dict(row) if row else None


def delete_application(app_id: int) -> bool:
    with get_conn() as conn:
        cursor = conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        return cursor.rowcount > 0


def list_followups(days: int = 5) -> list[dict[str, Any]]:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT * FROM applications
            WHERE status IN ('applied', 'ready_for_review')
              AND updated_at <= ?
            ORDER BY updated_at ASC
            """,
            (cutoff,),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


async def score_job_description(
    job_description: str,
    skills_summary: str | None = None,
) -> dict[str, Any]:
    candidate = (skills_summary or DEFAULT_SKILLS_SUMMARY).strip()
    system = (
        "You are a technical recruiter scoring how well a candidate matches a job description. "
        "Return ONLY valid JSON matching the requested schema. "
        "Be realistic and concise."
    )
    user = (
        f"Candidate profile:\n{candidate}\n\n"
        f"Job description:\n{job_description[:4000]}\n\n"
        "Score the match from 1 to 10, list matched_skills, missing_keywords, "
        'recommendation ("apply", "tweak_resume", or "skip"), and a short reason.'
    )

    payload = {
        "model": SCORER_MODEL,
        "stream": False,
        "format": MatchScoreOutput.model_json_schema(),
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "options": {"temperature": 0.1, "num_ctx": 4096},
    }

    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(OLLAMA_URL, json=payload)
        resp.raise_for_status()
        raw = resp.json().get("message", {}).get("content", "{}")

    parsed = MatchScoreOutput.model_validate_json(raw)
    return parsed.model_dump()
