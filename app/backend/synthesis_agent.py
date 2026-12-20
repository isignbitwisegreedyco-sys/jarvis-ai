"""Synthesis agent for JARVIS Local Assistant.

Synthesizes verified research sources into a grounded, inline-cited Markdown
report using a local Ollama model, with an automatic deterministic fallback
so Research -> Document chaining never fails when Ollama is unavailable.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

from paths import DEFAULT_SYNTHESIS_MODEL

logger = logging.getLogger(__name__)

DEFAULT_OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
DEFAULT_MODEL = DEFAULT_SYNTHESIS_MODEL

SYSTEM_PROMPT = (
    "You are the Synthesis Agent for JARVIS Local Assistant. "
    "Write a concise, well-structured Markdown report that answers the user query "
    "using ONLY facts explicitly stated in the numbered sources provided.\n\n"
    "Strict grounding rules:\n"
    "1. Do NOT use outside knowledge, extrapolate, or invent facts.\n"
    "2. Cite every factual claim inline using bracketed numbers matching the source list (e.g., [1], [2]).\n"
    "3. End the report with a `## Sources` section listing each numbered source with its exact title, provider, and direct URL.\n"
    "4. Never modify, shorten, or invent URLs.\n"
    "5. If the sources do not contain enough information to fully answer the query, state that explicitly."
)


def _normalize_sources(sources: list[dict[str, Any]]) -> list[dict[str, str]]:
    """Extract string fields safely from source records."""
    normalized: list[dict[str, str]] = []
    for index, src in enumerate(sources, start=1):
        title = str(src.get("title") or f"Source {index}").strip()
        url = str(src.get("url") or "").strip()
        snippet = str(src.get("snippet") or "").strip()
        provider = str(src.get("provider") or "unknown").strip()
        normalized.append(
            {
                "title": title,
                "url": url,
                "snippet": snippet,
                "provider": provider,
            }
        )
    return normalized


def _format_sources_section(sources: list[dict[str, str]]) -> str:
    """Render the canonical Markdown `## Sources` section with direct URLs."""
    lines = ["## Sources"]
    if not sources:
        lines.append("_No sources provided._")
        return "\n".join(lines)

    for index, src in enumerate(sources, start=1):
        title = src["title"]
        url = src["url"]
        provider = src["provider"]
        if url:
            lines.append(f"{index}. [{title}]({url}) — {provider}")
        else:
            lines.append(f"{index}. {title} — {provider}")
    return "\n".join(lines)


def _build_user_prompt(query: str, sources: list[dict[str, str]], max_total_chars: int = 12000) -> str:
    """Build the numbered-source grounding prompt for Ollama within context limits."""
    per_source_limit = max(350, min(1400, max_total_chars // max(1, len(sources))))
    source_blocks: list[str] = []
    for index, src in enumerate(sources, start=1):
        url_display = src["url"] or "N/A"
        snippet_display = (src["snippet"] or "No snippet provided.")[:per_source_limit]
        source_blocks.append(
            f"[{index}] Title: {src['title']}\n"
            f"Provider: {src['provider']}\n"
            f"URL: {url_display}\n"
            f"Snippet: {snippet_display}"
        )

    joined_sources = "\n\n".join(source_blocks)
    return (
        f"Query: {query}\n\n"
        f"Verified Sources:\n{joined_sources}\n\n"
        "Write the grounded Markdown report now using inline citations like [1] and [2], "
        "and end with a `## Sources` section containing the exact direct URLs."
    )


def _build_fallback_report(query: str, sources: list[dict[str, str]]) -> str:
    """Build a deterministic cited Markdown report directly from sources."""
    lines = [
        f"# Research Synthesis: {query}",
        "",
        "## Key Findings",
    ]

    if not sources:
        lines.append("No verified sources were available to synthesize for this query.")
    else:
        for index, src in enumerate(sources, start=1):
            snippet = src["snippet"] or f"Refer to {src['title']} for details."
            lines.append(f"- {snippet} [{index}]")

    lines.append("")
    lines.append(_format_sources_section(sources))
    return "\n".join(lines)


async def synthesize_research(
    query: str,
    sources: list[dict[str, Any]],
    ollama_url: str = DEFAULT_OLLAMA_URL,
    model: str = DEFAULT_MODEL,
    timeout: float = 60.0,
) -> dict[str, Any]:
    """Synthesize verified research sources into a clean cited Markdown report."""
    normalized_sources = _normalize_sources(sources)
    used_fallback = False

    if not normalized_sources:
        report = _build_fallback_report(query, normalized_sources)
        used_fallback = True
    else:
        payload = {
            "model": model,
            "stream": False,
            "keep_alive": "30m",
            "options": {"temperature": 0.1, "num_ctx": 4096, "num_predict": 900},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_user_prompt(query, normalized_sources)},
            ],
        }

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(ollama_url, json=payload)
                response.raise_for_status()
                data = response.json()

            content = str(data.get("message", {}).get("content", "")).strip()
            if not content:
                raise ValueError("Ollama returned an empty synthesis response.")

            if "## Sources" not in content:
                content = f"{content}\n\n{_format_sources_section(normalized_sources)}"

            report = content
        except (
            httpx.ConnectError,
            httpx.TimeoutException,
            httpx.HTTPStatusError,
            httpx.HTTPError,
            ValueError,
            KeyError,
            TypeError,
        ) as exc:
            logger.warning(
                "Ollama synthesis failed (%s); using deterministic fallback.",
                exc,
            )
            report = _build_fallback_report(query, normalized_sources)
            used_fallback = True

    return {
        "agent": "Synthesis Agent",
        "status": "completed",
        "used_fallback": used_fallback,
        "result": {
            "query": query,
            "report": report,
            "source_count": len(normalized_sources),
            "sources": sources,
        },
    }


if __name__ == "__main__":
    async def _run_self_test() -> None:
        sample_query = "Python 3.9 typing improvements"
        sample_sources = [
            {
                "title": "What's New In Python 3.9",
                "url": "https://docs.python.org/3/whatsnew/3.9.html",
                "snippet": "Python 3.9 added built-in generic type hinting such as list[str] and dict[str, Any].",
                "provider": "python.org",
            },
            {
                "title": "PEP 585 — Type Hinting Generics In Standard Collections",
                "url": "https://peps.python.org/pep-0585/",
                "snippet": "PEP 585 eliminated the need to import List and Dict from typing for annotations.",
                "provider": "peps.python.org",
            },
        ]

        output = await synthesize_research(
            query=sample_query,
            sources=sample_sources,
            ollama_url="http://127.0.0.1:1/api/chat",
            timeout=2.0,
        )

        report_text = output["result"]["report"]
        assert output["agent"] == "Synthesis Agent"
        assert output["status"] == "completed"
        assert output["used_fallback"] is True
        assert output["result"]["source_count"] == 2
        assert "[1]" in report_text and "[2]" in report_text
        assert "## Sources" in report_text
        print("Fallback self-test passed!")

    asyncio.run(_run_self_test())
