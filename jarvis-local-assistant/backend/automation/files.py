"""Safe workspace-scoped file manager (read/search by default; destructive actions gated)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.core.config import settings
from backend.security.permissions import PermissionManager


class FilesController:
    """Searches and reads files safely inside the configured JARVIS workspace."""

    def __init__(self, root: Path | None = None, permissions: PermissionManager | None = None) -> None:
        self.root = Path(root or settings.workspace_dir).resolve()
        self.permissions = permissions or PermissionManager()

    def find_files(self, query: str, limit: int = 20) -> dict[str, Any]:
        if not self.root.exists():
            return {"ok": True, "root": str(self.root), "matches": []}

        terms = [t for t in (query or "").lower().split() if len(t) > 1]
        matches: list[dict[str, Any]] = []
        for path in sorted(self.root.rglob("*")):
            if not path.is_file():
                continue
            name_lower = path.name.lower()
            if not terms or any(t in name_lower for t in terms):
                matches.append(
                    {
                        "name": path.name,
                        "relative_path": str(path.relative_to(self.root)),
                        "size_bytes": path.stat().st_size,
                    }
                )
            if len(matches) >= limit:
                break

        self.permissions.log_event("find_files", "executed", {"query": query, "count": len(matches)})
        return {"ok": True, "root": str(self.root), "matches": matches}
