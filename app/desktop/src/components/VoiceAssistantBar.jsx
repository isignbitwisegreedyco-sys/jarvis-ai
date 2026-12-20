import React, { useCallback, useEffect, useRef, useState } from 'react';
import { fetchVoiceStatus, speakText, stopSpeaking, transcribeAudio } from '../api.js';

const WAKE_REGEX = /\b(?:hey|hi|ok|okay)[,.\s]+jarvis\b|\bjarvis\b|हे\s*जार्विस|जार्विस/i;
const SPEECH_RMS_THRESHOLD = 0.015;
const WHISPER_BOOST_RMS_THRESHOLD = 0.008;
const BARGE_IN_RMS_THRESHOLD = 0.045;
const BARGE_IN_HOLD_MS = 180;
const BARGE_IN_GUARD_MS = 450;
const SILENCE_MS_TO_COMMIT = 500;
const MIN_UTTERANCE_MS = 350;
const MAX_UTTERANCE_MS = 12000;
const ARMED_WINDOW_MS = 30 * 60 * 1000; // 30 minutes awake before auto-sleep
const ECHO_COOLDOWN_MS = 350; // grace period after JARVIS finishes speaking

function formatRemaining(ms) {
  const totalSec = Math.max(0, Math.ceil(ms / 1000));
  const m = Math.floor(totalSec / 60);
  const s = totalSec % 60;
  return `${m}:${String(s).padStart(2, '0')}`;
}

function stripWakePhrase(text) {
  return String(text || '')
    .replace(/\b(?:hey|hi|ok|okay)[,.\s]+jarvis\b[,.:!?\s]*/gi, '')
    .replace(/\bjarvis\b[,.:!?\s]*/gi, '')
    .replace(/हे\s*जार्विस[,.:!?\s]*/gi, '')
    .replace(/जार्विस[,.:!?\s]*/gi, '')
    .trim();
}

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const dataUrl = String(reader.result || '');
      resolve(dataUrl.includes(',') ? dataUrl.split(',')[1] : dataUrl);
    };
    reader.onerror = () => reject(new Error('Failed to read recorded audio.'));
    reader.readAsDataURL(blob);
  });
}

