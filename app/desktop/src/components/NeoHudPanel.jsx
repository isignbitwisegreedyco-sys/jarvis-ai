import React, { useEffect, useState } from 'react';

function useLiveClock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  return now;
}

export function NeoHudStrip({
  health,
  versionInfo,
  busy,
  speakingId,
  agentStates,
  activeAgentsCount,
  showHudRail,
  onToggleHudRail,
  lastLatencyMs,
}) {
  const now = useLiveClock();
  const workingCount = agentStates.filter((a) => a.active > 0).length;
  const activeCount = agentStates.filter((a) => a.completed > 0).length;

  const stateLabel = !health.online
    ? 'OFFLINE'
    : busy
    ? `WORKING · ${workingCount || activeAgentsCount || 1}`
    : speakingId
    ? 'SPEAKING'
    : 'ONLINE · READY';

  const stateCls = !health.online
    ? 'offline'
    : busy
    ? 'working'
    : speakingId
    ? 'speaking'
    : 'ready';

  const ver = versionInfo?.version || health?.version || '2.10.0';

  return (
    <div className={`neo-strip ${stateCls}`}>
      <div className="neo-strip-left">
        <div className={`neo-arc-mini ${stateCls}`} aria-hidden="true">
          <span className="neo-arc-outer" />
          <span className="neo-arc-inner" />
          <span className="neo-arc-core" />
        </div>
        <div className="neo-strip-title">
          <div className="neo-strip-brand">
            <b>J.A.R.V.I.S</b>
            <span className="neo-ver-pill">v{ver}</span>
            <span className={`neo-state-pill ${stateCls}`}>{stateLabel}</span>
          </div>
          <div className="neo-strip-sub">
            <span>{health.online ? (health.model || 'local AI') : 'Backend disconnected'}</span>
            {health.fastMode && <span className="neo-chip-mini">⚡ Fast Mode</span>}
            <span className="neo-chip-mini">
              {health.cloudConfigured ? '☁ Cloud Ready' : 'Local Only'}
            </span>
            {typeof lastLatencyMs === 'number' && (
              <span className="neo-chip-mini lat">{lastLatencyMs} ms</span>
            )}
          </div>
        </div>
      </div>

      <div className="neo-strip-right">
        <div className="neo-clock">
          <b>{now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}</b>
          <small>{now.toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })}</small>
        </div>
        <button
          type="button"
          className={`neo-toggle-btn ${showHudRail ? 'active' : ''}`}
          onClick={onToggleHudRail}
          title="Toggle live Neo-HUD telemetry & agent console"
        >
          {showHudRail ? 'Hide HUD' : `HUD · ${activeCount}/${agentStates.length || 15}`}
        </button>
      </div>
    </div>
  );
}

