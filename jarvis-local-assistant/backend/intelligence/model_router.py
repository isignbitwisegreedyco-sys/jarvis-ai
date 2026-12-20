"""Model stack router separating fast voice/planner, coding, research, and cloud reasoning."""

from __future__ import annotations

from dataclasses import dataclass

from backend.core.config import settings
from backend.core.intent_router import IntentResult


@dataclass(frozen=True)
class ModelSelection:
    provider: str
    model: str
    role: str
    reason: str


class ModelRouter:
    """Selects the fastest capable model for each intent on MacBook Air M1 + optional cloud."""

    def select(self, intent: IntentResult, prefer_cloud: bool = False) -> ModelSelection:
        if prefer_cloud and settings.cloud_configured and settings.openai_reasoning_model and intent.requires_reasoning:
            return ModelSelection(
                provider="openai_responses",
                model=settings.openai_reasoning_model,
                role="cloud_reasoning",
                reason="Complex reasoning routed to configured cloud Responses API model.",
            )

        if intent.intent == "coding":
            return ModelSelection(
                provider="ollama",
                model=settings.ollama_coding_model,
                role="coding",
                reason="Code generation/debugging routed to local coding model.",
            )

        if intent.intent in {"research", "compare_or_analyze"}:
            if settings.fast_mode:
                return ModelSelection(
                    provider="ollama",
                    model=settings.ollama_planner_model,
                    role="planner_fast",
                    reason="fast_mode enabled: staying on planner model to avoid heavy swap.",
                )
            return ModelSelection(
                provider="ollama",
                model=settings.ollama_synthesis_model,
                role="synthesis",
                reason="Deep synthesis routed to gemma4:12b.",
            )

        return ModelSelection(
            provider="ollama",
            model=settings.ollama_planner_model,
            role="planner",
            reason="Default low-latency conversational/planning model.",
        )
