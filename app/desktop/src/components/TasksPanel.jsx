import React, { useCallback, useEffect, useState } from 'react';
import { createTask, deleteTask, fetchTasks, updateTaskStatus } from '../api.js';

export default function TasksPanel({ backendOnline }) {
  const [tasks, setTasks] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [title, setTitle] = useState('');
  const [priority, setPriority] = useState('medium');
  const [dueDate, setDueDate] = useState('');
  const [saving, setSaving] = useState(false);

  const loadTasks = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const items = await fetchTasks();
      setTasks(items);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (backendOnline) loadTasks();
  }, [backendOnline, loadTasks]);

  async function handleAdd(e) {
    e.preventDefault();
    if (!title.trim()) return;
    setSaving(true);
    setError('');
    try {
      await createTask({ title: title.trim(), priority, dueDate: dueDate.trim() });
      setTitle('');
      setDueDate('');
      await loadTasks();
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleToggle(task) {
    const next = task.status === 'done' ? 'pending' : 'done';
    setError('');
    try {
      await updateTaskStatus(task.id, next);
      await loadTasks();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(id) {
    setError('');
    try {
      await deleteTask(id);
      setTasks((prev) => prev.filter((t) => t.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>TASK MANAGER</small>
          <h3>Workspace Tasks</h3>
        </div>
        <button type="button" className="chip" onClick={loadTasks} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      <form className="memory-form" onSubmit={handleAdd}>
        <input
          className="text-input"
          placeholder="Task title (e.g. Review React 19 report)"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
        <div className="memory-grid">
          <select
            className="text-input"
            value={priority}
            onChange={(e) => setPriority(e.target.value)}
          >
            <option value="high">High priority</option>
            <option value="medium">Medium priority</option>
            <option value="low">Low priority</option>
          </select>
          <input
            className="text-input"
            placeholder="Due date (optional, e.g. 2026-12-20)"
            value={dueDate}
            onChange={(e) => setDueDate(e.target.value)}
          />
        </div>
        <div className="memory-actions">
          <button className="run-btn" type="submit" disabled={saving || !title.trim()}>
            {saving ? 'Adding…' : 'Add task'}
          </button>
        </div>
      </form>

      {error && <p className="error panel-error">{error}</p>}

      {tasks.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No tasks yet. Add one above or ask JARVIS to create a task.</p>
        </div>
      ) : (
        <div className="panel-list">
          {tasks.map((t) => (
            <article className="panel-card" key={t.id}>
              <div className="panel-card-head">
                <span className={`meta-chip ${t.priority === 'high' ? 'warn' : 'provider'}`}>
                  {String(t.priority || 'medium').toUpperCase()}
                </span>
                <b>{t.title}</b>
                <span className={`status-pill ${t.status === 'done' ? 'completed' : 'needs_approval'}`}>
                  {t.status}
                </span>
                <button type="button" className="btn-secondary" onClick={() => handleToggle(t)}>
                  {t.status === 'done' ? 'Reopen' : 'Mark done'}
                </button>
                <button type="button" className="btn-danger" onClick={() => handleDelete(t.id)}>
                  Delete
                </button>
              </div>
              {t.due_date && <small className="panel-card-meta">Due: {t.due_date}</small>}
              {t.notes && <p className="panel-card-body">{t.notes}</p>}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}

