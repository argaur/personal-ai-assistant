import re
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

_CUTOFF_HOURS = 24
_REDDIT_UA = "telegram-bot/1.0"
_NITTER_HOST = "https://nitter.net"
_FEED_MIME_TYPES = ("application/rss+xml", "application/atom+xml", "application/feed+json")
_FALLBACK_FEED_PATHS = ["/feed", "/rss", "/rss.xml", "/atom.xml", "/feed.xml", "/feeds/posts/default"]


def _cutoff_dt() -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=_CUTOFF_HOURS)


def _struct_to_dt(t: time.struct_time | None) -> datetime | None:
    if t is None:
        return None
    return datetime(*t[:6], tzinfo=timezone.utc)


def discover_feed_url(website_url: str) -> str | None:
    """Try to auto-discover an RSS/Atom feed URL from a website homepage.

    Strategy:
    1. Parse <link rel="alternate" type="application/rss+xml|atom+xml"> from page HTML.
    2. Try common fallback paths (/feed, /rss.xml, etc.) via feedparser.
    Returns the feed URL if found, None otherwise.
    """
    try:
        resp = requests.get(website_url, timeout=10, headers={"User-Agent": _REDDIT_UA})
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        for mime in _FEED_MIME_TYPES:
            tag = soup.find("link", rel="alternate", type=mime)
            if tag and tag.get("href"):
                return urljoin(website_url, tag["href"])
    except Exception:
        pass

    parsed = urlparse(website_url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    for path in _FALLBACK_FEED_PATHS:
        candidate = base + path
        try:
            result = feedparser.parse(candidate)
            if result.entries:
                return candidate
        except Exception:
            continue

    return None


def is_feed_url(url: str) -> bool:
    """Return True if the URL already points to a valid RSS/Atom feed."""
    try:
        result = feedparser.parse(url)
        return bool(result.entries) or (not result.bozo and result.feed.get("title"))
    except Exception:
        return False


def fetch_rss(feed_url: str) -> list[dict]:
    """Parse an RSS/Atom feed and return items published in the last 24h."""
    cutoff = _cutoff_dt()
    parsed = feedparser.parse(feed_url)
    items = []
    for entry in parsed.entries:
        pub = _struct_to_dt(getattr(entry, "published_parsed", None))
        if pub and pub < cutoff:
            continue
        url = entry.get("link", "")
        if not url:
            continue
        summary = entry.get("summary", "")
        if "<" in summary:
            summary = re.sub(r"<[^>]+>", " ", summary).strip()
        items.append({
            "title": entry.get("title", "").strip(),
            "url": url.strip(),
            "summary": summary[:500],
        })
    return items


def fetch_reddit(subreddit: str) -> list[dict]:
    """Fetch today's top posts from a subreddit using the public JSON API."""
    url = f"https://www.reddit.com/r/{subreddit}/top.json?t=day&limit=10"
    try:
        resp = requests.get(url, headers={"User-Agent": _REDDIT_UA}, timeout=15)
        resp.raise_for_status()
    except Exception:
        return []
    posts = resp.json().get("data", {}).get("children", [])
    items = []
    for post in posts:
        d = post.get("data", {})
        if d.get("is_self"):
            link = f"https://www.reddit.com{d.get('permalink', '')}"
        else:
            link = d.get("url", "")
        if not link:
            continue
        items.append({
            "title": d.get("title", "").strip(),
            "url": link.strip(),
            "summary": d.get("selftext", "")[:300].strip(),
        })
    return items


def fetch_nitter(twitter_username: str) -> list[dict]:
    """Fetch recent tweets via Nitter RSS (best-effort — returns [] on any failure)."""
    cutoff = _cutoff_dt()
    feed_url = f"{_NITTER_HOST}/{twitter_username}/rss"
    try:
        parsed = feedparser.parse(feed_url)
        if parsed.bozo and not parsed.entries:
            return []
        items = []
        for entry in parsed.entries:
            pub = _struct_to_dt(getattr(entry, "published_parsed", None))
            if pub and pub < cutoff:
                continue
            url = entry.get("link", "")
            if not url:
                continue
            items.append({
                "title": entry.get("title", "").strip(),
                "url": url.strip(),
                "summary": "",
            })
        return items
    except Exception:
        return []


def fetch_source(source: dict) -> list[dict]:
    """Dispatch to the right fetcher based on source['type'].

    source dict must have keys: type (str), url (str), name (str), page_id (str).
    Returns normalised items with source metadata added.
    """
    source_type = source["type"].lower()
    raw_url = source["url"]

    if source_type == "rss":
        items = fetch_rss(raw_url)
    elif source_type == "reddit":
        subreddit = raw_url.rstrip("/").split("/")[-1].removeprefix("r/")
        items = fetch_reddit(subreddit)
    elif source_type == "twitter":
        username = raw_url.rstrip("/").split("/")[-1].lstrip("@")
        items = fetch_nitter(username)
    else:
        items = []

    for item in items:
        item["source_name"] = source["name"]
        item["source_page_id"] = source["page_id"]

    return items
