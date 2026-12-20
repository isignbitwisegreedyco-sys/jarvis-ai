# JARVIS AI — Complete History, Architecture & Design Rationale

> **Development Attribution:** Coded and developed with Codex.  
> **Active Version:** `v2.11.0` (Build `20261219.12`)  
> **Repository Root:** `/Users/ankush/Downloads/JARVIS AI`

This document records the full evolution of **JARVIS AI**, how the system works end-to-end, what it can do, and the engineering rationale behind every major feature — including why we built it and how each idea emerged while optimizing for speed, safety, and local-first reliability on Apple Silicon.

---

## 1. How JARVIS AI Works

JARVIS AI runs as a **self-contained local desktop assistant** on macOS combining a **FastAPI** backend (`app/backend/`), a **React + Vite + Electron** desktop UI (`app/desktop/`), **Ollama** local language/embedding models, **faster-whisper** offline STT, and **edge-tts** / macOS `say` TTS. Alongside the desktop app, `jarvis-local-assistant/` provides a clean **modular 12-system architecture** (`api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `config/`, `monitoring/`, and `tests/`).

### End-to-End Request Flow

1. **Input (Voice or Command Box):** The user speaks into `VoiceAssistantBar.jsx` (Always-Awake mode with `500 ms` silence commit and sustained-RMS barge-in) or types a command into the Neo-HUD composer.
2. **Pre-LLM Instant Reflexes (<35 ms):** Greetings, identity queries, thanks, language switches (`"in Hindi"`, `"in English"`), and latency complaints resolve immediately without waiting for an LLM.
3. **Admin Master Router (`admin_router.py`):** Compound commands are split before hitting the LLM, matched against real registered skill IDs across 15 agent mappings, checked against the SQLite self-learning shortcut cache (`workspace/jarvis_shortcuts.db`), and screened by destructive-action safety gates.
4. **Fast-Mode & Model Routing:** Everyday prompts stay on warm **`qwen2.5:7b-instruct`** (`fast_mode: true`) to avoid swapping to heavier models on 16 GB M1 RAM; coding routes to **`qwen2.5-coder:7b`**; deep synthesis uses **`gemma4:12b`**; semantic embeddings use **`nomic-embed-text:latest`**. Optional hybrid cloud reasoning (`cloud_brain.py`) activates only when `.env` supplies API credentials and falls back automatically to Ollama.
5. **Parallel Multi-Agent Dispatch (`AGENT_SEMAPHORE(8)`):** Independent agent tasks execute concurrently. Downstream writers (documents/notes) wait only when they depend on upstream research/synthesis output.
6. **Live Streaming & Sentence-by-Sentence Voice:** The backend streams token deltas via SSE (`event: delta`) along with final metadata (`spoken_reply`, `language`, `latency_ms`). The UI queues complete sentences (English and Devanagari boundaries) into TTS immediately so JARVIS starts talking before the full answer finishes generating.
7. **Voice Barge-In:** While JARVIS speaks, sustained microphone RMS energy above `0.045` for `180 ms` (after a `450 ms` echo-onset guard) immediately cancels active TTS, clears the sentence queue, and captures the user's interruption.

---

## 2. What JARVIS AI Can Do

| Capability | Key Modules | Summary |
| :--- | :--- | :--- |
| **Fast Bilingual Voice** | `voice_agent.py`, `VoiceAssistantBar.jsx`, `voice_latency.py` | Greedy `faster-whisper` STT (`beam_size=1`), Always-Awake listening, English / Hindi / Hinglish auto-matching, streaming TTS queue, MP3 phrase cache (`tts_cache/`), and RMS barge-in. |
| **Neo-HUD Telemetry Console** | `NeoHudPanel.jsx`, `main.jsx`, `style.css` | Dark-cyan obsidian Arc-Ring UI with live clock, version pill, model/fast-mode/cloud badges, active agent status, `latency_ms`, and HUD/Agents/System inspector tabs. |
| **Admin Master Router** | `admin_router.py` | Pre-LLM compound command splitting, 15-agent skill routing, SQLite shortcut cache, and strict destructive-action safety gates. |
| **Remote Web-Task Agent** | `remote_agent.py` | Multi-step procedures (browse/search → scan & extract fields → answer/solve → `build_form_fill_plan()` → approval-gated submission). |
| **Swarm Sync Agent** | `swarm_agent.py` | Barrier-synchronized parallel multi-agent execution using a shared skill bundle and saved JSON distribution scripts. |
| **Architect & Skill Learner** | `architect_agent.py`, `skills_registry.py` | Architecture frames, polyglot code scaffolds, persistent declarative skills (`learned_skills.json`), and read-only toolchain checks. |
| **Multi-URL Browser Agent** | `app.py`, `EmbeddedBrowser.jsx` | Concurrent SSRF-hardened browsing of up to 5 public HTTPS URLs plus an embedded interactive browser panel inside the desktop app. |
| **Research & Deep Synthesis** | `research_agent.py`, `synthesis_agent.py` | Multi-provider web search, HTML extraction, and grounded synthesis aligned to `gemma4:12b`. |
| **Vision & Perception** | `vision_agent.py` | Reads active macOS windows and browser tabs with local vision AI. |
| **Documents & Workspace** | `document_agent.py`, `file_analyzer.py`, `WorkspacePanel.jsx` | Creates and analyzes PDF, DOCX, CSV, XLSX, and PPTX files inside `workspace/`. |
| **Developer Agent** | `developer_agent.py` | Code generation, syntax checks (Python, JSON, JS via Node fallback paths), VS Code integration, and workspace-scoped Python execution. |
| **Memory, Tasks & Scheduling** | `memory_store.py`, `semantic_memory.py`, `task_agent.py`, `tracker.py`, `scheduler_agent.py` | Persistent SQLite structured memory, semantic vector retrieval, tasks/priorities, tracker DB, and scheduled workflows. |
| **Mac Control & Security** | `mac_agent.py`, `jarvis_guard.py`, `safety_manager.py`, `self_heal_agent.py` | Allowlisted app control, approval round-trips, hallucination guardrails, and 5-point self-diagnostics (`python_syntax`, `config`, `sqlite_integrity`, `ollama`, `voice_engine`). |
| **Modular 12-System Backend** | `jarvis-local-assistant/backend/` | Clean decoupled routers and services ready for standalone execution, latency profiling, and cloud/local/balanced voice policy enforcement. |

---

## 3. Feature Decisions — Why We Built Them & How Each Idea Came Up

### Single Self-Contained Folder & Central Path Registry (`paths.py`)
- **Why:** Earlier iterations were scattered across multiple folders, causing stale backups, broken relative paths, and duplicate `.venv` / DB files.
- **How the idea emerged:** When merging desktop UI enhancements with new agents, consolidating `app/`, `workspace/`, `docs/`, and `models/` into one root folder with `paths.py` as the single source of truth eliminated path drift and let `start_jarvis.command` work reliably from anywhere.

### Fast-Mode Routing on Warm `qwen2.5:7b-instruct`
- **Why:** Switching between `qwen2.5:7b-instruct` (4.7 GB) and `gemma4:12b` (7.7 GB) on a 16 GB M1 Mac caused painful multi-second model swaps even for simple questions or quick comparisons.
- **How the idea emerged:** Real usage showed responsiveness mattered far more than marginal model size for everyday turns. Keeping `fast_mode: true` by default — and even routing prompts like `"analyze and compare React vs Vue"` to `qwen2.5:7b-instruct` — cut turnaround dramatically while preserving `gemma4:12b` for dedicated deep synthesis.

### Always-Awake Voice, Greedy Whisper & Sentence-by-Sentence Streaming TTS
- **Why:** Having to repeat `"Hey Jarvis"`, wait for `beam_size=5` decoding, wait for the entire LLM response, and then synthesize one big audio clip felt slow and robotic instead of conversational.
- **How the idea emerged:** Turning JARVIS into an Iron Man–style live assistant required attacking **every** link in the voice latency chain: Always-Awake mode (`500 ms` silence commit), greedy STT (`beam_size=1`), ~60-token fast chat replies with SSE delta streaming, sentence-boundary TTS queuing (English + Devanagari), `+12%` Edge TTS / `205` WPM macOS `say` rates, and persistent MP3 phrase caching (`tts_cache/`).

### Sustained-RMS Voice Barge-In
- **Why:** If JARVIS gave a long spoken answer, the user couldn't interrupt naturally without clicking a stop button.
- **How the idea emerged:** Naive volume triggers caused self-interruption from speaker echo. Combining a `450 ms` echo-onset guard with a sustained `180 ms` hold above `BARGE_IN_RMS_THRESHOLD=0.045` lets speaking over JARVIS cancel TTS cleanly and record the new utterance immediately.

### Bilingual English / Hindi / Hinglish Auto-Matching
- **Why:** Earlier voice mode overrode language selection to Hindi forcefully, breaking English turns and making code-switching awkward.
- **How the idea emerged:** Adding inline continuation detection (`"Explain it in Hindi."`, `"in English"`, etc.) while auto-matching spoken language and keeping the UI text in English gave natural Hinglish/Hindi/English conversations without manual dropdown switching.

### Admin Master Router & Pre-LLM Reflexes
- **Why:** Sending simple commands (`"hi"`, `"thanks"`, `"switch to Hindi"`) or obvious compound tasks through an LLM wasted seconds and risked misrouting.
- **How the idea emerged:** Adding <35 ms pre-LLM reflexes, a compound command splitter, real skill-ID mapping, and a SQLite shortcut cache (`jarvis_shortcuts.db`) made frequent commands feel instantaneous while still running full parallel dispatch under `AGENT_SEMAPHORE(8)`.

### Approval-Gated Remote Agent & Safety Boundaries
- **Why:** Unrestricted blind clicking, arbitrary `shell=True` commands, silent binary downloads, or self-modifying backend code introduce unacceptable real-world risk.
- **How the idea emerged:** Instead of giving up on remote web automation, `remote_agent.py` plans the full workflow (`extract_text_fields`, `build_form_fill_plan`) and stops at `requires_approval_to_submit: true` (`awaiting_user_approval`) so the user stays in control of every external submission. Likewise, `learned_skills.json` stores new skills declaratively, and `multi_browse` enforces public HTTPS-only SSRF protection.

### Live Neo-HUD Dark Cyan Arc-Ring Console
- **Why:** Users needed real-time visibility into which model was active, whether `fast_mode` or cloud mode was engaged, what agents were running, and how fast replies actually were.
- **How the idea emerged:** Pairing the aesthetic obsidian-noir dark cyan Arc-Ring interface with a live telemetry rail (`NeoHudPanel.jsx`) wired to `/health`, `/api/version`, `/api/system/status`, `/api/voice/status`, `/api/agents/status`, `/api/skills`, `/api/admin/shortcuts`, and `/api/self/diagnose` turned diagnostics into an always-visible HUD.

### Version Tracking & Append-Only `bump_version.py`
- **Why:** Rapid iteration made it easy to lose track of which backend version was actually running or which features landed when.
- **How the idea emerged:** Adding `VERSION.json`, `CHANGELOG.md`, `GET /api/version`, the Settings version badge, and `app/bump_version.py` gave an auditable, append-only history straight inside the app.

---

## 4. Complete Update & Version Log History (`v2.1.0` → `v2.11.0`)

### `v2.1.0` (2026-12-19, Build `20261219.1`) — Single Self-Contained JARVIS AI Bundle
- Consolidated `app/`, `workspace/`, `docs/`, and `models/ollama/` inside `/Users/ankush/Downloads/JARVIS AI`.
- Rebuilt and signed `JARVIS.app` (`CODESIGN OK`).

### `v2.2.0` (2026-12-19, Build `20261219.2`) — Cleanup, Model Alignment & UI Filtering
- Added central `app/backend/paths.py` as single source of truth for workspace, model store, DBs, and model role defaults.
- Refactored 17 backend Python modules to import from `paths.py`.
- Aligned `synthesis_agent.py` to `gemma4:12b` and `tracker.py` to `qwen2.5:7b-instruct`.
- Updated `SettingsPanel.jsx` to display only active updated models (`qwen2.5:7b-instruct`, `qwen2.5-coder:7b`, `gemma4:12b`, `nomic-embed-text`).
- Removed duplicate backup folders, `.DS_Store`, `__pycache__`, and workspace test clutter.

### `v2.3.0` (2026-12-19, Build `20261219.3`) — Launcher & Self-Diagnostic Fixes
- Updated `app/start_jarvis.command` to invoke `.venv311/bin/python -m uvicorn` and fall back to launching `JARVIS.app/Contents/MacOS/JARVIS` directly if `open` fails.
- Verified all 5 `self_heal_agent` checks healthy (`python_syntax`, `config`, `sqlite_integrity`, `ollama`, `voice_engine`).

### `v2.4.0` (2026-12-19, Build `20261219.4`) — Version Tracking & Enhanced Remote Web-Task Agent
- Added `VERSION.json`, `CHANGELOG.md`, and `GET /api/version` endpoint (also surfaced in `GET /health`).
- Added live **Version & Update History** card inside `SettingsPanel.jsx`.
- Upgraded `app/backend/remote_agent.py` with structured web-task workflow knowledge (search/browse → scan & extract text → find answer / solve problem → prepare form/textarea/select mapping → approval-gated submit).
- Added `extract_text_fields()` and `build_form_fill_plan()` helpers with self-tests.

### `v2.5.0` (2026-12-19, Build `20261219.5`) — Rapid Response Mode, Always-Awake Voice & Hybrid Cloud Ready
- Enabled **Always-Awake mode** by default in `VoiceAssistantBar.jsx` with faster `850ms` silence commit.
- Enabled `fast_mode` in `jarvis_config.json` and `app.py` to keep everyday commands on warm `qwen2.5:7b-instruct` instead of swapping to 7.7 GB `gemma4:12b` on 16 GB M1.
- Tuned Ollama `num_predict` to `420` for faster turnaround while keeping full multi-agent tool calls intact.
- Added optional zero-dependency `app/backend/cloud_brain.py` and `.env.example` for optional hybrid cloud reasoning with automatic local fallback.

### `v2.6.0` (2026-12-19, Build `20261219.6`) — Modular 12-System Architecture & Routing Alignment
- Built the modular `jarvis-local-assistant/` layout (`main.py`, `api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `tests/`, `frontend/`, `data/`, `logs/`, `backups/`, `.env`, `.env.example`, `requirements.txt`).
- Aligned comparison-vs-coding routing in both `jarvis-local-assistant/backend/core/intent_router.py` and `app/backend/app.py` so prompts like `"analyze and compare React vs Vue"` stay on `qwen2.5:7b-instruct` in `fast_mode`.
- Verified `6/6` unit tests in `jarvis-local-assistant/backend/tests/test_architecture.py` and `8` FastAPI routes importing cleanly.
- Updated `ROADMAP_STATUS.md` and `README_JARVIS_AI.md`.

