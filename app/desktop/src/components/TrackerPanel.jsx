import React, { useCallback, useEffect, useState } from 'react';
import {
  createTrackerApplication,
  deleteTrackerApplication,
  fetchTrackerApplications,
  fetchTrackerFollowups,
  scoreJobDescription,
  updateTrackerApplication,
} from '../api.js';

const TRACKER_STATUSES = [
  'saved',
  'ready_for_review',
  'applied',
  'interview',
  'offer',
  'rejected',
  'skipped',
];

function formatDate(iso) {
  if (!iso) return '';
  try {
    return new Date(iso).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return iso;
  }
}

export default function TrackerPanel({ backendOnline }) {
  const [items, setItems] = useState([]);
  const [followups, setFollowups] = useState([]);
  const [filterStatus, setFilterStatus] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // New application form
  const [url, setUrl] = useState('');
  const [company, setCompany] = useState('');
  const [role, setRole] = useState('');
  const [status, setStatus] = useState('ready_for_review');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);

  // JD scorer
  const [jobDescription, setJobDescription] = useState('');
  const [scoring, setScoring] = useState(false);
  const [scoreResult, setScoreResult] = useState(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [apps, due] = await Promise.all([
        fetchTrackerApplications({ status: filterStatus }),
        fetchTrackerFollowups(5).catch(() => []),
      ]);
      setItems(apps);
      setFollowups(due);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [filterStatus]);

  useEffect(() => {
    if (backendOnline) loadAll();
  }, [backendOnline, loadAll]);

  async function handleAdd(e, force = false) {
    if (e) e.preventDefault();
    if (!url.trim()) return;
    setSaving(true);
    setError('');
    try {
      await createTrackerApplication(
        {
          url: url.trim(),
          company: company.trim(),
          role: role.trim(),
          status,
          match_score: scoreResult?.score ?? null,
          matched_skills: scoreResult?.matched_skills ?? [],
          missing_keywords: scoreResult?.missing_keywords ?? [],
          notes: notes.trim(),
        },
        { force }
      );
      setUrl('');
      setCompany('');
      setRole('');
      setNotes('');
      await loadAll();
    } catch (err) {
      if (err.status === 409) {
        setError('Duplicate application detected for this URL or company/role.');
      } else {
        setError(err.message);
      }
    } finally {
      setSaving(false);
    }
  }

  async function handleStatusChange(appId, nextStatus) {
    setError('');
    try {
      await updateTrackerApplication(appId, { status: nextStatus });
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDelete(appId) {
    setError('');
    try {
      await deleteTrackerApplication(appId);
      setItems((prev) => prev.filter((item) => item.id !== appId));
      setFollowups((prev) => prev.filter((item) => item.id !== appId));
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleScore(e) {
    e.preventDefault();
    if (jobDescription.trim().length < 20) {
      setError('Paste at least 20 characters of a job description to score.');
      return;
    }
    setScoring(true);
    setError('');
    setScoreResult(null);
    try {
      const result = await scoreJobDescription({ jobDescription: jobDescription.trim() });
      setScoreResult(result);
    } catch (err) {
      setError(err.message);
    } finally {
      setScoring(false);
    }
  }

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>JOB APPLICATION PIPELINE</small>
          <h3>Tracker &amp; Match Scorer</h3>
        </div>
        <button type="button" className="chip" onClick={loadAll} disabled={loading}>
          {loading ? 'Refreshing…' : 'Refresh'}
        </button>
      </div>

      {followups.length > 0 && (
        <div className="panel-card">
          <div className="panel-card-head">
            <span className="meta-chip warn">FOLLOW-UPS DUE ({followups.length})</span>
            <small className="panel-card-meta">Untouched for 5+ days</small>
          </div>
          <p className="panel-card-body">
            {followups.map((f) => `${f.company || 'Unknown'} — ${f.role || 'Role'}`).join(' · ')}
          </p>
        </div>
      )}

      <form className="memory-form" onSubmit={handleScore}>
        <textarea
          value={jobDescription}
          onChange={(e) => setJobDescription(e.target.value)}
          placeholder="Paste a job description here to score match (1–10) with Ollama…"
          rows={3}
        />
        <div className="memory-actions">
          <button className="run-btn" type="submit" disabled={scoring || jobDescription.trim().length < 20}>
            {scoring ? 'Scoring…' : 'Score Match'}
          </button>
        </div>
      </form>

      {scoreResult && (
        <div className="panel-card">
          <div className="panel-card-head">
            <span className="meta-chip provider">SCORE {scoreResult.score}/10</span>
            <span className={`status-pill ${scoreResult.recommendation === 'apply' ? 'completed' : 'needs_approval'}`}>
              {scoreResult.recommendation}
            </span>
          </div>
          <p className="panel-card-body">{scoreResult.reason}</p>
          {Array.isArray(scoreResult.matched_skills) && scoreResult.matched_skills.length > 0 && (
            <div className="research-meta">
              <span className="control-label">MATCHED:</span>
              {scoreResult.matched_skills.map((s) => (
                <span className="meta-chip provider" key={s}>{s}</span>
              ))}
            </div>
          )}
          {Array.isArray(scoreResult.missing_keywords) && scoreResult.missing_keywords.length > 0 && (
            <div className="research-meta">
              <span className="control-label">MISSING:</span>
              {scoreResult.missing_keywords.map((s) => (
                <span className="meta-chip warn" key={s}>{s}</span>
              ))}
            </div>
          )}
        </div>
      )}

      <form className="memory-form" onSubmit={(e) => handleAdd(e, false)}>
        <div className="memory-grid">
          <input
            className="text-input"
            placeholder="Job URL (required)"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <select className="text-input" value={status} onChange={(e) => setStatus(e.target.value)}>
            {TRACKER_STATUSES.map((st) => (
              <option key={st} value={st}>{st}</option>
            ))}
          </select>
        </div>
        <div className="memory-grid">
          <input
            className="text-input"
            placeholder="Company"
            value={company}
            onChange={(e) => setCompany(e.target.value)}
          />
          <input
            className="text-input"
            placeholder="Role"
            value={role}
            onChange={(e) => setRole(e.target.value)}
          />
        </div>
        <input
          className="text-input"
          placeholder="Notes (optional)"
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
        <div className="memory-actions">
          <button className="run-btn" type="submit" disabled={saving || !url.trim()}>
            {saving ? 'Saving…' : 'Log Application'}
          </button>
        </div>
      </form>

      <div className="pill-group" role="group" aria-label="Filter tracker status" style={{ marginBottom: '10px' }}>
        <span className="control-label">FILTER:</span>
        <button
          type="button"
          className={`pill ${filterStatus === '' ? 'active' : ''}`}
          onClick={() => setFilterStatus('')}
        >
          All
        </button>
        {TRACKER_STATUSES.map((st) => (
          <button
            type="button"
            key={st}
            className={`pill ${filterStatus === st ? 'active' : ''}`}
            onClick={() => setFilterStatus(st)}
          >
            {st}
          </button>
        ))}
      </div>

      {error && <p className="error panel-error">{error}</p>}

      {items.length === 0 ? (
        <div className="result empty-panel">
          <p className="muted">No tracked applications yet.</p>
        </div>
      ) : (
        <div className="panel-list">
          {items.map((item) => (
            <article className="panel-card" key={item.id}>
              <div className="panel-card-head">
                <b>{item.company || 'Company'} — {item.role || 'Role'}</b>
                {item.match_score != null && (
                  <span className="meta-chip provider">{item.match_score}/10</span>
                )}
                <select
                  className="pill"
                  value={item.status}
                  onChange={(e) => handleStatusChange(item.id, e.target.value)}
                  aria-label="Update status"
                >
                  {TRACKER_STATUSES.map((st) => (
                    <option key={st} value={st}>{st}</option>
                  ))}
                </select>
                <button type="button" className="btn-danger" onClick={() => handleDelete(item.id)}>
                  Delete
                </button>
              </div>
              {item.notes && <p className="panel-card-body">{item.notes}</p>}
              <small className="panel-card-meta">
                Updated {formatDate(item.updated_at)}
                {item.url && (
                  <>
                    {' · '}
                    <a href={item.url} target="_blank" rel="noopener noreferrer">{item.url} ↗</a>
                  </>
                )}
              </small>
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
