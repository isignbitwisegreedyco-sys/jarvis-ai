"""Rule-based pre-LLM safety & routing guard for JARVIS Local Assistant.

Runs BEFORE the local LLM planner so critical intents work reliably without
LLM drift:
  1. Cancel / Stop immediately stops TTS and skips task execution.
  2. Transcript cleaner drops self-echoes, short noise, and wrong-script junk.
  3. "Open X" / "my GitHub" / "my LinkedIn" opens real URLs in Microsoft Edge
     instead of using the background HTML page reader.
  4. Job-search queries open targeted LinkedIn Jobs results from profile config.
  5. Resume queries route directly to JARVIS AI/workspace/resume.pdf.
"""

from __future__ import annotations
from paths import WORKSPACE_DIR

import difflib
import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urlparse

CONFIG_PATH = Path(__file__).parent / "jarvis_config.json"
WORKSPACE_DIR = WORKSPACE_DIR

DEFAULT_CONFIG: dict[str, Any] = {
    "browser": "Microsoft Edge",
    "wake_word": "jarvis",
    "require_wake_word": False,
    "stt_language": "auto",
    "silence_seconds": 1.2,
    "links": {},
    "profile": {
        "role": "front end developer react",
        "level": "fresher",
        "location": "Kanpur",
    },
    "model": "qwen2.5:7b-instruct",
    "coding_model": "qwen2.5-coder:7b",
    "synthesis_model": "gemma4:12b",
    "embedding_model": "nomic-embed-text",
}

APP_ALIASES: dict[str, str] = {
    "microsoft edge": "Microsoft Edge",
    "edge browser": "Microsoft Edge",
    "edge": "Microsoft Edge",
    "safari": "Safari",
    "google chrome": "Google Chrome",
    "chrome": "Google Chrome",
    "visual studio code": "Visual Studio Code",
    "vs code": "Visual Studio Code",
    "vscode": "Visual Studio Code",
    "calculator": "Calculator",
    "calendar": "Calendar",
    "finder": "Finder",
    "notes": "Notes",
    "textedit": "TextEdit",
    "preview": "Preview",
    "music": "Music",
    "photos": "Photos",
    "mail": "Mail",
    "reminders": "Reminders",
    "system settings": "System Settings",
    "settings": "System Settings",
    "activity monitor": "Activity Monitor",
    "terminal": "Terminal",
}

FOLDER_ALIASES = (
    "jarvis workspace", "workspace", "downloads", "desktop",
    "documents", "pictures", "music", "movies", "applications", "home",
)

CLOSE_TAB_RE = re.compile(r"\b(close (?:this |the |current )?tab)\b", re.IGNORECASE)
NEW_TAB_RE = re.compile(r"\b(open (?:a )?new tab|new tab)\b", re.IGNORECASE)
CLOSE_APP_RE = re.compile(r"\b(close|quit|exit)\s+(.+)$", re.IGNORECASE)
OPEN_FOLDER_RE = re.compile(r"\b(?:open|show)\s+(?:my\s+|the\s+)?folder\s+(.+?)\s*$", re.IGNORECASE)
RENAME_RE = re.compile(r"\brename\s+(.+?)\s+(?:to|as)\s+(.+?)\s*$", re.IGNORECASE)
MOVE_RE = re.compile(r"\bmove\s+(.+?)\s+(?:to|into)\s+(?:my\s+|the\s+)?(.+?)(?:\s+folder)?\s*$", re.IGNORECASE)
VSCODE_OPEN_RE = re.compile(
    r"\bopen\s+(?:(.+?)\s+)?in\s+(?:vs\s*code|vscode|visual\s+studio\s+code)\b",
    re.IGNORECASE,
)

HALLUCINATION_RE = re.compile(
    r"^(?:thank(?:s| you)(?: so much| very much)?(?: for watching)?|"
    r"please subscribe|subscribe to (?:my|the) channel|"
    r"subtitles by .+|amara\.org|bye[- ]?bye|you|okay\.?|ok\.?)$",
    re.IGNORECASE,
)

# Catches repeated syllables/characters like "जारारारारार" or "aaaaaaa".
REPETITION_RE = re.compile(r"(.{1,3})\1{4,}")

REMEMBER_RE = re.compile(
    r"^\s*(?:please\s+)?(?:remember(?:\s+that)?|don'?t\s+forget(?:\s+that)?|save\s+(?:this\s+)?(?:to\s+)?memory[:\s]+)\s*(.+)$",
    re.IGNORECASE,
)

SCREEN_RE = re.compile(
    r"\b(what(?:'s| is)? on (?:my )?screen|read (?:my )?screen|see (?:my )?screen|look at (?:my )?screen|"
    r"check (?:my )?screen|what am i looking at|describe (?:my )?screen|inspect (?:this )?(?:window|screen)|"
    r"screen dekho|screen padho|mere screen par kya)\b",
    re.IGNORECASE,
)

