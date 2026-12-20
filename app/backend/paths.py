"""Central path, version, and default model definitions for JARVIS AI.

All runtime data, models, and workspace artifacts resolve relative to the
single top-level `JARVIS AI` directory unless overridden by environment vars.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

BACKEND_DIR = Path(__file__).resolve().parent
APP_DIR = BACKEND_DIR.parent
JARVIS_ROOT = APP_DIR.parent

WORKSPACE_DIR = Path(
    os.environ.get("JARVIS_WORKSPACE", str(JARVIS_ROOT / "workspace"))
).resolve()

MODELS_DIR = Path(
    os.environ.get("OLLAMA_MODELS", str(JARVIS_ROOT / "models" / "ollama"))
).resolve()

VERSION_FILE = JARVIS_ROOT / "VERSION.json"
CHANGELOG_FILE = JARVIS_ROOT / "CHANGELOG.md"

DEFAULT_MEMORY_DB = WORKSPACE_DIR / "jarvis_memory.db"
DEFAULT_VAULT_KEY = WORKSPACE_DIR / ".jarvis_vault_key"
DEFAULT_TRACKER_DB = BACKEND_DIR / "jarvis_tracker.db"
LEARNED_SKILLS_PATH = WORKSPACE_DIR / "learned_skills.json"

# Canonical model role defaults (mirrors models/MODELS_MANIFEST.txt & jarvis_config.json)
DEFAULT_PLANNER_MODEL = "qwen2.5:7b-instruct"
DEFAULT_CODING_MODEL = "qwen2.5-coder:7b"
DEFAULT_SYNTHESIS_MODEL = "gemma4:12b"
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"
DEFAULT_VISION_MODEL = "gemma4:12b"
FAST_FALLBACK_MODEL = "llama3.2:latest"


def load_version_info() -> dict[str, Any]:
    """Read version metadata and update history from JARVIS AI/VERSION.json."""
    fallback = {
        "name": "JARVIS AI",
        "version": "2.4.0",
        "build": "20261219.4",
        "main_folder": str(JARVIS_ROOT),
        "history": [],
    }
    try:
        if VERSION_FILE.is_file():
            data = json.loads(VERSION_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                return data
    except Exception:
        pass
    return fallback
