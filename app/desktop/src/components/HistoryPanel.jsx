import React, { useCallback, useEffect, useState } from 'react';
import { clearHistory, fetchHistory, searchHistory } from '../api.js';
import { formatTimestamp } from '../utils/format.js';

export default function HistoryPanel({ backendOnline, sessionId = 'default' }) {
  const [history, setHistory] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [confirmClear, setConfirmClear] = useState(false);

  const loadHistory = useCallback(async (q = '') => {
    setLoading(true);
    setError('');
    try {
      const trimmed = String(q || '').trim();
      const items = trimmed
        ? await searchHistory(trimmed, { limit: 40, sessionId })
        : await fetchHistory(sessionId, 40);
      setHistory(items);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    if (backendOnline) loadHistory(searchQuery);
  }, [backendOnline, loadHistory]);

  function handleSearch(e) {
    e.preventDefault();
    loadHistory(searchQuery);
  }

  async function handleClearHistory() {
    setError('');
    try {
      await clearHistory(sessionId);
      setHistory([]);
      setConfirmClear(false);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>CONVERSATION LOG · SESSION "{sessionId}"</small>
          <h3>Saved History</h3>
        </div>
        <div className="controls">
          {confirmClear ? (
            <>
              <button type="button" className="btn-danger" onClick={handleClearHistory}>
                Confirm Delete All
              </button>
              <button type="button" className="chip" onClick={() => setConfirmClear(false)}>
                Cancel
              </button>
            </>
          ) : (
            <button
              type="button"
              className="btn-danger"
              onClick={() => setConfirmClear(true)}
              disabled={history.length === 0}
            >
              Delete History
            </button>
          )}
          <button type="button" className="chip" onClick={() => loadHistory(searchQuery)} disabled={loading}>
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
        </div>
      </div>

      <form className="memory-form" onSubmit={handleSearch}>
        <div className="memory-grid">
          <input
            className="text-input"
            placeholder="Search conversations…"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <button className="run-btn" type="submit" disabled={loading}>
            {searchQuery.trim() ? 'Search' : 'Show Latest'}
          </button>
        </div>
      </form>

      {error && <p className="error panel-error">{error}</p>}

      {history.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No persisted conversation messages yet.</p>
        </div>
      ) : (
        <div className="panel-list">
          {history.map((msg) => (
            <article className={`panel-card history-row ${msg.role}`} key={msg.id}>
              <div className="panel-card-head">
                <span className={`meta-chip ${msg.role === 'user' ? 'provider' : ''}`}>
                  {String(msg.role || 'msg').toUpperCase()}
                </span>
                <small className="panel-card-meta right">{formatTimestamp(msg.created_at)}</small>
              </div>
              <p className="panel-card-body">{msg.content}</p>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

