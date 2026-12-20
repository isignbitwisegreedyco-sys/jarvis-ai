# JARVIS AI — Codex Evidence Pack

> **Submission Artifact:** Stages, Models, Reasoning-Effort Discipline & Verified Craft  
> **Project:** JARVIS AI (`v2.11.0`, Build `20261219.12`)  
> **Repository:** `isignbitwisegreedyco-sys/jarvis-ai`  
> **Attribution:** Coded and developed with Codex.

This Evidence Pack maps JARVIS AI directly to the submission judging criteria using only verified files, release metadata (`VERSION.json`, `CHANGELOG.md`, `ROADMAP_STATUS.md`), and real test results inside `/Users/ankush/Downloads/JARVIS AI`.

---

## 1. Problem Worth Solving & Originality (10 pts)

- **Problem:** Cloud-only AI assistants trade away local privacy, incur ongoing token costs, fail offline, struggle with bilingual English/Hindi/Hinglish code-switching, and lack safe macOS desktop integration.
- **Solution:** **JARVIS AI** is a self-contained, local-first multi-agent macOS assistant built around **Ollama** local models, **faster-whisper** offline STT, **edge-tts** / macOS `say` TTS, **FastAPI**, and a dark-cyan **Neo-HUD Electron/React** console — running on consumer 16 GB Apple Silicon with zero mandatory cloud spend.
- **Originality highlights:**
  - Pre-LLM `<35 ms` reflexes + SQLite self-learning shortcut cache (`workspace/jarvis_shortcuts.db`) paired with parallel `AGENT_SEMAPHORE(8)` multi-agent dispatch.
  - Sustained-RMS voice barge-in (`BARGE_IN_RMS_THRESHOLD=0.045`, `180ms` hold, `450ms` echo-onset guard) + sentence-by-sentence streaming TTS queue supporting both **English and Devanagari** sentence boundaries.
  - Approval-gated remote web automation (`extract_text_fields`, `build_form_fill_plan`, `requires_approval_to_submit: true`) instead of unsafe blind pointer-clicking.
  - Always-visible Neo-HUD telemetry rail (`NeoHudPanel.jsx`) wired live to `/health`, `/api/version`, `/api/system/status`, `/api/voice/status`, `/api/agents/status`, `/api/skills`, `/api/admin/shortcuts`, and `/api/self/diagnose`.

---

## 2. Lifecycle Coverage & Depth (30 pts)

JARVIS AI covers the full software engineering lifecycle from consolidation through testing, security hardening, versioning, and runnable desktop packaging:

