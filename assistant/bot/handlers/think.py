import asyncio
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations.state import push_topic
from integrations.telegram import send_long
from pipelines import think as think_pipeline


class ThinkHandler(BaseHandler):
    trigger = "#think"
    description = "Structured thinking: Problem / Options / Recommendation — e.g. `#think Should I take this PM role or stay?`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        text = message.text.strip()[len(self.trigger):].strip()

        if not text:
            await message.reply_text("Provide a situation or question after #think.")
            return

        await message.reply_text("Thinking...")

        try:
            result = await asyncio.to_thread(think_pipeline.think, text)
        except Exception as e:
            await message.reply_text(f"Think failed: {e}")
            return

        await send_long(context.bot, message.chat_id, result)
        try:
            await asyncio.to_thread(push_topic, text)
        except Exception:
            pass
