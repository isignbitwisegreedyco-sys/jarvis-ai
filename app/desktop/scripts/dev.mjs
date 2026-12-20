import { spawn } from 'node:child_process';
import http from 'node:http';
import net from 'node:net';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(__dirname, '..');
const HOST = '127.0.0.1';
const PORT = 5173;
const DEV_URL = `http://${HOST}:${PORT}`;
const WAIT_TIMEOUT_MS = 25000;
const POLL_INTERVAL_MS = 250;

const BIN_DIR = path.join(ROOT, 'node_modules', '.bin');
const VITE_BIN = path.join(BIN_DIR, process.platform === 'win32' ? 'vite.cmd' : 'vite');
const ELECTRON_BIN = path.join(BIN_DIR, process.platform === 'win32' ? 'electron.cmd' : 'electron');

function isPortOpen(host, port, timeoutMs = 600) {
  return new Promise((resolve) => {
    const socket = new net.Socket();
    let settled = false;

    const finish = (result) => {
      if (settled) return;
      settled = true;
      socket.destroy();
      resolve(result);
    };

    socket.setTimeout(timeoutMs);
    socket.once('connect', () => finish(true));
    socket.once('timeout', () => finish(false));
    socket.once('error', () => finish(false));
    socket.connect(port, host);
  });
}

function probeJarvisVite(url, timeoutMs = 1500) {
  return new Promise((resolve) => {
    const req = http.get(url, { timeout: timeoutMs }, (res) => {
      let body = '';
      res.setEncoding('utf8');
      res.on('data', (chunk) => {
        if (body.length < 4096) body += chunk;
      });
      res.on('end', () => {
        const isHtml = (res.headers['content-type'] || '').includes('text/html');
        const looksLikeJarvis =
          res.statusCode === 200 &&
          isHtml &&
          (body.includes('/src/main.jsx') || body.toLowerCase().includes('jarvis'));
        resolve({ reachable: true, statusCode: res.statusCode, looksLikeJarvis });
      });
    });

    req.on('timeout', () => {
      req.destroy();
      resolve({ reachable: false, statusCode: 0, looksLikeJarvis: false });
    });
    req.on('error', () => {
      resolve({ reachable: false, statusCode: 0, looksLikeJarvis: false });
    });
  });
}

async function waitForServer(url, timeoutMs, shouldAbort) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (shouldAbort()) {
      return false;
    }
    const probe = await probeJarvisVite(url);
    if (probe.reachable && probe.statusCode === 200) {
      return true;
    }
    await new Promise((r) => setTimeout(r, POLL_INTERVAL_MS));
  }
  return false;
}

function terminateChild(child, name) {
  if (!child || child.exitCode !== null || child.killed) return Promise.resolve();
  return new Promise((resolve) => {
    let settled = false;
    const done = () => {
      if (settled) return;
      settled = true;
      resolve();
    };

    child.once('exit', done);
    try {
      child.kill('SIGTERM');
    } catch {
      done();
      return;
    }

    setTimeout(() => {
      if (child.exitCode === null) {
        try {
          child.kill('SIGKILL');
        } catch {
          // Process already exited
        }
      }
      done();
    }, 2000).unref();
  });
}

async function main() {
  const checkOnly = process.argv.includes('--check');
  let viteProc = null;
  let electronProc = null;
  let shuttingDown = false;
  let viteExitedEarly = false;

  async function shutdown(exitCode = 0) {
    if (shuttingDown) return;
    shuttingDown = true;

    await terminateChild(electronProc, 'Electron');
    await terminateChild(viteProc, 'Vite');
    process.exit(exitCode);
  }

  process.on('SIGINT', () => {
    console.log('\n[JARVIS dev] Received SIGINT — shutting down...');
    shutdown(0);
  });
  process.on('SIGTERM', () => {
    console.log('\n[JARVIS dev] Received SIGTERM — shutting down...');
    shutdown(0);
  });

  const ipv4Busy = await isPortOpen(HOST, PORT);
  const ipv6Busy = ipv4Busy ? false : await isPortOpen('::1', PORT);

  if (ipv4Busy || ipv6Busy) {
    const probe = await probeJarvisVite(DEV_URL);
    if (probe.looksLikeJarvis) {
      console.log(`[JARVIS dev] Existing JARVIS Vite server detected on ${DEV_URL} — reusing it.`);
      if (checkOnly) {
        process.exit(0);
      }
    } else {
      console.error(
        `[JARVIS dev] Port ${PORT} is already occupied by another process (not JARVIS Vite).`
      );
      console.error(
        `[JARVIS dev] Refusing to kill unrelated processes. Stop whatever is using port ${PORT} and retry.`
      );
      process.exit(1);
    }
  } else {
    if (checkOnly) {
      console.log(`[JARVIS dev] Port ${PORT} is free and ready to start Vite.`);
      process.exit(0);
    }

    console.log(`[JARVIS dev] Starting Vite on ${DEV_URL}...`);
    viteProc = spawn(VITE_BIN, ['--host', HOST, '--port', String(PORT), '--strictPort'], {
      cwd: ROOT,
      stdio: 'inherit',
      env: process.env,
    });

    viteProc.on('error', (err) => {
      console.error(`[JARVIS dev] Failed to start Vite: ${err.message}`);
      viteExitedEarly = true;
      shutdown(1);
    });

    viteProc.on('exit', (code, signal) => {
      if (!shuttingDown) {
        viteExitedEarly = true;
        console.error(
          `[JARVIS dev] Vite exited unexpectedly (code=${code ?? 'null'}, signal=${signal ?? 'null'}).`
        );
        shutdown(code || 1);
      }
    });

    const ready = await waitForServer(DEV_URL, WAIT_TIMEOUT_MS, () => viteExitedEarly || shuttingDown);
    if (!ready) {
      if (!shuttingDown) {
        console.error(`[JARVIS dev] Timed out waiting for Vite at ${DEV_URL}.`);
        await shutdown(1);
      }
      return;
    }
    console.log(`[JARVIS dev] Vite is ready at ${DEV_URL}.`);
  }

  console.log('[JARVIS dev] Launching Electron...');
  electronProc = spawn(ELECTRON_BIN, ['.'], {
    cwd: ROOT,
    stdio: 'inherit',
    env: {
      ...process.env,
      JARVIS_DEV_URL: DEV_URL,
    },
  });

  electronProc.on('error', (err) => {
    console.error(`[JARVIS dev] Failed to launch Electron: ${err.message}`);
    shutdown(1);
  });

  electronProc.on('exit', (code) => {
    if (!shuttingDown) {
      console.log(`[JARVIS dev] Electron closed (code=${code ?? 0}). Cleaning up...`);
      shutdown(code ?? 0);
    }
  });
}

main().catch((err) => {
  console.error(`[JARVIS dev] Unexpected startup error: ${err.message}`);
  process.exit(1);
});
