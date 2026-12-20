"""Central configuration loader for JARVIS Local Assistant."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv_file(dotenv_path: Path) -> None:
    if not dotenv_path.is_file():
        return
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


PROJECT_ROOT = Path(__file__).resolve().parents[2]
_load_dotenv_file(PROJECT_ROOT / ".env")


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "JARVIS Local Assistant"))
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "2.6.0"))
    host: str = field(default_factory=lambda: os.getenv("HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(os.getenv("PORT", "8765")))

    # Cloud AI (optional)
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", "").strip())
    openai_realtime_model: str = field(default_factory=lambda: os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-2.1"))
    openai_realtime_voice: str = field(default_factory=lambda: os.getenv("OPENAI_REALTIME_VOICE", "marin"))
    openai_transcribe_model: str = field(default_factory=lambda: os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-live-transcribe"))
    openai_reasoning_model: str = field(default_factory=lambda: os.getenv("OPENAI_REASONING_MODEL", "").strip())

    # Local Ollama stack
    ollama_base_url: str = field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/"))
    ollama_planner_model: str = field(default_factory=lambda: os.getenv("OLLAMA_PLANNER_MODEL", "qwen2.5:7b-instruct"))
    ollama_coding_model: str = field(default_factory=lambda: os.getenv("OLLAMA_CODING_MODEL", "qwen2.5-coder:7b"))
    ollama_synthesis_model: str = field(default_factory=lambda: os.getenv("OLLAMA_SYNTHESIS_MODEL", "gemma4:12b"))
    ollama_embedding_model: str = field(default_factory=lambda: os.getenv("OLLAMA_EMBEDDING_MODEL", "nomic-embed-text"))

    # Voice & behavior
    wake_word: str = field(default_factory=lambda: os.getenv("WAKE_WORD", "hey jarvis").lower())
    local_whisper_model: str = field(default_factory=lambda: os.getenv("LOCAL_WHISPER_MODEL", "base"))
    local_tts_engine: str = field(default_factory=lambda: os.getenv("LOCAL_TTS_ENGINE", "edge-tts"))
    default_languages: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            lang.strip() for lang in os.getenv("DEFAULT_LANGUAGES", "en,hi,hinglish").split(",") if lang.strip()
        )
    )
    fast_mode: bool = field(default_factory=lambda: _env_bool("FAST_MODE", True))
    always_awake: bool = field(default_factory=lambda: _env_bool("ALWAYS_AWAKE", True))

    # Paths
    project_root: Path = PROJECT_ROOT
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("JARVIS_DATA_DIR") or PROJECT_ROOT / "data"))
    log_dir: Path = field(default_factory=lambda: Path(os.getenv("JARVIS_LOG_DIR") or PROJECT_ROOT / "logs"))
    backup_dir: Path = field(default_factory=lambda: Path(os.getenv("JARVIS_BACKUP_DIR") or PROJECT_ROOT / "backups"))
    workspace_dir: Path = field(
        default_factory=lambda: Path(os.getenv("JARVIS_WORKSPACE_DIR") or PROJECT_ROOT.parent / "workspace")
    )

    @property
    def cloud_configured(self) -> bool:
        return bool(self.openai_api_key)

    @property
    def sqlite_db_path(self) -> Path:
        return self.data_dir / "jarvis_memory.db"

    @property
    def audit_log_path(self) -> Path:
        return self.log_dir / "audit.jsonl"

    def ensure_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
