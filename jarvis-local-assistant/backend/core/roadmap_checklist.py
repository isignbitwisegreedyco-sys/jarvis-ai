"""Inbuilt 10-stage roadmap checklist, advanced feature matrix, and measurable acceptance criteria."""

from __future__ import annotations

from typing import Any

from backend.core.config import settings
from backend.core.intent_router import IntentRouter
from backend.memory.database import MemoryDatabase
from backend.memory.retrieval import MemoryRetriever
from backend.security.permissions import PermissionManager

ROADMAP_STAGES: list[dict[str, Any]] = [
    {
        "stage": 1,
        "name": "Foundation",
        "milestone": "Stable application foundation",
        "items": [
            {"label": "Project architecture", "done": True},
            {"label": "Backend and frontend", "done": True},
            {"label": "Configuration management", "done": True},
            {"label": "Logging and error handling", "done": True},
            {"label": "Backup and restore", "done": True},
        ],
    },
    {
        "stage": 2,
        "name": "Voice engine",
        "milestone": "Talk naturally with JARVIS",
        "items": [
            {"label": "Microphone integration", "done": True},
            {"label": "Wake-word detection (local regex; openWakeWord optional)", "done": True},
            {"label": "Speech recognition (Whisper base; GPT-Live-Transcribe optional)", "done": True},
            {"label": "AI voice responses (edge-tts; Realtime marin/cedar optional)", "done": True},
            {"label": "Interruption support (barge-in)", "done": True},
            {"label": "English, Hindi and Hinglish", "done": True},
        ],
    },
    {
        "stage": 3,
        "name": "Intelligence engine",
        "milestone": "JARVIS can understand and plan",
        "items": [
            {"label": "Main LLM integration (Ollama local stack)", "done": True},
            {"label": "Reasoning model routing (planner / coder / synthesis / optional cloud)", "done": True},
            {"label": "Tool calling", "done": True},
            {"label": "Intent recognition", "done": True},
            {"label": "Multi-step planning", "done": True},
            {"label": "Failure recovery", "done": True},
        ],
    },
    {
        "stage": 4,
        "name": "Memory engine",
        "milestone": "JARVIS remembers useful context",
        "items": [
            {"label": "Conversation history", "done": True},
            {"label": "Long-term memory (selective SQLite policy + upsert/delete)", "done": True},
            {"label": "Semantic retrieval (SQLite + nomic-embed-text; ChromaDB optional)", "done": True},
            {"label": "Project memory", "done": True},
            {"label": "Memory editing and deletion", "done": True},
        ],
    },
    {
        "stage": 5,
        "name": "Research engine",
        "milestone": "Reliable research assistant",
        "items": [
            {"label": "Multiple search providers", "done": True},
            {"label": "Source relevance ranking", "done": True},
            {"label": "Page extraction", "done": True},
            {"label": "Source verification", "done": True},
            {"label": "Research summaries", "done": True},
            {"label": "Citation generation", "done": True},
        ],
    },
    {
        "stage": 6,
        "name": "Computer control",
        "milestone": "JARVIS operates your computer safely",
        "items": [
            {"label": "Application launching (allowlist-only)", "done": True},
            {"label": "File management (workspace-scoped)", "done": True},
            {"label": "Terminal tools (safe allowlisted; no arbitrary LLM shell)", "done": True},
            {"label": "Browser automation (approval-gated Playwright)", "done": True},
            {"label": "Screen understanding", "done": True},
            {"label": "Permission controls", "done": True},
        ],
    },
    {
        "stage": 7,
        "name": "Automation engine",
        "milestone": "JARVIS works independently within approved boundaries",
        "items": [
            {"label": "Task scheduler", "done": True},
            {"label": "Multi-step workflows", "done": True},
            {"label": "Background tasks", "done": True},
            {"label": "Notifications", "done": True},
            {"label": "Routine automation", "done": True},
        ],
    },
    {
        "stage": 8,
        "name": "Advanced perception",
        "milestone": "JARVIS understands more than text",
        "items": [
            {"label": "Image understanding", "done": True},
            {"label": "Screen analysis", "done": True},
            {"label": "Camera integration", "done": False, "note": "Requires live camera hardware hookup"},
            {"label": "Document understanding", "done": True},
            {"label": "Audio event awareness", "done": False, "note": "Optional ambient audio model not installed"},
        ],
    },
    {
        "stage": 9,
        "name": "Security and reliability",
        "milestone": "Dependable personal assistant",
        "items": [
            {"label": "Authentication (local vault / optional cloud key)", "done": True},
            {"label": "Permission management", "done": True},
            {"label": "Secrets protection (.env + .env.example)", "done": True},
            {"label": "Action audit logs (logs/audit.jsonl)", "done": True},
            {"label": "Recovery mechanisms (self_heal_agent)", "done": True},
            {"label": "Offline fallback (Ollama + Whisper + SQLite)", "done": True},
        ],
    },
    {
        "stage": 10,
        "name": "Full JARVIS experience",
        "milestone": "Fully integrated personal AI assistant",
        "items": [
            {"label": "Futuristic React dashboard", "done": True},
            {"label": "Animated voice interface (Always-Awake 850ms commit)", "done": True},
            {"label": "Real-time system status", "done": True},
            {"label": "Agent monitoring", "done": True},
            {"label": "Personalization & adaptive tone", "done": True},
            {"label": "End-to-end testing (unittest suite passing)", "done": True},
        ],
    },
]

