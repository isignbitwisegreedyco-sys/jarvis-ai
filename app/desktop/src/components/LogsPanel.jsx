import React, { useCallback, useEffect, useState } from 'react';
import { fetchLogs } from '../api.js';
import { formatTimestamp } from '../utils/format.js';

export default function LogsPanel({ backendOnline }) {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const items = await fetchLogs({ limit: 30 });
      setLogs(items);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (backendOnline) loadLogs();
  }, [backendOnline, loadLogs]);

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>OBSERVABILITY</small>
          <h3>Execution Audit Logs</h3>
        </div>
        <button type="button" className="chip" onClick={loadLogs} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {error && <p className="error panel-error">{error}</p>}

      {logs.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No logged executions yet. Run a command from Command Center.</p>
        </div>
      ) : (
        <div className="panel-list">
          {logs.map((entry) => (
            <article className="panel-card" key={entry.id}>
              <div className="panel-card-head">
                <span className="meta-chip">{String(entry.mode || 'run').toUpperCase()}</span>
                <span className={`status-pill ${entry.status || 'completed'}`}>{entry.status || 'ok'}</span>
                <span className="meta-chip provider">{entry.duration_ms ?? 0} ms</span>
                <small className="panel-card-meta right">{formatTimestamp(entry.created_at)}</small>
              </div>
              <p className="panel-card-command">{entry.command}</p>
              {entry.summary && <p className="panel-card-body">{entry.summary}</p>}
              {Array.isArray(entry.agents_used) && entry.agents_used.length > 0 && (
                <div className="research-meta">
                  {entry.agents_used.map((agent, i) => (
                    <span className="meta-chip" key={`${agent}-${i}`}>{agent}</span>
                  ))}
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

