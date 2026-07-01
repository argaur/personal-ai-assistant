import os
import re
import subprocess
import tempfile
from datetime import datetime

from config import OBSIDIAN_RCLONE_REMOTE

_THINK_STOPWORDS = {
    "i", "the", "a", "an", "is", "to", "what", "how", "should", "can",
    "would", "could", "will", "or", "and", "this", "that", "my", "do",
    "be", "are", "was", "for", "in", "of", "it", "me", "we",
}


def _remote(path: str) -> str:
    return f"{OBSIDIAN_RCLONE_REMOTE}/{path}"


def _rclone_cat(remote_path: str) -> str:
    result = subprocess.run(
        ["rclone", "cat", remote_path],
        capture_output=True, text=True, timeout=90,
    )
    return result.stdout if result.returncode == 0 else ""


def _rclone_upload(local_path: str, remote_path: str) -> None:
    subprocess.run(
        ["rclone", "copyto", local_path, remote_path],
        check=True, timeout=90,
    )


def _append(remote_path: str, new_line: str) -> None:
    existing = _rclone_cat(remote_path)
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        tmp = f.name
        f.write(existing)
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(new_line + "\n")
    try:
        _rclone_upload(tmp, remote_path)
    finally:
        os.unlink(tmp)


def read(path: str) -> str:
    """Read full content of a vault file. Returns empty string if not found."""
    return _rclone_cat(_remote(path))


def write(path: str, content: str) -> None:
    """Overwrite a vault file with content."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
        tmp = f.name
        f.write(content)
    try:
        _rclone_upload(tmp, _remote(path))
    finally:
        os.unlink(tmp)


def capture(text: str) -> None:
    """Append a timestamped bullet to Life Logs/Life Logs.md."""
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    line = f"- [{ts}] {text}"
    _append(_remote("Life Logs/Life Logs.md"), line)


def note(text: str) -> None:
    """Append to a daily notes file Life Logs/Notes/YYYY-MM-DD.md."""
    today = datetime.now().strftime("%Y-%m-%d")
    ts = datetime.now().strftime("%H:%M")
    remote_path = _remote(f"Life Logs/Notes/{today}.md")
    existing = _rclone_cat(remote_path)
    if not existing:
        header = f"# Notes — {today}\n\n"
    else:
        header = ""
    line = f"- [{ts}] {text}"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        tmp = f.name
        f.write(existing or header)
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(line + "\n")
    try:
        _rclone_upload(tmp, remote_path)
    finally:
        os.unlink(tmp)


def career_setup(folder_key: str, company: str, role: str, start_date: str) -> None:
    """Create Career/{folder_key}/context.md and an empty log.md."""
    context_content = (
        f"# {company} — {role}\n\n"
        f"**Start date:** {start_date}\n"
        f"**Company:** {company}\n"
        f"**Role:** {role}\n\n"
        "## Goals\n<!-- Add role goals here -->\n\n"
        "## Team\n<!-- Add team context here -->\n\n"
        "## Notes\n<!-- Add any other context here -->\n"
    )
    write(f"Career/{folder_key}/context.md", context_content)
    write(f"Career/{folder_key}/log.md", f"# Career Log — {company} — {role}\n")


def career_log(folder_key: str, text: str) -> None:
    """Append a dated entry to Career/{folder_key}/log.md."""
    date = datetime.now().strftime("%Y-%m-%d")
    entry = f"\n## {date}\n{text}"
    _append(_remote(f"Career/{folder_key}/log.md"), entry)


def journal(text: str) -> None:
    """Append to a dated journal file Life Logs/Journal/YYYY-MM-DD.md."""
    today = datetime.now().strftime("%Y-%m-%d")
    ts = datetime.now().strftime("%H:%M")
    remote_path = _remote(f"Life Logs/Journal/{today}.md")
    existing = _rclone_cat(remote_path)
    if not existing:
        header = f"# Journal — {today}\n\n"
    else:
        header = ""
    line = f"- [{ts}] {text}"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        tmp = f.name
        f.write(existing or header)
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(line + "\n")
    try:
        _rclone_upload(tmp, remote_path)
    finally:
        os.unlink(tmp)


def _think_slug(text: str) -> str:
    words = re.findall(r"[a-z]+", text.lower())
    meaningful = [w for w in words if w not in _THINK_STOPWORDS and len(w) > 2]
    return "-".join(meaningful[:5]) or "untitled"


def task_add(project: str, task: str) -> None:
    """Append a checkbox task to Projects/{project}/Tasks.md (creates file if missing)."""
    remote_path = _remote(f"Projects/{project}/Tasks.md")
    existing = _rclone_cat(remote_path)
    if not existing:
        header = f"# Tasks — {project}\n\n"
    else:
        header = ""
    line = f"- [ ] {task}"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as f:
        tmp = f.name
        f.write(existing or header)
        if existing and not existing.endswith("\n"):
            f.write("\n")
        f.write(line + "\n")
    try:
        _rclone_upload(tmp, remote_path)
    finally:
        os.unlink(tmp)


def task_complete(project: str, match: str) -> bool:
    """Mark the first unchecked task matching match as done in Projects/{project}/Tasks.md.
    Returns True if a task was found and updated."""
    import re as _re
    remote_path = _remote(f"Projects/{project}/Tasks.md")
    content = _rclone_cat(remote_path)
    if not content:
        return False
    match_lower = match.lower()
    lines = content.splitlines(keepends=True)
    found = False
    new_lines = []
    for line in lines:
        if not found and line.startswith("- [ ]") and match_lower in line.lower():
            line = line.replace("- [ ]", "- [x]", 1)
            found = True
        new_lines.append(line)
    if found:
        write(f"Projects/{project}/Tasks.md", "".join(new_lines))
    return found


def think_log(question: str, response: str) -> None:
    """Append a think session entry to Thinking/YYYY-MM.md."""
    now = datetime.now()
    month_path = f"Thinking/{now.strftime('%Y-%m')}.md"
    ts = now.strftime("%Y-%m-%d %H:%M")
    slug = _think_slug(question)
    entry = f"\n## {ts} — {slug}\n> {question}\n\n{response}\n\n---"
    _append(_remote(month_path), entry)


def think_context(question: str, max_entries: int = 3) -> str:
    """Return up to max_entries relevant past think entries as a context block."""
    now = datetime.now()
    months = [now.strftime("%Y-%m")]
    # also check prior month if current month log is thin
    prior = datetime(now.year, now.month - 1, 1) if now.month > 1 else datetime(now.year - 1, 12, 1)
    months.append(prior.strftime("%Y-%m"))

    keywords = {
        w for w in re.findall(r"[a-z]+", question.lower())
        if w not in _THINK_STOPWORDS and len(w) > 2
    }
    if not keywords:
        return ""

    entries = []
    for month in months:
        content = read(f"Thinking/{month}.md")
        if not content:
            continue
        # split on level-2 headings
        parts = re.split(r"\n(?=## )", content)
        for part in parts:
            match = re.match(r"## ([^\n]+)", part)
            if not match:
                continue
            heading = match.group(1)
            slug_words = set(re.findall(r"[a-z]+", heading.lower()))
            score = len(keywords & slug_words)
            if score > 0:
                entries.append((score, part.strip()))
        if len(entries) >= max_entries:
            break

    if not entries:
        return ""

    entries.sort(key=lambda x: x[0], reverse=True)
    selected = [e[1] for e in entries[:max_entries]]
    combined = "\n\n".join(selected)
    # cap at ~600 words (~800 tokens)
    words = combined.split()
    if len(words) > 600:
        combined = " ".join(words[:600]) + " ..."
    return combined
