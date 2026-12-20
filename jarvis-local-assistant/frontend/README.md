# JARVIS Frontend

Connects to the modular FastAPI backend (`backend/main.py`) via REST and WebSocket endpoints:

- `GET /api/status/health` — Backend health, active version, and loaded modules
- `GET /api/status/architecture` — Status of all 12 interconnected intelligence systems
- `POST /api/voice/session` — Start/configure Realtime API voice session (`marin` / `cedar`)
- `POST /api/voice/wake` — Check wake-word detection (`"Hey JARVIS"`)
- `POST /api/tasks/command` — Run a natural-language command through the central orchestrator
- `GET /api/tasks/approvals` — View pending approval requests for sensitive actions
- `POST /api/tasks/approvals/{approval_id}` — Approve or deny a pending action

The existing packaged Electron/React desktop dashboard remains untouched in `/Users/ankush/Downloads/JARVIS AI/app/desktop/`.
