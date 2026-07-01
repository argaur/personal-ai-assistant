from pathlib import Path

_STORY_BANK_PATH = Path(__file__).parent.parent / "context" / "story_bank.md"


def append_stories(stories: list[dict]) -> None:
    """Append extracted STAR stories to context/story_bank.md. No-op if stories is empty."""
    if not stories:
        return
    _STORY_BANK_PATH.parent.mkdir(exist_ok=True)
    lines = []
    for s in stories:
        lines.append(f"\n## {s.get('title', 'Story')}")
        tags = ", ".join(s.get("tags", []))
        if tags:
            lines.append(f"**Tags:** {tags}")
        for key in ("situation", "task", "action", "result", "reflection"):
            val = s.get(key, "")
            if val:
                lines.append(f"**{key.capitalize()}:** {val}")
    with open(_STORY_BANK_PATH, "a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def load_relevant(jd_text: str, n: int = 3) -> str:
    """Return top-N STAR stories most relevant to jd_text. Returns '' if bank is empty."""
    if not _STORY_BANK_PATH.exists():
        return ""
    content = _STORY_BANK_PATH.read_text(encoding="utf-8")
    if not content.strip():
        return ""
    stories = _parse_stories(content)
    if not stories:
        return ""
    jd_lower = jd_text.lower()
    scored = []
    for story in stories:
        tags_text = " ".join(story.get("tags", [])).lower()
        title_text = story.get("title", "").lower()
        keyword_score = sum(
            1 for word in (tags_text + " " + title_text).split()
            if len(word) > 3 and word in jd_lower
        )
        scored.append((keyword_score, story))
    scored.sort(key=lambda x: x[0], reverse=True)
    top_stories = [story for _, story in scored[:n]]
    if not top_stories:
        return ""
    lines = ["RELEVANT STAR STORIES FROM YOUR EXPERIENCE:"]
    for s in top_stories:
        lines.append(f"\n{s.get('title', 'Story')}:")
        for key in ("situation", "task", "action", "result"):
            val = s.get(key, "")
            if val:
                lines.append(f"  {key.upper()}: {val}")
    return "\n".join(lines)


def _parse_stories(content: str) -> list[dict]:
    """Parse ## story blocks from story_bank.md into list of dicts."""
    stories: list[dict] = []
    current: dict | None = None
    for line in content.splitlines():
        if line.startswith("## "):
            if current is not None:
                stories.append(current)
            current = {"title": line[3:].strip(), "tags": []}
        elif current is not None:
            if line.startswith("**Tags:**"):
                tags_str = line.replace("**Tags:**", "").strip()
                current["tags"] = [t.strip() for t in tags_str.split(",") if t.strip()]
            else:
                for key in ("situation", "task", "action", "result", "reflection"):
                    prefix = f"**{key.capitalize()}:**"
                    if line.startswith(prefix):
                        current[key] = line[len(prefix):].strip()
    if current is not None:
        stories.append(current)
    return stories
