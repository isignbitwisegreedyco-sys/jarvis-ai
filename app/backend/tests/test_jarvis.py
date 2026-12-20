"""End-to-end verification tests for repaired JARVIS Local Assistant modules."""

from __future__ import annotations

import asyncio
import datetime
import pathlib
import sys
import tempfile

BACKEND_DIR = pathlib.Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app as jarvis_app
import coordinator
import developer_agent
import document_agent
import jarvis_guard
import safety_manager
import scheduler_agent
import self_heal_agent
import semantic_memory
import skills_registry
import vision_agent
import voice_agent


def test_guard_routing_and_hallucinations() -> None:
    assert jarvis_guard.route("open my edge browser") == ("open_app", "Microsoft Edge")
    assert jarvis_guard.route("open microsoft edge") == ("open_app", "Microsoft Edge")
    assert jarvis_guard.route("open calculator") == ("open_app", "Calculator")
    assert jarvis_guard.route("edge browser and play YouTube") == ("open_url", "https://www.youtube.com")
    assert jarvis_guard.route("remember that my favorite IDE is VS Code") == (
        "remember",
        "my favorite IDE is VS Code",
    )
    assert jarvis_guard.clean_transcript("Thank you very much") is None
    assert jarvis_guard.clean_transcript("जारारारारार") is None
    assert jarvis_guard.clean_transcript("नमस्ते जार्विस") == "नमस्ते जार्विस"


def test_voice_rate_parsing_and_synthesis_flag() -> None:
    assert voice_agent._parse_speech_rate("medium") == 185
    assert voice_agent._parse_speech_rate("fast") == 225
    assert voice_agent._parse_speech_rate("slow") == 150
    assert voice_agent._parse_speech_rate(None) == 205
    assert voice_agent._parse_speech_rate(200) == 200
    assert voice_agent._parse_speech_rate(999) == 320
    assert voice_agent._parse_speech_rate("invalid") == 205


def test_document_pdf_xml_escape() -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_pdf_test_") as tmp:
        out = pathlib.Path(tmp) / "test_amp.pdf"
        document_agent.create_pdf(out, "React & TypeScript <Guide>", "Line with & and <tags> and > arrows.")
        assert out.exists() and out.stat().st_size > 500
        text = document_agent.extract_document_text(out)
        assert "React & TypeScript" in text


def test_orchestrator_augment_and_outcome() -> None:
    t1 = jarvis_app.augment_plan_tasks(
        "Research React 19 features and save a summary report as react19_report.md",
        [{"agent": "research", "action": "search", "query": "React 19 features"}],
    )
    assert len(t1) == 2 and t1[1]["agent"] == "document" and t1[1]["filename"] == "react19_report.md"

    t2 = jarvis_app.augment_plan_tasks(
        "Create a python script hello.py that prints hello world and check its syntax",
        [{"agent": "developer", "action": "syntax_check", "filename": "hello.py"}],
    )
    assert len(t2) == 2 and t2[0]["action"] == "create_file" and t2[1]["action"] == "syntax_check"

    t3 = jarvis_app.augment_plan_tasks("What is the latest Python version?", [])
    assert len(t3) == 1 and t3[0]["agent"] == "research"

    st_fail, msg_fail = jarvis_app.summarize_execution_outcome(
        "Saved your note.",
        [{"agent": "File Agent", "status": "failed", "result": "Disk error"}],
    )
    assert st_fail == "failed" and "failed" in msg_fail.lower()

    st_app, msg_app = jarvis_app.summarize_execution_outcome(
        "Deleted file.",
        [{"agent": "File Agent", "status": "needs_approval", "result": "Queued for approval"}],
    )
    assert st_app == "needs_approval" and "approval" in msg_app.lower()


def test_safety_approvals_roundtrip() -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_approval_test_") as tmp:
        db = pathlib.Path(tmp) / "approvals.db"
        item = safety_manager.create_approval(
            agent="file",
            action="delete_file",
            description="Delete temp.txt",
            payload={"filename": "temp.txt"},
            db_path=db,
        )
        pending = safety_manager.list_approvals("pending", db_path=db)
        assert len(pending) == 1 and pending[0]["id"] == item["id"]
        assert safety_manager.update_approval_status(item["id"], "rejected", "Nope", db_path=db) is True
        assert safety_manager.list_approvals("pending", db_path=db) == []


def test_scheduler_due_logic_and_record() -> None:
    now = datetime.datetime(2026, 12, 19, 10, 0, tzinfo=datetime.timezone.utc).astimezone()
    with tempfile.TemporaryDirectory(prefix="jarvis_sched_test_") as tmp:
        db = pathlib.Path(tmp) / "sched.db"
        item = scheduler_agent.create_automation("Test", "List files", cadence="daily", run_at=None, db_path=db)
        assert scheduler_agent.is_automation_due(item, now=now) is True
        assert scheduler_agent.record_automation_run(item["id"], "completed", "ok", db_path=db) is True
        updated = scheduler_agent.get_automation(item["id"], db_path=db)
        assert updated is not None and updated["run_count"] == 1 and updated["last_status"] == "completed"