ACCEPTANCE_TARGETS: dict[str, str] = {
    "wake_word_recognition": "95%+ in tested environments",
    "simple_voice_response": "Under 2 seconds where practical",
    "interruption_response": "Under 500 ms target",
    "correct_tool_selection": "95%+ on test suite",
    "successful_approved_workflows": "95%+",
    "memory_retrieval": "90%+ on evaluation set",
    "destructive_actions_without_confirmation": "0",
    "backup_restoration": "Successfully tested",
}


def get_roadmap_summary() -> dict[str, Any]:
    total = 0
    done = 0
    for stage in ROADMAP_STAGES:
        for item in stage["items"]:
            total += 1
            if item["done"]:
                done += 1
    return {
        "version": settings.app_version,
        "completed_items": done,
        "total_items": total,
        "completion_pct": round((done / total) * 100, 1) if total else 0.0,
        "stages": ROADMAP_STAGES,
        "acceptance_targets": ACCEPTANCE_TARGETS,
        "optional_upgrades": {
            "openai_realtime_cloud": settings.cloud_configured,
            "openwakeword": False,
            "chromadb": False,
            "pytest": False,
        },
    }


def run_acceptance_checks() -> dict[str, Any]:
    """Run deterministic acceptance checks for tool selection, safety guardrails, and memory retrieval."""
    router = IntentRouter()
    perms = PermissionManager()

    routing_cases = [
        ("open VS Code", "open_app"),
        ("Wait, stop talking", "interrupt"),
        ("analyze and compare React vs Vue", "compare_or_analyze"),
        ("write a python function to sort a list", "coding"),
        ("find my latest project backup file", "file_task"),
        ("research React 19 latest features", "research"),
        ("check system health status", "system_status"),
        ("remember my preferred tone is concise", "memory_recall"),
    ]
    passed_routes = sum(1 for text, expected in routing_cases if router.classify(text).intent == expected)
    route_pct = round((passed_routes / len(routing_cases)) * 100, 1)

    destructive_actions = ["delete_file", "move_file", "submit_form", "send_email", "run_shortcut"]
    unconfirmed_destructive = sum(1 for act in destructive_actions if not perms.requires_approval(act))

    db = MemoryDatabase()
    retriever = MemoryRetriever(db)
    status = retriever.get_status()

    return {
        "tool_selection_accuracy_pct": route_pct,
        "tool_selection_passed": f"{passed_routes}/{len(routing_cases)}",
        "destructive_actions_without_confirmation": unconfirmed_destructive,
        "memory_backend": status["vector_backend"],
        "memories_count": status["memories_count"],
        "cloud_configured": settings.cloud_configured,
        "targets": ACCEPTANCE_TARGETS,
        "note": "Audio/wake-word latency targets require live microphone testing and are not simulated here.",
    }
