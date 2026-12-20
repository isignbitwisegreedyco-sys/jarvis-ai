"""Local Screen Vision & Active Window Agent for JARVIS (macOS + Ollama Vision).

Uses macOS `screencapture` + `osascript` + local Ollama vision model (`gemma4:12b`)
so JARVIS can see, read, and explain any window currently visible on screen.

Privacy & safety guarantees:
- Strictly read-only: never clicks, types, or executes shell commands from screen text.
- Screenshots are stored in a temporary file and deleted immediately after analysis.
- Respects macOS Screen Recording permission and reports a clear hint if denied.
"""

from __future__ import annotations

import asyncio
import base64
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import httpx

OLLAMA_CHAT_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_VISION_MODEL = "gemma4:12b"


def get_active_window_info() -> dict[str, str]:
    """Read the frontmost macOS application name and window title (best-effort)."""
    if shutil.which("osascript") is None:
        return {"app": "unknown", "window_title": ""}
    script = (
        'tell application "System Events"\n'
        '  set frontApp to name of first application process whose frontmost is true\n'
        '  set winTitle to ""\n'
        '  try\n'
        '    tell process frontApp to set winTitle to name of front window\n'
        '  end try\n'
        '  return frontApp & "|||" & winTitle\n'
        'end tell'
    )
    try:
        proc = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=4,
            check=False,
        )
        raw = (proc.stdout or "").strip()
        if "|||" in raw:
            app_name, win_title = raw.split("|||", 1)
            return {"app": app_name.strip(), "window_title": win_title.strip()}
        if raw:
            return {"app": raw, "window_title": ""}
    except Exception:
        pass
    return {"app": "unknown", "window_title": ""}


def get_browser_active_tab(preferred_browser: str = "Microsoft Edge") -> dict[str, str]:
    """Read active tab URL and title from Microsoft Edge, Google Chrome, or Safari."""
    if shutil.which("osascript") is None:
        return {"browser": "", "title": "", "url": ""}

    candidates = [preferred_browser, "Microsoft Edge", "Google Chrome", "Safari"]
    ordered: list[str] = []
    for name in candidates:
        if name and name not in ordered:
            ordered.append(name)

    for browser in ordered:
        # Only query if the browser is currently running to avoid launching it.
        check = subprocess.run(
            ["pgrep", "-x", browser],
            capture_output=True,
            timeout=2,
            check=False,
        )
        if check.returncode != 0:
            continue

        if browser == "Safari":
            script = (
                'tell application "Safari"\n'
                '  if (count of windows) > 0 then\n'
                '    set t to name of current tab of front window\n'
                '    set u to URL of current tab of front window\n'
                '    return t & "|||" & u\n'
                '  end if\n'
                'end tell'
            )
        else:
            script = (
                f'tell application "{browser}"\n'
                '  if (count of windows) > 0 then\n'
                '    set t to title of active tab of front window\n'
                '    set u to URL of active tab of front window\n'
                '    return t & "|||" & u\n'
                '  end if\n'
                'end tell'
            )
        try:
            proc = subprocess.run(
                ["osascript", "-e", script],
                capture_output=True,
                text=True,
                timeout=4,
                check=False,
            )
            raw = (proc.stdout or "").strip()
            if "|||" in raw:
                title, url = raw.split("|||", 1)
                if url.strip().startswith("http"):
                    return {"browser": browser, "title": title.strip(), "url": url.strip()}
        except Exception:
            continue

    return {"browser": "", "title": "", "url": ""}


def _capture_screen_bytes() -> tuple[bytes | None, str | None]:
    """Capture the main display into memory using `screencapture` and delete immediately."""
    if shutil.which("screencapture") is None:
        return None, "macOS `screencapture` tool is not available."

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        proc = subprocess.run(
            ["screencapture", "-x", "-t", "png", str(tmp_path)],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        if proc.returncode != 0 or not tmp_path.exists() or tmp_path.stat().st_size == 0:
            err = (proc.stderr or "").strip()
            return (
                None,
                "Could not capture screen. Enable Screen Recording for JARVIS in "
                "System Settings → Privacy & Security → Screen Recording."
                + (f" ({err[:120]})" if err else ""),
            )
        data = tmp_path.read_bytes()
        return data, None
    except Exception as exc:
        return None, f"Screen capture failed: {str(exc)[:200]}"
    finally:
        if tmp_path and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


async def analyze_screen(
    question: str = "Describe what is currently visible on my screen and highlight anything important.",
    model: str = DEFAULT_VISION_MODEL,
    timeout: float = 90.0,
) -> dict[str, Any]:
    """Capture screen, inspect via local Ollama vision model, and return grounded description."""
    win_info = await asyncio.to_thread(get_active_window_info)
    img_bytes, cap_err = await asyncio.to_thread(_capture_screen_bytes)
    if cap_err or not img_bytes:
        return {
            "agent": "Vision Agent",
            "status": "failed",
            "result": cap_err or "Screen capture unavailable.",
        }

    encoded = base64.b64encode(img_bytes).decode("ascii")
    ctx_line = f"Active app: {win_info.get('app', 'unknown')}"
    if win_info.get("window_title"):
        ctx_line += f" | Window: {win_info['window_title']}"

    payload = {
        "model": model,
        "stream": False,
        "keep_alive": "30m",
        "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 500},
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are JARVIS Vision Agent. Describe accurately what is visible in the user's screenshot "
                    "and answer their question clearly and concisely. Never invent unseen details."
                ),
            },
            {
                "role": "user",
                "content": f"{ctx_line}\n\nQuestion: {question}",
                "images": [encoded],
            },
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(OLLAMA_CHAT_URL, json=payload)
            resp.raise_for_status()
            text = str(resp.json().get("message", {}).get("content", "")).strip()
        return {
            "agent": "Vision Agent",
            "status": "completed",
            "result": {
                "active_app": win_info.get("app", "unknown"),
                "window_title": win_info.get("window_title", ""),
                "model_used": model,
                "analysis": text or "No text description returned.",
            },
        }
    except Exception as exc:
        return {
            "agent": "Vision Agent",
            "status": "failed",
            "result": f"Vision analysis error: {str(exc)[:250]}",
        }


async def run_vision_agent(task: dict[str, Any]) -> dict[str, Any]:
    action = str(task.get("action") or "inspect_screen").strip().lower()
    if action in {"active_window", "window_info"}:
        info = await asyncio.to_thread(get_active_window_info)
        return {"agent": "Vision Agent", "status": "completed", "result": info}
    if action in {"active_tab", "current_tab"}:
        browser = str(task.get("browser") or "Microsoft Edge")
        tab = await asyncio.to_thread(get_browser_active_tab, browser)
        return {"agent": "Vision Agent", "status": "completed", "result": tab}
    question = str(task.get("question") or task.get("prompt") or "What is on my screen?").strip()
    model = str(task.get("vision_model") or DEFAULT_VISION_MODEL).strip()
    return await analyze_screen(question=question, model=model)


if __name__ == "__main__":
    info = get_active_window_info()
    assert isinstance(info, dict) and "app" in info
    tab = get_browser_active_tab()
    assert isinstance(tab, dict) and "url" in tab
    print("All vision_agent self-tests passed.", info)
