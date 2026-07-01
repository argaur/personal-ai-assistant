import json
import urllib.request
import urllib.parse
from datetime import datetime, timezone, timedelta

from config import GITHUB_TOKEN, GITHUB_USERNAME

_API = "https://api.github.com"


def _headers() -> dict:
    h = {"Accept": "application/vnd.github.v3+json"}
    if GITHUB_TOKEN:
        h["Authorization"] = f"token {GITHUB_TOKEN}"
    return h


def _get(path: str) -> dict | list:
    req = urllib.request.Request(f"{_API}{path}", headers=_headers())
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode())


def get_open_prs(username: str = "") -> list[dict]:
    """Return open PRs authored by username across all repos."""
    if not GITHUB_TOKEN:
        return []
    user = username or GITHUB_USERNAME
    if not user:
        return []
    query = urllib.parse.quote(f"type:pr state:open author:{user}")
    data = _get(f"/search/issues?q={query}&per_page=10")
    items = data.get("items", []) if isinstance(data, dict) else []
    return [
        {
            "title": i.get("title", ""),
            "repo": i.get("repository_url", "").split("/repos/")[-1],
            "url": i.get("html_url", ""),
            "created_at": i.get("created_at", "")[:10],
        }
        for i in items
    ]


def get_recent_commits(username: str = "", days: int = 1) -> list[dict]:
    """Return commits authored by username in the last N days."""
    if not GITHUB_TOKEN:
        return []
    user = username or GITHUB_USERNAME
    if not user:
        return []
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    query = urllib.parse.quote(f"author:{user} committer-date:>={since}")
    try:
        data = _get(f"/search/commits?q={query}&per_page=10")
        items = data.get("items", []) if isinstance(data, dict) else []
        return [
            {
                "message": i.get("commit", {}).get("message", "").split("\n")[0],
                "repo": i.get("repository", {}).get("full_name", ""),
                "url": i.get("html_url", ""),
            }
            for i in items
        ]
    except Exception:
        return []
