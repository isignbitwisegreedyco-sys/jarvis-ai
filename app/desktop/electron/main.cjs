const { app, BrowserWindow, globalShortcut, Menu, screen, session, systemPreferences } = require('electron');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const http = require('node:http');
const os = require('node:os');
const path = require('node:path');

const BACKEND_HOST = '127.0.0.1';
const BACKEND_PORT = 8765;
const HEALTH_URL = `http://${BACKEND_HOST}:${BACKEND_PORT}/health`;

const FULL_SIZE = { width: 1120, height: 760, minWidth: 800, minHeight: 600 };
const COMPACT_SIZE = { width: 360, height: 220, minWidth: 320, minHeight: 180 };
const COMPACT_SHORTCUT = 'CommandOrControl+Shift+J';

let backendProcess = null;
let mainWindow = null;
let isCompactMode = false;

function resolveBackendDir() {
  const candidates = [
    process.env.JARVIS_BACKEND_DIR,
    path.resolve(__dirname, '../../backend'),
    path.resolve(process.resourcesPath || '', '../../../../../backend'),
    path.join(os.homedir(), 'Downloads', 'JARVIS AI', 'app', 'backend'),
  ].filter(Boolean);

  for (const dir of candidates) {
    if (fs.existsSync(path.join(dir, 'app.py'))) {
      return dir;
    }
  }
  return null;
}

function checkHealth(timeoutMs = 1500) {
  return new Promise((resolve) => {
    const req = http.get(HEALTH_URL, { timeout: timeoutMs }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
    req.on('error', () => resolve(false));
  });
}

async function waitForBackend(timeoutMs = 8000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await checkHealth(1000)) return true;
    await new Promise((r) => setTimeout(r, 350));
  }
  return false;
}

async function ensureBackendRunning() {
  if (await checkHealth(1200)) {
    console.log('[JARVIS] Backend already running on port', BACKEND_PORT);
    return;
  }

  const backendDir = resolveBackendDir();
  if (!backendDir) {
    console.error('[JARVIS] Could not locate backend/app.py to auto-start backend.');
    return;
  }

  const venvPython = path.join(backendDir, '.venv311', 'bin', 'python');
  const pythonBin = fs.existsSync(venvPython) ? venvPython : 'python3';

  const useModular = process.env.JARVIS_USE_MODULAR === '1';
  const modularRoot = path.resolve(backendDir, '../../jarvis-local-assistant');
  const spawnCwd = useModular && fs.existsSync(path.join(modularRoot, 'backend', 'main.py')) ? modularRoot : backendDir;
  const appTarget = useModular && spawnCwd === modularRoot ? 'backend.main:app' : 'app:app';

  console.log('[JARVIS] Auto-starting backend:', pythonBin, appTarget, 'in', spawnCwd);
  try {
    const workspaceDir = process.env.JARVIS_WORKSPACE || path.resolve(backendDir, '../../workspace');
    backendProcess = spawn(
      pythonBin,
      ['-m', 'uvicorn', appTarget, '--host', BACKEND_HOST, '--port', String(BACKEND_PORT)],
      {
        cwd: spawnCwd,
        stdio: 'pipe',
        env: { ...process.env, PYTHONUNBUFFERED: '1', JARVIS_WORKSPACE: workspaceDir },
      }
    );

    backendProcess.stdout?.on('data', (chunk) => {
      process.stdout.write(`[JARVIS Backend] ${chunk}`);
    });
    backendProcess.stderr?.on('data', (chunk) => {
      process.stderr.write(`[JARVIS Backend] ${chunk}`);
    });
    backendProcess.on('exit', (code, signal) => {
      console.log(`[JARVIS] Backend exited (code=${code}, signal=${signal})`);
      backendProcess = null;
    });

    const ready = await waitForBackend(8000);
    console.log('[JARVIS] Backend auto-start status:', ready ? 'ONLINE' : 'STILL STARTING');
  } catch (err) {
    console.error('[JARVIS] Failed to auto-start backend:', err.message);
    backendProcess = null;
  }
}

function stopOwnedBackend() {
  if (backendProcess && !backendProcess.killed) {
    try {
      backendProcess.kill('SIGTERM');
    } catch {
      // Ignore already exited child process
    }
    backendProcess = null;
  }
}

