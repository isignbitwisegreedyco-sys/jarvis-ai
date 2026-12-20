import React, { useCallback, useEffect, useState } from 'react';
import { fetchWorkspaceFiles } from '../api.js';
import { formatBytes, formatTimestamp } from '../utils/format.js';

export default function WorkspacePanel({ backendOnline }) {
  const [files, setFiles] = useState([]);
  const [workspace, setWorkspace] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const loadFiles = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await fetchWorkspaceFiles();
      setWorkspace(data?.workspace || '');
      setFiles(Array.isArray(data?.files) ? data.files : []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (backendOnline) loadFiles();
  }, [backendOnline, loadFiles]);

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>{workspace || 'SANDBOX WORKSPACE'}</small>
          <h3>Workspace Files ({files.length})</h3>
        </div>
        <button type="button" className="chip" onClick={loadFiles} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {error && <p className="error panel-error">{error}</p>}

      {files.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No files in your JARVIS workspace yet.</p>
        </div>
      ) : (
        <div className="panel-list">
          {files.map((f) => (
            <article className="panel-card" key={f.path}>
              <div className="panel-card-head">
                <span className="doc-badge">{(f.ext || 'file').replace('.', '').toUpperCase()}</span>
                <div className="doc-text">
                  <b>{f.name}</b>
                  <small className="panel-card-meta">
                    {formatBytes(f.size_bytes)} · Modified {formatTimestamp(f.modified_at)}
                  </small>
                </div>
                <a
                  className="btn-secondary"
                  href={`file://${encodeURI(f.path)}`}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  Open ↗
                </a>
              </div>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
