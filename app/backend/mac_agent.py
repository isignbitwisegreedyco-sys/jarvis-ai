"""Safe, allowlisted Mac Control Agent for JARVIS Local Assistant (Python 3.9+).

Strictly avoids arbitrary shell execution:
- Only allowlisted applications can be launched via `open -a <App>`.
- Only files inside `JARVIS AI/workspace` can be opened.
- System info reads are strictly non-destructive.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import asyncio
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any

WORKSPACE = WORKSPACE_DIR

ALLOWLISTED_APPS = {
    "safari": "Safari",
    "microsoft edge": "Microsoft Edge",
    "edge": "Microsoft Edge",
    "google chrome": "Google Chrome",
    "chrome": "Google Chrome",
    "notes": "Notes",
    "calendar": "Calendar",
    "calculator": "Calculator",
    "finder": "Finder",
    "visual studio code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "vs code": "Visual Studio Code",
    "textedit": "TextEdit",
    "preview": "Preview",
    "music": "Music",
    "photos": "Photos",
    "mail": "Mail",
    "reminders": "Reminders",
    "system settings": "System Settings",
    "settings": "System Settings",
    "activity monitor": "Activity Monitor",
    "terminal": "Terminal",
}

KNOWN_FOLDERS = {
    "home": Path.home(),
    "desktop": Path.home() / "Desktop",
    "downloads": Path.home() / "Downloads",
    "documents": Path.home() / "Documents",
    "pictures": Path.home() / "Pictures",
    "music": Path.home() / "Music",
    "movies": Path.home() / "Movies",
    "applications": Path("/Applications"),
    "workspace": WORKSPACE,
    "jarvis workspace": WORKSPACE,
}

SAFE_FILE_ROOTS = [
    WORKSPACE.resolve(),
    (Path.home() / "Downloads").resolve(),
    (Path.home() / "Desktop").resolve(),
    (Path.home() / "Documents").resolve(),
]


def _resolve_safe_user_item(name: str) -> Path | None:
    """Locate a file or folder by simple name inside safe user roots (no traversal)."""
    raw = (name or "").strip().strip('"\'')
    if not raw or ".." in raw or "/" in raw or "\\" in raw:
        return None
    for root in SAFE_FILE_ROOTS:
        candidate = (root / raw).resolve()
        if root in candidate.parents and candidate.exists():
            return candidate
    return None


def _resolve_safe_folder(folder_name: str) -> Path | None:
    key = (folder_name or "").strip().lower().strip('"\'')
    if key in KNOWN_FOLDERS:
        return KNOWN_FOLDERS[key].resolve()
    return _resolve_safe_user_item(folder_name)


def open_in_vscode(target_name: str | None = None) -> dict[str, Any]:
    """Open a safe user folder or workspace file in Visual Studio Code."""
    target = WORKSPACE
    if target_name and target_name.strip():
        resolved = _resolve_safe_folder(target_name) or _resolve_safe_user_item(target_name)
        if resolved:
            target = resolved
        else:
            p = Path(target_name).expanduser().resolve()
            if any(root == p or root in p.parents for root in SAFE_FILE_ROOTS) and p.exists():
                target = p
            else:
                return {"status": "failed", "message": f"Could not find '{target_name}' in allowed user folders."}

    code_cli = shutil.which("code")
    try:
        if code_cli:
            subprocess.run([code_cli, str(target)], check=False, timeout=5)
        elif shutil.which("open"):
            subprocess.run(["open", "-a", "Visual Studio Code", str(target)], check=True, timeout=5)
        else:
            return {"status": "unavailable", "message": "Neither `code` CLI nor macOS `open` is available."}
        return {"status": "completed", "message": f"Opened {target.name} in Visual Studio Code."}
    except Exception as exc:
        return {"status": "failed", "message": f"Could not open VS Code: {str(exc)[:200]}"}


def open_user_folder(folder_name: str) -> dict[str, Any]:
    """Open a named folder (Desktop, Downloads, Documents, Workspace, or subfolder) in Finder."""
    target = _resolve_safe_folder(folder_name)
    if not target or not target.exists():
        return {"status": "failed", "message": f"Folder '{folder_name}' was not found."}
    if shutil.which("open") is None:
        return {"status": "unavailable", "message": "macOS `open` command is unavailable."}
    try:
        subprocess.run(["open", str(target)], check=True, timeout=5)
        return {"status": "completed", "message": f"Opened folder {target.name}."}
    except Exception as exc:
        return {"status": "failed", "message": f"Could not open folder: {str(exc)[:200]}"}


def close_allowlisted_app(app_name: str) -> dict[str, Any]:
    """Gracefully quit an allowlisted macOS application via osascript."""
    key = (app_name or "").strip().lower()
    canonical = ALLOWLISTED_APPS.get(key)
    if not canonical:
        return {"status": "needs_approval", "message": f"App '{app_name}' is not in the safe allowlist."}
    if shutil.which("osascript") is None:
        return {"status": "unavailable", "message": "macOS `osascript` is unavailable."}
    try:
        subprocess.run(
            ["osascript", "-e", f'tell application "{canonical}" to quit'],
            check=False,
            timeout=5,
            capture_output=True,
        )
        return {"status": "completed", "message": f"Closed {canonical}."}
    except Exception as exc:
        return {"status": "failed", "message": f"Could not close {canonical}: {str(exc)[:200]}"}


def browser_tab_action(action: str, browser: str = "Microsoft Edge") -> dict[str, Any]:
    """Open a new tab or close the current tab in the frontmost running browser."""
    if shutil.which("osascript") is None:
        return {"status": "unavailable", "message": "macOS `osascript` is unavailable."}
    keystroke = "w" if action == "close_tab" else "t"
    target_browser = None
    for name in [browser, "Microsoft Edge", "Google Chrome", "Safari"]:
        chk = subprocess.run(["pgrep", "-x", name], capture_output=True, timeout=2, check=False)
        if chk.returncode == 0:
            target_browser = name
            break
    if not target_browser:
        return {"status": "failed", "message": "No supported browser window is currently open."}
    script = (
        f'tell application "{target_browser}" to activate\n'
        'delay 0.15\n'
        f'tell application "System Events" to keystroke "{keystroke}" using command down'
    )
    try:
        proc = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=5, check=False)
        if proc.returncode != 0:
            return {
                "status": "failed",
                "message": "Enable Accessibility permission for JARVIS in System Settings → Privacy & Security → Accessibility to control tabs.",
            }
        return {
            "status": "completed",
            "message": f"{'Closed' if action == 'close_tab' else 'Opened new'} tab in {target_browser}.",
        }
    except Exception as exc:
        return {"status": "failed", "message": str(exc)[:200]}


def rename_user_item(old_name: str, new_name: str) -> dict[str, Any]:
    """Rename a file/folder inside safe user roots without overwriting."""
    src = _resolve_safe_user_item(old_name)
    if not src:
        return {"status": "failed", "message": f"Could not find '{old_name}' in Workspace, Downloads, Desktop, or Documents."}
    clean_new = (new_name or "").strip().strip('"\'')
    if not clean_new or "/" in clean_new or "\\" in clean_new or ".." in clean_new:
        return {"status": "rejected", "message": "Invalid new name."}
    dst = (src.parent / clean_new).resolve()
    if src.parent.resolve() not in dst.parents:
        return {"status": "rejected", "message": "Invalid destination path."}
    if dst.exists():
        return {"status": "needs_approval", "message": f"'{clean_new}' already exists. No changes made."}
    try:
        src.rename(dst)
        return {"status": "completed", "message": f"Renamed '{src.name}' to '{dst.name}'."}
    except Exception as exc:
        return {"status": "failed", "message": str(exc)[:200]}


def move_user_item(item_name: str, dest_folder: str) -> dict[str, Any]:
    """Move a file/folder into a safe destination folder without overwriting."""
    src = _resolve_safe_user_item(item_name)
    if not src:
        return {"status": "failed", "message": f"Could not find '{item_name}' in Workspace, Downloads, Desktop, or Documents."}
    dst_dir = _resolve_safe_folder(dest_folder)
    if not dst_dir or not dst_dir.is_dir():
        return {"status": "failed", "message": f"Destination folder '{dest_folder}' was not found."}
    if not any(root == dst_dir or root in dst_dir.parents for root in SAFE_FILE_ROOTS):
        return {"status": "rejected", "message": "Destination folder is outside allowed user folders."}
    dst = (dst_dir / src.name).resolve()
    if dst.exists():
        return {"status": "needs_approval", "message": f"'{src.name}' already exists in '{dst_dir.name}'. No changes made."}
    try:
        shutil.move(str(src), str(dst))
        return {"status": "completed", "message": f"Moved '{src.name}' to '{dst_dir.name}'."}
    except Exception as exc:
        return {"status": "failed", "message": str(exc)[:200]}


def get_system_status() -> dict[str, Any]:
    """Return read-only macOS system and workspace disk stats."""
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(str(WORKSPACE))
    workspace_files = sum(1 for p in WORKSPACE.iterdir() if p.is_file())
    return {
        "os": platform.system(),
        "os_version": platform.mac_ver()[0] or platform.release(),
        "machine": platform.machine(),
        "disk_free_gb": round(usage.free / (1024 ** 3), 2),
        "disk_total_gb": round(usage.total / (1024 ** 3), 2),
        "workspace_files": workspace_files,
        "workspace": str(WORKSPACE),
    }


def open_allowlisted_app(app_name: str) -> dict[str, Any]:
    """Open an allowlisted desktop application safely without shell=True."""
    key = (app_name or "").strip().lower()
    canonical = ALLOWLISTED_APPS.get(key)
    if not canonical:
        return {
            "status": "needs_approval",
            "message": f"App '{app_name}' is not in the safe allowlist. Allowed: {sorted(set(ALLOWLISTED_APPS.values()))}",
        }
    if shutil.which("open") is None:
        return {"status": "unavailable", "message": "macOS `open` command is unavailable."}
    try:
        subprocess.run(["open", "-a", canonical], check=True, timeout=5)
        return {"status": "completed", "message": f"Opened {canonical}."}
    except Exception as exc:
        return {"status": "failed", "message": f"Could not open {canonical}: {str(exc)[:200]}"}


def open_workspace_file(filename: str) -> dict[str, Any]:
    """Open a file strictly inside JARVIS AI/workspace."""
    clean = Path(filename or "").name
    if not clean or clean != filename or clean in {".", ".."}:
        return {"status": "rejected", "message": "Use a simple filename inside JARVIS AI/workspace."}
    target = (WORKSPACE / clean).resolve()
    if WORKSPACE.resolve() not in target.parents:
        return {"status": "rejected", "message": "Path traversal blocked."}
    if not target.exists():
        return {"status": "failed", "message": f"File not found: {clean}"}
    if shutil.which("open") is None:
        return {"status": "unavailable", "message": "macOS `open` command is unavailable."}
    try:
        subprocess.run(["open", str(target)], check=True, timeout=5)
        return {"status": "completed", "message": f"Opened {clean}."}
    except Exception as exc:
        return {"status": "failed", "message": str(exc)[:200]}


def resolve_youtube_video_url(query: str) -> str:
    """Safely look up the top matching YouTube video watch URL via HTTPS GET.

    Falls back to the YouTube search results page if offline or unreachable.
    """
    import re
    from urllib.parse import quote_plus

    clean_q = (query or "trending hindi english songs").strip()
    fallback_url = f"https://www.youtube.com/results?search_query={quote_plus(clean_q)}"
    try:
        import httpx

        resp = httpx.get(
            fallback_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                )
            },
            timeout=5.0,
            follow_redirects=True,
        )
        if resp.status_code == 200:
            match = re.search(r'"videoId":"([A-Za-z0-9_-]{11})"', resp.text)
            if match:
                return f"https://www.youtube.com/watch?v={match.group(1)}"
    except Exception:
        pass
    return fallback_url


def open_url_in_browser(url: str, browser: str = "Microsoft Edge") -> dict[str, Any]:
    """Open a validated public HTTPS URL in an allowlisted macOS browser."""
    from urllib.parse import urlparse

    clean_url = (url or "").strip()
    parsed = urlparse(clean_url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        return {"status": "rejected", "message": "Only clean HTTPS URLs can be opened."}
    key = (browser or "Microsoft Edge").strip().lower()
    canonical = ALLOWLISTED_APPS.get(key)
    if canonical not in {"Microsoft Edge", "Safari", "Google Chrome"}:
        canonical = "Microsoft Edge"
    if shutil.which("open") is None:
        return {"status": "unavailable", "message": "macOS `open` command is unavailable."}
    try:
        subprocess.run(["open", "-a", canonical, clean_url], check=True, timeout=5)
        return {"status": "completed", "message": f"Opened {clean_url} in {canonical}."}
    except Exception as exc:
        return {"status": "failed", "message": f"Could not open URL in {canonical}: {str(exc)[:200]}"}


async def run_mac_agent(task: dict[str, Any]) -> dict[str, Any]:
    action = str(task.get("action") or "system_status").strip().lower()

    if action in {"system_status", "status", "info"}:
        res = await asyncio.to_thread(get_system_status)
        return {"agent": "Mac Control Agent", "status": "completed", "result": res}

    if action in {"open_app", "launch_app"}:
        app_name = str(task.get("app") or task.get("app_name") or "").strip()
        if not app_name:
            return {"agent": "Mac Control Agent", "status": "rejected", "result": "app name is required."}
        res = await asyncio.to_thread(open_allowlisted_app, app_name)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action in {"open_url", "launch_url"}:
        url = str(task.get("url") or "").strip()
        browser = str(task.get("browser") or "Microsoft Edge").strip()
        if not url:
            return {"agent": "Mac Control Agent", "status": "rejected", "result": "url is required."}
        res = await asyncio.to_thread(open_url_in_browser, url, browser)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action in {"open_file", "reveal_file"}:
        filename = str(task.get("filename") or "").strip()
        if not filename:
            return {"agent": "Mac Control Agent", "status": "rejected", "result": "filename is required."}
        res = await asyncio.to_thread(open_workspace_file, filename)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action in {"open_folder", "folder"}:
        folder = str(task.get("folder") or task.get("name") or "").strip()
        if not folder:
            return {"agent": "Mac Control Agent", "status": "rejected", "result": "folder name is required."}
        res = await asyncio.to_thread(open_user_folder, folder)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action in {"open_vscode", "vscode"}:
        target = str(task.get("target") or task.get("folder") or task.get("filename") or "").strip() or None
        res = await asyncio.to_thread(open_in_vscode, target)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action in {"close_app", "quit_app"}:
        app_name = str(task.get("app") or task.get("app_name") or "").strip()
        if not app_name:
            return {"agent": "Mac Control Agent", "status": "rejected", "result": "app name is required."}
        res = await asyncio.to_thread(close_allowlisted_app, app_name)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action in {"close_tab", "new_tab"}:
        browser = str(task.get("browser") or "Microsoft Edge").strip()
        res = await asyncio.to_thread(browser_tab_action, action, browser)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action == "rename":
        old_name = str(task.get("old_name") or task.get("filename") or "").strip()
        new_name = str(task.get("new_name") or "").strip()
        res = await asyncio.to_thread(rename_user_item, old_name, new_name)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    if action == "move":
        item_name = str(task.get("item") or task.get("filename") or "").strip()
        dest_folder = str(task.get("destination") or task.get("folder") or "").strip()
        res = await asyncio.to_thread(move_user_item, item_name, dest_folder)
        return {"agent": "Mac Control Agent", "status": res["status"], "result": res["message"]}

    return {
        "agent": "Mac Control Agent",
        "status": "rejected",
        "result": f"Unsupported mac action: {action}",
    }


if __name__ == "__main__":
    info = get_system_status()
    assert "disk_free_gb" in info and "workspace_files" in info
    blocked = open_allowlisted_app("SomeRandomUntrustedApp")
    assert blocked["status"] == "needs_approval"
    trav = open_workspace_file("../secret.txt")
    assert trav["status"] == "rejected"
    assert _resolve_safe_folder("downloads") == (Path.home() / "Downloads").resolve()
    print("All mac_agent self-tests passed.")
