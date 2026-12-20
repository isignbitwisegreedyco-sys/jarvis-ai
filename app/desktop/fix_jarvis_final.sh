#!/bin/bash
set -e

echo "===== JARVIS ELECTRON REPAIR ====="

# Backup
cp electron/main.cjs electron/main.cjs.before-final-fix

# Write corrected Electron entry point
cat > electron/main.cjs <<'EOF'
const { app, BrowserWindow } = require('electron');
const path = require('path');

const DEV_URL = 'http://127.0.0.1:5173';
const FRONTEND_FILE = path.resolve(
  __dirname,
  '../../frontend/dist/index.html'
);

let mainWindow;

async function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 850,
    minWidth: 900,
    minHeight: 650,
    backgroundColor: '#090d18',
    show: false,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  mainWindow.webContents.on('did-fail-load',
    (_event, code, description, url) => {
      if (code !== -3) {
        console.error('[JARVIS] Load failed:', code, description, url);
      }
    }
  );

  mainWindow.webContents.on('console-message', (_event, details) => {
    console.log('[JARVIS Renderer]', details.message);
  });

  const production = app.isPackaged ||
    process.env.JARVIS_PRODUCTION === '1';

  if (production) {
    console.log('[JARVIS] Loading production frontend:', FRONTEND_FILE);
    await mainWindow.loadFile(FRONTEND_FILE);
  } else {
    console.log('[JARVIS] Loading development frontend:', DEV_URL);

    try {
      await mainWindow.loadURL(
        process.env.JARVIS_DEV_URL || DEV_URL
      );
    } catch (error) {
      console.error('[JARVIS] Vite unavailable:', error.message);

      console.log('[JARVIS] Falling back to production frontend');
      await mainWindow.loadFile(FRONTEND_FILE);
    }
  }

  mainWindow.webContents.openDevTools({ mode: 'detach' });
}

app.whenReady().then(async () => {
  try {
    await createWindow();
  } catch (error) {
    console.error('[JARVIS] Startup failed:', error);
  }

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});
EOF

echo ""
echo "===== CHECKING FRONTEND ====="

if [ ! -f ../frontend/dist/index.html ]; then
  echo "Building frontend..."
  cd ../frontend
  npm run build
  cd ../desktop
fi

echo ""
echo "===== CHECKING ELECTRON SYNTAX ====="
node --check electron/main.cjs

echo ""
echo "===== CHECKING FRONTEND FILE ====="
test -f ../frontend/dist/index.html && echo "Frontend: OK"

echo ""
echo "===== REPAIR COMPLETE ====="
echo "Backup: electron/main.cjs.before-final-fix"
echo "Electron entry point: electron/main.cjs"
echo ""
echo "Next: run npm run dev"
