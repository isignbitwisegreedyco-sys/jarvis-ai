"""Allowlist-based permissions & audit logging for JARVIS Computer Control."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from backend.core.config import settings

ALLOWED_APPS = {
    "vs code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "safari": "Safari",
    "chrome": "Google Chrome",
    "finder": "Finder",
    "terminal": "Terminal",
    "notes": "Notes",
    "calendar": "Calendar",
    "music": "Music",
    "slack": "Slack",
    "spotify": "Spotify",
}

ACTIONS_REQUIRING_APPROVAL = {
    "delete_file",
    "move_file",
    "submit_form",
    "send_email",
    "run_shortcut",
    "system_setting",
}


class PermissionManager:
    """Enforces action allowlists and writes structured audit logs."""

    def is_app_allowed(self, app_name: str) -> str | None:
        return ALLOWED_APPS.get((app_name or "").strip().lower())

    def requires_approval(self, action: str) -> bool:
        return (action or "").strip().lower() in ACTIONS_REQUIRING_APPROVAL

    def log_event(self, action: str, status: str, detail: dict[str, Any] | None = None) -> None:
        settings.log_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "action": action,
            "status": status,
            "detail": detail or {},
        }
        with settings.audit_log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
