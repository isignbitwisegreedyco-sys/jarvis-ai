"""Universal File Inspector & Pattern Recognizer for JARVIS.

Detects file type, likely purpose/aim, top keywords, structural elements
(functions/classes/headings/columns), and runs safe read-only analysis so
multiple specialist agents can review, summarize, debug, and learn in parallel.
"""

from __future__ import annotations

import collections
import re
from pathlib import Path
from typing import Any

from developer_agent import ALLOWED_CODE_EXTENSIONS, check_syntax
from document_agent import SUPPORTED_FORMATS, extract_document_text

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "you", "your", "all", "can", "will",
    "into", "about", "def", "class", "return", "import", "const", "let", "var",
    "function", "true", "false", "null", "none", "self", "print", "from", "else",
    "elif", "try", "except", "pass", "async", "await", "export", "default",
}


def detect_file_aim(filename: str, text: str, ext: str) -> tuple[str, str]:
    """Classify `(category, aim)` from extension, filename, and content patterns."""
    name_l = filename.lower()
    sample = (text or "")[:6000].lower()

    if "resume" in name_l or "curriculum vitae" in sample or (
        "experience" in sample and "education" in sample and "skills" in sample
    ):
        return "resume", "Career resume / CV — review skills, formatting, and ATS keywords."
    if ext in {".csv", ".xlsx"}:
        return "dataset", "Tabular dataset — inspect columns, trends, anomalies, and summarize."
    if ext in {".pptx"}:
        return "presentation", "Slide deck — summarize key points and improve structure."
    if ext in {".json", ".yaml", ".yml", ".toml", ".ini", ".env"} or "config" in name_l:
        return "configuration", "Config / schema file — validate syntax and check settings."
    if ext in {".log"} or ("traceback" in sample or "error:" in sample and "info:" in sample):
        return "log", "Application log — locate errors, root causes, and timeline patterns."
    if ext in {".py", ".js", ".jsx", ".ts", ".tsx", ".c", ".cpp", ".java", ".go", ".rs", ".sh", ".html", ".css"}:
        if "test_" in name_l or ".test." in name_l or "assert " in sample:
            return "test_code", "Automated test suite — check coverage, assertions, and failures."
        if "fastapi" in sample or "express" in sample or "uvicorn" in sample:
            return "backend_code", "Backend/API source code — review routes, bugs, and security."
        if "react" in sample or "usestate" in sample or ext in {".jsx", ".tsx", ".html", ".css"}:
            return "frontend_code", "Frontend/UI source code — review components, UX, and bugs."
        return "source_code", "Source code — check syntax, detect bugs, explain, and suggest fixes."
    if ext in {".pdf", ".docx", ".md", ".txt"}:
        return "document", "Document / notes — extract text, summarize, and list action items."
    return "general", "General file — inspect contents, keywords, and summarize."


def extract_keywords(text: str, limit: int = 12) -> list[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z0-9_]{2,}", (text or "")[:20000].lower())
    filtered = [w for w in words if w not in STOP_WORDS and not w.isdigit()]
    counts = collections.Counter(filtered)
    return [word for word, _ in counts.most_common(limit)]


def extract_structure(text: str, ext: str) -> dict[str, Any]:
    lines = (text or "").splitlines()
    symbols: list[str] = []
    if ext == ".py":
        symbols = re.findall(r"^(?:async\s+)?(?:def|class)\s+([A-Za-z0-9_]+)", text or "", flags=re.MULTILINE)[:20]
    elif ext in {".js", ".jsx", ".ts", ".tsx"}:
        symbols = re.findall(r"\b(?:function|class)\s+([A-Za-z0-9_]+)", text or "")[:20]
    elif ext == ".md":
        symbols = [ln.lstrip("# ").strip() for ln in lines if ln.startswith("#")][:15]
    return {
        "line_count": len(lines),
        "char_count": len(text or ""),
        "symbols_or_headings": symbols,
    }


def inspect_file_metadata(path: Path) -> dict[str, Any]:
    ext = path.suffix.lower()
    raw_text = ""
    if ext in SUPPORTED_FORMATS:
        try:
            raw_text = extract_document_text(path)
        except Exception as exc:
            raw_text = f"[Could not extract document text: {exc}]"
    else:
        try:
            raw_text = path.read_text(encoding="utf-8", errors="replace")
        except Exception as exc:
            raw_text = f"[Could not read file: {exc}]"

    category, aim = detect_file_aim(path.name, raw_text, ext)
    syntax = check_syntax(path) if ext in ALLOWED_CODE_EXTENSIONS else None
    return {
        "filename": path.name,
        "ext": ext,
        "size_bytes": path.stat().st_size if path.exists() else 0,
        "category": category,
        "aim": aim,
        "keywords": extract_keywords(raw_text),
        "structure": extract_structure(raw_text, ext),
        "syntax": syntax,
        "preview": raw_text[:4000],
        "full_text": raw_text[:16000],
    }


if __name__ == "__main__":
    cat, aim = detect_file_aim("app.py", "from fastapi import FastAPI\napp = FastAPI()", ".py")
    assert cat == "backend_code"
    cat2, _ = detect_file_aim("resume.pdf", "Experience\nEducation\nSkills\nReact", ".pdf")
    assert cat2 == "resume"
    kws = extract_keywords("React hooks state management React hooks component")
    assert "react" in kws and "hooks" in kws
    print("All file_analyzer self-tests passed.")
