"""Allowlisted macOS Shortcuts & workflow runner."""

from __future__ import annotations

from typing import Any

from backend.security.approvals import ApprovalQueue
from backend.security.permissions import PermissionManager

REGISTERED_SHORTCUTS = {
    "project_startup": "Open workspace notes and check backend health",
    "focus_mode": "Enable focus session and pause non-urgent notifications",
    "daily_brief": "Gather today's tasks, memories, and pending approvals",
}


class ShortcutsController:
    """Manages approved multi-step routines and macOS Shortcuts."""

    def __init__(self, approvals: ApprovalQueue | None = None, permissions: PermissionManager | None = None) -> None:
        self.approvals = approvals or ApprovalQueue()
        self.permissions = permissions or PermissionManager()

    def list_shortcuts(self) -> dict[str, str]:
        return dict(REGISTERED_SHORTCUTS)

    def request_run(self, name: str) -> dict[str, Any]:
        key = (name or "").strip().lower()
        if key not in REGISTERED_SHORTCUTS:
            return {"ok": False, "error": f"Shortcut '{name}' is not registered."}
        req = self.approvals.request(
            action="run_shortcut",
            description=f"Run shortcut '{key}': {REGISTERED_SHORTCUTS[key]}",
            payload={"shortcut": key},
        )
        self.permissions.log_event("run_shortcut", "awaiting_approval", {"shortcut": key, "approval_id": req["id"]})
        return {"ok": True, "requires_approval": True, "approval": req}
