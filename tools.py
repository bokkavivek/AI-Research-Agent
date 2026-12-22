"""Live web search tool powered by Tavily Search API."""
import os
import sys

from dotenv import load_dotenv
from tavily import TavilyClient

load_dotenv()


def _get_tavily_client() -> TavilyClient:
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key or api_key.startswith("tvly-your_"):
        raise RuntimeError("TAVILY_API_KEY is missing in .env.")
    return TavilyClient(api_key=api_key)


def search_many(queries: list[str]) -> str:
    """Run multiple Tavily searches and return deduplicated formatted results."""
    try:
        max_results = int(os.getenv("MAX_SEARCH_RESULTS", "5"))
    except ValueError:
        max_results = 5
    max_results = max(1, min(max_results, 10))

    try:
        client = _get_tavily_client()
    except Exception as exc:
        return f"SEARCH_ERROR: {exc}"

    seen_urls: set[str] = set()
    blocks: list[str] = []

    for q in queries:
        q = (q or "").strip()
        if not q:
            continue
        try:
            response = client.search(
                query=q,
                search_depth="basic",
                max_results=max_results,
            )
        except Exception as exc:
            blocks.append(f"SEARCH_ERROR: {exc}")
            continue

        for item in response.get("results", []):
            url = (item.get("url") or "").strip()
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)

            title = (item.get("title") or "Untitled").strip()
            content = (item.get("content") or "").strip()
            published = (item.get("published_date") or "date not stated").strip()

            blocks.append(
                f"Title: {title}\n"
                f"URL: {url}\n"
                f"Date: {published}\n"
                f"Content: {content}\n"
            )

    if not blocks:
        return "NO_RESULTS"
    return "\n---\n".join(blocks)


if __name__ == "__main__":
    query = " ".join(sys.argv[1:]) or "Impact of AI on healthcare 2026"
    print(search_many([query]))