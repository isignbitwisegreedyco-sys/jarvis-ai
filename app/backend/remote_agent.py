"""Goal-Driven Parallel AI Remote Agent for JARVIS Local Assistant (Python 3.9+).

Understands a task from the command box, decomposes it into an ordered task
procedure with optional parallel groups, and executes each step/batch through
JARVIS's existing allowlisted agents (respecting cancellation and safety limits).

Also provides safe web-task understanding:
- browse / search -> scan & extract readable text and form fields
- find answer / solve problem via research + synthesis
- map answers to input / textarea / select fields as an approval-ready fill/submit plan
  (external form submission is ALWAYS gated behind explicit user approval)
"""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any, Callable

import httpx

MAX_PROCEDURE_STEPS = 8

ALLOWED_DELEGATED_AGENTS = {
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
}

_FIELD_TAG_RE = re.compile(
    r"<(?P<tag>input|textarea|select)(?P<attrs>[^>]*)>",
    re.IGNORECASE,
)
_ATTR_RE = re.compile(r'([a-zA-Z_:][a-zA-Z0-9_.:-]*)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'>]+))')
_OPTION_RE = re.compile(r"<option[^>]*>(.*?)</option>", re.IGNORECASE | re.DOTALL)
_LABEL_RE = re.compile(r'<label[^>]*for=["\']([^"\']+)["\'][^>]*>(.*?)</label>', re.IGNORECASE | re.DOTALL)
_TAG_STRIP_RE = re.compile(r"<[^>]+>")


def _strip_html(text: str) -> str:
    return re.sub(r"\s+", " ", _TAG_STRIP_RE.sub(" ", text or "")).strip()


def extract_text_fields(html_or_text: str) -> dict[str, Any]:
    """Scan HTML or plain text to extract readable text and form fields (input, textarea, select)."""
    raw = str(html_or_text or "")
    labels: dict[str, str] = {}
    for m in _LABEL_RE.finditer(raw):
        labels[m.group(1).strip()] = _strip_html(m.group(2))

    fields: list[dict[str, Any]] = []
    for m in _FIELD_TAG_RE.finditer(raw):
        tag = m.group("tag").lower()
        attrs_raw = m.group("attrs") or ""
        attrs: dict[str, str] = {}
        for am in _ATTR_RE.finditer(attrs_raw):
            key = am.group(1).lower()
            val = am.group(2) if am.group(2) is not None else (am.group(3) if am.group(3) is not None else am.group(4))
            attrs[key] = val or ""

        field_type = attrs.get("type", "text").lower() if tag == "input" else tag
        if field_type in {"hidden", "password", "submit", "button"}:
            continue

        fid = attrs.get("id", "")
        fname = attrs.get("name", "")
        placeholder = attrs.get("placeholder", "")
        label = labels.get(fid) or attrs.get("aria-label") or placeholder or fname or fid or f"{tag}_field"

        entry: dict[str, Any] = {
            "tag": tag,
            "type": field_type,
            "id": fid,
            "name": fname,
            "label": label,
            "selector": (
                f"#{fid}" if fid else (f'{tag}[name="{fname}"]' if fname else tag)
            ),
        }

        if tag == "select":
            end_idx = raw.lower().find("</select>", m.end())
            if end_idx != -1:
                block = raw[m.end():end_idx]
                opts = [_strip_html(om.group(1)) for om in _OPTION_RE.finditer(block)]
                entry["options"] = [o for o in opts if o][:20]

        fields.append(entry)

    # Also scan plain-text questions/prompts ending with '?'
    plain_text = _strip_html(raw)
    questions = [
        q.strip()
        for q in re.findall(r"[^.!?\n]{8,180}\?", plain_text)
        if len(q.strip()) >= 8
    ][:15]

    return {
        "extracted_text": plain_text[:4000],
        "fields": fields[:30],
        "questions": questions,
    }


