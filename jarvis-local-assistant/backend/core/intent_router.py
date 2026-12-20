"""Intent recognition and routing across JARVIS subsystems."""

from __future__ import annotations

import re
from dataclasses import dataclass

_COMPARISON_RE = re.compile(r"\b(compare|vs\.?|versus|difference between|pros and cons|which is better)\b", re.I)
_CODE_TASK_RE = re.compile(
    r"\b(write|fix|debug|refactor|implement|generate|unit test|code|function|class|script|python|javascript|typescript|sql|api endpoint|bug|traceback)\b",
    re.I,
)
_RESEARCH_RE = re.compile(r"\b(search|research|look up|latest|news|find sources|browse|verify|citation)\b", re.I)
_APP_RE = re.compile(r"\b(open|launch|start|quit|close)\s+(vs code|vscode|safari|chrome|finder|terminal|notes|calendar|music|slack|spotify)\b", re.I)
_FILE_RE = re.compile(r"\b(find|locate|list|backup|read|organize|rename)\b.*\b(file|files|folder|directory|backup|project|resume|report)\b", re.I)
_SHORTCUT_RE = re.compile(r"\b(shortcut|routine|workflow|startup routine|reminder|notify|notification)\b", re.I)
_MEMORY_RE = re.compile(r"\b(remember|recall|continue my project|what did we|my preference|last time|history)\b", re.I)
_VOICE_STOP_RE = re.compile(r"^\s*(wait|stop|hold on|ruko|band karo|quiet|cancel)\b", re.I)
_STATUS_RE = re.compile(r"\b(status|health|version|cpu|memory usage|diagnostics|system check)\b", re.I)


@dataclass(frozen=True)
class IntentResult:
    intent: str
    subsystem: str
    requires_reasoning: bool
    is_interruption: bool = False
    target: str = ""
    confidence: float = 0.8


class IntentRouter:
    """Routes natural-language instructions (English/Hindi/Hinglish) to the right subsystem."""

    def classify(self, text: str) -> IntentResult:
        cleaned = (text or "").strip()
        if not cleaned:
            return IntentResult(intent="empty", subsystem="conversation", requires_reasoning=False, confidence=1.0)

        if _VOICE_STOP_RE.search(cleaned):
            return IntentResult(intent="interrupt", subsystem="voice", requires_reasoning=False, is_interruption=True, confidence=0.98)

        if _APP_RE.search(cleaned):
            match = _APP_RE.search(cleaned)
            return IntentResult(intent="open_app", subsystem="automation.mac_apps", requires_reasoning=False, target=match.group(2), confidence=0.95)

        if _SHORTCUT_RE.search(cleaned):
            return IntentResult(intent="shortcut", subsystem="automation.shortcuts", requires_reasoning=False, confidence=0.9)

        if _MEMORY_RE.search(cleaned):
            return IntentResult(intent="memory_recall", subsystem="memory", requires_reasoning=False, confidence=0.9)

        if _STATUS_RE.search(cleaned):
            return IntentResult(intent="system_status", subsystem="monitoring", requires_reasoning=False, confidence=0.92)

        if _FILE_RE.search(cleaned):
            return IntentResult(intent="file_task", subsystem="automation.files", requires_reasoning=False, confidence=0.88)

        # Comparison queries stay on the planner/synthesis model even when they mention frameworks like React or Python.
        if _COMPARISON_RE.search(cleaned):
            return IntentResult(intent="compare_or_analyze", subsystem="intelligence", requires_reasoning=True, confidence=0.9)

        if _RESEARCH_RE.search(cleaned):
            return IntentResult(intent="research", subsystem="research", requires_reasoning=True, confidence=0.9)

        if _CODE_TASK_RE.search(cleaned):
            return IntentResult(intent="coding", subsystem="intelligence", requires_reasoning=True, confidence=0.9)

        return IntentResult(intent="conversation", subsystem="intelligence", requires_reasoning=len(cleaned.split()) > 18, confidence=0.7)
