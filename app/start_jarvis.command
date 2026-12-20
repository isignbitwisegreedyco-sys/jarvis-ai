#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
JARVIS_ROOT="$(cd "$PROJECT_DIR/.." && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"
APP_BUNDLE="$PROJECT_DIR/desktop/release/mac-arm64/JARVIS.app"
WORKSPACE_DIR="${JARVIS_WORKSPACE:-$JARVIS_ROOT/workspace}"
MODELS_DIR="$JARVIS_ROOT/models/ollama"
OLLAMA_URL="http://127.0.0.1:11434"
BACKEND_URL="http://127.0.0.1:8765"
MODEL="qwen2.5:7b-instruct"

export JARVIS_WORKSPACE="$WORKSPACE_DIR"
if [ -d "$MODELS_DIR" ]; then
  export OLLAMA_MODELS="$MODELS_DIR"
fi

mkdir -p "$WORKSPACE_DIR"

find_ollama() {
  local candidates=(
    "$(command -v ollama 2>/dev/null || true)"
    "/opt/homebrew/bin/ollama"
    "/usr/local/bin/ollama"
    "/Applications/Ollama.app/Contents/Resources/ollama"
  )
  for c in "${candidates[@]}"; do
    if [ -n "$c" ] && [ -x "$c" ]; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

echo "Starting JARVIS Local Assistant..."

# 1. Start Ollama if not already running
if ! curl -sf "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
  OLLAMA_BIN="$(find_ollama || true)"
  if [ -n "$OLLAMA_BIN" ]; then
    echo "Starting Ollama ($OLLAMA_BIN)..."
    nohup "$OLLAMA_BIN" serve >"$WORKSPACE_DIR/ollama.log" 2>&1 &
    for _ in $(seq 1 20); do
      if curl -sf "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
        break
      fi
      sleep 0.5
    done
  elif [ -d "/Applications/Ollama.app" ]; then
    echo "Starting Ollama.app..."
    open -a Ollama >/dev/null 2>&1 || true
    for _ in $(seq 1 20); do
      if curl -sf "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
        break
      fi
      sleep 0.5
    done
  else
    echo "Warning: Ollama binary/app not found. Install or start Ollama manually if local models fail to respond."
  fi
fi

# 2. Pre-warm model in RAM (keep_alive=30m) so the first command is fast
if curl -sf "$OLLAMA_URL/api/tags" >/dev/null 2>&1; then
  echo "Warming up $MODEL in memory..."
  curl -sf -X POST "$OLLAMA_URL/api/generate" \
    -H "Content-Type: application/json" \
    -d "{\"model\":\"$MODEL\",\"prompt\":\"\",\"keep_alive\":\"30m\"}" \
    >/dev/null 2>&1 || true
fi

# 3. Start FastAPI backend if not already running
if ! curl -sf "$BACKEND_URL/health" >/dev/null 2>&1; then
  echo "Starting FastAPI backend on 127.0.0.1:8765..."
  PYTHON_BIN="$BACKEND_DIR/.venv311/bin/python"
  if [ ! -x "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
  fi
  (
    cd "$BACKEND_DIR"
    nohup "$PYTHON_BIN" -m uvicorn app:app --host 127.0.0.1 --port 8765 \
      >"$WORKSPACE_DIR/backend.log" 2>&1 &
    echo $! >"$WORKSPACE_DIR/backend.pid"
  )
  for _ in $(seq 1 30); do
    if curl -sf "$BACKEND_URL/health" >/dev/null 2>&1; then
      break
    fi
    sleep 0.5
  done
fi

if curl -sf "$BACKEND_URL/health" >/dev/null 2>&1; then
  echo "Backend online: $BACKEND_URL"
else
  echo "Warning: Backend did not respond yet. Check $WORKSPACE_DIR/backend.log"
fi

# 4. Launch JARVIS Desktop App
if [ -d "$APP_BUNDLE" ]; then
  echo "Launching JARVIS.app..."
  if ! open "$APP_BUNDLE" >/dev/null 2>&1; then
    nohup "$APP_BUNDLE/Contents/MacOS/JARVIS" >/dev/null 2>&1 &
  fi
else
  echo "Warning: App bundle not found at $APP_BUNDLE"
fi

echo "Done! JARVIS is ready."
