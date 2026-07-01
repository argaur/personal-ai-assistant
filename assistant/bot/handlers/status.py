import subprocess
from datetime import datetime, timezone

from telegram import Update
from telegram.ext import ContextTypes

from bot.handlers.base import BaseHandler


def _service_status() -> str:
    try:
        result = subprocess.run(
            ["systemctl", "show", "linkedin-bot",
             "--property=ActiveState,ActiveEnterTimestamp"],
            capture_output=True, text=True, timeout=5,
        )
        lines = dict(
            line.split("=", 1) for line in result.stdout.strip().splitlines() if "=" in line
        )
        state = lines.get("ActiveState", "unknown")
        since_raw = lines.get("ActiveEnterTimestamp", "")
        if since_raw and since_raw != "n/a":
            # e.g. "Tue 2026-04-28 03:39:58 UTC"
            parts = since_raw.split()
            since = " ".join(parts[1:3]) if len(parts) >= 3 else since_raw
        else:
            since = "unknown"
        return f"{state} (since {since} UTC)"
    except Exception as e:
        return f"unknown ({e})"


class StatusHandler(BaseHandler):
    trigger = "#status"
    description = "Bot health check — service state and uptime"

    async def handle(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        message = update.message
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        svc = _service_status()

        reply = (
            f"STATUS — {now}\n\n"
            f"linkedin-bot: {svc}"
        )
        await message.reply_text(reply)
