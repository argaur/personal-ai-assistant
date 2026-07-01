import asyncio
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations.state import push_topic
from pipelines import capture as capture_pipeline


class CaptureHandler(BaseHandler):
    trigger = "#capture"
    description = "Quick capture to Obsidian Life Logs — e.g. `#capture Had a great idea about X`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text:
            await message.reply_text("Provide text after #capture.")
            return

        try:
            reply = capture_pipeline.save(text, "capture")
        except Exception as e:
            await message.reply_text(f"Capture failed: {e}")
            return

        await message.reply_text(reply)
        try:
            await asyncio.to_thread(push_topic, text)
        except Exception:
            pass
