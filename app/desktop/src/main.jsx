import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  checkBackendHealth,
  clearHistory,
  delegateToAgent,
  fetchAdminShortcuts,
  fetchAgentStatus,
  fetchApprovals,
  fetchHistory,
  fetchSessions,
  fetchSkills,
  fetchSystemStatus,
  fetchVersion,
  fetchVoices,
  fetchVoiceStatus,
  pickProjectFolder,
  runSelfDiagnostic,
  sendCommandStream,
  speakText,
  stopSpeaking,
  uploadWorkspaceFile,
} from './api.js';
import { formatBytes, isSafeExternalUrl } from './utils/format.js';
import AutomationsPanel from './components/AutomationsPanel.jsx';
import EmbeddedBrowser from './components/EmbeddedBrowser.jsx';
import HistoryPanel from './components/HistoryPanel.jsx';
import LogsPanel from './components/LogsPanel.jsx';
import MemoriesPanel from './components/MemoriesPanel.jsx';
import NeoHudPanel, { NeoHudStrip } from './components/NeoHudPanel.jsx';
import SettingsPanel from './components/SettingsPanel.jsx';
import TasksPanel from './components/TasksPanel.jsx';
import TrackerPanel from './components/TrackerPanel.jsx';
import VoiceAssistantBar from './components/VoiceAssistantBar.jsx';
import WorkspacePanel from './components/WorkspacePanel.jsx';
import './style.css';

const DEPTH_OPTIONS = [
  { id: 'basic', label: 'Basic', count: 5 },
  { id: 'advanced', label: 'Advanced', count: 15 },
  { id: 'deep', label: 'Deep', count: 25 },
];

const MODE_OPTIONS = [
  { id: 'standard', label: 'Standard' },
  { id: 'open', label: 'Open' },
];

const AGENTS = [
  { icon: '▧', name: 'File Agent', desc: 'Workspace notes & files' },
  { icon: '◎', name: 'Browser Agent', desc: 'Public HTTPS page reader' },
  { icon: '⌕', name: 'Research Agent', desc: 'Multi-provider web search' },
  { icon: '✧', name: 'Synthesis Agent', desc: 'Grounded cited reports' },
  { icon: '▤', name: 'Document Agent', desc: 'PDF, DOCX, CSV, XLSX, PPTX' },
  { icon: '✓', name: 'Task Manager', desc: 'SQLite tasks & priorities' },
  { icon: '⌁', name: 'Developer Agent', desc: 'AI code gen & syntax check' },
  { icon: '◉', name: 'Voice Agent', desc: 'Edge Neural / OpenAI / say' },
  { icon: '⌘', name: 'Mac Control', desc: 'Allowlisted apps & status' },
  { icon: '◷', name: 'Automation Agent', desc: 'Scheduled SQLite workflows' },
  { icon: '◈', name: 'Memory Agent', desc: 'Semantic vector memory' },
  { icon: '👁', name: 'Vision Agent', desc: 'Screen & active tab reader' },
  { icon: '⇄', name: 'Remote Agent', desc: 'Parallel 8-step procedures' },
  { icon: '⬡', name: 'Swarm Sync Agent', desc: 'Barrier-sync parallel swarm' },
  { icon: '△', name: 'Architect & Learner', desc: 'Frames, polyglot & skills' },
];

const QUICK_PROMPTS = [
  { label: '☀️ Daily Briefing', text: 'Good morning Jarvis, brief me' },
  { label: 'See my screen', text: 'What is on my screen?' },
  { label: 'Read current tab', text: 'Read this website' },
  { label: 'List files', text: 'List files in my workspace' },
  { label: '⬡ Swarm Sync', text: 'Run swarm sync to list my workspace files and check system status at the same time' },
  { label: '△ Toolchain Check', text: 'Use architect to run a system update check on my installed toolchains' },
  { label: 'Research React 19', text: 'Research React 19 features and save a summary report as react19_report.md' },
];

const SESSION_ID = 'default';