| Lifecycle Stage | Version / Build | Concrete Artifacts & Evidence |
| :--- | :--- | :--- |
| **Consolidation & Single Source of Truth** | `v2.1.0` (`20261219.1`) | Consolidated `app/`, `workspace/`, `docs/`, and `models/ollama/` into one root folder; rebuilt & signed `JARVIS.app` (`CODESIGN OK`). |
| **Path Registry & Model Alignment** | `v2.2.0` (`20261219.2`) | Added `app/backend/paths.py`; refactored 17 backend modules; aligned `synthesis_agent.py` to `gemma4:12b` and `tracker.py` to `qwen2.5:7b-instruct`; filtered legacy models in `SettingsPanel.jsx`. |
| **Launcher & Self-Diagnostics** | `v2.3.0` (`20261219.3`) | Updated `app/start_jarvis.command` (`.venv311/bin/python -m uvicorn` + binary fallback); verified 5/5 `self_heal_agent` checks (`python_syntax`, `config`, `sqlite_integrity`, `ollama`, `voice_engine`). |
| **Version Tracking & Remote Web Agent** | `v2.4.0` (`20261219.4`) | Added `VERSION.json`, `CHANGELOG.md`, `GET /api/version`, Settings version card, and approval-gated `remote_agent.py` (`extract_text_fields`, `build_form_fill_plan`). |
| **Performance Tuning & Hybrid Cloud Ready** | `v2.5.0` (`20261219.5`) | Added `fast_mode: true`, Always-Awake voice (`850ms` commit), `num_predict: 420`, zero-dependency `cloud_brain.py`, and `.env.example`. |
| **Modular 12-System Architecture** | `v2.6.0` (`20261219.6`) | Built `jarvis-local-assistant/` (`api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `tests/`) and aligned comparison-vs-coding intent routing. |
| **Orchestration, Streaming & Bilingual Voice** | `v2.7.0` (`20261219.7`) | Built `admin_router.py`, `AGENT_SEMAPHORE(8)` parallel execution, `<35 ms` reflexes, SSE token streaming (`event: delta`), MP3 phrase cache (`tts_cache/`), English/Hindi/Hinglish auto-matching, and `app/bump_version.py`. |
| **Observability & Explicit Policy Controls** | `v2.8.0` (`20261219.8`) | Added `VoiceLatencyTracker` (`monitoring/voice_latency.py`) and explicit `cloud` / `local` / `balanced` `VoiceSettings` (`config/voice_settings.py`). |
| **UI Design & Live Telemetry** | `v2.9.0`–`v2.10.0` (`20261219.10`–`.11`) | Built obsidian-noir dark-cyan Neo-HUD Arc-Ring theme, `NeoHudStrip`, and persistent `NeoHudPanel` (HUD, Agents, System tabs). |
| **Milestone 1: Conversational Voice Engine** | `v2.11.0` (`20261219.12`) | Added sustained-RMS barge-in, sentence-by-sentence streaming TTS queue, inline language continuation detection, and greedy `faster-whisper` decoding (`beam_size=1`). |
| **Verification, Docs & Submission Pack** | `2026-12-20` | Aligned 3 outdated test assertions in `tests/test_jarvis.py`; added `.gitignore`, `README.md`, `AGENTS.md`, `docs/PROJECT_HISTORY_AND_ARCHITECTURE.md`, and this Evidence Pack; committed cleanly on `main`. |

---

## 3. Codex Capability Use & Fit (25 pts)

| Engineering Task | How Codex-Driven Workflow Fit | Outcome |
| :--- | :--- | :--- |
| **Cross-Layer Architecture & Refactoring** | Refactored 17 backend modules onto `paths.py` and introduced decoupled `jarvis-local-assistant/` 12-system architecture alongside the Electron app. | Clean separation of concerns; zero hardcoded path drift. |
| **Multi-Agent Orchestration** | Built/aligned `admin_router.py`, `coordinator.py`, `remote_agent.py`, `swarm_agent.py`, `architect_agent.py`, and parallel `AGENT_SEMAPHORE(8)` execution. | Compound commands split pre-LLM and run independent tasks concurrently. |
| **Full-Stack Desktop Craft** | Coordinated FastAPI SSE streaming (`event: delta`) with React UI state (`main.jsx`), `VoiceAssistantBar.jsx` audio barge-in, and `NeoHudPanel.jsx` telemetry. | Live token streaming, sentence-level TTS, and real-time latency visibility. |
| **Test Alignment & Regression Repair** | Diagnosed and updated 3 stale assertions in `app/backend/tests/test_jarvis.py` matching intentional `v2.7.0`/`v2.6.0` upgrades (`205` WPM default, `ok (...)` DB check format, `fast_mode` comparison routing). | `15/15` desktop backend tests and `7/7` architecture tests green. |
| **Documentation & Safety Auditing** | Generated `.gitignore`, `README.md`, `AGENTS.md`, `docs/PROJECT_HISTORY_AND_ARCHITECTURE.md`, and verified zero secrets / zero oversized binaries in Git. | Submission-ready repository with 0 leaked `.env` files or 18 GB model weights. |

---

## 4. Model & Reasoning-Effort Discipline (20 pts)

Rather than throwing the largest model at every request, JARVIS AI enforces **tiered execution and explicit cost/latency discipline**:

| Tier | Model / Mechanism | Size | Target Workload | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 0** | Pre-LLM Reflexes (`admin_router.py` / `app.py`) | 0 MB | Greetings, identity, thanks, language switches, latency feedback | `<35 ms` response with zero GPU/RAM/token overhead. |
| **Tier 1** | `qwen2.5:7b-instruct` (`fast_mode: true`) | 4.7 GB | Main planner, fast voice chat, everyday routing, quick comparisons | Stays warm in 16 GB M1 RAM; avoids multi-second swaps to 12B. |
| **Tier 2** | `qwen2.5-coder:7b` | 4.7 GB | Code generation, refactoring, syntax debugging | Specialized coding accuracy at the same 7B memory footprint. |
| **Tier 3** | `gemma4:12b` | 7.7 GB | Deep multi-source research & synthesis (`synthesis_agent.py`) | Reserved strictly for high-depth tasks where synthesis quality warrants a model swap. |
| **Tier 4** | `nomic-embed-text:latest` | 274 MB | Semantic memory embeddings (`semantic_memory.py`) | Tiny footprint for fast local vector retrieval. |
| **Optional** | `cloud_brain.py` / `VoiceSettings` | Cloud | Opt-in `cloud` / `local` / `balanced` mode via `.env` | Disabled by default (`cloud_configured: false`); automatic fallback to local Ollama. |

**Voice decoding effort tuning:**
- `faster-whisper` switched from `beam_size=5 / best_of=5` to greedy decoding (`beam_size=1 / best_of=1`) for lower live turnaround latency.
- Fast-chat replies capped concisely with SSE streaming so speech begins at the first completed sentence instead of waiting for the full generation.
- `tts_cache/` caches repeated MP3 phrases locally to eliminate redundant synthesis.

---

## 5. Working Result & Engineering Craft (15 pts)

### Verified Test Suite Results (2026-12-20)
- `app/backend` syntax check (`./.venv311/bin/python -m py_compile *.py`): **OK**
- `app/backend/tests/test_jarvis.py`: **15/15 PASSED**
  - `test_guard_routing_and_hallucinations`
  - `test_voice_rate_parsing_and_synthesis_flag`
  - `test_document_pdf_xml_escape`
  - `test_orchestrator_augment_and_outcome`
  - `test_safety_approvals_roundtrip`
  - `test_scheduler_due_logic_and_record`
  - `test_developer_js_syntax_check`
  - `test_self_heal_checks_real_memory_db`
  - `test_memory_agent_and_coordinator_registry`
  - `test_semantic_memory_and_model_roles`
  - `test_vision_and_voice_web_navigation`
  - `test_spoken_reply_cleanup`
  - `test_mac_folder_tab_rename_move_routing`
  - `test_auto_model_selection`
  - `test_vscode_open_routing`
- `jarvis-local-assistant/backend/tests` (`unittest discover -s backend/tests -v`): **7/7 PASSED**
  - `test_browser_field_extraction_and_approval_gate`
  - `test_intent_and_model_routing`
  - `test_long_term_memory_policy_and_roadmap`
  - `test_memory_database_and_retrieval`
  - `test_orchestrator_dry_run_and_status`
  - `test_security_allowlist_and_approvals`
  - `test_wake_word_detection`

### Repository Hygiene
- **Tracked files:** Source code, docs, tests, launcher scripts, `VERSION.json`, `CHANGELOG.md`, `ROADMAP_STATUS.md`, `AGENTS.md`, `models/MODELS_MANIFEST.txt`, `.env.example`.
- **Excluded via `.gitignore`:** `.env` secrets, ~18 GB `models/ollama/` weights, `node_modules/`, `.venv*`, `app/desktop/dist/`, `app/desktop/release/`, runtime SQLite DBs, `*.pid`, `tts_cache/`, and logs.

### Runnable Release Instructions
1. Pull Ollama models (`qwen2.5:7b-instruct`, `qwen2.5-coder:7b`, `gemma4:12b`, `nomic-embed-text`).
2. Copy `.env.example` → `.env` (optional; runs fully local without keys).
3. Create Python 3.11 venv in `app/backend/.venv311` and install `requirements.txt`.
4. Build desktop UI in `app/desktop` (`npm install && npm run build`).
5. Launch via `app/start_jarvis.command` (or run the modular backend via `uvicorn backend.main:app --host 127.0.0.1 --port 8765` inside `jarvis-local-assistant/`).

---

## 6. Final Submission Checklist

- [x] `AGENTS.md` included at repository root
- [x] `docs/CODEX_EVIDENCE_PACK.md` created and mapped to all 5 judging criteria
- [x] `docs/PROJECT_HISTORY_AND_ARCHITECTURE.md` documenting full history (`v2.1.0` → `v2.11.0`) and design rationale
- [x] `README.md` with runnable release instructions and Codex attribution
- [x] Clean Git commit history with `v2.11.0` release tag
- [x] Zero secrets or >10 MB files tracked in Git
- [ ] Switch GitHub repository `isignbitwisegreedyco-sys/jarvis-ai` from **Private → Public** (Settings → Danger Zone → Change repository visibility)
- [ ] Push `main` and tag `v2.11.0` to GitHub (`git push -u origin main --tags`)
