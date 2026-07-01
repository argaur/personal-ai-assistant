from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from pipelines import capture as capture_pipeline


class NoteHandler(BaseHandler):
    trigger = "#note"
    description = "Save a note to Obsidian (daily notes file) — e.g. `#note Follow up with X`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text:
            await message.reply_text("Provide text after #note.")
            return

        try:
            reply = capture_pipeline.save(text, "note")
        except Exception as e:
            await message.reply_text(f"Note failed: {e}")
            return

        await message.reply_text(reply)
