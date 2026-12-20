#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
JARVIS_ROOT="$(cd "$PROJECT_DIR/.." && pwd)"
WORKSPACE_DIR="${JARVIS_WORKSPACE:-$JARVIS_ROOT/workspace}"
PID_FILE="$WORKSPACE_DIR/backend.pid"

if [ -f "$PID_FILE" ]; then
  PID="$(cat "$PID_FILE")"
  if kill -0 "$PID" >/dev/null 2>&1; then
    echo "Stopping JARVIS backend (PID $PID)..."
    kill "$PID" || true
  fi
  rm -f "$PID_FILE"
else
  pkill -f "uvicorn app:app --host 127.0.0.1 --port 8765" >/dev/null 2>&1 || true
fi

echo "JARVIS backend stopped."