async function ensureMicrophoneAccess() {
  if (process.platform === 'darwin' && typeof systemPreferences.askForMediaAccess === 'function') {
    try {
      const granted = await systemPreferences.askForMediaAccess('microphone');
      console.log('[JARVIS] macOS microphone access:', granted ? 'granted' : 'denied');
    } catch (err) {
      console.error('[JARVIS] Microphone permission check failed:', err.message);
    }
  }
}

function configureMediaPermissions() {
  session.defaultSession.setPermissionCheckHandler((_webContents, permission) => {
    return permission === 'media';
  });

  session.defaultSession.setPermissionRequestHandler((_webContents, permission, callback) => {
    callback(permission === 'media');
  });
}

function positionCompactBottomRight(win) {
  const { workArea } = screen.getPrimaryDisplay();
  const margin = 18;
  const x = Math.max(workArea.x, workArea.x + workArea.width - COMPACT_SIZE.width - margin);
  const y = Math.max(workArea.y, workArea.y + workArea.height - COMPACT_SIZE.height - margin);
  win.setBounds({ x, y, width: COMPACT_SIZE.width, height: COMPACT_SIZE.height }, true);
}

function toggleCompactOverlay() {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  isCompactMode = !isCompactMode;

  if (isCompactMode) {
    mainWindow.setMinimumSize(COMPACT_SIZE.minWidth, COMPACT_SIZE.minHeight);
    mainWindow.setAlwaysOnTop(true, 'floating');
    positionCompactBottomRight(mainWindow);
  } else {
    mainWindow.setAlwaysOnTop(false);
    mainWindow.setMinimumSize(FULL_SIZE.minWidth, FULL_SIZE.minHeight);
    mainWindow.setSize(FULL_SIZE.width, FULL_SIZE.height, true);
    mainWindow.center();
  }

  if (!mainWindow.isVisible()) mainWindow.show();
  mainWindow.focus();
}

function buildAppMenu() {
  const template = [
    ...(process.platform === 'darwin' ? [{ role: 'appMenu' }] : []),
    { role: 'editMenu' },
    {
      label: 'View',
      submenu: [
        {
          label: 'Toggle Compact Overlay',
          accelerator: COMPACT_SHORTCUT,
          click: () => toggleCompactOverlay(),
        },
        { type: 'separator' },
        { role: 'reload' },
        { role: 'toggleDevTools' },
      ],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

function createWindow() {
  const win = new BrowserWindow({
    width: FULL_SIZE.width,
    height: FULL_SIZE.height,
    minWidth: FULL_SIZE.minWidth,
    minHeight: FULL_SIZE.minHeight,
    backgroundColor: '#090d18',
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webviewTag: true
    }
  });
  mainWindow = win;
  isCompactMode = false;

  win.on('closed', () => {
    if (mainWindow === win) mainWindow = null;
  });

  const devUrl = process.env.VITE_DEV_SERVER_URL || process.env.JARVIS_DEV_URL;

  if (!app.isPackaged && devUrl) {
    console.log('[JARVIS] Loading development frontend:', devUrl);
    win.loadURL(devUrl);
  } else {
    const indexPath = path.join(__dirname, '../dist/index.html');
    console.log('[JARVIS] Loading production frontend:', indexPath);
    win.loadFile(indexPath);
  }

  win.webContents.on('did-fail-load', (_event, errorCode, errorDescription, validatedURL) => {
    if (errorCode !== -3) {
      console.error('[JARVIS] Frontend loading failed:', errorCode, errorDescription, validatedURL);
    }
  });
}

app.whenReady().then(async () => {
  configureMediaPermissions();
  buildAppMenu();
  await ensureBackendRunning();
  await ensureMicrophoneAccess();
  createWindow();

  const registered = globalShortcut.register(COMPACT_SHORTCUT, () => {
    toggleCompactOverlay();
  });
  if (!registered) {
    console.warn('[JARVIS] Could not register global shortcut:', COMPACT_SHORTCUT);
  }

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
});

app.on('before-quit', () => {
  stopOwnedBackend();
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    stopOwnedBackend();
    app.quit();
  }
});
