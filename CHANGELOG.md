# JARVIS AI — Update & Version History

> **Development Attribution:** Coded and developed with Codex.

Current Version: **v2.11.0** (Build `20261219.12`)  
Main Folder: `/Users/ankush/Downloads/JARVIS AI`

## v2.11.0 (2026-12-19) — Milestone 1: Fast Voice Conversation Engine
- Added sustained-RMS voice barge-in in VoiceAssistantBar.jsx (BARGE_IN_RMS_THRESHOLD=0.045, 180ms hold, 450ms echo-onset guard) so speaking over JARVIS immediately interrupts TTS, cancels queued sentences, and records the new utterance.
- Added sentence-by-sentence streaming TTS queue in main.jsx fed from SSE delta tokens (English and Devanagari sentence boundaries) with immediate cancellation on barge-in or manual interrupt.
- Added inline Hindi/English/Hinglish continuation detection in app.py ('Explain it in Hindi.', 'in Hindi', 'in English', etc.), refined greeting reflex to 'Hello! How can I help you?', raised fast-stream chat limit to 18 words with 6-turn history, and emitted spoken_reply/language/latency_ms in SSE final payloads.
- Switched faster-whisper STT decoding in voice_agent.py from beam_size=5/best_of=5 to greedy decoding (beam_size=1/best_of=1) for faster live voice turnaround.

## v2.10.0 (2026-12-19) — Live Persistent Neo-HUD Console & Telemetry
- Added always-visible NeoHudStrip Arc Ring header with live clock, version pill, model/fast-mode/cloud badges, active agent status, and last latency_ms.
- Added persistent right-hand NeoHudPanel rail (HUD, Agents, System tabs) wired live to /health, /api/version, /api/system/status, /api/voice/status, /api/agents/status, /api/skills, /api/admin/shortcuts, and /api/self/diagnose.
- Added fetchAdminShortcuts() and fetchBenchmark() helpers in app/desktop/src/api.js and extended checkBackendHealth() with version, build, fastMode, cloudConfigured, and modelRoles.
- Appended responsive dark-cyan Neo-HUD Arc Ring and telemetry console styling in app/desktop/src/style.css.

## v2.9.0 (2026-12-19) — J.A.R.V.I.S Neo-HUD Dark Cyan Arc-Ring Interface
- Applied obsidian-noir dark cyan Neo-HUD theme, glowing animated Arc Ring centerpiece, and cyan command composer in style.css.

## v2.8.0 (2026-12-19) — Voice Latency Telemetry & Explicit Cloud/Local/Balanced Mode Settings
- Added jarvis-local-assistant/backend/monitoring/voice_latency.py (VoiceLatencyTracker) to measure mic, speech-end, STT, LLM first-token, TTS first-audio, and playback timestamps.
- Added jarvis-local-assistant/backend/config/voice_settings.py (VoiceSettings) enforcing explicit cloud / local / balanced provider routing with optional fallback.
- Verified architecture scan, VoiceLatencyTracker report formatting, VoiceSettings routing checks, and 7/7 architecture unit tests.

## v2.7.0 (2026-12-19) — Admin Master Router, Bilingual Auto-Voice, Live Streaming & Parallel Agent Sync
- Added app/backend/admin_router.py: pre-LLM compound command splitter, real skill-ID alignment across 15 agent mappings, SQLite self-learning shortcut cache (workspace/jarvis_shortcuts.db), and strict destructive-action safety gate.
- Exposed GET /api/admin/shortcuts and POST /api/admin/match-skills endpoints and wired instant parallel dispatch under AGENT_SEMAPHORE(8).
- Added instant pre-LLM reflexes (<35 ms) for greetings, identity, thanks, language switch commands, and latency complaints.
- Added ~60-token fast chat path (ask_fast_chat) and live token-by-token SSE streaming (event: delta) in app/backend/app.py, api.js, and main.jsx.
- Fixed bilingual voice matching: removed forced-Hindi override on voice mode; auto-matches English, Hindi, and Hinglish while keeping UI text in English, plus instant voice language switch commands.
- Upgraded voice speed: 500 ms silence commit, 350 ms echo cooldown, +12% Edge TTS rate, 205 macOS say rate, and persistent workspace/tts_cache/ MP3 phrase cache.
- Parallelized independent multi-agent tasks (only holding document/file write tasks behind research synthesis), added _DEFAULT_AGENT_SKILLS fallback, and rendered live active-agent pills in the command box and pending bubble.
- Added live latency_ms badges on completed chat replies, created app/bump_version.py for append-only version history updates, and rebuilt/codesigned JARVIS.app (CODESIGN OK).

