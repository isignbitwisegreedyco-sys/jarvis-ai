"""Skill Registry for JARVIS Local Assistant (Python 3.9+).

Maps user-facing skills to their owning agent, scoped context permissions,
and allowed peer delegation targets so JARVIS can grant least-privilege
access to the right agent when executing a command.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import json
import re
from pathlib import Path
from typing import Any

SKILL_TAG_RE = re.compile(r"(?:@skill:|/skill:)([a-z0-9_-]+)", re.IGNORECASE)
LEARNED_SKILLS_PATH = WORKSPACE_DIR / "learned_skills.json"
_BUILTIN_SKILL_IDS: set[str] = set()

SKILLS: dict[str, dict[str, Any]] = {
    "web_research": {
        "id": "web_research",
        "label": "Web Research",
        "agent": "research",
        "display_agent": "Research Agent",
        "description": "Search multiple web providers, unwrap redirects, deduplicate, and rank authoritative sources.",
        "context_access": ["query", "research_depth", "content_mode"],
        "can_delegate_to": ["synthesis", "document", "file", "browser"],
        "keywords": ["research", "search", "find", "latest", "news", "sources", "compare", "look up"],
    },
    "browser_reader": {
        "id": "browser_reader",
        "label": "Browser Multi-Tasker",
        "agent": "browser",
        "display_agent": "Browser Agent",
        "description": "Open 1 to 5 public HTTPS URLs concurrently inside an SSRF-hardened headless browser and extract readable text.",
        "context_access": ["url", "urls"],
        "can_delegate_to": ["synthesis", "document", "file"],
        "keywords": ["browse", "multi browse", "multiple tabs", "compare sites", "open url", "read page", "website", "https://"],
    },
    "deep_synthesis": {
        "id": "deep_synthesis",
        "label": "Report Synthesis",
        "agent": "synthesis",
        "display_agent": "Synthesis Agent",
        "description": "Compile verified sources into a structured, inline-cited Markdown report.",
        "context_access": ["query", "verified_sources"],
        "can_delegate_to": ["document", "file", "voice"],
        "keywords": ["synthesize", "summary", "summarize", "compile", "report", "brief"],
    },
    "document_writer": {
        "id": "document_writer",
        "label": "Document Builder",
        "agent": "document",
        "display_agent": "Document Agent",
        "description": "Create or read workspace PDF, DOCX, CSV, XLSX, PPTX, or Markdown deliverables.",
        "context_access": ["filename", "title", "content", "headers", "rows"],
        "can_delegate_to": ["file", "mac"],
        "keywords": ["pdf", "docx", "csv", "xlsx", "excel", "pptx", "slide", "export", "document", "save report"],
    },
    "pdf_validator": {
        "id": "pdf_validator",
        "label": "PDF Validator",
        "agent": "document",
        "display_agent": "Document Agent",
        "description": "Verify PDF structure, page count, size, and extractable text inside the workspace.",
        "context_access": ["filename"],
        "can_delegate_to": ["file"],
        "keywords": ["validate", "verify pdf", "check pdf"],
    },
    "workspace_files": {
        "id": "workspace_files",
        "label": "Workspace Files",
        "agent": "file",
        "display_agent": "File Agent",
        "description": "List files or create new notes strictly inside JARVIS AI/workspace without overwriting.",
        "context_access": ["filename", "content"],
        "can_delegate_to": ["document", "developer"],
        "keywords": ["list files", "workspace", "note", "save file", "create note"],
    },
    "task_tracker": {
        "id": "task_tracker",
        "label": "Task Manager",
        "agent": "task",
        "display_agent": "Task Manager",
        "description": "Create, list, prioritize, complete, or delete tasks stored in local SQLite.",
        "context_access": ["title", "priority", "due_date", "notes", "task_id", "status"],
        "can_delegate_to": ["automation", "voice"],
        "keywords": ["task", "todo", "to-do", "remind", "priority", "mark done", "deadline"],
    },
    "code_inspector": {
        "id": "code_inspector",
        "label": "Developer / Code",
        "agent": "developer",
        "display_agent": "Developer Agent",
        "description": "Inspect code files, check Python/JSON syntax, and create new code files safely.",
        "context_access": ["filename", "content"],
        "can_delegate_to": ["file", "document"],
        "keywords": ["code", "script", "python", "syntax", "inspect", "debug", "json"],
    },
    "voice_briefing": {
        "id": "voice_briefing",
        "label": "Voice Briefing",
        "agent": "voice",
        "display_agent": "Voice Agent",
        "description": "Speak summaries aloud using macOS native speech synthesis (`say`).",
        "context_access": ["text", "voice", "rate"],
        "can_delegate_to": [],
        "keywords": ["speak", "read aloud", "say", "voice", "stop talking", "mute"],
    },
    "mac_control": {
        "id": "mac_control",
        "label": "Mac Control",
        "agent": "mac",
        "display_agent": "Mac Control",
        "description": "Check read-only Mac system status, open allowlisted apps, or open workspace files.",
        "context_access": ["app", "filename"],
        "can_delegate_to": ["file"],
        "keywords": ["disk", "system status", "open app", "launch", "safari", "notes", "finder", "chrome"],
    },
    "automation_scheduler": {
        "id": "automation_scheduler",
        "label": "Automations",
        "agent": "automation",
        "display_agent": "Automation Agent",
        "description": "Create, list, pause, resume, or delete scheduled SQLite workflows.",
        "context_access": ["name", "command", "cadence", "run_at", "id"],
        "can_delegate_to": ["task"],
        "keywords": ["schedule", "automation", "daily", "weekly", "hourly", "recurring", "cron"],
    },
    "memory_manager": {
        "id": "memory_manager",
        "label": "Memory Manager",
        "agent": "memory",
        "display_agent": "Memory Agent",
        "description": "Save, list, search, or forget user-approved preferences and long-term memories.",
        "context_access": ["category", "key", "value", "query", "id"],
        "can_delegate_to": ["task"],
        "keywords": ["remember", "memory", "memories", "preference", "forget", "recall"],
    },
    "screen_vision": {
        "id": "screen_vision",
        "label": "Screen Vision",
        "agent": "vision",
        "display_agent": "Vision Agent",
        "description": "See and explain any visible macOS window or read the active browser tab using local vision AI.",
        "context_access": ["question", "browser"],
        "can_delegate_to": ["browser", "synthesis", "file"],
        "keywords": ["screen", "window", "looking at", "current tab", "this website", "this page"],
    },
    "remote_task": {
        "id": "remote_task",
        "label": "Remote Agent",
        "agent": "remote",
        "display_agent": "Remote Agent",
        "description": "Understand a command-box goal, plan ordered + parallel multi-agent procedures (up to 8 steps), and execute them safely via JARVIS agents.",
        "context_access": ["goal", "command", "prompt", "steps"],
        "can_delegate_to": ["file", "document", "research", "browser", "synthesis", "developer", "mac", "task", "memory", "voice", "automation", "vision"],
        "keywords": ["remote agent", "procedure", "step by step", "workflow", "execute task", "follow procedure", "complete the task", "multi task", "multitask", "parallel", "ultra"],
    },
    "ai_expert": {
        "id": "ai_expert",
        "label": "Ultra AI Strategist",
        "agent": "remote",
        "display_agent": "Remote Agent",
        "description": "Combine deep research, parallel multi-URL browsing, synthesis, and coding agents for complex end-to-end tasks.",
        "context_access": ["goal", "command", "prompt", "steps"],
        "can_delegate_to": ["research", "browser", "synthesis", "developer", "document", "file", "mac", "task", "memory", "vision"],
        "keywords": ["ultra skilled", "expert", "deep dive", "end to end", "build and test", "full workflow"],
    },
    "swarm_sync": {
        "id": "swarm_sync",
        "label": "Swarm Sync",
        "agent": "swarm",
        "display_agent": "Swarm Sync Agent",
        "description": "Generate a distribution script and run multiple agents in barrier-synchronized parallel using one shared skill bundle.",
        "context_access": ["goal", "command", "assignments", "shared_skills", "script_name"],
        "can_delegate_to": ["file", "document", "research", "browser", "synthesis", "developer", "mac", "task", "memory", "vision", "remote", "architect"],
        "keywords": ["swarm", "in sync", "sync all", "same time", "distribute task", "distribution script", "all agents", "same skills"],
    },
    "architect_learner": {
        "id": "architect_learner",
        "label": "Architect & Learner",
        "agent": "architect",
        "display_agent": "Architect & Learner",
        "description": "Build architecture frames, scaffold starter code in any language, learn & persist new declarative skills, and run read-only toolchain checks.",
        "context_access": ["topic", "language", "skill_name", "description", "keywords", "url", "filename", "prompt", "content", "skill_id", "target_agent"],
        "can_delegate_to": ["developer", "research", "browser", "document", "file"],
        "keywords": ["architecture", "architecture frame", "blueprint", "learn skill", "new skill", "update skill", "scaffold", "any language", "update check", "toolchain"],
    },
    "long_term_memory": {
        "id": "long_term_memory",
        "label": "Long-Term Memory",
        "agent": "memory",
        "display_agent": "Memory Agent",
        "description": "Selective persistence across short-term, long-term, episodic, semantic, project, and procedural memory with user-controlled editing and deletion.",
        "context_access": ["memory_type", "category", "key", "value", "query", "id"],
        "can_delegate_to": ["task", "file"],
        "keywords": ["long-term memory", "long term memory", "preferences", "episodic", "semantic memory", "procedural", "forget that", "remember this"],
    },
    "project_intelligence": {
        "id": "project_intelligence",
        "label": "Project Intelligence",
        "agent": "architect",
        "display_agent": "Architect & Learner",
        "description": "Inspect codebase structure, detect incomplete modules, run test suites, create timestamped backups, and propose fixes without silently rewriting core code.",
        "context_access": ["project_folder", "filename", "topic"],
        "can_delegate_to": ["developer", "file", "document"],
        "keywords": ["project intelligence", "inspect project", "continue my project", "incomplete modules", "run tests", "backup project", "propose fix"],
    },
    "task_continuation": {
        "id": "task_continuation",
        "label": "Task Continuation",
        "agent": "memory",
        "display_agent": "Memory Agent",
        "description": "Resume unfinished work across sessions using project memory, recent logs, and pending tasks.",
        "context_access": ["query", "session_id", "project_folder"],
        "can_delegate_to": ["task", "developer", "research", "file"],
        "keywords": ["continue my project", "resume", "pick up where", "unfinished", "last session", "what was i working on"],
    },
    "adaptive_personality": {
        "id": "adaptive_personality",
        "label": "Adaptive Personality",
        "agent": "voice",
        "display_agent": "Voice Agent",
        "description": "Switch response tone cleanly between professional, casual, and concise across English, Hindi, and Hinglish.",
        "context_access": ["tone", "language", "text"],
        "can_delegate_to": [],
        "keywords": ["tone", "personality", "professional mode", "casual mode", "concise mode", "be brief", "hinglish"],
    },
    "acceptance_benchmark": {
        "id": "acceptance_benchmark",
        "label": "Acceptance Benchmark",
        "agent": "architect",
        "display_agent": "Architect & Learner",
        "description": "Run measurable checks across routing accuracy, safety guardrails, memory retrieval, and backup verification.",
        "context_access": ["topic"],
        "can_delegate_to": ["developer", "memory"],
        "keywords": ["benchmark", "acceptance criteria", "test suite", "evaluate jarvis", "health score", "verify all"],
    },
}

_BUILTIN_SKILL_IDS.update(SKILLS.keys())


def _read_learned_file() -> dict[str, dict[str, Any]]:
    try:
        if not LEARNED_SKILLS_PATH.is_file():
            return {}
        data = json.loads(LEARNED_SKILLS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {str(k).lower(): v for k, v in data.items() if isinstance(v, dict)}
    except Exception:
        pass
    return {}


def _write_learned_file(data: dict[str, dict[str, Any]]) -> None:
    LEARNED_SKILLS_PATH.parent.mkdir(parents=True, exist_ok=True)
    LEARNED_SKILLS_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def load_learned_skills() -> int:
    """Load persisted declarative skills from JARVIS AI/workspace/learned_skills.json."""
    saved = _read_learned_file()
    loaded = 0
    for sid, meta in saved.items():
        if sid in _BUILTIN_SKILL_IDS:
            continue
        if not isinstance(meta.get("label"), str) or not isinstance(meta.get("description"), str):
            continue
        SKILLS[sid] = {**meta, "id": sid, "learned": True}
        loaded += 1
    return loaded


def register_learned_skill(skill: dict[str, Any]) -> dict[str, Any]:
    """Persist and activate a learned custom skill without modifying built-in skills."""
    sid = re.sub(r"[^a-z0-9_-]+", "_", str(skill.get("id") or "").strip().lower()).strip("_")
    if not sid or sid in _BUILTIN_SKILL_IDS:
        sid = f"custom_{sid or 'skill'}"
    record: dict[str, Any] = {
        "id": sid,
        "label": str(skill.get("label") or sid).strip()[:40],
        "agent": str(skill.get("agent") or "developer").strip().lower(),
        "display_agent": str(skill.get("display_agent") or "Developer Agent").strip(),
        "description": str(skill.get("description") or f"Learned skill for {sid}").strip()[:400],
        "context_access": list(skill.get("context_access") or ["filename", "content", "prompt", "query"]),
        "can_delegate_to": list(skill.get("can_delegate_to") or ["file", "document"]),
        "keywords": [str(k).strip().lower() for k in (skill.get("keywords") or [sid]) if str(k).strip()][:12],
        "source_url": skill.get("source_url"),
        "learned": True,
    }
    SKILLS[sid] = record
    saved = _read_learned_file()
    saved[sid] = record
    _write_learned_file(saved)
    return record


def unregister_learned_skill(skill_id: str) -> bool:
    sid = (skill_id or "").strip().lower()
    if not sid or sid in _BUILTIN_SKILL_IDS:
        return False
    saved = _read_learned_file()
    existed = sid in saved or sid in SKILLS
    saved.pop(sid, None)
    SKILLS.pop(sid, None)
    if existed:
        _write_learned_file(saved)
    return existed


def list_learned_skills() -> list[dict[str, Any]]:
    return sorted(
        [s for s in SKILLS.values() if s.get("learned")],
        key=lambda s: s["label"],
    )


load_learned_skills()


def list_skills() -> list[dict[str, Any]]:
    """Return all registered skills sorted by label."""
    return sorted(SKILLS.values(), key=lambda s: s["label"])


def get_skill(skill_id: str) -> dict[str, Any] | None:
    return SKILLS.get((skill_id or "").strip().lower())


def extract_skill_tags(command: str) -> list[str]:
    """Parse explicit @skill:<id> or /skill:<id> tags from a command string."""
    found: list[str] = []
    for match in SKILL_TAG_RE.finditer(command or ""):
        sid = match.group(1).lower()
        if sid in SKILLS and sid not in found:
            found.append(sid)
    return found


def strip_skill_tags(command: str) -> str:
    return SKILL_TAG_RE.sub("", command or "").strip()


def resolve_skills(command: str, explicit_skills: list[str] | None = None) -> list[dict[str, Any]]:
    """Select active skills from explicit tags/list or keyword matching."""
    selected_ids: list[str] = []
    for sid in list(explicit_skills or []) + extract_skill_tags(command):
        clean = (sid or "").strip().lower()
        if clean in SKILLS and clean not in selected_ids:
            selected_ids.append(clean)

    if not selected_ids:
        lower = (command or "").lower()
        for sid, skill in SKILLS.items():
            if any(kw in lower for kw in skill["keywords"]):
                selected_ids.append(sid)

    return [SKILLS[sid] for sid in selected_ids]


def skills_for_agent(agent_key: str) -> list[str]:
    normalized = (agent_key or "").strip().lower()
    return [sid for sid, skill in SKILLS.items() if skill["agent"] == normalized]


def format_skills_prompt(skills: list[dict[str, Any]]) -> str:
    if not skills:
        return ""
    lines = ["Activated skills & least-privilege context access for this command:"]
    for s in skills:
        targets = ", ".join(s["can_delegate_to"]) or "none"
        lines.append(
            f"- {s['id']} -> agent '{s['agent']}' (access: {', '.join(s['context_access'])}; can delegate to: {targets})"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    assert len(list_skills()) >= 10
    assert extract_skill_tags("Run @skill:web_research on React") == ["web_research"]
    matched = resolve_skills("Research AI news and save a PDF report")
    ids = {s["id"] for s in matched}
    assert "web_research" in ids and "document_writer" in ids
    assert "synthesis" in SKILLS["web_research"]["can_delegate_to"]
    print("All skills_registry self-tests passed.")
