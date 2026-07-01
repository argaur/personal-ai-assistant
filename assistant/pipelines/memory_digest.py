import hashlib
import logging
from datetime import datetime, timezone, date

from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from integrations import obsidian, state, notion

logger = logging.getLogger(__name__)

_AI_MEMORY = "AI Memory"
_client: "anthropic.Anthropic | None" = None


def _get_client() -> "anthropic.Anthropic":
    global _client
    if _client is None:
        import anthropic as _anthropic
        _client = _anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    return _client


def _check_raw_freshness() -> None:
    """Log a warning if raw sync timestamp is missing or older than 36h."""
    content = obsidian.read(f"{_AI_MEMORY}/raw/.sync-timestamp")
    if not content:
        logger.warning("AI Memory raw/.sync-timestamp not found — Windows hook may not be running")
        return
    try:
        last_sync = datetime.fromisoformat(content.strip())
        if last_sync.tzinfo is None:
            last_sync = last_sync.replace(tzinfo=timezone.utc)
        age_h = (datetime.now(timezone.utc) - last_sync).total_seconds() / 3600
        if age_h > 36:
            logger.warning("AI Memory raw files stale: last sync %.0fh ago", age_h)
    except (ValueError, AttributeError):
        logger.warning("AI Memory raw/.sync-timestamp has invalid format")


def _write_episodic_entry(today: str) -> None:
    """Haiku-synthesize today's activity and append a dated block to episodic.md."""
    mem_ctx = state.get_memory_context()
    top_cmds = [f"{t} ({c}x)" for t, c in mem_ctx.get("top_commands", [])]
    recent_topics = mem_ctx.get("recent_topics", [])
    last_app = mem_ctx.get("last_application")
    active_projects = mem_ctx.get("active_projects", [])

    try:
        open_task_count = len(notion.get_open_tasks())
    except Exception:
        open_task_count = "?"

    try:
        active_apps = notion.get_active_applications()
        app_summary = ", ".join(a["name"] for a in active_apps[:3]) if active_apps else "None"
    except Exception:
        app_summary = "Unavailable"

    prompt = (
        f"Write a memory digest entry for {today}.\n\n"
        f"Top commands (7-day): {', '.join(top_cmds) or 'none'}\n"
        f"Recent topics: {', '.join(recent_topics) or 'none'}\n"
        f"Active projects: {', '.join(str(p) for p in active_projects) or 'none'}\n"
        f"Open tasks: {open_task_count}\n"
        f"Active job applications: {app_summary}\n"
        f"Last application: {last_app}\n\n"
        f"Output exactly this format (one line per field, ≤100 words total):\n"
        f"## {today} (memory-digest)\n"
        f"**Source:** telegram-bot, claude-code\n"
        f"**Active:** [job hunt status + top projects]\n"
        f"**Today:** [commands used + key topics]\n"
        f"**Carry forward:** [anything worth cross-interface context]"
    )

    resp = _get_client().messages.create(
        model=CLAUDE_MODEL,
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}],
    )
    entry = resp.content[0].text.strip()

    existing = obsidian.read(f"{_AI_MEMORY}/episodic.md")
    separator = "\n" if existing and not existing.endswith("\n") else ""
    obsidian.write(f"{_AI_MEMORY}/episodic.md", existing + separator + "\n" + entry + "\n")
    logger.info("Episodic entry written for %s", today)


def _write_state_snapshot() -> None:
    """Overwrite state-snapshot.md with current L2 state."""
    s = state.load_state()
    mem_ctx = state.get_memory_context()
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    try:
        active_apps = notion.get_active_applications()
        by_status: dict = {}
        for a in active_apps:
            by_status.setdefault(a["status"], []).append(a["name"])
        app_lines = "\n".join(
            f"- {status}: {', '.join(names)}" for status, names in by_status.items()
        ) or "- None"
    except Exception:
        app_lines = "- Unavailable"

    try:
        task_count = len(notion.get_open_tasks())
    except Exception:
        task_count = "?"

    active_projects = mem_ctx.get("active_projects", [])
    proj_lines = "\n".join(f"- {p}" for p in active_projects) or "- None"

    def _fmt(ts: str | None) -> str:
        if not ts:
            return "never"
        try:
            dt = datetime.fromisoformat(ts).astimezone(timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%M UTC")
        except Exception:
            return str(ts)

    content = (
        f"# State Snapshot\n"
        f"_Last updated: {now_utc}_\n\n"
        f"## Job Hunt\n{app_lines}\n\n"
        f"## Active Projects\n{proj_lines}\n\n"
        f"## Open Tasks\n- Count: {task_count}\n\n"
        f"## Cron Health\n"
        f"- Last newsletter: {_fmt(s.get('last_newsletter_read'))}\n"
        f"- Last RSS: {_fmt(s.get('last_rss_run'))}\n"
        f"- Last memory digest: {_fmt(s.get('last_memory_digest'))}\n"
    )
    obsidian.write(f"{_AI_MEMORY}/state-snapshot.md", content)
    logger.info("State snapshot written")


def _maybe_refresh_profile() -> None:
    """Re-synthesize profile.md if raw source files have changed since last synthesis."""
    raw_global = obsidian.read(f"{_AI_MEMORY}/raw/global-CLAUDE.md")
    if not raw_global:
        logger.warning("raw/global-CLAUDE.md not found — skipping profile refresh")
        return

    raw_feedback = obsidian.read(f"{_AI_MEMORY}/raw/memory/feedback.md")
    raw_user = obsidian.read(f"{_AI_MEMORY}/raw/memory/user_role.md")

    source_hash = hashlib.md5((raw_global + raw_feedback + raw_user).encode()).hexdigest()
    s = state.load_state()
    if source_hash == s.get("profile_source_hash"):
        logger.info("Profile source unchanged — skipping synthesis")
        return

    today = date.today().isoformat()
    resp = _get_client().messages.create(
        model=CLAUDE_MODEL,
        max_tokens=400,
        messages=[{
            "role": "user",
            "content": (
                f"Synthesize a concise AI profile from these source files.\n\n"
                f"CLAUDE.md (first 2000 chars):\n{raw_global[:2000]}\n\n"
                f"Feedback memory:\n{raw_feedback[:600]}\n\n"
                f"User memory:\n{raw_user[:600]}\n\n"
                f"Output exactly:\n"
                f"# AI Profile\n"
                f"_Last synthesized: {today} by memory-digest_\n\n"
                f"## Identity\n[role, location, stack — 2-3 lines]\n\n"
                f"## How to work with me\n[top 5 behavioral rules as bullets]\n\n"
                f"## Writing voice\n[2-3 lines]\n\n"
                f"## Forbidden patterns\n[top 5 as bullets]\n\n"
                "Total ≤200 words."
            ),
        }],
    )
    profile = resp.content[0].text.strip()
    obsidian.write(f"{_AI_MEMORY}/profile.md", profile)
    state.update_state(profile_source_hash=source_hash, last_profile_refresh=today)
    logger.info("Profile refreshed")


def run() -> None:
    """Entry point for --mode memory-digest."""
    today = date.today().isoformat()
    s = state.load_state()
    if s.get("last_memory_digest", "").startswith(today):
        logger.info("Memory digest already ran today — skipping")
        return

    logger.info("Starting memory digest")
    _check_raw_freshness()
    _write_episodic_entry(today)
    _write_state_snapshot()
    _maybe_refresh_profile()
    state.update_state(last_memory_digest=datetime.now(timezone.utc).isoformat())
    logger.info("Memory digest complete")
