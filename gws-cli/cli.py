import sys
import click
import json

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.stderr.reconfigure(encoding='utf-8', errors='replace')
from datetime import datetime, timedelta
from gws import gmail, calendar, drive, contacts
from gws.analyze import analyze_newsletters
from gws.obsidian import save_newsletter_insights
from gws.state import get_last_newsletter_run, set_last_newsletter_run


@click.group()
def cli():
    """GWS CLI — Gmail & Calendar from your terminal."""
    pass


# ── Gmail commands ──────────────────────────────────────────────────────────

@cli.group()
def gmail_cmd():
    """Gmail commands."""
    pass

gmail_cmd.name = "gmail"
cli.add_command(gmail_cmd, name="gmail")


@gmail_cmd.command("search")
@click.argument("query")
@click.option("--max", default=10, help="Max results (default 10)")
def gmail_search(query, max):
    """Search Gmail with a query string."""
    messages = gmail.list_messages(query=query, max_results=max)
    if not messages:
        click.echo("No messages found.")
        return
    for m in messages:
        full = gmail.get_message(m["id"])
        click.echo(f"[{full['date']}] {full['from']}")
        click.echo(f"  {full['subject']}")
        click.echo(f"  {full['snippet'][:120]}")
        click.echo()


@gmail_cmd.command("read")
@click.argument("message_id")
def gmail_read(message_id):
    """Read a full email by message ID."""
    msg = gmail.get_message(message_id)
    click.echo(f"Subject : {msg['subject']}")
    click.echo(f"From    : {msg['from']}")
    click.echo(f"Date    : {msg['date']}")
    click.echo("─" * 60)
    click.echo(msg["body"][:3000] or msg["snippet"])


@gmail_cmd.command("scan-newsletters")
@click.option("--days", default=1, help="Look back N days (default 1)")
@click.option("--max", default=20, help="Max emails to scan (default 20)")
@click.option("--json-out", is_flag=True, help="Output raw JSON")
def gmail_scan_newsletters(days, max, json_out):
    """Scan recent emails and list detected newsletters."""
    click.echo(f"Scanning last {days} day(s) for newsletters...")
    newsletters = gmail.scan_newsletters(days=days, max_results=max)

    if not newsletters:
        click.echo("No newsletters found.")
        return

    if json_out:
        click.echo(json.dumps(newsletters, indent=2))
        return

    click.echo(f"Found {len(newsletters)} newsletter(s):\n")
    for n in newsletters:
        click.echo(f"  [{n['date']}] {n['from']}")
        click.echo(f"  Subject: {n['subject']}")
        click.echo(f"  {n['snippet'][:120]}")
        click.echo()


@gmail_cmd.command("digest")
@click.option("--days", default=None, type=int, help="Look back N days (overrides auto last-run detection)")
@click.option("--max", "max_results", default=30, help="Max emails to scan (default 30)")
@click.option("--save", is_flag=True, help="Save results to Obsidian Knowledge Bank")
@click.option("--json-out", is_flag=True, help="Output raw JSON")
def gmail_digest(days, max_results, save, json_out):
    """Scan newsletters + run Claude relevance filter. Returns only what matters to you."""
    if days is None:
        last_run = get_last_newsletter_run()
        if last_run:
            delta = datetime.now() - last_run
            days = max(1, delta.days + 1)  # +1 to avoid missing emails on boundary
            click.echo(f"Last run: {last_run.strftime('%Y-%m-%d %H:%M')} — scanning last {days} day(s)...")
        else:
            days = 1
            click.echo("No previous run found — scanning last 1 day(s)...")
    else:
        click.echo(f"Scanning last {days} day(s) for newsletters...")
    newsletters = gmail.scan_newsletters(days=days, max_results=max_results)

    if not newsletters:
        click.echo("No newsletters found.")
        return

    click.echo(f"Found {len(newsletters)} newsletter(s). Running relevance analysis...")
    relevant = analyze_newsletters(newsletters, verbose=True)

    if not relevant:
        click.echo("Nothing relevant found after analysis.")
        return

    if json_out:
        click.echo(json.dumps(relevant, indent=2))
        return

    click.echo(f"\n{len(relevant)} relevant newsletter(s):\n")
    for r in relevant:
        click.echo(f"  [{r['relevance_score']}/10] {r['subject']}")
        click.echo(f"  From: {r['from']}")
        click.echo(f"  {r['summary']}")
        if r.get("insights"):
            click.echo("  Insights:")
            for insight in r["insights"]:
                click.echo(f"    - {insight}")
        if r.get("tags"):
            click.echo(f"  Tags: {', '.join(r['tags'])}")
        click.echo()

    if save:
        path = save_newsletter_insights(relevant)
        click.echo(f"Saved to Obsidian: {path}")
        set_last_newsletter_run()


