# JARVIS AI — 10-Stage Roadmap Status

> **Development Attribution:** Coded and developed with Codex.

- **Active Version:** `2.6.0` (Build `20261219.6`, released `2026-12-19T14:40:00+05:30`)
- **Main Folder:** `/Users/ankush/Downloads/JARVIS AI`
- **Runtime Flags:** `fast_mode: true`, `always_awake: true`, `cloud_configured: false`
- **Verified Snapshot:** `29` legacy backend `.py` files + modular `jarvis-local-assistant/` (`6/6` unit tests OK, `8` modular FastAPI routes), `62` desktop backend routes, `10` React UI components, signed `JARVIS.app` bundle (`com.jarvis.localassistant`)

Only verified, working items inside `/Users/ankush/Downloads/JARVIS AI` are ticked `[x]`. Items that are planned, unconfigured, or not yet installed remain `[ ]`.

## Active Model Stack

| Role | Active Model | Size / Status |
| :--- | :--- | :--- |
| Main Planner / Fast Voice | `qwen2.5:7b-instruct` | 4.7 GB (local Ollama) |
| Coding & Technical Tasks | `qwen2.5-coder:7b` | 4.7 GB (local Ollama) |
| Research & Deep Synthesis | `gemma4:12b` | 7.7 GB (local Ollama) |
| Semantic Embeddings | `nomic-embed-text:latest` | 274 MB (local Ollama) |
| Legacy Fallback (hidden in UI) | `llama3.2:latest` | 2.0 GB (on disk, filtered from dropdowns) |
| Optional Cloud Brain | `app/backend/cloud_brain.py` | Ready; `.env` not created (`cloud_configured: false`) |

