"""Multi-step task planner for JARVIS Local Assistant."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .intent_router import IntentResult


@dataclass
class PlanStep:
    step_number: int
    action: str
    module: str
    description: str
    requires_approval: bool = False
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskPlan:
    goal: str
    intent: str
    steps: list[PlanStep] = field(default_factory=list)
    selected_model: str = ""


class TaskPlanner:
    """Builds structured, auditable multi-step execution plans before running actions."""

    def build_plan(self, goal: str, intent_result: IntentResult, selected_model: str) -> TaskPlan:
        steps: list[PlanStep] = [
            PlanStep(
                step_number=1,
                action="retrieve_context",
                module="memory.retrieval",
                description="Fetch relevant short-term, episodic, and project context.",
                params={"query": goal},
            )
        ]

        if intent_result.intent == "open_app":
            steps.append(
                PlanStep(
                    step_number=2,
                    action="open_application",
                    module="automation.mac_apps",
                    description=f"Open allowlisted macOS app: {intent_result.target}.",
                    params={"app_name": intent_result.target},
                )
            )
        elif intent_result.intent == "file_task":
            steps.append(
                PlanStep(
                    step_number=2,
                    action="inspect_files",
                    module="automation.files",
                    description="Search workspace files safely (read-only by default).",
                    params={"query": goal},
                )
            )
        elif intent_result.intent == "research":
            steps.extend(
                [
                    PlanStep(
                        step_number=2,
                        action="search_web",
                        module="research.research_agent",
                        description="Query search providers and rank relevant sources.",
                        params={"query": goal},
                    ),
                    PlanStep(
                        step_number=3,
                        action="synthesize",
                        module="intelligence.responses_client",
                        description="Synthesize cited answer using deep reasoning/synthesis model.",
                        params={"model": selected_model},
                    ),
                ]
            )
        elif intent_result.intent == "shortcut":
            steps.append(
                PlanStep(
                    step_number=2,
                    action="run_shortcut",
                    module="automation.shortcuts",
                    description="Run an allowlisted workflow or schedule reminder.",
                    requires_approval=True,
                    params={"command": goal},
                )
            )
        elif intent_result.intent == "interrupt":
            steps = [
                PlanStep(
                    step_number=1,
                    action="stop_audio",
                    module="voice.audio_manager",
                    description="Stop active TTS playback immediately (barge-in).",
                )
            ]
        else:
            steps.append(
                PlanStep(
                    step_number=2,
                    action="generate_response",
                    module="intelligence.responses_client",
                    description=f"Generate response with {selected_model}.",
                    params={"model": selected_model, "prompt": goal},
                )
            )

        return TaskPlan(
            goal=goal,
            intent=intent_result.intent,
            steps=steps,
            selected_model=selected_model,
        )
