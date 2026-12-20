# JARVIS AI

> **Coded and developed with Codex.**

**JARVIS AI** (`v2.11.0`, Build `20261219.12`) is a local-first, multi-agent desktop AI assistant for macOS built with **FastAPI**, **React / Electron**, **Ollama**, and **faster-whisper / edge-tts**. Every runtime component, model path, and workspace lives inside this repository's directory structure.

## Credits & Development

This project was **coded and developed with Codex**, combining iterative architecture design, multi-agent orchestration, voice latency tuning, security guardrails, and the dark-cyan Neo-HUD Electron desktop interface.

- **Version:** `2.11.0` (Build `20261219.12`)
- **Primary Stack:** Python 3.11, FastAPI, SQLite, Playwright, React, Vite, Electron, Ollama
- **Development Attribution:** Coded and developed with Codex

## Key Capabilities

- **Neo-HUD Dark Cyan Desktop Interface (`app/desktop/`):** Always-visible Arc-Ring header (`NeoHudStrip`), persistent right-hand telemetry console (`NeoHudPanel` with HUD, Agents, and System tabs), `EmbeddedBrowser.jsx`, `HistoryPanel.jsx`, `VoiceAssistantBar.jsx`, `SettingsPanel.jsx`, `TasksPanel.jsx`, `TrackerPanel.jsx`, `AutomationsPanel.jsx`, `MemoriesPanel.jsx`, `WorkspacePanel.jsx`, and `LogsPanel.jsx`.
- **Fast Voice Conversation Engine (Milestone 1):** Sustained-RMS voice barge-in (`BARGE_IN_RMS_THRESHOLD=0.045`, 180 ms hold, 450 ms echo-onset guard), sentence-by-sentence streaming TTS queue fed from SSE delta tokens (English and Devanagari sentence boundaries), inline English / Hindi / Hinglish continuation detection, greedy `faster-whisper` decoding (`beam_size=1`), and persistent MP3 phrase caching (`tts_cache/`).
- **Admin Master Router & Parallel Multi-Agent Execution (`app/backend/`):** Pre-LLM compound command splitter (`admin_router.py`), SQLite self-learning shortcut cache, `AGENT_SEMAPHORE(8)` parallel execution, and instant reflexes (<35 ms) for greetings, thanks, language switches, and status checks.
- **Modular 12-System Architecture (`jarvis-local-assistant/`):** Clean FastAPI router layout covering `api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `config/`, `monitoring/`, and `tests/`.
- **Safety Boundaries & Approval Gates:** No arbitrary LLM shell execution, workspace-scoped Python runner, SSRF-hardened HTTPS-only browsing, strict allowlisted macOS app control, declarative `learned_skills.json`, and explicit user approval gating for external form submissions (`requires_approval_to_submit: true`).

## Repository Structure

| Path | Description |
| :--- | :--- |
| `app/backend/` | FastAPI desktop backend, multi-agent orchestrator, `admin_router.py`, `remote_agent.py`, `swarm_agent.py`, `architect_agent.py`, `vision_agent.py`, `developer_agent.py`, `voice_agent.py`, `jarvis_guard.py`, and test suite (`tests/test_jarvis.py`). |
| `app/desktop/` | React + Vite + Electron desktop application with Neo-HUD Arc-Ring UI and telemetry panels. |
| `app/start_jarvis.command` | One-click macOS launcher for Ollama, the FastAPI backend, and `JARVIS.app`. |
| `app/stop_jarvis.command` | Clean shutdown script for local JARVIS services. |
| `app/bump_version.py` | Append-only version & changelog helper updating `VERSION.json` and `CHANGELOG.md`. |
| `jarvis-local-assistant/` | Modular 12-system backend architecture with unit tests (`backend/tests/test_architecture.py`), `VoiceLatencyTracker`, and `VoiceSettings`. |
| `models/MODELS_MANIFEST.txt` | Local Ollama model manifest (actual ~18 GB model weights under `models/ollama/` are gitignored). |
| `AGENTS.md` | Codex & contributor guide: architecture boundaries, model-routing discipline, safety rules, and verification commands. |
| `docs/` | Project roadmap (`JARVIS_Project_Status_and_Roadmap.docx`), [history & architecture guide](docs/PROJECT_HISTORY_AND_ARCHITECTURE.md), and [Codex Evidence Pack](docs/CODEX_EVIDENCE_PACK.md). |
| `VERSION.json` | Structured version metadata and full release history (`v2.1.0` → `v2.11.0`). |
| `CHANGELOG.md` | Release notes and milestone history. |
| `ROADMAP_STATUS.md` | 10-stage implementation checklist. |
| `.env.example` | Safe environment template for optional hybrid cloud reasoning. |

## Active Local Model Stack (Ollama)

| Role | Model | Approximate Size |
| :--- | :--- | :--- |
| Main Planner / Fast Voice | `qwen2.5:7b-instruct` | 4.7 GB |
| Coding & Technical Tasks | `qwen2.5-coder:7b` | 4.7 GB |
| Research & Deep Synthesis | `gemma4:12b` | 7.7 GB |
| Semantic Embeddings | `nomic-embed-text:latest` | 274 MB |
| Legacy Fallback (hidden in UI) | `llama3.2:latest` | 2.0 GB |

## Quick Start

1. **Pull required Ollama models** (model binaries are excluded from Git):
   ```bash
   ollama pull qwen2.5:7b-instruct
   ollama pull qwen2.5-coder:7b
   ollama pull gemma4:12b
   ollama pull nomic-embed-text
   ```

2. **Configure optional environment variables:**
   ```bash
   cp .env.example .env
   ```

3. **Set up the Python environment:**
   ```bash
   cd app/backend
   python3.11 -m venv .venv311
   ./.venv311/bin/pip install -r requirements.txt
   ```

4. **Install & build the desktop app:**
   ```bash
   cd app/desktop
   npm install
   npm run build
   ```

5. **Launch JARVIS AI:**
   Double-click `app/start_jarvis.command` (or run `./app/start_jarvis.command` in Terminal).

## Verification

Run the desktop backend test suite:

```bash
cd app/backend
./.venv311/bin/python -m py_compile *.py
./.venv311/bin/python tests/test_jarvis.py
```

Run the modular architecture unit tests:

```bash
cd jarvis-local-assistant
../app/backend/.venv311/bin/python -m unittest discover -s backend/tests -v
```

Latest verified test results:
- `app/backend` `py_compile *.py`: **OK**
- `app/backend/tests/test_jarvis.py`: **15/15 passed**
- `jarvis-local-assistant/backend/tests`: **7/7 passed**

## Security Notes

- Local `.env` files, API keys, runtime SQLite databases, logs, audio caches, `node_modules/`, Python virtual environments, packaged `.app` bundles, and ~18 GB Ollama model weights are intentionally excluded via `.gitignore`.
- Never commit API keys or personal workspace files to a public repository.

---

*Coded and developed with Codex.*