### `v2.7.0` (2026-12-19, Build `20261219.7`) — Admin Master Router, Bilingual Auto-Voice, Live Streaming & Parallel Agent Sync
- Added `app/backend/admin_router.py` with pre-LLM compound command splitting, real skill-ID alignment across 15 agent mappings, SQLite self-learning shortcut cache (`workspace/jarvis_shortcuts.db`), and strict destructive-action safety gate.
- Exposed `GET /api/admin/shortcuts` and `POST /api/admin/match-skills` and wired parallel dispatch under `AGENT_SEMAPHORE(8)`.
- Added instant pre-LLM reflexes (`<35 ms`) for greetings, identity, thanks, language switch commands, and latency complaints.
- Added ~60-token fast chat path (`ask_fast_chat`) and live token-by-token SSE streaming (`event: delta`) in `app/backend/app.py`, `api.js`, and `main.jsx`.
- Fixed bilingual voice matching: removed forced-Hindi override on voice mode; auto-matches English, Hindi, and Hinglish while keeping UI text in English.
- Upgraded voice speed: `500 ms` silence commit, `350 ms` echo cooldown, `+12%` Edge TTS rate, `205` macOS `say` rate, and persistent `workspace/tts_cache/` MP3 phrase cache.
- Parallelized independent multi-agent tasks (only holding document/file write tasks behind research synthesis), added `_DEFAULT_AGENT_SKILLS` fallback, and rendered live active-agent pills.
- Added live `latency_ms` badges, created `app/bump_version.py`, and rebuilt/codesigned `JARVIS.app` (`CODESIGN OK`).

