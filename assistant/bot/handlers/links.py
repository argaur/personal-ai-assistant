import asyncio
import html
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from bot.handlers.more import _PAGE, format_links, more_button
from integrations import notion


class LinksHandler(BaseHandler):
    trigger = "#links"
    description = "Review saved links — `#links`, `#links 5`, `#links #pm`, `#links 5 #pm`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        args = message.text.strip()[len(self.trigger):].strip().split()

        limit = _PAGE
        tag_filter = None

        for arg in args:
            if arg.startswith("#"):
                tag_filter = arg.lstrip("#")
            else:
                try:
                    limit = max(1, min(int(arg), 50))
                except ValueError:
                    pass

        # Fetch one extra to detect whether more results exist
        links = await asyncio.to_thread(notion.get_saved_links, limit + 1, tag_filter)
        has_more = len(links) > limit
        links = links[:limit]

        if not links:
            qualifier = f" tagged #{html.escape(tag_filter)}" if tag_filter else ""
            await message.reply_text(f"No saved links found{qualifier}.")
            return

        header = f"<b>Last {len(links)} link{'s' if len(links) != 1 else ''}"
        if tag_filter:
            header += f" tagged #{html.escape(tag_filter)}"
        header += ":</b>\n"

        markup = more_button("links", str(limit), tag_filter or "-") if has_more else None
        await message.reply_text(
            header + "\n\n" + format_links(links),
            parse_mode="HTML",
            reply_markup=markup,
        )