## Stage 1 — Foundation
- [x] Single self-contained folder structure (`app/`, `docs/`, `models/`, `workspace/`)
- [x] Central path registry (`app/backend/paths.py`) shared across 17 backend modules
- [x] FastAPI backend (`29` Python files, `0` syntax errors) and React/Electron desktop app
- [x] Configuration and version tracking (`jarvis_config.json`, `VERSION.json`, `CHANGELOG.md`, `GET /api/version`)
- [x] Launcher scripts (`app/start_jarvis.command`, `app/stop_jarvis.command`) with `OLLAMA_MODELS` and direct binary fallback
- [x] Self-diagnostic and logging modules (`self_heal_agent.py`, `workspace/backend.log`, `LogsPanel.jsx`)
- [x] Modular 12-system backend built in `jarvis-local-assistant/` (`api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `tests/`, `6/6` unittest passing)
- [ ] Install `pytest` in `.venv311` (current unit tests run via built-in `unittest`)

## Stage 2 — Voice Engine
- [x] Microphone integration and live voice bar (`VoiceAssistantBar.jsx`, `NSMicrophoneUsageDescription` in `JARVIS.app`)
- [x] Offline speech-to-text via `faster-whisper` (`base`)
- [x] Text-to-speech via `edge-tts`
- [x] Rapid Always-Awake voice tuning (`SILENCE_MS_TO_COMMIT: 850`, `ARMED_WINDOW_MS: 30 min`, `always_awake: true`)
- [x] Wake-word detection using Whisper + regex fallback
- [ ] Local dedicated wake-word engine (`openWakeWord`)
- [ ] Cloud real-time speech-to-speech (`gpt-realtime-2.1` / `GPT-Live-Transcribe` / Marin or Cedar voices via OpenAI Realtime API)
- [ ] Full English, Hindi, and Hinglish live conversation & barge-in tuning on real-time audio

## Stage 3 — Intelligence Engine
- [x] Local LLM integration via Ollama (`qwen2.5:7b-instruct`, `qwen2.5-coder:7b`, `gemma4:12b`)
- [x] Fast-mode model routing (`choose_best_model_for_command()`, `fast_mode: true`, `num_predict: 420`)
- [x] Central orchestration and multi-step planning (`coordinator.py`, `goal_loop_agent.py`, `62` FastAPI routes)
- [x] Optional hybrid cloud brain adapter (`app/backend/cloud_brain.py`) with automatic local fallback
- [ ] Configure cloud reasoning API key in `jarvis-local-assistant/.env` (`cloud_configured: false`)
- [x] Tightened comparison-vs-coding routing in both `jarvis-local-assistant/backend/core/intent_router.py` and `app/backend/app.py` (`"analyze and compare React vs Vue"` -> `qwen2.5:7b-instruct` in `fast_mode`)

## Stage 4 — Memory Engine
- [x] Persistent SQLite structured memory (`workspace/jarvis_memory.db`, `memory_store.py`, `memories_count: 1`)
- [x] Semantic vector retrieval via SQLite + `nomic-embed-text` (`semantic_memory.py`)
- [x] Conversation history and memory management UI (`HistoryPanel.jsx`, `MemoriesPanel.jsx`)
- [ ] Add `chromadb` vector database backend (currently SQLite + embeddings)
- [ ] Expand episodic, procedural, and indexed project memory policies

## Stage 5 — Research Engine
- [x] Web search and HTML extraction (`research_agent.py`, `ddgs`, `beautifulsoup4`, `lxml`)
- [x] Deep synthesis aligned to `gemma4:12b` (`synthesis_agent.py`)
- [ ] Add multi-provider search APIs and relevance ranking benchmarks
- [ ] Add automated source verification and structured inline citations in UI responses

## Stage 6 — Computer Control & Remote Agent
- [x] Safe macOS app/file actions (`mac_agent.py`) with no arbitrary LLM shell execution
- [x] Remote field scanning and form-fill planning (`remote_agent.py`: `extract_text_fields`, `build_form_fill_plan`, `extract_fields`/`scan_text`, `prepare_form_fill`/`fill_form_plan`)
- [x] External form submission gated behind explicit approval (`requires_approval_to_submit: true`, `submit_step.status = "awaiting_user_approval"`)
- [x] Embedded browser panel (`EmbeddedBrowser.jsx`)
- [x] Approval-gated Playwright form-fill and submit execution in `jarvis-local-assistant/backend/automation/browser.py` (`execute_approved_submission()`, `POST /api/tasks/approvals/{approval_id}/execute`)
- [ ] Add macOS Accessibility API UI clicking and typing control

## Stage 7 — Automation & Scheduling
- [x] Task and tracker backends (`task_agent.py`, `tracker.py` using `qwen2.5:7b-instruct`, `tasks_count: 3`)
- [x] Scheduler backend (`scheduler_agent.py`) and UI panels (`AutomationsPanel.jsx`, `TasksPanel.jsx`, `TrackerPanel.jsx`)
- [ ] Create and verify active scheduled workflows (`automations_count: 0`)

## Stage 8 — Vision, Documents & Perception
- [x] Screen/image vision module (`vision_agent.py`)
- [x] Document analysis and generation (`document_agent.py`, `file_analyzer.py`: PDF, DOCX, XLSX, PPTX)
- [ ] Live camera integration
- [ ] Continuous ambient audio event awareness

## Stage 9 — Security & Permissions
- [x] Guardrails and approval policy manager (`jarvis_guard.py`, `safety_manager.py`)
- [x] Approval-gated external submission in `remote_agent.py`
- [x] Safe environment template (`.env.example`) and local `jarvis-local-assistant/.env` created without hardcoded secrets
- [ ] Add user-supplied cloud API keys to `.env` if cloud mode is desired
- [ ] Add audit log export and retention/rotation controls

## Stage 10 — Desktop UI & Operations
- [x] `10` React components (`AutomationsPanel.jsx`, `EmbeddedBrowser.jsx`, `HistoryPanel.jsx`, `LogsPanel.jsx`, `MemoriesPanel.jsx`, `SettingsPanel.jsx`, `TasksPanel.jsx`, `TrackerPanel.jsx`, `VoiceAssistantBar.jsx`, `WorkspacePanel.jsx`)
- [x] **Running Version & Update History** card in `SettingsPanel.jsx`
- [x] Legacy `llama3.2*` and `qwen3:*` entries hidden from UI dropdowns
- [x] Signed macOS arm64 bundle (`app/desktop/release/mac-arm64/JARVIS.app`, `CODESIGN OK`)
- [ ] Restart running backend (`PID 94678` was serving `v2.4.0`) so `v2.5.0` is live end-to-end
