"""Pagination support: 'More ›' inline button callbacks for #food, #links, #task list.

Callback data format (always split on ':', max 4 parts):
  more:food:{city}:{type_}       — city/type_ are '-' when empty; re-shuffles on each tap
  more:links:{offset}:{tag}      — offset-based, tag is '-' when empty
  more:tasks:{offset}:{project}  — offset-based, project is '-' when empty

Formatters (format_food_places, format_links, format_tasks) are imported by the original
handlers so they share identical rendering with the More pages.
"""
import asyncio
import html

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from integrations import notion

_PAGE = 5
CALLBACK_PREFIX = "more:"


def more_button(cmd: str, p1: str, p2: str) -> InlineKeyboardMarkup:
    """Return a one-button keyboard with 'More ›'. p1/p2 are positional params."""
    return InlineKeyboardMarkup([[
        InlineKeyboardButton("More ›", callback_data=f"more:{cmd}:{p1}:{p2}")
    ]])


# ── Renderers (imported by the original handlers) ─────────────────────────────

def format_food_places(places: list[dict]) -> str:
    lines = []
    for i, place in enumerate(places, 1):
        name = html.escape(place["name"])
        area = html.escape(place["area"]) if place.get("area") else ""
        famous = html.escape(place["famous_for"]) if place.get("famous_for") else ""
        desc = html.escape(place["description"][:120]) if place.get("description") else ""
        source = place.get("source_url", "")
        tags = " ".join(f"#{html.escape(t)}" for t in place.get("tags", [])[:3])
        line = f"{i}. <b>{name}</b>"
        if area:
            line += f" <i>({area})</i>"
        if famous:
            line += f"\n   ★ {famous}"
        elif desc:
            line += f"\n   {desc}"
        if tags:
            line += f"\n   {tags}"
        if source:
            line += f'\n   <a href="{html.escape(source)}">source</a>'
        lines.append(line)
    return "\n\n".join(lines)


def format_links(links: list[dict], start: int = 1) -> str:
    lines = []
    for i, link in enumerate(links, start):
        title = html.escape(link["title"] or "Untitled")
        category = html.escape(link["category"]) if link["category"] else ""
        summary = html.escape(link["summary"][:120]) if link["summary"] else ""
        tags_str = " ".join(f"#{html.escape(t)}" for t in link["tags"])
        url = html.escape(link["url"])
        saved_on = link["saved_on"]
        line = f"{i}. <b>{title}</b>"
        if category:
            line += f" [{category}]"
        if summary:
            line += f"\n   <i>{summary}{'…' if len(link['summary']) > 120 else ''}</i>"
        meta = " · ".join(filter(None, [tags_str, saved_on]))
        if meta:
            line += f"\n   {meta}"
        line += f"\n   {url}"
        lines.append(line)
    return "\n\n".join(lines)


def format_tasks(tasks: list[dict], start: int = 1) -> str:
    lines = []
    for i, t in enumerate(tasks, start):
        proj = html.escape(t.get("project", ""))
        task_text = html.escape(t["task"])
        due = f" · due {html.escape(t['due'])}" if t.get("due") else ""
        status_tag = " [In Progress]" if t["status"] == "In Progress" else ""
        lines.append(f"{i}. [{proj}] {task_text}{due}{html.escape(status_tag)}")
    return "\n".join(lines)


# ── Callback ──────────────────────────────────────────────────────────────────

async def more_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle 'More ›' button taps for paginated list results."""
    query = update.callback_query
    await query.answer()

    # Split into exactly 4 parts: ["more", cmd, p1, p2]
    parts = query.data.split(":", 3)
    if len(parts) != 4:
        return
    _, cmd, p1, p2 = parts

    if cmd == "food":
        city = p1 if p1 != "-" else None
        type_ = p2 if p2 != "-" else None
        places = await asyncio.to_thread(notion.get_food_places, city, type_, limit=_PAGE + 1)
        has_more = len(places) > _PAGE
        places = places[:_PAGE]
        if not places:
            await query.message.reply_text("No more food places found.")
            return
        markup = more_button("food", p1, p2) if has_more else None
        await query.message.reply_text(
            format_food_places(places), parse_mode="HTML", reply_markup=markup
        )

    elif cmd == "links":
        offset = int(p1) if p1.isdigit() else 0
        tag = p2 if p2 != "-" else None
        links = await asyncio.to_thread(notion.get_saved_links, _PAGE + 1, tag, offset)
        has_more = len(links) > _PAGE
        links = links[:_PAGE]
        if not links:
            await query.message.reply_text("No more saved links.")
            return
        markup = more_button("links", str(offset + _PAGE), p2) if has_more else None
        await query.message.reply_text(
            format_links(links, start=offset + 1), parse_mode="HTML", reply_markup=markup
        )

    elif cmd == "tasks":
        offset = int(p1) if p1.isdigit() else 0
        project = p2 if p2 != "-" else None
        tasks = await asyncio.to_thread(notion.get_open_tasks, project, offset, _PAGE + 1)
        has_more = len(tasks) > _PAGE
        tasks = tasks[:_PAGE]
        if not tasks:
            await query.message.reply_text("No more open tasks.")
            return
        header = f"<b>Tasks {offset + 1}–{offset + len(tasks)}:</b>\n\n"
        markup = more_button("tasks", str(offset + _PAGE), p2) if has_more else None
        await query.message.reply_text(
            header + format_tasks(tasks, start=offset + 1), parse_mode="HTML", reply_markup=markup
        )
