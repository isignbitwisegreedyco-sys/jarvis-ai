"""Architecture and module smoke tests for the modular JARVIS Local Assistant."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from backend.core.intent_router import IntentRouter
from backend.core.orchestrator import orchestrator
from backend.core.project_intelligence import inspect_project
from backend.core.roadmap_checklist import get_roadmap_summary, run_acceptance_checks
from backend.intelligence.model_router import ModelRouter
from backend.memory.database import MemoryDatabase
from backend.memory.retrieval import MemoryRetriever
from backend.security.approvals import ApprovalQueue
from backend.security.permissions import PermissionManager
from backend.voice.wake_word import WakeWordDetector


class JarvisArchitectureTests(unittest.TestCase):
    def test_intent_and_model_routing(self) -> None:
        intent_router = IntentRouter()
        model_router = ModelRouter()

        compare_intent = intent_router.classify("analyze and compare React vs Vue")
        self.assertEqual(compare_intent.intent, "compare_or_analyze")
        compare_model = model_router.select(compare_intent)
        self.assertEqual(compare_model.model, "qwen2.5:7b-instruct")

        code_intent = intent_router.classify("write a python function to sort a list")
        self.assertEqual(code_intent.intent, "coding")
        code_model = model_router.select(code_intent)
        self.assertEqual(code_model.model, "qwen2.5-coder:7b")

        stop_intent = intent_router.classify("Wait, stop talking")
        self.assertTrue(stop_intent.is_interruption)

    def test_wake_word_detection(self) -> None:
        detector = WakeWordDetector()
        res = detector.detect_in_text("Hey JARVIS open VS Code")
        self.assertTrue(res.detected)
        self.assertEqual(res.remainder, "open VS Code")

    def test_memory_database_and_retrieval(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = MemoryDatabase(Path(tmp) / "test_memory.db")
            db.save_memory("project", "research_agent", "Testing relevance ranking for search providers", "jarvis,research")
            retriever = MemoryRetriever(db)
            hits = retriever.search("research relevance ranking")
            self.assertEqual(len(hits), 1)
            self.assertEqual(hits[0]["key"], "research_agent")

    def test_security_allowlist_and_approvals(self) -> None:
        perms = PermissionManager()
        self.assertEqual(perms.is_app_allowed("vs code"), "Visual Studio Code")
        self.assertIsNone(perms.is_app_allowed("arbitrary_binary"))
        self.assertTrue(perms.requires_approval("submit_form"))

        queue = ApprovalQueue()
        req = queue.request("submit_form", "Submit test form", {"url": "https://example.com"})
        self.assertEqual(len(queue.list_pending()), 1)
        resolved = queue.resolve(req["id"], approved=True)
        self.assertEqual(resolved["status"], "approved")
        self.assertEqual(len(queue.list_pending()), 0)

    def test_browser_field_extraction_and_approval_gate(self) -> None:
        html = '<form><input type="text" name="email" placeholder="Email"><textarea name="notes"></textarea></form>'
        fields = orchestrator.browser.extract_fields(html)
        self.assertEqual(len(fields), 2)
        plan = orchestrator.browser.plan_form_submission("https://example.com", {"email": "a@b.com"})
        self.assertTrue(plan["requires_approval"])
        self.assertEqual(plan["status"], "awaiting_user_approval")
        blocked = asyncio.run(orchestrator.browser.execute_approved_submission(plan["approval"]["id"]))
        self.assertFalse(blocked["ok"])
        self.assertIn("blocked", blocked["error"].lower())

    def test_orchestrator_dry_run_and_status(self) -> None:
        res = asyncio.run(orchestrator.handle_command("open VS Code", dry_run=True))
        self.assertEqual(res["intent"], "open_app")
        self.assertTrue(res["result"]["ok"])
        self.assertTrue(res["result"]["dry_run"])

        status = orchestrator.architecture_status()
        self.assertEqual(len(status["subsystems"]), 12)

    def test_long_term_memory_policy_and_roadmap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = MemoryDatabase(Path(tmp) / "policy_memory.db")
            self.assertIsNone(db.remember_with_policy("long_term", "noise", "ok"))
            saved = db.remember_with_policy("long_term", "tone", "Prefer concise answers in Hinglish")
            self.assertIsNotNone(saved)
            self.assertTrue(db.delete_memory(saved["id"]))

        roadmap = get_roadmap_summary()
        self.assertEqual(len(roadmap["stages"]), 10)
        self.assertGreater(roadmap["completed_items"], 50)

        bench = run_acceptance_checks()
        self.assertEqual(bench["destructive_actions_without_confirmation"], 0)
        self.assertGreaterEqual(bench["tool_selection_accuracy_pct"], 95.0)

        proj = inspect_project()
        self.assertEqual(len(proj["missing_subsystems"]), 0)


if __name__ == "__main__":
    unittest.main()
