import json
import urllib.request
import urllib.parse

from config import TAVILY_API_KEY

_API = "https://api.tavily.com/search"


def search(query: str, max_results: int = 3) -> list[dict]:
    """Search the web via Tavily. Returns list of {title, url, content}.

    Returns [] if TAVILY_API_KEY is not set or request fails.
    """
    if not TAVILY_API_KEY:
        return []
    payload = json.dumps({
        "api_key": TAVILY_API_KEY,
        "query": query,
        "max_results": max_results,
        "search_depth": "basic",
        "include_answer": False,
    }).encode()
    req = urllib.request.Request(
        _API,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        return [
            {
                "title": r.get("title", ""),
                "url": r.get("url", ""),
                "content": r.get("content", "")[:300],
            }
            for r in data.get("results", [])
        ]
    except Exception:
        return []
