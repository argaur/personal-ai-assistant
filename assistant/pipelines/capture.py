import re

from integrations import obsidian, notion


def _parse_tags(text: str) -> list[str]:
    return re.findall(r"#(\w+)", text)


def save(text: str, capture_type: str) -> str:
    """Write to Obsidian (primary) then sync to Notion (additive). Returns reply text."""
    if capture_type == "capture":
        obsidian.capture(text)
        reply = "Captured to Life Logs."
    elif capture_type == "note":
        obsidian.note(text)
        reply = "Note saved."
    else:
        obsidian.journal(text)
        reply = "Journal entry saved."

    tags = _parse_tags(text)
    try:
        notion.save_capture(text, capture_type, tags)
    except Exception:
        reply += " ⚠️ Notion sync failed."

    return reply
