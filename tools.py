"""Web search + safe full-page extraction helper (DuckDuckGo via `ddgs`). Never raises."""
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from html import unescape

from ddgs import DDGS

SNIPPET_CHARS = 250      # fallback snippet length per result
PAGE_CHARS = 1800        # extracted page text cap per URL (keeps Groq tokens safe)
RESULT_CHARS = 6000      # total output cap per query
FETCH_TIMEOUT = 6        # seconds per webpage
MAX_PAGES_PER_QUERY = 3  # fetch full text only for top N results

_SKIP_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".svg", ".mp4", ".zip")

# Optional high-quality extractor; falls back to lightweight stdlib parser if not installed.
try:
    import trafilatura
except ImportError:
    trafilatura = None


def _max_results() -> int:
    try:
        n = int(os.getenv("MAX_SEARCH_RESULTS", "5"))
    except ValueError:
        n = 5
    return max(1, min(n, 7))


def _max_fetch() -> int:
    try:
        n = int(os.getenv("MAX_FETCH_PAGES", str(MAX_PAGES_PER_QUERY)))
    except ValueError:
        n = MAX_PAGES_PER_QUERY
    return max(0, min(n, 5))


def _extract_text_fallback(html: str) -> str:
    """Minimal stdlib HTML-to-text cleaner when trafilatura is not installed."""
    html = re.sub(r"(?is)<(script|style|nav|footer|header|noscript).*?>.*?</\1>", " ", html)
    text = re.sub(r"(?s)<[^>]+>", " ", html)
    text = unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_page_content(url: str, max_chars: int = PAGE_CHARS) -> str:
    """Fetch and extract readable text from a URL. Returns '' on any error or unsupported type."""
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        return ""
    if url.lower().split("?")[0].endswith(_SKIP_EXTENSIONS):
        return ""

    try:
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; AIResearchAgent/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=FETCH_TIMEOUT) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            if "text/html" not in ctype and "text/plain" not in ctype:
                return ""
            raw = resp.read(250_000).decode("utf-8", errors="ignore")
    except Exception:
        return ""

    text = ""
    if trafilatura is not None:
        text = (trafilatura.extract(raw, include_comments=False, include_tables=True) or "").strip()
    if not text:
        text = _extract_text_fallback(raw)

    return text[:max_chars].strip()


def _format_results(results: list[dict], fetch_pages: bool = True) -> tuple[str, int]:
    """Deduplicate URLs, optionally enrich top results with full page text, and format output."""
    seen_urls: set[str] = set()
    unique: list[dict] = []
    for r in results:
        url = (r.get("href") or "").strip()
        if not url or url in seen_urls:
            continue
        seen_urls.add(url)
        unique.append(r)

    fetch_limit = _max_fetch() if fetch_pages else 0
    urls_to_fetch = [(r.get("href") or "").strip() for r in unique[:fetch_limit]]

    page_texts: dict[str, str] = {}
    if urls_to_fetch:
        with ThreadPoolExecutor(max_workers=len(urls_to_fetch)) as pool:
            fetched = list(pool.map(fetch_page_content, urls_to_fetch))
        page_texts = dict(zip(urls_to_fetch, fetched))

    lines = []
    for i, r in enumerate(unique, 1):
        title = (r.get("title") or "").strip()
        url = (r.get("href") or "").strip()
        snippet = (r.get("body") or "").strip()[:SNIPPET_CHARS]
        body = page_texts.get(url) or snippet
        source_tag = "full_page" if page_texts.get(url) else "snippet"
        lines.append(f"[{i}] {title}\nURL: {url}\nSource type: {source_tag}\n{body}")

    return "\n\n".join(lines)[:RESULT_CHARS], len(unique)


def search_web(query: str, fetch_pages: bool = True) -> str:
    """Return numbered results (with full page text when available) or error text."""
    query = (query or "").strip()
    if not query:
        return "SEARCH_ERROR: empty query."

    results, last_err = None, None
    for attempt in range(2):
        try:
            results = DDGS().text(query, max_results=_max_results())
            break
        except Exception as exc:
            last_err = exc
            if attempt == 0:
                time.sleep(1)

    if results is None:
        return f"SEARCH_ERROR: search failed ({type(last_err).__name__})."
    if not results:
        return "NO_RESULTS: nothing found for this query."

    text, _ = _format_results(results, fetch_pages=fetch_pages)
    return text


def search_many(queries: list[str], fetch_pages: bool = True) -> str:
    """Run several searches in parallel and join the results."""
    clean_queries = [q.strip() for q in queries if q and q.strip()]
    if not clean_queries:
        return "SEARCH_ERROR: no valid queries provided."

    with ThreadPoolExecutor(max_workers=len(clean_queries)) as pool:
        texts = list(pool.map(lambda q: search_web(q, fetch_pages=fetch_pages), clean_queries))
    return "\n\n".join(f"Query: {q}\n{t}" for q, t in zip(clean_queries, texts))


if __name__ == "__main__":
    import sys

    q = " ".join(sys.argv[1:]) or "what is RAG"
    print(search_web(q))