import asyncio
import html
from telegram import Bot
from config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID

_CHUNK = 4000


async def _send(text: str, parse_mode: str | None = None) -> None:
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    await bot.send_message(chat_id=TELEGRAM_CHAT_ID, text=text, parse_mode=parse_mode)


async def send_long(bot: Bot, chat_id: str | int, text: str, parse_mode: str | None = None) -> None:
    """Send text that may exceed Telegram's 4096-char limit by chunking at _CHUNK chars."""
    for i in range(0, max(len(text), 1), _CHUNK):
        await bot.send_message(chat_id=chat_id, text=text[i:i + _CHUNK], parse_mode=parse_mode)


def send_long_sync(text: str, parse_mode: str | None = None) -> None:
    """Sync-safe chunked send for messages that may exceed 4096 chars."""
    for i in range(0, max(len(text), 1), _CHUNK):
        send_message(text[i:i + _CHUNK])


def send_message(text: str) -> None:
    """Sync wrapper — safe to call from both sync (cron/main) and async contexts."""
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(_send(text))
    except RuntimeError:
        asyncio.run(_send(text))


async def send_message_async(text: str, parse_mode: str | None = None) -> None:
    """Awaitable variant for use inside async handlers."""
    await _send(text, parse_mode=parse_mode)


def escape_html(text: str) -> str:
    return html.escape(text)


async def reply_or_error(message, coro, prefix: str = "Error"):
    """Await coro; on failure reply with a formatted error message. Returns result or None."""
    try:
        return await coro
    except Exception as e:
        await message.reply_text(f"{prefix}: {escape_html(str(e))}", parse_mode="HTML")
        return None
