"""Research engine with search provider abstraction, relevance ranking, and citations."""

from __future__ import annotations

from typing import Any


class ResearchAgent:
    """Performs web research when ddgs is available and returns ranked cited results."""

    def search(self, query: str, max_results: int = 5) -> dict[str, Any]:
        cleaned = (query or "").strip()
        if not cleaned:
            return {"ok": False, "query": cleaned, "results": [], "error": "Empty query."}

        try:
            from ddgs import DDGS

            raw = list(DDGS().text(cleaned, max_results=max_results))
        except Exception as exc:
            return {
                "ok": False,
                "query": cleaned,
                "results": [],
                "error": f"Search provider unavailable: {exc}",
            }

        terms = {t for t in cleaned.lower().split() if len(t) > 2}
        ranked: list[dict[str, Any]] = []
        for item in raw:
            title = item.get("title", "")
            body = item.get("body", "")
            url = item.get("href", "")
            text_lower = f"{title} {body}".lower()
            score = sum(1 for t in terms if t in text_lower)
            ranked.append({"title": title, "snippet": body, "url": url, "relevance_score": score})

        ranked.sort(key=lambda r: r["relevance_score"], reverse=True)
        return {"ok": True, "query": cleaned, "results": ranked}
