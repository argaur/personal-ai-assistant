from __future__ import annotations

import asyncio
from datetime import date

try:
    from telegram import Update
    from telegram.ext import ContextTypes
    from bot.handlers.base import BaseHandler
except ImportError:
    Update = None  # type: ignore[assignment]
    ContextTypes = None  # type: ignore[assignment]
    BaseHandler = object  # type: ignore[assignment]

from integrations import notion

_DOC_LABELS = {"email": "Cold Email", "cover_letter": "Cover Letter", "bullets": "Bullets"}


class FollowupHandler(BaseHandler):
    trigger = "#followup"
    description = "List job applications pending follow-up (sent >3 days ago with no reply)"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        await message.reply_text("Checking follow-ups...")

        try:
            apps = await asyncio.to_thread(notion.get_pending_followups)
        except Exception as e:
            await message.reply_text(f"Failed to load follow-ups: {e}")
            return

        if not apps:
            await message.reply_text("No pending follow-ups. All clear.")
            return

        lines = [f"Pending Follow-ups — {len(apps)} overdue:\n"]
        for app in apps:
            days = _days_since(app["applied_date"])
            doc_label = _DOC_LABELS.get(app["doc_type"], app["doc_type"])
            lines.append(f"• {app['company']} — {app['role']}")
            lines.append(f"  {doc_label} · sent {days}d ago\n")

        await message.reply_text("\n".join(lines))


def _days_since(date_str: str) -> int:
    try:
        applied = date.fromisoformat(date_str)
        return (date.today() - applied).days
    except Exception:
        return 0
