from __future__ import annotations

import asyncio
import ipaddress
import os
import re
import socket
from typing import Any
from urllib.parse import parse_qs, unquote, urlencode, urljoin, urlparse, urlunparse

import httpx
from ddgs import DDGS

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


MAX_RESULTS = 10
REQUEST_TIMEOUT = 20

BRAVE_API_KEY = os.getenv("BRAVE_API_KEY", "")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY", "")

ALLOWED_CONTENT_MODES = {
    "standard": "moderate",
    "open": "off",
}

DEPTH_LIMITS = {
    "basic": 5,
    "advanced": 15,
    "deep": 25,
}


def extract_direct_url(raw_url: str) -> str:
    """Unwrap DuckDuckGo redirect links and return the direct destination URL."""
    url = raw_url.strip()

    # Extract URLs from Markdown links.
    markdown_match = re.search(r"\]\((https?://[^)]+)\)", url)
    if markdown_match:
        url = markdown_match.group(1)

    if url.startswith("//"):
        url = "https:" + url
    elif url.startswith("/"):
        url = urljoin("https://duckduckgo.com", url)

    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()

    # Unwrap DuckDuckGo /l/?uddg=... redirect URLs.
    if hostname.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        uddg_values = parse_qs(parsed.query).get("uddg")
        if uddg_values:
            target = unquote(uddg_values[0]).strip()
            if urlparse(target).scheme in ("http", "https"):
                return target

    return url


def canonical_url_key(url: str) -> str:
    """Normalize URL for deduplication (strip fragments, trailing slashes, tracking params)."""
    parsed = urlparse(url)
    tracking_keys = {"fbclid", "gclid", "ref", "source"}
    filtered_query = [
        (k, v)
        for k, vals in parse_qs(parsed.query, keep_blank_values=False).items()
        for v in vals
        if not k.lower().startswith("utm_") and k.lower() not in tracking_keys
    ]
    filtered_query.sort()
    clean_path = parsed.path.rstrip("/") or "/"
    return urlunparse((
        parsed.scheme.lower(),
        (parsed.hostname or "").lower(),
        clean_path,
        "",
        urlencode(filtered_query),
        "",
    ))


def normalize_result(item: dict[str, Any]) -> dict[str, str] | None:
    """Normalize search results while preserving direct valid article URLs."""

    title = str(item.get("title") or "").strip()
    raw_url = str(item.get("url") or item.get("href") or "").strip()
    url = extract_direct_url(raw_url)

    snippet = str(
        item.get("snippet") or item.get("body") or "No description available."
    ).strip()

    snippet = re.sub(r"<[^>]+>", "", snippet)

    parsed = urlparse(url)

    if not title or parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None

    return {
        "title": title,
        "url": url,
        "snippet": snippet[:1200],
    }


async def search_duckduckgo(
    query: str,
    safesearch: str = "off",
    max_results: int = MAX_RESULTS,
) -> list[dict[str, Any]]:
    def perform() -> list[dict[str, Any]]:
        with DDGS() as ddgs:
            return list(
                ddgs.text(
                    query,
                    safesearch=safesearch,
                    max_results=max_results,
                )
            )

    return await asyncio.to_thread(perform)


async def search_brave(
    client: httpx.AsyncClient,
    query: str,
    max_results: int = MAX_RESULTS,
) -> list[dict[str, Any]]:
    if not BRAVE_API_KEY:
        return []

    response = await client.get(
        "https://api.search.brave.com/res/v1/web/search",
        headers={
            "X-Subscription-Token": BRAVE_API_KEY,
            "Accept": "application/json",
        },
        params={
            "q": query,
            "count": min(max_results, 20),
        },
    )
    response.raise_for_status()
    data = response.json()

    return [
        {
            "title": item.get("title"),
            "url": item.get("url"),
            "snippet": item.get("description"),
        }
        for item in data.get("web", {}).get("results", [])
    ]