### `v2.8.0` (2026-12-19, Build `20261219.8`) — Voice Latency Telemetry & Explicit Cloud/Local/Balanced Mode Settings
- Added `jarvis-local-assistant/backend/monitoring/voice_latency.py` (`VoiceLatencyTracker`) to measure mic, speech-end, STT, LLM first-token, TTS first-audio, and playback timestamps.
- Added `jarvis-local-assistant/backend/config/voice_settings.py` (`VoiceSettings`) enforcing explicit `cloud` / `local` / `balanced` provider routing with optional fallback.
- Verified architecture scan, `VoiceLatencyTracker` report formatting, `VoiceSettings` routing checks, and `7/7` architecture unit tests.

### `v2.9.0` (2026-12-19, Build `20261219.10`) — J.A.R.V.I.S Neo-HUD Dark Cyan Arc-Ring Interface
- Applied obsidian-noir dark cyan Neo-HUD theme, glowing animated Arc Ring centerpiece, and cyan command composer in `style.css`.

### `v2.10.0` (2026-12-19, Build `20261219.11`) — Live Persistent Neo-HUD Console & Telemetry
- Added always-visible `NeoHudStrip` Arc Ring header with live clock, version pill, model/fast-mode/cloud badges, active agent status, and last `latency_ms`.
- Added persistent right-hand `NeoHudPanel` rail (`HUD`, `Agents`, `System` tabs) wired live to `/health`, `/api/version`, `/api/system/status`, `/api/voice/status`, `/api/agents/status`, `/api/skills`, `/api/admin/shortcuts`, and `/api/self/diagnose`.
- Added `fetchAdminShortcuts()` and `fetchBenchmark()` helpers in `app/desktop/src/api.js` and extended `checkBackendHealth()` with `version`, `build`, `fastMode`, `cloudConfigured`, and `modelRoles`.

