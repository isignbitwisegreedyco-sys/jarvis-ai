"""Read-only Project Intelligence module: inspect codebase, detect gaps, and create safe backups."""

from __future__ import annotations

import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.core.config import settings


def inspect_project(root: Path | None = None) -> dict[str, Any]:
    """Inspect jarvis-local-assistant and sibling app/backend without modifying any source code."""
    target = Path(root or settings.project_root).resolve()
    backend_dir = target / "backend"
    py_files = sorted(
        str(p.relative_to(target))
        for p in backend_dir.rglob("*.py")
        if "__pycache__" not in p.parts
    ) if backend_dir.exists() else []

    expected_dirs = ["api", "core", "voice", "intelligence", "automation", "research", "memory", "security", "tests"]
    present_dirs = [d for d in expected_dirs if (backend_dir / d).is_dir()]
    missing_dirs = [d for d in expected_dirs if d not in present_dirs]

    optional_pkgs = {}
    for pkg in ("openwakeword", "chromadb", "pytest", "playwright", "ddgs", "httpx", "fastapi"):
        try:
            import importlib.util

            optional_pkgs[pkg] = importlib.util.find_spec(pkg) is not None
        except Exception:
            optional_pkgs[pkg] = False

    return {
        "project_root": str(target),
        "python_modules_count": len(py_files),
        "present_subsystems": present_dirs,
        "missing_subsystems": missing_dirs,
        "env_exists": (target / ".env").is_file(),
        "cloud_configured": settings.cloud_configured,
        "dependencies": optional_pkgs,
        "security_note": "Read-only inspection; JARVIS never silently rewrites its own core code.",
    }


def create_config_backup() -> dict[str, Any]:
    """Create a timestamped backup of non-secret configuration and SQLite memory inside backups/."""
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dest_dir = settings.backup_dir / f"backup_{stamp}"
    dest_dir.mkdir(parents=True, exist_ok=True)

    backed_up: list[str] = []
    if settings.sqlite_db_path.is_file():
        dst = dest_dir / settings.sqlite_db_path.name
        shutil.copy2(settings.sqlite_db_path, dst)
        backed_up.append(dst.name)

    env_example = settings.project_root / ".env.example"
    if env_example.is_file():
        dst = dest_dir / env_example.name
        shutil.copy2(env_example, dst)
        backed_up.append(dst.name)

    return {
        "ok": True,
        "backup_dir": str(dest_dir),
        "files": backed_up,
    }
