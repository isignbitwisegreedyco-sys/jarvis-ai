import React, { useCallback, useEffect, useState } from 'react';
import {
  fetchApprovals,
  fetchSettings,
  fetchVersion,
  resolveApproval,
  runSelfDiagnostic,
  updateSettings,
} from '../api.js';
import { formatTimestamp } from '../utils/format.js';

export default function SettingsPanel({ backendOnline, onApprovalsChange, onModelChange }) {
  const [settings, setSettings] = useState(null);
  const [models, setModels] = useState([]);
  const [browsers, setBrowsers] = useState(['Microsoft Edge', 'Safari', 'Google Chrome']);
  const [approvals, setApprovals] = useState([]);
  const [diagnostic, setDiagnostic] = useState(null);
  const [versionInfo, setVersionInfo] = useState(null);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [diagLoading, setDiagLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [cfgRes, appList, verRes] = await Promise.all([
        fetchSettings(),
        fetchApprovals('pending'),
        fetchVersion().catch(() => null),
      ]);
      if (verRes) setVersionInfo(verRes);
      setSettings(cfgRes?.settings || {});
      const rawModels = Array.isArray(cfgRes?.available_models) ? cfgRes.available_models : [];
      const activeModels = rawModels.filter((m) => !/^llama3\.2/i.test(m) && !/^qwen3:/i.test(m));
      const fallbackModels = ['qwen2.5:7b-instruct', 'qwen2.5-coder:7b', 'gemma4:12b', 'nomic-embed-text'];
      setModels(activeModels.length > 0 ? activeModels : fallbackModels);
      if (Array.isArray(cfgRes?.available_browsers)) setBrowsers(cfgRes.available_browsers);
      setApprovals(appList);
      onApprovalsChange?.(appList.length);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [onApprovalsChange]);

  useEffect(() => {
    if (backendOnline) loadAll();
  }, [backendOnline, loadAll]);

  async function handleSave(patch) {
    setSaving(true);
    setError('');
    setNotice('');
    try {
      const res = await updateSettings(patch);
      if (res?.settings) {
        setSettings(res.settings);
        if (patch.model) onModelChange?.(patch.model);
      }
      setNotice('Settings saved.');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleApproval(id, decision) {
    setError('');
    try {
      await resolveApproval(id, decision);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleDiagnose() {
    setDiagLoading(true);
    setError('');
    try {
      const report = await runSelfDiagnostic();
      setDiagnostic(report);
    } catch (err) {
      setError(err.message);
    } finally {
      setDiagLoading(false);
    }
  }

  return (
    <section className="panel-section">
      <div className="section-title">
        <div>
          <small>SYSTEM &amp; SAFETY</small>
          <h3>Settings, Approvals &amp; Diagnostics</h3>
        </div>
        <div className="controls">
          <button type="button" className="chip" onClick={handleDiagnose} disabled={diagLoading || !backendOnline}>
            {diagLoading ? 'Diagnosing…' : 'Run Self-Diagnostic'}
          </button>
          <button type="button" className="chip" onClick={loadAll} disabled={loading}>
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
        </div>
      </div>

      {error && <p className="error panel-error">{error}</p>}
      {notice && <p className="meta-chip provider" style={{ marginBottom: '12px' }}>{notice}</p>}

      {versionInfo && (
        <div className="panel-card" style={{ marginBottom: '16px' }}>
          <div className="panel-card-head">
            <span className="meta-chip provider">
              v{versionInfo.version} · Build {versionInfo.build}
            </span>
            <b>Running Version &amp; Update History</b>
            <small className="panel-card-meta right">{versionInfo.main_folder}</small>
          </div>
          <div className="panel-list" style={{ marginTop: '10px' }}>
            {(versionInfo.history || []).slice(0, 4).map((entry) => (
              <div key={`${entry.version}-${entry.build}`} style={{ marginBottom: '8px' }}>
                <div className="research-meta">
                  <span className="status-pill completed">v{entry.version}</span>
                  <b>{entry.title}</b>
                  <small className="panel-card-meta right">{entry.date}</small>
                </div>
                {(entry.changes || []).map((c, idx) => (
                  <p className="panel-card-body" key={idx} style={{ margin: '2px 0 2px 12px' }}>• {c}</p>
                ))}
              </div>
            ))}
          </div>
        </div>
      )}

      {settings && (
        <div className="panel-card" style={{ marginBottom: '16px' }}>
          <div className="panel-card-head">
            <span className="meta-chip provider">CONFIGURATION</span>
            <b>AI Model, Browser &amp; Voice Guard</b>
          </div>
          <div className="memory-grid" style={{ marginTop: '10px' }}>
            <div>
              <small className="panel-card-meta">PLANNER / ORCHESTRATOR MODEL</small>
              <select
                className="text-input"
                value={settings.model || 'qwen2.5:7b-instruct'}
                onChange={(e) => handleSave({ model: e.target.value })}
                disabled={saving}
              >
                {models.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
            <div>
              <small className="panel-card-meta">CODING MODEL (DEVELOPER AGENT)</small>
              <select
                className="text-input"
                value={settings.coding_model || 'qwen2.5-coder:7b'}
                onChange={(e) => handleSave({ coding_model: e.target.value })}
                disabled={saving}
              >
                {models.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="memory-grid" style={{ marginTop: '10px' }}>
            <div>
              <small className="panel-card-meta">SYNTHESIS / REASONING MODEL</small>
              <select
                className="text-input"
                value={settings.synthesis_model || 'gemma4:12b'}
                onChange={(e) => handleSave({ synthesis_model: e.target.value })}
                disabled={saving}
              >
                {models.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
            <div>
              <small className="panel-card-meta">EMBEDDING MODEL (SEMANTIC MEMORY)</small>
              <select
                className="text-input"
                value={settings.embedding_model || 'nomic-embed-text'}
                onChange={(e) => handleSave({ embedding_model: e.target.value })}
                disabled={saving}
              >
                {models.map((m) => (
                  <option key={m} value={m}>{m}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="memory-grid" style={{ marginTop: '10px' }}>
            <div>
              <small className="panel-card-meta">PREFERRED BROWSER</small>
              <select
                className="text-input"
                value={settings.browser || 'Microsoft Edge'}
                onChange={(e) => handleSave({ browser: e.target.value })}
                disabled={saving}
              >
                {browsers.map((b) => (
                  <option key={b} value={b}>{b}</option>
                ))}
              </select>
            </div>
            <div>
              <small className="panel-card-meta">WAKE WORD</small>
              <input
                className="text-input"
                value={settings.wake_word || 'jarvis'}
                onChange={(e) => setSettings((prev) => ({ ...prev, wake_word: e.target.value }))}
                onBlur={(e) => handleSave({ wake_word: e.target.value })}
              />
            </div>
          </div>
          <div className="memory-grid" style={{ marginTop: '10px' }}>
            <div>
              <small className="panel-card-meta">STT LANGUAGE</small>
              <select
                className="text-input"
                value={settings.stt_language || 'auto'}
                onChange={(e) => handleSave({ stt_language: e.target.value })}
                disabled={saving}
              >
                <option value="auto">Auto (Hindi + English)</option>
                <option value="en-IN">English (India)</option>
                <option value="hi-IN">Hindi</option>
              </select>
            </div>
          </div>
        </div>
      )}

      <div className="panel-card" style={{ marginBottom: '16px' }}>
        <div className="panel-card-head">
          <span className={`meta-chip ${approvals.length > 0 ? 'warn' : 'provider'}`}>
            APPROVAL QUEUE ({approvals.length})
          </span>
          <b>Sensitive Actions Waiting for Confirmation</b>
        </div>
        {approvals.length === 0 ? (
          <p className="panel-card-body muted">No pending approvals. Destructive actions always wait here first.</p>
        ) : (
          <div className="panel-list" style={{ marginTop: '10px' }}>
            {approvals.map((a) => (
              <div className="panel-card" key={a.id}>
                <div className="panel-card-head">
                  <span className="meta-chip warn">{a.agent}:{a.action}</span>
                  <b>{a.description}</b>
                  <small className="panel-card-meta right">{formatTimestamp(a.created_at)}</small>
                </div>
                <div className="doc-actions">
                  <button type="button" className="btn-secondary" onClick={() => handleApproval(a.id, 'approve')}>
                    Approve &amp; Execute
                  </button>
                  <button type="button" className="btn-danger" onClick={() => handleApproval(a.id, 'reject')}>
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {diagnostic && (
        <div className="panel-card">
          <div className="panel-card-head">
            <span className={`status-pill ${diagnostic.overall_status === 'healthy' ? 'completed' : 'needs_approval'}`}>
              {diagnostic.overall_status}
            </span>
            <b>Read-Only Self-Diagnostic Report</b>
            <small className="panel-card-meta right">{diagnostic.local_time}</small>
          </div>
          <div className="panel-list" style={{ marginTop: '10px' }}>
            {(diagnostic.checks || []).map((c) => (
              <div key={c.name} className="research-meta">
                <span className={`status-pill ${c.ok ? 'completed' : 'failed'}`}>{c.ok ? 'OK' : 'ISSUE'}</span>
                <b>{c.name}</b>
              </div>
            ))}
          </div>
          {(diagnostic.recommendations || []).map((rec, i) => (
            <p className="panel-card-body" key={i}>• {rec}</p>
          ))}
        </div>
      )}
    </section>
  );
}
