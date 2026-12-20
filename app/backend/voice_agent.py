"""Multi-engine Voice Agent for JARVIS Local Assistant (Python 3.9+).

Supports three TTS engines with a single thread-safe speech process lock so the
desktop frontend can pause its microphone and avoid self-listening echo loops:
  1. `openai` — natural neural TTS via OpenAI `/v1/audio/speech` (requires
     `OPENAI_API_KEY` in the environment; uses `httpx`, no extra package).
  2. `edge`   — free Microsoft neural voices via `edge-tts` when installed.
  3. `say`    — zero-cost offline macOS built-in `say` fallback.

Set `JARVIS_TTS_PROVIDER` to `auto` (default), `openai`, `edge`, or `say`.
Local Speech-to-Text (STT) uses `faster-whisper` (Hindi + English).
"""

from __future__ import annotations

import asyncio
import base64
import importlib.util
import os
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

MAX_SPEECH_CHARS = 1500
DEFAULT_VOICE = "Samantha"
HINDI_VOICE = "Lekha"
INDIA_EN_VOICE = "Rishi"

EDGE_HINDI_VOICE = os.getenv("JARVIS_EDGE_HI_VOICE", "hi-IN-SwaraNeural")
EDGE_INDIA_EN_VOICE = os.getenv("JARVIS_EDGE_EN_IN_VOICE", "en-IN-NeerjaExpressiveNeural")
EDGE_US_EN_VOICE = os.getenv("JARVIS_EDGE_EN_US_VOICE", "en-US-AriaNeural")

