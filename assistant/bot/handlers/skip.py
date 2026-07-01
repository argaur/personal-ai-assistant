from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import notion


class SkipHandler(BaseHandler):
    trigger = "#skip"
    description = "Skip the last generated idea without posting — removes it from the pool. Use `#post` to get a fresh one."

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        idea = notion.get_latest_scheduled_idea()
        if idea is None:
            await message.reply_text(
                "No pending ideas found.\nGenerate one first with `#post`.",
                parse_mode="Markdown",
            )
            return

        entity = idea.get("Context_Entity") or "Untitled idea"
        try:
            notion.mark_done(idea["page_id"])
        except Exception as e:
            await message.reply_text(f"Failed to skip idea: {e}")
            return

        await message.reply_text(
            f"Skipped: <b>{entity}</b>\n"
            "Idea marked Done — it won't appear again.\n"
            "Use <code>#post</code> to get a fresh one.",
            parse_mode="HTML",
        )
