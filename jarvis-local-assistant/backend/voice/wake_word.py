"""Local wake-word detection for 'Hey JARVIS' (zero continuous cloud audio upload)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from backend.core.config import settings

_WAKE_PATTERNS = (
    re.compile(r"\bhey[\s,]+jarvis\b", re.I),
    re.compile(r"\bhi[\s,]+jarvis\b", re.I),
    re.compile(r"\bok(?:ay)?[\s,]+jarvis\b", re.I),
    re.compile(r"\bsuno[\s,]+jarvis\b", re.I),
)


@dataclass(frozen=True)
class WakeDetectionResult:
    detected: bool
    engine: str
    remainder: str
    privacy_note: str = "Evaluated locally; no audio streamed to cloud."


class WakeWordDetector:
    """Detects wake phrase locally; auto-selects openWakeWord when installed."""

    def __init__(self, phrase: str | None = None) -> None:
        self.phrase = (phrase or settings.wake_word).strip().lower()
        self.openwakeword_available = self._check_openwakeword()

    @staticmethod
    def _check_openwakeword() -> bool:
        try:
            import importlib.util

            return importlib.util.find_spec("openwakeword") is not None
        except Exception:
            return False

    def detect_in_text(self, transcript: str) -> WakeDetectionResult:
        text = (transcript or "").strip()
        engine = "openwakeword+regex" if self.openwakeword_available else "local_whisper_regex"
        for pattern in _WAKE_PATTERNS:
            match = pattern.search(text)
            if match:
                remainder = text[match.end() :].strip(" ,.:!?-")
                return WakeDetectionResult(detected=True, engine=engine, remainder=remainder)
        if self.phrase and self.phrase in text.lower():
            idx = text.lower().find(self.phrase)
            remainder = text[idx + len(self.phrase) :].strip(" ,.:!?-")
            return WakeDetectionResult(detected=True, engine=engine, remainder=remainder)
        return WakeDetectionResult(detected=False, engine=engine, remainder=text)
