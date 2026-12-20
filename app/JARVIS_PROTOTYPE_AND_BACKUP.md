# JARVIS Local Assistant — Architecture & Operations Guide

**Main Folder:** `/Users/ankush/Downloads/JARVIS AI`  
**Packaged Desktop App:** `app/desktop/release/mac-arm64/JARVIS.app` (`CODESIGN OK`)  
**Workspace Sandbox:** `/Users/ankush/Downloads/JARVIS AI/workspace`  
**Local Models Store:** `/Users/ankush/Downloads/JARVIS AI/models/ollama`  
**Last Updated:** 19 December 2026 (IST)

## 1. Folder Structure

```text
JARVIS AI/
├── README_JARVIS_AI.md
├── docs/
│   └── JARVIS_Project_Status_and_Roadmap.docx
├── models/
│   ├── MODELS_MANIFEST.txt
│   └── ollama/                      # 5 local Ollama models (~18 GB)
├── workspace/                       # Active JARVIS sandbox (DB, resume, notes, reports)
│   └── jarvis_memory.db
└── app/
    ├── start_jarvis.command         # Starts Ollama (OLLAMA_MODELS), backend (JARVIS_WORKSPACE), JARVIS.app
    ├── stop_jarvis.command          # Stops backend cleanly
    ├── backend/
    │   ├── paths.py                 # Single source of truth for paths & model role defaults
    │   ├── app.py                   # FastAPI orchestrator, model router, Whisper pre-warm
    │   ├── jarvis_config.json       # Browser, wake word, stt_language, links, profile, model roles
    │   ├── jarvis_guard.py          # Pre-LLM rule guard (cancel, time, diagnostics, YouTube, Edge, resume, jobs)
    │   ├── coordinator.py           # Free-agent pool & auto-assignment
    │   ├── voice_agent.py           # Edge Neural / macOS TTS + faster-whisper STT
    │   ├── vision_agent.py          # Screen capture + gemma4:12b vision inspection
    │   ├── mac_agent.py             # Allowlisted app opener, HTTPS browser, YouTube lookup
    │   ├── self_heal_agent.py       # Read-only health diagnostics
    │   ├── research_agent.py        # Multi-provider web search
    │   ├── synthesis_agent.py       # Cited Markdown synthesis (gemma4:12b default)
    │   ├── document_agent.py        # PDF, DOCX, CSV, XLSX, PPTX creation/reading
    │   ├── developer_agent.py       # Safe code inspection & syntax check (qwen2.5-coder:7b)
    │   ├── architect_agent.py       # Project blueprints & code scaffolding
    │   ├── swarm_agent.py           # Multi-step task distribution scripts
    │   ├── remote_agent.py          # Planned procedure execution
    │   ├── goal_loop_agent.py       # Iterative goal execution loop
    │   ├── bulk_email_agent.py      # Draft review generator in workspace/
    │   ├── file_analyzer.py         # Workspace file analysis
    │   ├── task_agent.py            # SQLite tasks & priorities
    │   ├── scheduler_agent.py       # Scheduled automations
    │   ├── memory_store.py          # SQLite conversation history, audit logs, memories
    │   ├── semantic_memory.py       # Vector memory ranking (nomic-embed-text)
    │   ├── behavior_engine.py       # Usage pattern learning
    │   ├── safety_manager.py        # Permission & safety policy checks
    │   ├── profiles.py              # Vault/profile credentials (key stored in workspace/)
    │   ├── tracker.py               # Job application tracker (qwen2.5:7b-instruct scorer)
    │   ├── skills_registry.py       # @skill tags & learned_skills.json
    │   ├── jarvis_tracker.db        # Job application SQLite DB
    │   ├── requirements.txt
    │   ├── tests/test_jarvis.py
    │   └── .venv311/                # Python 3.11 virtual environment
    └── desktop/
        ├── electron/main.cjs        # Auto-starts backend, mic perms, Cmd+Shift+J overlay
        ├── src/                     # React UI + VoiceAssistantBar + SettingsPanel
        └── release/mac-arm64/
            └── JARVIS.app           # Signed arm64 macOS Electron bundle
```

## 2. Active Model Role Mapping

All defaults are defined in `app/backend/paths.py`, `app/backend/jarvis_config.json`, and `models/MODELS_MANIFEST.txt`:

| Role | Model |
| :--- | :--- |
| Planner / Orchestrator & Job Scorer | `qwen2.5:7b-instruct` |
| Coding / Developer & Scaffolding | `qwen2.5-coder:7b` |
| Synthesis / Reasoning / Vision | `gemma4:12b` |
| Semantic Embeddings | `nomic-embed-text` |
| Fast Fallback | `llama3.2:latest` |

## 3. Daily Checks & Rebuild

### Backend Health Check
```bash
cd "/Users/ankush/Downloads/JARVIS AI/app/backend"
.venv311/bin/python -m py_compile *.py && echo "PY_COMPILE OK"
.venv311/bin/python jarvis_guard.py
.venv311/bin/python mac_agent.py
.venv311/bin/python self_heal_agent.py
```

### Offline Desktop Rebuild
```bash
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
cd "/Users/ankush/Downloads/JARVIS AI/app/desktop"
node --check electron/main.cjs
./node_modules/.bin/electron-builder --mac --dir -c.electronDist=node_modules/electron/dist
codesign --verify --deep --strict release/mac-arm64/JARVIS.app && echo "CODESIGN OK"
```
