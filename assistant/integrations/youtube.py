import re
import json
import urllib.request
import urllib.parse

from config import YOUTUBE_API_KEY

_YT_WATCH_RE = re.compile(r"youtube\.com/watch\?.*v=([A-Za-z0-9_-]{11})")
_YT_SHORT_RE = re.compile(r"youtu\.be/([A-Za-z0-9_-]{11})")


def is_youtube_url(url: str) -> bool:
    return bool(_YT_WATCH_RE.search(url) or _YT_SHORT_RE.search(url))


def extract_video_id(url: str) -> str | None:
    m = _YT_WATCH_RE.search(url) or _YT_SHORT_RE.search(url)
    return m.group(1) if m else None


def get_video_metadata(video_id: str) -> dict | None:
    """Fetch video title, channel, and description from YouTube Data API v3.

    Returns None if YOUTUBE_API_KEY is not set or request fails.
    """
    if not YOUTUBE_API_KEY:
        return None
    params = urllib.parse.urlencode({
        "part": "snippet,contentDetails",
        "id": video_id,
        "key": YOUTUBE_API_KEY,
    })
    url = f"https://www.googleapis.com/youtube/v3/videos?{params}"
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            data = json.loads(resp.read().decode())
        items = data.get("items", [])
        if not items:
            return None
        snippet = items[0].get("snippet", {})
        content_details = items[0].get("contentDetails", {})
        duration = _parse_duration(content_details.get("duration", ""))
        return {
            "title": snippet.get("title", ""),
            "channel": snippet.get("channelTitle", ""),
            "description": snippet.get("description", "")[:500],
            "duration": duration,
        }
    except Exception:
        return None


def _parse_duration(iso: str) -> str:
    """Convert ISO 8601 duration (PT4M13S) to human-readable (4m 13s)."""
    if not iso:
        return ""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return iso
    h, mins, s = m.group(1), m.group(2), m.group(3)
    parts = []
    if h:
        parts.append(f"{h}h")
    if mins:
        parts.append(f"{mins}m")
    if s:
        parts.append(f"{s}s")
    return " ".join(parts)
