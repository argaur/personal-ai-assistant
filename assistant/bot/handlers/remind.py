import asyncio
import logging
from datetime import datetime

import dateparser
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import gws
from integrations.telegram import escape_html

logger = logging.getLogger(__name__)

_TZ = "Asia/Kolkata"

_TIME_MARKERS = [" at ", " on ", " tomorrow", " today", " next ", " in ", " by ", " every "]

_DATEPARSER_SETTINGS = {
    "TIMEZONE": _TZ,
    "RETURN_AS_TIMEZONE_AWARE": True,
    "PREFER_DATES_FROM": "future",
    "TO_TIMEZONE": "UTC",
}


def _split_title_time(text: str) -> tuple[str, str | None]:
    """Split 'call Priya at 6pm' → ('call Priya', 'at 6pm'). Returns (full_text, None) if no marker."""
    for marker in _TIME_MARKERS:
        idx = text.lower().rfind(marker)
        if idx > 0:
            candidate = text[idx:].strip()
            if dateparser.parse(candidate, settings=_DATEPARSER_SETTINGS):
                return text[:idx].strip(), candidate
    return text.strip(), None


def _parse_due(phrase: str | None) -> datetime | None:
    if not phrase:
        return None
    return dateparser.parse(phrase, settings=_DATEPARSER_SETTINGS)


def _fmt_due(dt: datetime) -> str:
    from zoneinfo import ZoneInfo
    ist = dt.astimezone(ZoneInfo(_TZ))
    return ist.strftime("%a %d %b, %I:%M %p IST")


class RemindHandler(BaseHandler):
    trigger = "#remind"
    description = (
        "`#remind <task>` · `#remind <task> at/on/tomorrow <time>` — "
        "create a reminder in Google Tasks"
    )

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        raw = message.text.strip()[len(self.trigger):].strip()

        if not raw:
            await message.reply_text(
                "Usage: <code>#remind call Priya at 6pm</code>\n"
                "or: <code>#remind review PRD tomorrow</code>",
                parse_mode="HTML",
            )
            return

        title, time_phrase = _split_title_time(raw)
        due_dt = _parse_due(time_phrase)

        due_iso: str | None = None
        notes: str | None = None
        due_display: str | None = None

        if due_dt:
            due_iso = due_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
            due_display = _fmt_due(due_dt)
            if time_phrase:
                notes = f"Reminder: {time_phrase}"
        elif time_phrase:
            title = raw
            time_phrase = None

        try:
            result = await asyncio.to_thread(
                gws.google_tasks_create, title, due_iso, notes
            )
        except Exception as e:
            if gws.GWS_AUTH_EXPIRED in str(e):
                await message.reply_text(
                    "Google auth expired — use <code>#reauth</code> to fix.", parse_mode="HTML"
                )
            else:
                await message.reply_text(
                    f"Failed to create reminder: {escape_html(str(e))}", parse_mode="HTML"
                )
            return

        if not result or not result.get("ok"):
            await message.reply_text("Google Tasks create failed — check logs.")
            return

        lines = [f"⏰ <b>{escape_html(title)}</b>"]
        if due_display:
            lines.append(f"Due: {due_display}")
        elif time_phrase:
            lines.append(f"⚠ Couldn't parse time: <i>{escape_html(time_phrase)}</i> — created with no due date")
        lines.append("Google Tasks ✓")

        await message.reply_text("\n".join(lines), parse_mode="HTML")