ACTIVE_TAB_RE = re.compile(
    r"\b(read (?:this|the|current) (?:website|page|tab|site)|summari[sz]e (?:this|the|current) (?:website|page|tab|site)|"
    r"what (?:website|page|tab) is open|explain (?:this|the|current) (?:website|page|tab))\b",
    re.IGNORECASE,
)

DOMAIN_RE = re.compile(
    r"\b((?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|ai|in|co|edu|gov|app))\b",
    re.IGNORECASE,
)

SEARCH_ON_SITE_RE = re.compile(
    r"\bsearch\s+(.+?)\s+(?:on|in)\s+(google|youtube|github|linkedin|wikipedia)\b",
    re.IGNORECASE,
)

SITES: dict[str, str] = {
    "youtube": "https://www.youtube.com",
    "github": "https://github.com",
    "google": "https://www.google.com",
    "linkedin": "https://www.linkedin.com",
    "naukri": "https://www.naukri.com",
    "gmail": "https://mail.google.com",
    "indeed": "https://in.indeed.com",
}

PHONETIC_ALIASES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bno\s*crepe\b|\bno\s*cry(?:\.com)?\b|\bnocri(?:\.com)?\b|\bsearch\s*nocry(?:\.com)?\b|\bnaukari\b|\bnokri\b|\bnokari\b", re.IGNORECASE), "naukri"),
    (re.compile(r"\bzarlis\b|\bjarlis\b|\bjarves\b", re.IGNORECASE), "jarvis"),
]

CANCEL_RE = re.compile(
    r"^\W*(stop|cancel|abort|never ?mind|be quiet|shut up|ruk jao|ruko|band karo|"
    r"(please )?(do not|don'?t) (do|perform|run|start)( (any|that|anything|a))?( task)?|"
    r"i said (do not|don'?t).*)\W*$",
    re.IGNORECASE,
)
TIME_RE = re.compile(
    r"\b(what(?:'s| is)?(?: the)? time|time is it|time now|current time|update time|tell me the time|"
    r"what date is it|today'?s date|kitne baje|samay kya|time kya|aaj ki tarikh|tarikh kya)\b|समय|कितने बजे|तारीख",
    re.IGNORECASE,
)
DIAGNOSE_RE = re.compile(
    r"\b(diagnose|self[- ]?check|find glitch(?:es)?|fix yourself|check yourself|system health|health check)\b",
    re.IGNORECASE,
)
BRIEFING_RE = re.compile(
    r"\b(good morning jarvis|morning briefing|daily briefing|brief me|what'?s my status|catch me up|my day summary)\b",
    re.IGNORECASE,
)
OPEN_RE = re.compile(r"\b(open|launch|go to|take me to|navigate to)\b|खोलो|चलाओ", re.IGNORECASE)
READ_RE = re.compile(r"\b(read|summari[sz]e|research|find out|explain)\b", re.IGNORECASE)
JOB_RE = re.compile(r"\b(job|jobs|vacanc|hiring|opening)\b", re.IGNORECASE)
RESUME_RE = re.compile(r"\b(resume|cv)\b", re.IGNORECASE)
PLAY_RE = re.compile(r"\bplay\b\s*(.+)?$|बजाओ|गाना चलाओ", re.IGNORECASE)
HTTPS_URL_RE = re.compile(r"https://\S+", re.IGNORECASE)


def normalize_phonetics(text: str) -> str:
    out = text or ""
    for pattern, replacement in PHONETIC_ALIASES:
        out = pattern.sub(replacement, out)
    return out


def extract_play_query(text: str) -> str | None:
    cleaned = normalize_phonetics(text or "").strip()
    m = PLAY_RE.search(cleaned)
    if not m:
        return None
    raw = (m.group(1) or "").strip(" .,!?;:")
    raw = re.sub(r"^(?:a\s+song|some\s+music|song|music)\b\s*", "", raw, flags=re.IGNORECASE).strip(" .,!?;:")
    raw = re.sub(r"\b(?:on|in)\s+(?:youtube|edge|microsoft edge|browser)\b", "", raw, flags=re.IGNORECASE).strip(" .,!?;:")
    if raw.lower() in {"", "youtube", "music", "song", "songs", "video", "videos"}:
        return "trending hindi english songs" if raw.lower() != "youtube" else "__YOUTUBE_HOME__"
    return raw


