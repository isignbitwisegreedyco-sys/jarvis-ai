import React, { useCallback, useEffect, useState } from 'react';
import {
  createAutomation,
  deleteAutomation,
  fetchAutomations,
  fetchSystemStatus,
  runAutomationNow,
  toggleAutomation,
} from '../api.js';

export default function AutomationsPanel({ backendOnline }) {
  const [items, setItems] = useState([]);
  const [sysStatus, setSysStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [name, setName] = useState('');
  const [cmd, setCmd] = useState('');
  const [cadence, setCadence] = useState('daily');
  const [runAt, setRunAt] = useState('09:00');
  const [saving, setSaving] = useState(false);
  const [runningId, setRunningId] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [autos, status] = await Promise.all([
        fetchAutomations(),
        fetchSystemStatus().catch(() => null),
      ]);
      setItems(autos);
      if (status) setSysStatus(status);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (backendOnline) loadAll();
  }, [backendOnline, loadAll]);

  async function handleCreate(e) {
    e.preventDefault();
    if (!name.trim() || !cmd.trim()) return;
    setSaving(true);
    setError('');
    try {
      await createAutomation({
        name: name.trim(),
        command: cmd.trim(),
        cadence,
        runAt: runAt.trim(),
        enabled: true,
      });
      setName('');
      setCmd('');
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleToggle(item) {
    setError('');
    try {
      await toggleAutomation(item.id, !item.enabled);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    setError('');
    try {
      await deleteAutomation(id);
      setItems((prev) => prev.filter((x) => x.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRunNow(id) {
    setRunningId(id);
    setError('');
    try {
      await runAutomationNow(id);
      await loadAll();
    } catch (err) {
      setError(err.message);
    } finally {
      setRunningId(null);
    }
  }

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>SCHEDULER &amp; SYSTEM</small>
          <h3>Automations</h3>
        </div>
        <button type="button" className="chip" onClick={loadAll} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {sysStatus && (
        <div className="panel-card">
          <div className="panel-card-head">
            <span className="meta-chip provider">MAC STATUS</span>
            <b>{sysStatus.os} {sysStatus.os_version} · {sysStatus.machine}</b>
            <span className="meta-chip">{sysStatus.disk_free_gb} GB free / {sysStatus.disk_total_gb} GB</span>
            <span className="meta-chip">{sysStatus.workspace_files} workspace files</span>
          </div>
        </div>
      )}

      <form className="memory-form" onSubmit={handleCreate}>
        <div className="memory-grid">
          <input
            className="text-input"
            placeholder="Automation name (e.g. Morning AI Digest)"
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
          <select
            className="text-input"
            value={cadence}
            onChange={(e) => setCadence(e.target.value)}
          >
            <option value="once">Once</option>
            <option value="hourly">Hourly</option>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
          </select>
        </div>
        <div className="memory-grid">
          <input
            className="text-input"
            placeholder="Command to run (e.g. Research AI news)"
            value={cmd}
            onChange={(e) => setCmd(e.target.value)}
          />
          <input
            className="text-input"
            placeholder="Run time (optional, e.g. 09:00)"
            value={runAt}
            onChange={(e) => setRunAt(e.target.value)}
          />
        </div>
        <div className="memory-actions">
          <button className="run-btn" type="submit" disabled={saving || !name.trim() || !cmd.trim()}>
            {saving ? 'Saving…' : 'Add automation'}
          </button>
        </div>
      </form>

      {error && <p className="error panel-error">{error}</p>}

      {items.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No scheduled automations yet. Add one above or ask JARVIS to schedule a workflow.</p>
        </div>
      ) : (
        <div className="panel-list">
          {items.map((item) => (
            <article className="panel-card" key={item.id}>
              <div className="panel-card-head">
                <span className="meta-chip provider">{String(item.cadence || 'daily').toUpperCase()}</span>
                <b>{item.name}</b>
                {item.run_at && <span className="meta-chip">{item.run_at}</span>}
                <span className={`status-pill ${item.enabled ? 'completed' : 'needs_approval'}`}>
                  {item.enabled ? 'active' : 'paused'}
                </span>
                <button type="button" className="btn-secondary" onClick={() => handleRunNow(item.id)} disabled={runningId === item.id}>
                  {runningId === item.id ? 'Running…' : 'Run now'}
                </button>
                <button type="button" className="btn-secondary" onClick={() => handleToggle(item)}>
                  {item.enabled ? 'Pause' : 'Resume'}
                </button>
                <button type="button" className="btn-danger" onClick={() => handleDelete(item.id)}>
                  Delete
                </button>
              </div>
              <p className="panel-card-body">{item.command}</p>
              {(item.last_run_at || item.run_count > 0) && (
                <small className="panel-card-meta">
                  Runs: {item.run_count || 0}
                  {item.last_status ? ` · Last status: ${item.last_status}` : ''}
                  {item.last_run_at ? ` · Last run: ${new Date(item.last_run_at).toLocaleString()}` : ''}
                </small>
              )}
              {item.last_result && (
                <p className="panel-card-meta">{item.last_result}</p>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

