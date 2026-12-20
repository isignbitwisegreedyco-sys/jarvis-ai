import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  clearHistory,
  createProfile,
  deleteVaultEntry,
  fetchMemories,
  fetchProfiles,
  fetchVaultEntries,
  fetchVaultSecret,
  resetProfile,
  saveVaultEntry,
  updateProfile,
} from '../api.js';

const HOME_URL = 'https://www.google.com';

function toSmartUrl(rawInput) {
  const text = String(rawInput || '').trim();
  if (!text) return HOME_URL;
  if (/^https?:\/\//i.test(text)) return text;
  if (/^[a-z0-9-]+(\.[a-z0-9-]+)+(\/.*)?$/i.test(text) && !text.includes(' ')) {
    return `https://${text}`;
  }
  return `https://www.google.com/search?q=${encodeURIComponent(text)}`;
}

export default function EmbeddedBrowser({
  backendOnline,
  activeProfileId,
  onSelectProfile,
  externalUrl,
  onCloseSplit,
  compact = false,
}) {
  const webviewRef = useRef(null);
  const [pageTitle, setPageTitle] = useState('JARVIS Browser');
  const [navInput, setNavInput] = useState('');
  const [currentSrc, setCurrentSrc] = useState(HOME_URL);
  const [loadingPage, setLoadingPage] = useState(false);

  const [showVault, setShowVault] = useState(false);
  const [profiles, setProfiles] = useState([]);
  const [vaultEntries, setVaultEntries] = useState([]);
  const [memories, setMemories] = useState([]);
  const [readyToSubmit, setReadyToSubmit] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  // New profile & vault forms
  const [newProfileName, setNewProfileName] = useState('');
  const [siteLabel, setSiteLabel] = useState('');
  const [siteUsername, setSiteUsername] = useState('');
  const [sitePassword, setSitePassword] = useState('');
  const [detailForm, setDetailForm] = useState({ full_name: '', email: '', phone: '', address: '' });

  const loadProfilesAndVault = useCallback(async () => {
    if (!backendOnline) return;
    try {
      const [profs, entries, mems] = await Promise.all([
        fetchProfiles(),
        fetchVaultEntries(activeProfileId),
        fetchMemories({ approvedOnly: true }).catch(() => []),
      ]);
      setProfiles(profs);
      setVaultEntries(entries);
      setMemories(mems);
      const active = profs.find((p) => p.id === activeProfileId);
      if (active) {
        setDetailForm({
          full_name: active.full_name || '',
          email: active.email || '',
          phone: active.phone || '',
          address: active.address || '',
        });
      }
    } catch (err) {
      setError(err.message);
    }
  }, [backendOnline, activeProfileId]);

  useEffect(() => {
    loadProfilesAndVault();
  }, [loadProfilesAndVault]);

  useEffect(() => {
    if (externalUrl && /^https?:\/\//i.test(externalUrl)) {
      setCurrentSrc(externalUrl);
      const wv = webviewRef.current;
      if (wv && typeof wv.loadURL === 'function') {
        try { wv.loadURL(externalUrl); } catch { /* ignore */ }
      }
    }
  }, [externalUrl]);

  useEffect(() => {
    const wv = webviewRef.current;
    if (!wv) return undefined;
    const onStart = () => setLoadingPage(true);
    const onStop = () => setLoadingPage(false);
    const onTitle = (e) => setPageTitle(e?.title || 'JARVIS Browser');
    wv.addEventListener('did-start-loading', onStart);
    wv.addEventListener('did-stop-loading', onStop);
    wv.addEventListener('page-title-updated', onTitle);
    return () => {
      wv.removeEventListener('did-start-loading', onStart);
      wv.removeEventListener('did-stop-loading', onStop);
      wv.removeEventListener('page-title-updated', onTitle);
    };
  }, [activeProfileId]);

  function handleNavigate(e) {
    e?.preventDefault();
    const target = toSmartUrl(navInput);
    setCurrentSrc(target);
    setNavInput('');
    const wv = webviewRef.current;
    if (wv && typeof wv.loadURL === 'function') {
      try { wv.loadURL(target); } catch { /* ignore */ }
    }
  }

  function flash(msg) {
    setNotice(msg);
    setTimeout(() => setNotice(''), 2600);
  }

  async function fillFieldsInWebview({ username = '', password = '', fullName = '', email = '', phone = '', address = '' }) {
    const wv = webviewRef.current;
    if (!wv || typeof wv.executeJavaScript !== 'function') {
      setError('Open a webpage first before autofilling.');
      return;
    }
    const nameParts = String(fullName || '').trim().split(/\s+/);
    const firstName = nameParts[0] || '';
    const lastName = nameParts.slice(1).join(' ');
    const customPairs = {};
    for (const m of memories) {
      if (m?.key && m?.value) customPairs[String(m.key).toLowerCase().replace(/_/g, ' ')] = String(m.value);
    }
    const payload = JSON.stringify({ username, password, fullName, firstName, lastName, email, phone, address, customPairs });
    const script = `(() => {
      const d = ${payload};
      let filled = 0;
      const getMeta = (el) => {
        const lbl = el.id ? (document.querySelector('label[for="' + CSS.escape(el.id) + '"]')?.innerText || '') : '';
        const wrapLbl = el.closest('label')?.innerText || '';
        return [el.name, el.id, el.placeholder, el.getAttribute('aria-label'), el.autocomplete, lbl, wrapLbl].join(' ').toLowerCase();
      };
      const setVal = (el, val) => {
        if (!el || !val) return false;
        const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value')?.set
          || Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value')?.set;
        if (setter) setter.call(el, val); else el.value = val;
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
        el.style.outline = '2px solid #34d399';
        filled++;
        return true;
      };
      const fields = Array.from(document.querySelectorAll('input:not([type="hidden"]):not([type="submit"]):not([type="button"]):not([type="checkbox"]):not([type="radio"]), textarea'));
      for (const el of fields) {
        if (el.value && el.value.trim().length > 0) continue;
        const meta = getMeta(el);
        if (el.type === 'password' && d.password) { setVal(el, d.password); continue; }
        if ((el.type === 'email' || /e-?mail/.test(meta)) && d.email) { setVal(el, d.email); continue; }
        if ((el.type === 'tel' || /phone|mobile|contact|tel/.test(meta)) && d.phone) { setVal(el, d.phone); continue; }
        if (/first.?name|given.?name/.test(meta) && d.firstName) { setVal(el, d.firstName); continue; }
        if (/last.?name|surname|family.?name/.test(meta) && d.lastName) { setVal(el, d.lastName); continue; }
        if (/full.?name|\\bname\\b/.test(meta) && !/user|file|company|org/.test(meta) && d.fullName) { setVal(el, d.fullName); continue; }
        if (/user.?name|login|account/.test(meta) && d.username) { setVal(el, d.username); continue; }
        if (/address|street|location/.test(meta) && d.address) { setVal(el, d.address); continue; }
        for (const [k, v] of Object.entries(d.customPairs || {})) {
          if (k.length >= 3 && meta.includes(k)) { setVal(el, v); break; }
        }
      }
      const submitBtn = document.querySelector('button[type="submit"], input[type="submit"]');
      if (submitBtn && filled > 0) {
        submitBtn.style.outline = '2px solid #818cf8';
        submitBtn.style.boxShadow = '0 0 14px rgba(129,140,248,0.65)';
      }
      return { filled, hasSubmit: Boolean(submitBtn) };
    })();`;
    try {
      const res = await wv.executeJavaScript(script);
      const count = res?.filled || 0;
      setReadyToSubmit(Boolean(count > 0 && res?.hasSubmit));
      flash(
        count > 0
          ? `Filled ${count} field(s)${res?.hasSubmit ? ' — review & click Confirm Submit.' : '.'}`
          : 'No matching empty fields found on this page.'
      );
    } catch (err) {
      setError(`Autofill failed: ${err.message}`);
    }
  }

  async function handleConfirmSubmit() {
    const wv = webviewRef.current;
    if (!wv || typeof wv.executeJavaScript !== 'function') return;
    try {
      await wv.executeJavaScript(`(() => {
        const btn = document.querySelector('button[type="submit"], input[type="submit"]');
        if (btn) { btn.click(); return true; }
        return false;
      })();`);
      setReadyToSubmit(false);
      flash('Form submitted after your confirmation.');
    } catch (err) {
      setError(`Submit failed: ${err.message}`);
    }
  }

  async function handleFillVaultEntry(entryId) {
    setError('');
    try {
      const sec = await fetchVaultSecret(entryId);
      await fillFieldsInWebview({ username: sec.username, password: sec.password });
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveVault(e) {
    e.preventDefault();
    if (!siteLabel.trim()) return;
    setError('');
    try {
      await saveVaultEntry({
        profile_id: activeProfileId,
        site_label: siteLabel.trim(),
        username: siteUsername.trim(),
        password: sitePassword,
      });
      setSiteLabel('');
      setSiteUsername('');
      setSitePassword('');
      await loadProfilesAndVault();
      flash('Saved encrypted in local vault.');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleCreateProfile(e) {
    e.preventDefault();
    if (!newProfileName.trim()) return;
    setError('');
    try {
      const res = await createProfile({ name: newProfileName.trim() });
      setNewProfileName('');
      await loadProfilesAndVault();
      if (res?.profile?.id) onSelectProfile?.(res.profile.id);
      flash(`Created profile "${res?.profile?.name}".`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleSaveDetails() {
    setError('');
    try {
      await updateProfile(activeProfileId, detailForm);
      await loadProfilesAndVault();
      flash('Profile autofill details saved.');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleResetHistory() {
    setError('');
    try {
      await clearHistory(activeProfileId);
      const wv = webviewRef.current;
      if (wv && typeof wv.clearHistory === 'function') wv.clearHistory();
      flash('History cleared for this profile.');
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleResetProfile() {
    setError('');
    try {
      await resetProfile(activeProfileId, activeProfileId !== 'default');
      if (activeProfileId !== 'default') onSelectProfile?.('default');
      await loadProfilesAndVault();
      flash('Profile reset complete.');
    } catch (err) {
      setError(err.message);
    }
  }

  const partition = `persist:jarvis-${activeProfileId || 'default'}`;

  return (
    <div className={`eb-shell ${compact ? 'split' : ''}`}>
      {/* Chromeless Top Bar — NO raw URL displayed */}
      <div className="eb-topbar">
        <div className="eb-nav-btns">
          <button type="button" className="eb-btn" onClick={() => webviewRef.current?.goBack?.()} title="Back">‹</button>
          <button type="button" className="eb-btn" onClick={() => webviewRef.current?.goForward?.()} title="Forward">›</button>
          <button type="button" className="eb-btn" onClick={() => webviewRef.current?.reload?.()} title="Reload">
            {loadingPage ? '…' : '↻'}
          </button>
          <button type="button" className="eb-btn" onClick={() => setCurrentSrc(HOME_URL)} title="Home">⌂</button>
        </div>

        <div className="eb-title-pill" title="URL hidden for clean private browsing">
          <span className="eb-lock">🔒</span>
          <span className="eb-title-text">{pageTitle}</span>
        </div>

        <form className="eb-search-form" onSubmit={handleNavigate}>
          <input
            className="eb-search-input"
            value={navInput}
            onChange={(e) => setNavInput(e.target.value)}
            placeholder="Search or jump to a site…"
          />
        </form>

        <div className="eb-actions">
          <button
            type="button"
            className="eb-btn pill-mode"
            onClick={() => fillFieldsInWebview({
              fullName: detailForm.full_name,
              email: detailForm.email,
              phone: detailForm.phone,
              address: detailForm.address,
            })}
            title="Smart-fill empty form fields using saved profile details & memories"
          >
            ✨ Fill Form
          </button>
          {readyToSubmit && (
            <button
              type="button"
              className="eb-btn pill-mode active"
              onClick={handleConfirmSubmit}
              title="Review filled fields, then click to submit the form"
            >
              ✓ Confirm Submit
            </button>
          )}
          <button
            type="button"
            className={`eb-btn pill-mode ${showVault ? 'active' : ''}`}
            onClick={() => setShowVault((v) => !v)}
            title="Profiles, Passwords, Autofill & Reset"
          >
            🔐 Vault
          </button>
          {onCloseSplit && (
            <button type="button" className="eb-btn" onClick={onCloseSplit} title="Close split browser">✕</button>
          )}
        </div>
      </div>

      {/* Vault, Profiles, Autofill & Reset Drawer */}
      {showVault && (
        <div className="eb-vault-drawer">
          {error && <p className="error" style={{ fontSize: '11.5px', margin: '0 0 8px' }}>{error}</p>}
          {notice && <p className="meta-chip provider" style={{ marginBottom: '8px' }}>{notice}</p>}

          <div className="eb-vault-grid">
            {/* Profile Switcher & Reset */}
            <div className="eb-vault-card">
              <b>Profiles ({profiles.length})</b>
              <div className="eb-row">
                <select
                  className="text-input"
                  value={activeProfileId}
                  onChange={(e) => onSelectProfile?.(e.target.value)}
                >
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
                <button type="button" className="btn-secondary" onClick={handleResetHistory}>Reset History</button>
                <button type="button" className="btn-danger" onClick={handleResetProfile}>
                  {activeProfileId === 'default' ? 'Reset Profile' : 'Delete Profile'}
                </button>
              </div>
              <form className="eb-row" onSubmit={handleCreateProfile}>
                <input
                  className="text-input"
                  placeholder="New profile name (e.g. Work)"
                  value={newProfileName}
                  onChange={(e) => setNewProfileName(e.target.value)}
                />
                <button className="btn-secondary" type="submit">＋ Create</button>
              </form>

              <b style={{ marginTop: '8px', display: 'block' }}>Autofill Personal Details</b>
              <div className="eb-detail-grid">
                <input className="text-input" placeholder="Full Name" value={detailForm.full_name} onChange={(e) => setDetailForm({ ...detailForm, full_name: e.target.value })} />
                <input className="text-input" placeholder="Email" value={detailForm.email} onChange={(e) => setDetailForm({ ...detailForm, email: e.target.value })} />
                <input className="text-input" placeholder="Phone" value={detailForm.phone} onChange={(e) => setDetailForm({ ...detailForm, phone: e.target.value })} />
                <input className="text-input" placeholder="Address" value={detailForm.address} onChange={(e) => setDetailForm({ ...detailForm, address: e.target.value })} />
              </div>
              <div className="eb-row">
                <button type="button" className="btn-secondary" onClick={handleSaveDetails}>Save Details</button>
                <button
                  type="button"
                  className="pill active"
                  onClick={() => fillFieldsInWebview({
                    fullName: detailForm.full_name,
                    email: detailForm.email,
                    phone: detailForm.phone,
                  })}
                >
                  Fill Details on Page
                </button>
              </div>
            </div>

            {/* Encrypted Password Vault */}
            <div className="eb-vault-card">
              <b>Encrypted Password Vault ({vaultEntries.length})</b>
              <form className="eb-detail-grid" onSubmit={handleSaveVault}>
                <input className="text-input" placeholder="Site label (e.g. GitHub)" value={siteLabel} onChange={(e) => setSiteLabel(e.target.value)} />
                <input className="text-input" placeholder="Username / Email" value={siteUsername} onChange={(e) => setSiteUsername(e.target.value)} />
                <input className="text-input" type="password" placeholder="Password (encrypted locally)" value={sitePassword} onChange={(e) => setSitePassword(e.target.value)} />
                <button className="btn-secondary" type="submit">Save Login</button>
              </form>
              <div className="eb-vault-list">
                {vaultEntries.length === 0 ? (
                  <small className="muted">No saved logins in this profile yet.</small>
                ) : (
                  vaultEntries.map((entry) => (
                    <div className="eb-vault-item" key={entry.id}>
                      <div>
                        <b>{entry.site_label}</b>
                        <small>{entry.username || '(no username)'}</small>
                      </div>
                      <button type="button" className="pill active" onClick={() => handleFillVaultEntry(entry.id)}>Fill</button>
                      <button
                        type="button"
                        className="btn-danger"
                        onClick={async () => {
                          await deleteVaultEntry(entry.id);
                          await loadProfilesAndVault();
                        }}
                      >
                        ✕
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Embedded WebView (supports video, images, full web apps, isolated per profile) */}
      <webview
        key={partition}
        ref={webviewRef}
        src={currentSrc}
        partition={partition}
        className="eb-webview"
        allowpopups="false"
      />
    </div>
  );
}
