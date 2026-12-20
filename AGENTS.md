# AGENTS.md — Repository Guide for Codex & Contributors

> **Repository:** JARVIS AI (`v2.11.0`, Build `20261219.12`)  
> **Scope:** `/Users/ankush/Downloads/JARVIS AI`  
> **Development Attribution:** Coded and developed with Codex.

This file defines architecture boundaries, coding conventions, model-routing rules, safety guardrails, and verification commands for agents and engineers working on **JARVIS AI**.

---

## 1. Repository Layout

| Path | Responsibility |
| :--- | :--- |
| `app/backend/` | Desktop FastAPI backend, `admin_router.py`, `coordinator.py`, `paths.py`, `skills_registry.py`, `jarvis_guard.py`, `safety_manager.py`, `self_heal_agent.py`, voice/vision/browser/remote/swarm/architect agents, and `tests/test_jarvis.py`. |
| `app/desktop/` | React + Vite + Electron UI (`NeoHudPanel.jsx`, `VoiceAssistantBar.jsx`, `EmbeddedBrowser.jsx`, `HistoryPanel.jsx`, `SettingsPanel.jsx`, `TasksPanel.jsx`, `TrackerPanel.jsx`, `AutomationsPanel.jsx`, `MemoriesPanel.jsx`, `WorkspacePanel.jsx`, `LogsPanel.jsx`). |
| `app/start_jarvis.command` | One-click macOS launcher for Ollama, the FastAPI backend, and `JARVIS.app`. |
| `app/stop_jarvis.command` | Graceful shutdown script for local JARVIS services. |
| `app/bump_version.py` | Append-only version & changelog helper updating `VERSION.json` and `CHANGELOG.md`. |
| `jarvis-local-assistant/` | Modular 12-system backend (`api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `config/`, `monitoring/`, and `tests/test_architecture.py`). |
| `docs/` | Project roadmap (`JARVIS_Project_Status_and_Roadmap.docx`), full history & architecture guide (`PROJECT_HISTORY_AND_ARCHITECTURE.md`), and submission evidence pack (`CODEX_EVIDENCE_PACK.md`). |
| `models/MODELS_MANIFEST.txt` | Local Ollama model manifest. Actual ~18 GB model weights under `models/ollama/` are gitignored. |
| `VERSION.json` / `CHANGELOG.md` / `ROADMAP_STATUS.md` | Version metadata, release history, and 10-stage implementation status checklist. |

---

## 2. Model & Reasoning-Effort Discipline

Always select the lightest model or execution path that reliably solves the task — avoid unnecessary 12B RAM swaps on 16 GB Apple Silicon:

| Tier | Route / Model | When to Use |
| :--- | :--- | :--- |
| **0 — Pre-LLM Reflex** | Rule-based (`<35 ms`) | Greetings, identity, thanks, language switches (`"in Hindi"`, `"in English"`), latency complaints. |
| **1 — Fast General / Voice** | `qwen2.5:7b-instruct` (`fast_mode: true`) | Everyday commands, tool routing, short chat replies, quick comparisons (e.g., `"analyze and compare React vs Vue"`). |
| **2 — Specialist Coding** | `qwen2.5-coder:7b` | Code generation, refactoring, debugging, syntax fixes. |
| **3 — Deep Synthesis** | `gemma4:12b` | Multi-source research synthesis and long analytical reports where depth justifies RAM swap. |
| **4 — Semantic Embeddings** | `nomic-embed-text:latest` | Vector indexing and retrieval in SQLite semantic memory. |
| **Optional Hybrid Cloud** | `cloud_brain.py` / `VoiceSettings` | Opt-in only via `.env` (`cloud` / `local` / `balanced` policies); automatic offline fallback to Ollama. |

Legacy models (`llama3.2*`, `qwen3:*`) are filtered out of UI dropdowns and must not be reintroduced as defaults.

---

## 3. Coding Conventions & Architecture Rules

1. **Single Path Source of Truth:** Always resolve workspace, database, and model paths through `app/backend/paths.py` (or `jarvis-local-assistant/backend/core/config.py` inside the modular backend). Never hardcode user-specific absolute paths in new modules.
2. **Parallel Agent Execution:** Route independent tasks concurrently under `AGENT_SEMAPHORE(8)`. Hold downstream writers (`document` / `file`) only when they depend on upstream research/synthesis output.
3. **Bilingual Voice Discipline:** Keep UI labels and chrome in English while allowing spoken replies to auto-match English, Hindi, or Hinglish. Respect `BARGE_IN_RMS_THRESHOLD=0.045`, `180ms` sustained hold, and `450ms` echo-onset guard in `VoiceAssistantBar.jsx`.
4. **Append-Only Versioning:** Update versions using `python app/bump_version.py` so `VERSION.json` and `CHANGELOG.md` stay synchronized without erasing history.
5. **Minimal, Verified Changes:** Touch only the files required for the task, and run the relevant verification suite before committing.

---

## 4. Non-Negotiable Safety Boundaries

- **No arbitrary LLM shell execution:** Do not add unrestricted `shell=True` execution paths.
- **Workspace-scoped code execution:** Code runs stay inside the active JARVIS workspace with timeouts.
- **SSRF-hardened browsing:** Headless browser tools allow public HTTPS URLs only (reject loopback/private IPs and non-HTTPS schemes).
- **Allowlisted macOS app control:** Keep app actions allowlisted in `mac_agent.py`; do not add blind global pointer-clicking across arbitrary apps.
- **Approval-gated external submissions:** `remote_agent.py` and browser automation must stop at `requires_approval_to_submit: true` (`awaiting_user_approval`) before submitting external forms.
- **Declarative learned skills:** Persist learned skills in `learned_skills.json`; never silently rewrite core backend Python source files at runtime.
- **No secrets in Git:** Never commit `.env` files, API keys, runtime SQLite DBs, logs, `tts_cache/`, `node_modules/`, `.venv*`, `release/`, or `models/ollama/`.

---

## 5. Verification Commands

Run all checks from `/Users/ankush/Downloads/JARVIS AI`:

```bash
# 1. Desktop backend syntax check
cd app/backend
./.venv311/bin/python -m py_compile *.py

# 2. Desktop backend test suite (15 tests)
./.venv311/bin/python tests/test_jarvis.py

# 3. Modular 12-system architecture tests (7 tests)
cd ../../jarvis-local-assistant
../app/backend/.venv311/bin/python -m unittest discover -s backend/tests -v

# 4. Desktop UI production build (optional when touching app/desktop/)
cd ../app/desktop
npm run build
```

---

## 6. Commit & Documentation Discipline

- Keep commit messages descriptive and scoped (`feat:`, `fix:`, `docs:`, `chore:`).
- Update `ROADMAP_STATUS.md` **only** for verified working items (`[x]`); leave planned or unconfigured items unchecked (`[ ]`).
- Document architectural decisions, fallbacks, and model trade-offs in `docs/PROJECT_HISTORY_AND_ARCHITECTURE.md` and `docs/CODEX_EVIDENCE_PACK.md`.