OPENAI_TTS_MODEL = os.getenv("JARVIS_OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
OPENAI_TTS_VOICE = os.getenv("JARVIS_OPENAI_TTS_VOICE", "coral")

WHISPER_MODEL_NAME = os.getenv("JARVIS_WHISPER_MODEL", "base")
_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

_whisper_model: Any = None
_speech_lock = threading.Lock()
_current_speech_proc: subprocess.Popen[bytes] | None = None
_current_audio_file: Path | None = None
_last_spoken_text: str = ""
_synthesizing_count: int = 0
_speech_generation: int = 0


def _parse_speech_rate(rate: Any, default: int = 205) -> int:
    """Safely convert numeric or qualitative speech rates (e.g., 'medium') to WPM."""
    if isinstance(rate, bool) or rate is None:
        return default
    if isinstance(rate, (int, float)):
        return max(100, min(320, int(rate)))
    raw = str(rate).strip().lower()
    named = {
        "very slow": 130,
        "slow": 150,
        "normal": 185,
        "medium": 185,
        "default": 185,
        "fast": 225,
        "very fast": 260,
    }
    if raw in named:
        return named[raw]
    m = re.search(r"\d+", raw)
    if m:
        return max(100, min(320, int(m.group(0))))
    return default


def get_last_spoken() -> str:
    with _speech_lock:
        return _last_spoken_text


def tts_available() -> bool:
    return shutil.which("say") is not None or shutil.which("afplay") is not None


def edge_tts_available() -> bool:
    return importlib.util.find_spec("edge_tts") is not None and shutil.which("afplay") is not None


def openai_tts_configured() -> bool:
    return bool(os.getenv("OPENAI_API_KEY", "").strip()) and shutil.which("afplay") is not None


def resolve_tts_provider() -> str:
    requested = os.getenv("JARVIS_TTS_PROVIDER", "auto").strip().lower()
    if requested == "openai" and openai_tts_configured():
        return "openai"
    if requested == "edge" and edge_tts_available():
        return "edge"
    if requested == "say":
        return "say"
    if openai_tts_configured():
        return "openai"
    if edge_tts_available():
        return "edge"
    return "say"


def stt_available() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def _cleanup_audio_file(path: Path | None) -> None:
    if path and path.exists():
        try:
            path.unlink()
        except OSError:
            pass


def is_speaking() -> bool:
    global _current_speech_proc, _current_audio_file
    with _speech_lock:
        if _synthesizing_count > 0:
            return True
        if _current_speech_proc is None:
            return False
        if _current_speech_proc.poll() is not None:
            _current_speech_proc = None
            _cleanup_audio_file(_current_audio_file)
            _current_audio_file = None
            return False
        return True


def get_voice_status() -> dict[str, Any]:
    provider = resolve_tts_provider()
    return {
        "tts_available": tts_available(),
        "active_tts_provider": provider,
        "edge_tts_available": edge_tts_available(),
        "openai_tts_configured": openai_tts_configured(),
        "offline_stt_available": stt_available(),
        "whisper_model": WHISPER_MODEL_NAME if stt_available() else None,
        "speaking": is_speaking(),
        "recommended_voices": {
            "hi": EDGE_HINDI_VOICE if provider == "edge" else HINDI_VOICE,
            "en_in": EDGE_INDIA_EN_VOICE if provider == "edge" else INDIA_EN_VOICE,
            "en_us": EDGE_US_EN_VOICE if provider == "edge" else DEFAULT_VOICE,
        },
        "install_hint": (
            None
            if stt_available()
            else "pip install faster-whisper"
        ),
    }


def _pick_voice_for_text(text: str, requested_voice: str) -> str:
    req = (requested_voice or "auto").strip()
    if req.lower() == "auto":
        if _DEVANAGARI_RE.search(text):
            return HINDI_VOICE
        return INDIA_EN_VOICE
    return "".join(ch for ch in req if ch.isalnum() or ch in " -_")[:40] or DEFAULT_VOICE


def _pick_edge_voice_for_text(text: str) -> str:
    if _DEVANAGARI_RE.search(text):
        return EDGE_HINDI_VOICE
    return EDGE_INDIA_EN_VOICE


def list_voices(limit: int = 25) -> list[dict[str, str]]:
    """Return available macOS `say` voices, prioritizing Hindi & Indian English."""
    if shutil.which("say") is None:
        return []
    try:
        proc = subprocess.run(
            ["say", "-v", "?"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        priority: list[dict[str, str]] = []
        others: list[dict[str, str]] = []
        for line in proc.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                name = parts[0]
                locale = parts[1] if "_" in parts[1] else ""
                entry = {"name": name, "locale": locale}
                if name in {HINDI_VOICE, INDIA_EN_VOICE, DEFAULT_VOICE} or locale in {"hi_IN", "en_IN"}:
                    priority.append(entry)
                else:
                    others.append(entry)
        return (priority + others)[:limit]
    except Exception:
        return []


def _stop_current_locked() -> None:
    global _current_speech_proc, _current_audio_file
    if _current_speech_proc is not None:
        try:
            if _current_speech_proc.poll() is None:
                _current_speech_proc.terminate()
                _current_speech_proc.wait(timeout=1)
        except Exception:
            pass
        _current_speech_proc = None
    _cleanup_audio_file(_current_audio_file)
    _current_audio_file = None


def _speak_via_afplay(
    mp3_path: Path,
    provider: str,
    voice_label: str,
    char_count: int,
    generation: int | None = None,
) -> dict[str, Any]:
    global _current_speech_proc, _current_audio_file
    with _speech_lock:
        if generation is not None and generation != _speech_generation:
            _cleanup_audio_file(mp3_path)
            return {"status": "stopped", "provider": provider, "voice": voice_label, "cancelled": True}
        _stop_current_locked()
        _current_audio_file = mp3_path
        _current_speech_proc = subprocess.Popen(
            ["afplay", str(mp3_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    return {
        "status": "speaking",
        "provider": provider,
        "voice": voice_label,
        "characters": char_count,
    }


def _speak_with_openai(text: str, generation: int) -> dict[str, Any]:
    import httpx  # already installed in backend/.venv311

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not set.")

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        mp3_path = Path(tmp.name)

    try:
        resp = httpx.post(
            "https://api.openai.com/v1/audio/speech",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": OPENAI_TTS_MODEL,
                "voice": OPENAI_TTS_VOICE,
                "input": text,
                "response_format": "mp3",
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        mp3_path.write_bytes(resp.content)
        return _speak_via_afplay(mp3_path, "openai", OPENAI_TTS_VOICE, len(text), generation=generation)
    except Exception:
        _cleanup_audio_file(mp3_path)
        raise


_TTS_CACHE_DIR = Path(__file__).resolve().parent.parent.parent / "workspace" / "tts_cache"


def _speak_with_edge(text: str, generation: int) -> dict[str, Any]:
    import edge_tts  # type: ignore
    import hashlib

    voice = _pick_edge_voice_for_text(text)
    rate = os.getenv("JARVIS_EDGE_TTS_RATE", "+12%")
    use_cache = len(text) <= 180
    cache_path: Path | None = None
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        mp3_path = Path(tmp.name)

    if use_cache:
        _TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        key = hashlib.sha256(f"{voice}|{rate}|{text}".encode("utf-8")).hexdigest()[:24]
        cache_path = _TTS_CACHE_DIR / f"{key}.mp3"
        if cache_path.is_file() and cache_path.stat().st_size > 256:
            shutil.copy2(cache_path, mp3_path)
            return _speak_via_afplay(mp3_path, "edge-cache", voice, len(text), generation=generation)

    async def _save() -> None:
        communicate = edge_tts.Communicate(text, voice, rate=rate)
        await communicate.save(str(mp3_path))

    try:
        asyncio.run(_save())
        if cache_path is not None and mp3_path.is_file() and mp3_path.stat().st_size > 256:
            try:
                shutil.copy2(mp3_path, cache_path)
            except OSError:
                pass
        return _speak_via_afplay(mp3_path, "edge", voice, len(text), generation=generation)
    except Exception:
        _cleanup_audio_file(mp3_path)
        raise


def _speak_with_say(text: str, voice: str, rate: int, generation: int | None = None) -> dict[str, Any]:
    global _current_speech_proc
    if shutil.which("say") is None:
        return {
            "status": "unavailable",
            "message": "macOS `say` command is not available on this system.",
        }

    safe_rate = _parse_speech_rate(rate)
    safe_voice = _pick_voice_for_text(text, voice)

    with _speech_lock:
        if generation is not None and generation != _speech_generation:
            return {"status": "stopped", "provider": "say", "voice": safe_voice, "cancelled": True}
        _stop_current_locked()
        try:
            _current_speech_proc = subprocess.Popen(
                ["say", "-v", safe_voice, "-r", str(safe_rate), text],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return {
                "status": "speaking",
                "provider": "say",
                "voice": safe_voice,
                "rate": safe_rate,
                "characters": len(text),
            }
        except Exception as exc:
            _current_speech_proc = None
            return {"status": "failed", "message": str(exc)[:300]}


def speak_text(text: str, voice: str = "auto", rate: Any = 205) -> dict[str, Any]:
    """Speak text using the best available TTS engine (openai -> edge -> say)."""
    global _last_spoken_text, _synthesizing_count, _speech_generation
    clean_text = (text or "").strip()
    if not clean_text:
        return {"status": "rejected", "message": "Text to speak cannot be empty."}
    if len(clean_text) > MAX_SPEECH_CHARS:
        clean_text = clean_text[:MAX_SPEECH_CHARS]
    safe_rate = _parse_speech_rate(rate)

    with _speech_lock:
        _last_spoken_text = clean_text
        _speech_generation += 1
        my_gen = _speech_generation
        _synthesizing_count += 1

    try:
        provider = resolve_tts_provider()
        if provider == "openai":
            try:
                return _speak_with_openai(clean_text, my_gen)
            except Exception:
                if edge_tts_available():
                    try:
                        return _speak_with_edge(clean_text, my_gen)
                    except Exception:
                        pass
                return _speak_with_say(clean_text, voice, safe_rate, my_gen)

        if provider == "edge":
            try:
                return _speak_with_edge(clean_text, my_gen)
            except Exception:
                return _speak_with_say(clean_text, voice, safe_rate, my_gen)

        return _speak_with_say(clean_text, voice, safe_rate, my_gen)
    finally:
        with _speech_lock:
            _synthesizing_count = max(0, _synthesizing_count - 1)


def stop_speaking() -> dict[str, Any]:
    """Stop any active speech process (`say` or `afplay`) and cancel pending synthesis."""
    global _speech_generation
    with _speech_lock:
        _speech_generation += 1
        _stop_current_locked()
    for proc_name in ("say", "afplay"):
        if shutil.which("pkill") is not None:
            try:
                subprocess.run(["pkill", "-x", proc_name], check=False, timeout=3)
            except Exception:
                pass
    return {"status": "stopped"}


def _get_whisper_model():
    global _whisper_model
    if _whisper_model is None:
        from faster_whisper import WhisperModel  # type: ignore

        _whisper_model = WhisperModel(
            WHISPER_MODEL_NAME,
            device="cpu",
            compute_type="int8",
        )
    return _whisper_model


def prewarm_whisper() -> bool:
    """Best-effort background load of the Whisper model so the first voice command doesn't stall."""
    if not stt_available():
        return False
    try:
        _get_whisper_model()
        return True
    except Exception:
        return False


def transcribe_audio_base64(
    audio_base64: str,
    mime_type: str = "audio/webm",
    language: str = "auto",
) -> dict[str, Any]:
    """Transcribe base64-encoded audio locally using faster-whisper (Hindi/English/auto)."""
    if not stt_available():
        return {
            "status": "unavailable",
            "message": "Offline STT requires faster-whisper. Install with: pip install faster-whisper",
        }

    raw_b64 = (audio_base64 or "").strip()
    if "," in raw_b64 and raw_b64.startswith("data:"):
        raw_b64 = raw_b64.split(",", 1)[1]
    if not raw_b64:
        return {"status": "rejected", "message": "Audio payload is empty."}

    try:
        audio_bytes = base64.b64decode(raw_b64)
    except Exception:
        return {"status": "rejected", "message": "Invalid base64 audio data."}

    if len(audio_bytes) > 15 * 1024 * 1024:
        return {"status": "rejected", "message": "Audio clip exceeds 15 MB limit."}

    suffix = ".webm"
    mime_lower = (mime_type or "").lower()
    if "wav" in mime_lower:
        suffix = ".wav"
    elif "mp4" in mime_lower or "m4a" in mime_lower:
        suffix = ".m4a"
    elif "ogg" in mime_lower:
        suffix = ".ogg"

    lang_clean = (language or "auto").strip().lower()
    if lang_clean == "auto":
        try:
            import jarvis_guard

            cfg_lang = jarvis_guard.get_stt_language().lower()
            if cfg_lang.startswith("hi"):
                lang_clean = "hi"
            elif cfg_lang.startswith("en"):
                lang_clean = "en"
            # When cfg_lang == "auto", leave lang_clean == "auto" so Whisper auto-detects Hindi + English.
        except Exception:
            pass
    whisper_lang: str | None = None
    if lang_clean.startswith("hi"):
        whisper_lang = "hi"
    elif lang_clean.startswith("en"):
        whisper_lang = "en"

    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            temp_path = Path(tmp.name)

        model = _get_whisper_model()
        transcribe_kwargs: dict[str, Any] = {
            "language": whisper_lang,
            "beam_size": 1,
            "best_of": 1,
            "condition_on_previous_text": False,
            "no_speech_threshold": 0.6,
            "log_prob_threshold": -1.0,
            "compression_ratio_threshold": 2.4,
            "vad_filter": True,
            "vad_parameters": {
                "threshold": 0.35,
                "min_silence_duration_ms": 500,
                "speech_pad_ms": 300,
            },
        }
        segments, info = model.transcribe(str(temp_path), **transcribe_kwargs)
        detected = getattr(info, "language", whisper_lang or "auto")
        prob = round(float(getattr(info, "language_probability", 0.0)), 3)

        # Whisper frequently misclassifies spoken Hindi as Urdu (Arabic script).
        # Automatically retry in Hindi (Devanagari) when auto-detect picks Urdu.
        if whisper_lang is None and detected == "ur":
            transcribe_kwargs["language"] = "hi"
            segments, info = model.transcribe(str(temp_path), **transcribe_kwargs)
            detected = "hi"
            prob = round(float(getattr(info, "language_probability", prob)), 3)

        text = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        return {
            "status": "completed",
            "text": text,
            "detected_language": detected,
            "language_probability": prob,
        }
    except Exception as exc:
        return {"status": "failed", "message": str(exc)[:300]}
    finally:
        if temp_path and temp_path.exists():
            try:
                temp_path.unlink()
            except OSError:
                pass


async def run_voice_agent(task: dict[str, Any]) -> dict[str, Any]:
    action = str(task.get("action") or "speak").strip().lower()
    if action in {"speak", "say", "tts"}:
        res = await asyncio.to_thread(
            speak_text,
            str(task.get("text") or ""),
            str(task.get("voice") or "auto"),
            _parse_speech_rate(task.get("rate"), 185),
        )
        return {"agent": "Voice Agent", "status": "completed" if res["status"] in {"speaking", "stopped"} else res["status"], "result": res}
    if action in {"stop", "mute"}:
        res = await asyncio.to_thread(stop_speaking)
        return {"agent": "Voice Agent", "status": "completed" if res["status"] == "stopped" else res["status"], "result": res}
    if action in {"voices", "list_voices"}:
        voices = await asyncio.to_thread(list_voices)
        return {"agent": "Voice Agent", "status": "completed", "result": {"count": len(voices), "voices": voices}}
    if action in {"status"}:
        return {"agent": "Voice Agent", "status": "completed", "result": get_voice_status()}
    return {"agent": "Voice Agent", "status": "rejected", "result": f"Unsupported voice action: {action}"}


if __name__ == "__main__":
    assert speak_text("")["status"] == "rejected"
    assert _parse_speech_rate("medium") == 185
    assert _parse_speech_rate("fast") == 225
    assert _parse_speech_rate("slow") == 150
    assert _parse_speech_rate(210) == 210
    assert _parse_speech_rate(999) == 320
    assert _pick_voice_for_text("नमस्ते जार्विस", "auto") == HINDI_VOICE
    assert _pick_voice_for_text("Hello JARVIS", "auto") == INDIA_EN_VOICE
    assert _pick_edge_voice_for_text("नमस्ते") == EDGE_HINDI_VOICE
    assert isinstance(list_voices(5), list)
    print("All voice_agent self-tests passed.", get_voice_status())