def test_developer_js_syntax_check() -> None:
    with tempfile.TemporaryDirectory(prefix="jarvis_dev_js_") as tmp:
        good = pathlib.Path(tmp) / "ok.cjs"
        bad = pathlib.Path(tmp) / "bad.cjs"
        good.write_text("const x = 42;\nmodule.exports = x;\n", encoding="utf-8")
        bad.write_text("const x = (\n", encoding="utf-8")
        assert developer_agent.check_syntax(good)["valid"] is True
        assert developer_agent.check_syntax(bad)["valid"] is False


def test_self_heal_checks_real_memory_db() -> None:
    db_check = self_heal_agent._check_sqlite_dbs()
    assert db_check["ok"] is True
    assert db_check["databases"]["jarvis_memory.db"].startswith("ok") and "jarvis_memory.db" in db_check["databases"]["jarvis_memory.db"]


def test_memory_agent_and_coordinator_registry() -> None:
    assert "memory" in {s["agent"] for s in coordinator.coordinator.get_snapshot()}
    assert skills_registry.get_skill("memory_manager") is not None

    async def _run() -> None:
        res = await jarvis_app.run_memory_agent({"action": "list"})
        assert res["agent"] == "Memory Agent" and res["status"] == "completed"

    asyncio.run(_run())


def test_semantic_memory_and_model_roles() -> None:
    assert round(semantic_memory.cosine_similarity([1.0, 0.0], [1.0, 0.0]), 4) == 1.0
    assert round(semantic_memory.cosine_similarity([1.0, 0.0], [0.0, 1.0]), 4) == 0.0
    assert jarvis_app.get_model_for_role("planner") == "qwen2.5:7b-instruct"
    assert jarvis_app.get_model_for_role("coding") == "qwen2.5-coder:7b"
    assert jarvis_app.get_model_for_role("synthesis") == "gemma4:12b"
    assert jarvis_app.get_model_for_role("embedding") == "nomic-embed-text"
    assert developer_agent._strip_code_fences("```python\nprint(1)\n```") == "print(1)\n"


def test_vision_and_voice_web_navigation() -> None:
    assert "vision" in {s["agent"] for s in coordinator.coordinator.get_snapshot()}
    assert skills_registry.get_skill("screen_vision") is not None
    assert jarvis_guard.route("what is on my screen?")[0] == "inspect_screen"
    assert jarvis_guard.route("screen dekho")[0] == "inspect_screen"
    assert jarvis_guard.route("read this website")[0] == "read_active_tab"
    assert jarvis_guard.route("search react hooks on youtube") == (
        "open_url",
        "https://www.youtube.com/results?search_query=react+hooks",
    )
    assert jarvis_guard.route("open react.dev") == ("open_url", "https://react.dev")
    win = vision_agent.get_active_window_info()
    assert isinstance(win, dict) and "app" in win


def test_spoken_reply_cleanup() -> None:
    raw = "# Summary\nCheck https://example.com and **React 19** [1].\n```js\nconsole.log(1)\n```"
    spoken = jarvis_app.to_spoken_text(raw)
    assert "https://" not in spoken
    assert "console.log" not in spoken
    assert "React 19" in spoken
    assert "I put the code in the chat" in spoken


def test_mac_folder_tab_rename_move_routing() -> None:
    assert jarvis_guard.route("open downloads") == ("open_folder", "downloads")
    assert jarvis_guard.route("open my folder Desktop") == ("open_folder", "Desktop")
    assert jarvis_guard.route("close safari") == ("close_app", "Safari")
    assert jarvis_guard.route("close this tab") == ("close_tab", None)
    assert jarvis_guard.route("open a new tab") == ("new_tab", None)
    assert jarvis_guard.route("rename draft.txt to final.txt") == ("rename_item", "draft.txt|||final.txt")
    assert jarvis_guard.route("move final.txt to Documents folder") == ("move_item", "final.txt|||Documents")


def test_auto_model_selection() -> None:
    assert jarvis_app.choose_best_model_for_command("write a python function to sort a list") == "qwen2.5-coder:7b"
    assert jarvis_app.choose_best_model_for_command("analyze and compare React vs Vue architecture") in {"qwen2.5:7b-instruct", "gemma4:12b"}
    assert jarvis_app.choose_best_model_for_command("list my tasks for today") == "qwen2.5:7b-instruct"


def test_vscode_open_routing() -> None:
    assert jarvis_guard.route("open workspace in vs code") == ("open_vscode", "workspace")
    assert jarvis_guard.route("open downloads in vscode") == ("open_vscode", "downloads")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS: {name}")
    print("ALL JARVIS VERIFICATION TESTS PASSED.")
