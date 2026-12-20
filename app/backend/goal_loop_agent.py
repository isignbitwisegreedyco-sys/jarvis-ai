"""Bounded Goal-Loop Task Executor for JARVIS.

Takes a user goal, executes planned steps in a loop until completed, paused for
approval, stopped by the user, or reaching `max_steps` (hard safety cap).
Never executes arbitrary shell commands or loops forever.
"""

from __future__ import annotations

import asyncio
import datetime
import time
import uuid
from typing import Any, Awaitable, Callable

MAX_LOOP_STEPS = 8
_ACTIVE_LOOPS: dict[str, dict[str, Any]] = {}


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def get_loop_status(run_id: str) -> dict[str, Any] | None:
    return _ACTIVE_LOOPS.get(run_id)


def list_loops(limit: int = 10) -> list[dict[str, Any]]:
    items = sorted(_ACTIVE_LOOPS.values(), key=lambda x: x.get("started_at", ""), reverse=True)
    return items[:limit]


def stop_loop(run_id: str) -> bool:
    state = _ACTIVE_LOOPS.get(run_id)
    if not state:
        return False
    state["stop_requested"] = True
    return True


async def run_goal_loop(
    goal: str,
    steps: list[dict[str, Any]],
    executor_fn: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]],
    *,
    max_steps: int = MAX_LOOP_STEPS,
    max_retries_per_step: int = 1,
) -> dict[str, Any]:
    """Execute steps sequentially in a bounded verification loop."""
    run_id = uuid.uuid4().hex[:10]
    cap = max(1, min(int(max_steps), MAX_LOOP_STEPS))
    queue = [dict(s) for s in steps[:cap] if isinstance(s, dict)]

    state: dict[str, Any] = {
        "run_id": run_id,
        "goal": (goal or "").strip()[:500],
        "status": "running",
        "stop_requested": False,
        "total_steps": len(queue),
        "completed_steps": 0,
        "failed_steps": 0,
        "step_logs": [],
        "started_at": _utc_now(),
        "finished_at": None,
    }
    _ACTIVE_LOOPS[run_id] = state

    if not queue:
        state["status"] = "completed"
        state["finished_at"] = _utc_now()
        return state

    for idx, step in enumerate(queue, start=1):
        if state["stop_requested"]:
            state["status"] = "stopped"
            break

        step_started = time.perf_counter()
        attempts = 0
        outcome: dict[str, Any] = {"status": "failed", "result": "Not executed."}

        while attempts <= max_retries_per_step:
            attempts += 1
            try:
                outcome = await executor_fn(step)
            except Exception as exc:
                outcome = {"agent": str(step.get("agent") or "Agent"), "status": "failed", "result": str(exc)[:300]}
            st = str(outcome.get("status") or "").lower()
            if st in {"completed", "ok", "needs_approval", "rejected"}:
                break
            if attempts <= max_retries_per_step:
                await asyncio.sleep(0.25)

        final_st = str(outcome.get("status") or "failed").lower()
        state["step_logs"].append(
            {
                "step": idx,
                "agent": outcome.get("agent") or step.get("agent") or "agent",
                "action": step.get("action") or "",
                "status": final_st,
                "attempts": attempts,
                "duration_ms": int((time.perf_counter() - step_started) * 1000),
                "result": outcome.get("result"),
            }
        )

        if final_st in {"completed", "ok"}:
            state["completed_steps"] += 1
        elif final_st == "needs_approval":
            state["status"] = "needs_approval"
            break
        else:
            state["failed_steps"] += 1

    if state["status"] == "running":
        if state["failed_steps"] == 0:
            state["status"] = "completed"
        elif state["completed_steps"] > 0:
            state["status"] = "partial"
        else:
            state["status"] = "failed"

    state["finished_at"] = _utc_now()
    return state


if __name__ == "__main__":
    async def _mock_exec(step: dict[str, Any]) -> dict[str, Any]:
        return {"agent": "Mock", "status": "completed", "result": f"done:{step.get('action')}"}

    async def _test() -> None:
        res = await run_goal_loop(
            "Verify loop",
            [{"agent": "file", "action": "list_files"}, {"agent": "mac", "action": "system_status"}],
            _mock_exec,
        )
        assert res["status"] == "completed" and res["completed_steps"] == 2
        assert len(res["step_logs"]) == 2
        # Approval halts loop cleanly
        async def _approval_exec(step: dict[str, Any]) -> dict[str, Any]:
            return {"agent": "File Agent", "status": "needs_approval", "result": "waiting"}

        res2 = await run_goal_loop(
            "Needs approval",
            [{"agent": "file", "action": "delete_file"}, {"agent": "mac", "action": "system_status"}],
            _approval_exec,
        )
        assert res2["status"] == "needs_approval" and len(res2["step_logs"]) == 1
        print("All goal_loop_agent self-tests passed.")

    asyncio.run(_test())
