"""Agent Availability & Peer Delegation Coordinator for JARVIS (Python 3.9+).

Gives JARVIS live awareness of which agents are `idle` vs `busy`, grants
least-privilege scoped context packets per task, and lets an executing agent
delegate follow-up work to free peer agents with cycle/depth guards.
"""

from __future__ import annotations

import asyncio
import datetime
import time
import uuid
from typing import Any, Awaitable, Callable

from skills_registry import SKILLS, skills_for_agent

MAX_DELEGATION_DEPTH = 2

AGENT_REGISTRY: dict[str, dict[str, Any]] = {
    "file": {"display_name": "File Agent", "capacity": 4},
    "browser": {"display_name": "Browser Agent", "capacity": 2},
    "research": {"display_name": "Research Agent", "capacity": 3},
    "synthesis": {"display_name": "Synthesis Agent", "capacity": 2},
    "document": {"display_name": "Document Agent", "capacity": 3},
    "task": {"display_name": "Task Manager", "capacity": 4},
    "developer": {"display_name": "Developer Agent", "capacity": 3},
    "voice": {"display_name": "Voice Agent", "capacity": 1},
    "mac": {"display_name": "Mac Control", "capacity": 2},
    "automation": {"display_name": "Automation Agent", "capacity": 3},
    "memory": {"display_name": "Memory Agent", "capacity": 4},
    "vision": {"display_name": "Vision Agent", "capacity": 2},
    "remote": {"display_name": "Remote Agent", "capacity": 2},
    "swarm": {"display_name": "Swarm Sync Agent", "capacity": 2},
    "architect": {"display_name": "Architect & Learner", "capacity": 2},
}

AGENT_ALIASES: dict[str, str] = {
    "file": "file",
    "browser": "browser",
    "research": "research",
    "synthesis": "synthesis",
    "document": "document",
    "task": "task",
    "tasks": "task",
    "task_manager": "task",
    "developer": "developer",
    "dev": "developer",
    "code": "developer",
    "voice": "voice",
    "tts": "voice",
    "speech": "voice",
    "mac": "mac",
    "macos": "mac",
    "system": "mac",
    "automation": "automation",
    "automations": "automation",
    "scheduler": "automation",
    "schedule": "automation",
    "memory": "memory",
    "memories": "memory",
    "mem": "memory",
    "vision": "vision",
    "screen": "vision",
    "remote": "remote",
    "remote_agent": "remote",
    "procedure": "remote",
    "swarm": "swarm",
    "sync": "swarm",
    "sync_agent": "swarm",
    "distributor": "swarm",
    "architect": "architect",
    "learner": "architect",
    "skill_learner": "architect",
    "updater": "architect",
}


def normalize_agent(agent_name: str) -> str:
    return AGENT_ALIASES.get((agent_name or "").strip().lower(), (agent_name or "").strip().lower())


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def scope_task_context(task: dict[str, Any], skill_id: str | None = None) -> dict[str, Any]:
    """Grant only the fields permitted by the assigned skill when a skill is specified."""
    if not skill_id or skill_id not in SKILLS:
        return dict(task)
    allowed = set(SKILLS[skill_id]["context_access"]) | {"agent", "action", "depth", "content_mode", "delegate_to"}
    return {k: v for k, v in task.items() if k in allowed}


