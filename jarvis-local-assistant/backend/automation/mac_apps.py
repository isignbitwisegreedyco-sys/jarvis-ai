"""Allowlisted macOS application controller."""

from __future__ import annotations

import subprocess
from typing import Any

from backend.security.permissions import PermissionManager


class MacAppsController:
    """Opens only explicitly allowlisted macOS applications and logs every call."""

    def __init__(self, permissions: PermissionManager | None = None) -> None:
        self.permissions = permissions or PermissionManager()

    def open_app(self, app_name: str, dry_run: bool = False) -> dict[str, Any]:
        resolved = self.permissions.is_app_allowed(app_name)
        if not resolved:
            self.permissions.log_event("open_app", "denied", {"requested": app_name})
            return {"ok": False, "error": f"App '{app_name}' is not in the allowlist."}

        if dry_run:
            self.permissions.log_event("open_app", "dry_run", {"app": resolved})
            return {"ok": True, "app": resolved, "dry_run": True}

        try:
            subprocess.run(["open", "-a", resolved], check=True, capture_output=True, text=True)
            self.permissions.log_event("open_app", "executed", {"app": resolved})
            return {"ok": True, "app": resolved}
        except Exception as exc:
            self.permissions.log_event("open_app", "error", {"app": resolved, "error": str(exc)})
            return {"ok": False, "app": resolved, "error": str(exc)}
