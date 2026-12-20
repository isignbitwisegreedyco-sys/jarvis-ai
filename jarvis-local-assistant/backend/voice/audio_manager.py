"""Audio session and barge-in interruption state manager."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.core.config import settings


@dataclass
class AudioState:
    listening: bool = False
    speaking: bool = False
    always_awake: bool = settings.always_awake
    silence_ms_to_commit: int = 850
    armed_window_seconds: int = 1800
    last_interrupt_reason: str = ""


class AudioManager:
    """Tracks continuous listening, TTS playback state, and barge-in interruption."""

    def __init__(self) -> None:
        self.state = AudioState()

    def start_listening(self) -> dict[str, Any]:
        self.state.listening = True
        return self.snapshot()

    def stop_listening(self) -> dict[str, Any]:
        self.state.listening = False
        return self.snapshot()

    def begin_speaking(self) -> dict[str, Any]:
        self.state.speaking = True
        return self.snapshot()

    def interrupt(self, reason: str = "user_barge_in") -> dict[str, Any]:
        self.state.speaking = False
        self.state.listening = True
        self.state.last_interrupt_reason = reason
        return self.snapshot()

    def snapshot(self) -> dict[str, Any]:
        return {
            "listening": self.state.listening,
            "speaking": self.state.speaking,
            "always_awake": self.state.always_awake,
            "silence_ms_to_commit": self.state.silence_ms_to_commit,
            "armed_window_seconds": self.state.armed_window_seconds,
            "last_interrupt_reason": self.state.last_interrupt_reason,
        }
