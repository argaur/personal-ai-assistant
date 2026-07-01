import asyncio
import re
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import gws

_EMAIL_RE = re.compile(r'\b[\w.+\-]+@[\w\-]+\.[a-z]{2,}\b', re.IGNORECASE)


async def _enrich_emails(text: str) -> str:
    """Replace email addresses in text with 'Name (Org) <email>' where a contact is found."""
    emails = list(set(_EMAIL_RE.findall(text)))
    if not emails:
        return text

    async def lookup(email: str) -> tuple[str, dict]:
        contact = await asyncio.to_thread(gws.contacts_lookup, email)
        return email, contact

    try:
        results = await asyncio.gather(*[lookup(e) for e in emails])
    except Exception:
        return text

    for email, contact in results:
        if not contact or not contact.get("name"):
            continue
        name = contact["name"]
        org = contact.get("org", "")
        title = contact.get("title", "")
        label = name
        if org:
            label += f" ({org}" + (f", {title}" if title else "") + ")"
        text = text.replace(email, f"{label} <{email}>")

    return text


class CalHandler(BaseHandler):
    trigger = "#cal"
    description = "Calendar events — `#cal` or `#cal today` for today, `#cal week` for next 7 days"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        arg = message.text.strip()[len(self.trigger):].strip().lower()

        try:
            if arg in ("", "today"):
                reply = await asyncio.to_thread(gws.cal_today)
            elif arg in ("week", "7"):
                reply = await asyncio.to_thread(gws.cal_upcoming, 7)
            else:
                try:
                    days = int(arg)
                    reply = await asyncio.to_thread(gws.cal_upcoming, days)
                except ValueError:
                    await message.reply_text("Usage: `#cal`, `#cal today`, or `#cal week`")
                    return
        except Exception as e:
            await message.reply_text(f"Calendar fetch failed: {e}")
            return

        reply = reply or "No events found."
        reply = await _enrich_emails(reply)
        await message.reply_text(reply)
