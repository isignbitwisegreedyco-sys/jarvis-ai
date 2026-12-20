const API_BASE = 'http://127.0.0.1:8765';
const HEALTH_TIMEOUT_MS = 5000;
const COMMAND_TIMEOUT_MS = 120000;

async function fetchWithTimeout(url, options = {}, timeoutMs = HEALTH_TIMEOUT_MS) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...options, signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

async function parseJsonOrThrow(response) {
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const detail = data?.detail || `Request failed with HTTP ${response.status}`;
    throw new Error(detail);
  }
  return data;
}

export async function checkBackendHealth() {
  try {
    const response = await fetchWithTimeout(`${API_BASE}/health`, { method: 'GET' }, HEALTH_TIMEOUT_MS);
    if (!response.ok) {
      return { online: false, error: `HTTP ${response.status}` };
    }
    const data = await response.json();
    return {
      online: true,
      status: data.status || 'ok',
      version: data.version || '',
      build: data.build || '',
      fastMode: Boolean(data.fast_mode),
      cloudConfigured: Boolean(data.cloud_configured),
      model: data.model || 'unknown',
      modelRoles: data.model_roles || {},
      workspace: data.workspace || '',
      memoryDb: data.memory_db || '',
    };
  } catch (err) {
    const reason = err.name === 'AbortError' ? 'Health check timed out' : err.message;
    return { online: false, error: reason };
  }
}

export async function sendCommand({ command, researchDepth = 'basic', contentMode = 'open', sessionId = 'default', skills = [] }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/command`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        command,
        research_depth: researchDepth,
        content_mode: contentMode,
        session_id: sessionId,
        skills: skills.length > 0 ? skills : null,
      }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function fetchMemories({ approvedOnly = false, category = '' } = {}) {
  const params = new URLSearchParams();
  params.set('approved_only', String(approvedOnly));
  if (category) params.set('category', category);
  const response = await fetchWithTimeout(`${API_BASE}/api/memories?${params.toString()}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.memories) ? data.memories : [];
}

export async function saveMemory({ category, key, value, approved = true }) {
  const response = await fetchWithTimeout(`${API_BASE}/api/memories`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ category, key, value, approved }),
  });
  return parseJsonOrThrow(response);
}

export async function deleteMemory(memoryId) {
  const response = await fetchWithTimeout(`${API_BASE}/api/memories/${encodeURIComponent(memoryId)}`, {
    method: 'DELETE',
  });
  return parseJsonOrThrow(response);
}

export async function fetchLogs({ limit = 30, sessionId = '' } = {}) {
  const params = new URLSearchParams();
  params.set('limit', String(limit));
  if (sessionId) params.set('session_id', sessionId);
  const response = await fetchWithTimeout(`${API_BASE}/api/logs?${params.toString()}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.logs) ? data.logs : [];
}

export async function sendCommandStream(
  {
    command,
    researchDepth = 'basic',
    contentMode = 'open',
    sessionId = 'default',
    skills = [],
    activeBrowserUrl = '',
    inputMode = 'text',
    projectFolder = '',
  },
  onStatus,
  onDelta
) {
  const response = await fetch(`${API_BASE}/api/command/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      command,
      research_depth: researchDepth,
      content_mode: contentMode,
      session_id: sessionId,
      skills: skills.length > 0 ? skills : null,
      active_browser_url: activeBrowserUrl || null,
      input_mode: inputMode,
      project_folder: projectFolder || null,
    }),
  });
  if (!response.ok || !response.body) {
    return sendCommand({ command, researchDepth, contentMode, sessionId, skills });
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let finalData = null;
  let eventName = 'message';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split('\n\n');
    buffer = parts.pop() || '';
    for (const chunk of parts) {
      let dataLine = '';
      eventName = 'message';
      for (const line of chunk.split('\n')) {
        if (line.startsWith('event:')) eventName = line.slice(6).trim();
        if (line.startsWith('data:')) dataLine += line.slice(5).trim();
      }
      if (!dataLine) continue;
      let parsed = null;
      try { parsed = JSON.parse(dataLine); } catch { continue; }
      if (eventName === 'status') {
        onStatus?.(parsed);
      } else if (eventName === 'delta') {
        if (parsed?.text) onDelta?.(parsed.text);
      } else if (eventName === 'final') {
        finalData = parsed;
      } else if (eventName === 'error') {
        throw new Error(parsed?.detail || 'Streaming command failed');
      }
    }
  }
  if (!finalData) throw new Error('No response received from backend stream.');
  return finalData;
}

