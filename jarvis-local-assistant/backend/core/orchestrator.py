"""Central JARVIS AI Orchestrator coordinating all 12 intelligence subsystems."""

from __future__ import annotations

from typing import Any

from backend.automation.browser import BrowserController
from backend.automation.files import FilesController
from backend.automation.mac_apps import MacAppsController
from backend.automation.shortcuts import ShortcutsController
from backend.core.config import settings
from backend.core.intent_router import IntentRouter
from backend.core.planner import TaskPlanner
from backend.intelligence.model_router import ModelRouter
from backend.intelligence.responses_client import ResponsesClient
from backend.memory.database import MemoryDatabase
from backend.memory.retrieval import MemoryRetriever
from backend.research.research_agent import ResearchAgent
from backend.security.approvals import ApprovalQueue
from backend.security.permissions import PermissionManager
from backend.voice.audio_manager import AudioManager
from backend.voice.realtime_client import RealtimeVoiceClient
from backend.voice.wake_word import WakeWordDetector


class JarvisOrchestrator:
    """Central brain coordinating voice, intent, planning, memory, research, automation, and security."""

    def __init__(self) -> None:
        self.intent_router = IntentRouter()
        self.planner = TaskPlanner()
        self.model_router = ModelRouter()
        self.responses = ResponsesClient()

        self.permissions = PermissionManager()
        self.approvals = ApprovalQueue()

        self.memory_db = MemoryDatabase()
        self.memory_retriever = MemoryRetriever(self.memory_db)

        self.realtime_voice = RealtimeVoiceClient()
        self.wake_word = WakeWordDetector()
        self.audio = AudioManager()

        self.mac_apps = MacAppsController(self.permissions)
        self.files = FilesController(permissions=self.permissions)
        self.browser = BrowserController(self.approvals, self.permissions)
        self.shortcuts = ShortcutsController(self.approvals, self.permissions)
        self.research = ResearchAgent()

    async def handle_command(self, text: str, prefer_cloud: bool = False, dry_run: bool = False) -> dict[str, Any]:
        intent = self.intent_router.classify(text)
        model_choice = self.model_router.select(intent, prefer_cloud=prefer_cloud)
        plan = self.planner.build_plan(text, intent, model_choice.model)

        self.memory_db.log_turn("user", text, intent=intent.intent)
        context = self.memory_retriever.search(text, limit=3)

        result: dict[str, Any]
        if intent.is_interruption:
            result = {"action": "interrupt", "audio": self.audio.interrupt("voice_stop_command")}
        elif intent.intent == "open_app":
            result = self.mac_apps.open_app(intent.target, dry_run=dry_run)
        elif intent.intent == "file_task":
            result = self.files.find_files(text)
        elif intent.intent == "memory_recall":
            result = {"ok": True, "memories": context}
        elif intent.intent == "shortcut":
            result = {"ok": True, "available_shortcuts": self.shortcuts.list_shortcuts()}
        elif intent.intent == "system_status":
            result = self.architecture_status()
        elif intent.intent == "research":
            result = self.research.search(text)
        else:
            llm_out = await self.responses.generate(
                prompt=text,
                model=model_choice.model,
                system_prompt="You are JARVIS, a concise, intelligent desktop assistant.",
            )
            result = llm_out

        return {
            "ok": True,
            "intent": intent.intent,
            "subsystem": intent.subsystem,
            "model": {
                "provider": model_choice.provider,
                "name": model_choice.model,
                "role": model_choice.role,
                "reason": model_choice.reason,
            },
            "plan": [step.__dict__ for step in plan.steps],
            "context_hits": len(context),
            "result": result,
        }

    def architecture_status(self) -> dict[str, Any]:
        return {
            "version": settings.app_version,
            "fast_mode": settings.fast_mode,
            "always_awake": settings.always_awake,
            "cloud_configured": settings.cloud_configured,
            "subsystems": {
                "1_voice_engine": self.realtime_voice.get_status(),
                "2_brain_engine": {
                    "planner": settings.ollama_planner_model,
                    "coding": settings.ollama_coding_model,
                    "synthesis": settings.ollama_synthesis_model,
                    "cloud_reasoning": settings.openai_reasoning_model or None,
                },
                "3_memory_engine": self.memory_retriever.get_status(),
                "4_vision_engine": {"status": "ready_via_existing_app_backend"},
                "5_research_engine": {"provider": "ddgs", "status": "ready"},
                "6_computer_engine": {"allowlisted_apps": True, "workspace_scoped_files": True},
                "7_automation_engine": {"shortcuts": list(self.shortcuts.list_shortcuts().keys())},
                "8_knowledge_engine": {"workspace_dir": str(settings.workspace_dir)},
                "9_security_engine": {
                    "audit_log": str(settings.audit_log_path),
                    "pending_approvals": len(self.approvals.list_pending()),
                },
                "10_integration_engine": {"openai_cloud": settings.cloud_configured},
                "11_emotion_conversation": {"languages": list(settings.default_languages)},
                "12_monitoring_engine": {"audio": self.audio.snapshot()},
            },
        }


orchestrator = JarvisOrchestrator()