class AgentCoordinator:
    """Tracks live agent load and handles safe peer-to-peer work delegation."""

    def __init__(self) -> None:
        self._state: dict[str, dict[str, Any]] = {
            key: {
                "agent": key,
                "display_name": meta["display_name"],
                "capacity": meta["capacity"],
                "active": 0,
                "completed": 0,
                "failed": 0,
                "last_active_at": None,
                "last_skill": None,
            }
            for key, meta in AGENT_REGISTRY.items()
        }

    def get_snapshot(self) -> list[dict[str, Any]]:
        items: list[dict[str, Any]] = []
        for key, st in self._state.items():
            active = st["active"]
            capacity = st["capacity"]
            status = "busy" if active >= capacity else ("working" if active > 0 else "idle")
            items.append(
                {
                    "agent": key,
                    "display_name": st["display_name"],
                    "status": status,
                    "available": active < capacity,
                    "active": active,
                    "capacity": capacity,
                    "completed": st["completed"],
                    "failed": st["failed"],
                    "skills": skills_for_agent(key),
                    "last_skill": st["last_skill"],
                    "last_active_at": st["last_active_at"],
                }
            )
        return items

    def list_free_agents(self, candidates: list[str] | None = None) -> list[str]:
        pool = candidates if candidates is not None else list(self._state.keys())
        free: list[str] = []
        for raw in pool:
            key = normalize_agent(raw)
            st = self._state.get(key)
            if st and st["active"] < st["capacity"]:
                free.append(key)
        return free

    def pick_best_free_agent(self, candidates: list[str]) -> str | None:
        free = self.list_free_agents(candidates)
        if not free:
            return None
        # Pick the free agent with the lowest current load ratio.
        return min(free, key=lambda k: self._state[k]["active"] / max(1, self._state[k]["capacity"]))

    def format_availability_prompt(self) -> str:
        lines = ["Live agent availability (prefer assigning free/idle agents):"]
        for st in self.get_snapshot():
            lines.append(
                f"- {st['agent']} ({st['display_name']}): {st['status'].upper()} "
                f"[{st['active']}/{st['capacity']} active] skills={st['skills']}"
            )
        return "\n".join(lines) + "\n"

    async def execute_task(
        self,
        task: dict[str, Any],
        dispatch_fn: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
        *,
        from_agent: str = "JARVIS Orchestrator",
        skill_id: str | None = None,
        depth: int = 0,
        visited: set[str] | None = None,
        trace: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Run a task with live load tracking, skill scoping, and optional peer delegation."""
        agent_key = normalize_agent(str(task.get("agent") or ""))
        st = self._state.get(agent_key)
        delegation_id = str(uuid.uuid4())[:8]
        started = time.perf_counter()

        scoped_task = scope_task_context(task, skill_id=skill_id)
        if st is not None:
            st["active"] += 1
            st["last_active_at"] = _utc_now()
            st["last_skill"] = skill_id

        try:
            result = await dispatch_fn(scoped_task)
            status = str(result.get("status") or "completed")
            if st is not None:
                if status in {"failed", "rejected"}:
                    st["failed"] += 1
                else:
                    st["completed"] += 1
        except Exception as exc:
            result = {
                "agent": st["display_name"] if st else agent_key,
                "status": "failed",
                "result": f"Coordinator error: {exc}",
            }
            status = "failed"
            if st is not None:
                st["failed"] += 1
        finally:
            if st is not None:
                st["active"] = max(0, st["active"] - 1)

        duration_ms = int((time.perf_counter() - started) * 1000)
        if trace is not None:
            trace.append(
                {
                    "id": delegation_id,
                    "from": from_agent,
                    "to": st["display_name"] if st else agent_key,
                    "agent_key": agent_key,
                    "skill": skill_id or "auto",
                    "status": status,
                    "depth": depth,
                    "duration_ms": duration_ms,
                }
            )

        # Peer delegation: an agent can request another free agent to handle follow-up work.
        seen = set(visited or set())
        seen.add(agent_key)
        requests = result.get("delegate_requests") if isinstance(result, dict) else None
        if requests and isinstance(requests, list) and depth < MAX_DELEGATION_DEPTH:
            delegated_tasks: list[dict[str, Any]] = []
            allowed_targets = set(SKILLS[skill_id]["can_delegate_to"]) if skill_id and skill_id in SKILLS else set(AGENT_REGISTRY.keys())
            for req in requests:
                if not isinstance(req, dict):
                    continue
                target_key = normalize_agent(str(req.get("agent") or ""))
                if not target_key or target_key in seen:
                    continue
                if target_key not in allowed_targets:
                    continue
                if not self.list_free_agents([target_key]):
                    continue
                sub_skill = req.get("skill")
                delegated_tasks.append(
                    self.execute_task(
                        req,
                        dispatch_fn,
                        from_agent=st["display_name"] if st else agent_key,
                        skill_id=sub_skill if isinstance(sub_skill, str) else None,
                        depth=depth + 1,
                        visited=seen,
                        trace=trace,
                    )
                )
            if delegated_tasks:
                sub_results = await asyncio.gather(*delegated_tasks)
                result["delegated_results"] = list(sub_results)

        return result


coordinator = AgentCoordinator()


if __name__ == "__main__":
    async def _mock_dispatch(t: dict[str, Any]) -> dict[str, Any]:
        if t.get("agent") == "research":
            return {
                "agent": "Research Agent",
                "status": "completed",
                "result": "ok",
                "delegate_requests": [
                    {"agent": "file", "action": "list_files", "skill": "workspace_files"}
                ],
            }
        return {"agent": "File Agent", "status": "completed", "result": ["a.txt"]}

    async def _test() -> None:
        c = AgentCoordinator()
        trace: list[dict[str, Any]] = []
        res = await c.execute_task(
            {"agent": "research", "action": "search", "query": "AI", "secret_unused": "drop-me"},
            _mock_dispatch,
            skill_id="web_research",
            trace=trace,
        )
        assert res["status"] == "completed"
        assert len(trace) == 2
        assert trace[0]["to"] == "Research Agent"
        assert trace[1]["from"] == "Research Agent" and trace[1]["to"] == "File Agent"
        assert scope_task_context({"agent": "research", "query": "x", "extra": 1}, "web_research") == {
            "agent": "research",
            "query": "x",
        }
        assert len(c.get_snapshot()) == 15
        assert c.pick_best_free_agent(["document", "file"]) in {"document", "file"}
        print("All coordinator self-tests passed.")

    asyncio.run(_test())