def build_form_fill_plan(
    fields: list[dict[str, Any]],
    answers: dict[str, str],
) -> dict[str, Any]:
    """Map researched/solved answers to extracted form fields, textareas, and selects.

    Returns an approval-ready action plan; never submits externally without confirmation.
    """
    norm_answers = {str(k).strip().lower(): str(v).strip() for k, v in (answers or {}).items()}
    actions: list[dict[str, Any]] = []
    unmatched: list[str] = []

    for f in fields or []:
        label = str(f.get("label") or f.get("name") or f.get("id") or "").strip()
        key_candidates = [
            label.lower(),
            str(f.get("name") or "").strip().lower(),
            str(f.get("id") or "").strip().lower(),
        ]
        matched_val = None
        for kc in key_candidates:
            if not kc:
                continue
            if kc in norm_answers:
                matched_val = norm_answers[kc]
                break
            for ak, av in norm_answers.items():
                if ak and (ak in kc or kc in ak):
                    matched_val = av
                    break
            if matched_val is not None:
                break

        if matched_val is not None:
            actions.append(
                {
                    "action": "select" if f.get("tag") == "select" else "fill",
                    "selector": f.get("selector") or f.get("tag") or "input",
                    "label": label,
                    "value": matched_val,
                }
            )
        else:
            unmatched.append(label or str(f.get("selector")))

    return {
        "requires_approval_to_submit": True,
        "ready_actions": actions,
        "unmatched_fields": unmatched,
        "submit_step": {
            "action": "submit",
            "status": "awaiting_user_approval",
            "note": "Review filled values before confirming submission.",
        },
    }


def _sanitize_steps(raw_steps: Any) -> list[dict[str, Any]]:
    """Validate and cap procedure steps to allowlisted agents only."""
    if not isinstance(raw_steps, list):
        return []
    clean: list[dict[str, Any]] = []
    for item in raw_steps:
        if not isinstance(item, dict):
            continue
        agent = str(item.get("agent") or "").strip().lower()
        action = str(item.get("action") or "").strip()
        if not agent or not action or agent not in ALLOWED_DELEGATED_AGENTS:
            continue
        step = dict(item)
        step["agent"] = agent
        step["action"] = action
        step["why"] = str(item.get("why") or f"Execute {agent}/{action}").strip()[:200]
        pg = item.get("parallel_group")
        if isinstance(pg, int) and pg > 0:
            step["parallel_group"] = pg
        elif isinstance(pg, str) and pg.isdigit() and int(pg) > 0:
            step["parallel_group"] = int(pg)
        else:
            step.pop("parallel_group", None)
        clean.append(step)
        if len(clean) >= MAX_PROCEDURE_STEPS:
            break
    return clean


