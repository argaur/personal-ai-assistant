from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from pipelines import capture as capture_pipeline


class JournalHandler(BaseHandler):
    trigger = "#journal"
    description = "Dated journal entry to Obsidian — e.g. `#journal Felt productive today, shipped #jd`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text:
            await message.reply_text("Provide text after #journal.")
            return

        try:
            reply = capture_pipeline.save(text, "journal")
        except Exception as e:
            await message.reply_text(f"Journal save failed: {e}")
            return

        await message.reply_text(reply)