export async function clearHistory(sessionId = 'default') {
  const response = await fetchWithTimeout(`${API_BASE}/api/history/${encodeURIComponent(sessionId)}`, {
    method: 'DELETE',
  });
  return parseJsonOrThrow(response);
}

export async function fetchProfiles() {
  const response = await fetchWithTimeout(`${API_BASE}/api/profiles`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.profiles) ? data.profiles : [];
}

export async function createProfile(payload) {
  const response = await fetchWithTimeout(`${API_BASE}/api/profiles`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow(response);
}

export async function updateProfile(profileId, patch) {
  const response = await fetchWithTimeout(`${API_BASE}/api/profiles/${encodeURIComponent(profileId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  return parseJsonOrThrow(response);
}

export async function resetProfile(profileId, deleteRecord = false) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/profiles/${encodeURIComponent(profileId)}/reset?delete_record=${deleteRecord ? 'true' : 'false'}`,
    { method: 'POST' }
  );
  return parseJsonOrThrow(response);
}

export async function fetchVaultEntries(profileId = 'default') {
  const response = await fetchWithTimeout(`${API_BASE}/api/vault/${encodeURIComponent(profileId)}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.entries) ? data.entries : [];
}

export async function saveVaultEntry(payload) {
  const response = await fetchWithTimeout(`${API_BASE}/api/vault`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow(response);
}

export async function fetchVaultSecret(entryId) {
  const response = await fetchWithTimeout(`${API_BASE}/api/vault/entry/${encodeURIComponent(entryId)}/secret`, {
    method: 'GET',
  });
  return parseJsonOrThrow(response);
}

export async function deleteVaultEntry(entryId) {
  const response = await fetchWithTimeout(`${API_BASE}/api/vault/entry/${encodeURIComponent(entryId)}`, {
    method: 'DELETE',
  });
  return parseJsonOrThrow(response);
}

export async function fetchSessions(limit = 30) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/sessions?limit=${encodeURIComponent(String(limit))}`,
    { method: 'GET' }
  );
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.sessions) ? data.sessions : [];
}

export async function fetchHistory(sessionId = 'default', limit = 40) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/history/${encodeURIComponent(sessionId)}?limit=${encodeURIComponent(String(limit))}`,
    { method: 'GET' }
  );
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.history) ? data.history : [];
}

export async function searchHistory(query, { limit = 25, sessionId = '' } = {}) {
  const params = new URLSearchParams();
  params.set('q', query);
  params.set('limit', String(limit));
  if (sessionId) params.set('session_id', sessionId);
  const response = await fetchWithTimeout(`${API_BASE}/api/history/search?${params.toString()}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.history) ? data.history : [];
}

export async function pickProjectFolder() {
  const response = await fetchWithTimeout(`${API_BASE}/api/workspace/pick_folder`, { method: 'POST' }, 125000);
  return parseJsonOrThrow(response);
}

export async function fetchWorkspaceFiles() {
  const response = await fetchWithTimeout(`${API_BASE}/api/workspace/files`, { method: 'GET' });
  return parseJsonOrThrow(response);
}

export async function uploadWorkspaceFile({ filename, contentBase64, autoAnalyze = true, sessionId = 'default' }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/workspace/upload`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        filename,
        content_base64: contentBase64,
        auto_analyze: autoAnalyze,
        session_id: sessionId,
      }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function editWorkspaceFile({ filename, content, createBackup = true }) {
  const response = await fetchWithTimeout(`${API_BASE}/api/workspace/edit`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ filename, content, create_backup: createBackup }),
  });
  return parseJsonOrThrow(response);
}

export async function analyzeWorkspaceFile({ filename, goal = '', sessionId = 'default' }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/workspace/analyze`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ filename, goal: goal || undefined, session_id: sessionId }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function fetchApprovals(status = 'pending') {
  const params = new URLSearchParams();
  params.set('status', status);
  const response = await fetchWithTimeout(`${API_BASE}/api/approvals?${params.toString()}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.approvals) ? data.approvals : [];
}

export async function resolveApproval(approvalId, decision, note = '') {
  const response = await fetchWithTimeout(`${API_BASE}/api/approvals/${encodeURIComponent(approvalId)}/resolve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, note }),
  });
  return parseJsonOrThrow(response);
}

