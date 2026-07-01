from __future__ import annotations

import html
import re
from datetime import date
from pathlib import Path

import anthropic

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

_CONTEXT_DIR = Path(__file__).parent.parent / "context"
_APPLICATIONS_DIR = Path(__file__).parent.parent / "applications"
_STRATEGY_FILE = _CONTEXT_DIR / "job_hunt_strategy.md"

_PRIORITIES_SYSTEM = (
    "You are a job search coach. Given a strategy framework and recent application history, "
    "generate exactly 3 specific action bullets for today. "
    "Be concrete — name companies when known, suggest the exact next step. "
    "No preamble, no headers. Start directly with bullet 1."
)


def get_strategy_text() -> str:
    if not _STRATEGY_FILE.exists():
        return "(Strategy file not found — create context/job_hunt_strategy.md)"
    return _STRATEGY_FILE.read_text(encoding="utf-8")


def _parse_applications() -> list[dict]:
    """Scan applications/ dir, parse filenames, dedup by company. Returns up to 10."""
    if not _APPLICATIONS_DIR.exists():
        return []

    files = sorted(
        _APPLICATIONS_DIR.glob("*.md"),
        key=lambda f: f.stat().st_mtime,
        reverse=True,
    )
    seen: set[str] = set()
    results = []

    for f in files:
        # filename: {date}_{company}_{role}_{doc_type}.md  (company/role may have underscores)
        parts = f.stem.split("_", 3)
        if len(parts) < 4:
            continue
        app_date, company, role, doc_type = parts
        key = company.lower()
        if key in seen:
            continue
        seen.add(key)
        results.append({
            "date": app_date,
            "company": company.replace("-", " ").title(),
            "role": role.replace("-", " ").replace("_", " ").title(),
            "doc_type": doc_type,
        })
        if len(results) >= 10:
            break

    return results


def _build_apps_summary(apps: list[dict]) -> str:
    if not apps:
        return "No applications on file yet."
    lines = [
        f"- {a['date']} | {a['company']} | {a['role']} | {a['doc_type']}"
        for a in apps
    ]
    return "\n".join(lines)


def get_priorities(strategy_text: str) -> str:
    """Call Haiku to generate 3 personalized action bullets for today."""
    apps = _parse_applications()
    apps_summary = _build_apps_summary(apps)
    strategy_condensed = strategy_text[:1500]

    user_prompt = (
        f"STRATEGY FRAMEWORK:\n{strategy_condensed}\n\n"
        f"RECENT APPLICATIONS (unique companies, most recent first):\n{apps_summary}\n\n"
        f"Today is {date.today().isoformat()}. "
        "Give me 3 specific action bullets for today's job hunt."
    )

    response = _client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=200,
        system=_PRIORITIES_SYSTEM,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return response.content[0].text.strip()


def format_strategy_html(strategy_text: str) -> str:
    """Convert strategy markdown to Telegram-safe HTML."""
    lines = strategy_text.splitlines()
    out = []
    for line in lines:
        if line.startswith("## "):
            out.append(f"\n<b>{html.escape(line[3:].strip())}</b>")
        elif line.startswith("# "):
            continue  # skip top-level title — handler sets its own header
        else:
            escaped = html.escape(line)
            escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
            out.append(escaped)
    return "\n".join(out).strip()
