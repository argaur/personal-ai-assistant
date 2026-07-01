"""SQLite-backed RSS Suggestions store.

Replaces the Notion RSS Suggestions DB for bot-generated, ephemeral data.
The Notion functions in notion.py remain but are no longer called by rss_feed.py.

Schema:
  rss_suggestions(id, title, url UNIQUE, source_page_id, summary, score, date, read)

DB file: {project_root}/data/suggestions.db  — auto-created on first use.
Dedup window: 90 days (articles older than that can resurface).
"""
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

_DB_PATH = Path(__file__).parent.parent / "data" / "suggestions.db"

_DDL = """
CREATE TABLE IF NOT EXISTS rss_suggestions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    title           TEXT    NOT NULL,
    url             TEXT    NOT NULL UNIQUE,
    source_page_id  TEXT,
    summary         TEXT,
    score           INTEGER DEFAULT 0,
    date            TEXT    NOT NULL,
    read            INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_rss_date ON rss_suggestions(date);
"""


def _connect() -> sqlite3.Connection:
    _DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(_DB_PATH, check_same_thread=False)


def init() -> None:
    """Create the table and index if they don't exist yet."""
    with _connect() as db:
        db.executescript(_DDL)


def save_suggestion(
    title: str,
    url: str,
    source_page_id: str,
    summary: str,
    score: int,
) -> None:
    """Insert a row. Silently ignores duplicate URLs (INSERT OR IGNORE)."""
    today = datetime.now(timezone.utc).date().isoformat()
    with _connect() as db:
        db.execute(
            "INSERT OR IGNORE INTO rss_suggestions "
            "(title, url, source_page_id, summary, score, date) VALUES (?,?,?,?,?,?)",
            (title[:255], url, source_page_id or "", summary[:2000], score, today),
        )


def get_suggestion_urls(days: int = 90) -> set[str]:
    """Return all suggestion URLs saved within the last `days` days (dedup set)."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
    with _connect() as db:
        rows = db.execute(
            "SELECT url FROM rss_suggestions WHERE date >= ?", (cutoff,)
        ).fetchall()
    return {row[0] for row in rows}


def prune_old(days: int = 90) -> int:
    """Delete rows older than `days` days. Returns row count deleted."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).date().isoformat()
    with _connect() as db:
        cursor = db.execute("DELETE FROM rss_suggestions WHERE date < ?", (cutoff,))
        return cursor.rowcount


def get_recent(limit: int = 20) -> list[dict]:
    """Return the most recent N suggestions, newest first. Useful for inspection."""
    with _connect() as db:
        rows = db.execute(
            "SELECT title, url, score, date FROM rss_suggestions "
            "ORDER BY date DESC, score DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [{"title": r[0], "url": r[1], "score": r[2], "date": r[3]} for r in rows]