## v2.6.0 (2026-12-19) — Modular 12-System Architecture & Routing Alignment
- Built the complete modular `jarvis-local-assistant/` layout (`main.py`, `api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `tests/`, `frontend/`, `data/`, `logs/`, `backups/`, `.env`, `.env.example`, `requirements.txt`).
- Aligned comparison-vs-coding routing in both `jarvis-local-assistant/backend/core/intent_router.py` and `app/backend/app.py` so prompts like `"analyze and compare React vs Vue"` stay on `qwen2.5:7b-instruct` in `fast_mode` instead of switching to `qwen2.5-coder:7b`.
- Verified `6/6` unit tests in `jarvis-local-assistant/backend/tests/test_architecture.py` and `8` FastAPI routes importing cleanly via `.venv311`.
- Updated `ROADMAP_STATUS.md` and `README_JARVIS_AI.md` to reflect both the desktop app (`app/`) and modular backend (`jarvis-local-assistant/`).

## v2.5.0 (2026-12-19) — Rapid Response Mode, Always-Awake Voice & Hybrid Cloud Ready
- Enabled **Always-Awake mode** by default in `VoiceAssistantBar.jsx` with faster `850ms` silence commit (no need to repeat "Hey Jarvis" after opening).
- Enabled `fast_mode` in `jarvis_config.json` and `app.py` to keep everyday commands on warm `qwen2.5:7b-instruct` instead of swapping to 7.7 GB `gemma4:12b` on 16 GB M1.
- Tuned Ollama `num_predict` to `420` for faster turnaround while keeping full multi-agent tool calls intact.
- Added optional zero-dependency `app/backend/cloud_brain.py` and `.env.example` so adding `OPENAI_API_KEY` + `JARVIS_CLOUD_MODEL` enables hybrid cloud reasoning with automatic local fallback.

## v2.4.0 (2026-12-19) — Version Tracking & Enhanced Remote Web-Task Agent
- Added `VERSION.json`, `CHANGELOG.md`, and `GET /api/version` endpoint (also surfaced in `GET /health`).
- Added live **Version & Update History** card inside `SettingsPanel.jsx` so you can always see which version is running.
- Upgraded `app/backend/remote_agent.py` with structured web-task workflow knowledge (search/browse → scan & extract text → find answer / solve problem → prepare form/textarea/select mapping → approval-gated submit).
- Added `extract_text_fields()` and `build_form_fill_plan()` helpers with self-tests.

## v2.3.0 (2026-12-19) — Launcher & Self-Diagnostic Fixes
- Updated `app/start_jarvis.command` to invoke `.venv311/bin/python -m uvicorn` and fall back to launching `JARVIS.app/Contents/MacOS/JARVIS` directly if `open` fails.
- Verified all 5 `self_heal_agent` checks healthy (`python_syntax`, `config`, `sqlite_integrity`, `ollama`, `voice_engine`).

## v2.2.0 (2026-12-19) — Cleanup, Model Alignment & UI Filtering
- Added central `app/backend/paths.py` as single source of truth for workspace, model store, DBs, and model role defaults.
- Refactored 17 backend Python modules to import from `paths.py`.
- Aligned `synthesis_agent.py` to `gemma4:12b` and `tracker.py` to `qwen2.5:7b-instruct`.
- Updated `SettingsPanel.jsx` to display only active updated models (`qwen2.5:7b-instruct`, `qwen2.5-coder:7b`, `gemma4:12b`, `nomic-embed-text`).
- Removed duplicate backup folders, `.DS_Store`, `__pycache__`, and workspace test clutter.

## v2.1.0 (2026-12-19) — Single Self-Contained JARVIS AI Bundle
- Consolidated `app/`, `workspace/`, `docs/`, and `models/ollama/` inside `/Users/ankush/Downloads/JARVIS AI`.
- Rebuilt and signed `JARVIS.app` (`CODESIGN OK`).