async def search_tavily(
    client: httpx.AsyncClient,
    query: str,
    max_results: int = MAX_RESULTS,
) -> list[dict[str, Any]]:
    if not TAVILY_API_KEY:
        return []

    response = await client.post(
        "https://api.tavily.com/search",
        json={
            "api_key": TAVILY_API_KEY,
            "query": query,
            "search_depth": "advanced" if max_results > 10 else "basic",
            "max_results": min(max_results, 20),
            "include_answer": False,
        },
    )
    response.raise_for_status()
    data = response.json()

    return [
        {
            "title": item.get("title"),
            "url": item.get("url"),
            "snippet": item.get("content"),
        }
        for item in data.get("results", [])
    ]


async def search_wikipedia(
    client: httpx.AsyncClient,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Search Wikipedia and return properly normalized article URLs."""

    response = await client.get(
        "https://en.wikipedia.org/w/api.php",
        params={
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "srlimit": min(max_results, 25),
        },
        headers={
            "User-Agent": "JARVISLocalAssistant/1.0",
        },
    )

    response.raise_for_status()
    data = response.json()

    results = []

    for item in data.get("query", {}).get("search", []):
        title = item.get("title", "").strip()

        if not title:
            continue

        results.append({
            "title": title,
            "url": "https://en.wikipedia.org/wiki/"
                   + title.replace(" ", "_"),
            "snippet": re.sub(
                r"<[^>]+>",
                "",
                item.get("snippet", ""),
            ),
        })

    return results






def relevance_score(query: str, item: dict[str, Any]) -> int:
    """Rank sources using topic relevance, whole-word matching, and domain authority."""

    query_lower = query.lower()
    query_words = set(re.findall(r"[a-z0-9+#.]+", query_lower))
    title = str(item.get("title", "")).lower()
    snippet = str(item.get("snippet", "")).lower()
    url = str(item.get("url", "")).lower()
    hostname = (urlparse(url).hostname or "").lower()

    stop_words = {
        "what", "when", "where", "which", "who", "why", "how",
        "the", "and", "for", "with", "from", "about", "into",
        "latest", "best", "find", "search", "tell", "me",
        "new", "features", "version", "software", "release",
        "developments",
    }

    terms = {
        word.lower()
        for word in re.findall(r"[a-zA-Z0-9+#]+", query)
        if len(word) > 1 and word.lower() not in stop_words
    }

    if not terms:
        return 0

    title_words = set(re.findall(r"[a-z0-9+#]+", title))
    snippet_words = set(re.findall(r"[a-z0-9+#]+", snippet))

    score = (
        len(terms & title_words) * 10
        + len(terms & snippet_words) * 2
    )

    # Official and authoritative domains matched strictly by hostname.
    authority_domains = {
        "docs.python.org": 35,
        "react.dev": 30,
        "python.org": 30,
        "developer.mozilla.org": 25,
        "nature.com": 25,
        "science.org": 25,
        "arxiv.org": 20,
        "github.com": 15,
        "vercel.com": 15,
        "openai.com": 20,
        "deepmind.google": 20,
        "ai.google": 20,
        "pytorch.org": 20,
        "huggingface.co": 18,
    }

    for domain, bonus in authority_domains.items():
        if hostname == domain or hostname.endswith("." + domain):
            score += bonus
            break

    is_release_query = bool(
        query_words & {"release", "releases", "latest", "version", "versions", "changelog", "whatsnew"}
        or "new features" in query_lower
        or "what's new" in query_lower
    )
    if is_release_query and (hostname == "wikipedia.org" or hostname.endswith(".wikipedia.org")):
        score -= 10

    # Python-specific relevance.
    if "python" in query_words:
        if "python" in title_words:
            score += 15

        if "python" in hostname and "wikipedia.org" not in hostname:
            score += 10

        if "python" in title_words and "programming language" in title:
            score += 10

    # React-specific relevance.
    if "react" in query_words:
        if "react" in title_words:
            score += 15

        if "19" in query_words and "19" in title_words:
            score += 12

        if any(term in title for term in (
            "reactos",
            "erick sermon",
            "media franchise",
            "react media",
            "bigg boss",
            "covid-19",
        )):
            return -100

    # AI-specific relevance (whole-word matching avoids false hits like 'email' or 'main').
    if "artificial intelligence" in query_lower or "ai" in query_words:
        if "artificial intelligence" in title or "ai" in title_words:
            score += 15

        if "artificial-intelligence" in url or "artificial_intelligence" in url or "/ai" in url:
            score += 10

    return score


async def safe_provider(name: str, coroutine) -> dict[str, Any]:
    """Prevent one provider failure from stopping other searches."""

    try:
        results = await asyncio.wait_for(
            coroutine,
            timeout=REQUEST_TIMEOUT,
        )
        return {
            "provider": name,
            "status": "completed",
            "results": results,
        }
    except asyncio.TimeoutError:
        return {
            "provider": name,
            "status": "timeout",
            "results": [],
        }
    except Exception as exc:
        return {
            "provider": name,
            "status": "failed",
            "results": [],
            "error": str(exc)[:300],
        }




MAX_EXTRACT_BYTES = 500_000
MAX_EXCERPT_CHARS = 1800
EXTRACT_TIMEOUT = 8
MAX_EXTRACTED_SOURCES = 6


async def _is_public_url(url: str) -> bool:
    """Allow only public http/https URLs with no credentials and global IPs."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return False
    if parsed.username or parsed.password:
        return False
    host = parsed.hostname.lower().rstrip(".")
    if not host or host == "localhost" or host.endswith(".localhost"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_global
    except ValueError:
        pass
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo, host, parsed.port or (443 if parsed.scheme == "https" else 80), type=socket.SOCK_STREAM
        )
    except socket.gaierror:
        return False
    if not infos:
        return False
    return all(ipaddress.ip_address(info[4][0]).is_global for info in infos)


def _extract_readable_text(html: str) -> str:
    """Extract clean article text from HTML using BeautifulSoup when installed."""
    if BeautifulSoup is None or not html:
        return ""
    soup = BeautifulSoup(html, "lxml" if _has_lxml() else "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "aside", "form"]):
        tag.decompose()
    container = soup.find("article") or soup.find("main") or soup.body or soup
    text = " ".join(container.get_text(" ", strip=True).split())
    return text[:MAX_EXCERPT_CHARS]


def _has_lxml() -> bool:
    try:
        import lxml  # noqa: F401
        return True
    except ImportError:
        return False


async def enrich_sources_with_articles(
    client: httpx.AsyncClient,
    sources: list[dict[str, str]],
    max_fetch: int = MAX_EXTRACTED_SOURCES,
) -> list[dict[str, str]]:
    """Fetch and extract readable excerpts for top verified sources safely."""
    if BeautifulSoup is None or not sources:
        return sources

    sem = asyncio.Semaphore(4)

    async def fetch_one(src: dict[str, str]) -> dict[str, str]:
        url = src.get("url", "")
        if not await _is_public_url(url):
            return src
        async with sem:
            try:
                current_url = url
                resp = None
                for _ in range(4):
                    resp = await client.get(current_url, timeout=EXTRACT_TIMEOUT)
                    if resp.status_code in {301, 302, 303, 307, 308}:
                        location = resp.headers.get("location")
                        if not location:
                            return src
                        next_url = urljoin(current_url, location)
                        if not await _is_public_url(next_url):
                            return src
                        current_url = next_url
                        continue
                    break
                if resp is None or resp.status_code != 200:
                    return src
                content_type = resp.headers.get("content-type", "").lower()
                if "text/html" not in content_type and "application/xhtml" not in content_type:
                    return src
                raw_html = resp.text[:MAX_EXTRACT_BYTES]
                excerpt = await asyncio.to_thread(_extract_readable_text, raw_html)
                if len(excerpt) > len(src.get("snippet", "")):
                    return {**src, "url": current_url, "snippet": excerpt, "extracted": True}
            except Exception:
                return src
        return src

    top = sources[:max_fetch]
    rest = sources[max_fetch:]
    enriched_top = await asyncio.gather(*(fetch_one(s) for s in top))
    return [*enriched_top, *rest]


async def run_research_agent(task: dict[str, Any]) -> dict[str, Any]:
    raw_query = task.get("query", "")
    query = raw_query.strip() if isinstance(raw_query, str) else ""

    if not query:
        return {
            "agent": "Research Agent",
            "status": "rejected",
            "result": "Research query cannot be empty.",
        }

    if len(query) > 1000:
        return {
            "agent": "Research Agent",
            "status": "rejected",
            "result": "Research query is too long.",
        }

    mode = task.get("content_mode", "open")
    if mode not in ALLOWED_CONTENT_MODES:
        return {
            "agent": "Research Agent",
            "status": "rejected",
            "result": f"Invalid content_mode: {mode}",
        }
    safesearch = ALLOWED_CONTENT_MODES[mode]

    depth = str(task.get("depth", "basic")).lower()
    if depth not in DEPTH_LIMITS:
        return {
            "agent": "Research Agent",
            "status": "rejected",
            "result": f"Invalid research depth: {depth}",
        }
    target_count = DEPTH_LIMITS[depth]

    try:
        async with httpx.AsyncClient(
            timeout=REQUEST_TIMEOUT,
            follow_redirects=True,
            headers={"User-Agent": "JARVISLocalAssistant/1.0"},
        ) as client:
            jobs = [
                safe_provider(
                    "DuckDuckGo",
                    search_duckduckgo(query, safesearch=safesearch, max_results=target_count),
                ),
                safe_provider(
                    "Wikipedia",
                    search_wikipedia(client, query, max_results=target_count),
                ),
            ]

            if BRAVE_API_KEY:
                jobs.append(
                    safe_provider("Brave", search_brave(client, query, max_results=target_count))
                )

            if TAVILY_API_KEY:
                jobs.append(
                    safe_provider("Tavily", search_tavily(client, query, max_results=target_count))
                )

            provider_results = await asyncio.gather(*jobs)

        merged: list[dict[str, str]] = []
        seen_urls: set[str] = set()

        for provider in provider_results:
            for item in provider["results"]:
                normalized = normalize_result(item)
                if not normalized:
                    continue

                url_key = canonical_url_key(normalized["url"])
                if url_key in seen_urls:
                    continue

                seen_urls.add(url_key)
                normalized["provider"] = provider["provider"]
                merged.append(normalized)

        successful_providers = [
            p["provider"]
            for p in provider_results
            if p["status"] == "completed"
        ]

        if not merged:
            return {
                "agent": "Research Agent",
                "status": "failed",
                "result": {
                    "message": "No search results were found.",
                    "providers": provider_results,
                },
            }

        # Rank results by relevance once before selecting final sources.
        scored = [(relevance_score(query, item), item) for item in merged]
        scored.sort(key=lambda pair: pair[0], reverse=True)

        final_sources = [
            item for score, item in scored
            if score > 0
        ][:target_count]

        if not final_sources:
            non_blocked = [(score, item) for score, item in scored if score >= 0]
            final_sources = [item for _, item in (non_blocked or scored)[:target_count]]

        if task.get("extract_articles", True) and BeautifulSoup is not None:
            async with httpx.AsyncClient(
                timeout=EXTRACT_TIMEOUT,
                follow_redirects=False,
                headers={"User-Agent": "JARVISLocalAssistant/1.0"},
            ) as extract_client:
                final_sources = await enrich_sources_with_articles(
                    extract_client,
                    final_sources,
                    max_fetch=min(len(final_sources), MAX_EXTRACTED_SOURCES),
                )

        return {
            "agent": "Research Agent",
            "status": "completed",
            "result": {
                "query": query,
                "depth": depth,
                "sources": final_sources,
                "source_count": len(final_sources),
                "providers_used": successful_providers,
                "provider_status": [
                    {
                        "provider": p["provider"],
                        "status": p["status"],
                        "error": p.get("error"),
                    }
                    for p in provider_results
                ],
            },
        }

    except Exception as exc:
        return {
            "agent": "Research Agent",
            "status": "failed",
            "result": f"Research error: {str(exc)[:500]}",
        }
