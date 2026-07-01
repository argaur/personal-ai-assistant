import asyncio
import html
from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import gws


class DriveHandler(BaseHandler):
    trigger = "#drive"
    description = "Search Google Drive — `#drive <query>` or `#drive recent`"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        arg = message.text.strip()[len(self.trigger):].strip()

        try:
            if arg.lower() == "recent" or arg == "":
                files = await asyncio.to_thread(gws.drive_recent, 5)
                header = "Recent files (last 24h)"
            else:
                files = await asyncio.to_thread(gws.drive_search, arg, 5)
                header = f'Drive search: <i>{html.escape(arg)}</i>'
        except Exception as e:
            await message.reply_text(f"Drive fetch failed: {e}")
            return

        if not files:
            await message.reply_text("No files found.")
            return

        lines = [f"<b>{header}</b>"]
        for f in files:
            name = html.escape(f.get("name", ""))
            url = f.get("url", "")
            modified = f.get("modifiedTime", "")[:10]
            if url:
                lines.append(f'• <a href="{url}">{name}</a>' + (f" <i>({modified})</i>" if modified else ""))
            else:
                lines.append(f"• {name}" + (f" <i>({modified})</i>" if modified else ""))

        await message.reply_text("\n".join(lines), parse_mode="HTML")
