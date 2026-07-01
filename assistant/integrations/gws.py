import json
import subprocess
import sys
from pathlib import Path

from config import GWS_CLI_PATH, GWS_PYTHON

_CLI = str(Path(GWS_CLI_PATH) / "cli.py")
_PYTHON = GWS_PYTHON

GWS_AUTH_EXPIRED = "__GWS_AUTH_EXPIRED__"
_AUTH_KEYWORDS = (
    "invalid_grant", "Token has been expired", "token has been expired",
    "credentials", "unauthorized", "401",
)


def _run(*args: str, timeout: int = 60) -> str:
    result = subprocess.run(
        [_PYTHON, _CLI, *args],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if result.returncode != 0:
        stderr = result.stderr.strip() or "GWS CLI error"
        if any(k in stderr for k in _AUTH_KEYWORDS):
            raise RuntimeError(GWS_AUTH_EXPIRED)
        raise RuntimeError(stderr)
    return result.stdout.strip()


def cal_today() -> str:
    return _run("cal", "today")


def cal_upcoming(days: int = 7) -> str:
    return _run("cal", "upcoming", "--days", str(days))


def google_tasks(max_results: int = 10) -> list[dict]:
    """Return overdue and today's tasks from the default Google Tasks list.

    Returns a list of dicts with keys: title, due, status.
    Returns [] if the GWS CLI doesn't support the tasks command yet.
    """
    try:
        raw = _run("tasks", "list", "--json-out", f"--max-results={max_results}")
        json_start = raw.find("[")
        if json_start == -1:
            return []
        return json.loads(raw[json_start:])
    except RuntimeError as e:
        if GWS_AUTH_EXPIRED in str(e):
            raise
        return []  # tasks command not yet in GWS CLI — graceful fallback


def google_tasks_create(title: str, due_iso: str | None = None, notes: str | None = None) -> dict | None:
    """Create a task in Google Tasks. Returns result dict or None on failure."""
    try:
        args = ["tasks", "create", "--title", title, "--json-out"]
        if due_iso:
            args += ["--due", due_iso]
        if notes:
            args += ["--notes", notes]
        raw = _run(*args)
        json_start = raw.find("{")
        if json_start == -1:
            return None
        return json.loads(raw[json_start:])
    except (RuntimeError, json.JSONDecodeError, ValueError) as e:
        if isinstance(e, RuntimeError) and GWS_AUTH_EXPIRED in str(e):
            raise
        return None


def drive_search(query: str, max_results: int = 5) -> list[dict]:
    """Search Google Drive files by name. Returns list of {name, url, mimeType, modifiedTime}."""
    try:
        raw = _run("drive", "search", "--query", query, "--max", str(max_results), "--json-out")
        json_start = raw.find("[")
        if json_start == -1:
            return []
        return json.loads(raw[json_start:])
    except RuntimeError as e:
        if GWS_AUTH_EXPIRED in str(e):
            raise
        return []


def drive_recent(max_results: int = 5) -> list[dict]:
    """Return files modified in the last 24 hours. Returns list of {name, url, mimeType, modifiedTime}."""
    try:
        raw = _run("drive", "recent", "--max", str(max_results), "--json-out")
        json_start = raw.find("[")
        if json_start == -1:
            return []
        return json.loads(raw[json_start:])
    except RuntimeError as e:
        if GWS_AUTH_EXPIRED in str(e):
            raise
        return []


def contacts_lookup(email: str) -> dict:
    """Look up a contact by email. Returns {name, org, title} or {} if not found."""
    try:
        raw = _run("contacts", "lookup", "--email", email, "--json-out")
        json_start = raw.find("{")
        if json_start == -1:
            return {}
        return json.loads(raw[json_start:])
    except RuntimeError as e:
        if GWS_AUTH_EXPIRED in str(e):
            raise
        return {}


def gmail_digest(days: int = 1) -> list[dict]:
    """Return relevance-filtered newsletter digest as a list of dicts."""
    raw = _run("gmail", "digest", "--days", str(days), "--json-out", timeout=120)
    # Strip progress lines — JSON starts at first '['
    json_start = raw.find("[")
    if json_start == -1:
        return []
    return json.loads(raw[json_start:])
