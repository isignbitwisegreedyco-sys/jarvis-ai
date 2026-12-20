"""Swarm Sync Distribution Agent for JARVIS Local Assistant (Python 3.9+).

Builds a structured task-distribution script and executes all assigned agents
in sync (concurrent barrier via asyncio.gather) while sharing the exact same
skill bundle across every agent for consistent, high-quality output.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import asyncio
import datetime
import json
import re
import time
from pathlib import Path
from typing import Any, Callable

import httpx

APP_DIR = WORKSPACE_DIR
SWARM_DIR = APP_DIR / "swarm_scripts"
MAX_SWARM_TASKS = 8

ALLOWED_SWARM_AGENTS = {
    "file",
    "browser",
    "research",
    "synthesis",
    "document",
    "task",
    "developer",
    "voice",
    "mac",
    "automation",
    "memory",
    "remote",
    "architect",
}


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (text or "swarm").lower()).strip("_")
    return (cleaned[:40] or "swarm")


def _sanitize_assignments(raw: Any) -> list[dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    clean: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        agent = str(item.get("agent") or "").strip().lower()
        action = str(item.get("action") or "").strip()
        if not agent or not action or agent not in ALLOWED_SWARM_AGENTS:
            continue
        entry = dict(item)
        entry["agent"] = agent
        entry["action"] = action
        entry["role"] = str(item.get("role") or f"{agent}:{action}").strip()[:80]
        clean.append(entry)
        if len(clean) >= MAX_SWARM_TASKS:
            break
    return clean


def build_distribution_script(
    goal: str,
    assignments: list[dict[str, Any]],
    shared_skills: list[str],
) -> dict[str, Any]:
    """Create a declarative JSON distribution script for synced multi-agent runs."""
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return {
        "schema": "jarvis.swarm.v1",
        "created_at": now,
        "goal": goal.strip(),
        "sync_mode": "barrier_parallel",
        "shared_skills": list(dict.fromkeys(s.strip().lower() for s in shared_skills if isinstance(s, str) and s.strip())),
        "quality_contract": {
            "require_all_agents_synced": True,
            "shared_skills_enforced": True,
            "report_errors_transparently": True,
            "max_agents": MAX_SWARM_TASKS,
        },
        "agent_count": len(assignments),
        "assignments": [
            {
                "index": idx + 1,
                **task,
                "shared_skills": list(dict.fromkeys(s.strip().lower() for s in shared_skills if isinstance(s, str) and s.strip())),
            }
            for idx, task in enumerate(assignments)
        ],
    }


def save_distribution_script(script: dict[str, Any], name: str = "") -> Path:
    """Persist the distribution script safely inside JARVIS AI/workspace/swarm_scripts/."""
    SWARM_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    base = _slug(name or script.get("goal") or "swarm")
    target = (SWARM_DIR / f"{base}_{ts}.json").resolve()
    if SWARM_DIR.resolve() not in target.parents:
        raise ValueError("Invalid swarm script path.")
    target.write_text(json.dumps(script, indent=2, ensure_ascii=False), encoding="utf-8")
    return target


async def plan_swarm_assignments(
    goal: str,
    shared_skills: list[str],
    *,
    ollama_url: str,
    model: str = "qwen2.5:7b-instruct",
    timeout: float = 60.0,
) -> list[dict[str, Any]]:
    """Ask the local model to distribute a goal across allowlisted agents for synced execution."""
    skills_str = ", ".join(shared_skills) if shared_skills else "auto"
    system = (
        "You are JARVIS Swarm Sync Agent. Distribute the user's goal across 2 to 6 allowlisted agents "
        "so every agent runs in parallel AT THE SAME TIME using the shared skill bundle.\n"
        f"Shared skills applied to every agent: {skills_str}\n"
        "Allowed agents & actions:\n"
        "- file: list_files, create_note (filename, content), read_file (filename)\n"
        "- document: create (filename, title, content), read (filename), validate (filename)\n"
        "- research: search (query)\n"
        "- browser: browse_url (url), multi_browse (urls)\n"
        "- synthesis: synthesize (query, sources)\n"
        "- developer: list_code_files, inspect_file (filename), syntax_check (filename), create_file (filename, content)\n"
        "- mac: system_status, open_app (app), open_in_vscode (filename optional)\n"
        "- task: create (title, priority), list\n"
        "- memory: remember (category, key, value), list, search (query)\n"
        "- architect: build_architecture (topic, language), system_update_check\n\n"
        "Return ONLY valid JSON:\n"
        '{"assignments": [{"agent": "...", "action": "...", "role": "short role", ...required fields}]}\n'
        "Never include shell, unrestricted scripts, or invented URLs."
    )
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            ollama_url,
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 900},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Goal to distribute in sync: {goal.strip()}"},
                ],
            },
        )
        resp.raise_for_status()
        content = str(resp.json().get("message", {}).get("content", "{}") or "{}").strip()

    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE).strip()
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", content, flags=re.DOTALL)
        if not match:
            return []
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError:
            return []

    return _sanitize_assignments(parsed.get("assignments") if isinstance(parsed, dict) else [])


def _compact_result(val: Any) -> Any:
    if isinstance(val, str):
        return val[:500]
    if isinstance(val, dict):
        return {k: (v[:300] if isinstance(v, str) else v) for k, v in list(val.items())[:8]}
    return val


async def run_swarm_agent(
    task: dict[str, Any],
    dispatch_fn: Any = None,
    *,
    ollama_url: str = "",
    model: str = "qwen2.5:7b-instruct",
    shared_skills: list[str] | None = None,
    cancel_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Generate a sync distribution script and optionally execute all agents in parallel."""
    action = str(task.get("action") or "execute").strip().lower()
    goal = str(task.get("goal") or task.get("command") or task.get("prompt") or "").strip()
    skills_bundle = list(
        dict.fromkeys(
            str(s).strip().lower()
            for s in (task.get("shared_skills") or shared_skills or [])
            if isinstance(s, str) and s.strip()
        )
    )
    explicit = _sanitize_assignments(task.get("assignments") or task.get("tasks"))

    if not goal and not explicit:
        return {
            "agent": "Swarm Sync Agent",
            "status": "rejected",
            "result": "Provide a `goal` or a list of `assignments` for Swarm Sync execution.",
        }

    if explicit:
        assignments = explicit
    elif ollama_url:
        try:
            assignments = await plan_swarm_assignments(
                goal, skills_bundle, ollama_url=ollama_url, model=model
            )
        except Exception as exc:
            return {
                "agent": "Swarm Sync Agent",
                "status": "failed",
                "result": f"Could not create swarm distribution script: {str(exc)[:220]}",
            }
    else:
        return {
            "agent": "Swarm Sync Agent",
            "status": "rejected",
            "result": "Swarm Sync planner endpoint is not configured.",
        }

    if not assignments:
        return {
            "agent": "Swarm Sync Agent",
            "status": "failed",
            "result": "No valid allowlisted agent assignments could be generated.",
        }

    script = build_distribution_script(goal or "Synced multi-agent task", assignments, skills_bundle)
    script_path: Path | None = None
    try:
        script_path = save_distribution_script(script, name=str(task.get("script_name") or ""))
    except Exception:
        script_path = None

    if action in {"create_script", "plan", "preview"}:
        return {
            "agent": "Swarm Sync Agent",
            "status": "completed",
            "result": {
                "goal": script["goal"],
                "sync_mode": script["sync_mode"],
                "shared_skills": script["shared_skills"],
                "script_path": str(script_path) if script_path else None,
                "agent_count": len(assignments),
                "script": script,
            },
        }

    if dispatch_fn is None:
        return {
            "agent": "Swarm Sync Agent",
            "status": "rejected",
            "result": "Swarm Sync dispatcher is unavailable.",
        }

    if cancel_check and cancel_check():
        return {
            "agent": "Swarm Sync Agent",
            "status": "cancelled",
            "result": {"goal": script["goal"], "script_path": str(script_path) if script_path else None, "agent_results": []},
        }

    async def _run_one(item: dict[str, Any], idx: int) -> dict[str, Any]:
        started_one = time.perf_counter()
        payload = {k: v for k, v in item.items() if k not in {"role"}}
        payload["shared_skills"] = script["shared_skills"]
        if script["shared_skills"] and not payload.get("skill"):
            payload["skill"] = script["shared_skills"][0]
        try:
            res = await dispatch_fn(payload)
            status = str(res.get("status") or "unknown").lower() if isinstance(res, dict) else "failed"
            raw_out = res.get("result") if isinstance(res, dict) else res
        except Exception as exc:
            status = "failed"
            raw_out = f"Agent error: {exc}"
        return {
            "index": idx + 1,
            "agent": item["agent"],
            "action": item["action"],
            "role": item.get("role", f"{item['agent']}:{item['action']}"),
            "shared_skills": script["shared_skills"],
            "status": status,
            "duration_ms": int((time.perf_counter() - started_one) * 1000),
            "result": _compact_result(raw_out),
        }

    t0 = time.perf_counter()
    # Barrier-synchronized parallel execution: all agents launch together.
    agent_results = list(await asyncio.gather(*(_run_one(a, i) for i, a in enumerate(assignments))))
    total_ms = int((time.perf_counter() - t0) * 1000)

    completed_count = sum(1 for r in agent_results if r["status"] in {"completed", "ok", "speaking", "stopped"})
    failed_count = sum(1 for r in agent_results if r["status"] in {"failed", "rejected"})
    sync_score = int(round((completed_count / max(1, len(agent_results))) * 100))

    overall = (
        "completed" if failed_count == 0
        else ("failed" if completed_count == 0 else "partial")
    )

    return {
        "agent": "Swarm Sync Agent",
        "status": overall,
        "result": {
            "goal": script["goal"],
            "sync_mode": "barrier_parallel",
            "shared_skills": script["shared_skills"],
            "script_path": str(script_path) if script_path else None,
            "agent_count": len(agent_results),
            "completed_count": completed_count,
            "failed_count": failed_count,
            "sync_score": sync_score,
            "total_duration_ms": total_ms,
            "agent_results": agent_results,
        },
    }


if __name__ == "__main__":
    async def _mock_dispatch(task: dict[str, Any]) -> dict[str, Any]:
        await asyncio.sleep(0.02)
        return {
            "agent": task["agent"],
            "status": "completed",
            "result": f"synced {task['action']} with {task.get('shared_skills')}",
        }

    async def _test() -> None:
        res = await run_swarm_agent(
            {
                "action": "execute",
                "goal": "Run status, files, and tasks in sync",
                "shared_skills": ["web_research", "code_inspector"],
                "assignments": [
                    {"agent": "shell", "action": "whoami"},
                    {"agent": "mac", "action": "system_status", "role": "Health check"},
                    {"agent": "file", "action": "list_files", "role": "Workspace scan"},
                    {"agent": "task", "action": "list", "role": "Open tasks"},
                ],
            },
            _mock_dispatch,
        )
        assert res["status"] == "completed"
        r = res["result"]
        assert r["agent_count"] == 3
        assert r["completed_count"] == 3
        assert r["sync_score"] == 100
        assert r["shared_skills"] == ["web_research", "code_inspector"]
        assert all(item["shared_skills"] == ["web_research", "code_inspector"] for item in r["agent_results"])
        print("All swarm_agent self-tests passed.")

    asyncio.run(_test())
