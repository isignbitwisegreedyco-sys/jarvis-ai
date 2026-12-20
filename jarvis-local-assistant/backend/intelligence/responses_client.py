"""Hybrid reasoning client supporting OpenAI Responses API (optional) and local Ollama."""

from __future__ import annotations

from typing import Any

import httpx

from backend.core.config import settings


class ResponsesClient:
    """Calls OpenAI Responses API when configured, otherwise falls back cleanly to Ollama."""

    async def generate(self, prompt: str, model: str | None = None, system_prompt: str = "") -> dict[str, Any]:
        target_model = model or settings.ollama_planner_model

        if settings.cloud_configured and settings.openai_reasoning_model and target_model == settings.openai_reasoning_model:
            try:
                return await self._call_openai_responses(prompt, target_model, system_prompt)
            except Exception as exc:
                fallback_model = settings.ollama_planner_model
                local = await self._call_ollama(prompt, fallback_model, system_prompt)
                local["fallback_reason"] = f"Cloud request failed: {exc}"
                return local

        return await self._call_ollama(prompt, target_model, system_prompt)

    async def _call_openai_responses(self, prompt: str, model: str, system_prompt: str) -> dict[str, Any]:
        payload: dict[str, Any] = {"model": model, "input": prompt}
        if system_prompt:
            payload["instructions"] = system_prompt
        headers = {
            "Authorization": f"Bearer {settings.openai_api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post("https://api.openai.com/v1/responses", json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        text = data.get("output_text") or ""
        return {"provider": "openai_responses", "model": model, "text": text, "ok": True}

    async def _call_ollama(self, prompt: str, model: str, system_prompt: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": 420 if settings.fast_mode else 768},
        }
        if system_prompt:
            payload["system"] = system_prompt
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(f"{settings.ollama_base_url}/api/generate", json=payload)
                resp.raise_for_status()
                data = resp.json()
            return {"provider": "ollama", "model": model, "text": data.get("response", "").strip(), "ok": True}
        except Exception as exc:
            return {
                "provider": "ollama",
                "model": model,
                "text": "",
                "ok": False,
                "error": f"Ollama unavailable at {settings.ollama_base_url}: {exc}",
            }