export default function VoiceAssistantBar({
  backendOnline,
  voices,
  selectedVoice,
  onSelectVoice,
  voiceStatus,
  handsFree,
  onToggleHandsFree,
  onCommandText,
  onTranscript,
  busy,
  isSpeakingExternal = false,
  onSpeakingChange,
  onBargeIn,
}) {
  const [phase, setPhase] = useState('idle'); // idle | listening | wake | hearing | transcribing | speaking | error
  const [level, setLevel] = useState(0); // 0..100
  const [lastHeard, setLastHeard] = useState('');
  const [error, setError] = useState('');
  const [wakeEnabled, setWakeEnabled] = useState(false);
  const [armedUntil, setArmedUntil] = useState(0);
  const [micPermission, setMicPermission] = useState('prompt'); // granted | prompt | denied
  const [speakingLocal, setSpeakingLocal] = useState(false);
  const [whisperBoost, setWhisperBoost] = useState(false);

  const isSpeaking = speakingLocal || isSpeakingExternal;

  const wakeEnabledRef = useRef(false);
  const armedUntilRef = useRef(0);
  const busyRef = useRef(busy);
  const handsFreeRef = useRef(handsFree);
  const voiceRef = useRef(selectedVoice);
  const whisperBoostRef = useRef(false);
  const transcribingRef = useRef(false);
  const isSpeakingRef = useRef(isSpeaking);
  const discardNextStopRef = useRef(false);
  const speakCooldownUntilRef = useRef(0);
  const speakStartedAtRef = useRef(0);
  const sawBackendSpeakingRef = useRef(false);
  const autoStartAttemptedRef = useRef(false);
  const onCommandTextRef = useRef(onCommandText);
  const onTranscriptRef = useRef(onTranscript);
  const onSpeakingChangeRef = useRef(onSpeakingChange);
  const onBargeInRef = useRef(onBargeIn);
  const bargeInStartRef = useRef(0);

  const streamRef = useRef(null);
  const audioCtxRef = useRef(null);
  const analyserRef = useRef(null);
  const rafRef = useRef(null);
  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const isUtteranceActiveRef = useRef(false);
  const speechStartRef = useRef(0);
  const lastVoiceRef = useRef(0);
  const manualModeRef = useRef(false);

  useEffect(() => { wakeEnabledRef.current = wakeEnabled; }, [wakeEnabled]);
  const [nowMs, setNowMs] = useState(() => Date.now());
  useEffect(() => { armedUntilRef.current = armedUntil; }, [armedUntil]);
  useEffect(() => { busyRef.current = busy; }, [busy]);
  useEffect(() => { handsFreeRef.current = handsFree; }, [handsFree]);
  useEffect(() => { voiceRef.current = selectedVoice; }, [selectedVoice]);
  useEffect(() => { whisperBoostRef.current = whisperBoost; }, [whisperBoost]);
  useEffect(() => { onCommandTextRef.current = onCommandText; }, [onCommandText]);
  useEffect(() => { onTranscriptRef.current = onTranscript; }, [onTranscript]);
  useEffect(() => { onSpeakingChangeRef.current = onSpeakingChange; }, [onSpeakingChange]);
  useEffect(() => { onBargeInRef.current = onBargeIn; }, [onBargeIn]);

  const setSpeakingState = useCallback((active) => {
    setSpeakingLocal(active);
    isSpeakingRef.current = active;
    onSpeakingChangeRef.current?.(active);
  }, []);

  const abortActiveRecording = useCallback(() => {
    if (recorderRef.current && recorderRef.current.state === 'recording') {
      discardNextStopRef.current = true;
      try {
        recorderRef.current.stop();
      } catch {
        discardNextStopRef.current = false;
      }
    }
    isUtteranceActiveRef.current = false;
    chunksRef.current = [];
  }, []);

  // Immediately pause mic capture whenever JARVIS starts speaking to avoid echo loops.
  useEffect(() => {
    isSpeakingRef.current = isSpeaking;
    if (isSpeaking) {
      speakStartedAtRef.current = Date.now();
      sawBackendSpeakingRef.current = false;
      abortActiveRecording();
      setPhase('speaking');
    } else {
      speakCooldownUntilRef.current = Date.now() + ECHO_COOLDOWN_MS;
      sawBackendSpeakingRef.current = false;
      setPhase((prev) => (prev === 'speaking' ? (wakeEnabledRef.current ? 'wake' : 'idle') : prev));
    }
  }, [isSpeaking, abortActiveRecording]);

  // Poll backend /api/voice/status while JARVIS is speaking so mic resumes promptly after TTS ends.
  // Wait for either the backend to report speaking=true first or a 3.5s synthesis grace period
  // so Edge TTS network download never triggers a premature mic unmute / echo loop.
  useEffect(() => {
    if (!isSpeaking || !backendOnline) return undefined;
    let active = true;
    const id = setInterval(async () => {
      try {
        const st = await fetchVoiceStatus();
        if (!active) return;
        if (st?.speaking) {
          sawBackendSpeakingRef.current = true;
          return;
        }
        const elapsed = Date.now() - speakStartedAtRef.current;
        if (sawBackendSpeakingRef.current || elapsed > 3500) {
          setSpeakingState(false);
        }
      } catch {
        if (active) setSpeakingState(false);
      }
    }, 350);
    return () => {
      active = false;
      clearInterval(id);
    };
  }, [isSpeaking, backendOnline, setSpeakingState]);

  useEffect(() => {
    if (!armedUntil) return undefined;
    const id = setInterval(() => {
      const t = Date.now();
      setNowMs(t);
      if (t >= armedUntilRef.current) {
        setArmedUntil(0);
        armedUntilRef.current = 0;
        setLastHeard('Auto-sleep after 5 min of inactivity');
        if (wakeEnabledRef.current && !isSpeakingRef.current) {
          setPhase('wake');
        }
      }
    }, 1000);
    return () => clearInterval(id);
  }, [armedUntil]);

  const stopMeterLoop = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current);
      rafRef.current = null;
    }
    setLevel(0);
  }, []);

  const releaseAudio = useCallback(() => {
    stopMeterLoop();
    abortActiveRecording();
    recorderRef.current = null;
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((t) => t.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    analyserRef.current = null;
    isUtteranceActiveRef.current = false;
  }, [stopMeterLoop, abortActiveRecording]);

  useEffect(() => () => releaseAudio(), [releaseAudio]);

  useEffect(() => {
    let statusObj = null;
    if (!navigator.permissions?.query) return undefined;
    navigator.permissions
      .query({ name: 'microphone' })
      .then((res) => {
        statusObj = res;
        setMicPermission(res.state);
        res.onchange = () => setMicPermission(res.state);
      })
      .catch(() => {});
    return () => {
      if (statusObj) statusObj.onchange = null;
    };
  }, []);

  const speakWithGuard = useCallback(async (text) => {
    abortActiveRecording();
    setSpeakingState(true);
    try {
      await speakText({
        text: String(text || '').slice(0, 1200),
        voice: voiceRef.current || 'auto',
      });
    } catch {
      setSpeakingState(false);
    }
  }, [abortActiveRecording, setSpeakingState]);

  const wakeUpJarvis = useCallback((announce = true) => {
    const until = Date.now() + ARMED_WINDOW_MS;
    setArmedUntil(until);
    armedUntilRef.current = until;
    setNowMs(Date.now());
    if (announce) {
      speakWithGuard("Yes, I'm awake and listening.");
    } else if (!isSpeakingRef.current) {
      setPhase('wake');
    }
  }, [speakWithGuard]);

  const processRecordedBlob = useCallback(async (blob, fromWakeLoop) => {
    if (discardNextStopRef.current) {
      discardNextStopRef.current = false;
      return;
    }
    if (isSpeakingRef.current) {
      return;
    }
    if (!blob || blob.size < 800) {
      setPhase(wakeEnabledRef.current ? 'wake' : 'idle');
      return;
    }

    transcribingRef.current = true;
    setPhase('transcribing');
    setError('');
    try {
      const base64 = await blobToBase64(blob);
      const res = await transcribeAudio({
        audioBase64: base64,
        mimeType: blob.type || 'audio/webm',
        language: 'auto',
      });
      const text = String(res?.text || res?.transcript || '').trim();

      if (!text) {
        setLastHeard(res?.filtered_out ? '(ignored echo / background noise)' : '(silence / nothing clear)');
        setPhase(wakeEnabledRef.current ? 'wake' : 'idle');
        return;
      }

      setLastHeard(text);

      if (fromWakeLoop) {
        const hasWakeWord = WAKE_REGEX.test(text);
        const isArmed = Date.now() < armedUntilRef.current;

        if (!hasWakeWord && !isArmed) {
          setPhase('wake');
          return;
        }

        const cmd = hasWakeWord ? stripWakePhrase(text) : text;
        if (!cmd) {
          wakeUpJarvis(true);
          return;
        }

        // Refresh 5-minute awake window on every spoken command while awake
        wakeUpJarvis(false);

        await onCommandTextRef.current(cmd, { autoSpeak: true });
      } else if (handsFreeRef.current) {
        await onCommandTextRef.current(text, { autoSpeak: true });
      } else {
        onTranscriptRef.current(text);
      }
      setPhase((prev) => (prev === 'speaking' ? 'speaking' : wakeEnabledRef.current ? 'wake' : 'idle'));
    } catch (err) {
      setError(err.message || 'Voice transcription failed.');
      setPhase('error');
    } finally {
      transcribingRef.current = false;
    }
  }, [wakeUpJarvis]);

  const startUtteranceRecording = useCallback((stream, fromWakeLoop) => {
    if (!stream || isSpeakingRef.current || (recorderRef.current && recorderRef.current.state === 'recording')) return;
    chunksRef.current = [];
    discardNextStopRef.current = false;
    const recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (ev) => {
      if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data);
    };
    recorder.onstop = () => {
      const wasDiscarded = discardNextStopRef.current;
      discardNextStopRef.current = false;
      const blob = new Blob(chunksRef.current, { type: recorder.mimeType || 'audio/webm' });
      chunksRef.current = [];
      isUtteranceActiveRef.current = false;
      if (wasDiscarded || isSpeakingRef.current) return;
      processRecordedBlob(blob, fromWakeLoop);
    };
    recorderRef.current = recorder;
    isUtteranceActiveRef.current = true;
    speechStartRef.current = Date.now();
    lastVoiceRef.current = Date.now();
    recorder.start();
  }, [processRecordedBlob]);

  const openMicStream = useCallback(async () => {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      throw new Error('Microphone recording is not supported in this window.');
    }
    let stream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      setMicPermission('granted');
    } catch (err) {
      if (err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError') {
        setMicPermission('denied');
        throw new Error('Microphone access denied. Enable JARVIS in System Settings → Privacy & Security → Microphone. Keyboard mode still works.');
      }
      throw err;
    }
    streamRef.current = stream;

    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();
    audioCtxRef.current = ctx;
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    analyserRef.current = analyser;

    return { stream, analyser };
  }, []);

  const runMeterLoop = useCallback((stream, analyser, { vadMode }) => {
    const data = new Uint8Array(analyser.fftSize);

    const tick = () => {
      if (!analyserRef.current) return;
      analyser.getByteTimeDomainData(data);

      let sumSq = 0;
      for (let i = 0; i < data.length; i += 1) {
        const normalized = (data[i] - 128) / 128;
        sumSq += normalized * normalized;
      }
      const rms = Math.sqrt(sumSq / data.length);
      const now = Date.now();
      const gated = isSpeakingRef.current || now < speakCooldownUntilRef.current;
      const gain = whisperBoostRef.current ? 520 : 320;
      const threshold = whisperBoostRef.current ? WHISPER_BOOST_RMS_THRESHOLD : SPEECH_RMS_THRESHOLD;
      if (vadMode && wakeEnabledRef.current && isSpeakingRef.current && !transcribingRef.current) {
        const sinceSpeakStart = now - speakStartedAtRef.current;
        if (sinceSpeakStart >= BARGE_IN_GUARD_MS && rms >= BARGE_IN_RMS_THRESHOLD) {
          if (!bargeInStartRef.current) {
            bargeInStartRef.current = now;
          } else if (now - bargeInStartRef.current >= BARGE_IN_HOLD_MS) {
            bargeInStartRef.current = 0;
            speakCooldownUntilRef.current = 0;
            setSpeakingState(false);
            onBargeInRef.current?.();
            stopSpeaking().catch(() => {});
            setPhase('hearing');
            startUtteranceRecording(stream, true);
          }
        } else {
          bargeInStartRef.current = 0;
        }
      } else {
        bargeInStartRef.current = 0;
      }
      const pct = gated ? 0 : Math.min(100, Math.round(rms * gain));
      setLevel(pct);

      if (vadMode && wakeEnabledRef.current && !busyRef.current && !transcribingRef.current && !gated) {
        if (rms >= threshold) {
          lastVoiceRef.current = now;
          if (!isUtteranceActiveRef.current) {
            setPhase('hearing');
            startUtteranceRecording(stream, true);
          } else if (now - speechStartRef.current >= MAX_UTTERANCE_MS) {
            recorderRef.current?.stop();
          }
        } else if (isUtteranceActiveRef.current) {
          const silenceElapsed = now - lastVoiceRef.current;
          const duration = now - speechStartRef.current;
          if (silenceElapsed >= SILENCE_MS_TO_COMMIT) {
            if (duration < MIN_UTTERANCE_MS) {
              discardNextStopRef.current = true;
            }
            recorderRef.current?.stop();
          }
        }
      }

      rafRef.current = requestAnimationFrame(tick);
    };

    rafRef.current = requestAnimationFrame(tick);
  }, [startUtteranceRecording]);

  async function handleInterrupt() {
    onBargeInRef.current?.();
    await stopSpeaking().catch(() => {});
    setSpeakingState(false);
    speakCooldownUntilRef.current = Date.now() + 250;
  }

  async function handleToggleManualMic() {
    setError('');
    if (isSpeaking) {
      await handleInterrupt();
    }
    if (wakeEnabled) {
      setWakeEnabled(false);
      wakeEnabledRef.current = false;
      releaseAudio();
    }

    if (manualModeRef.current && recorderRef.current?.state === 'recording') {
      manualModeRef.current = false;
      stopMeterLoop();
      recorderRef.current.stop();
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((t) => t.stop());
        streamRef.current = null;
      }
      if (audioCtxRef.current) {
        audioCtxRef.current.close().catch(() => {});
        audioCtxRef.current = null;
      }
      analyserRef.current = null;
      return;
    }

    try {
      const { stream, analyser } = await openMicStream();
      manualModeRef.current = true;
      setPhase('listening');
      startUtteranceRecording(stream, false);
      runMeterLoop(stream, analyser, { vadMode: false });
    } catch (err) {
      manualModeRef.current = false;
      setError(err.message || 'Could not access microphone.');
      setPhase('error');
    }
  }

  async function handleWakeNow() {
    setError('');
    if (manualModeRef.current) {
      manualModeRef.current = false;
      releaseAudio();
    }
    try {
      if (!streamRef.current || !analyserRef.current) {
        const { stream, analyser } = await openMicStream();
        setWakeEnabled(true);
        wakeEnabledRef.current = true;
        runMeterLoop(stream, analyser, { vadMode: true });
      }
      wakeUpJarvis(true);
    } catch (err) {
      setWakeEnabled(false);
      wakeEnabledRef.current = false;
      setError(err.message || 'Could not wake JARVIS microphone.');
      setPhase('error');
    }
  }

  async function handleToggleWakeWord() {
    setError('');
    if (manualModeRef.current) {
      manualModeRef.current = false;
      releaseAudio();
    }

    if (wakeEnabled) {
      setWakeEnabled(false);
      wakeEnabledRef.current = false;
      setArmedUntil(0);
      armedUntilRef.current = 0;
      try { localStorage.setItem('jarvis_live_voice', 'off'); } catch { /* ignore */ }
      releaseAudio();
      setPhase('idle');
      return;
    }

    try {
      const { stream, analyser } = await openMicStream();
      setWakeEnabled(true);
      wakeEnabledRef.current = true;
      try { localStorage.setItem('jarvis_live_voice', 'on'); } catch { /* ignore */ }
      setPhase('wake');
      runMeterLoop(stream, analyser, { vadMode: true });
    } catch (err) {
      setWakeEnabled(false);
      wakeEnabledRef.current = false;
      setError(err.message || 'Could not start wake-word listening.');
      setPhase('error');
    }
  }

  // Auto-enable "Hey Jarvis" wake-word listening on homepage load when backend is online.
  useEffect(() => {
    if (!backendOnline || autoStartAttemptedRef.current || micPermission === 'denied') return;
    let pref = 'on';
    try {
      pref = localStorage.getItem('jarvis_live_voice') || 'on';
    } catch {
      pref = 'on';
    }
    if (pref === 'off') {
      autoStartAttemptedRef.current = true;
      return;
    }
    autoStartAttemptedRef.current = true;
    openMicStream()
      .then(({ stream, analyser }) => {
        const until = Date.now() + ARMED_WINDOW_MS;
        setWakeEnabled(true);
        wakeEnabledRef.current = true;
        setArmedUntil(until);
        armedUntilRef.current = until;
        setNowMs(Date.now());
        setPhase('wake');
        runMeterLoop(stream, analyser, { vadMode: true });
      })
      .catch(() => {
        setWakeEnabled(false);
        wakeEnabledRef.current = false;
      });
  }, [backendOnline, micPermission, openMicStream, runMeterLoop]);

  const remainingMs = armedUntil > nowMs ? armedUntil - nowMs : 0;
  const isArmed = remainingMs > 0;
  const orbState = isSpeaking
    ? 'speaking'
    : phase === 'transcribing' || busy
      ? 'thinking'
      : phase === 'hearing' || phase === 'listening'
        ? 'hearing'
        : wakeEnabled && isArmed
          ? 'awake'
          : 'sleeping';

  const statusLabel = isSpeaking
    ? 'JARVIS speaking — mic paused (no echo loop)'
    : busy
      ? 'Thinking & acting on your command…'
      : {
          idle: 'Voice standby · click Wake up or ● Mic',
          listening: 'Listening to you… (click ■ Stop mic to send)',
          wake: isArmed
            ? `Awake & listening · sleep in ${formatRemaining(remainingMs)}`
            : 'Sleep mode — say "Hey Jarvis"',
          hearing: 'Hearing you speak…',
          transcribing: 'Transcribing your voice…',
          speaking: 'JARVIS speaking — mic paused',
          error: 'Voice error',
        }[phase];

  const sttReady = voiceStatus?.offline_stt_available !== false;
  const activeProvider = voiceStatus?.active_tts_provider || 'say';
  const providerLabel = {
    openai: 'OpenAI Neural',
    edge: 'Edge Neural',
    say: 'macOS Say',
  }[activeProvider] || activeProvider;
  const micBlocked = micPermission === 'denied';
  const orbScale = orbState === 'hearing' ? 1 + (level / 100) * 0.22 : 1;

  return (
    <div className="voice-assistant-bar">
      <div className={`voice-live-card ${orbState}`}>
        <div
          className={`voice-orb ${orbState}`}
          style={{ transform: `scale(${orbScale.toFixed(3)})` }}
          aria-hidden="true"
        >
          <span className="voice-orb-core" />
        </div>
        <div className="voice-live-meta">
          <div className="voice-live-title">
            <span className="voice-state">{statusLabel}</span>
            <span className="voice-pct">{isSpeaking ? 'MUTED' : `${level}%`}</span>
          </div>
          <div className="voice-meter" aria-label="Microphone activity level">
            <div className="voice-meter-fill" style={{ width: `${level}%` }} />
          </div>
          {lastHeard && (
            <div className="voice-heard">
              <span className="control-label">LAST HEARD:</span> “{lastHeard}”
            </div>
          )}
        </div>
        {isSpeaking && (
          <button
            type="button"
            className="pill active"
            onClick={handleInterrupt}
            title="Interrupt JARVIS and resume listening"
          >
            ■ Interrupt
          </button>
        )}
      </div>

      <div className="pill-group" role="group" aria-label="Voice">
        <span className="control-label">VOICE:</span>
        <span
          className={`meta-chip ${activeProvider === 'say' ? '' : 'provider'}`}
          title="Active speech engine (auto: OpenAI → Edge Neural → macOS Say)"
        >
          {providerLabel}
        </span>
        {activeProvider === 'say' && voices.length > 0 && (
          <select
            className="pill"
            value={selectedVoice}
            onChange={(e) => onSelectVoice(e.target.value)}
            aria-label="TTS voice"
          >
            <option value="auto">Auto (Hindi + English)</option>
            {voices.map((v) => (
              <option key={v.name} value={v.name}>
                {v.name}{v.locale ? ` (${v.locale})` : ''}
              </option>
            ))}
          </select>
        )}
        <button
          type="button"
          className={`pill ${phase === 'listening' ? 'active' : ''}`}
          onClick={handleToggleManualMic}
          disabled={!backendOnline || micBlocked || phase === 'transcribing'}
          title={sttReady ? 'Push to talk' : 'Offline STT needs faster-whisper'}
        >
          {phase === 'transcribing' ? 'Transcribing…' : phase === 'listening' ? '■ Stop mic' : '● Mic'}
        </button>
        <button
          type="button"
          className={`pill ${wakeEnabled ? 'active' : ''}`}
          onClick={handleToggleWakeWord}
          disabled={!backendOnline || micBlocked}
          title='Listen continuously for "Hey Jarvis" (echo-gated while speaking)'
        >
          {wakeEnabled ? '◉ Live Voice: ON' : '○ Live Voice: OFF'}
        </button>
        <button
          type="button"
          className={`pill ${whisperBoost ? 'active' : ''}`}
          onClick={() => setWhisperBoost((prev) => !prev)}
          title="Higher mic sensitivity for quiet or whispered commands"
        >
          {whisperBoost ? 'Whisper Boost: ON' : 'Whisper Boost: OFF'}
        </button>
        <button
          type="button"
          className={`pill ${handsFree ? 'active' : ''}`}
          onClick={onToggleHandsFree}
          title="Auto-run transcribed voice commands and speak replies aloud"
        >
          {handsFree ? 'Auto-run: ON' : 'Auto-run: OFF'}
        </button>
        {isArmed && wakeEnabled ? (
          <button
            type="button"
            className="pill"
            onClick={() => {
              setArmedUntil(0);
              armedUntilRef.current = 0;
              setPhase('wake');
            }}
            title="Put JARVIS back to sleep mode immediately"
          >
            Sleep now
          </button>
        ) : (
          <button
            type="button"
            className="pill"
            onClick={handleWakeNow}
            disabled={!backendOnline}
            title="Wake JARVIS up and keep listening for 5 minutes"
          >
            Wake up
          </button>
        )}
        <button
          type="button"
          className="pill"
          onClick={handleInterrupt}
          title="Stop JARVIS speech output"
        >
          Mute
        </button>
        {micBlocked && (
          <span className="meta-chip warn">Mic denied — keyboard active</span>
        )}
        {!sttReady && (
          <span className="meta-chip warn">STT: install faster-whisper</span>
        )}
      </div>

      {error && <p className="error voice-error">{error}</p>}
    </div>
  );
}
