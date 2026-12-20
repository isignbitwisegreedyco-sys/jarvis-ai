"""Voice latency stage tracker & metrics formatter for JARVIS."""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class VoiceLatencyTracker:
    mic_started_ms: float | None = None
    speech_ended_ms: float | None = None
    stt_final_ms: float | None = None
    llm_first_token_ms: float | None = None
    tts_first_audio_ms: float | None = None
    playback_started_ms: float | None = None
    _base: float = field(default_factory=time.perf_counter)

    def mark(self, stage: str) -> float:
        elapsed = (time.perf_counter() - self._base) * 1000.0
        attr = f"{stage}_ms"
        if hasattr(self, attr):
            setattr(self, attr, round(elapsed, 1))
        return elapsed

    def summary(self) -> dict[str, float | None]:
        eos_to_text = (
            round(self.llm_first_token_ms - self.speech_ended_ms, 1)
            if self.speech_ended_ms is not None and self.llm_first_token_ms is not None
            else None
        )
        eos_to_audio = (
            round(self.tts_first_audio_ms - self.speech_ended_ms, 1)
            if self.speech_ended_ms is not None and self.tts_first_audio_ms is not None
            else None
        )
        return {
            "mic_started_ms": self.mic_started_ms,
            "speech_ended_ms": self.speech_ended_ms,
            "stt_final_ms": self.stt_final_ms,
            "llm_first_token_ms": self.llm_first_token_ms,
            "tts_first_audio_ms": self.tts_first_audio_ms,
            "playback_started_ms": self.playback_started_ms,
            "end_of_speech_to_first_text_ms": eos_to_text,
            "end_of_speech_to_first_audio_ms": eos_to_audio,
        }

    def format_report(self) -> str:
        s = self.summary()
        def _fmt(v: float | None) -> str:
            return f"{v:.1f} ms" if v is not None else "n/a"
        return "\n".join([
            "[JARVIS VOICE METRICS]",
            f"Microphone started:          {_fmt(s['mic_started_ms'])}",
            f"Speech ended:                {_fmt(s['speech_ended_ms'])}",
            f"STT final transcript:        {_fmt(s['stt_final_ms'])}",
            f"LLM first token:             {_fmt(s['llm_first_token_ms'])}",
            f"TTS first audio:             {_fmt(s['tts_first_audio_ms'])}",
            f"Playback started:            {_fmt(s['playback_started_ms'])}",
            f"End of speech -> first text: {_fmt(s['end_of_speech_to_first_text_ms'])}",
            f"End of speech -> first audio:{_fmt(s['end_of_speech_to_first_audio_ms'])}",
        ])
