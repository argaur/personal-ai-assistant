import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from filelock import FileLock

_STATE_FILE = Path(__file__).parent.parent / "state.json"
_LOCK_FILE = _STATE_FILE.with_suffix(".lock")
_WINDOW_DAYS = 7
_TOPIC_BUFFER = 5


# ── Low-level helpers ─────────────────────────────────────────────────────────

def load_state() -> dict:
    with FileLock(_LOCK_FILE):
        if not _STATE_FILE.exists():
            return {}
        return json.loads(_STATE_FILE.read_text(encoding="utf-8"))


def _update(fn: Callable[[dict], None]) -> None:
    """Load state.json, apply fn(data), save atomically under lock."""
    with FileLock(_LOCK_FILE):
        data: dict = {}
        if _STATE_FILE.exists():
            data = json.loads(_STATE_FILE.read_text(encoding="utf-8"))
        fn(data)
        tmp = _STATE_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, _STATE_FILE)


def update_state(**patch) -> None:
    _update(lambda data: data.update(patch))


# ── Memory OS — tracking ──────────────────────────────────────────────────────

def track_command(trigger: str) -> None:
    """Bump usage counter + last_seen for trigger. Resets after a 7-day window."""
    now = datetime.now(timezone.utc).isoformat()

    def _apply(data: dict) -> None:
        usage = data.setdefault("usage", {})
        counts: dict = usage.setdefault("counts", {})
        last_seen: dict = usage.setdefault("last_seen", {})
        # Rotate window after 7 days
        try:
            ws = datetime.fromisoformat(usage.get("window_start", now))
            if ws.tzinfo is None:
                ws = ws.replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            ws = datetime.now(timezone.utc)
        if (datetime.now(timezone.utc) - ws) >= timedelta(days=_WINDOW_DAYS):
            counts.clear()
            usage["window_start"] = now
        counts[trigger] = counts.get(trigger, 0) + 1
        last_seen[trigger] = now

    _update(_apply)


def push_topic(text: str) -> None:
    """Extract first 2 meaningful words from text and prepend to recent_topics ring buffer."""
    words = [w.strip("#@.,!?:") for w in text.split()[:6] if len(w.strip("#@.,!?:")) > 2]
    topic = " ".join(words[:2]) if words else text[:20].strip()
    if not topic:
        return

    def _apply(data: dict) -> None:
        ctx = data.setdefault("context", {})
        topics: list = [t for t in ctx.get("recent_topics", []) if t.lower() != topic.lower()]
        topics.insert(0, topic)
        ctx["recent_topics"] = topics[:_TOPIC_BUFFER]

    _update(_apply)


def track_application(company: str, role: str) -> None:
    """Write last_application into context."""
    now = datetime.now(timezone.utc).isoformat()

    def _apply(data: dict) -> None:
        data.setdefault("context", {})["last_application"] = {
            "company": company,
            "role": role,
            "at": now,
        }

    _update(_apply)


# ── Memory OS — reading ───────────────────────────────────────────────────────

def get_top_commands(n: int = 3) -> list[tuple[str, int]]:
    """Return the top N (trigger, count) pairs from the current 7-day window."""
    counts: dict = load_state().get("usage", {}).get("counts", {})
    return sorted(counts.items(), key=lambda x: x[1], reverse=True)[:n]


def get_memory_context() -> dict:
    """Return a structured snapshot of usage + context for prompts and briefs."""
    state = load_state()
    ctx = state.get("context", {})
    return {
        "top_commands": get_top_commands(3),
        "recent_topics": ctx.get("recent_topics", []),
        "last_application": ctx.get("last_application"),
        "active_projects": ctx.get("active_projects", []),
    }
