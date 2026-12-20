"""Voice and AI operating-mode settings for JARVIS."""
from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class VoiceSettings:
    ai_mode: str = field(default_factory=lambda: os.getenv("JARVIS_AI_MODE", "balanced").strip().lower())
    allow_local_fallback: bool = field(
        default_factory=lambda: os.getenv("JARVIS_ALLOW_LOCAL_FALLBACK", "true").strip().lower() in {"1", "true", "yes"}
    )
    voice_style: str = field(default_factory=lambda: os.getenv("JARVIS_VOICE_STYLE", "natural").strip().lower())
    silence_ms: int = field(default_factory=lambda: int(os.getenv("JARVIS_SILENCE_MS", "500")))
    echo_cooldown_ms: int = field(default_factory=lambda: int(os.getenv("JARVIS_ECHO_COOLDOWN_MS", "350")))
    languages: tuple[str, ...] = ("en", "hi", "hinglish")
    edge_tts_rate: str = field(default_factory=lambda: os.getenv("JARVIS_EDGE_TTS_RATE", "+12%"))

    def resolve_provider(self, cloud_configured: bool) -> str:
        """Select provider strictly honoring ai_mode ('cloud' | 'local' | 'balanced')."""
        mode = self.ai_mode if self.ai_mode in {"cloud", "local", "balanced"} else "balanced"
        if mode == "cloud":
            if cloud_configured:
                return "cloud"
            return "local_fallback" if self.allow_local_fallback else "cloud_unconfigured"
        if mode == "local":
            return "local"
        return "cloud" if cloud_configured else "local"