def _group_steps(steps: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group consecutive steps sharing the same positive parallel_group."""
    batches: list[list[dict[str, Any]]] = []
    for step in steps:
        pg = step.get("parallel_group")
        if batches and pg is not None and batches[-1][0].get("parallel_group") == pg:
            batches[-1].append(step)
        else:
            batches.append([step])
    return batches


async def plan_procedure(
    goal: str,
    *,
    ollama_url: str,
    model: str = "qwen2.5:7b-instruct",
    timeout: float = 60.0,
) -> list[dict[str, Any]]:
    """Ask the local model to decompose a command-box goal into ordered/parallel steps."""
    system = (
        "You are JARVIS Ultra-Skilled Remote Agent, an expert multi-agent planner.\n"
        "You know how to complete web research, problem-solving, and query-filling tasks end to end:\n"
        "1. Search / Browse (research/search or browser/browse_url, multi_browse)\n"
        "2. Scan & Extract readable text, questions, and form fields\n"
        "3. Solve & Synthesize grounded answers from verified sources (synthesis/synthesize)\n"
        "4. Save drafted answers/form-fill plans in workspace (file/create_note or document/create) for user review before submitting externally.\n\n"
        "Convert the user's command-box goal into an ordered JSON list of 1 to 8 concrete steps "
        "using ONLY these agents and actions:\n"
        "- file: list_files, create_note (filename, content), read_file (filename)\n"
        "- document: create (filename, title, content), read (filename), validate (filename)\n"
        "- research: search (query)\n"
        "- browser: browse_url (url), multi_browse (urls — list of up to 5 public HTTPS URLs)\n"
        "- synthesis: synthesize (query, sources)\n"
        "- developer: list_code_files, inspect_file (filename), syntax_check (filename), "
        "create_file (filename, content), generate_code (filename, prompt), explain_code (filename, prompt), "
        "run_python (filename — .py in workspace), open_in_vscode (filename optional)\n"
        "- mac: system_status, open_app (app), open_url (url, browser), open_file (filename), open_in_vscode (filename optional)\n"
        "- task: create (title, priority, due_date, notes), list, complete (task_id)\n"
        "- memory: remember (category, key, value), list, search (query)\n"
        "- automation: create (name, command, cadence), list\n"
        "- voice: speak (text), stop\n\n"
        "When two or more independent steps can run simultaneously (e.g., research + system_status, "
        "or browsing multiple sites and checking workspace files), assign them the SAME positive integer "
        '"parallel_group" (e.g., 1) so JARVIS runs them concurrently across free agents.\n'
        "Return ONLY valid JSON with this exact schema:\n"
        '{"steps": [{"agent": "...", "action": "...", "why": "short reason", "parallel_group": 1, ...required fields}]}\n'
        "Never invent fake filenames, URLs, credentials, or shell commands."
    )
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            ollama_url,
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 1000},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": f"Task goal: {goal.strip()}"},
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

    return _sanitize_steps(parsed.get("steps") if isinstance(parsed, dict) else [])


def _compact_result(val: Any) -> Any:
    if isinstance(val, str):
        return val[:600]
    if isinstance(val, dict):
        return {k: (v[:400] if isinstance(v, str) else v) for k, v in list(val.items())[:8]}
    return val


async def run_remote_agent(
    task: dict[str, Any],
    dispatch_fn: Any = None,
    *,
    ollama_url: str = "",
    model: str = "qwen2.5:7b-instruct",
    cancel_check: Callable[[], bool] | None = None,
    on_step: Callable[[int, int], None] | None = None,
) -> dict[str, Any]:
    """Plan and/or execute an ordered + parallel task procedure via JARVIS agents."""
    action = str(task.get("action") or "execute").strip().lower()
    goal = str(task.get("goal") or task.get("command") or task.get("prompt") or "").strip()

    # Direct helper actions for scanning text/fields & building approval-gated form fill plans
    if action in {"extract_fields", "scan_text"}:
        content = str(task.get("html") or task.get("text") or task.get("content") or "")
        if not content:
            return {
                "agent": "Remote Agent",
                "status": "rejected",
                "result": "Provide `html`, `text`, or `content` to scan and extract fields.",
            }
        return {
            "agent": "Remote Agent",
            "status": "completed",
            "result": extract_text_fields(content),
        }

    if action in {"prepare_form_fill", "fill_form_plan"}:
        fields = task.get("fields")
        if not isinstance(fields, list):
            scanned = extract_text_fields(str(task.get("html") or task.get("content") or ""))
            fields = scanned["fields"]
        answers = task.get("answers") if isinstance(task.get("answers"), dict) else {}
        return {
            "agent": "Remote Agent",
            "status": "needs_approval",
            "result": build_form_fill_plan(fields, answers),
        }

    explicit_steps = _sanitize_steps(task.get("steps"))

    if not goal and not explicit_steps:
        return {
            "agent": "Remote Agent",
            "status": "rejected",
            "result": "Provide a task `goal` or a list of `steps` for the Remote Agent.",
        }

    if explicit_steps:
        steps = explicit_steps
    elif ollama_url:
        try:
            steps = await plan_procedure(goal, ollama_url=ollama_url, model=model)
        except Exception as exc:
            return {
                "agent": "Remote Agent",
                "status": "failed",
                "result": f"Could not plan task procedure: {str(exc)[:240]}",
            }
    else:
        return {
            "agent": "Remote Agent",
            "status": "rejected",
            "result": "Remote Agent planner endpoint is not configured.",
        }

    if not steps:
        return {
            "agent": "Remote Agent",
            "status": "failed",
            "result": "Remote Agent could not generate valid allowlisted procedure steps for that command.",
        }

    if action in {"plan", "preview"}:
        return {
            "agent": "Remote Agent",
            "status": "completed",
            "result": {
                "goal": goal,
                "total_steps": len(steps),
                "steps": steps,
            },
        }

    if dispatch_fn is None:
        return {
            "agent": "Remote Agent",
            "status": "rejected",
            "result": "Remote Agent dispatcher is unavailable.",
        }

    batches = _group_steps(steps)
    procedure_log: list[dict[str, Any]] = []
    completed_steps = 0
    failed = False
    cancelled = False
    step_counter = 0

    for batch in batches:
        if cancel_check and cancel_check():
            cancelled = True
            break

        batch_start = step_counter + 1
        step_counter += len(batch)
        if on_step:
            on_step(step_counter, len(steps))

        payloads = [{k: v for k, v in s.items() if k not in {"why", "parallel_group"}} for s in batch]
        if len(batch) == 1:
            results = [await dispatch_fn(payloads[0])]
        else:
            results = list(await asyncio.gather(*(dispatch_fn(p) for p in payloads)))

        for offset, (step, res) in enumerate(zip(batch, results)):
            step_status = str(res.get("status") or "unknown").lower() if isinstance(res, dict) else "failed"
            entry: dict[str, Any] = {
                "step": batch_start + offset,
                "agent": step["agent"],
                "action": step["action"],
                "why": step["why"],
                "status": step_status,
                "result": _compact_result(res.get("result") if isinstance(res, dict) else res),
            }
            if len(batch) > 1 and step.get("parallel_group") is not None:
                entry["parallel_group"] = step["parallel_group"]
            procedure_log.append(entry)

            if step_status in {"completed", "ok", "speaking", "stopped"}:
                completed_steps += 1
            elif step_status in {"failed", "rejected"}:
                failed = True

        if failed:
            break

    if cancelled:
        overall = "cancelled"
    elif failed and completed_steps == 0:
        overall = "failed"
    elif failed:
        overall = "partial"
    else:
        overall = "completed"

    return {
        "agent": "Remote Agent",
        "status": overall,
        "result": {
            "goal": goal or "Explicit procedure",
            "total_steps": len(steps),
            "completed_steps": completed_steps,
            "parallel_batches": sum(1 for b in batches if len(b) > 1),
            "procedure_log": procedure_log,
        },
    }


if __name__ == "__main__":
    async def _mock_dispatch(step: dict[str, Any]) -> dict[str, Any]:
        await asyncio.sleep(0.01)
        return {"agent": step["agent"], "status": "completed", "result": f"ran {step['action']}"}

    async def _test() -> None:
        sanitized = _sanitize_steps([
            {"agent": "shell", "action": "rm"},
            {"agent": "file", "action": "list_files", "why": "Inspect", "parallel_group": 1},
            {"agent": "mac", "action": "system_status", "why": "Status", "parallel_group": 1},
            {"agent": "task", "action": "list", "why": "Tasks"},
        ])
        assert len(sanitized) == 3
        assert len(_group_steps(sanitized)) == 2

        res = await run_remote_agent(
            {
                "action": "execute",
                "goal": "Parallel check",
                "steps": sanitized,
            },
            _mock_dispatch,
        )
        assert res["status"] == "completed"
        assert res["result"]["completed_steps"] == 3
        assert res["result"]["parallel_batches"] == 1

        res_cancel = await run_remote_agent(
            {"action": "execute", "steps": [{"agent": "file", "action": "list_files"}]},
            _mock_dispatch,
            cancel_check=lambda: True,
        )
        assert res_cancel["status"] == "cancelled"
        assert res_cancel["result"]["completed_steps"] == 0

        # Form scan / answer mapping self-tests
        sample_html = (
            '<label for="q1">What is your name?</label>'
            '<input id="q1" name="full_name" type="text">'
            '<textarea name="summary" placeholder="Short summary"></textarea>'
            '<select name="role"><option>React Developer</option><option>Backend</option></select>'
        )
        scanned = extract_text_fields(sample_html)
        assert len(scanned["fields"]) == 3
        assert scanned["fields"][2]["options"] == ["React Developer", "Backend"]
        plan = build_form_fill_plan(scanned["fields"], {"name": "Ankush", "role": "React Developer"})
        assert plan["requires_approval_to_submit"] is True
        assert len(plan["ready_actions"]) == 2
        assert plan["submit_step"]["status"] == "awaiting_user_approval"
        print("All remote_agent self-tests passed.")

    asyncio.run(_test())