export default function NeoHudPanel({
  health,
  versionInfo,
  systemStatus,
  voiceStatus,
  selectedVoice,
  agentsMeta,
  agentStates,
  availableSkills,
  adminShortcuts,
  busy,
  speakingId,
  onPingMac,
  onRunCommand,
  onRunDiagnose,
  onRefreshTelemetry,
  diagResult,
  diagLoading,
}) {
  const [tab, setTab] = useState('hud');
  const liveByName = Object.fromEntries(agentStates.map((st) => [st.display_name, st]));
  const workingCount = agentStates.filter((a) => a.active > 0).length;
  const activeCount = agentStates.filter((a) => a.completed > 0).length;
  const ver = versionInfo?.version || health?.version || '2.10.0';
  const roles = versionInfo?.active_models || health?.modelRoles || {};

  const diskTotal = Number(systemStatus?.disk_total_gb || 0);
  const diskFree = Number(systemStatus?.disk_free_gb || 0);
  const diskUsed = diskTotal > 0 ? Math.max(0, diskTotal - diskFree) : 0;
  const diskPct = diskTotal > 0 ? Math.min(100, Math.round((diskUsed / diskTotal) * 100)) : 0;

  const orbState = !health.online ? 'offline' : busy ? 'working' : speakingId ? 'speaking' : 'ready';

  return (
    <aside className="neo-rail" aria-label="JARVIS Live HUD Console">
      <div className="neo-rail-tabs">
        <button type="button" className={tab === 'hud' ? 'active' : ''} onClick={() => setTab('hud')}>
          HUD
        </button>
        <button type="button" className={tab === 'agents' ? 'active' : ''} onClick={() => setTab('agents')}>
          Agents ({agentsMeta.length})
        </button>
        <button type="button" className={tab === 'system' ? 'active' : ''} onClick={() => setTab('system')}>
          System
        </button>
      </div>

      <div className="neo-rail-body">
        {tab === 'hud' && (
          <>
            <div className="neo-card neo-core-card">
              <div className={`neo-arc-hero ${orbState}`}>
                <span className="neo-arc-outer" />
                <span className="neo-arc-mid" />
                <span className="neo-arc-inner" />
                <span className="neo-arc-core" />
              </div>
              <div className="neo-core-meta">
                <b>J.A.R.V.I.S v{ver}</b>
                <small>
                  {!health.online
                    ? 'Awaiting backend on :8765'
                    : busy
                    ? `${workingCount || 1} agent(s) running in sync`
                    : speakingId
                    ? 'Voice output active'
                    : 'Ready for voice or command'}
                </small>
              </div>
            </div>

            <div className="neo-card">
              <div className="neo-card-head">
                <span>SYSTEM STATS</span>
                <button type="button" className="neo-mini-btn" onClick={onRefreshTelemetry} title="Refresh live metrics">
                  ↻
                </button>
              </div>
              <div className="neo-stat-row">
                <span>Storage Used</span>
                <b>{diskTotal > 0 ? `${diskUsed.toFixed(1)} / ${diskTotal.toFixed(0)} GB` : '—'}</b>
              </div>
              <div className="neo-bar">
                <i style={{ width: `${diskPct}%` }} />
              </div>
              <div className="neo-stat-row">
                <span>Disk Free</span>
                <b>{diskFree > 0 ? `${diskFree.toFixed(1)} GB` : '—'}</b>
              </div>
              <div className="neo-stat-row">
                <span>Platform</span>
                <b>
                  {systemStatus?.os
                    ? `${systemStatus.os} ${systemStatus.os_version || ''} · ${systemStatus.machine || ''}`.trim()
                    : '—'}
                </b>
              </div>
              <div className="neo-stat-row">
                <span>Workspace Files</span>
                <b>{typeof systemStatus?.workspace_files === 'number' ? systemStatus.workspace_files : '—'}</b>
              </div>
            </div>

            <div className="neo-card">
              <div className="neo-card-head">
                <span>AI CONFIGURATION</span>
                <span className={`neo-dot-badge ${health.online ? 'on' : 'off'}`}>
                  {health.online ? 'ONLINE' : 'OFFLINE'}
                </span>
              </div>
              <div className="neo-kv">
                <span>Planner</span>
                <b>{roles.planner || health.model || '—'}</b>
              </div>
              <div className="neo-kv">
                <span>Coding</span>
                <b>{roles.coding || '—'}</b>
              </div>
              <div className="neo-kv">
                <span>Synthesis</span>
                <b>{roles.synthesis || '—'}</b>
              </div>
              <div className="neo-kv">
                <span>Cloud AI</span>
                <b className={health.cloudConfigured ? 'cyan' : 'muted'}>
                  {health.cloudConfigured ? 'Configured' : 'Offline (No Key)'}
                </b>
              </div>
              <div className="neo-kv">
                <span>TTS Engine</span>
                <b>{voiceStatus?.active_tts_provider || '—'}</b>
              </div>
              <div className="neo-kv">
                <span>STT Whisper</span>
                <b>
                  {voiceStatus?.offline_stt_available
                    ? voiceStatus.whisper_model || 'ready'
                    : 'unavailable'}
                </b>
              </div>
              <div className="neo-kv">
                <span>Voice Profile</span>
                <b>{selectedVoice || 'auto'}</b>
              </div>
              <div className="neo-kv">
                <span>Skills Loaded</span>
                <b>{availableSkills.length}</b>
              </div>
              <div className="neo-kv">
                <span>Admin Shortcuts</span>
                <b>{adminShortcuts.length}</b>
              </div>
            </div>

            <div className="neo-quick-actions">
              <button
                type="button"
                disabled={!health.online || busy}
                onClick={() =>
                  onRunCommand('Run swarm sync to list my workspace files and check system status at the same time')
                }
              >
                ⬡ Swarm Sync
              </button>
              <button
                type="button"
                disabled={!health.online || busy}
                onClick={() => onRunCommand('Use architect to run a system update check on my installed toolchains')}
              >
                △ Check Toolchains
              </button>
              <button type="button" disabled={!health.online || diagLoading} onClick={onRunDiagnose}>
                {diagLoading ? 'Running…' : '◈ Self-Diagnose'}
              </button>
            </div>
          </>
        )}

        {tab === 'agents' && (
          <div className="neo-card">
            <div className="neo-card-head">
              <span>ACTIVE AGENTS ({activeCount}/{agentsMeta.length})</span>
              <button type="button" className="neo-mini-btn" disabled={!health.online} onClick={onPingMac}>
                Ping Mac
              </button>
            </div>
            <div className="neo-agent-list">
              {agentsMeta.map((a) => {
                const live = liveByName[a.name];
                const isWorking = live && live.active > 0;
                const isActive = live && live.completed > 0 && !isWorking;
                const statusText = isWorking ? 'WORKING' : isActive ? 'ACTIVE' : 'IDLE';
                const statusCls = isWorking ? 'working' : isActive ? 'active' : 'idle';
                return (
                  <div className={`neo-agent-card ${statusCls}`} key={a.name}>
                    <span className="neo-agent-ico">{a.icon}</span>
                    <div className="neo-agent-info">
                      <b>{a.name}</b>
                      <small>
                        {a.desc}
                        {live ? ` · ${live.active}/${live.capacity} · ${live.completed} done` : ''}
                      </small>
                    </div>
                    <span className={`neo-agent-badge ${statusCls}`}>{statusText}</span>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {tab === 'system' && (
          <>
            <div className="neo-card">
              <div className="neo-card-head">
                <span>SELF DIAGNOSTICS</span>
                <button type="button" className="neo-mini-btn" disabled={!health.online || diagLoading} onClick={onRunDiagnose}>
                  {diagLoading ? '…' : 'Run'}
                </button>
              </div>
              {diagResult ? (
                <pre className="neo-pre">{JSON.stringify(diagResult, null, 2)}</pre>
              ) : (
                <small className="neo-muted">Click Run to inspect live backend health, DB, Ollama, and agent state.</small>
              )}
            </div>

            <div className="neo-card">
              <div className="neo-card-head">
                <span>LEARNED SHORTCUTS ({adminShortcuts.length})</span>
              </div>
              {adminShortcuts.length === 0 ? (
                <small className="neo-muted">No cached admin shortcuts yet. Run commands to populate SQLite shortcut cache.</small>
              ) : (
                <div className="neo-shortcut-list">
                  {adminShortcuts.slice(0, 10).map((sc, i) => (
                    <div className="neo-shortcut-item" key={sc.id || sc.pattern || i}>
                      <b>{sc.pattern || sc.trigger || sc.intent || 'Shortcut'}</b>
                      <small>{sc.hits ? `${sc.hits} hits` : sc.route || 'cached'}</small>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </aside>
  );
}
