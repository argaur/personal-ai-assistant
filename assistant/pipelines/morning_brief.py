from datetime import datetime, timezone

from integrations import gws, notion, telegram, github, tavily
from integrations.gws import GWS_AUTH_EXPIRED
from integrations.state import load_state
from config import ANTHROPIC_API_KEY, CLAUDE_MODEL
from pipelines import hunt_pipeline, feature_tip
import anthropic


def _fmt_ts(iso: str | None) -> str:
    """Format an ISO timestamp as 'today HH:MM UTC' or 'DD MMM HH:MM UTC'."""
    if not iso:
        return "never"
    try:
        dt = datetime.fromisoformat(iso).replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if dt.date() == now.date():
            return f"today {dt.strftime('%H:%M')} UTC"
        return dt.strftime("%d %b %H:%M UTC")
    except ValueError:
        return iso


def run() -> None:
    today = datetime.now(timezone.utc).strftime("%a %d %b")
    sections: list[str] = []
    _focus_cal = ""
    _focus_tasks: list[dict] = []
    _prs: list[dict] = []

    # Calendar (reused for Today's Focus)
    try:
        _focus_cal = gws.cal_today()
        sections.append(f"CALENDAR\n{_focus_cal or 'No events today.'}")
    except Exception as e:
        if GWS_AUTH_EXPIRED in str(e):
            sections.append("CALENDAR\n⚠ GWS token expired — run #reauth")
        else:
            sections.append(f"CALENDAR\nUnavailable ({e})")

    # Today's Focus — Claude reads calendar + tasks to suggest priorities
    try:
        _all_tasks = notion.get_open_tasks()
        _focus_tasks = _all_tasks[:10]
    except Exception:
        _all_tasks = []

    if _focus_cal or _focus_tasks:
        try:
            _aclient = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
            task_text = "\n".join(
                f"- [{t['project']}] {t['task']}" for t in _focus_tasks
            ) or "No open tasks."
            _focus_prompt = (
                f"Calendar today:\n{_focus_cal or 'No events.'}\n\n"
                f"Open tasks:\n{task_text}\n\n"
                "Given this person's calendar and tasks, suggest 2-3 specific priorities "
                "for today in plain bullet points. Be direct and concrete. Max 60 words total."
            )
            _focus_resp = _aclient.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=120,
                messages=[{"role": "user", "content": _focus_prompt}],
            )
            focus_text = _focus_resp.content[0].text.strip()
            sections.append(f"TODAY'S FOCUS\n{focus_text}")
        except Exception:
            sections.append("TODAY'S FOCUS\n⚠ Unavailable")

    # Open project tasks (Notion Tasks DB) — reuse already-fetched list
    try:
        open_tasks = _all_tasks[:5]
        if open_tasks:
            task_lines = ["OPEN TASKS"]
            grouped: dict[str, list] = {}
            for t in open_tasks:
                grouped.setdefault(t["project"], []).append(t["task"])
            for proj, items in grouped.items():
                task_lines.append(f"[{proj}]")
                for item in items:
                    task_lines.append(f"  • {item}")
            sections.append("\n".join(task_lines))
    except Exception as e:
        sections.append(f"OPEN TASKS\nUnavailable ({e})")

    # Recently modified Drive files
    try:
        drive_files = gws.drive_recent(max_results=3)
        if drive_files:
            drive_lines = ["RECENT FILES"]
            for f in drive_files:
                name = f.get("name", "")
                url = f.get("url", "")
                modified = f.get("modifiedTime", "")[:10]
                line = f"• {name}" + (f" ({modified})" if modified else "")
                if url:
                    line += f"\n  {url}"
                drive_lines.append(line)
            sections.append("\n".join(drive_lines))
    except Exception as e:
        if GWS_AUTH_EXPIRED in str(e):
            sections.append("RECENT FILES\n⚠ GWS token expired — run #reauth")
        else:
            sections.append(f"RECENT FILES\nUnavailable ({e})")

    # Google Tasks (overdue + today)
    try:
        gtasks = gws.google_tasks()
        today_str = datetime.now(timezone.utc).date().isoformat()
        due_today = [
            t for t in gtasks
            if t.get("status") != "completed" and (
                not t.get("due") or t["due"][:10] <= today_str
            )
        ]
        if due_today:
            gt_lines = ["GOOGLE TASKS"]
            for t in due_today[:5]:
                due_note = f" (due {t['due'][:10]})" if t.get("due") and t["due"][:10] < today_str else ""
                gt_lines.append(f"• {t.get('title', '?')}{due_note}")
            sections.append("\n".join(gt_lines))
    except Exception as e:
        if GWS_AUTH_EXPIRED in str(e):
            sections.append("GOOGLE TASKS\n⚠ GWS token expired — run #reauth")
        else:
            sections.append(f"GOOGLE TASKS\nUnavailable ({e})")

    # GitHub — open PRs + recent commits
    try:
        _prs = github.get_open_prs()
        _commits = github.get_recent_commits(days=1)
        if _prs or _commits:
            gh_lines = ["GITHUB"]
            if _prs:
                gh_lines.append(f"Open PRs ({len(_prs)}):")
                for pr in _prs[:3]:
                    gh_lines.append(f"  • {pr['title']} ({pr['repo']})")
            if _commits:
                gh_lines.append("Commits (24h):")
                for c in _commits[:3]:
                    gh_lines.append(f"  • {c['message']} ({c['repo']})")
            sections.append("\n".join(gh_lines))
    except Exception as e:
        sections.append(f"GITHUB\nUnavailable ({e})")

    # Job Hunt pipeline
    try:
        active_apps = notion.get_active_applications()
        strategy_text = hunt_pipeline.get_strategy_text()
        hunt_priorities = hunt_pipeline.get_priorities(strategy_text)

        jh_lines = ["JOB HUNT"]
        if active_apps:
            by_status: dict[str, list[str]] = {}
            for a in active_apps:
                by_status.setdefault(a["status"], []).append(a["name"])
            for status, names in by_status.items():
                jh_lines.append(f"{status}: {', '.join(names)}")
        else:
            jh_lines.append("No active applications — run #hunt to get started")

        jh_lines.append("")
        jh_lines.append("Today's priorities:")
        for line in hunt_priorities.splitlines():
            if line.strip():
                jh_lines.append(f"  {line.strip()}")

        sections.append("\n".join(jh_lines))
    except Exception as e:
        sections.append(f"JOB HUNT\nUnavailable ({e})")

    # News (Tavily)
    try:
        news = tavily.search("product management AI tech news today", max_results=3)
        if news:
            news_lines = ["NEWS"]
            for item in news:
                title = item.get("title", "")
                url = item.get("url", "")
                content = item.get("content", "")
                short = content[:80] + "…" if len(content) > 80 else content
                news_lines.append(f"• {title} — {short}\n  {url}")
            sections.append("\n".join(news_lines))
    except Exception as e:
        sections.append(f"NEWS\nUnavailable ({e})")

    # Context (Memory OS Layer 1)
    try:
        from datetime import date
        from integrations.state import get_memory_context
        mem = get_memory_context()
        ctx_lines = ["CONTEXT"]
        top_cmds = mem.get("top_commands", [])
        if top_cmds:
            ctx_lines.append("• Top commands: " + ", ".join(f"{t} ({c}x)" for t, c in top_cmds))
        last_app = mem.get("last_application")
        if last_app:
            try:
                app_dt = datetime.fromisoformat(last_app["at"]).date()
                days_ago = (date.today() - app_dt).days
                ctx_lines.append(
                    f"• Last application: {last_app['company']} — {last_app['role']} ({days_ago}d ago)"
                )
            except Exception:
                ctx_lines.append(f"• Last application: {last_app.get('company', '?')}")
        recent = mem.get("recent_topics", [])
        if recent:
            ctx_lines.append("• Recent topics: " + ", ".join(recent[:3]))
        if len(ctx_lines) > 1:
            sections.append("\n".join(ctx_lines))
    except Exception:
        pass

    # Feature of the Day
    try:
        from integrations.state import get_memory_context
        _mem = get_memory_context()
        _used = {t: c for t, c in _mem.get("top_commands", [])}
        _tip = feature_tip.generate(
            used_counts=_used,
            recent_topics=_mem.get("recent_topics", []),
            last_application=_mem.get("last_application"),
        )
        sections.append(f"FEATURE OF THE DAY\n{_tip}")
    except Exception:
        pass

    # Pipeline stats
    state = load_state()
    try:
        ideas_this_week = notion.get_ideas_count_since(days=7)
    except Exception:
        ideas_this_week = "?"

    pipeline_lines = [
        "PIPELINE",
        f"• Last newsletter read: {_fmt_ts(state.get('last_newsletter_read'))}",
        f"• Last idea mine: {_fmt_ts(state.get('last_obsidian_scan'))}",
        f"• Ideas this week: {ideas_this_week}",
        f"• Memory digest: {_fmt_ts(state.get('last_memory_digest'))}",
    ]
    sections.append("\n".join(pipeline_lines))

    # Build summary header with counts
    try:
        _cal_count = len([l for l in (_focus_cal or "").split("\n") if l.strip() and not l.strip().startswith("Today") and not l.strip().startswith("No event")])
        _task_count = len(_focus_tasks)
        _pr_count = len(_prs)
        summary_parts = []
        if _cal_count:
            summary_parts.append(f"{_cal_count} meeting{'s' if _cal_count != 1 else ''}")
        if _task_count:
            summary_parts.append(f"{_task_count} task{'s' if _task_count != 1 else ''}")
        if _pr_count:
            summary_parts.append(f"{_pr_count} open PR{'s' if _pr_count != 1 else ''}")
        summary = " · ".join(summary_parts)
        header = f"MORNING BRIEF — {today}" + (f"\n{summary}" if summary else "")
    except Exception:
        header = f"MORNING BRIEF — {today}"

    message = header + "\n\n" + "\n\n".join(sections)
    telegram.send_long_sync(message)
    print("Morning brief sent.")