export async function fetchVersion() {
  const response = await fetchWithTimeout(`${API_BASE}/api/version`, { method: 'GET' });
  return parseJsonOrThrow(response);
}

export async function fetchSettings() {
  const response = await fetchWithTimeout(`${API_BASE}/api/settings`, { method: 'GET' });
  return parseJsonOrThrow(response);
}

export async function updateSettings(patch) {
  const response = await fetchWithTimeout(`${API_BASE}/api/settings`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  return parseJsonOrThrow(response);
}

export async function runSelfDiagnostic() {
  const response = await fetchWithTimeout(`${API_BASE}/api/self/diagnose`, { method: 'GET' }, 15000);
  return parseJsonOrThrow(response);
}

export async function fetchTasks({ status = '' } = {}) {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  const qs = params.toString();
  const response = await fetchWithTimeout(`${API_BASE}/api/tasks${qs ? `?${qs}` : ''}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.tasks) ? data.tasks : [];
}

export async function createTask({ title, priority = 'medium', dueDate = '', notes = '' }) {
  const response = await fetchWithTimeout(`${API_BASE}/api/tasks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      title,
      priority,
      due_date: dueDate || null,
      notes,
    }),
  });
  return parseJsonOrThrow(response);
}

export async function updateTaskStatus(taskId, status) {
  const response = await fetchWithTimeout(`${API_BASE}/api/tasks/${encodeURIComponent(taskId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  });
  return parseJsonOrThrow(response);
}

export async function deleteTask(taskId) {
  const response = await fetchWithTimeout(`${API_BASE}/api/tasks/${encodeURIComponent(taskId)}`, {
    method: 'DELETE',
  });
  return parseJsonOrThrow(response);
}


export async function speakText({ text, voice = 'Samantha', rate = 185 }) {
  const response = await fetchWithTimeout(`${API_BASE}/api/voice/speak`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, voice, rate }),
  });
  return parseJsonOrThrow(response);
}

export async function stopSpeaking() {
  const response = await fetchWithTimeout(`${API_BASE}/api/voice/stop`, { method: 'POST' });
  return parseJsonOrThrow(response);
}

export async function fetchVoices() {
  const response = await fetchWithTimeout(`${API_BASE}/api/voice/voices`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.voices) ? data.voices : [];
}

export async function fetchVoiceStatus() {
  const response = await fetchWithTimeout(`${API_BASE}/api/voice/status`, { method: 'GET' });
  return parseJsonOrThrow(response);
}

export async function transcribeAudio({ audioBase64, mimeType = 'audio/webm', language = 'auto' }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/voice/transcribe`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        audio_base64: audioBase64,
        mime_type: mimeType,
        language,
      }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function fetchSystemStatus() {
  const response = await fetchWithTimeout(`${API_BASE}/api/system/status`, { method: 'GET' });
  return parseJsonOrThrow(response);
}

export async function fetchAutomations({ enabledOnly = false } = {}) {
  const params = new URLSearchParams();
  params.set('enabled_only', String(enabledOnly));
  const response = await fetchWithTimeout(`${API_BASE}/api/automations?${params.toString()}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.automations) ? data.automations : [];
}

export async function createAutomation({ name, command, cadence = 'daily', runAt = '', enabled = true }) {
  const response = await fetchWithTimeout(`${API_BASE}/api/automations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      name,
      command,
      cadence,
      run_at: runAt || null,
      enabled,
    }),
  });
  return parseJsonOrThrow(response);
}

export async function toggleAutomation(automationId, enabled) {
  const response = await fetchWithTimeout(`${API_BASE}/api/automations/${encodeURIComponent(automationId)}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ enabled }),
  });
  return parseJsonOrThrow(response);
}

export async function deleteAutomation(automationId) {
  const response = await fetchWithTimeout(`${API_BASE}/api/automations/${encodeURIComponent(automationId)}`, {
    method: 'DELETE',
  });
  return parseJsonOrThrow(response);
}

export async function runAutomationNow(automationId) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/automations/${encodeURIComponent(automationId)}/run`,
    { method: 'POST' },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

// Job application tracker
export async function fetchTrackerApplications({ status = '', limit = 100 } = {}) {
  const params = new URLSearchParams();
  if (status) params.set('status', status);
  params.set('limit', String(limit));
  const response = await fetchWithTimeout(`${API_BASE}/api/tracker?${params.toString()}`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.items) ? data.items : [];
}

export async function fetchTrackerFollowups(days = 5) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/tracker/followups?days=${encodeURIComponent(String(days))}`,
    { method: 'GET' }
  );
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.items) ? data.items : [];
}

export async function createTrackerApplication(payload, { force = false } = {}) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/tracker${force ? '?force=true' : ''}`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }
  );
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const err = new Error(
      typeof data?.detail === 'string'
        ? data.detail
        : data?.detail?.message || `Request failed with HTTP ${response.status}`
    );
    err.status = response.status;
    err.detail = data?.detail;
    throw err;
  }
  return data;
}

