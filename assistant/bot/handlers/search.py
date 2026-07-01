from __future__ import annotations

import asyncio
import json

import anthropic
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from config import ANTHROPIC_API_KEY, NOTION_DB_ID, NOTION_FOOD_DB_ID, NOTION_LINKS_DB_ID
from config import NOTION_TASKS_DB_ID, NOTION_APPLICATIONS_DB_ID, NOTION_JOB_COMPANIES_DB_ID
from integrations import notion
from integrations.telegram import escape_html

_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
_CALLBACK_PREFIX = "srch:"

# ── Notion deep links ─────────────────────────────────────────────────────────

def _notion_url(db_id: str | None) -> str:
    if not db_id:
        return "https://www.notion.so"
    return f"https://www.notion.so/{db_id.replace('-', '')}"

_DB_URLS = {
    "food": _notion_url(NOTION_FOOD_DB_ID),
    "links": _notion_url(NOTION_LINKS_DB_ID),
    "tasks": _notion_url(NOTION_TASKS_DB_ID),
    "applications": _notion_url(NOTION_APPLICATIONS_DB_ID),
    "ideas": _notion_url(NOTION_DB_ID),
    "companies": _notion_url(NOTION_JOB_COMPANIES_DB_ID),
}

# ── Drill-down flow definitions ───────────────────────────────────────────────

_FLOWS: dict[str, list[dict]] = {
    "food": [
        {
            "key": "type_",
            "question": "What type of food?",
            "options": ["North Indian", "South Indian", "Chinese", "Street Food", "Continental", "Any"],
        },
        {
            "key": "city",
            "question": "Which city?",
            "options": ["Jaipur", "Delhi", "Mumbai", "Any"],
        },
    ],
    "links": [
        {
            "key": "tag",
            "question": "Filter by tag?",
            "options": ["#pm", "#ai", "#tech", "#design", "#startup", "Any"],
        },
    ],
    "tasks": [
        {
            "key": "project",
            "question": "Which project?",
            "options": ["work", "personal", "telegram-bot", "other", "Any"],
        },
    ],
    "applications": [
        {
            "key": "status",
            "question": "Filter by status?",
            "options": ["Pending follow-up", "All"],
        },
    ],
    "ideas": [
        {
            "key": "content_type",
            "question": "Which post type?",
            "options": ["Humor", "Building", "Engagement", "Learning", "Any"],
        },
    ],
    "companies": [
        {
            "key": "level",
            "question": "Which tier?",
            "options": ["L1 — Dream", "L2 — Criteria Match", "Any"],
        },
        {
            "key": "status",
            "question": "Filter by status?",
            "options": ["Not Started", "Researching", "Applied", "Any"],
        },
    ],
}

_DB_LABELS = {
    "food": "Food Places",
    "links": "Saved Links",
    "tasks": "Tasks",
    "applications": "Job Applications",
    "ideas": "Post Ideas",
    "companies": "Target Companies",
}

# ── State encoding ────────────────────────────────────────────────────────────

def _encode_state(db: str, filters: dict) -> str:
    """Encode db + filters into compact string for Telegram callback_data (<=64 bytes)."""
    parts = [f"srch:{db}"]
    for k, v in filters.items():
        parts.append(f"{k}={str(v).replace('|', '').replace('=', '')}")
    return "|".join(parts)


def _decode_state(data: str) -> tuple[str, dict]:
    """Decode callback_data back to (db, filters)."""
    parts = data.split("|")
    db = parts[0][len("srch:"):]
    filters: dict = {}
    for part in parts[1:]:
        if "=" in part:
            k, v = part.split("=", 1)
            filters[k] = v
    return db, filters

# ── Intent detection ──────────────────────────────────────────────────────────

_INTENT_SYSTEM = """\
You classify user search queries for a Telegram personal assistant. Return JSON only — no prose.

Available databases:
- food: restaurant and food place recommendations
- links: saved web articles and URLs
- tasks: project task to-do list
- applications: job applications tracker
- ideas: LinkedIn post ideas
- companies: job search target companies (L1 dream companies, L2 criteria matches)

Return exactly: {"db": "<one of: food|links|tasks|applications|ideas|companies>"}
If unclear, pick the most likely. Always return valid JSON."""


def _detect_intent(query: str) -> str:
    """Return the most likely DB name for the user query. Returns 'food' as safe default."""
    try:
        msg = _client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=50,
            system=_INTENT_SYSTEM,
            messages=[{"role": "user", "content": query}],
        )
        result = json.loads(msg.content[0].text.strip())
        db = result.get("db", "food")
        return db if db in _FLOWS else "food"
    except Exception:
        return "food"

