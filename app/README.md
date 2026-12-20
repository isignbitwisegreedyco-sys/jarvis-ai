# JARVIS — Local-First Desktop Assistant

This app lives inside `/Users/ankush/Downloads/JARVIS AI/app/` and uses:
- `/Users/ankush/Downloads/JARVIS AI/workspace/` for all assistant data, memory DB (`jarvis_memory.db`), notes, and reports
- `/Users/ankush/Downloads/JARVIS AI/models/ollama/` for local Ollama models (`qwen2.5:7b-instruct`, `qwen2.5-coder:7b`, `gemma4:12b`, `nomic-embed-text`, `llama3.2:latest`)
- Electron desktop window (`app/desktop/release/mac-arm64/JARVIS.app`) with React UI and FastAPI backend (`127.0.0.1:8765`)

## Start & Stop
- **Start:** Double-click or run `start_jarvis.command` (or open `desktop/release/mac-arm64/JARVIS.app`).
- **Stop:** Run `stop_jarvis.command`.

## Troubleshooting
- Check backend health: `http://127.0.0.1:8765/health`
- Run backend diagnostics:
  ```bash
  cd "/Users/ankush/Downloads/JARVIS AI/app/backend"
  .venv311/bin/python self_heal_agent.py
  ```
- See `../README_JARVIS_AI.md` and `JARVIS_PROTOTYPE_AND_BACKUP.md` for full structure and rebuild steps.