export async function updateTrackerApplication(appId, patch) {
  const response = await fetchWithTimeout(`${API_BASE}/api/tracker/${encodeURIComponent(String(appId))}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(patch),
  });
  return parseJsonOrThrow(response);
}

export async function deleteTrackerApplication(appId) {
  const response = await fetchWithTimeout(`${API_BASE}/api/tracker/${encodeURIComponent(String(appId))}`, {
    method: 'DELETE',
  });
  return parseJsonOrThrow(response);
}

export async function scoreJobDescription({ jobDescription, skillsSummary = null }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/tracker/score`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        job_description: jobDescription,
        skills_summary: skillsSummary || null,
      }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function fetchSkills() {
  const response = await fetchWithTimeout(`${API_BASE}/api/skills`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.skills) ? data.skills : [];
}

export async function fetchAgentStatus() {
  const response = await fetchWithTimeout(`${API_BASE}/api/agents/status`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.agents) ? data.agents : [];
}

export async function delegateToAgent({ fromAgent = 'JARVIS Orchestrator', targetAgent, action, skill = null, payload = {} }) {
  const response = await fetchWithTimeout(`${API_BASE}/api/agents/delegate`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      from_agent: fromAgent,
      target_agent: targetAgent,
      action,
      skill,
      payload,
    }),
  });
  return parseJsonOrThrow(response);
}


export async function fetchCommandStatus() {
  const response = await fetchWithTimeout(`${API_BASE}/api/command/status`, { method: 'GET' });
  return parseJsonOrThrow(response);
}

export async function stopCommandLoop() {
  const response = await fetchWithTimeout(`${API_BASE}/api/command/stop`, { method: 'POST' });
  return parseJsonOrThrow(response);
}

export async function fetchLearnedSkills() {
  const response = await fetchWithTimeout(`${API_BASE}/api/skills/learned`, { method: 'GET' });
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.learned_skills) ? data.learned_skills : [];
}

export async function runRemoteProcedure({ goal, action = 'execute', steps = null, sessionId = 'default' }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/remote/run`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ goal, action, steps, session_id: sessionId }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function runSwarmSync({ goal, action = 'execute', sharedSkills = [], assignments = null, scriptName = '', sessionId = 'default' }) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/swarm/run`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        goal,
        action,
        shared_skills: sharedSkills,
        assignments,
        script_name: scriptName,
        session_id: sessionId,
      }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function runArchitect({
  action = 'build_architecture',
  topic = '',
  language = 'Python',
  skillName = '',
  description = '',
  keywords = null,
  url = '',
  filename = '',
  prompt = '',
  content = '',
  skillId = '',
  targetAgent = 'developer',
  sessionId = 'default',
}) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/architect/run`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        action,
        topic,
        language,
        skill_name: skillName,
        description,
        keywords,
        url,
        filename,
        prompt,
        content,
        skill_id: skillId,
        target_agent: targetAgent,
        session_id: sessionId,
      }),
    },
    COMMAND_TIMEOUT_MS
  );
  return parseJsonOrThrow(response);
}

export async function fetchAdminShortcuts(limit = 30) {
  const response = await fetchWithTimeout(
    `${API_BASE}/api/admin/shortcuts?limit=${encodeURIComponent(String(limit))}`,
    { method: 'GET' }
  );
  const data = await parseJsonOrThrow(response);
  return Array.isArray(data?.shortcuts) ? data.shortcuts : [];
}

export async function fetchBenchmark() {
  const response = await fetchWithTimeout(`${API_BASE}/api/benchmark`, { method: 'GET' }, 15000);
  return parseJsonOrThrow(response);
}

export { API_BASE };
