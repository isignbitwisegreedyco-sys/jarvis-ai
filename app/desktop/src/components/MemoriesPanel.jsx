import React, { useCallback, useEffect, useState } from 'react';
import { deleteMemory, fetchMemories, saveMemory } from '../api.js';
import { formatTimestamp } from '../utils/format.js';

export default function MemoriesPanel({ backendOnline }) {
  const [memories, setMemories] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [category, setCategory] = useState('preference');
  const [keyInput, setKeyInput] = useState('');
  const [valueInput, setValueInput] = useState('');
  const [saving, setSaving] = useState(false);

  const loadMemories = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const items = await fetchMemories({ approvedOnly: false });
      setMemories(items);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (backendOnline) loadMemories();
  }, [backendOnline, loadMemories]);

  async function handleSave(e) {
    e.preventDefault();
    if (!keyInput.trim() || !valueInput.trim()) return;
    setSaving(true);
    setError('');
    try {
      await saveMemory({
        category: category.trim() || 'preference',
        key: keyInput.trim(),
        value: valueInput.trim(),
        approved: true,
      });
      setKeyInput('');
      setValueInput('');
      await loadMemories();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleApprove(m) {
    setError('');
    try {
      await saveMemory({ category: m.category, key: m.key, value: m.value, approved: true });
      await loadMemories();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    setError('');
    try {
      await deleteMemory(id);
      setMemories((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>PERSISTENT CONTEXT</small>
          <h3>Approved Memories</h3>
        </div>
        <button type="button" className="chip" onClick={loadMemories} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <form className="memory-form" onSubmit={handleSave}>
        <div className="memory-grid">
          <input
            className="text-input"
            placeholder="Category (e.g. preference)"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          />
          <input
            className="text-input"
            placeholder="Key (e.g. tone)"
            value={keyInput}
            onChange={(e) => setKeyInput(e.target.value)}
          />
        </div>
        <input
          className="text-input"
          placeholder="Value (e.g. Keep summaries concise with citations)"
          value={valueInput}
          onChange={(e) => setValueInput(e.target.value)}
        />
        <div className="memory-actions">
          <button className="run-btn" type="submit" disabled={saving || !keyInput.trim() || !valueInput.trim()}>
            {saving ? 'Saving…' : 'Save memory'}
          </button>
        </div>
      </form>

      {error && <p className="error panel-error">{error}</p>}

      {memories.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No saved memories yet. Add preferences JARVIS should remember across sessions.</p>
        </div>
      ) : (
        <div className="panel-list">
          {memories.map((m) => (
            <article className="panel-card" key={m.id}>
              <div className="panel-card-head">
                <span className="meta-chip provider">{m.category}</span>
                <b>{m.key}</b>
                <span className={`status-pill ${m.approved ? 'completed' : 'needs_approval'}`}>
                  {m.approved ? 'approved' : 'pending'}
                </span>
                {!m.approved && (
                  <button type="button" className="btn-secondary" onClick={() => handleApprove(m)}>
                    Approve
                  </button>
                )}
                <button
                  type="button"
                  className="btn-danger"
                  onClick={() => handleDelete(m.id)}
                >
                  Delete
                </button>
              </div>
              <p className="panel-card-body">{m.value}</p>
              <small className="panel-card-meta">Updated {formatTimestamp(m.updated_at)}</small>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

