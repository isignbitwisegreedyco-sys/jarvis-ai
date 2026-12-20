"""Voice API routes (Realtime session config, wake word, barge-in)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from backend.core.orchestrator import orchestrator

router = APIRouter(prefix="/api/voice", tags=["voice"])


class WakeRequest(BaseModel):
    transcript: str


class SessionRequest(BaseModel):
    voice: str | None = None


@router.get("/status")
def voice_status() -> dict:
    return {
        "realtime": orchestrator.realtime_voice.get_status(),
        "audio": orchestrator.audio.snapshot(),
    }


@router.post("/session")
def create_voice_session(body: SessionRequest) -> dict:
    cfg = orchestrator.realtime_voice.build_session_config(voice=body.voice)
    return cfg.__dict__


@router.post("/wake")
def check_wake_word(body: WakeRequest) -> dict:
    res = orchestrator.wake_word.detect_in_text(body.transcript)
    return res.__dict__


@router.post("/interrupt")
def interrupt_speaking() -> dict:
    return orchestrator.audio.interrupt("api_barge_in")
