import asyncio
import html
import re

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from pipelines import idea_refiner
from integrations import notion

_URL_RE = re.compile(r'https?://\S+')


def _extract_url(text: str) -> tuple[str | None, str]:
    """Extract first URL from text. Returns (url_or_None, cleaned_text)."""
    match = _URL_RE.search(text)
    if not match:
        return None, text
    url = match.group(0).rstrip('.,)')
    clean = _URL_RE.sub('', text).strip()
    return url, clean


class IdeaHandler(BaseHandler):
    trigger = "#idea"
    description = "Save a raw idea to Notion — e.g. `#idea GTA economy shows how users manipulate incentives`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        raw_text = message.text.strip()

        raw_idea = raw_text[len(self.trigger):].strip()
        if not raw_idea:
            await message.reply_text("Please provide an idea after #idea.")
            return

        ref_url, raw_idea = _extract_url(raw_idea)

        await message.reply_text("Refining idea...")

        try:
            fields = await asyncio.to_thread(idea_refiner.refine, raw_idea)
        except Exception as e:
            await message.reply_text(f"Failed to refine idea: {e}")
            return

        if ref_url:
            fields["Reference_URL"] = ref_url

        try:
            await asyncio.to_thread(notion.save_idea, fields)
        except Exception as e:
            await message.reply_text(f"Failed to save to Notion: {e}")
            return

        saved_line = "Idea saved ✓"
        if ref_url:
            saved_line += f"\nReference: {ref_url}"

        await message.reply_text(
            f"{saved_line}\n\n"
            f"<b>{html.escape(fields.get('Context_Entity', ''))}</b>\n"
            f"<i>{html.escape(fields.get('Hook', ''))}</i>",
            parse_mode="HTML",
        )
