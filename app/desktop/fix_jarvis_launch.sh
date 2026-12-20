#!/bin/bash
set -e

echo "================================"
echo " JARVIS DESKTOP REPAIR"
echo "================================"

# 1. Find Electron entry point
MAIN=$(node -e "
const p=require('./package.json');
console.log(p.main || 'main.js');
")

echo "Electron entry: $MAIN"

# 2. Check entry point exists
if [ ! -f "$MAIN" ]; then
  echo "ERROR: Electron entry point not found: $MAIN"
  echo "Available main files:"
  find . -maxdepth 3 -type f \
    \( -name 'main.js' -o -name 'main.cjs' -o -name 'main.mjs' \) \
    -not -path './node_modules/*'
  exit 1
fi

# 3. Backup entry point
cp "$MAIN" "$MAIN.jarvis-backup"

# 4. Ensure frontend production build exists
if [ ! -f "../frontend/dist/index.html" ]; then
  echo "Building React frontend..."
  cd ../frontend
  npm run build
  cd ../desktop
fi

# 5. Inspect Electron loading configuration
echo "Checking Electron loading configuration..."

grep -nE 'loadURL|loadFile|BrowserWindow' "$MAIN" || true

# 6. Validate frontend output
if [ ! -f "../frontend/dist/index.html" ]; then
  echo "ERROR: React build output missing."
  exit 1
fi

echo "React frontend build found."

# 7. Print final instructions
echo "================================"
echo "DIAGNOSTICS COMPLETED"
echo "================================"
echo "Electron entry: $MAIN"
echo "Frontend: ../frontend/dist/index.html"
echo ""
echo "Backup: $MAIN.jarvis-backup"
echo ""
echo "No existing application code was replaced."
echo "Send the output and entry-point contents for final repair."
