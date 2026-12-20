"""Optional hybrid cloud reasoning adapter for JARVIS AI.

Uses standard `httpx` (zero extra dependencies). When `OPENAI_API_KEY` is set in
the environment or `JARVIS AI/.env`, routes complex reasoning/chat to the
configured cloud model. When unset or offline, returns `None` cleanly so JARVIS
falls back immediately to local Ollama with zero errors.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import httpx

from paths import JARVIS_ROOT

_ENV_LOADED = False


def load_local_env() -> None:
    """Lightweight .env loader (does not overwrite already-set env vars)."""
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    for env_path in (JARVIS_ROOT / ".env", JARVIS_ROOT / "app" / ".env"):
        if not env_path.is_file():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                key = k.strip()
                val = v.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
        except Exception:
            pass


def cloud_status() -> dict[str, Any]:
    load_local_env()
    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    model = os.environ.get("JARVIS_CLOUD_MODEL", "").strip()
    base_url = os.environ.get("JARVIS_CLOUD_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    return {
        "configured": bool(api_key and model),
        "has_api_key": bool(api_key),
        "model": model or None,
        "base_url": base_url,
    }


async def call_cloud_chat(
    messages: list[dict[str, str]],
    *,
    json_mode: bool = False,
    temperature: float = 0.2,
    timeout: float = 25.0,
) -> str | None:
    """Call configured OpenAI-compatible cloud endpoint, returning text or None to fall back."""
    st = cloud_status()
    if not st["configured"]:
        return None

    api_key = os.environ.get("OPENAI_API_KEY", "").strip()
    url = f"{st['base_url']}/chat/completions"
    payload: dict[str, Any] = {
        "model": st["model"],
        "messages": messages,
        "temperature": temperature,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            return None
        content = str((choices[0].get("message") or {}).get("content") or "").strip()
        return content or None
    except Exception:
        return None


if __name__ == "__main__":
    st = cloud_status()
    assert isinstance(st["configured"], bool)
    assert "base_url" in st
    print("cloud_brain self-test passed:", st)