function formatHistoryRowsAsMessages(rows = []) {
  const paired = [];
  for (let i = 0; i < rows.length; i += 1) {
    const row = rows[i];
    const time = row?.created_at
      ? new Date(row.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
      : '';
    if (row?.role === 'user') {
      const next = rows[i + 1];
      if (next && next.role === 'assistant') {
        paired.push({
          id: row.id || `hist-${i}`,
          command: row.content || '',
          timestamp: time,
          pending: false,
          response: {
            reply: next.content || '',
            summary: next.content || '',
            results: [],
          },
        });
        i += 1;
      } else {
        paired.push({
          id: row.id || `hist-${i}`,
          command: row.content || '',
          timestamp: time,
          pending: false,
        });
      }
    } else if (row?.role === 'assistant') {
      paired.push({
        id: row.id || `hist-${i}`,
        command: '',
        timestamp: time,
        pending: false,
        response: {
          reply: row.content || '',
          summary: row.content || '',
          results: [],
        },
      });
    }
  }
  return paired;
}

function ResearchResult({ result, onOpenUrl }) {
  const sources = Array.isArray(result?.sources) ? result.sources : [];
  const providersUsed = Array.isArray(result?.providers_used) ? result.providers_used : [];
  return (
    <div className="wa-card-block">
      <div className="research-meta">
        {result?.depth && <span className="meta-chip">{String(result.depth).toUpperCase()}</span>}
        <span className="meta-chip">{result?.source_count ?? sources.length} sources</span>
        {providersUsed.map((name) => (
          <span className="meta-chip provider" key={name}>{name}</span>
        ))}
      </div>
      {sources.length > 0 && (
        <div className="source-list">
          {sources.map((src, idx) => (
            <div className="source-item" key={src.url || idx}>
              <div className="source-head">
                <span className="source-index">{idx + 1}</span>
                {isSafeExternalUrl(src.url) ? (
                  <button
                    type="button"
                    className="source-link-btn"
                    onClick={() => onOpenUrl?.(src.url)}
                    title="Open right inside JARVIS Browser"
                  >
                    {src.title || src.url} ↗
                  </button>
                ) : (
                  <span className="source-title">{src.title || 'Untitled source'}</span>
                )}
                {src.provider && <span className="source-provider">{src.provider}</span>}
              </div>
              {src.snippet && <p className="source-snippet">{src.snippet}</p>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function ResearchTabbedCard({ results, replyFallback, onOpenSplitUrl }) {
  const researchItem = results.find((r) => r.agent === 'Research Agent' && r.status === 'completed' && typeof r.result === 'object');
  const synthesisItem = results.find((r) => r.agent === 'Synthesis Agent' && r.status === 'completed' && typeof r.result === 'object');
  const sources = Array.isArray(researchItem?.result?.sources) ? researchItem.result.sources : [];
  const ddgSources = sources.filter((s) => String(s.provider || '').toLowerCase().includes('duck'));
  const wikiSources = sources.filter((s) => String(s.provider || '').toLowerCase().includes('wiki'));

  const [tab, setTab] = useState('summary'); // summary | ddg | wiki | all | browser
  const [inlineUrl, setInlineUrl] = useState(sources[0]?.url || '');

  const openInline = (url) => {
    setInlineUrl(url);
    setTab('browser');
  };

  const renderSourceList = (list) => (
    <div className="source-list">
      {list.length === 0 ? (
        <small className="muted">No results from this source.</small>
      ) : (
        list.map((src, idx) => (
          <div className="source-item" key={src.url || idx}>
            <div className="source-head">
              <span className="source-index">{idx + 1}</span>
              {isSafeExternalUrl(src.url) ? (
                <button
                  type="button"
                  className="source-link-btn"
                  onClick={() => openInline(src.url)}
                  title="View inside this chat bubble"
                >
                  {src.title || src.url}
                </button>
              ) : (
                <span className="source-title">{src.title || 'Untitled source'}</span>
              )}
              {isSafeExternalUrl(src.url) && (
                <button
                  type="button"
                  className="wa-inline-btn"
                  style={{ marginLeft: 'auto' }}
                  onClick={() => onOpenSplitUrl?.(src.url)}
                >
                  Side view ↗
                </button>
              )}
            </div>
            {src.snippet && <p className="source-snippet">{src.snippet}</p>}
          </div>
        ))
      )}
    </div>
  );

  return (
    <div className="wa-tabbed-card">
      <div className="wa-tab-strip">
        <button type="button" className={`wa-tab-btn ${tab === 'summary' ? 'active' : ''}`} onClick={() => setTab('summary')}>
          ✧ Summary
        </button>
        {ddgSources.length > 0 && (
          <button type="button" className={`wa-tab-btn ${tab === 'ddg' ? 'active' : ''}`} onClick={() => setTab('ddg')}>
            DuckDuckGo ({ddgSources.length})
          </button>
        )}
        {wikiSources.length > 0 && (
          <button type="button" className={`wa-tab-btn ${tab === 'wiki' ? 'active' : ''}`} onClick={() => setTab('wiki')}>
            Wikipedia ({wikiSources.length})
          </button>
        )}
        {sources.length > 0 && (
          <button type="button" className={`wa-tab-btn ${tab === 'all' ? 'active' : ''}`} onClick={() => setTab('all')}>
            All ({sources.length})
          </button>
        )}
        {sources.length > 0 && (
          <button type="button" className={`wa-tab-btn ${tab === 'browser' ? 'active' : ''}`} onClick={() => { if (!inlineUrl && sources[0]?.url) setInlineUrl(sources[0].url); setTab('browser'); }}>
            🌐 Browser
          </button>
        )}
      </div>

      {tab === 'summary' && (
        <div className="wa-tab-body">
          <div className="wa-text">{synthesisItem?.result?.report || replyFallback}</div>
        </div>
      )}
      {tab === 'ddg' && <div className="wa-tab-body">{renderSourceList(ddgSources)}</div>}
      {tab === 'wiki' && <div className="wa-tab-body">{renderSourceList(wikiSources)}</div>}
      {tab === 'all' && <div className="wa-tab-body">{renderSourceList(sources)}</div>}
      {tab === 'browser' && (
        <div className="wa-tab-body">
          {inlineUrl && isSafeExternalUrl(inlineUrl) ? (
            <webview
              key={inlineUrl}
              src={inlineUrl}
              className="wa-inline-webview"
              allowpopups="false"
            />
          ) : (
            <small className="muted">Pick a source tab above to preview it here.</small>
          )}
        </div>
      )}
    </div>
  );
}

function DocumentResult({ result }) {
  if (typeof result === 'string') return <pre className="wa-pre">{result}</pre>;
  if (result?.valid !== undefined && result?.pages !== undefined) {
    return (
      <div className="doc-card">
        <div className="doc-info">
          <span className="doc-badge">PDF</span>
          <div className="doc-text">
            <b>{result.filename || 'PDF document'}</b>
            <div className="doc-path">{result.pages} pages · {formatBytes(result.size_bytes || 0)}</div>
          </div>
          <span className="meta-chip">{result.valid ? 'VALID ✓' : 'INVALID'}</span>
        </div>
      </div>
    );
  }
  const filePath = result?.path || '';
  if (typeof result?.content === 'string') {
    return (
      <div className="wa-card-block">
        <div className="browser-card-head">
          <h4>{result.filename || 'Document'}</h4>
          <span className="meta-chip">{result.characters ?? result.content.length} chars</span>
        </div>
        <div className="browser-content">{result.content || 'Empty document.'}</div>
      </div>
    );
  }
  return (
    <div className="doc-card">
      <div className="doc-info">
        <span className="doc-badge">{(result?.format || 'file').replace('.', '').toUpperCase()}</span>
        <div className="doc-text">
          <b>{result?.filename || 'Generated document'}</b>
          <div className="doc-path">{filePath || 'Saved in workspace'}</div>
        </div>
        {filePath && (
          <a
            className="btn-secondary"
            href={`file://${encodeURI(filePath)}`}
            target="_blank"
            rel="noopener noreferrer"
          >
            Open ↗
          </a>
        )}
      </div>
    </div>
  );
}

function AgentResultItem({ item }) {
  const isResearch = item.agent === 'Research Agent' && item.status === 'completed' && typeof item.result === 'object';
  const isSynthesis = item.agent === 'Synthesis Agent' && item.status === 'completed' && typeof item.result === 'object';
  const isDocument = item.agent === 'Document Agent' && item.status === 'completed' && typeof item.result === 'object';
  const isVision = item.agent === 'Vision Agent' && item.status === 'completed' && typeof item.result === 'object';
  const isBrowser = item.agent === 'Browser Agent' && item.status === 'completed' && typeof item.result === 'object';
  const isRemote = item.agent === 'Remote Agent' && typeof item.result === 'object' && item.result !== null;
  const isSwarm = item.agent === 'Swarm Sync Agent' && typeof item.result === 'object' && item.result !== null;
  const isArchitect = item.agent === 'Architect & Learner' && typeof item.result === 'object' && item.result !== null;

  if (isVision) {
    return (
      <div className="wa-card-block">
        <div className="research-meta">
          <span className="meta-chip provider">👁 {item.result.active_app || 'Screen'}</span>
          {item.result.window_title && <span className="meta-chip">{item.result.window_title}</span>}
          {item.result.model_used && <span className="meta-chip">{item.result.model_used}</span>}
        </div>
        <p className="wa-body-text">{item.result.analysis}</p>
      </div>
    );
  }
  if (isBrowser) {
    const safeUrl = isSafeExternalUrl(item.result.url) ? item.result.url : '';
    return (
      <div className="wa-card-block">
        <div className="browser-card-head">
          <h4>{item.result.title || item.result.url}</h4>
          {safeUrl && <a href={safeUrl} target="_blank" rel="noopener noreferrer">{safeUrl} ↗</a>}
        </div>
        <div className="browser-content">{item.result.content || 'No readable text.'}</div>
      </div>
    );
  }
  if (isRemote) {
    return (
      <div className="wa-card-block">
        <div className="research-meta">
          <span className="meta-chip provider">⇄ Remote Procedure</span>
          <span className="meta-chip">{item.result.completed ?? 0}/{item.result.step_count ?? 0} steps</span>
          {item.result.parallel_batches > 0 && <span className="meta-chip">{item.result.parallel_batches} parallel batches</span>}
          <span className={`status-pill ${item.status || ''}`}>{item.status || 'ok'}</span>
        </div>
        {item.result.summary && <p className="wa-body-text">{item.result.summary}</p>}
        <pre className="wa-pre">{JSON.stringify(item.result.steps || item.result, null, 2)}</pre>
      </div>
    );
  }
  if (isSwarm) {
    return (
      <div className="wa-card-block">
        <div className="research-meta">
          <span className="meta-chip provider">⬡ Swarm Sync</span>
          <span className="meta-chip">{item.result.completed ?? 0}/{item.result.assignment_count ?? 0} agents</span>
          {item.result.sync_score !== undefined && <span className="meta-chip">sync {item.result.sync_score}%</span>}
          {item.result.script_path && <span className="meta-chip">{item.result.script_path}</span>}
          <span className={`status-pill ${item.status || ''}`}>{item.status || 'ok'}</span>
        </div>
        {Array.isArray(item.result.shared_skills) && item.result.shared_skills.length > 0 && (
          <p className="wa-body-text">Shared skills: {item.result.shared_skills.join(', ')}</p>
        )}
        <pre className="wa-pre">{JSON.stringify(item.result.results || item.result.assignments || item.result, null, 2)}</pre>
      </div>
    );
  }
  if (isArchitect) {
    return (
      <div className="wa-card-block">
        <div className="research-meta">
          <span className="meta-chip provider">△ Architect &amp; Learner</span>
          {item.result.action && <span className="meta-chip">{item.result.action}</span>}
          {item.result.language && <span className="meta-chip">{item.result.language}</span>}
          <span className={`status-pill ${item.status || ''}`}>{item.status || 'ok'}</span>
        </div>
        <pre className="wa-pre">{typeof item.result.frame === 'string' ? item.result.frame : JSON.stringify(item.result, null, 2)}</pre>
      </div>
    );
  }
  if (isResearch) return <ResearchResult result={item.result} />;
  if (isSynthesis) {
    return (
      <div className="wa-card-block">
        <div className="research-meta">
          <span className="meta-chip provider">
            {item.used_fallback ? 'CITED FALLBACK' : 'AI SYNTHESIZED'}
          </span>
          <span className="meta-chip">{item.result?.source_count ?? 0} sources</span>
        </div>
        <div className="browser-content">{item.result?.report || ''}</div>
      </div>
    );
  }
  if (isDocument) return <DocumentResult result={item.result} />;

  return (
    <div className="wa-card-block">
      <div className="result-head">
        <b>{item.agent || 'Agent'}</b>
        <span className={`status-pill ${item.status || ''}`}>{item.status || 'ok'}</span>
      </div>
      <pre className="wa-pre">
        {typeof item.result === 'string' ? item.result : JSON.stringify(item.result, null, 2)}
      </pre>
    </div>
  );
}

function App() {
  const [activeTab, setActiveTab] = useState('command');
  const [command, setCommand] = useState('');
  const [researchDepth, setResearchDepth] = useState('basic');
  const [contentMode, setContentMode] = useState('open');
  const [availableSkills, setAvailableSkills] = useState([]);
  const [selectedSkills, setSelectedSkills] = useState([]);
  const [agentStates, setAgentStates] = useState([]);
  const [voices, setVoices] = useState([]);
  const [selectedVoice, setSelectedVoice] = useState('auto');
  const [voiceStatus, setVoiceStatus] = useState(null);
  const [pendingApprovals, setPendingApprovals] = useState(0);
  const [handsFree, setHandsFree] = useState(true);
  const handsFreeRef = useRef(true);
  useEffect(() => { handsFreeRef.current = handsFree; }, [handsFree]);

  const [showToolsDrawer, setShowToolsDrawer] = useState(false);
  const [showAgentsModal, setShowAgentsModal] = useState(false);
  const [showHudRail, setShowHudRail] = useState(true);
  const [versionInfo, setVersionInfo] = useState(null);
  const [systemStatus, setSystemStatus] = useState(null);
  const [adminShortcuts, setAdminShortcuts] = useState([]);
  const [diagResult, setDiagResult] = useState(null);
  const [diagLoading, setDiagLoading] = useState(false);
  const [lastLatencyMs, setLastLatencyMs] = useState(null);
  const [splitBrowser, setSplitBrowser] = useState(false);
  const [browserUrl, setBrowserUrl] = useState('');
  const [activeProfileId, setActiveProfileId] = useState(() => {
    try { return localStorage.getItem('jarvis_profile_id') || 'default'; } catch { return 'default'; }
  });
  const [activeChatId, setActiveChatId] = useState(() => {
    try { return localStorage.getItem('jarvis_active_chat_id') || localStorage.getItem('jarvis_profile_id') || SESSION_ID; } catch { return SESSION_ID; }
  });
  const [chatSessions, setChatSessions] = useState([]);
  const [projectFolder, setProjectFolder] = useState(() => {
    try { return localStorage.getItem('jarvis_project_folder') || ''; } catch { return ''; }
  });
  const [expandedDetails, setExpandedDetails] = useState({});
  const [liveStatusMsg, setLiveStatusMsg] = useState('');
  const [liveActiveAgents, setLiveActiveAgents] = useState([]);
  const [busy, setBusy] = useState(false);
  const [messages, setMessages] = useState([]);
  const [speakingId, setSpeakingId] = useState(null);
  const [health, setHealth] = useState({ checking: true, online: false, model: '', workspace: '', error: '' });
  const threadEndRef = useRef(null);
  const inputRef = useRef(null);
  const fileInputRef = useRef(null);
  const ttsQueueRef = useRef([]);
  const ttsPlayingRef = useRef(false);
  const ttsCancelledRef = useRef(false);
  const streamSentenceBufRef = useRef('');
  const streamStartedSpeakingRef = useRef(false);

  const cancelTtsQueue = () => {
    ttsCancelledRef.current = true;
    ttsQueueRef.current = [];
    streamSentenceBufRef.current = '';
    ttsPlayingRef.current = false;
    setSpeakingId(null);
    stopSpeaking().catch(() => {});
  };

  const pumpTtsQueue = async (entryId) => {
    if (ttsPlayingRef.current) return;
    ttsPlayingRef.current = true;
    try {
      while (!ttsCancelledRef.current && ttsQueueRef.current.length > 0) {
        const sentence = String(ttsQueueRef.current.shift() || '').trim();
        if (!sentence) continue;
        setSpeakingId(entryId);
        await speakText({ text: sentence.slice(0, 600), voice: selectedVoice || 'auto' }).catch(() => {});
        const startedWait = Date.now();
        while (!ttsCancelledRef.current && Date.now() - startedWait < 12000) {
          await new Promise((r) => setTimeout(r, 220));
          try {
            const st = await fetchVoiceStatus();
            if (!st?.speaking) break;
          } catch {
            break;
          }
        }
      }
    } finally {
      ttsPlayingRef.current = false;
      if (ttsQueueRef.current.length === 0 || ttsCancelledRef.current) {
        setSpeakingId(null);
      }
    }
  };

  const enqueueTtsSentence = (entryId, sentence) => {
    const clean = String(sentence || '').trim();
    if (!clean || ttsCancelledRef.current) return;
    streamStartedSpeakingRef.current = true;
    ttsQueueRef.current.push(clean);
    pumpTtsQueue(entryId);
  };

  const refreshChatSessions = () => {
    fetchSessions(25)
      .then((items) => setChatSessions(items))
      .catch(() => {});
  };

  const handleSelectProfile = (pid) => {
    const clean = pid || 'default';
    setActiveProfileId(clean);
    try { localStorage.setItem('jarvis_profile_id', clean); } catch { /* ignore */ }
  };

  const handleNewChat = () => {
    const newId = `chat-${Date.now().toString(36)}`;
    setActiveChatId(newId);
    try { localStorage.setItem('jarvis_active_chat_id', newId); } catch { /* ignore */ }
    setMessages([]);
    setExpandedDetails({});
    setActiveTab('command');
    setChatSessions((prev) => [
      { session_id: newId, title: 'New Chat', message_count: 0, last_message_at: new Date().toISOString() },
      ...prev.filter((s) => s.session_id !== newId),
    ]);
    setTimeout(() => inputRef.current?.focus(), 40);
  };

  const handleSwitchChat = async (sessionId) => {
    const target = String(sessionId || SESSION_ID).trim() || SESSION_ID;
    setActiveChatId(target);
    try { localStorage.setItem('jarvis_active_chat_id', target); } catch { /* ignore */ }
    setExpandedDetails({});
    setActiveTab('command');
    if (health.online) {
      try {
        const rows = await fetchHistory(target, 60);
        setMessages(formatHistoryRowsAsMessages(rows));
      } catch {
        setMessages([]);
      }
    }
  };

  const handleDeleteChat = async (sessionId, e) => {
    e?.stopPropagation();
    try {
      await clearHistory(sessionId);
    } catch {
      /* remove locally even if empty */
    }
    setChatSessions((prev) => {
      const remaining = prev.filter((s) => s.session_id !== sessionId);
      if (activeChatId === sessionId) {
        const nextId = remaining[0]?.session_id || SESSION_ID;
        setActiveChatId(nextId);
        try { localStorage.setItem('jarvis_active_chat_id', nextId); } catch { /* ignore */ }
        if (nextId === SESSION_ID && remaining.length === 0) {
          setMessages([]);
        } else {
          fetchHistory(nextId, 60)
            .then((rows) => setMessages(formatHistoryRowsAsMessages(rows)))
            .catch(() => setMessages([]));
        }
      }
      return remaining;
    });
  };

  useEffect(() => {
    let active = true;
    async function poll() {
      const res = await checkBackendHealth();
      if (!active) return;
      setHealth({
        checking: false,
        online: res.online,
        version: res.version || '',
        build: res.build || '',
        fastMode: Boolean(res.fastMode),
        cloudConfigured: Boolean(res.cloudConfigured),
        model: res.model || '',
        modelRoles: res.modelRoles || {},
        workspace: res.workspace || '',
        error: res.error || '',
      });
      if (res.online) {
        fetchAgentStatus().then((items) => { if (active) setAgentStates(items); }).catch(() => {});
        fetchSkills().then((items) => { if (active && items.length > 0) setAvailableSkills(items); }).catch(() => {});
        fetchVoices().then((items) => { if (active && items.length > 0) setVoices(items); }).catch(() => {});
        fetchVoiceStatus().then((st) => { if (active) setVoiceStatus(st); }).catch(() => {});
        fetchApprovals('pending').then((items) => { if (active) setPendingApprovals(items.length); }).catch(() => {});
        fetchSessions(25).then((items) => { if (active) setChatSessions(items); }).catch(() => {});
        fetchVersion().then((v) => { if (active) setVersionInfo(v); }).catch(() => {});
        fetchSystemStatus().then((s) => { if (active) setSystemStatus(s); }).catch(() => {});
        fetchAdminShortcuts(30).then((items) => { if (active) setAdminShortcuts(items); }).catch(() => {});
      }
    }
    poll();
    const interval = setInterval(poll, 15000);
    return () => {
      active = false;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    if (!health.online || (!busy && !showAgentsModal)) return undefined;
    const id = setInterval(() => {
      fetchAgentStatus().then((items) => setAgentStates(items)).catch(() => {});
    }, 2000);
    return () => clearInterval(id);
  }, [health.online, busy, showAgentsModal]);

  useEffect(() => {
    if (activeTab === 'command' && (messages.length > 0 || busy)) {
      threadEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
    }
  }, [activeTab, messages, busy]);

  async function executeCommandText(rawText, { autoSpeak = false, inputMode = 'text' } = {}) {
    const trimmed = String(rawText || '').trim();
    if (!trimmed || busy) return;

    const entryId = `${Date.now()}-${Math.random().toString(16).slice(2)}`;
    const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    ttsCancelledRef.current = false;
    ttsQueueRef.current = [];
    streamSentenceBufRef.current = '';
    streamStartedSpeakingRef.current = false;
    setBusy(true);
    setLiveStatusMsg('Understanding your request…');
    setCommand('');
    setShowToolsDrawer(false);
    setActiveTab('command');
    setMessages((prev) => [
      ...prev,
      { id: entryId, command: trimmed, depth: researchDepth, contentMode, timestamp, pending: true },
    ]);

    try {
      const data = await sendCommandStream(
        {
          command: trimmed,
          researchDepth,
          contentMode,
          sessionId: activeChatId || activeProfileId || SESSION_ID,
          skills: selectedSkills,
          activeBrowserUrl: splitBrowser ? browserUrl : '',
          inputMode,
          projectFolder,
        },
        (evt) => {
          if (evt?.message) setLiveStatusMsg(evt.message);
          if (Array.isArray(evt?.active_agents)) setLiveActiveAgents(evt.active_agents);
        },
        (token) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === entryId ? { ...m, streamText: (m.streamText || '') + token } : m
            )
          );
          if (autoSpeak && !ttsCancelledRef.current) {
            streamSentenceBufRef.current += token;
            while (true) {
              const m = streamSentenceBufRef.current.match(/^([\s\S]*?[.!?।])(?:\s+|$)/);
              if (!m || m[1].trim().length < 6) break;
              const sentence = m[1].trim();
              streamSentenceBufRef.current = streamSentenceBufRef.current.slice(m[0].length);
              enqueueTtsSentence(entryId, sentence);
            }
          }
        }
      );
      if (Array.isArray(data?.agent_states)) setAgentStates(data.agent_states);
      if (typeof data?.latency_ms === 'number') setLastLatencyMs(data.latency_ms);
      if (data?.navigate_url) {
        setBrowserUrl(data.navigate_url);
        setSplitBrowser(true);
      }
      setMessages((prev) =>
        prev.map((m) => (m.id === entryId ? { ...m, pending: false, response: data } : m))
      );
      refreshChatSessions();
      setHealth((prev) => (prev.online ? prev : { ...prev, online: true, error: '' }));
      if (autoSpeak && !ttsCancelledRef.current) {
        if (streamStartedSpeakingRef.current) {
          const tail = streamSentenceBufRef.current.trim();
          streamSentenceBufRef.current = '';
          if (tail) enqueueTtsSentence(entryId, tail);
        } else {
          const spoken = data?.spoken_reply || data?.reply || data?.summary;
          if (spoken) {
            setSpeakingId(entryId);
            speakText({ text: String(spoken).slice(0, 600), voice: selectedVoice || 'auto' }).catch(() => {
              setSpeakingId(null);
            });
          }
        }
      }
    } catch (err) {
      const msg = `${err.message} — make sure the backend (port 8765) and Ollama are running.`;
      setMessages((prev) =>
        prev.map((m) => (m.id === entryId ? { ...m, pending: false, error: msg } : m))
      );
    } finally {
      setBusy(false);
      setLiveStatusMsg('');
      inputRef.current?.focus();
    }
  }

  async function handleFileSelected(file) {
    if (!file || busy) return;
    const entryId = `file-${Date.now()}-${Math.random().toString(16).slice(2)}`;
    const timestamp = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    setBusy(true);
    setLiveStatusMsg(`Reading & analyzing ${file.name} with parallel agents…`);
    setActiveTab('command');
    setMessages((prev) => [
      ...prev,
      { id: entryId, command: `📎 Uploaded file: ${file.name}`, depth: researchDepth, contentMode, timestamp, pending: true },
    ]);
    try {
      const contentBase64 = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onloadend = () => resolve(String(reader.result || ''));
        reader.onerror = () => reject(new Error('Could not read file.'));
        reader.readAsDataURL(file);
      });
      const data = await uploadWorkspaceFile({
        filename: file.name,
        contentBase64,
        autoAnalyze: true,
        sessionId: activeChatId || activeProfileId || SESSION_ID,
      });
      if (Array.isArray(data?.agent_states)) setAgentStates(data.agent_states);
      setMessages((prev) =>
        prev.map((m) => (m.id === entryId ? { ...m, pending: false, response: data } : m))
      );
      refreshChatSessions();
      if (handsFreeRef.current && (data?.spoken_reply || data?.reply)) {
        setSpeakingId(entryId);
        speakText({ text: String(data.spoken_reply || data.reply).slice(0, 600), voice: selectedVoice || 'auto' }).catch(() => {
          setSpeakingId(null);
        });
      }
    } catch (err) {
      setMessages((prev) =>
        prev.map((m) => (m.id === entryId ? { ...m, pending: false, error: `File upload failed: ${err.message}` } : m))
      );
    } finally {
      setBusy(false);
      setLiveStatusMsg('');
      setLiveActiveAgents([]);
    }
  }

  async function handleSubmit(e) {
    e?.preventDefault();
    await executeCommandText(command, { autoSpeak: handsFreeRef.current });
  }

  function handleKeyDown(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  }

  function toggleSkill(skillId) {
    setSelectedSkills((prev) =>
      prev.includes(skillId) ? prev.filter((id) => id !== skillId) : [...prev, skillId]
    );
  }

  function toggleDetails(msgId) {
    setExpandedDetails((prev) => ({ ...prev, [msgId]: !prev[msgId] }));
  }

  async function handleSpeak(msgId, text) {
    if (!text) return;
    try {
      if (speakingId === msgId) {
        await stopSpeaking();
        setSpeakingId(null);
      } else {
        setSpeakingId(msgId);
        await speakText({ text: String(text).slice(0, 1200), voice: selectedVoice || 'auto' });
      }
    } catch {
      setSpeakingId(null);
    }
  }

  const liveByName = Object.fromEntries(agentStates.map((st) => [st.display_name, st]));

  return (
    <main className="shell">
      <aside className="sidebar">
        <div className="brand">
          <div className={`orb ${busy ? 'thinking' : health.online ? 'alive' : ''}`}>✦</div>
          <div>
            <b>JARVIS</b>
            <small>NEURO ASSISTANT</small>
          </div>
        </div>

        <div className="nav-group-label">ASSISTANT</div>
        <button type="button" className={`nav nav-btn ${activeTab === 'command' ? 'active' : ''}`} onClick={() => setActiveTab('command')}>
          <span className="nav-ico">💬</span> Chat {messages.length > 0 && <span className="nav-badge">{messages.length}</span>}
        </button>
        <button type="button" className={`nav nav-btn ${activeTab === 'history' ? 'active' : ''}`} onClick={() => setActiveTab('history')}>
          <span className="nav-ico">↺</span> History
        </button>
        <button type="button" className={`nav nav-btn ${activeTab === 'memories' ? 'active' : ''}`} onClick={() => setActiveTab('memories')}>
          <span className="nav-ico">◈</span> Memories
        </button>

        <div className="nav-group-label chat-sessions-label">
          <span>ACTIVE CHATS</span>
          <button
            type="button"
            className="new-chat-mini-btn"
            onClick={handleNewChat}
            title="Start a new chat session"
          >
            + New
          </button>
        </div>
        <div className="chat-sessions-list">
          {[
            ...(chatSessions.some((s) => s.session_id === activeChatId)
              ? []
              : [{ session_id: activeChatId, title: messages[0]?.command?.slice(0, 45) || (activeChatId === 'default' ? 'Main Chat' : 'New Chat'), message_count: messages.length * 2 }]),
            ...chatSessions,
          ]
            .slice(0, 8)
            .map((sess) => {
              const isActive = activeTab === 'command' && activeChatId === sess.session_id;
              const label = sess.session_id === 'default' && !sess.title ? 'Main Chat' : (sess.title || sess.session_id);
              return (
                <div
                  key={sess.session_id}
                  className={`chat-session-item ${isActive ? 'active' : ''}`}
                  onClick={() => handleSwitchChat(sess.session_id)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') handleSwitchChat(sess.session_id);
                  }}
                  title={`${label} (${sess.session_id})`}
                >
                  <span className="chat-session-dot" />
                  <span className="chat-session-title">{label}</span>
                  {sess.message_count > 0 && (
                    <span className="chat-session-count">{Math.ceil(sess.message_count / 2)}</span>
                  )}
                  <button
                    type="button"
                    className="chat-session-del"
                    title="Delete this chat"
                    onClick={(e) => handleDeleteChat(sess.session_id, e)}
                  >
                    ×
                  </button>
                </div>
              );
            })}
        </div>

        <div className="nav-group-label">WORKSPACE</div>
        <button type="button" className={`nav nav-btn ${activeTab === 'files' ? 'active' : ''}`} onClick={() => setActiveTab('files')}>
          <span className="nav-ico">▧</span> Files
        </button>
        <button type="button" className={`nav nav-btn ${activeTab === 'tasks' ? 'active' : ''}`} onClick={() => setActiveTab('tasks')}>
          <span className="nav-ico">✓</span> Tasks
        </button>
        <button type="button" className={`nav nav-btn ${activeTab === 'automations' ? 'active' : ''}`} onClick={() => setActiveTab('automations')}>
          <span className="nav-ico">◷</span> Automations
        </button>
        <button type="button" className={`nav nav-btn ${activeTab === 'tracker' ? 'active' : ''}`} onClick={() => setActiveTab('tracker')}>
          <span className="nav-ico">◎</span> Job Tracker
        </button>

        <div className="nav-group-label">SYSTEM</div>
        <button type="button" className={`nav nav-btn ${activeTab === 'logs' ? 'active' : ''}`} onClick={() => setActiveTab('logs')}>
          <span className="nav-ico">▤</span> Audit Logs
        </button>
        <button type="button" className={`nav nav-btn ${activeTab === 'settings' ? 'active' : ''}`} onClick={() => setActiveTab('settings')}>
          <span className="nav-ico">⚙</span> Settings {pendingApprovals > 0 && <span className="nav-badge warn">{pendingApprovals}</span>}
        </button>

        <div className={`side-bottom ${health.online ? 'online' : 'offline'}`}>
          <i className={health.checking ? 'pulse' : ''}></i>
          <div>
            <b>{health.online ? 'Online' : health.checking ? 'Connecting…' : 'Offline'}</b>
            <small>{health.online ? (health.model || '127.0.0.1:8765') : (health.error || 'Port 8765')}</small>
          </div>
        </div>
      </aside>

      <section className={`main ${activeTab === 'command' ? 'chat-mode' : ''}`}>
        {activeTab === 'command' ? (
          <div className={`wa-split-container ${splitBrowser ? 'split-open' : ''} ${showHudRail && !splitBrowser ? 'hud-open' : ''}`}>
          <div className="wa-shell">
            <NeoHudStrip
              health={health}
              versionInfo={versionInfo}
              busy={busy}
              speakingId={speakingId}
              agentStates={agentStates}
              activeAgentsCount={liveActiveAgents.length}
              showHudRail={showHudRail && !splitBrowser}
              onToggleHudRail={() => setShowHudRail((v) => !v)}
              lastLatencyMs={lastLatencyMs}
            />
            {/* Sticky WhatsApp-style chat header */}
            <div className="wa-header">
              <div className="wa-header-left">
                <div className={`wa-avatar ${speakingId ? 'speaking' : busy ? 'thinking' : health.online ? 'online' : ''}`}>
                  <span>✦</span>
                </div>
                <div>
                  <div className="wa-title">JARVIS</div>
                  <div className="wa-subtitle">
                    {busy ? 'typing & running agents…' : speakingId ? 'speaking…' : health.online ? `online · ${health.model || 'local AI'}` : 'offline · start backend'}
                  </div>
                </div>
              </div>
              <div className="wa-header-actions">
                <button
                  type="button"
                  className={`wa-icon-btn ${handsFree ? 'active' : ''}`}
                  onClick={() => {
                    if (handsFree) {
                      stopSpeaking().catch(() => {});
                      setSpeakingId(null);
                    }
                    setHandsFree((prev) => !prev);
                  }}
                  title="Pause AI speaking for silent text-only chat (English), or resume voice replies (Hindi)"
                >
                  {handsFree ? '⏸ Pause Voice' : '🔊 Resume Voice'}
                </button>
                <button
                  type="button"
                  className={`wa-icon-btn ${splitBrowser ? 'active' : ''}`}
                  onClick={() => setSplitBrowser((v) => !v)}
                  title="Open embedded JARVIS Browser side-by-side"
                >
                  🧭 Browser
                </button>
                <button
                  type="button"
                  className="wa-icon-btn"
                  title="Inspect what is on your screen right now"
                  disabled={!health.online || busy}
                  onClick={() => executeCommandText('What is on my screen?', { autoSpeak: handsFreeRef.current })}
                >
                  👁 Screen
                </button>
                <button
                  type="button"
                  className="wa-icon-btn"
                  title="Read and summarize your active browser tab"
                  disabled={!health.online || busy}
                  onClick={() => executeCommandText('Read this website', { autoSpeak: handsFreeRef.current })}
                >
                  🌐 Tab
                </button>
                <button
                  type="button"
                  className={`wa-icon-btn ${showAgentsModal ? 'active' : ''}`}
                  onClick={() => setShowAgentsModal((v) => !v)}
                  title="Live agent status"
                >
                  ⚡ {AGENTS.length}
                </button>
                <button
                  type="button"
                  className="wa-icon-btn"
                  onClick={handleNewChat}
                  disabled={busy}
                  title="Start a fresh new chat session"
                >
                  ＋ New Chat
                </button>
                {messages.length > 0 && (
                  <button
                    type="button"
                    className="wa-icon-btn"
                    onClick={() => setMessages([])}
                    disabled={busy}
                    title="Clear chat view"
                  >
                    Clear
                  </button>
                )}
              </div>
            </div>

            {/* Optional collapsible live agent drawer */}
            {showAgentsModal && (
              <div className="wa-agents-drawer">
                <div className="wa-drawer-head">
                  <b>Active Workforce ({AGENTS.length} agents · max 8 concurrent)</b>
                  <button
                    type="button"
                    className="pill"
                    onClick={async () => {
                      try {
                        const res = await delegateToAgent({ targetAgent: 'mac', action: 'system_status', skill: 'mac_control' });
                        if (Array.isArray(res?.agents)) setAgentStates(res.agents);
                      } catch { /* ignore */ }
                    }}
                  >
                    Ping Mac Status
                  </button>
                </div>
                <div className="wa-agents-grid">
                  {AGENTS.map((a) => {
                    const live = liveByName[a.name];
                    const isWorking = live && live.active > 0;
                    const isActive = live && live.completed > 0 && !isWorking;
                    const label = isWorking ? 'WORKING' : isActive ? 'ACTIVE' : 'IDLE';
                    const cls = isWorking ? 'working' : isActive ? 'active' : 'idle';
                    return (
                      <div className="wa-agent-chip" key={a.name}>
                        <span className="wa-agent-ico">{a.icon}</span>
                        <div>
                          <b>{a.name}</b>
                          <small>{a.desc}{live ? ` · ${live.active}/${live.capacity}` : ''}</small>
                        </div>
                        <span className={`wa-dot ${cls}`}>{label}</span>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}

            {/* Scrollable WhatsApp-style conversation feed */}
            <div className="wa-feed">
              {messages.length === 0 ? (
                <div className="wa-empty">
                  <div className="wa-empty-orb">
                    <span>✦</span>
                  </div>
                  <h2>Hey Ankush, I’m ready.</h2>
                  <p>Say <b>“Hey Jarvis”</b> anytime or type a message below. I can chat, see your screen, navigate websites, write code, research, and run your Mac.</p>
                  <div className="wa-quick-row">
                    {QUICK_PROMPTS.map((qp) => (
                      <button
                        type="button"
                        key={qp.label}
                        className="wa-quick-chip"
                        disabled={!health.online || busy}
                        onClick={() => executeCommandText(qp.text, { autoSpeak: handsFreeRef.current })}
                      >
                        {qp.label}
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                messages.map((m) => {
                  const hasDetails =
                    Array.isArray(m.response?.results) && m.response.results.length > 0;
                  const isOpen = !!expandedDetails[m.id];
                  return (
                    <React.Fragment key={m.id}>
                      {/* Outgoing user message (right side) */}
                      <div className="wa-row out">
                        <div className="wa-bubble out">
                          <div className="wa-text">{m.command}</div>
                          <div className="wa-meta">
                            <span>{m.timestamp}</span>
                            <span className="wa-ticks">✓✓</span>
                          </div>
                        </div>
                      </div>

                      {/* Incoming JARVIS message (left side) */}
                      <div className="wa-row in">
                        <div className="wa-mini-avatar">✦</div>
                        {m.pending ? (
                          m.streamText ? (
                            <div className="wa-bubble in">
                              <div className="wa-text">{m.streamText}</div>
                            </div>
                          ) : (
                          <div className="wa-bubble in typing">
                            <span className="typing-dot" />
                            <span className="typing-dot" />
                            <span className="typing-dot" />
                            {liveStatusMsg && <span className="wa-live-label">{liveStatusMsg}</span>}
                            {liveActiveAgents.length > 0 && (
                              <div className="wa-live-agents" style={{ display: 'flex', flexWrap: 'wrap', gap: '4px', marginTop: '4px' }}>
                                {liveActiveAgents.map((a, i) => (
                                  <span key={a.key || i} style={{ fontSize: '11px', padding: '2px 7px', borderRadius: '999px', background: 'rgba(16,185,129,0.16)', color: '#6ee7b7', border: '1px solid rgba(16,185,129,0.35)' }}>
                                    ⚡ {a.name}{a.skill ? ` · ${a.skill}` : ''}
                                  </span>
                                ))}
                              </div>
                            )}
                          </div>
                          )
                        ) : m.error ? (
                          <div className="wa-bubble in error">
                            <div className="wa-text">{m.error}</div>
                            <div className="wa-meta"><span>{m.timestamp}</span></div>
                          </div>
                        ) : (
                          <div className="wa-bubble in">
                            {hasDetails && m.response.results.some((r) => r.agent === 'Research Agent' && r.status === 'completed') ? (
                              <ResearchTabbedCard
                                results={m.response.results}
                                replyFallback={m.response?.reply || m.response?.summary || 'Done.'}
                                onOpenSplitUrl={(u) => {
                                  setBrowserUrl(u);
                                  setSplitBrowser(true);
                                }}
                              />
                            ) : (
                              <>
                                <div className="wa-text">
                                  {m.response?.reply || m.response?.summary || 'Done.'}
                                </div>
                                {hasDetails && (isOpen || m.response.results.some((r) => r.agent === 'Vision Agent' || r.agent === 'Document Agent')) && (
                                  <div className="wa-attachments">
                                    {m.response.results.map((item, idx) => (
                                      <AgentResultItem item={item} key={idx} />
                                    ))}
                                  </div>
                                )}
                              </>
                            )}

                            <div className="wa-bubble-foot">
                              <div className="wa-foot-actions">
                                {(m.response?.reply || m.response?.summary) && (
                                  <button
                                    type="button"
                                    className="wa-inline-btn"
                                    onClick={() => handleSpeak(m.id, m.response?.spoken_reply || m.response?.reply || m.response?.summary)}
                                  >
                                    {speakingId === m.id ? '■ Stop' : '🔊 Speak'}
                                  </button>
                                )}
                                {hasDetails && (
                                  <button
                                    type="button"
                                    className="wa-inline-btn"
                                    onClick={() => toggleDetails(m.id)}
                                  >
                                    {isOpen ? 'Hide details' : `Details (${m.response.results.length})`}
                                  </button>
                                )}
                              </div>
                              <div className="wa-meta">
                                {typeof m.response?.latency_ms === 'number' && (
                                <span className="wa-model-tag" style={{ color: '#6ee7b7' }}>{m.response.latency_ms} ms</span>
                              )}
                              {m.response?.model_used && (
                                  <span className="meta-chip">{m.response.model_used}</span>
                                )}
                                {m.response?.status && m.response.status !== 'completed' && (
                                  <span className={`status-pill ${m.response.status}`}>{m.response.status}</span>
                                )}
                                <span>{m.timestamp}</span>
                              </div>
                            </div>
                          </div>
                        )}
                      </div>
                    </React.Fragment>
                  );
                })
              )}
              <div ref={threadEndRef} />
            </div>

            {/* Bottom WhatsApp-style voice & composer dock */}
            <div className="wa-composer-wrap">
              {busy && (liveActiveAgents.length > 0 || liveStatusMsg) && (
                <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '6px', padding: '4px 10px 6px', fontSize: '11px', color: '#a7f3d0' }}>
                  <span style={{ opacity: 0.85 }}>{liveActiveAgents.length > 0 ? 'Working in sync:' : liveStatusMsg}</span>
                  {liveActiveAgents.map((a, i) => (
                    <span key={a.key || i} style={{ padding: '2px 8px', borderRadius: '999px', background: 'rgba(16,185,129,0.18)', border: '1px solid rgba(16,185,129,0.4)', color: '#ecfdf5' }}>
                      ⚡ {a.name}{a.skill ? ` · ${a.skill}` : ''}
                    </span>
                  ))}
                </div>
              )}
              <VoiceAssistantBar
                backendOnline={health.online}
                voices={voices}
                selectedVoice={selectedVoice}
                onSelectVoice={setSelectedVoice}
                voiceStatus={voiceStatus}
                handsFree={handsFree}
                onToggleHandsFree={() => setHandsFree((prev) => !prev)}
                onCommandText={(cmdText, opts) => executeCommandText(cmdText, { ...opts, inputMode: 'voice' })}
                onTranscript={(t) => setCommand((prev) => (prev ? `${prev} ${t}` : t))}
                busy={busy}
                isSpeakingExternal={Boolean(speakingId)}
                onSpeakingChange={(active) => {
                  if (!active) setSpeakingId(null);
                }}
                onBargeIn={cancelTtsQueue}
              />

              {showToolsDrawer && (
                <div className="wa-tools-popover">
                  <div className="pill-group">
                    <span className="control-label">DEPTH:</span>
                    {DEPTH_OPTIONS.map((opt) => (
                      <button
                        type="button"
                        key={opt.id}
                        className={`pill ${researchDepth === opt.id ? 'active' : ''}`}
                        onClick={() => setResearchDepth(opt.id)}
                      >
                        {opt.label} <small>{opt.count}</small>
                      </button>
                    ))}
                  </div>
                  <div className="pill-group">
                    <span className="control-label">MODE:</span>
                    {MODE_OPTIONS.map((opt) => (
                      <button
                        type="button"
                        key={opt.id}
                        className={`pill ${contentMode === opt.id ? 'active' : ''}`}
                        onClick={() => setContentMode(opt.id)}
                      >
                        {opt.label}
                      </button>
                    ))}
                  </div>
                  {availableSkills.length > 0 && (
                    <div className="pill-group" style={{ flexWrap: 'wrap' }}>
                      <span className="control-label">SKILLS:</span>
                      {availableSkills.map((sk) => (
                        <button
                          type="button"
                          key={sk.id}
                          className={`pill ${selectedSkills.includes(sk.id) ? 'active' : ''}`}
                          onClick={() => toggleSkill(sk.id)}
                          title={sk.description}
                        >
                          {sk.label}
                        </button>
                      ))}
                      {selectedSkills.length > 0 && (
                        <button type="button" className="pill" onClick={() => setSelectedSkills([])}>Auto</button>
                      )}
                    </div>
                  )}
                </div>
              )}

              {projectFolder && (
                <div className="wa-folder-chip">
                  <span>📁 Active folder: <b>{projectFolder.split('/').filter(Boolean).pop() || projectFolder}</b></span>
                  <button
                    type="button"
                    className="wa-inline-btn"
                    onClick={() => {
                      setProjectFolder('');
                      try { localStorage.removeItem('jarvis_project_folder'); } catch { /* ignore */ }
                    }}
                  >
                    ✕
                  </button>
                </div>
              )}

              <form
                className="wa-composer"
                onSubmit={handleSubmit}
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const dropped = e.dataTransfer?.files?.[0];
                  if (dropped) handleFileSelected(dropped);
                }}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  style={{ display: 'none' }}
                  onChange={(e) => {
                    const picked = e.target.files?.[0];
                    if (picked) handleFileSelected(picked);
                    e.target.value = '';
                  }}
                />
                <button
                  type="button"
                  className="wa-circle-btn subtle"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={busy || !health.online}
                  title="Upload any file for parallel multi-agent code review, bug analysis, summary & pattern memory"
                >
                  📎
                </button>
                <button
                  type="button"
                  className={`wa-circle-btn subtle ${projectFolder ? 'active' : ''}`}
                  onClick={async () => {
                    try {
                      const res = await pickProjectFolder();
                      if (res?.selected && res?.folder) {
                        setProjectFolder(res.folder);
                        try { localStorage.setItem('jarvis_project_folder', res.folder); } catch { /* ignore */ }
                      }
                    } catch { /* ignore cancelled picker */ }
                  }}
                  disabled={busy || !health.online}
                  title="Select a coding/project folder for JARVIS"
                >
                  📁
                </button>
                <button
                  type="button"
                  className={`wa-circle-btn subtle ${showToolsDrawer ? 'active' : ''}`}
                  onClick={() => setShowToolsDrawer((v) => !v)}
                  title="Research depth, mode & skills"
                >
                  ＋
                </button>
                <textarea
                  ref={inputRef}
                  rows={1}
                  className="wa-input"
                  value={command}
                  onChange={(e) => setCommand(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder='Message JARVIS or say "Hey Jarvis"…'
                />
                <button
                  type="submit"
                  className="wa-send-btn"
                  disabled={busy || !command.trim()}
                  title="Send message"
                >
                  {busy ? <span className="spinner" /> : '➤'}
                </button>
              </form>
            </div>
          </div>
          {splitBrowser && (
            <EmbeddedBrowser
              backendOnline={health.online}
              activeProfileId={activeProfileId}
              onSelectProfile={handleSelectProfile}
              externalUrl={browserUrl}
              onCloseSplit={() => setSplitBrowser(false)}
              compact
            />
          )}
          {showHudRail && !splitBrowser && (
            <NeoHudPanel
              health={health}
              versionInfo={versionInfo}
              systemStatus={systemStatus}
              voiceStatus={voiceStatus}
              selectedVoice={selectedVoice}
              agentsMeta={AGENTS}
              agentStates={agentStates}
              availableSkills={availableSkills}
              adminShortcuts={adminShortcuts}
              busy={busy}
              speakingId={speakingId}
              diagResult={diagResult}
              diagLoading={diagLoading}
              onPingMac={async () => {
                try {
                  const res = await delegateToAgent({ targetAgent: 'mac', action: 'system_status', skill: 'mac_control' });
                  if (Array.isArray(res?.agents)) setAgentStates(res.agents);
                  fetchSystemStatus().then((s) => setSystemStatus(s)).catch(() => {});
                } catch { /* ignore */ }
              }}
              onRunCommand={(cmdText) => executeCommandText(cmdText, { autoSpeak: handsFreeRef.current })}
              onRunDiagnose={async () => {
                setDiagLoading(true);
                try {
                  const res = await runSelfDiagnostic();
                  setDiagResult(res);
                } catch (err) {
                  setDiagResult({ error: err.message });
                } finally {
                  setDiagLoading(false);
                }
              }}
              onRefreshTelemetry={() => {
                fetchSystemStatus().then((s) => setSystemStatus(s)).catch(() => {});
                fetchAgentStatus().then((items) => setAgentStates(items)).catch(() => {});
                fetchVoiceStatus().then((st) => setVoiceStatus(st)).catch(() => {});
                fetchAdminShortcuts(30).then((items) => setAdminShortcuts(items)).catch(() => {});
                fetchVersion().then((v) => setVersionInfo(v)).catch(() => {});
              }}
            />
          )}
          </div>
        ) : (
          <div className="panel-scroll-wrap">
            {activeTab === 'tasks' && <TasksPanel backendOnline={health.online} />}
            {activeTab === 'files' && <WorkspacePanel backendOnline={health.online} />}
            {activeTab === 'tracker' && <TrackerPanel backendOnline={health.online} />}
            {activeTab === 'automations' && <AutomationsPanel backendOnline={health.online} />}
            {activeTab === 'memories' && <MemoriesPanel backendOnline={health.online} />}
            {activeTab === 'logs' && <LogsPanel backendOnline={health.online} />}
            {activeTab === 'history' && <HistoryPanel backendOnline={health.online} sessionId={activeChatId || activeProfileId || SESSION_ID} />}
            {activeTab === 'settings' && (
              <SettingsPanel
                backendOnline={health.online}
                onApprovalsChange={setPendingApprovals}
                onModelChange={(m) => setHealth((prev) => ({ ...prev, model: m }))}
              />
            )}
          </div>
        )}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
