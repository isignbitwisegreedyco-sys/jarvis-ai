"""OpenAI Realtime API (gpt-realtime-2.1) session client with local fallback metadata."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.core.config import settings

VALID_VOICES = ("marin", "cedar")


@dataclass(frozen=True)
class RealtimeSessionConfig:
    model: str
    voice: str
    transcribe_model: str
    languages: tuple[str, ...]
    turn_detection: str = "semantic_vad"
    mode: str = "local_fallback"


class RealtimeVoiceClient:
    """Prepares speech-to-speech Realtime API sessions and reports local/cloud status."""

    def build_session_config(self, voice: str | None = None) -> RealtimeSessionConfig:
        chosen_voice = (voice or settings.openai_realtime_voice).strip().lower()
        if chosen_voice not in VALID_VOICES:
            chosen_voice = "marin"
        mode = "cloud_realtime" if settings.cloud_configured else "local_fallback"
        return RealtimeSessionConfig(
            model=settings.openai_realtime_model,
            voice=chosen_voice,
            transcribe_model=settings.openai_transcribe_model,
            languages=settings.default_languages,
            turn_detection="semantic_vad",
            mode=mode,
        )

    def get_status(self) -> dict[str, Any]:
        cfg = self.build_session_config()
        return {
            "cloud_configured": settings.cloud_configured,
            "mode": cfg.mode,
            "realtime_model": cfg.model,
            "voice": cfg.voice,
            "transcribe_model": cfg.transcribe_model,
            "languages": list(cfg.languages),
            "turn_detection": cfg.turn_detection,
            "local_stt": settings.local_whisper_model,
            "local_tts": settings.local_tts_engine,
        }
