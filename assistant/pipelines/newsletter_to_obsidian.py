import json
from datetime import datetime

import anthropic

from config import ANTHROPIC_API_KEY
from integrations import gws, obsidian, telegram as tg
from integrations.gws import GWS_AUTH_EXPIRED
from integrations.state import update_state
from pipelines.idea_refiner import refine
from integrations.notion import save_idea

_MIN_RELEVANCE = 6


_AUTH_ALERT = (
    "Newsletter pipeline FAILED\n"
    "Likely cause: GWS OAuth token expired\n\n"
    "Send #reauth for instructions."
)

_IDEA_EXTRACTION_PROMPT = """Extract LinkedIn post idea candidates from a newsletter summary for the author, Senior PM and AI Strategist.

The author posts 4 content types:
- LEARNING: PM insight, contrarian take, systems lesson, product pattern — needs a product/user/org angle
- BUILDING: something he shipped, tested, or broke (Telegram AI bot, GWS CLI, Vitae PWA, Founder CRM)
- ENGAGEMENT: personal career moment, relatable situation PMs recognize
- HUMOR: relatable observation about LinkedIn/PM/AI culture, hot take, industry satire — needs the specific absurdity or contradiction

Extract 0–5 idea candidates. Each idea must:
- Be specific enough to anchor a real post — include the core angle, not just the topic
- For LEARNING/HUMOR: include the contrarian or surprising element, not the safe consensus take
- Connect to the author's PM/AI lens: not "AI is changing things" but "AI-powered X is replacing Y and PMs are pretending it isn't"
- Sound like something a real person would say out loud, not a newsletter digest line

Output ONLY a JSON array of raw idea strings. [] if nothing is worth extracting."""


def _extract_and_save_newsletter_ideas(item: dict) -> int:
    """Extract LinkedIn ideas directly from a newsletter item and save to Notion.

    Runs while full newsletter content is available — before it becomes a dry Obsidian summary.
    Returns count of ideas saved.
    """
    subject = item.get("subject", "").strip()
    summary = item.get("summary", "").strip()
    insights = item.get("insights", [])

    insights_text = "\n".join(f"- {i}" for i in insights) if insights else "None"
    user_msg = f"Newsletter: {subject}\n\nSummary: {summary}\n\nKey insights:\n{insights_text}"

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=600,
            system=_IDEA_EXTRACTION_PROMPT,
            messages=[{"role": "user", "content": user_msg}],
        )
    except Exception as e:
        print(f"    Idea extraction API error for '{subject}': {e}")
        return 0

    raw = response.content[0].text.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        raw_ideas = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        return 0

    raw_ideas = [i for i in raw_ideas if isinstance(i, str) and i.strip()]
    saved = 0
    for raw_idea in raw_ideas:
        try:
            fields = refine(raw_idea)
            save_idea(fields, source="Newsletter")
            saved += 1
        except Exception as e:
            print(f"    Failed to save idea from '{subject}': {e}")
    return saved


def run(days: int = 1) -> int:
    """Run the newsletter pipeline. Returns count of new items written to Obsidian."""
    try:
        items = gws.gmail_digest(days=days)
    except RuntimeError as e:
        if GWS_AUTH_EXPIRED in str(e):
            tg.send_message(_AUTH_ALERT)
            return 0
        raise
    relevant = sorted(
        [i for i in items if i.get("relevance_score", 0) >= _MIN_RELEVANCE],
        key=lambda x: x.get("relevance_score", 0),
        reverse=True,
    )

    _ts = datetime.utcnow().isoformat()

    if not relevant:
        print("No relevant newsletters today (all below relevance threshold).")
        update_state(last_newsletter_read=_ts)
        return 0

    month = datetime.utcnow().strftime("%Y-%m")
    vault_path = f"Knowledge/Newsletter Insights/{month}.md"
    existing = obsidian.read(vault_path)

    # Deduplicate by subject heading already present in the file
    existing_subjects = {
        line[4:].strip()
        for line in existing.splitlines()
        if line.startswith("### ")
    }

    today = datetime.utcnow().strftime("%Y-%m-%d")
    new_blocks = []
    total_ideas_saved = 0

    for item in relevant:
        subject = item.get("subject", "").strip()
        if subject in existing_subjects:
            continue
        summary = item.get("summary", "").strip()
        insights = item.get("insights", [])
        score = item.get("relevance_score", 0)

        lines = [f"### {subject}", f"_{today} | relevance: {score}_", "", summary]
        if insights:
            lines += ["", *[f"- {ins}" for ins in insights]]
        new_blocks.append("\n".join(lines))

        # Extract ideas while full newsletter content is available
        ideas_saved = _extract_and_save_newsletter_ideas(item)
        if ideas_saved:
            print(f"  Extracted {ideas_saved} idea(s) from: {subject}")
        total_ideas_saved += ideas_saved

    if not new_blocks:
        print(f"All {len(relevant)} relevant items already in Obsidian.")
        update_state(last_newsletter_read=_ts)
        return 0

    block_text = "\n\n---\n\n".join(new_blocks)
    if not existing:
        content = f"# Newsletter Insights — {month}\n\n{block_text}\n"
    else:
        content = existing.rstrip() + "\n\n---\n\n" + block_text + "\n"

    obsidian.write(vault_path, content)
    print(f"Wrote {len(new_blocks)} newsletter(s) to Obsidian, {total_ideas_saved} idea(s) to Notion")
    update_state(last_newsletter_read=_ts)
    return len(new_blocks)
