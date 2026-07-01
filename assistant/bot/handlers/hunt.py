from __future__ import annotations

import asyncio

try:
    from telegram import Update
    from telegram.ext import ContextTypes
    from bot.handlers.base import BaseHandler
except ImportError:  # pragma: no cover
    Update = None  # type: ignore[assignment,misc]
    ContextTypes = None  # type: ignore[assignment,misc]
    BaseHandler = object  # type: ignore[assignment,misc]

from integrations.telegram import send_long
from pipelines import hunt_pipeline


class HuntHandler(BaseHandler):
    trigger = "#hunt"
    description = "Job hunt strategy reminder + today's priorities"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        await message.reply_text("Loading strategy...")

        try:
            strategy = hunt_pipeline.get_strategy_text()
            strategy_html = hunt_pipeline.format_strategy_html(strategy)
            priorities = await asyncio.to_thread(hunt_pipeline.get_priorities, strategy)
        except Exception as e:
            await message.reply_text(f"Hunt pipeline failed: {e}")
            return

        strategy_msg = f"<b>Job Hunt Strategy</b>\n\n{strategy_html}"
        priorities_msg = f"<b>Today's Priorities</b>\n\n{priorities}"

        await send_long(context.bot, message.chat_id, strategy_msg, parse_mode="HTML")
        await send_long(context.bot, message.chat_id, priorities_msg, parse_mode="HTML")
