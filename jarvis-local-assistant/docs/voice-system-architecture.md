# JARVIS 2.0 Voice System Architecture

Main Folder: `/Users/ankush/Downloads/JARVIS AI`  
Current Code Version: **v2.8.0** (Build `20261219.8` — Neo-HUD CSS v2.9.0 ready to rebuild)

## Verified Live Components
- **Pre-LLM Instant Reflexes (`app/backend/app.py`)**: Replies to greetings, identity, thanks, language switch commands, and latency complaints in `< 35 ms` without calling Ollama.
- **Fast Live Chat & Streaming (`app/backend/app.py`, `app/desktop/src/api.js`, `main.jsx`)**: Pure conversational queries bypass the 6,316-char JSON tool planner and use a ~60-token prompt with `event: delta` token streaming into the pending chat bubble.
- **Bilingual Auto-Detection**: English input -> English text & voice (`en-IN-NeerjaExpressiveNeural`). Hindi (Devanagari) -> English text + Hindi voice (`hi-IN-SwaraNeural`). Hinglish -> English text + Hinglish voice (`en-IN-NeerjaExpressiveNeural`). Explicit voice switch commands (`"Speak in Hindi"`, `"Switch to English"`, `"Switch to Hinglish"`, `"Bilingual mode"`).
- **Voice Speed Tuning**: `500 ms` silence commit, `350 ms` echo cooldown (`VoiceAssistantBar.jsx`), `silence_seconds: 0.6` (`jarvis_config.json`), Edge TTS `rate="+12%"` with persistent MP3 phrase cache (`workspace/tts_cache/`), macOS `say` default rate `205`.
- **Parallel Admin Dispatch (`app/backend/admin_router.py`)**: Compound command splitting, real `skills_registry.py` alignment across 15 agent mappings, SQLite self-learning shortcut cache (`workspace/jarvis_shortcuts.db`), strict destructive-action safety gate, and live `active_agents` pills in the command box under `AGENT_SEMAPHORE(8)`.
- **Voice Telemetry & Mode Settings (`jarvis-local-assistant/backend/`)**:
  - `monitoring/voice_latency.py` (`VoiceLatencyTracker`) — records mic, speech-end, STT, LLM first-token, TTS first-audio, and playback timestamps.
  - `config/voice_settings.py` (`VoiceSettings`) — explicit `cloud` / `local` / `balanced` provider routing with optional local fallback.
- **Neo-HUD Interface (`app/desktop/src/style.css`)**: Dark obsidian-cyan HUD palette with animated glowing Arc Ring centerpiece and cyan command composer.

## Pending / Optional (Honest Status)
- **Cloud AI (`OPENAI_API_KEY`)**: Currently blank in `.env` (`cloud_configured: false`), so requests run locally on Ollama (`qwen2.5:7b-instruct`). Add your key locally in `jarvis-local-assistant/.env` (never paste keys in chat) to enable live cloud models and Realtime voice (`gpt-realtime-2.1`).
- **Optional Python Packages**: `openwakeword`, `chromadb`, and `pytest` are not installed in `.venv311` (fallback uses energy/browser wake detection, SQLite + `nomic-embed-text`, and `unittest`).
- **Live Microphone Benchmarking**: End-to-end acoustic latency (room noise, mic hardware, network TTS jitter) must be measured live on the MacBook Air M1.
- **Packaged `JARVIS.app` Rebuild for v2.9.0 CSS**: Run `npm run build` and `electron-builder --mac --dir` in Terminal after the Neo-HUD CSS update.

## Target Latency Format
```text
[JARVIS VOICE METRICS]
Microphone started:          0.0 ms
Speech ended:                0.0 ms
STT final transcript:        <measured>
LLM first token:             <measured>
TTS first audio:             <measured>
Playback started:            <measured>
End of speech -> first text: <measured>
End of speech -> first audio:<measured>
```
