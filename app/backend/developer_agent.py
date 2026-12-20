"""Workspace-scoped Developer Agent for JARVIS Local Assistant (Python 3.9+)."""

from __future__ import annotations
from paths import WORKSPACE_DIR

import json
import py_compile
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import httpx

OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_CODING_MODEL = "qwen2.5-coder:7b"

WORKSPACE = WORKSPACE_DIR
ALLOWED_CODE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".json",
    ".html", ".css", ".md", ".txt", ".sh", ".yaml", ".yml",
}


def safe_code_path(filename: str) -> Path:
    if not isinstance(filename, str) or len(filename) > 150:
        raise ValueError("Invalid filename.")
    name = Path(filename).name
    if not name or name in {".", ".."} or name != filename or not re.fullmatch(r"[\w .-]+", name):
        raise ValueError("Use a simple filename without folder paths.")
    target = (WORKSPACE / name).resolve()
    if WORKSPACE.resolve() not in target.parents:
        raise ValueError("Code files must stay inside JARVIS AI/workspace.")
    if target.suffix.lower() not in ALLOWED_CODE_EXTENSIONS:
        raise ValueError(f"Unsupported code extension: {target.suffix}")
    return target


def check_syntax(path: Path) -> dict[str, Any]:
    ext = path.suffix.lower()
    if ext == ".py":
        try:
            py_compile.compile(str(path), doraise=True)
            return {"valid": True, "checker": "py_compile", "message": "Python syntax OK."}
        except py_compile.PyCompileError as exc:
            return {"valid": False, "checker": "py_compile", "message": str(exc.msg)}

    if ext == ".json":
        try:
            json.loads(path.read_text(encoding="utf-8"))
            return {"valid": True, "checker": "json.loads", "message": "JSON syntax OK."}
        except json.JSONDecodeError as exc:
            return {"valid": False, "checker": "json.loads", "message": str(exc)}

    node_bin = shutil.which("node") or next((p for p in ("/opt/homebrew/bin/node", "/usr/local/bin/node") if Path(p).is_file()), None)
    if ext in {".js", ".cjs", ".mjs"} and node_bin:
        try:
            proc = subprocess.run(
                [node_bin, "--check", str(path)],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0:
                return {"valid": True, "checker": "node --check", "message": "JavaScript syntax OK."}
            return {"valid": False, "checker": "node --check", "message": (proc.stderr or proc.stdout).strip()[:400]}
        except Exception as exc:
            return {"valid": False, "checker": "node --check", "message": str(exc)[:300]}

    return {"valid": True, "checker": "extension", "message": f"Readable {ext} file (no parser check configured)."}


def _strip_code_fences(text: str) -> str:
    stripped = (text or "").strip()
    m = re.match(r"^```[a-zA-Z0-9_-]*\s*\n(.*?)\n```$", stripped, flags=re.DOTALL)
    if m:
        return m.group(1).strip() + "\n"
    return stripped + ("\n" if stripped else "")


async def _ask_coding_model(
    system_prompt: str,
    user_prompt: str,
    model: str = DEFAULT_CODING_MODEL,
    timeout: float = 90.0,
) -> str:
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            OLLAMA_CHAT_URL,
            json={
                "model": model,
                "stream": False,
                "keep_alive": "30m",
                "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 1500},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        resp.raise_for_status()
        return str(resp.json().get("message", {}).get("content", "")).strip()


async def run_developer_agent(task: dict[str, Any]) -> dict[str, Any]:
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    action = str(task.get("action") or "list_code_files").strip().lower()

    if action in {"list", "list_code_files"}:
        files = sorted(
            p.name for p in WORKSPACE.iterdir()
            if p.is_file() and p.suffix.lower() in ALLOWED_CODE_EXTENSIONS
        )
        return {
            "agent": "Developer Agent",
            "status": "completed",
            "result": {"count": len(files), "files": files},
        }

    if action in {"search", "search_code", "grep"}:
        term = str(task.get("query") or task.get("pattern") or "").strip().lower()
        if not term:
            return {"agent": "Developer Agent", "status": "rejected", "result": "query is required for search_code."}
        matches: list[dict[str, Any]] = []
        for p in sorted(WORKSPACE.iterdir()):
            if not p.is_file() or p.suffix.lower() not in ALLOWED_CODE_EXTENSIONS:
                continue
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            for idx, line in enumerate(text.splitlines(), start=1):
                if term in line.lower():
                    matches.append({"filename": p.name, "line": idx, "snippet": line.strip()[:200]})
                    if len(matches) >= 50:
                        break
            if len(matches) >= 50:
                break
        return {
            "agent": "Developer Agent",
            "status": "completed",
            "result": {"query": term, "count": len(matches), "matches": matches},
        }

    if action in {"open_in_vscode", "vscode"}:
        from mac_agent import open_in_vscode

        filename = str(task.get("filename") or "").strip()
        res = open_in_vscode(filename)
        return {"agent": "Developer Agent", "status": res["status"], "result": res["message"]}

    filename = str(task.get("filename") or "").strip()
    if not filename:
        return {"agent": "Developer Agent", "status": "rejected", "result": "A filename is required."}

    try:
        target = safe_code_path(filename)
    except ValueError as exc:
        return {"agent": "Developer Agent", "status": "rejected", "result": str(exc)}

    if action in {"run", "run_python", "execute"}:
        if target.suffix.lower() != ".py":
            return {"agent": "Developer Agent", "status": "rejected", "result": "Only .py files inside JARVIS AI/workspace can be executed."}
        if not target.is_file():
            return {"agent": "Developer Agent", "status": "failed", "result": f"File not found: {filename}"}
        try:
            proc = subprocess.run(
                [sys.executable, str(target)],
                cwd=str(WORKSPACE),
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
            )
            status = "completed" if proc.returncode == 0 else "failed"
            return {
                "agent": "Developer Agent",
                "status": status,
                "result": {
                    "filename": filename,
                    "returncode": proc.returncode,
                    "stdout": (proc.stdout or "")[:4000],
                    "stderr": (proc.stderr or "")[:4000],
                },
            }
        except subprocess.TimeoutExpired:
            return {"agent": "Developer Agent", "status": "failed", "result": f"Execution of {filename} timed out after 15s."}
        except Exception as exc:
            return {"agent": "Developer Agent", "status": "failed", "result": f"Execution error: {str(exc)[:300]}"}

    if action in {"inspect", "inspect_file", "read"}:
        if not target.is_file():
            return {"agent": "Developer Agent", "status": "failed", "result": f"File not found: {filename}"}
        content = target.read_text(encoding="utf-8", errors="replace")
        return {
            "agent": "Developer Agent",
            "status": "completed",
            "result": {
                "filename": filename,
                "lines": len(content.splitlines()),
                "size_bytes": target.stat().st_size,
                "syntax": check_syntax(target),
                "content": content[:20000],
            },
        }

    if action in {"syntax_check", "check", "validate"}:
        if not target.is_file():
            return {"agent": "Developer Agent", "status": "failed", "result": f"File not found: {filename}"}
        return {
            "agent": "Developer Agent",
            "status": "completed",
            "result": {"filename": filename, **check_syntax(target)},
        }

    if action in {"create", "create_file", "write"}:
        content = task.get("content", "")
        if not isinstance(content, str) or len(content) > 200000:
            return {"agent": "Developer Agent", "status": "rejected", "result": "Invalid or oversized content."}
        if target.exists():
            return {
                "agent": "Developer Agent",
                "status": "needs_approval",
                "result": f"{filename} already exists. No changes made.",
            }
        target.write_text(content, encoding="utf-8")
        return {
            "agent": "Developer Agent",
            "status": "completed",
            "result": {
                "filename": filename,
                "path": str(target),
                "size_bytes": target.stat().st_size,
                "syntax": check_syntax(target),
            },
        }

    if action in {"generate", "generate_code", "write_code"}:
        prompt = str(task.get("prompt") or task.get("description") or task.get("content") or "").strip()
        if not prompt:
            return {"agent": "Developer Agent", "status": "rejected", "result": "prompt/description is required."}
        if target.exists():
            return {
                "agent": "Developer Agent",
                "status": "needs_approval",
                "result": f"{filename} already exists. No changes made.",
            }
        coding_model = str(task.get("coding_model") or DEFAULT_CODING_MODEL).strip()
        try:
            raw_code = await _ask_coding_model(
                "You are an expert software engineer. Return ONLY clean, runnable source code with no markdown fences and no explanation.",
                f"Write the file `{filename}` fulfilling this specification:\n{prompt}",
                model=coding_model,
            )
            code = _strip_code_fences(raw_code)
            target.write_text(code, encoding="utf-8")
            return {
                "agent": "Developer Agent",
                "status": "completed",
                "result": {
                    "filename": filename,
                    "path": str(target),
                    "model_used": coding_model,
                    "size_bytes": target.stat().st_size,
                    "syntax": check_syntax(target),
                    "preview": code[:1200],
                },
            }
        except Exception as exc:
            return {"agent": "Developer Agent", "status": "failed", "result": f"Code generation error: {str(exc)[:300]}"}

    if action in {"explain", "explain_code", "review"}:
        if not target.is_file():
            return {"agent": "Developer Agent", "status": "failed", "result": f"File not found: {filename}"}
        coding_model = str(task.get("coding_model") or DEFAULT_CODING_MODEL).strip()
        content = target.read_text(encoding="utf-8", errors="replace")[:12000]
        question = str(task.get("prompt") or "Explain what this code does, spot any bugs, and suggest improvements.").strip()
        try:
            explanation = await _ask_coding_model(
                "You are a senior code reviewer. Be concise, accurate, and actionable.",
                f"File: {filename}\n\n```\n{content}\n```\n\nTask: {question}",
                model=coding_model,
            )
            return {
                "agent": "Developer Agent",
                "status": "completed",
                "result": {
                    "filename": filename,
                    "model_used": coding_model,
                    "syntax": check_syntax(target),
                    "analysis": explanation,
                },
            }
        except Exception as exc:
            return {"agent": "Developer Agent", "status": "failed", "result": f"Code review error: {str(exc)[:300]}"}

    return {"agent": "Developer Agent", "status": "rejected", "result": f"Unsupported developer action: {action}"}


if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory(prefix="jarvis_dev_test_") as tmp_dir:
        good_py = Path(tmp_dir) / "ok.py"
        bad_py = Path(tmp_dir) / "bad.py"
        good_json = Path(tmp_dir) / "ok.json"
        good_py.write_text("x = 1 + 2\n", encoding="utf-8")
        bad_py.write_text("def broken(:\n", encoding="utf-8")
        good_json.write_text('{"ok": true}\n', encoding="utf-8")
        assert check_syntax(good_py)["valid"] is True
        assert check_syntax(bad_py)["valid"] is False
        assert check_syntax(good_json)["valid"] is True
        print("All developer_agent self-tests passed.")
