import asyncio

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler
from integrations import gws

_MIN_SCORE = 6


def _format_digest(items: list[dict]) -> str:
    from datetime import date
    today = date.today().strftime("%Y-%m-%d")

    relevant = [i for i in items if i.get("relevance_score", 0) >= _MIN_SCORE]

    if not relevant:
        return f"DIGEST — {today}\n\nNothing relevant today (score < {_MIN_SCORE})."

    lines = [f"DIGEST — {today}\n"]
    for item in relevant:
        score = item.get("relevance_score", "?")
        subject = item.get("subject", "No subject")
        summary = item.get("summary", "")
        insights = item.get("insights", [])

        lines.append(f"[{score}/10] {subject}")
        if summary:
            lines.append(summary)
        if insights:
            lines.append("Key insights:")
            for ins in insights[:3]:
                lines.append(f"  - {ins}")
        lines.append("")

    return "\n".join(lines).strip()


class ScanHandler(BaseHandler):
    trigger = "#scan"
    description = "Gmail newsletter digest — relevance-filtered, scored by Claude"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        await message.reply_text("Scanning newsletters...")

        try:
            items = await asyncio.to_thread(gws.gmail_digest, days=1)
        except Exception as e:
            await message.reply_text(f"Digest failed: {e}")
            return

        reply = _format_digest(items)

        # Split if over 4000 chars
        if len(reply) <= 4000:
            await message.reply_text(reply)
        else:
            await message.reply_text(reply[:4000])
            await message.reply_text(reply[4000:].strip())