# ── Keyboard builders ─────────────────────────────────────────────────────────

def _step_keyboard(db: str, filters: dict, step_index: int) -> InlineKeyboardMarkup:
    """Build keyboard for the next drill-down question."""
    step = _FLOWS[db][step_index]
    buttons = []
    row: list[InlineKeyboardButton] = []
    for opt in step["options"]:
        new_filters = dict(filters)
        if opt != "Any":
            new_filters[step["key"]] = opt
        cb = _encode_state(db, {**new_filters, "_step": str(step_index + 1)})
        row.append(InlineKeyboardButton(opt, callback_data=cb))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(buttons)

# ── Result fetchers ───────────────────────────────────────────────────────────

def _fetch_results(db: str, filters: dict) -> list[str]:
    """Query Notion and return formatted result strings (max 5)."""
    clean = {k: v for k, v in filters.items() if k != "_step"}

    if db == "food":
        places = notion.get_food_places(
            city=clean.get("city"),
            type_=clean.get("type_"),
            limit=5,
        )
        return [f"* {p['name']} ({p.get('type', '')})\n  {p.get('famous_for', '')}" for p in places]

    if db == "links":
        tag = clean.get("tag")
        links = notion.get_saved_links(limit=5, tag_filter=tag)
        return [f"- {lk.get('title', lk.get('url', ''))}" for lk in links]

    if db == "tasks":
        project = clean.get("project")
        tasks = notion.get_open_tasks(project=project if project else None)
        return [f"[ ] [{t.get('project', '')}] {t.get('description', '')}" for t in tasks[:5]]

    if db == "applications":
        apps = notion.get_pending_followups(days=3)
        return [f"- {a.get('company', '')} - {a.get('role', '')}" for a in apps[:5]]

    if db == "ideas":
        ct = clean.get("content_type")
        if ct:
            ideas = notion.get_blank_ideas_by_type(ct, limit=5)
            return [f"[{i.get('Content_Type', '')}] {i.get('Context_Entity', '')}" for i in ideas]
        return []

    if db == "companies":
        raw_level = clean.get("level", "")
        level = "L1" if "L1" in raw_level else ("L2" if "L2" in raw_level else None)
        status = clean.get("status")
        if status == "Any":
            status = None
        companies = notion.get_job_companies(level=level, status=status, limit=5)
        return [
            f"- <b>{c['name']}</b> ({c.get('stage', '')})\n  {c.get('status', 'Not Started')} · {c.get('hq', '')}"
            for c in companies
        ]

    return []

# ── Handler ───────────────────────────────────────────────────────────────────

class SearchHandler(BaseHandler):
    trigger = "#search"
    description = "Search across all your Notion databases with a drill-down workflow"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        raw = message.text.strip()[len("#search"):].strip()

        if not raw:
            await message.reply_text(
                "What are you looking for?\n\nExamples:\n"
                "<code>#search food jaipur</code>\n"
                "<code>#search PM articles</code>\n"
                "<code>#search tasks work</code>",
                parse_mode="HTML",
            )
            return

        await message.reply_text("Finding the right database...")

        db = await asyncio.to_thread(_detect_intent, raw)
        flow = _FLOWS.get(db, [])

        if not flow:
            notion_url = _DB_URLS.get(db, "")
            await message.reply_text(f"Open in Notion: {notion_url}")
            return

        step = flow[0]
        await message.reply_text(
            step["question"],
            reply_markup=_step_keyboard(db, {}, 0),
        )


async def search_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle drill-down button taps for #search."""
    query = update.callback_query
    await query.answer()

    if not query.data.startswith(_CALLBACK_PREFIX):
        return

    db, filters = _decode_state(query.data)
    step_index = int(filters.pop("_step", "0"))
    flow = _FLOWS.get(db, [])

    if step_index < len(flow):
        step = flow[step_index]
        await query.edit_message_text(
            step["question"],
            reply_markup=_step_keyboard(db, filters, step_index),
        )
        return

    # No more steps — fetch results
    await query.edit_message_text("Searching...")
    try:
        results = await asyncio.to_thread(_fetch_results, db, filters)
    except Exception as e:
        await query.message.reply_text(
            f"Search failed: {escape_html(str(e))}", parse_mode="HTML"
        )
        return

    db_label = _DB_LABELS.get(db, db)
    notion_url = _DB_URLS.get(db, "")

    if results:
        body = "\n\n".join(results)
        await query.message.reply_text(
            f"<b>{db_label}</b>\n\n{body}",
            parse_mode="HTML",
        )
    else:
        await query.message.reply_text(
            f"No results found. Open {db_label} in Notion:\n{notion_url}"
        )