def resolve_app_name(text: str) -> str | None:
    lower = (text or "").lower()
    for alias in sorted(APP_ALIASES.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", lower):
            return APP_ALIASES[alias]
    return None


def extract_memory_fact(text: str) -> str | None:
    m = REMEMBER_RE.match((text or "").strip())
    if not m:
        return None
    fact = m.group(1).strip(" .,!?;:")
    return fact if len(fact) >= 3 else None


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        return dict(DEFAULT_CONFIG)
    try:
        loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            return {**DEFAULT_CONFIG, **loaded}
    except Exception:
        pass
    return dict(DEFAULT_CONFIG)


def get_preferred_browser() -> str:
    return str(load_config().get("browser") or "Microsoft Edge").strip()


def get_stt_language() -> str:
    return str(load_config().get("stt_language") or "en-IN").strip()


def clean_transcript(
    text: str | None,
    *,
    is_speaking: bool = False,
    last_spoken: str = "",
    require_wake_word: bool | None = None,
) -> str | None:
    """Return cleaned transcript text, or None if it should be ignored."""
    if is_speaking or not text:
        return None
    t = text.strip()
    if len(t) < 3:
        return None

    cfg = load_config()
    stt_lang = str(cfg.get("stt_language") or "auto").lower()
    # Allow both Latin (English/Hinglish) and Devanagari (Hindi) scripts.
    letters = [c for c in t if c.isalpha()]
    if letters:
        allowed = sum(1 for c in letters if c.isascii() or "\u0900" <= c <= "\u097F")
        threshold = 0.8 if stt_lang.startswith("en") else 0.6
        if allowed / len(letters) < threshold:
            return None

    if last_spoken:
        ratio = difflib.SequenceMatcher(None, t.lower(), last_spoken.lower()).ratio()
        if ratio > 0.72:
            return None
        t_words = set(re.findall(r"[a-z0-9\u0900-\u097F]+", t.lower()))
        s_words = set(re.findall(r"[a-z0-9\u0900-\u097F]+", last_spoken.lower()))
        if len(t_words) >= 3 and s_words and len(t_words & s_words) / len(t_words) >= 0.75:
            return None

    # Drop classic Whisper silence/music hallucinations and syllable repetition loops.
    if HALLUCINATION_RE.match(t.strip(" .,!?;:")):
        return None
    if REPETITION_RE.search(t):
        return None

    req_wake = cfg.get("require_wake_word", False) if require_wake_word is None else require_wake_word
    wake = str(cfg.get("wake_word") or "jarvis").strip().lower()
    if req_wake and wake:
        if wake not in t.lower():
            return None
        t = re.sub(rf"^\W*(hey\s+)?{re.escape(wake)}\W*", "", t, flags=re.IGNORECASE).strip()

    return t or None


def is_cancel(text: str) -> bool:
    return bool(CANCEL_RE.match((text or "").strip()))


def _is_valid_https_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username and not parsed.password
    except Exception:
        return False


def resolve_target_url(text: str) -> str | None:
    t = (text or "").lower()
    links = load_config().get("links") or {}
    for key, url in links.items():
        if not isinstance(url, str):
            continue
        candidate = url.strip()
        if not candidate or candidate.startswith("<") or not _is_valid_https_url(candidate):
            continue
        if key.replace("_", " ").lower() in t:
            return candidate
    for name, url in SITES.items():
        if name in t:
            return url
    match = HTTPS_URL_RE.search(text or "")
    if match:
        candidate = match.group(0).rstrip(".,!?;)")
        if _is_valid_https_url(candidate):
            return candidate
    dom_match = DOMAIN_RE.search(text or "")
    if dom_match:
        candidate = f"https://{dom_match.group(1).lower()}"
        if _is_valid_https_url(candidate):
            return candidate
    return None


def build_site_search_url(query: str, site: str) -> str:
    q = quote_plus((query or "").strip())
    s = (site or "google").strip().lower()
    if s == "youtube":
        return f"https://www.youtube.com/results?search_query={q}"
    if s == "github":
        return f"https://github.com/search?q={q}"
    if s == "linkedin":
        return f"https://www.linkedin.com/search/results/all/?keywords={q}"
    if s == "wikipedia":
        return f"https://en.wikipedia.org/wiki/Special:Search?search={q}"
    return f"https://www.google.com/search?q={q}"


def build_job_url() -> str:
    profile = load_config().get("profile") or {}
    role = str(profile.get("role") or "front end developer react").strip()
    level = str(profile.get("level") or "fresher").strip()
    location = str(profile.get("location") or "").strip()
    keywords = quote_plus(f"{role} {level}".strip())
    loc = quote_plus(location)
    return f"https://www.linkedin.com/jobs/search/?keywords={keywords}&location={loc}"


def route(text: str) -> tuple[str | None, str | None]:
    """Return `(action, payload)` before calling the LLM planner.

    Actions:
      - `("cancel", None)`
      - `("read_resume", "resume.pdf")`
      - `("job_search", "<https url>")`
      - `("open_url", "<https url>")`
      - `(None, None)` — fall through to normal LLM planner
    """
    cleaned = normalize_phonetics((text or "").strip())
    if not cleaned:
        return None, None
    if is_cancel(cleaned):
        return "cancel", None
    if TIME_RE.search(cleaned):
        return "get_time", None
    if DIAGNOSE_RE.search(cleaned):
        return "self_diagnose", None
    if BRIEFING_RE.search(cleaned):
        return "daily_briefing", None
    if CLOSE_TAB_RE.search(cleaned):
        return "close_tab", None
    if NEW_TAB_RE.search(cleaned):
        return "new_tab", None
    rename_m = RENAME_RE.search(cleaned)
    if rename_m:
        return "rename_item", f"{rename_m.group(1).strip()}|||{rename_m.group(2).strip()}"
    move_m = MOVE_RE.search(cleaned)
    if move_m:
        return "move_item", f"{move_m.group(1).strip()}|||{move_m.group(2).strip()}"
    folder_m = OPEN_FOLDER_RE.search(cleaned)
    if folder_m:
        return "open_folder", folder_m.group(1).strip()
    close_m = CLOSE_APP_RE.match(cleaned)
    if close_m:
        app_candidate = resolve_app_name(close_m.group(2))
        if app_candidate:
            return "close_app", app_candidate
    if SCREEN_RE.search(cleaned):
        return "inspect_screen", cleaned
    if ACTIVE_TAB_RE.search(cleaned):
        return "read_active_tab", cleaned
    site_search = SEARCH_ON_SITE_RE.search(cleaned)
    if site_search:
        return "open_url", build_site_search_url(site_search.group(1), site_search.group(2))
    # Handle voice commands like "search naukri.com" or "naukri.com" directly.
    if re.search(r"\bnaukri\b", cleaned, re.IGNORECASE) and not READ_RE.search(cleaned):
        return "open_url", "https://www.naukri.com"
    if RESUME_RE.search(cleaned):
        return "read_resume", "resume.pdf"
    if JOB_RE.search(cleaned):
        return "job_search", build_job_url()
    if PLAY_RE.search(cleaned) and not READ_RE.search(cleaned):
        query = extract_play_query(cleaned)
        if query == "__YOUTUBE_HOME__":
            return "open_url", "https://www.youtube.com"
        return "play_youtube", query or "trending hindi english songs"
    memory_fact = extract_memory_fact(cleaned)
    if memory_fact:
        return "remember", memory_fact
    if OPEN_RE.search(cleaned) and not READ_RE.search(cleaned):
        vs_m = VSCODE_OPEN_RE.search(cleaned)
        if vs_m:
            return "open_vscode", (vs_m.group(1) or "").strip() or "workspace"
        url = resolve_target_url(cleaned)
        if url:
            return "open_url", url
        lower_clean = cleaned.lower()
        for fname in FOLDER_ALIASES:
            if re.search(rf"\b{re.escape(fname)}\b", lower_clean):
                return "open_folder", fname
        app_name = resolve_app_name(cleaned)
        if app_name:
            return "open_app", app_name
    return None, None


if __name__ == "__main__":
    assert is_cancel("stop") is True
    assert is_cancel("don't perform any task") is True
    assert route("stop") == ("cancel", None)
    assert route("open youtube") == ("open_url", "https://www.youtube.com")
    assert route("open my edge browser") == ("open_app", "Microsoft Edge")
    assert route("open microsoft edge") == ("open_app", "Microsoft Edge")
    assert route("open calculator") == ("open_app", "Calculator")
    assert route("edge browser and play YouTube") == ("open_url", "https://www.youtube.com")
    assert route("remember that my favorite IDE is VS Code") == ("remember", "my favorite IDE is VS Code")
    assert clean_transcript("Thank you very much") is None
    assert clean_transcript("जारारारारार") is None
    assert route("open no crepe portal over the edge browser.") == ("open_url", "https://www.naukri.com")
    assert route("searchNocry.com") == ("open_url", "https://www.naukri.com")
    assert route("search nocry.com") == ("open_url", "https://www.naukri.com")
    assert route("open my github") == ("open_url", "https://github.com/isignbitwisegreedyco-sys")
    assert route("open my linkedin profile") == ("open_url", "https://linkedin.com/in/isignbitwisegreedy007")
    assert route("check my resume") == ("read_resume", "resume.pdf")
    assert route("look for a job")[0] == "job_search"
    assert route("play kesariya on youtube") == ("play_youtube", "kesariya")
    assert route("what time is it?") == ("get_time", None)
    assert route("abhi kitne baje hain") == ("get_time", None)
    assert route("diagnose yourself") == ("self_diagnose", None)
    assert clean_transcript("hi") is None
    assert clean_transcript("नमस्ते जार्विस") == "नमस्ते जार्विस"
    assert clean_transcript("Checking your workspace files now.", last_spoken="Checking your workspace files now.") is None
    assert clean_transcript("open youtube") == "open youtube"
    print("All jarvis_guard self-tests passed.")