### `v2.11.0` (2026-12-19, Build `20261219.12`) — Milestone 1: Fast Voice Conversation Engine
- Added sustained-RMS voice barge-in in `VoiceAssistantBar.jsx` (`BARGE_IN_RMS_THRESHOLD=0.045`, `180ms` hold, `450ms` echo-onset guard).
- Added sentence-by-sentence streaming TTS queue in `main.jsx` fed from SSE delta tokens (English and Devanagari sentence boundaries) with immediate cancellation on barge-in or manual interrupt.
- Added inline Hindi/English/Hinglish continuation detection in `app.py`, refined greeting reflex to `'Hello! How can I help you?'`, raised fast-stream chat limit to 18 words with 6-turn history, and emitted `spoken_reply`/`language`/`latency_ms` in SSE final payloads.
- Switched `faster-whisper` STT decoding in `voice_agent.py` from `beam_size=5`/`best_of=5` to greedy decoding (`beam_size=1`/`best_of=1`).

### Repository Finalization (2026-12-20)
- Aligned 3 outdated test assertions in `app/backend/tests/test_jarvis.py` with `v2.11.0` defaults (`205` WPM speech rate, `ok (...)` DB status format, and `fast_mode` comparison routing).
- Verified `app/backend` `py_compile *.py` (**OK**), `app/backend/tests/test_jarvis.py` (**15/15 passed**), and `jarvis-local-assistant/backend/tests` (**7/7 passed**).
- Added `.gitignore`, root `README.md`, Codex attribution in `CHANGELOG.md` and `ROADMAP_STATUS.md`, and this complete history/architecture guide.

---

*Coded and developed with Codex.*
