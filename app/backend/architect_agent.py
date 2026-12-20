"""Architect & Skill Learner Agent for JARVIS Local Assistant (Python 3.9+).

Builds project/automation architecture frames, scaffolds starter code in any
programming language inside JARVIS AI/workspace, learns & persists declarative
custom skills in learned_skills.json (loaded by skills_registry), and runs
read-only system/toolchain readiness checks with update proposals.

Safety boundary: never silently modifies core JARVIS source files, never runs
shell=True, and never executes downloaded binaries.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import asyncio
import datetime
import json
import re
import shutil
from pathlib import Path
from typing import Any, Awaitable, Callable

import httpx

import skills_registry

APP_DIR = WORKSPACE_DIR
ARCH_DIR = APP_DIR / "architectures"
SCAFFOLD_DIR = APP_DIR / "scaffolds"

TOOLCHAINS = [
    ("python3", "Python"),
    ("node", "Node.js"),
    ("npm", "npm"),
    ("git", "Git"),
    ("go", "Go"),
    ("rustc", "Rust"),
    ("cargo", "Cargo"),
    ("javac", "Java"),
    ("gcc", "C/C++ (gcc)"),
    ("clang", "C/C++ (clang)"),
    ("swift", "Swift"),
    ("ruby", "Ruby"),
    ("php", "PHP"),
    ("docker", "Docker"),
]


def _slug(text: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "_", (text or "project").lower()).strip("_")
    return (cleaned[:48] or "project")


def _safe_filename(name: str, default_ext: str = ".txt") -> str:
    base = Path(name or "generated").name
    clean = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("._") or "generated"
    if "." not in clean:
        clean = f"{clean}{default_ext}"
    return clean[:100]


def _lang_extension(language: str) -> str:
    mapping = {
        "python": ".py",
        "py": ".py",
        "javascript": ".js",
        "js": ".js",
        "typescript": ".ts",
        "ts": ".ts",
        "rust": ".rs",
        "go": ".go",
        "golang": ".go",
        "java": ".java",
        "c": ".c",
        "cpp": ".cpp",
        "c++": ".cpp",
        "swift": ".swift",
        "kotlin": ".kt",
        "ruby": ".rb",
        "php": ".php",
        "sql": ".sql",
        "html": ".html",
        "css": ".css",
        "bash": ".sh",
        "shell": ".sh",
        "json": ".json",
        "yaml": ".yaml",
    }
    return mapping.get((language or "").strip().lower(), ".txt")


def _check_toolchains() -> dict[str, Any]:
    installed: list[dict[str, str]] = []
    missing: list[str] = []
    for cmd, label in TOOLCHAINS:
        found = shutil.which(cmd)
        if found:
            installed.append({"language": label, "binary": cmd, "path": found})
        else:
            missing.append(label)
    return {
        "installed_count": len(installed),
        "installed": installed,
        "missing": missing,
    }


def _fallback_architecture(topic: str, language: str) -> str:
    lang = language or "Python"
    return (
        f"# Architecture Frame: {topic}\n\n"
        f"- **Primary Language:** {lang}\n"
        f"- **Generated:** {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n"
        "## 1. Layers\n"
        "1. **Interface Layer**: CLI / REST / Desktop UI accepting validated commands.\n"
        "2. **Orchestration Layer**: Sync coordinator distributing parallel work with shared skills.\n"
        "3. **Agent / Service Layer**: Focused, least-privilege workers for each domain task.\n"
        "4. **Persistence Layer**: Local JSON/SQLite store with audit logging and safe rollback.\n\n"
        "## 2. Automation & Quality Loop\n"
        "- Input validation -> Parallel execution -> Result verification -> Saved artifact / summary.\n\n"
        "## 3. Recommended Next Step\n"
        f"- Run `architect / code_scaffold` with language `{lang}` to create starter code inside `JARVIS AI/workspace/scaffolds/`.\n"
    )


async def _ask_ollama(system: str, user: str, *, ollama_url: str, model: str, json_mode: bool = False) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "stream": False,
        "options": {"temperature": 0.2, "num_ctx": 4096, "num_predict": 1400},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    if json_mode:
        payload["format"] = "json"
    async with httpx.AsyncClient(timeout=90.0) as client:
        resp = await client.post(ollama_url, json=payload)
        resp.raise_for_status()
        return str(resp.json().get("message", {}).get("content", "") or "").strip()


async def build_architecture_frame(
    topic: str,
    language: str = "Python",
    *,
    ollama_url: str = "",
    model: str = "qwen2.5-coder:7b",
) -> dict[str, Any]:
    """Generate and save a project/automation architecture blueprint in JARVIS AI/workspace/architectures/."""
    ARCH_DIR.mkdir(parents=True, exist_ok=True)
    clean_topic = (topic or "Modular Automation System").strip()[:200]
    clean_lang = (language or "Python").strip()[:40]

    markdown = ""
    source = "template"
    if ollama_url:
        try:
            markdown = await _ask_ollama(
                system=(
                    "You are JARVIS Architect Agent. Produce a crisp, practical Markdown architecture frame "
                    "with: Overview, Component Diagram (bulleted layers), Folder Layout, Data Flow, "
                    "Agent/Skill Assignments, and Testing/Security Checklist. Keep it directly buildable."
                ),
                user=f"Design an architecture frame for: {clean_topic}\nPrimary language: {clean_lang}",
                ollama_url=ollama_url,
                model=model,
                json_mode=False,
            )
            if markdown:
                source = "ollama"
        except Exception:
            markdown = ""

    if not markdown:
        markdown = _fallback_architecture(clean_topic, clean_lang)

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    target = (ARCH_DIR / f"{_slug(clean_topic)}_{ts}.md").resolve()
    target.write_text(markdown, encoding="utf-8")
    return {
        "topic": clean_topic,
        "language": clean_lang,
        "source": source,
        "path": str(target),
        "preview": markdown[:1800],
    }


async def learn_and_register_skill(
    *,
    skill_name: str,
    description: str = "",
    keywords: list[str] | None = None,
    agent: str = "developer",
    url: str = "",
    browse_fn: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]] | None = None,
    ollama_url: str = "",
    model: str = "qwen2.5:7b-instruct",
) -> dict[str, Any]:
    """Learn a declarative skill (optionally from a public HTTPS doc URL) and save it to JARVIS."""
    clean_name = (skill_name or "").strip()[:80]
    if not clean_name:
        raise ValueError("Provide a skill name or topic to learn.")

    doc_excerpt = ""
    browsed_url = ""
    if url and browse_fn is not None:
        try:
            res = await browse_fn({"url": url})
            if isinstance(res, dict) and res.get("status") == "completed":
                inner = res.get("result") or {}
                if isinstance(inner, dict):
                    doc_excerpt = str(inner.get("content") or "")[:3000]
                    browsed_url = str(inner.get("url") or url)
        except Exception:
            pass

    final_desc = (description or "").strip()
    final_kws = [str(k).strip().lower() for k in (keywords or []) if str(k).strip()]
    final_agent = (agent or "developer").strip().lower()

    if ollama_url and (not final_desc or not final_kws):
        try:
            raw = await _ask_ollama(
                system=(
                    "You are JARVIS Skill Learner. Return ONLY JSON for a declarative skill:\n"
                    '{"label": "Short Name", "description": "1-2 sentence skill description", '
                    '"agent": "developer|research|browser|document|file|remote|architect|swarm", '
                    '"keywords": ["kw1", "kw2", "kw3"], "notes": "key patterns learned"}'
                ),
                user=(
                    f"Skill topic: {clean_name}\n"
                    f"User description: {final_desc}\n"
                    f"Reference docs excerpt:\n{doc_excerpt[:2000]}"
                ),
                ollama_url=ollama_url,
                model=model,
                json_mode=True,
            )
            if raw.startswith("```"):
                raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                final_desc = final_desc or str(parsed.get("description") or "").strip()
                if not final_kws and isinstance(parsed.get("keywords"), list):
                    final_kws = [str(k).strip().lower() for k in parsed["keywords"] if str(k).strip()][:8]
                cand_agent = str(parsed.get("agent") or "").strip().lower()
                if cand_agent in {"developer", "research", "browser", "document", "file", "remote", "architect", "swarm"}:
                    final_agent = cand_agent
        except Exception:
            pass

    skill_id = _slug(clean_name)
    if not final_desc:
        final_desc = f"Learned custom skill for {clean_name}."
    if not final_kws:
        final_kws = [w for w in clean_name.lower().split() if len(w) >= 2][:6] or [skill_id]

    record = skills_registry.register_learned_skill(
        {
            "id": skill_id,
            "label": clean_name[:40],
            "agent": final_agent,
            "description": final_desc[:400],
            "keywords": final_kws[:10],
            "context_access": ["filename", "content", "prompt", "query", "url", "topic", "language"],
            "can_delegate_to": ["developer", "research", "document", "file"],
            "source_url": browsed_url or None,
        }
    )
    return {
        "learned_skill": record,
        "source_url": browsed_url or None,
        "persisted_to": str(skills_registry.LEARNED_SKILLS_PATH),
    }


async def generate_code_scaffold(
    *,
    filename: str,
    language: str,
    prompt: str,
    content: str = "",
    ollama_url: str = "",
    model: str = "qwen2.5-coder:7b",
) -> dict[str, Any]:
    """Generate starter code in any language inside JARVIS AI/workspace/scaffolds/."""
    SCAFFOLD_DIR.mkdir(parents=True, exist_ok=True)
    ext = _lang_extension(language)
    safe_name = _safe_filename(filename or f"{_slug(prompt)}{ext}", default_ext=ext)
    code = (content or "").strip()
    source = "provided"

    if not code and ollama_url:
        try:
            code = await _ask_ollama(
                system=(
                    f"You are an expert polyglot software engineer. Write clean, idiomatic {language or 'Python'} "
                    "code for the user's request. Output ONLY the code (no markdown fences)."
                ),
                user=prompt.strip() or f"Create a starter {language} program.",
                ollama_url=ollama_url,
                model=model,
                json_mode=False,
            )
            code = re.sub(r"^```[a-zA-Z0-9_-]*\s*|\s*```$", "", code).strip()
            source = "ollama"
        except Exception:
            code = ""

    if not code:
        code = f"// Starter {language or 'code'} scaffold created by JARVIS Architect Agent\n// Goal: {prompt}\n"
        source = "template"

    target = (SCAFFOLD_DIR / safe_name).resolve()
    if SCAFFOLD_DIR.resolve() not in target.parents:
        raise ValueError("Invalid scaffold filename.")
    target.write_text(code + "\n", encoding="utf-8")
    return {
        "filename": safe_name,
        "language": language or ext.lstrip("."),
        "source": source,
        "path": str(target),
        "bytes": target.stat().st_size,
        "preview": code[:1600],
    }


async def run_architect_agent(
    task: dict[str, Any],
    *,
    ollama_url: str = "",
    planner_model: str = "qwen2.5:7b-instruct",
    coding_model: str = "qwen2.5-coder:7b",
    browse_fn: Callable[[dict[str, Any]], Awaitable[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """Dispatch Architect & Skill Learner actions safely."""
    action = str(task.get("action") or "build_architecture").strip().lower()

    if action in {"build_architecture", "architecture", "design", "frame"}:
        topic = str(task.get("topic") or task.get("goal") or task.get("prompt") or "").strip()
        language = str(task.get("language") or "Python").strip()
        if not topic:
            return {
                "agent": "Architect & Learner",
                "status": "rejected",
                "result": "Provide a `topic` or `goal` to build an architecture frame.",
            }
        res = await build_architecture_frame(topic, language, ollama_url=ollama_url, model=coding_model)
        return {"agent": "Architect & Learner", "status": "completed", "result": res}

    if action in {"learn_skill", "learn", "update_skills", "add_skill"}:
        skill_name = str(task.get("skill_name") or task.get("name") or task.get("topic") or "").strip()
        if not skill_name:
            return {
                "agent": "Architect & Learner",
                "status": "rejected",
                "result": "Provide a `skill_name` or `topic` to learn.",
            }
        try:
            res = await learn_and_register_skill(
                skill_name=skill_name,
                description=str(task.get("description") or ""),
                keywords=task.get("keywords") if isinstance(task.get("keywords"), list) else None,
                agent=str(task.get("target_agent") or "developer"),
                url=str(task.get("url") or "").strip(),
                browse_fn=browse_fn,
                ollama_url=ollama_url,
                model=planner_model,
            )
            return {"agent": "Architect & Learner", "status": "completed", "result": res}
        except ValueError as exc:
            return {"agent": "Architect & Learner", "status": "rejected", "result": str(exc)}

    if action in {"list_learned_skills", "list_skills", "learned_skills"}:
        items = skills_registry.list_learned_skills()
        return {
            "agent": "Architect & Learner",
            "status": "completed",
            "result": {"count": len(items), "learned_skills": items},
        }

    if action in {"remove_learned_skill", "forget_skill", "delete_skill"}:
        sid = str(task.get("skill_id") or task.get("id") or "").strip().lower()
        removed = skills_registry.unregister_learned_skill(sid)
        return {
            "agent": "Architect & Learner",
            "status": "completed" if removed else "failed",
            "result": {"removed": sid, "ok": removed},
        }

    if action in {"code_scaffold", "scaffold", "generate_code", "code"}:
        prompt = str(task.get("prompt") or task.get("goal") or "").strip()
        language = str(task.get("language") or "python").strip()
        filename = str(task.get("filename") or "").strip()
        content = str(task.get("content") or "")
        if not prompt and not content:
            return {
                "agent": "Architect & Learner",
                "status": "rejected",
                "result": "Provide a `prompt` or `content` for code_scaffold.",
            }
        try:
            res = await generate_code_scaffold(
                filename=filename,
                language=language,
                prompt=prompt,
                content=content,
                ollama_url=ollama_url,
                model=coding_model,
            )
            return {"agent": "Architect & Learner", "status": "completed", "result": res}
        except ValueError as exc:
            return {"agent": "Architect & Learner", "status": "rejected", "result": str(exc)}

    if action in {"system_update_check", "update_check", "check_updates", "toolchains"}:
        tc = await asyncio.to_thread(_check_toolchains)
        learned = skills_registry.list_learned_skills()
        return {
            "agent": "Architect & Learner",
            "status": "completed",
            "result": {
                "mode": "read_only_proposal",
                "message": "Read-only check completed. Core JARVIS source files and system packages are never modified automatically.",
                "toolchains": tc,
                "learned_skills_count": len(learned),
                "total_skills_count": len(skills_registry.list_skills()),
                "recommendations": [
                    f"Install {name} manually if you need to compile/run {name} projects."
                    for name in tc["missing"][:5]
                ],
            },
        }

    return {
        "agent": "Architect & Learner",
        "status": "rejected",
        "result": f"Unsupported architect action: {action}",
    }


if __name__ == "__main__":
    async def _test() -> None:
        arch = await run_architect_agent({"action": "build_architecture", "topic": "Test Sync API", "language": "Rust"})
        assert arch["status"] == "completed" and arch["result"]["path"].endswith(".md")

        learned = await run_architect_agent({
            "action": "learn_skill",
            "skill_name": "SelfTest Rust",
            "description": "Write idiomatic Rust async services.",
            "keywords": ["rust", "tokio"],
        })
        assert learned["status"] == "completed"
        assert skills_registry.get_skill("selftest_rust") is not None

        removed = await run_architect_agent({"action": "remove_learned_skill", "skill_id": "selftest_rust"})
        assert removed["status"] == "completed" and removed["result"]["ok"] is True

        check = await run_architect_agent({"action": "system_update_check"})
        assert check["status"] == "completed" and check["result"]["mode"] == "read_only_proposal"

        # Clean up test architecture file
        Path(arch["result"]["path"]).unlink(missing_ok=True)
        print("All architect_agent self-tests passed.")

    asyncio.run(_test())
