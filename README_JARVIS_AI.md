# JARVIS AI — Single Self-Contained Main Folder

Everything required to run and update JARVIS locally lives inside this folder (`/Users/ankush/Downloads/JARVIS AI`).

| Folder / File | Size | Contents |
| :--- | :--- | :--- |
| `app/` | ~1.5 GB | Clean backend (`FastAPI`, Python `.venv311`, SQLite tracker DB, 17+ agents), Electron/React desktop app, rebuilt & signed `JARVIS.app`, and `start_jarvis.command` / `stop_jarvis.command` |
| `jarvis-local-assistant/` | — | Modular 12-system architecture (`backend/main.py`, `api/`, `core/`, `voice/`, `intelligence/`, `automation/`, `research/`, `memory/`, `security/`, `tests/`, `frontend/`, `data/`, `logs/`, `backups/`, `.env`, `.env.example`, `requirements.txt`) |
| `workspace/` | ~784 KB | Active JARVIS workspace (`jarvis_memory.db`, resume, notes, logs, generated reports) |
| `models/ollama/` | ~18 GB | All 5 local Ollama models (`qwen2.5:7b-instruct`, `qwen2.5-coder:7b`, `gemma4:12b`, `nomic-embed-text:latest`, `llama3.2:latest`) |
| `models/MODELS_MANIFEST.txt` | — | Model list, IDs, sizes, and role mapping |
| `docs/` | ~44 KB | Project status and roadmap document |
| `ROADMAP_STATUS.md` | — | Live 10-stage implementation checklist (`[x]` verified / `[ ]` pending) |
| `VERSION.json` / `CHANGELOG.md` | — | Active version metadata (`v2.6.0`, Build `20261219.6`) and release history |

## How Paths Are Wired
- `app/start_jarvis.command` and `app/stop_jarvis.command` set `JARVIS_WORKSPACE` to `JARVIS AI/workspace` and `OLLAMA_MODELS` to `JARVIS AI/models/ollama`.
- `app/desktop/electron/main.cjs` (and the rebuilt `app/desktop/release/mac-arm64/JARVIS.app`) resolves the backend to `JARVIS AI/app/backend` and passes `JARVIS_WORKSPACE` automatically.
- `jarvis-local-assistant/backend/core/config.py` loads `.env` automatically and resolves `workspace/`, `data/`, `logs/`, and `backups/` cleanly.
- All 17 backend Python modules in `app/backend/` default to `JARVIS AI/workspace` whenever `JARVIS_WORKSPACE` is unset.

## Daily Launch & Stop
- **Start Desktop App:** Double-click or run `app/start_jarvis.command` (or open `app/desktop/release/mac-arm64/JARVIS.app`).
- **Start Modular Backend (port `8765`):**
```bash
cd "/Users/ankush/Downloads/JARVIS AI/jarvis-local-assistant"
"/Users/ankush/Downloads/JARVIS AI/app/backend/.venv311/bin/python" -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```
- **Stop:** Run `app/stop_jarvis.command`.

## Rebuild Desktop App (Offline)
```bash
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
cd "/Users/ankush/Downloads/JARVIS AI/app/desktop"
./node_modules/.bin/electron-builder --mac --dir -c.electronDist=node_modules/electron/dist
codesign --verify --deep --strict release/mac-arm64/JARVIS.app && echo "CODESIGN OK"
```