# ── Calendar commands ───────────────────────────────────────────────────────

@cli.group()
def cal():
    """Calendar commands."""
    pass


@cal.command("today")
def cal_today():
    """Show today's events."""
    events = calendar.list_events(days=1)
    if not events:
        click.echo("No events today.")
        return
    click.echo(f"Today — {len(events)} event(s):\n")
    for e in events:
        click.echo(f"  {e['start']}  {e['title']}")
        if e["location"]:
            click.echo(f"    Location: {e['location']}")
        if e["attendees"]:
            click.echo(f"    With: {', '.join(e['attendees'][:3])}")
        click.echo()


@cal.command("upcoming")
@click.option("--days", default=7, help="Look ahead N days (default 7)")
def cal_upcoming(days):
    """Show upcoming events."""
    events = calendar.list_events(days=days)
    if not events:
        click.echo(f"No events in the next {days} day(s).")
        return
    click.echo(f"Next {days} day(s) — {len(events)} event(s):\n")
    for e in events:
        click.echo(f"  {e['start']}  {e['title']}")
        click.echo()


@cal.command("calendars")
def cal_list():
    """List all your calendars."""
    cals = calendar.list_calendars()
    for c in cals:
        primary = " (primary)" if c["primary"] else ""
        click.echo(f"  {c['name']}{primary}  —  {c['id']}")


# ── Drive commands ─────────────────────────────────────────────────────────

@cli.group()
def drive_cmd():
    """Google Drive commands."""
    pass

drive_cmd.name = "drive"
cli.add_command(drive_cmd, name="drive")


@drive_cmd.command("search")
@click.option("--query", default="", help="Search query (searches file names)")
@click.option("--max", "max_results", default=5, help="Max results (default 5)")
@click.option("--json-out", is_flag=True, help="Output raw JSON")
def drive_search(query, max_results, json_out):
    """Search Google Drive files by name."""
    files = drive.search_files(query, max_results=max_results)
    if not files:
        click.echo("No files found.")
        return
    if json_out:
        click.echo(json.dumps(files, indent=2))
        return
    for f in files:
        click.echo(f"  {f['name']}")
        click.echo(f"    {f['url']}")
        click.echo()


@drive_cmd.command("recent")
@click.option("--max", "max_results", default=5, help="Max results (default 5)")
@click.option("--json-out", is_flag=True, help="Output raw JSON")
def drive_recent(max_results, json_out):
    """Show files modified in the last 24 hours."""
    files = drive.recent_files(max_results=max_results)
    if not files:
        click.echo("No recently modified files.")
        return
    if json_out:
        click.echo(json.dumps(files, indent=2))
        return
    for f in files:
        click.echo(f"  {f['name']}  ({f['modifiedTime'][:10]})")
        click.echo(f"    {f['url']}")
        click.echo()


# ── Contacts commands ───────────────────────────────────────────────────────

@cli.group()
def contacts_cmd():
    """Google Contacts commands."""
    pass

contacts_cmd.name = "contacts"
cli.add_command(contacts_cmd, name="contacts")


@contacts_cmd.command("lookup")
@click.option("--email", required=True, help="Email address to look up")
@click.option("--json-out", is_flag=True, help="Output raw JSON")
def contacts_lookup(email, json_out):
    """Look up a contact by email address."""
    result = contacts.lookup_contact(email)
    if not result:
        click.echo("Contact not found.")
        return
    if json_out:
        click.echo(json.dumps(result))
        return
    click.echo(f"  {result['name']}")
    if result.get("org"):
        click.echo(f"  {result['org']}" + (f", {result['title']}" if result.get("title") else ""))


# ── Tasks commands ─────────────────────────────────────────────────────────

@cli.group()
def tasks():
    """Google Tasks commands."""
    pass


@tasks.command("list")
@click.option("--max-results", default=20, help="Max tasks to fetch (default 20)")
@click.option("--json-out", is_flag=True, help="Output raw JSON")
def tasks_list(max_results, json_out):
    """List incomplete tasks from Google Tasks."""
    from gws.tasks import list_tasks
    items = list_tasks(max_results=max_results)
    if json_out:
        click.echo(json.dumps(items))
        return
    if not items:
        click.echo("No pending tasks.")
        return
    for t in items:
        due = f" (due {t['due']})" if t.get("due") else ""
        click.echo(f"  - {t['title']}{due}")


# ── Auth command ────────────────────────────────────────────────────────────

@cli.command("auth")
def auth():
    """Run OAuth2 flow and save token.json."""
    from gws.auth import get_credentials
    get_credentials()
    click.echo("Auth successful. token.json saved.")


if __name__ == "__main__":
    cli()
